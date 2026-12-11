using System.Diagnostics;
using System.Text;
using Microsoft.Web.WebView2.Core;
using Microsoft.Web.WebView2.WinForms;

namespace Forgehand.Host;

internal sealed class MainForm : Form
{
    private readonly WebView2 _web = new() { Dock = DockStyle.Fill };
    private readonly Label _status = new()
    {
        Dock = DockStyle.Bottom,
        Height = 24,
        Text = "正在启动本地引擎…",
        ForeColor = Color.FromArgb(120, 200, 170),
        BackColor = Color.FromArgb(18, 22, 26),
        TextAlign = ContentAlignment.MiddleLeft,
        Padding = new Padding(10, 0, 0, 0),
    };
    private EngineClient? _engine;
    private NativeJob? _job;

    public MainForm()
    {
        Text = "Forgehand";
        Width = 1280;
        Height = 820;
        MinimumSize = new Size(920, 600);
        BackColor = Color.FromArgb(18, 22, 26);
        Controls.Add(_web);
        Controls.Add(_status);
        Shown += async (_, _) => await StartAsync();
        FormClosing += (_, _) => Stop();
    }

    private async Task StartAsync()
    {
        var sw = Stopwatch.StartNew();
        try
        {
            await _web.EnsureCoreWebView2Async();
            _web.NavigateToString(LoadingHtml("窗口已打开，正在启动引擎…"));
            _status.Text = $"窗口 {sw.ElapsedMilliseconds} ms · 启动 Python 引擎…";
            _engine = await Task.Run(() => EngineClient.Start(FindProjectRoot()));
            _job = NativeJob.TryCreate();
            _job?.Assign(_engine.ProcessHandle);
            var pong = _engine.Ping();
            _status.Text = $"窗口 {sw.ElapsedMilliseconds} ms · 引擎已就绪";
            _web.NavigateToString(LoadingHtml($"引擎已就绪（{pong.GetRawText()}）"));
        }
        catch (Exception ex)
        {
            _status.Text = "引擎启动失败：" + ex.Message;
            _web.NavigateToString(LoadingHtml("引擎未就绪。窗口仍可用，检查 Python 后重试。\n" + ex.Message));
        }
    }

    private static string FindProjectRoot()
    {
        var env = Environment.GetEnvironmentVariable("FORGEHAND_ROOT");
        if (!string.IsNullOrWhiteSpace(env) && Directory.Exists(env)) return env;
        var current = AppContext.BaseDirectory;
        for (var i = 0; i < 6 && !string.IsNullOrEmpty(current); i++)
        {
            if (Directory.Exists(Path.Combine(current, "src")) &&
                Directory.Exists(Path.Combine(current, "v3"))) return current;
            current = Directory.GetParent(current)?.FullName ?? "";
        }
        return Environment.CurrentDirectory;
    }

    private static string LoadingHtml(string message) => $$"""
<!doctype html><html><head><meta charset="utf-8"><style>
html,body{height:100%;margin:0;background:#12161a;color:#cfe9dd;font:14px system-ui}
main{height:100%;display:flex;align-items:center;justify-content:center;flex-direction:column;gap:14px}
.dot{width:16px;height:16px;border-radius:50%;background:#54d6a4;box-shadow:0 0 16px #54d6a4;animation:b 1.6s infinite}
@keyframes b{50%{opacity:.25;transform:scale(.8)}}p{max-width:620px;text-align:center;line-height:1.7;color:#8fb7a7}
</style></head><body><main><div class="dot"></div><p>{{System.Net.WebUtility.HtmlEncode(message)}}</p></main></body></html>
""";

    private void Stop()
    {
        try { _engine?.Shutdown(); } catch { }
        try { _job?.Terminate(); } catch { }
        _job?.Dispose();
        _engine?.Dispose();
    }
}
