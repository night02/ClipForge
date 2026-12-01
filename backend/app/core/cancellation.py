"""Cooperative job cancellation state, shared by API, runner and services."""
from __future__ import annotations

import threading

_events: dict[int, threading.Event] = {}
_lock = threading.Lock()


def reset(job_id: int) -> threading.Event:
    with _lock:
        ev = _events.get(job_id)
        if ev is None:
            ev = threading.Event()
            _events[job_id] = ev
        else:
            ev.clear()
        return ev


def request(job_id: int) -> None:
    with _lock:
        ev = _events.get(job_id)
        if ev is None:
            ev = threading.Event()
            _events[job_id] = ev
    ev.set()


def is_requested(job_id: int) -> bool:
    with _lock:
        ev = _events.get(job_id)
    return bool(ev and ev.is_set())


def get(job_id: int) -> threading.Event | None:
    with _lock:
        return _events.get(job_id)


def forget(job_id: int) -> None:
    with _lock:
        _events.pop(job_id, None)


class JobCanceled(RuntimeError):
    """Raised by pipeline stages when the user requested cancellation."""
