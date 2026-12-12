using System.Collections.Concurrent;
using System.Diagnostics;
using System.IO.Pipes;
using System.Runtime.InteropServices;
using System.Security.AccessControl;
using System.Security.Cryptography;
using System.Security.Principal;
using System.Text;
using System.Text.Json;
using Microsoft.Win32.SafeHandles;

namespace Forgehand.Host;

internal sealed class EngineClient : IDisposable
{
    private readonly Process _process;
    private readonly NamedPipeServerStream _pipe;
    private readonly StreamReader _reader;
    private readonly StreamWriter _writer;
    private readonly object _gate = new();
    private readonly ConcurrentDictionary<long, TaskCompletionSource<JsonElement>> _pending = new();
    private readonly Task _readerTask;
    private long _nextId;

    public event Action<string>? ErrorLine;
    public event Action<JsonElement>? EventReceived;

    public string UiToken { get; }

    private EngineClient(Process process, NamedPipeServerStream pipe, string uiToken)
    {
        _process = process;
        _pipe = pipe;
        UiToken = uiToken;
        _reader = new StreamReader(pipe, new UTF8Encoding(false), false, 4096, leaveOpen: true);
        _writer = new StreamWriter(pipe, new UTF8Encoding(false), 4096, leaveOpen: true)
        {
            AutoFlush = true,
            NewLine = "\n",
        };
        _readerTask = Task.Run(ReadLoop);
    }

    public static EngineClient Start(string projectRoot, string project)
    {
        var python = Environment.GetEnvironmentVariable("FORGEHAND_PYTHON")
            ?? BundledPython(projectRoot)
            ?? "python";
        var pipeName = "forgehand-v3-" + Guid.NewGuid().ToString("N");
        var uiToken = Convert.ToBase64String(RandomNumberGenerator.GetBytes(32))
            .TrimEnd('=').Replace('+', '-').Replace('/', '_');
        var pipe = CreateRestrictedPipe(pipeName);
        var psi = new ProcessStartInfo
        {
            FileName = python,
            Arguments = "-u -m v3.engine.bridge",
            WorkingDirectory = projectRoot,
            UseShellExecute = false,
            RedirectStandardOutput = false,
            RedirectStandardError = true,
            CreateNoWindow = true,
            StandardErrorEncoding = Encoding.UTF8,
        };
        psi.Environment["FORGEHAND_PIPE"] = pipeName;
        psi.Environment["FORGEHAND_UI_TOKEN"] = uiToken;
        psi.Environment["FORGEHAND_WARM_UI"] = "1";
        psi.Environment["FORGEHAND_ROOT"] = projectRoot;
        psi.Environment["FORGEHAND_PROJECT"] = project;
        var process = Process.Start(psi) ?? throw new InvalidOperationException("无法启动 Python 引擎");
        process.ErrorDataReceived += (_, args) =>
        {
            if (!string.IsNullOrWhiteSpace(args.Data))
                Console.Error.WriteLine("[engine] " + args.Data);
        };
        process.BeginErrorReadLine();
        var deadline = DateTime.UtcNow.AddSeconds(8);
        var connect = pipe.WaitForConnectionAsync();
        while (true)
        {
            var remaining = deadline - DateTime.UtcNow;
            if (remaining <= TimeSpan.Zero || !connect.Wait(remaining))
            {
                try { process.Kill(entireProcessTree: true); } catch { }
                var detail = "";
                try { detail = process.StandardError.ReadToEnd(); } catch { }
                pipe.Dispose();
                throw new TimeoutException("Python 引擎 8 秒内没有连接命名管道；stderr=" + detail);
            }
            if (IsEngineClient(pipe, process.Id)) break;
            // 同用户的其他进程可能先抢到连接；拒绝并继续等真正的引擎。
            try { pipe.Disconnect(); } catch { }
            connect = pipe.WaitForConnectionAsync();
        }
        var client = new EngineClient(process, pipe, uiToken);
        process.ErrorDataReceived += (_, args) =>
        {
            if (!string.IsNullOrWhiteSpace(args.Data)) client.ErrorLine?.Invoke(args.Data);
        };
        return client;
    }

