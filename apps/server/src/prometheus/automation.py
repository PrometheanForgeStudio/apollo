"""Triggers: a schedule or a webhook that runs one of the features' actions as a job.

A feature offers actions (see prometheus.features); an admin makes triggers for them.
A run acts as the admin who made the trigger, and stops working if they stop being one.
Schedules are cron expressions in the server's local time, checked while it runs: runs
missed while it was down are not made up.
"""

from __future__ import annotations

import asyncio
import logging
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from datetime import datetime

from croniter import croniter
from fastapi import FastAPI
from sqlmodel import Session, col, select

from prometheus.db.models import Trigger, User, utcnow
from prometheus.jobs import Job
from prometheus.tooling import ToolContext

log = logging.getLogger(__name__)

TICK = 20
"""Seconds between looks at the schedules; less than the minute cron counts in."""


@dataclass(frozen=True)
class Action:
    id: str
    """The web UI names it from `automation.actions.<id>` in the settings translations."""
    run: Callable[[FastAPI, ToolContext, str, Job], Awaitable[None]]
    """`(app, who, prompt, job)`. Raise to fail the run."""
    needs_prompt: bool = False


class CannotRunError(Exception):
    pass


class Runner:
    def __init__(self, app: FastAPI) -> None:
        self.app = app
        self._running: dict[int, Job] = {}
        self._fired: dict[int, datetime] = {}

    def running(self, trigger_id: int) -> bool:
        job = self._running.get(trigger_id)
        return job is not None and job.status == "running"

    def fire(self, trigger_id: int) -> Job:
        """Start a run. Call from the event loop."""
        with Session(self.app.state.db.engine) as db:
            trigger = db.get(Trigger, trigger_id)
            user = db.get(User, trigger.user_id) if trigger else None
            action = self.app.state.actions.get(trigger.action) if trigger else None
            if trigger is None or user is None or not user.is_admin:
                raise CannotRunError("The trigger's owner isn't an admin any more")
            if action is None:
                raise CannotRunError("That action's feature is off")
            if self.running(trigger_id):
                raise CannotRunError("It is still running")
            data_dir = self.app.state.settings.data_dir
            context = ToolContext(self.app.state.db.engine, user.id, user.username, data_dir)
            name, prompt = trigger.name, trigger.prompt
            trigger.last_run_at = utcnow()
            trigger.last_status, trigger.last_error = "running", None
            db.add(trigger)
            db.commit()

        async def body(job: Job) -> None:
            try:
                await action.run(self.app, context, prompt, job)
            except BaseException as exc:
                self._record(trigger_id, "failed", str(exc) or exc.__class__.__name__)
                raise
            self._record(trigger_id, "succeeded", None)

        job = self.app.state.jobs.start(name, body, cancellable=True)
        self._running[trigger_id] = job
        return job

    def _record(self, trigger_id: int, status: str, error: str | None) -> None:
        with Session(self.app.state.db.engine) as db:
            if trigger := db.get(Trigger, trigger_id):
                trigger.last_status, trigger.last_error = status, error and error[:500]
                db.add(trigger)
                db.commit()

    def tick(self, now: datetime) -> None:
        """Fire what is due in `now`'s minute, once."""
        minute = now.replace(second=0, microsecond=0)
        query = select(Trigger.id, Trigger.cron).where(
            col(Trigger.enabled), col(Trigger.cron).is_not(None)
        )
        with Session(self.app.state.db.engine) as db:
            due = [i for i, cron in db.exec(query).all() if croniter.match(cron, minute)]
        for trigger_id in due:
            if self._fired.get(trigger_id) == minute:
                continue
            self._fired[trigger_id] = minute
            try:
                self.fire(trigger_id)
            except CannotRunError as exc:
                self._record(trigger_id, "failed", str(exc))

    async def watch(self) -> None:
        while True:
            try:
                self.tick(datetime.now())
            except Exception:
                log.exception("couldn't run the schedules")
            await asyncio.sleep(TICK)
