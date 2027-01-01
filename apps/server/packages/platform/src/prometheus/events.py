"""What happens in the app, for whoever wants to react: plugins, through
`ServerPlugin.on`.

Listeners are per database, so that two apps in one process never hear each other. A listener
must return at once and never raise.
"""

from __future__ import annotations

import weakref
from collections.abc import Callable
from dataclasses import dataclass

from sqlalchemy import Engine


@dataclass(frozen=True)
class Event:
    name: str
    """An audit action such as "user.create", "job.succeeded" and "job.failed", or "tool.call"
    and "tool.stopped", whose target is the tool."""
    target: str | None = None
    """What it was done to; for a job, its title."""
    username: str | None = None
    """Who did it, when a person or their agent did."""


Listener = Callable[[Event], None]

_listeners: weakref.WeakKeyDictionary[Engine, list[weakref.WeakMethod]] = (
    weakref.WeakKeyDictionary()
)


def subscribe(engine: Engine, listener: Listener) -> None:
    """`listener` is a bound method; it is forgotten with its object."""
    _listeners.setdefault(engine, []).append(weakref.WeakMethod(listener))


def emit(engine: Engine, event: Event) -> None:
    for held in _listeners.get(engine, []):
        if listener := held():
            listener(event)
