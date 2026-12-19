"""群聊消息总线：有界历史 + 摘要，不把全部聊天塞给模型。

第一版只做内存模型；真正的群聊调度由后续 TurnScheduler 接入。
"""
from __future__ import annotations

from collections import deque
from dataclasses import dataclass, field
import time


@dataclass
class ChatMessage:
    role: str
    text: str
    created_at: float = field(default_factory=time.time)
    kind: str = "chat"


class ChatBus:
    def __init__(self, keep_recent: int = 5, summary_chars: int = 1200) -> None:
        self.keep_recent = max(1, int(keep_recent))
        self.summary_chars = max(200, int(summary_chars))
        self._recent: deque[ChatMessage] = deque(maxlen=self.keep_recent)
        self._summary: list[str] = []

    def append(self, role: str, text: str, kind: str = "chat") -> ChatMessage:
        msg = ChatMessage(str(role), str(text)[:8000], kind=kind)
        if len(self._recent) == self.keep_recent:
            old = self._recent[0]
            self._summary.append(f"{old.role}: {old.text[:160]}")
            if len(self._summary) > 40:
                self._summary = self._summary[-40:]
        self._recent.append(msg)
        return msg

    def recent(self) -> list[ChatMessage]:
        return list(self._recent)

    def summary(self) -> str:
        return "\n".join(self._summary)[-self.summary_chars:]

    def context(self) -> str:
        """给模型的上下文：一句摘要 + 最近 N 条，绝不拼接全历史。"""
        head = self.summary()
        rows = [f"{m.role}: {m.text}" for m in self._recent]
        return ("【较早对话摘要】\n" + head + "\n" if head else "") + \
               "【最近对话】\n" + "\n".join(rows)


@dataclass
class BoardItem:
    kind: str
    text: str
    evidence: str = ""
    created_at: float = field(default_factory=time.time)


class Blackboard:
    """群聊公共黑板：只放结论、争议点、路径、验收状态、待办，不塞口水话。"""

    def __init__(self, max_items: int = 80) -> None:
        self.max_items = max(1, int(max_items))
        self.items: list[BoardItem] = []

    def add(self, kind: str, text: str, evidence: str = "") -> BoardItem:
        item = BoardItem(str(kind), str(text)[:1000], str(evidence)[:500])
        self.items.append(item)
        if len(self.items) > self.max_items:
            self.items = self.items[-self.max_items:]
        return item

    def list(self, kind: str = "") -> list[BoardItem]:
        return [x for x in self.items if not kind or x.kind == kind]

    def summary(self, max_chars: int = 1200) -> str:
        rows = [f"[{x.kind}] {x.text}" + (f" ({x.evidence})" if x.evidence else "")
                for x in self.items]
        return "\n".join(rows)[-max_chars:]


class GroupChatMemory:
    """群聊/挂机摘要器：公共黑板 + 每角色私有结论，不共享无限历史。"""

    def __init__(self, keep_recent: int = 5, summary_chars: int = 1200) -> None:
        self.bus = ChatBus(keep_recent=keep_recent, summary_chars=summary_chars)
        self.blackboard = Blackboard()
        self.private: dict[str, ChatBus] = {}

    def append(self, role: str, text: str, kind: str = "chat") -> ChatMessage:
        return self.bus.append(role, text, kind)

    def private_append(self, role: str, text: str) -> None:
        self.private.setdefault(str(role), ChatBus(keep_recent=3,
                                                   summary_chars=400)).append(
            str(role), text, "private")

    def private_summary(self, role: str) -> str:
        bus = self.private.get(str(role))
        return bus.context() if bus is not None else ""

    def summary(self, max_chars: int = 1200) -> str:
        board = self.blackboard.summary(max_chars // 2)
        chat = self.bus.context()
        text = ("【公共黑板】\n" + board + "\n" if board else "") + \
               ("【群聊摘要】\n" + chat if chat else "")
        return text[-max_chars:]
