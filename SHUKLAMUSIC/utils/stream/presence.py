"""Pure helpers that answer "is the assistant really inside this voice chat?".

The database ``is_active_chat`` flag is only a hint: it survives crashes,
restarts and failed ``leave_call`` calls. Before queueing a track we compare it
against the live call list reported by PyTgCalls. These helpers stay free of
Telegram/pytgcalls imports so they can be unit tested.
"""

from typing import Any, Iterable, Mapping, Optional


def _normalise(value: Any) -> Optional[str]:
    """Return a comparable string form of a chat id/key."""
    if value is None:
        return None
    try:
        return str(int(value))
    except (TypeError, ValueError):
        text = str(value).strip()
        return text or None


def call_key_matches(key: Any, chat_id: Any) -> bool:
    """True when a key from ``PyTgCalls.calls`` refers to ``chat_id``."""
    left = _normalise(key)
    right = _normalise(chat_id)
    if left is None or right is None:
        return False
    return left == right


def chat_in_calls(calls: Optional[Mapping[Any, Any]], chat_id: Any) -> bool:
    """True when ``chat_id`` appears in a ``PyTgCalls.calls`` mapping."""
    if not calls:
        return False
    if isinstance(calls, Mapping):
        keys: Iterable[Any] = calls.keys()
    else:  # pragma: no cover - defensive, calls is always a mapping
        keys = calls
    return any(call_key_matches(key, chat_id) for key in keys)
