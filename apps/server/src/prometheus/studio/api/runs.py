"""Connected agents, commands, and runs with their log."""

from __future__ import annotations

import asyncio
import json
from collections.abc import AsyncIterator

from fastapi import APIRouter, HTTPException, Request, status
from fastapi.responses import StreamingResponse
from pydantic import BaseModel

from prometheus import audit
from prometheus.auth.deps import AdminUser, DbSession
from prometheus.studio import assets, commands, connected
from prometheus.studio.api.common import Active, Runs, StudioRoute, require_person
from prometheus.studio.runs import ACTIVE, RunStore

router = APIRouter(route_class=StudioRoute)


@router.get("/connected")
def get_connected(project: Active) -> list:
    return connected.integrations()


class CommandIn(BaseModel):
    command: list[str]
    values: dict[str, str | bool] = {}


@router.get("/commands")
def get_commands(project: Active, refresh: bool = False) -> dict:
    return commands.tree(project, refresh)


@router.post("/runs")
def start_command(
    body: CommandIn, project: Active, runs: Runs, me: AdminUser, db: DbSession
) -> dict:
    if body.values.get("allow_remote"):
        require_person(me)
    run = assets.start_command(runs, project, body.command, body.values)
    audit.record(db, me.user.username, "studio.command.run", run["title"][:200])
    return run


@router.get("/runs")
def list_runs(project: Active, runs: Runs, limit: int = 100) -> list:
    return [r for r in runs.all() if r["project"] == project.name][: max(1, min(limit, 500))]


def _run(runs: RunStore, run_id: str) -> dict:
    run = runs.get(run_id)
    if run is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "No such run")
    return run


@router.get("/runs/{run_id}")
def get_run(run_id: str, runs: Runs) -> dict:
    run = _run(runs, run_id)
    return {"run": runs.with_progress(run), "outputs": runs.outputs(run)}


@router.post("/runs/{run_id}/cancel")
def cancel_run(run_id: str, runs: Runs, me: AdminUser, db: DbSession) -> dict:
    run = runs.cancel(run_id)
    if run is None:
        raise HTTPException(status.HTTP_409_CONFLICT, "That run has already ended")
    audit.record(db, me.user.username, "studio.run.cancel", run["title"][:200])
    return run


@router.post("/runs/{run_id}/run-now")
def run_now(run_id: str, runs: Runs) -> dict:
    run = runs.run_now(run_id)
    if run is None:
        raise HTTPException(status.HTTP_409_CONFLICT, "That run isn't waiting")
    return run


@router.get("/runs/{run_id}/log", openapi_extra={"x-mcp": False})
async def stream_log(run_id: str, request: Request, runs: Runs) -> StreamingResponse:
    """Server-Sent Events: `log` (text as it is written), then `status` (the run)."""
    _run(runs, run_id)

    async def events() -> AsyncIterator[str]:
        offset = 0
        last = None
        while not await request.is_disconnected():
            run = runs.get(run_id)
            try:
                with runs.log_path(run_id).open("rb") as log:
                    log.seek(offset)
                    chunk = log.read(256 * 1024)
            except OSError:
                chunk = b""
            if chunk:
                offset += len(chunk)
                yield f"event: log\ndata: {json.dumps(chunk.decode('utf-8', 'replace'))}\n\n"
                continue
            if run != last:
                last = run
                yield f"event: status\ndata: {json.dumps(run)}\n\n"
            if run is None or run["status"] not in ACTIVE:
                return
            await asyncio.sleep(0.7)

    headers = {"Cache-Control": "no-cache", "X-Accel-Buffering": "no"}
    return StreamingResponse(events(), media_type="text/event-stream", headers=headers)