    private static NamedPipeServerStream CreateRestrictedPipe(string name)
    {
        var security = new PipeSecurity();
        var user = WindowsIdentity.GetCurrent().User;
        if (user is not null)
            security.AddAccessRule(new PipeAccessRule(
                user, PipeAccessRights.FullControl, AccessControlType.Allow));
        security.AddAccessRule(new PipeAccessRule(
            new SecurityIdentifier(WellKnownSidType.LocalSystemSid, null),
            PipeAccessRights.FullControl, AccessControlType.Allow));
        return NamedPipeServerStreamAcl.Create(
            name, PipeDirection.InOut, 1, PipeTransmissionMode.Byte,
            PipeOptions.Asynchronous, 0, 0, security);
    }

    [DllImport("kernel32.dll", SetLastError = true)]
    private static extern bool GetNamedPipeClientProcessId(
        SafePipeHandle hNamedPipe, out uint clientProcessId);

    private static bool IsEngineClient(NamedPipeServerStream pipe, int expectedPid)
    {
        try
        {
            if (!GetNamedPipeClientProcessId(pipe.SafePipeHandle, out var pid))
                return false;
            return pid == (uint)expectedPid;
        }
        catch
        {
            return false;
        }
    }

    private static string? BundledPython(string root)
    {
        var candidate = Path.Combine(root, "python", "python.exe");
        return File.Exists(candidate) ? candidate : null;
    }

    public IntPtr ProcessHandle => _process.Handle;

    public JsonElement Ping()
    {
        using var doc = Send("ping", new { });
        return Unwrap(doc);
    }

    public JsonElement StartUi(string root, string project)
    {
        using var doc = Send("ui.start", new { root, project });
        return Unwrap(doc);
    }

    public JsonElement OpenProject(string path)
    {
        using var doc = Send("project.open", new { path });
        return Unwrap(doc);
    }

    public void Shutdown()
    {
        try { Send("shutdown", new { }); } catch { /* 退出时忽略 */ }
    }

    private static JsonElement Unwrap(JsonDocument doc)
    {
        var root = doc.RootElement;
        if (!root.GetProperty("ok").GetBoolean())
            throw new InvalidOperationException(root.GetProperty("error").GetRawText());
        return root.GetProperty("result").Clone();
    }

    private void ReadLoop()
    {
        try
        {
            while (true)
            {
                var line = _reader.ReadLine();
                if (line is null) break;
                JsonElement element;
                try
                {
                    using var doc = JsonDocument.Parse(line);
                    element = doc.RootElement.Clone();
                }
                catch (JsonException)
                {
                    continue;
                }
                if (element.TryGetProperty("event", out _))
                {
                    EventReceived?.Invoke(element);
                    continue;
                }
                if (element.TryGetProperty("id", out var idElement) &&
                    idElement.TryGetInt64(out var id) &&
                    _pending.TryRemove(id, out var pending))
                {
                    pending.TrySetResult(element);
                }
            }
        }
        catch (Exception exc)
        {
            ErrorLine?.Invoke($"{typeName(exc)}: {exc.Message}");
        }
        finally
        {
            foreach (var id in _pending.Keys)
                if (_pending.TryRemove(id, out var pending))
                    pending.TrySetException(new InvalidOperationException("Python 引擎断开"));
        }
    }

    private static string typeName(Exception exc) => exc.GetType().Name;

    private JsonDocument Send(string method, object parameters)
    {
        lock (_gate)
        {
            if (_process.HasExited)
                throw new InvalidOperationException("Python 引擎已退出");
            var id = ++_nextId;
            var tcs = new TaskCompletionSource<JsonElement>(
                TaskCreationOptions.RunContinuationsAsynchronously);
            if (!_pending.TryAdd(id, tcs))
                throw new InvalidOperationException("请求 ID 冲突");
            var request = JsonSerializer.Serialize(new { id, method, @params = parameters });
            _writer.WriteLine(request);
            if (!tcs.Task.Wait(TimeSpan.FromSeconds(30)))
            {
                _pending.TryRemove(id, out _);
                throw new TimeoutException($"Python 引擎 30 秒未响应：{method}");
            }
            var result = tcs.Task.Result;
            return JsonDocument.Parse(result.GetRawText());
        }
    }

    public void Dispose()
    {
        try { if (!_process.HasExited) _process.Kill(entireProcessTree: true); } catch { }
        _reader.Dispose();
        _writer.Dispose();
        _pipe.Dispose();
        _process.Dispose();
    }
}
