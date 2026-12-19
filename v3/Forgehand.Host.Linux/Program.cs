using System.Diagnostics;
using System.Text;
using System.Text.Json;
using System.Security.Cryptography;

namespace Forgehand.Host.Linux;

internal static class Program
{
    private static Process? _engine;
    private static long _nextId;
    private static readonly string UiToken = Convert.ToBase64String(RandomNumberGenerator.GetBytes(32))
        .TrimEnd('=').Replace('+', '-').Replace('/', '_');
    private static readonly object Gate = new();

    private static int Main(string[] args)
    {
        var selftest = args.Contains("--selftest");
        var noOpen = args.Contains("--no-open");
        var root = FindRoot();
        var project = Environment.GetEnvironmentVariable("FORGEHAND_PROJECT") ?? root;
        try
        {
            StartEngine(root, project);
            var ui = Request("ui.start", new { root, project });
            var url = ui.GetProperty("url").GetString() ?? "";
            Console.WriteLine($"Forgehand UI: {url}");
            if (!selftest && !noOpen) OpenBrowser(url + "/?token=" + UiToken);
            if (selftest)
            {
                Request("shutdown", new { });
                return 0;
            }
            Console.CancelKeyPress += (_, e) =>
            {
                e.Cancel = true;
                Shutdown();
            };
            while (true) Thread.Sleep(500);
        }
        catch (Exception exc)
        {
            Console.Error.WriteLine("Forgehand 启动失败: " + exc.Message);
            Shutdown();
            return 1;
        }
    }

    private static string FindRoot()
    {
        var env = Environment.GetEnvironmentVariable("FORGEHAND_ROOT");
        if (!string.IsNullOrWhiteSpace(env) && Directory.Exists(env)) return env;
        var current = AppContext.BaseDirectory;
        for (var i = 0; i < 8 && !string.IsNullOrEmpty(current); i++)
        {
            if (Directory.Exists(Path.Combine(current, "src")) &&
                Directory.Exists(Path.Combine(current, "v3"))) return current;
            current = Directory.GetParent(current)?.FullName ?? "";
        }
        return Environment.CurrentDirectory;
    }

    private static void StartEngine(string root, string project)
    {
        var python = Environment.GetEnvironmentVariable("FORGEHAND_PYTHON") ?? "python3";
        var psi = new ProcessStartInfo
        {
            FileName = python,
            Arguments = "-u -m v3.engine.bridge",
            WorkingDirectory = root,
            UseShellExecute = false,
            RedirectStandardInput = true,
            RedirectStandardOutput = true,
            RedirectStandardError = true,
            CreateNoWindow = true,
            StandardOutputEncoding = Encoding.UTF8,
            StandardErrorEncoding = Encoding.UTF8,
        };
        psi.Environment["FORGEHAND_UI_TOKEN"] = UiToken;
        psi.Environment["FORGEHAND_WARM_UI"] = "1";
        psi.Environment["FORGEHAND_ROOT"] = root;
        psi.Environment["FORGEHAND_PROJECT"] = project;
        _engine = Process.Start(psi) ?? throw new InvalidOperationException("无法启动 Python 引擎");
        _engine.ErrorDataReceived += (_, e) =>
        {
            if (!string.IsNullOrWhiteSpace(e.Data)) Console.Error.WriteLine("[engine] " + e.Data);
        };
        _engine.BeginErrorReadLine();
    }

    private static JsonElement Request(string method, object parameters)
    {
        if (_engine is null) throw new InvalidOperationException("引擎未启动");
        lock (Gate)
        {
            var id = ++_nextId;
            _engine.StandardInput.WriteLine(JsonSerializer.Serialize(new { id, method, @params = parameters }));
            _engine.StandardInput.Flush();
            while (true)
            {
                var line = _engine.StandardOutput.ReadLine();
                if (line is null) throw new InvalidOperationException("引擎无响应");
                using var doc = JsonDocument.Parse(line);
                if (doc.RootElement.TryGetProperty("event", out _)) continue;
                if (!doc.RootElement.TryGetProperty("id", out var got) ||
                    got.GetInt64() != id) continue;
                if (!doc.RootElement.GetProperty("ok").GetBoolean())
                    throw new InvalidOperationException(doc.RootElement.GetProperty("error").GetRawText());
                return doc.RootElement.GetProperty("result").Clone();
            }
        }
    }

    private static void OpenBrowser(string url)
    {
        try
        {
            Process.Start(new ProcessStartInfo
            {
                FileName = "xdg-open",
                Arguments = url,
                UseShellExecute = false,
            });
        }
        catch
        {
            Console.WriteLine("未找到 xdg-open，请手动打开上面的 URL。");
        }
    }

    private static void Shutdown()
    {
        try
        {
            if (_engine is { HasExited: false })
            {
                Request("shutdown", new { });
                if (!_engine.WaitForExit(3000)) _engine.Kill(true);
            }
        }
        catch { }
        finally
        {
            try { _engine?.Kill(true); } catch { }
            _engine?.Dispose();
            _engine = null;
        }
    }
}
