"""Background jobs for long operations.

A job collects output lines, progress and a final status, and clients follow it over
Server-Sent Events. Jobs live in memory: a restart forgets them, which is fine for
progress reporting. Durable records of who did what belong in the audit log.

To start one from an `async def` route (a job needs the running event loop):

    async def body(job: Job) -> None:
        job.log("copying")
        await asyncio.to_thread(copy_files)  # blocking work must not stall the server

    return request.app.state.jobs.start("Copy files", body).out()

The body fails the job by raising. Cancelling interrupts it at its next `await`.
"""

import asyncio
import json
import logging
import secrets
from collections.abc import AsyncIterator, Awaitable, Callable
from datetime import UTC, datetime
from typing import Literal

from pydantic import BaseModel

log = logging.getLogger(__name__)

JobStatus = Literal["running", "succeeded", "failed"]
MAX_LINES = 5000
KEEP_FINISHED = 100


class JobProgress(BaseModel):
    fraction: float | None
    """0 to 1, or None when the total isn't known."""
    text: str


class JobOut(BaseModel):
    id: str
    title: str
    status: JobStatus
    lines: list[str]
    progress: JobProgress | None
    error: str | None
    started_at: datetime
    finished_at: datetime | None
    cancellable: bool
    """POST /api/jobs/{id}/cancel stops it."""


class Job:
    """Call its methods from the event loop only, not from a worker thread."""

    def __init__(self, title: str, cancellable: bool) -> None:
        self.id = secrets.token_hex(8)
        self.title = title
        self.cancellable = cancellable
        self.status: JobStatus = "running"
        self.progress: JobProgress | None = None
        self.error: str | None = None
        self.started_at = datetime.now(UTC)
        self.finished_at: datetime | None = None
        self.task: asyncio.Task[None] | None = None
        self._lines: list[str] = []
        self._dropped = 0
        self._changed = asyncio.Event()

    @property
    def lines(self) -> list[str]:
        """The last MAX_LINES lines."""
        return list(self._lines)

    def out(self) -> JobOut:
        return JobOut(
            id=self.id,
            title=self.title,
            status=self.status,
            lines=self.lines,
            progress=self.progress,
            error=self.error,
            started_at=self.started_at,
            finished_at=self.finished_at,
            cancellable=self.cancellable and self.status == "running",
        )

    def log(self, line: str) -> None:
        self._lines.append(line.rstrip("\r\n"))
        excess = len(self._lines) - MAX_LINES
        if excess > 0:
            del self._lines[:excess]
            self._dropped += excess
        self._notify()

    def set_progress(self, fraction: float | None, text: str = "") -> None:
        if fraction is not None:
            fraction = min(max(fraction, 0.0), 1.0)
        self.progress = JobProgress(fraction=fraction, text=text)
        self._notify()

    def cancel(self) -> bool:
        """False if the job can't be stopped or has already finished."""
        if not self.cancellable or self.status != "running" or self.task is None:
            return False
        self.task.cancel()
        return True

    def finish(self, error: str | None = None) -> None:
        self.status = "failed" if error else "succeeded"
        self.error = error
        self.finished_at = datetime.now(UTC)
        self._notify()

    def _notify(self) -> None:
        # Wake whoever is waiting now; later waiters get a fresh event.
        self._changed.set()
        self._changed = asyncio.Event()

    async def events(self) -> AsyncIterator[str]:
        """SSE stream: the lines so far, then new `log` lines and `progress` updates,
        then a final `status`."""
        sent = 0  # counts every line ever logged, including dropped ones
        progress = None
        while True:
            changed = self._changed
            new = self._lines[max(sent - self._dropped, 0) :]
            sent = self._dropped + len(self._lines)
            latest = self.progress
            status, error = self.status, self.error
            for line in new:
                yield f"event: log\ndata: {json.dumps(line)}\n\n"
            if latest is not None and latest is not progress:
                progress = latest
                yield f"event: progress\ndata: {progress.model_dump_json()}\n\n"
            if status != "running":
                yield f"event: status\ndata: {json.dumps({'status': status, 'error': error})}\n\n"
                return
            await changed.wait()


JobBody = Callable[[Job], Awaitable[None]]


class JobManager:
    def __init__(self, finished: Callable[[Job], None] | None = None) -> None:
        self._jobs: dict[str, Job] = {}
        self._finished = finished
        """Told of every job that ends."""

    def start(self, title: str, body: JobBody, *, cancellable: bool = False) -> Job:
        """Run `body(job)` in the background."""
        job = Job(title, cancellable)

        async def run() -> None:
            await body(job)

        def done(task: asyncio.Task[None]) -> None:
            # A callback, so that a job cancelled before it first ran still finishes.
            if task.cancelled():
                job.finish("Cancelled")
            elif exc := task.exception():
                log.error("job %s (%s) failed", job.id, title, exc_info=exc)
                job.finish(str(exc) or exc.__class__.__name__)
            else:
                job.finish()
            if self._finished:
                self._finished(job)

        job.task = asyncio.create_task(run())
        job.task.add_done_callback(done)
        self._jobs[job.id] = job
        self._prune()
        return job

    def get(self, job_id: str) -> Job | None:
        return self._jobs.get(job_id)

    def list_jobs(self) -> list[Job]:
        """Newest first."""
        return list(reversed(self._jobs.values()))

    async def shutdown(self) -> None:
        tasks = [j.task for j in self._jobs.values() if j.status == "running" and j.task]
        for task in tasks:
            task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)

    def _prune(self) -> None:
        finished = [j.id for j in self._jobs.values() if j.status != "running"]
        for job_id in finished[:-KEEP_FINISHED]:
            del self._jobs[job_id]
