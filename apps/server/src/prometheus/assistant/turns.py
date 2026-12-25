"""Running replies, at most one per conversation.

A reply runs in its own task and goes on if the browser goes away, so it is still saved.
"""

from __future__ import annotations

import asyncio
import json
import logging
from collections.abc import AsyncIterator, Awaitable, Callable
from typing import Any

log = logging.getLogger(__name__)

Emit = Callable[[str, Any], None]


class Turns:
    def __init__(self) -> None:
        self._tasks: dict[str, asyncio.Task[None]] = {}

    def running(self, conversation_id: str) -> bool:
        return conversation_id in self._tasks

    def start(
        self, conversation_id: str, run: Callable[[Emit], Awaitable[None]]
    ) -> AsyncIterator[str]:
        """Run a reply, returning its events as an SSE stream."""
        queue: asyncio.Queue[str | None] = asyncio.Queue()

        def emit(event: str, data: Any) -> None:
            queue.put_nowait(f"event: {event}\ndata: {json.dumps(data, default=str)}\n\n")

        def done(task: asyncio.Task[None]) -> None:
            self._tasks.pop(conversation_id, None)
            if not task.cancelled() and (exc := task.exception()):
                log.error("assistant turn failed", exc_info=exc)
                emit("error", str(exc) or exc.__class__.__name__)
            emit("done", None)
            queue.put_nowait(None)

        async def body() -> None:
            await run(emit)

        task = asyncio.create_task(body())
        self._tasks[conversation_id] = task
        task.add_done_callback(done)

        async def stream() -> AsyncIterator[str]:
            while (item := await queue.get()) is not None:
                yield item

        return stream()

    def stop(self, conversation_id: str) -> bool:
        task = self._tasks.get(conversation_id)
        if task is None:
            return False
        task.cancel()
        return True

    async def shutdown(self) -> None:
        tasks = list(self._tasks.values())
        for task in tasks:
            task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)
