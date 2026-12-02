"""File-based cooldown for the "BOT STARTED" logger message.

MongoDB is optional in this project, and the in-memory fallback forgets
everything on restart. That is why a crash-looping deployment used to post
"BOT STARTED" every couple of minutes. A tiny JSON marker on disk fixes that
without needing a database.

Design rules (important, learned the hard way):

* The marker is written **only after** a message was actually delivered. A
  failed send (bad LOGGER_ID, network hiccup) must never block the next start.
* Markers written by older builds have no ``sent`` flag and are ignored, so a
  previously "poisoned" marker cannot silence the bot for ten minutes.
"""

import json
import os
import time

DEFAULT_COOLDOWN_SECONDS = 600


def marker_path(root=None):
    """Absolute path of the startup marker file."""
    if root is None:
        # SHUKLAMUSIC/utils/startup_notice.py -> project root
        root = os.path.dirname(os.path.dirname(os.path.dirname(__file__)))
    cache_dir = os.path.join(root, ".cache")
    os.makedirs(cache_dir, exist_ok=True)
    return os.path.join(cache_dir, "last_start.json")


def read_marker(path):
    """Return the marker as a dict (empty dict when missing/corrupt)."""
    try:
        with open(path, "r", encoding="utf-8") as handle:
            data = json.load(handle)
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def write_marker(path, delivered_to, now=None):
    """Record a successful startup notice."""
    payload = {
        "sent_at": time.time() if now is None else float(now),
        "sent": True,
        "delivered_to": str(delivered_to),
    }
    try:
        with open(path, "w", encoding="utf-8") as handle:
            json.dump(payload, handle)
    except Exception:
        pass
    return payload


def cooldown_remaining(path, cooldown_seconds=DEFAULT_COOLDOWN_SECONDS, now=None):
    """Seconds left before another startup notice may be posted (0 = allowed)."""
    marker = read_marker(path)
    if not marker.get("sent"):
        return 0.0
    try:
        last = float(marker.get("sent_at", 0))
    except (TypeError, ValueError):
        return 0.0
    current = time.time() if now is None else float(now)
    return max(0.0, float(cooldown_seconds) - (current - last))
