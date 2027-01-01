"""The open web page, as agents see and drive it.

A signed-in browser tab says what it shows and takes commands; the tools in `page_tools` read and
send them. Kept in memory, per project: it describes windows that are open now, nothing to store.
"""

import base64
import binascii
import itertools
import threading
import time
from collections import deque
from typing import Any

from muse_studio.host import host

STALE = 30.0
"""Seconds without a word after which a tab is taken to be closed."""
WAIT = 12.0
SHOT_LIMIT = 8_000_000
STATE_LIMIT = 20_000


class NoPage(Exception):
    """Nothing is open to look at or drive."""


class PageHub:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._tabs: dict[tuple[str, str], dict[str, Any]] = {}
        self._waiting: dict[int, dict[str, Any]] = {}
        self._ids = itertools.count(1)
        # Which tab was used after which. A counter: on Windows the clock steps by 15 ms.
        self._uses = itertools.count(1)

    def _tab(self, project: str, tab: str) -> dict[str, Any]:
        now = time.monotonic()
        for key, seen in list(self._tabs.items()):
            if now - seen["seen"] > STALE:
                del self._tabs[key]
        return self._tabs.setdefault(
            (project, tab), {"seen": now, "used": 0, "state": {}, "queue": deque(maxlen=50)}
        )

    def report(self, project: str, tab: str, state: dict[str, Any], used: bool) -> None:
        """What a tab shows now. `used` marks the one the person touched last."""
        with self._lock:
            entry = self._tab(project, tab)
            entry["seen"] = time.monotonic()
            entry["state"] = state
            if used or not entry["used"]:
                entry["used"] = next(self._uses)

    def take(self, project: str, tab: str) -> list[dict[str, Any]]:
        """The commands queued for a tab; asking also says it is still there."""
        with self._lock:
            entry = self._tab(project, tab)
            entry["seen"] = time.monotonic()
            out = list(entry["queue"])
            entry["queue"].clear()
            return out

    def forget(self, project: str, tab: str) -> None:
        with self._lock:
            self._tabs.pop((project, tab), None)

    def _current(self, project: str) -> tuple[str, dict[str, Any]]:
        now = time.monotonic()
        open_tabs = [
            (tab, entry)
            for (name, tab), entry in self._tabs.items()
            if name == project and now - entry["seen"] <= STALE
        ]
        if not open_tabs:
            raise NoPage(
                "No page is open on this project. "
                f"Ask the person to open {host().name} in their browser."
            )
        return max(open_tabs, key=lambda item: item[1]["used"])

    def state(self, project: str) -> dict[str, Any]:
        with self._lock:
            return dict(self._current(project)[1]["state"])

    def send(
        self, project: str, kind: str, args: dict[str, Any], wait: float = WAIT
    ) -> dict[str, Any]:
        """Queue a command for the page in use and wait for its answer."""
        done = threading.Event()
        with self._lock:
            tab, entry = self._current(project)
            number = next(self._ids)
            self._waiting[number] = {"done": done, "key": (project, tab), "result": None}
            entry["queue"].append({"id": number, "kind": kind, "args": args})
        try:
            if not done.wait(wait):
                raise NoPage("The page did not answer. Is its tab still open?")
            result = self._waiting[number]["result"]
        finally:
            with self._lock:
                self._waiting.pop(number, None)
        if result.get("error"):
            raise NoPage(str(result["error"])[:400])
        return result

    def answer(self, project: str, tab: str, number: int, result: dict[str, Any]) -> bool:
        with self._lock:
            waiting = self._waiting.get(number)
            if waiting is None or waiting["key"] != (project, tab):
                return False
            waiting["result"] = result
            waiting["done"].set()
            return True


HUB = PageHub()


def png(data_url: str) -> bytes:
    """The bytes of a PNG data URL a page sent."""
    head, _, body = data_url.partition(",")
    if head != "data:image/png;base64" or len(body) > SHOT_LIMIT:
        raise NoPage("The page sent no usable picture.")
    try:
        data = base64.b64decode(body, validate=True)
    except binascii.Error:
        raise NoPage("The page sent no usable picture.") from None
    if not data.startswith(b"\x89PNG"):
        raise NoPage("The page sent no usable picture.")
    return data
