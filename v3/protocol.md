# Host ↔ Engine 协议 v3（骨架）

传输：Windows 命名管道 `\\.\pipe\forgehand-v3-<随机>`，UTF-8，一行一个 JSON；无管道时 Python 桥回退 stdin/stdout 便于单测。消息格式不变。

## 请求

```json
{"id": 1, "method": "ping", "params": {}}
```

## 成功响应

```json
{"id": 1, "ok": true, "result": {"pong": true, "pid": 1234}}
```

## 错误

```json
{"id": 1, "ok": false, "error": {"code": "not_found", "message": "..."}}
```

## 事件

```json
{"event": "log", "data": {"level": "INFO", "message": "..."}}
```

## 首批方法

| 方法 | 说明 |
|---|---|
| `ping` | 存活检查，必须在 100ms 内返回 |
| `version` | 引擎/协议版本 |
| `shutdown` | 优雅退出 |
| `state` | 预留：任务/项目状态 |
| `task.start` | 预留：提交任务 |
| `task.cancel` | 预留：取消任务 |

## 约束与安全

- 单行最大 512 KiB；超长行返回 `line_too_long` 并丢弃该行，连接继续可用；
- 管道 ACL 只允许当前用户和 SYSTEM；连接后校验客户端 PID 必须是引擎进程，其他同用户进程会被断开；
- `ui.start` **不返回**登录令牌；令牌由宿主机生成，通过 `FORGEHAND_UI_TOKEN` 交给引擎；
- 错误只返回 `bad_request` 等错误码，不回显方法名或路径；
- 宿主先建命名管道再启动引擎，引擎在 8s 内连接；`ping` 超时显示“引擎未就绪”，窗口仍可用；
- 引擎 stdout 只允许协议 JSON；日志走 stderr 或 `event`，避免污染；
- 退出顺序：`shutdown` → 等待 3s → C++ Job Object 终止进程树；
- 不允许宿主把用户输入直接拼成 Python 代码执行。
