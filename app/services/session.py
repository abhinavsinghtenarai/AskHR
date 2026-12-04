"""In-memory session store with 24-hour TTL.

Tracks multi-turn conversation state: conversation history,
pending actions (leave requests, emergency contact updates),
and cached employee data.
"""

import time
from dataclasses import dataclass, field
from typing import Optional

SESSION_TTL_SECONDS = 24 * 3600  # 24 hours
MAX_HISTORY = 20  # maximum conversation turns retained


@dataclass
class Session:
    session_id: str
    employee_id: str
    employee_data: Optional[dict] = None
    conversation_history: list = field(default_factory=list)
    # pending_action structure:
    # {
    #   "type": "leave_request" | "emergency_contact_update",
    #   "status": "collecting_slots" | "pending_confirmation",
    #   "slots": { ... }
    # }
    pending_action: Optional[dict] = None
    created_at: float = field(default_factory=time.time)
    updated_at: float = field(default_factory=time.time)


_store: dict[str, Session] = {}


def _evict_expired() -> None:
    now = time.time()
    expired = [sid for sid, s in _store.items() if (now - s.updated_at) > SESSION_TTL_SECONDS]
    for sid in expired:
        del _store[sid]


def get_session(session_id: str) -> Optional[Session]:
    _evict_expired()
    s = _store.get(session_id)
    if s and (time.time() - s.updated_at) > SESSION_TTL_SECONDS:
        del _store[session_id]
        return None
    return s


def create_session(session_id: str, employee_id: str) -> Session:
    s = Session(session_id=session_id, employee_id=employee_id)
    _store[session_id] = s
    return s


def get_or_create_session(session_id: str, employee_id: str) -> Session:
    s = get_session(session_id)
    if s is None:
        s = create_session(session_id, employee_id)
    return s


def save_session(session: Session) -> None:
    session.updated_at = time.time()
    if len(session.conversation_history) > MAX_HISTORY:
        session.conversation_history = session.conversation_history[-MAX_HISTORY:]
    _store[session.session_id] = session


def add_message(session: Session, role: str, content: str) -> None:
    """Append a message to conversation history (role: 'user' | 'assistant')."""
    session.conversation_history.append({"role": role, "content": content})
    if len(session.conversation_history) > MAX_HISTORY:
        session.conversation_history = session.conversation_history[-MAX_HISTORY:]
