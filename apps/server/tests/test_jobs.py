import asyncio
import json
import time

from fastapi.testclient import TestClient

from prometheus import jobs
from prometheus.jobs import Job, JobBody


def start(client: TestClient, body: JobBody, **options: bool) -> Job:
    async def run() -> Job:
        return client.app.state.jobs.start("Test job", body, **options)

    return client.portal.call(run)


def finished(client: TestClient, job: Job) -> dict:
    for _ in range(200):
        out = client.get(f"/api/jobs/{job.id}").json()
        if out["status"] != "running":
            return out
        time.sleep(0.01)
    raise AssertionError("the job did not finish")


async def forever(job: Job) -> None:
    await asyncio.Event().wait()


def test_stream_reports_lines_progress_and_status(admin: TestClient) -> None:
    async def body(job: Job) -> None:
        job.log("one\n")
        await asyncio.sleep(0.05)
        job.set_progress(2, "half way")
        job.log("two")

    job = start(admin, body)
    res = admin.get(f"/api/jobs/{job.id}/events")  # ends when the job does
    assert res.headers["content-type"].startswith("text/event-stream")
    events = [block.split("\ndata: ") for block in res.text.strip().split("\n\n")]
    assert [(name.removeprefix("event: "), json.loads(data)) for name, data in events] == [
        ("log", "one"),
        ("log", "two"),
        ("progress", {"fraction": 1.0, "text": "half way"}),
        ("status", {"status": "succeeded", "error": None}),
    ]
    assert [j["id"] for j in admin.get("/api/jobs").json()] == [job.id]


def test_a_raising_body_fails_the_job(admin: TestClient) -> None:
    async def body(job: Job) -> None:
        raise RuntimeError("disk full")

    out = finished(admin, start(admin, body))
    assert (out["status"], out["error"]) == ("failed", "disk full")


def test_cancel(admin: TestClient) -> None:
    job = start(admin, forever, cancellable=True)
    assert admin.post(f"/api/jobs/{job.id}/cancel").status_code == 202
    assert finished(admin, job)["error"] == "Cancelled"
    assert admin.post(f"/api/jobs/{job.id}/cancel").status_code == 409

    stubborn = start(admin, forever)
    assert admin.post(f"/api/jobs/{stubborn.id}/cancel").status_code == 409
    assert admin.get("/api/jobs/nope").status_code == 404


def test_old_lines_and_jobs_are_dropped(admin: TestClient, monkeypatch) -> None:
    monkeypatch.setattr(jobs, "MAX_LINES", 3)
    monkeypatch.setattr(jobs, "KEEP_FINISHED", 1)

    async def body(job: Job) -> None:
        for n in range(5):
            job.log(str(n))

    first = start(admin, body)
    assert finished(admin, first)["lines"] == ["2", "3", "4"]
    second = start(admin, body)
    finished(admin, second)
    third = start(admin, body)
    assert [j["id"] for j in admin.get("/api/jobs").json()] == [third.id, second.id]
