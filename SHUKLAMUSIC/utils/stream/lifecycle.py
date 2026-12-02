"""Pure helpers for voice-chat stream lifecycle decisions."""


def _duration_seconds(value) -> int:
    """Parse MM:SS or HH:MM:SS strings without raising on live labels."""
    parts = str(value or "").strip().split(":")
    if not parts or any(not part.isdigit() for part in parts):
        return 0
    total = 0
    for part in parts:
        total = total * 60 + int(part)
    return total


def should_defer_autoend(queue_items) -> bool:
    """Avoid interrupting the currently playing finite track at auto-end.

    Auto-end may still stop live or duration-unknown streams. The stream-end
    callback checks the expired timer and leaves after the current finite
    track finishes, before advancing to another queued track.
    """
    if not queue_items:
        return False

    current = queue_items[0] or {}
    duration = str(current.get("dur") or "").strip().lower()
    if "live" in duration or "url stream" in duration:
        return False

    try:
        if float(current.get("seconds") or 0) > 0:
            return True
    except (TypeError, ValueError):
        pass

    return _duration_seconds(duration) > 0
