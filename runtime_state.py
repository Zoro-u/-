"""Tiny, dependency-free runtime status shared by the bot and the health server.

``run.py`` serves this over HTTP so the deployment URL itself reports whether
the Telegram client actually connected. Without it a running-but-broken
deployment looks identical to a healthy one.
"""

import time

STATE = {
    "status": "starting",   # starting | online | error | retrying
    "error": None,
    "detail": None,
    "bot": None,
    "bot_id": None,
    "handlers": 0,
    "assistants": 0,
    "attempts": 0,
    "started_at": time.time(),
    "updated_at": time.time(),
    "pid": None,
}


def update(**kwargs):
    STATE.update(kwargs)
    STATE["updated_at"] = time.time()
    return STATE


def snapshot():
    data = dict(STATE)
    data["uptime_seconds"] = int(time.time() - data.get("started_at", time.time()))
    data["updated_ago_seconds"] = int(time.time() - data.get("updated_at", time.time()))
    return data
