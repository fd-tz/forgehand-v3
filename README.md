# Forgehand（锻匠）v3 · 测试版

> **⚠️ 这是测试版，稳定性较差。** 只建议尝鲜、测试和反馈问题，不建议用于生产或重要项目。
>
> 稳定版在另一个仓库：[**Forgehand v2.4.3 稳定版**](https://github.com/fd-tz/forgehand/releases/tag/v2.4.3) · [稳定版仓库](https://github.com/fd-tz/forgehand)

**Forgehand（锻匠）v3：C# + C++ + Python 混合架构的本地优先 AI 编程工作台。**

让 AI 在你自己的电脑上读项目、改文件、跑测试，而不是只在聊天框里贴代码。

---

## 选哪个版本？

| | 稳定版 | 测试版（当前仓库） |
|---|---|---|
| 仓库 | [fd-tz/forgehand](https://github.com/fd-tz/forgehand) | **fd-tz/forgehand-v3** |
| 最新版本 | `v2.4.3` | `v3.0.0-dev.8` |
| 适合 | 日常使用、正式项目 | 尝鲜、测试、反馈问题 |
| 稳定性 | 稳定 | **较差，可能崩溃/任务失败** |
| 新架构 | Python | C# + C++ + Python |
| LSP | 无 | Python / C++ / HTML / Java / JS |
| 发布策略 | 稳定 Release | 只保留最新测试 Release |

**稳定版直达：** [下载 v2.4.3](https://github.com/fd-tz/forgehand/releases/tag/v2.4.3)

**测试版直达：** [下载 v3.0.0-dev.8](https://github.com/fd-tz/forgehand-v3/releases/tag/v3.0.0-dev.8)

---

## 这个测试版有什么

### 混合架构

- **C#**：WinForms + WebView2 宿主，先出窗口，再启动 Python；
- **C++**：Job Object 进程树、工作区文件扫描；
- **Python**：继续承载 RalphLoop、任务、工具、插件和验收；
- Windows 安装包内置 Python 3.14 embeddable，不需要另装 Python；
- 实测工作台约 2 秒加载。

### LSP 与语言补全

- 自动探测 Python / C++ / HTML / Java / JavaScript 的 LSP 服务器；
- 编辑器先出本地补全，再异步合并 LSP 结果；
- 服务器未安装、启动失败或超时：静默降级，不影响本地补全；
- 支持在 `config.json` 的 `lsp.servers` 覆盖命令。

需要自行安装的服务器示例：`pyright-langserver`、`clangd`、`vscode-html-language-server`、`jdtls`、`typescript-language-server`。

### 语言补全插件

插件市场新增四个官方签名语言包：

- Python 语言补全
- C++ 语言补全
- HTML 语言补全
- Java 语言补全

安装后自动登记资源库，卸载同步移除；插件只读，不执行代码。

### 任务级错误处理

对照 DeepSeek Harness（DSH）：

- 工具异常统一回灌为工具结果，不再炸掉整轮；
- abort 前补齐每个 `tool_call` 的 `tool` 结果，避免续跑时 provider 报配对 400；
- 跑测试优先项目 `.venv`，pytest 关闭纯警告摘要。

---

## 快速开始

### Windows 安装版

1. 打开 [最新测试版 Release](https://github.com/fd-tz/forgehand-v3/releases/tag/v3.0.0-dev.8)；
2. 下载 `Forgehand-v3.0.0-dev.8-Setup.exe`，或使用 Portable ZIP；
3. 安装包未签名，SmartScreen 可能提示未知发布者；请先核对 Release 页大小/哈希；
4. 启动后填入自己的模型 API Key。

### Linux

Linux 包需要系统 Python 3.10+；当前 Linux 宿主是控制台 + 浏览器模式，没有桌面安装器。

### 从源码

```bash
git clone https://github.com/fd-tz/forgehand-v3.git
cd forgehand-v3
python -m pip install -e ".[dev]"
python -m src.main --ui
```

Windows 宿主构建需要 .NET 8 SDK + MSVC；发布脚本在 `v3/`。

---

## 验证

- Windows：`pytest tests -q` → **978 项测试（978 个测试函数，pytest 实际收集 1012 个用例）全部通过**
- v3：`pytest v3/tests -q` → **17 passed**
- Linux 沙盒：**1001 passed / 0 failed / 7 skipped**
- C++ / C# 编译通过
- Windows 安装包静默安装 + selftest 通过
- GitHub Actions 通过

这些数字对应 `v3.0.0-dev.8`，不保证后续测试版不变。

---

## 已知限制

- 这是测试版，稳定性较差；接口和行为可能变化；
- LSP 依赖外部服务器，本仓库不自动安装；
- 群聊 / Debate / Mediator 尚未接入；
- Linux 没有桌面安装包；
- 插件仍只读，不执行第三方代码；
- 没有代码签名证书，Windows 可能拦未知发布者。

---

## 文档

- [v3 技术说明](v3/README.md)
- [最终验证记录](v3/FINAL_VERIFICATION.md)
- 文档里的代码片段从源码自动抽取，单段超 60 行会截断
- [宿主 ↔ 引擎协议](v3/protocol.md)
- [插件说明](src/ui/plugins/PLUGIN_GUIDE.md)

---

## 许可证

MIT License。允许个人、公司、商用、闭源分发、再许可和销售，保留版权声明与 MIT 许可声明即可。

全文见 [LICENSE](LICENSE)。

---

## 反馈

优先加 QQ：`2668552318`（小号，不定时看，不保证每条都回）。

GitHub Issues 只作归档；请不要发 API Key、账号密码或私钥。

> 稳定版请回 [fd-tz/forgehand](https://github.com/fd-tz/forgehand)。


### 图形化编程

图形化标签支持积木拖拽、全屏、代码预览和预览回放；Python 基础函数已加入“Python 函数”分类（len/abs/sum/range/str/int/...、print、for-each）。open/input/eval/exec 等 I/O 或危险内置函数暂不直接开放，后续库通过插件形式扩展。
