# 锻匠 Forgehand · 测试快照 2026-12-19

> 状态：**本地测试快照，暂不上传 GitHub Release。** 等 3.0 稳定后，再把这份快照作为测试版上传。
> 源码：`f789dc8`（`rewrite/v3`，已推送）· 当前 GitHub 最新测试 Release 仍是 `v3.0.0-dev.8`（不包含本快照后续改动）。

## 快照产物

```text
Forgehand-v3-snapshot-20261219-Setup.exe
71,197,753 字节
SHA256 05874CE897A81F12451D14915208DC2008F33769A475B2B15018323507D05AEB

Forgehand-v3-snapshot-20261219-Portable.zip
92,822,928 字节
SHA256 D1C848ACDFF4CAB1E1370C41F41C8D953E8581100D96571154ACA21CD722395B

Forgehand-v3-snapshot-20261219-Linux.zip
18,807,566 字节
SHA256 83AB0B329ECB000AF55F907BFC3EB106A6EAB34799CD2CAEF0F33D7933B60229
```

本地目录：

```text
v3\dist\snapshot-2026-12-19\
```

## 本轮完成

### 记忆系统（按 1.txt）

- `events` 成为唯一事实源：`append_round` 同时写 `kind=round` 事件；
- 新增 `rebuild_rounds_from_events()`：删掉整个 `views/` 也能重建 rounds；
- `rebuild_views()` 同时重建 `rounds.jsonl` 与 `project.md`；
- 旧 `rounds.jsonl` 首次重建时迁移进 events；
- `lessons` 增加 `confidence` / `superseded_by`，被替代规则不再进 prompt；
- 群聊公共黑板 + 角色私有结论 + 摘要器（`GroupChatMemory`）；
- 挂机 WAL：`.harness/autopilot_wal.jsonl`，晨报继续由 autopilot 生成；
- 插件只读记忆接口 `plugin_memory.snapshot()`：只返回摘要，不直读 `.harness/`。

### 事件流迁移

- bridge 在命名管道里推送 `events` 快照；
- C# host 用 `PostWebMessageAsJson` 转发给 WebView2；
- 前端收到 `type=events` 后停止 2.5 秒 HTTP 轮询；
- HTTP `/api/events` 保留为回退。

### 测试

- Windows：`949` 个测试函数，pytest 实际收集 `965` 个用例；
- `v3/tests`：`15 passed`；
- 新增：
  - `tests/test_v25_modules.py`：updater / license / autopilot；
  - `v3/tests/test_memory_extensions.py`：群聊黑板 / 插件记忆 / WAL；
  - `v3/tests/test_host_contract.py`：C# 管道 ACL/PID/token、事件转发、C++ Job、安装器；
  - `tests/test_memory.py`：删 views 后从 events 重建。
- Linux 元宝实跑（当前源码快照）：**958 passed / 0 failed / 7 skipped**；`v3/tests` **15 passed**。
- 安装器 E2E：`python v3/e2e_verify.py` 干净 PATH 安装 + Host selftest 通过（内置 Python、engine-ready、ui-ready、native-job、events）。

### 本机清理与归档

- 删除 `C:\Temp` 旧 Forgehand 安装包 7 个、安装目录 8 个、旧日志 10 个，以及桌面 `安装包` 3 个旧 Forgehand 安装器；
- 明细见 `cleanup_manifest_20261219.txt`（共 28 项）；
- `Forgehand_v2.4.0_发布包` 已从原始 zip 重新解压，Setup/EXE 哈希恢复为 v2.4.0 原值：
  - Setup `d8e9fb918fc68f8fb5fbb0425ec1c03e5aec7e7afdfce416fc99bd12e21741ae`
  - EXE `1a82a9727246b2fea5efcdacd4710f98cce3e9e65729211a8419974659eae705`
- 原混合目录归档为 `Forgehand_v2.4.0_发布包_OLD_MIXED_20261219`，未删除；
- `隐患排查报告_2026-12-04.md` 顶部已加“5 个 P0 已修复”的复核注记。

## 已知边界

- 群聊目前是公共黑板/私有结论/摘要器**库**，尚未接成完整群聊 UI 调度；
- 插件运行时仍是预留，`plugin_memory` 是新接口，尚未开放给插件执行；
- C#/C++/安装器测试：静态契约 + `v3/e2e_verify.py` 干净环境安装/启动 E2E（已通过），CI 另有构建/selftest；
- 记忆预算表已接入 prompt：`MEMORY_BUDGET` + `clip_prompt_memory()`，动态记忆块上限 1600 字。
- 快照暂不上传；之后上传时不要顶掉稳定版 `v2.4.3`。
