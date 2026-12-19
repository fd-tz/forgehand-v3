using System.Diagnostics;
using System.Text.Json;
using Microsoft.Web.WebView2.Core;
using Microsoft.Web.WebView2.WinForms;

namespace Forgehand.Host;

internal sealed class MainForm : Form
{
    private readonly WebView2 _web = new() { Dock = DockStyle.Fill };
    private readonly MenuStrip _menu = new()
    {
        BackColor = Color.FromArgb(24, 29, 34),
        ForeColor = Color.FromArgb(207, 233, 221),
        RenderMode = ToolStripRenderMode.System,
    };
    private readonly Label _boot = new()
    {
        Dock = DockStyle.Fill,
        Text = "⚒\n\n正在点炉…",
        TextAlign = ContentAlignment.MiddleCenter,
        Font = new Font("Segoe UI", 20, FontStyle.Regular),
        ForeColor = Color.FromArgb(84, 214, 164),
        BackColor = Color.FromArgb(18, 22, 26),
    };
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
    private readonly string _logPath = Path.Combine(FindProjectRoot(), "v3", "startup.log");
    private string _currentProject = "";
    private readonly string _statePath = Path.Combine(
        Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData),
        "Forgehand", "v3-window.json");

    public MainForm()
    {
        Text = "Forgehand · 锻匠";
        try { Icon = Icon.ExtractAssociatedIcon(Application.ExecutablePath); } catch { }
        Width = 1280;
        Height = 820;
        MinimumSize = new Size(920, 600);
        LoadWindowState();
        BackColor = Color.FromArgb(18, 22, 26);
        _web.DefaultBackgroundColor = Color.FromArgb(18, 22, 26);
        var projectMenu = new ToolStripMenuItem("项目");
        var openItem = new ToolStripMenuItem("打开项目…");
        openItem.Click += async (_, _) => await OpenProjectAsync();
        projectMenu.DropDownItems.Add(openItem);
        var rescanItem = new ToolStripMenuItem("重新扫描");
        rescanItem.Click += (_, _) => ScanProject();
        projectMenu.DropDownItems.Add(rescanItem);
        _menu.Items.Add(projectMenu);
        Controls.Add(_web);
        Controls.Add(_status);
        Controls.Add(_menu);
        Controls.Add(_boot);
        _boot.BringToFront();
        Shown += async (_, _) => await StartAsync();
        FormClosing += (_, _) => { SaveWindowState(); Stop(); };
    }

    private async Task StartAsync()
    {
        var sw = Stopwatch.StartNew();
        Log($"window-open {sw.ElapsedMilliseconds}ms");
        try
        {
            var root = FindProjectRoot();
            // 引擎与 WebView2 并行启动；UI 服务在引擎就绪后再开，避免抢 WebView2 初始化。
            var project = FindWorkspace(root);
            _currentProject = project;
            var engineTask = Task.Run(() => EngineClient.Start(root, project));
            await _web.EnsureCoreWebView2Async();
            _web.NavigateToString(LoadingHtml("窗口已打开，正在启动引擎…"));
            _boot.Visible = false;
            _status.Text = $"窗口 {sw.ElapsedMilliseconds} ms · 启动 Python 引擎…";
            _engine = await engineTask;
            _engine.ErrorLine += line => Log("engine-stderr " + line);
            _engine.EventReceived += ev =>
            {
                var name = ev.TryGetProperty("event", out var e) ? e.GetString() : "?";
                if (name == "events" && ev.TryGetProperty("data", out var data))
                {
                    try
                    {
                        var message = JsonSerializer.Serialize(new { type = "events", data });
                        BeginInvoke(() =>
                        {
                            try { _web.CoreWebView2?.PostWebMessageAsJson(message); } catch { }
                        });
                    }
                    catch { }
                }
                Log("engine-event " + name);
            };
            Log($"engine-started {sw.ElapsedMilliseconds}ms");
            _job = NativeJob.TryCreate();
            var assigned = _job?.Assign(_engine.ProcessHandle) ?? false;
            Log($"native-job {(assigned ? "assigned" : "unavailable")}");
            _engine.Ping();
            Log($"engine-ready {sw.ElapsedMilliseconds}ms");
            _status.Text = $"窗口 {sw.ElapsedMilliseconds} ms · 引擎已就绪，正在打开工作台…";
            var ui = _engine.StartUi(root, project);
            Log($"ui-served {sw.ElapsedMilliseconds}ms");
            _ = Task.Run(() =>
            {
                var files = NativeFs.CountFiles(root);
                Log($"native-files {files}");
                try
                {
                    BeginInvoke(() => _status.Text = $"工作台已就绪 · 项目文件 {files} · 总耗时 {sw.ElapsedMilliseconds} ms");
                }
                catch { }
            });
            var url = ui.GetProperty("url").GetString() ?? "";
            var token = _engine.UiToken;
            if (!string.IsNullOrEmpty(token))
            {
                var cookie = _web.CoreWebView2.CookieManager.CreateCookie(
                    "fh_auth", token, "127.0.0.1", "/");
                _web.CoreWebView2.CookieManager.AddOrUpdateCookie(cookie);
            }
            _web.CoreWebView2.NavigationCompleted += (_, _) =>
            {
                _status.Text = $"工作台已就绪 · 总耗时 {sw.ElapsedMilliseconds} ms";
                Log($"ui-ready {sw.ElapsedMilliseconds}ms");
                if (Environment.GetEnvironmentVariable("FORGEHAND_SELFTEST") == "1")
                    BeginInvoke(Close);
            };
            _web.CoreWebView2.Navigate(url);
            _status.Text = $"窗口 {sw.ElapsedMilliseconds} ms · 工作台加载中…";
            Log($"ui-navigate {sw.ElapsedMilliseconds}ms");
        }
        catch (Exception ex)
        {
            Log("error " + ex.GetType().Name + " " + ex.Message);
            _status.Text = "引擎启动失败：" + ex.Message;
            _web.NavigateToString(LoadingHtml("引擎未就绪。窗口仍可用，检查 Python 后重试。\n" + ex.Message));
        }
    }

    private async Task OpenProjectAsync()
    {
        if (_engine is null) return;
        using var dialog = new FolderBrowserDialog
        {
            Description = "选择项目根目录",
            UseDescriptionForTitle = true,
            ShowNewFolderButton = false,
        };
        if (dialog.ShowDialog(this) != DialogResult.OK) return;
        try
        {
            var result = _engine.OpenProject(dialog.SelectedPath);
            var project = result.TryGetProperty("project", out var p)
                ? p.GetString() ?? dialog.SelectedPath : dialog.SelectedPath;
            _currentProject = project;
            _status.Text = "已切换项目，正在重载工作台…";
            _web.CoreWebView2?.Reload();
            _ = Task.Run(() =>
            {
                var files = NativeFs.CountFiles(project);
                try { BeginInvoke(() => _status.Text = $"项目已打开 · {files} 个文件"); } catch { }
            });
        }
        catch (Exception exc)
        {
            MessageBox.Show(this, "打开项目失败：" + exc.Message, "Forgehand · 锻匠",
                MessageBoxButtons.OK, MessageBoxIcon.Warning);
        }
    }

    private void ScanProject()
    {
        var project = string.IsNullOrEmpty(_currentProject)
            ? FindWorkspace(FindProjectRoot())
            : _currentProject;
        _ = Task.Run(() =>
        {
            var files = NativeFs.CountFiles(project);
            try { BeginInvoke(() => _status.Text = $"项目扫描完成 · {files} 个文件"); } catch { }
        });
    }

    private void LoadWindowState()
    {
        try
        {
            if (!File.Exists(_statePath)) return;
            using var doc = JsonDocument.Parse(File.ReadAllText(_statePath));
            var r = doc.RootElement;
            var width = Math.Max(920, r.GetProperty("width").GetInt32());
            var height = Math.Max(600, r.GetProperty("height").GetInt32());
            var left = r.GetProperty("left").GetInt32();
            var top = r.GetProperty("top").GetInt32();
            var screen = Screen.FromPoint(new Point(left, top)).WorkingArea;
            if (left < screen.Left - 50 || top < screen.Top - 50) return;
            StartPosition = FormStartPosition.Manual;
            Bounds = new Rectangle(left, top, width, height);
        }
        catch { /* 状态损坏时回退默认窗口 */ }
    }

    private void SaveWindowState()
    {
        try
        {
            Directory.CreateDirectory(Path.GetDirectoryName(_statePath)!);
            File.WriteAllText(_statePath, JsonSerializer.Serialize(new
            {
                width = Width, height = Height, left = Left, top = Top
            }));
        }
        catch { }
    }

    private void Log(string message)
    {
        try
        {
            Directory.CreateDirectory(Path.GetDirectoryName(_logPath)!);
            File.AppendAllText(_logPath,
                $"{DateTime.Now:HH:mm:ss.fff} {message}{Environment.NewLine}");
        }
        catch { }
    }

    private static string FindWorkspace(string root)
    {
        var env = Environment.GetEnvironmentVariable("FORGEHAND_PROJECT");
        if (!string.IsNullOrWhiteSpace(env) && Directory.Exists(env)) return env;
        var desktop = Environment.GetFolderPath(Environment.SpecialFolder.DesktopDirectory);
        if (string.IsNullOrWhiteSpace(desktop))
            desktop = Path.Combine(Environment.GetFolderPath(
                Environment.SpecialFolder.UserProfile), "Desktop");
        var workspace = Path.Combine(desktop, "锻匠工作区");
        Directory.CreateDirectory(workspace);
        return workspace;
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

    private static string LoadingHtml(string message)
    {
        var safe = System.Net.WebUtility.HtmlEncode(message);
        return """
<!doctype html><html><head><meta charset="utf-8"><style>
html,body{height:100%;margin:0;background:#12161a;color:#cfe9dd;font:14px system-ui}
main{height:100%;display:flex;align-items:center;justify-content:center;flex-direction:column;gap:14px}
.dot{width:16px;height:16px;border-radius:50%;background:#54d6a4;box-shadow:0 0 16px #54d6a4;animation:b 1.6s infinite}
@keyframes b{50%{opacity:.25;transform:scale(.8)}}p{max-width:620px;text-align:center;line-height:1.7;color:#8fb7a7}
</style></head><body><main><div class="dot"></div><p>__FORGEHAND_MESSAGE__</p></main></body></html>
""".Replace("__FORGEHAND_MESSAGE__", safe);
    }

    private void Stop()
    {
        try { _engine?.Shutdown(); } catch { }
        try { _job?.Terminate(); } catch { }
        _job?.Dispose();
        _engine?.Dispose();
    }
}
