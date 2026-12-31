"""Follow and cancel background jobs. Admins only."""

from fastapi import APIRouter, HTTPException, Request, status
from fastapi.responses import StreamingResponse

from prometheus.auth.deps import AdminUser
from prometheus.jobs import Job, JobManager, JobOut

SSE_HEADERS = {"Cache-Control": "no-cache", "X-Accel-Buffering": "no"}

router = APIRouter(prefix="/jobs", tags=["jobs"])


def _manager(request: Request) -> JobManager:
    return request.app.state.jobs


def _job(request: Request, job_id: str) -> Job:
    job = _manager(request).get(job_id)
    if job is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "No such job")
    return job


# Every handler is `async`: jobs belong to the event loop.
@router.get("", operation_id="listJobs")
async def list_jobs(request: Request, _: AdminUser) -> list[JobOut]:
    return [job.out() for job in _manager(request).list_jobs()]


@router.get("/{job_id}", operation_id="getJob")
async def get_job(job_id: str, request: Request, _: AdminUser) -> JobOut:
    return _job(request, job_id).out()


@router.get(
    "/{job_id}/events",
    operation_id="streamJobEvents",
    response_class=StreamingResponse,
    openapi_extra={"x-mcp": False},
    responses={200: {"content": {"text/event-stream": {}}}},
)
async def stream_job_events(job_id: str, request: Request, _: AdminUser) -> StreamingResponse:
    """Server-Sent Events: `log` (one line, a JSON string), `progress` (a JobProgress)
    and a final `status`."""
    events = _job(request, job_id).events()
    return StreamingResponse(events, media_type="text/event-stream", headers=SSE_HEADERS)


@router.post("/{job_id}/cancel", operation_id="cancelJob", status_code=status.HTTP_202_ACCEPTED)
async def cancel_job(job_id: str, request: Request, _: AdminUser) -> None:
    """Stop a job that says it's `cancellable`. It ends as failed, with "Cancelled"."""
    if not _job(request, job_id).cancel():
        raise HTTPException(status.HTTP_409_CONFLICT, "This job can't be stopped")
