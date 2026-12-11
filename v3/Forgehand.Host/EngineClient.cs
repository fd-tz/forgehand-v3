using System.Diagnostics;
using System.Text;
using System.Text.Json;

namespace Forgehand.Host;

internal sealed class EngineClient : IDisposable
{
    private readonly Process _process;
    private readonly object _gate = new();
    private long _nextId;

    private EngineClient(Process process) => _process = process;

    public static EngineClient Start(string projectRoot)
    {
        var python = Environment.GetEnvironmentVariable("FORGEHAND_PYTHON") ?? "python";
        var psi = new ProcessStartInfo
        {
            FileName = python,
            Arguments = "-u -m v3.engine.bridge",
            WorkingDirectory = projectRoot,
            UseShellExecute = false,
            RedirectStandardInput = true,
            RedirectStandardOutput = true,
            RedirectStandardError = true,
            CreateNoWindow = true,
            StandardOutputEncoding = Encoding.UTF8,
            StandardErrorEncoding = Encoding.UTF8,
        };
        var process = Process.Start(psi) ?? throw new InvalidOperationException("无法启动 Python 引擎");
        return new EngineClient(process);
    }

    public IntPtr ProcessHandle => _process.Handle;

    public JsonElement Ping()
    {
        using var doc = Send("ping", new { });
        return doc.RootElement.Clone();
    }

    public JsonElement StartUi(string root, string project)
    {
        using var doc = Send("ui.start", new { root, project });
        if (!doc.RootElement.GetProperty("ok").GetBoolean())
            throw new InvalidOperationException(doc.RootElement.GetProperty("error").GetRawText());
        return doc.RootElement.GetProperty("result").Clone();
    }

    public void Shutdown()
    {
        try { Send("shutdown", new { }); } catch { /* 退出时忽略 */ }
    }

    private JsonDocument Send(string method, object parameters)
    {
        lock (_gate)
        {
            if (_process.HasExited)
                throw new InvalidOperationException("Python 引擎已退出");
            var id = ++_nextId;
            var request = JsonSerializer.Serialize(new { id, method, @params = parameters });
            _process.StandardInput.WriteLine(request);
            _process.StandardInput.Flush();
            var deadline = DateTime.UtcNow.AddSeconds(3);
            while (DateTime.UtcNow < deadline)
            {
                var line = _process.StandardOutput.ReadLine();
                if (line is null) throw new InvalidOperationException("Python 引擎无响应");
                using var doc = JsonDocument.Parse(line);
                if (doc.RootElement.TryGetProperty("event", out _)) continue;
                if (doc.RootElement.TryGetProperty("id", out var got) && got.GetInt64() == id)
                    return JsonDocument.Parse(line);
            }
            throw new TimeoutException("Python 引擎 3 秒未响应");
        }
    }

    public void Dispose()
    {
        try { if (!_process.HasExited) _process.Kill(entireProcessTree: true); } catch { }
        _process.Dispose();
    }
}
