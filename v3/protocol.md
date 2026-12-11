# Host ↔ Engine 协议 v3（骨架）

传输：stdin/stdout，UTF-8，一行一个 JSON；正式版改命名管道，但消息格式不变。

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

## 约束

- 单行最大 1 MiB，超过直接断开；
- 宿主先启动引擎，再发 `ping`；`ping` 超时 2s 显示“引擎未就绪”，窗口仍可用；
- 引擎 stdout 只允许协议 JSON；日志走 stderr 或 `event`，避免污染；
- 退出顺序：`shutdown` → 等待 3s → C++ Job Object 终止进程树；
- 不允许宿主把用户输入直接拼成 Python 代码执行。
