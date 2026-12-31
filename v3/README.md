# Forgehand v3 · C# + C++ + Python 混合架构

> 状态：`v3.0.0-dev.8` 测试版；C++ DLL 与 C# 宿主已编译通过，Windows 安装包已实测。
> 这是测试版，稳定性较差；稳定版在 `fd-tz/forgehand` 的 `v2.4.3`。

## 目标

```text
┌────────────────────────────────────────────┐
│ Forgehand.Host (C# / .NET 8 / WinForms)    │
│ 启动外壳、WebView2、窗口、托盘、更新、IPC   │
└───────────────┬────────────────────────────┘
                │ Named Pipe / JSON-RPC
┌───────────────▼────────────────────────────┐
│ Forgehand.Engine (Python)                  │
│ 现有 RalphLoop / 任务 / 插件 / 工具        │
│ 懒启动、按需导入、复用现有验收与沙箱        │
└───────────────┬────────────────────────────┘
                │ P/Invoke
┌───────────────▼────────────────────────────┐
│ Forgehand.Native (C++ DLL)                 │
│ Job Object、进程树、文件扫描、原生热路径     │
└────────────────────────────────────────────┘
```

## 为什么这样拆

- **C# 负责启动和 UI**：.NET 壳可以先出窗口，再异步启动 Python；不再让 Python/PyInstaller 的一体包阻塞首屏。
- **Python 保留 Agent 核心**：现有 974 个测试函数（pytest 实际 1008 个用例）、RalphLoop、插件、工具调用都是资产，不在第一阶段重写。
- **C++ 只做原生层**：进程树 Job Object、文件枚举/哈希、热路径；不把业务逻辑搬进 C++，降低维护风险。
- **IPC 取代 HTTP 主通道**：C# 和 Python 用命名管道/JSON-RPC；现有 HTTP 工作台保留为兼容回退。宿主已改为先建管道再启动 Python，stdio 仅作单测回退。

## 启动预算

| 阶段 | 目标 | 做法 |
|---|---:|---|
| C# 宿主窗口可见 | < 400 ms | 不加载 Python、不读大配置 |
| WebView2 首屏 | < 900 ms | 本地内嵌 HTML，先渲染骨架 |
| Python 引擎 ready | < 1.2 s | 懒启动、延迟 import |
| 首个任务可提交 | < 1.5 s | 引擎预热与宿主并行 |

> 2026-12-12 Windows 实测（本机 selftest，3 次）：窗口日志点 0ms、引擎 ready 0.9–1.3s、WebView2 工作台 ready 2.1–3.3s（冷启动波动）。目标值仍未全部达到；后续继续压缩 Python `ui.start` 与 WebView2 初始化。
>
> 本机已补 .NET 8 SDK + VS C++ 工具链；C++ DLL 和 C# 宿主均已编译通过，宿主能启动现有 Python UIServer 并在 WebView2 中加载；Host↔Engine 已改走 Windows 命名管道，stdio 只作回退。

## 目录

```text
v3/
  Forgehand.Host/        C# 宿主（WinForms + WebView2）
  Forgehand.Native/      C++ Job Object DLL
  engine/                Python JSON-RPC 桥（骨架）
  protocol.md            宿主 ↔ 引擎协议
  build_v3.ps1           构建入口（需要 .NET SDK + MSVC）
  selftest.ps1           一键启动自测入口
  selftest.py            实际启动/计时逻辑
  publish_windows.ps1    Windows 发布 + Inno Setup 安装包（内置 Python embeddable）
  fetch_python_embed.py  下载并配置自带 Python 运行时
  build_linux.sh         Linux 宿主发布（系统 Python 3.10+）
  Forgehand.Host.Linux/  Linux 控制台宿主（xdg-open 浏览器）
```

## 迁移阶段

### P0：骨架（本分支）

- C# 只启动窗口、WebView2、启动 Python 桥；
- C++ 只创建 Job Object、分配子进程、终止进程树；
- Python 只回 `ping/version/shutdown`；
- 不接入 RalphLoop，不替换现有入口。

### P1：壳替换

- C# 启动现有 Python `UIServer`，WebView2 指向现有工作台；
- 保留 `--ui` 和浏览器回退；
- 用 WebView2 替换 PyInstaller 的主窗口；
- 记录冷启动时间，和 v2.5 对比。

### P2：引擎协议

