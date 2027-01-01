"""Starting the server again, asked for from the app: what a plugin that is part of it takes.

`serve` says how it is stopped; the command line then starts the same command anew. Where
something else runs the app (a reloader, a test), there is nothing to ask.
"""

from __future__ import annotations

import os
import subprocess
import sys
from collections.abc import Callable, Sequence

_stop: Callable[[], None] | None = None
_asked = False


def can() -> bool:
    return _stop is not None


def on_request(stop: Callable[[], None] | None) -> None:
    global _stop, _asked
    _stop, _asked = stop, False


def request() -> None:
    global _asked
    if _stop:
        _asked = True
        _stop()


def again(argv: Sequence[str]) -> None:
    """After the server has stopped: starts it anew, if that is why it stopped."""
    if not _asked:
        return
    command = [sys.executable, "-m", "prometheus", *argv]
    sys.stdout.flush()
    sys.stderr.flush()
    if os.name == "nt":  # Windows has no replacing of a process
        raise SystemExit(subprocess.call(command))
    os.execv(sys.executable, command)
