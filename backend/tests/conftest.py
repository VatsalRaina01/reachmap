"""Session-level cleanup hooks for ReachMap backend tests."""

from __future__ import annotations

import sys
import threading
from typing import Callable

try:
    import tqdm

    tqdm.tqdm.monitor_interval = 0
except Exception:
    pass

_CLEANUP_CALLBACKS: list[Callable[[], None]] = []


def register_cleanup(fn: Callable[[], None]) -> None:
    _CLEANUP_CALLBACKS.append(fn)


def pytest_sessionfinish(session, exitstatus) -> None:
    """Close reusable ASGI event loops and release AnyIO worker threads cleanly before summary."""
    while _CLEANUP_CALLBACKS:
        cb = _CLEANUP_CALLBACKS.pop()
        try:
            cb()
        except Exception:
            pass

    for t in list(threading.enumerate()):
        if t is threading.main_thread() or t.daemon:
            continue
        if "AnyIO" in t.name or "Thread" in t.name:
            t.join(timeout=1.5)

    sys.stdout.flush()
    sys.stderr.flush()