- 用命名管道 JSON-RPC 替代主 HTTP 轮询；
- 任务事件、日志、审批走流式 `event`；
- Python 侧用线程池 + `asyncio`/队列，不让 UI 线程 import 重模块。

### P3：原生热路径

- C++ 实现 Job Object、文件扫描、哈希、进程树；
- C# P/Invoke 调用，Python 只保留业务；
- 现有 PowerShell/Job 逻辑逐步退役。

### P4：可选迁移

- 任务队列、插件索引、更新检查可迁到 C#；
- Agent 编排仍留 Python，避免重写 RalphLoop；
- 是否替换 WebView2 为原生控件，再单独评估。

## 不可破坏的边界

- 沙箱、验收命令、`PY_INLINE` 默认关闭、插件签名、CSRF、单写者锁不能因为换语言消失。
- Python 引擎仍是唯一执行 Agent 的工具层；C# 不直接拼命令行。
- C++ DLL 不接收任意路径/命令字符串，只接收已经由 C#/Python 校验过的句柄与参数。
- 三语言构建必须可复现；没有 `dotnet`/MSVC 的机器要明确失败，而不是静默降级。

## 使用（Windows 新架构包）

安装：

```text
v3\dist\v3.0.0-dev.1\Forgehand-v3.0.0-dev.1-Setup.exe
```

默认安装到 `%LOCALAPPDATA%\Programs\ForgehandV3`，启动 `Forgehand.Host.exe`。
安装包内置 Python 3.14 embeddable，不需要用户另装 Python。

工作台内：

- `项目 → 打开项目…` 选择项目根，宿主会用 C++ 原生扫描统计文件数
- 工作台仍加载现有 Python UIServer
- 关闭窗口会通过 C++ Job Object 终止 Python 子进程树
- 窗口大小/位置自动记忆到 `%LOCALAPPDATA%\Forgehand\v3-window.json`

自测：

```powershell
powershell -File v3\selftest.ps1
```

便携包：

```text
Forgehand-v3.0.0-dev.1-Portable.zip
```

解压后直接运行 `Forgehand.Host.exe`，同样自带 Python。

## 发布

Windows：

```powershell
v3\publish_windows.ps1
```

产物：

```text
v3/dist/win-x64/Forgehand.Host.exe   # 自带 python/ 运行时
v3/dist/Forgehand-v3-Setup.exe
```

已在本机静默安装到 `C:\Temp\ForgehandV3Embed` 并从安装目录 selftest 通过。

Linux：

```bash
v3/build_linux.sh
```

Linux 宿主需要系统 `python3` + .NET 8 runtime；`xdg-open` 打开工作台。

## Linux 沙盒实测（Yuanbao）

- Ubuntu 22.04.5 LTS / Python 3.12.12 / pip 26.0
- `v3/tests`：17 passed
- 引擎桥 `ping`/`shutdown`：正常
- 主 `tests`：**958 passed / 0 failed / 7 skipped**
- `v3/tests`：**17 passed**
- 引擎桥 `ping`/`shutdown`：正常
- 沙盒未安装 .NET 8，宿主构建按条件跳过
- 中文路径压缩包必须用 `python3 -m zipfile -e` 解压，系统 unzip 会按 OEM 编码误解

## LSP 补全

`src/harness/lsp.py` 提供 stdio LSP 客户端，编辑器会先显示本地词/片段，再异步合并
LSP 结果；服务器不可用或超时只返回空，不影响本地补全。

自动探测命令：

```text
Python      pyright-langserver --stdio
C++         clangd
HTML        vscode-html-language-server --stdio
Java        jdtls
JavaScript  typescript-language-server --stdio
```

这些服务器需要用户自行安装；也可以在 `config.json` 的 `lsp.servers` 里覆盖命令。
编辑器底部会显示 `补全：本地 + LSP(...)`。

## 已验证

- `dotnet build`（Windows 宿主）
- CMake/MSVC 编译（C++ Job Object / 文件扫描）
- WebView2 窗口与现有 Python 工作台加载
- 命名管道真实往返
- Windows 安装包静默安装 + 安装后 selftest
- Linux Python/协议层沙盒验证

## 下一步

- 修 Linux 下的 4 类测试兼容问题
- 把 Windows 安装包发布到 GitHub Release
- 继续把工作台事件流从 HTTP 迁到命名管道
