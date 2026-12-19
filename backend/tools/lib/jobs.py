"""Shared job outcome rules, so a command never exits 0 for work it did not do."""

from typing import Any, Iterable

NOT_IMPLEMENTED = "not_implemented"


def record_failure(job: Any, exc: Exception) -> None:
    """Mark a job failed (or not implemented) and say so on stdout."""
    if isinstance(exc, NotImplementedError):
        job.status = NOT_IMPLEMENTED
        print(f"  ✗ {job.id}: not implemented: {exc}")
    else:
        job.status = "failed"
        print(f"  ✗ {job.id}: {exc}")
    job.error = str(exc)


def batch_exit_code(jobs: Iterable[Any]) -> int:
    """0 only when every job in the batch completed."""
    jobs = list(jobs)
    bad = [j for j in jobs if j.status != "completed"]
    print(f"Batch: {len(jobs) - len(bad)}/{len(jobs)} jobs completed")
    for job in bad:
        print(f"  ✗ {job.id} [{job.status}] {job.error or ''}".rstrip())
    return 1 if bad or not jobs else 0
