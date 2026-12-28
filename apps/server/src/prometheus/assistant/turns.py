"""Running replies, at most one per conversation.

A reply runs in its own task and goes on if the browser goes away. Its events are kept, so a
browser can follow it from the start, or from where its connection broke.
"""

from __future__ import annotations

import asyncio
import json
import logging
import uuid
from collections import deque
from collections.abc import AsyncIterator, Awaitable, Callable
from dataclasses import dataclass, field
from typing import Any

log = logging.getLogger(__name__)

Emit = Callable[[str, Any], None]

KEPT = 20
"""Ended replies still held, for a browser that comes back for the last events."""
REPEATED = {"tool_output": "id", "steps": "task", "plan": None}
"""Events that say everything again, so only the latest of each is kept."""
ALIVE = 15
"""Seconds of silence before the stream says it is still open."""


@dataclass
class Turn:
    user_id: int
    tell: Callable[[str], None]
    """Says the person has news of this reply: `replied`, `failed` or `waiting`."""
    messages: Any
    """The chat as it was when the reply started."""
    id: str = field(default_factory=lambda: uuid.uuid4().hex)
    events: list[str | None] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)
    latest: dict[tuple[str, Any], int] = field(default_factory=dict)
    task: asyncio.Task[None] | None = None
    ended: bool = False
    stopped_for_person: bool = False
    """It ended on a call to approve or a question, not on an answer."""
    more: asyncio.Event = field(default_factory=asyncio.Event)

    def add(self, event: str, data: Any) -> None:
        if event == "waiting":  # not for the stream: the chat shows what is waiting
            self.stopped_for_person = True
            return
        if event == "permission":  # an agent waits in the middle of its reply
            self.tell("waiting")
        if event == "error":
            self.errors.append(data)
        if event in REPEATED:
            key = (event, data[REPEATED[event]] if REPEATED[event] else None)
            if (before := self.latest.get(key)) is not None:
                self.events[before] = None
            self.latest[key] = len(self.events)
        self.events.append(f"event: {event}\ndata: {json.dumps(data, default=str)}\n")
        waiting, self.more = self.more, asyncio.Event()
        waiting.set()


@dataclass(frozen=True)
class News:
    number: int
    user_id: int
    conversation_id: str
    kind: str


class Turns:
    def __init__(self) -> None:
        self._turns: dict[str, Turn] = {}
        self.news: deque[News] = deque(maxlen=50)
        """Replies that ended by themselves or wait for the person, oldest first."""
        self.count = 0

    def running(self, conversation_id: str) -> bool:
        turn = self._turns.get(conversation_id)
        return turn is not None and not turn.ended

    def get(self, conversation_id: str) -> Turn | None:
        return self._turns.get(conversation_id)

    def start(
        self,
        conversation_id: str,
        user_id: int,
        run: Callable[[Emit], Awaitable[None]],
        said: Any = None,
        messages: Any = None,
    ) -> None:
        """Run a reply. `said` is what it answers, sent as its first event."""

        def tell(kind: str) -> None:
            self.count += 1
            self.news.append(News(self.count, user_id, conversation_id, kind))

        turn = Turn(user_id, tell, messages)
        turn.add("start", said)

        def done(task: asyncio.Task[None]) -> None:
            exc = None if task.cancelled() else task.exception()
            if exc:
                log.error("assistant turn failed", exc_info=exc)
                turn.add("error", str(exc) or exc.__class__.__name__)
            turn.ended = True
            turn.add("done", None)
            # A reply that was stopped is no news to whoever stopped it.
            if not task.cancelled():
                tell("failed" if exc else "waiting" if turn.stopped_for_person else "replied")

        async def body() -> None:
            await run(turn.add)

        # Back to the end of the line: the first to go is the one unused longest.
        self._turns.pop(conversation_id, None)
        self._turns[conversation_id] = turn
        over = [key for key, kept in self._turns.items() if kept.ended]
        for key in over[: max(0, len(over) - KEPT)]:
            del self._turns[key]
        turn.task = asyncio.create_task(body())
        turn.task.add_done_callback(done)

    async def follow(self, conversation_id: str, last: str = "") -> AsyncIterator[str]:
        """The latest reply's events as Server-Sent Events, after the one with id `last`.
        With no reply held, only `done`: the saved chat has it all."""
        turn = self._turns.get(conversation_id)
        if turn is None:
            yield "event: done\ndata: null\n\n"
            return
        name, _, number = last.partition(":")
        sent = int(number) if name == turn.id and number.isdigit() else 0
        while True:
            while sent < len(turn.events):
                event = turn.events[sent]
                sent += 1
                if event is not None:
                    yield f"id: {turn.id}:{sent}\n{event}\n"
            if turn.ended:
                return
            try:
                await asyncio.wait_for(turn.more.wait(), ALIVE)
            except TimeoutError:
                yield ": open\n\n"

    def stop(self, conversation_id: str) -> bool:
        turn = self._turns.get(conversation_id)
        if turn is None or turn.ended or turn.task is None:
            return False
        turn.task.cancel()
        return True

    async def shutdown(self) -> None:
        tasks = [t.task for t in self._turns.values() if t.task and not t.task.done()]
        for task in tasks:
            task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)
