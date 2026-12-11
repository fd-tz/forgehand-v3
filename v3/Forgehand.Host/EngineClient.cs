using System.Diagnostics;
using System.IO.Pipes;
using System.Text;
using System.Text.Json;

namespace Forgehand.Host;

internal sealed class EngineClient : IDisposable
{
    private readonly Process _process;
    private readonly NamedPipeServerStream _pipe;
    private readonly StreamReader _reader;
    private readonly StreamWriter _writer;
    private readonly object _gate = new();
    private long _nextId;

    public event Action<string>? ErrorLine;

    private EngineClient(Process process, NamedPipeServerStream pipe)
    {
        _process = process;
        _pipe = pipe;
        _reader = new StreamReader(pipe, new UTF8Encoding(false), false, 4096, leaveOpen: true);
        _writer = new StreamWriter(pipe, new UTF8Encoding(false), 4096, leaveOpen: true)
        {
            AutoFlush = true,
            NewLine = "\n",
        };
    }

    public static EngineClient Start(string projectRoot, string project)
    {
        var python = Environment.GetEnvironmentVariable("FORGEHAND_PYTHON") ?? "python";
        var pipeName = "forgehand-v3-" + Guid.NewGuid().ToString("N");
        var pipe = new NamedPipeServerStream(
            pipeName, PipeDirection.InOut, 1, PipeTransmissionMode.Byte,
            PipeOptions.Asynchronous);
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
        var connect = pipe.WaitForConnectionAsync();
        if (!connect.Wait(TimeSpan.FromSeconds(8)))
        {
            try { process.Kill(entireProcessTree: true); } catch { }
            var detail = "";
            try { detail = process.StandardError.ReadToEnd(); } catch { }
            pipe.Dispose();
            throw new TimeoutException("Python 引擎 8 秒内没有连接命名管道；stderr=" + detail);
        }
        var client = new EngineClient(process, pipe);
        process.ErrorDataReceived += (_, args) =>
        {
            if (!string.IsNullOrWhiteSpace(args.Data)) client.ErrorLine?.Invoke(args.Data);
        };
        return client;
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

    private JsonDocument Send(string method, object parameters)
    {
        lock (_gate)
        {
            if (_process.HasExited)
                throw new InvalidOperationException("Python 引擎已退出");
            var id = ++_nextId;
            var request = JsonSerializer.Serialize(new { id, method, @params = parameters });
            _writer.WriteLine(request);
            while (true)
            {
                var line = _reader.ReadLine();
                if (line is null) throw new InvalidOperationException("Python 引擎无响应");
                using var doc = JsonDocument.Parse(line);
                if (doc.RootElement.TryGetProperty("event", out _)) continue;
                if (doc.RootElement.TryGetProperty("id", out var got) && got.GetInt64() == id)
                    return JsonDocument.Parse(line);
            }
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
