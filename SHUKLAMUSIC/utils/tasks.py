"""Safe background-task and scheduler startup for module-level plugin code.

Several plugins start long-running loops with ``asyncio.create_task(...)`` and
APScheduler jobs with ``AsyncIOScheduler().start()`` at import time. That only
works when the import happens inside a running event loop. Importing such a
module from a script, a worker, or a unit test raised
``RuntimeError: no running event loop`` and silently disabled the feature.

These helpers never raise: work that cannot start yet is queued and attached
by ``flush_pending()`` once the bot's loop is running.
"""

import asyncio
from typing import Optional

_PENDING = []
_PENDING_SCHEDULERS = []


def spawn(coro, name: Optional[str] = None):
    """Schedule ``coro`` on the running loop, or the next best loop."""
    try:
        loop = asyncio.get_running_loop()
    except RuntimeError:
        loop = None

    if loop is None:
        try:
            loop = asyncio.get_event_loop_policy().get_event_loop()
        except RuntimeError:
            loop = None

    if loop is None or loop.is_closed():
        try:
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
        except Exception:
            _PENDING.append((coro, name))
            return None

    try:
        return loop.create_task(coro, name=name)
    except Exception:
        _PENDING.append((coro, name))
        return None


def start_scheduler(scheduler):
    """Start an APScheduler instance now, or as soon as a loop exists."""
    try:
        if not getattr(scheduler, "running", False):
            scheduler.start()
        return True
    except Exception:
        _PENDING_SCHEDULERS.append(scheduler)
        return False


def flush_pending():
    """Attach queued coroutines and start queued schedulers."""
    for scheduler in list(_PENDING_SCHEDULERS):
        try:
            if not getattr(scheduler, "running", False):
                scheduler.start()
            _PENDING_SCHEDULERS.remove(scheduler)
        except Exception:
            pass

    while _PENDING:
        coro, name = _PENDING.pop(0)
        spawn(coro, name=name)
