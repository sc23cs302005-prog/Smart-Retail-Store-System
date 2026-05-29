from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from threading import Lock
from typing import Any

from services.recommendation_engine import recommend_purchase
from services.vendor_memory import hybrid_retrieve


@dataclass(slots=True)
class ChatTurn:
    role: str
    content: str
    timestamp: str


@dataclass(slots=True)
class ChatSession:
    session_id: str
    turns: list[ChatTurn] = field(default_factory=list)


class ChatManager:
    """Lightweight session memory manager for decision-oriented chat responses."""

    def __init__(self) -> None:
        self._sessions: dict[str, ChatSession] = {}
        self._lock = Lock()

    def _now(self) -> str:
        return datetime.now(timezone.utc).isoformat()

    def _get_or_create_session(self, session_id: str) -> ChatSession:
        with self._lock:
            if session_id not in self._sessions:
                self._sessions[session_id] = ChatSession(session_id=session_id)
            return self._sessions[session_id]

    def add_message(self, session_id: str, role: str, content: str) -> None:
        session = self._get_or_create_session(session_id)
        session.turns.append(ChatTurn(role=role, content=content, timestamp=self._now()))

        # Soft cap to prevent unbounded growth while retaining recent context.
        if len(session.turns) > 100:
            session.turns = session.turns[-100:]

    def get_session_history(self, session_id: str, limit: int = 20) -> list[dict[str, str]]:
        session = self._get_or_create_session(session_id)
        turns = session.turns[-max(int(limit), 1) :]
        return [
            {"role": turn.role, "content": turn.content, "timestamp": turn.timestamp}
            for turn in turns
        ]

    def decision_chat(self, session_id: str, product_id: str, question: str) -> dict[str, Any]:
        self.add_message(session_id=session_id, role="user", content=question)

        recommendation = recommend_purchase(product_id=product_id)
        memories = hybrid_retrieve(
            query=question,
            product_id=product_id,
            tags=["purchase", "price", "supplier", "decision"],
            limit=3,
        )

        memory_notes = [entry.get("content", "") for entry in memories if entry.get("content")]
        response = {
            **recommendation,
            "data_used": recommendation.get("data_used", []) + [f"session:{session_id}"],
            "insights": (
                f"{recommendation.get('insights', '')}"
                f" Relevant memory: {' | '.join(memory_notes) if memory_notes else 'No prior context matched.'}"
            ).strip(),
        }

        self.add_message(
            session_id=session_id,
            role="assistant",
            content=f"{response.get('decision')}: {response.get('reason')}",
        )
        return response


chat_manager = ChatManager()
