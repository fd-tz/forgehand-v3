# Forgehand v3.0.0-dev.1 最终验证记录

日期：2026-12-12

## Windows 本机

```text
python -m compileall -q src v3     exit 0
pytest tests -q                    977 个测试函数 / 1011 个 pytest 用例
pytest v3/tests -q                 16 passed
ruff check ...                     All checks passed
v3/selftest.py                     exit 0
```

宿主自测：

```text
native-job      assigned
engine-ready    1025 ms
ui.ready        received
ui-ready        2046 ms
```

已执行静默安装 + 安装后 selftest：

```text
install exit 0
Forgehand.Host.exe 存在
python\python.exe 存在
host selftest exit 0
```

## Linux 沙盒（Yuanbao）

环境：

```text
Ubuntu 22.04.5 LTS
Python 3.12.12
pip 26.0
.NET 8 未安装（宿主编译按条件跳过）
```

结果：

```text
pytest tests -q       958 passed / 0 failed / 7 skipped
pytest v3/tests -q    16 passed / 0 failed
bridge ping/shutdown  ok
exit code             0
```

## GitHub Actions

提交 `e64c18e`：

```text
ubuntu-latest python tests       success
windows-latest python tests      success
Linux host selftest              success
Linux host build                 success
Windows host build               success
```

## 发布资产

`v3.0.0-dev.1` Release：

```text
Forgehand-v3.0.0-dev.1-Setup.exe
71,180,256 bytes
sha256:f9c3e38eb82a1d63f1b1eeec31fcb5fd11d2b9163a7547cb7097025fe249e2dc

Forgehand-v3.0.0-dev.1-Portable.zip
92,775,613 bytes
sha256:f77fb1ab016814217abd616a87442d4bc36e2fcf562b089cb032a5b439e50455
```

## 已知边界

- 工作台主体仍由 Python HTTP 提供；C# 是宿主/启动壳。
- Linux 宿主需要系统 `python3` + .NET 8；Windows 包内置 Python。
- `v3.0.0-dev.1` 是预发布，不是稳定版。
- 群聊 UI / Debate / Mediator 仍未接主循环。
