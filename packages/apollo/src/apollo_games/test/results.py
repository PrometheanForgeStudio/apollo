"""Saved results. Each suite runs as its own command, so results are kept on disk for `test report` to collect."""

import json
from pathlib import Path
from typing import List

from apollo_games.test.models import TestCase, TestConfig, TestJob, TestResult, TestStatus, TestType


def _results_file(config: TestConfig, suite: str) -> Path:
    return config.output_dir / "reports" / f"results_{suite}.json"


def save_results(config: TestConfig, job: TestJob) -> None:
    suite = job.type.removeprefix("run_")
    _results_file(config, suite).write_text(json.dumps([{
        "id": r.test_case.id, "name": r.test_case.name, "file_path": r.test_case.file_path,
        "test_type": r.test_case.test_type.value, "status": r.status.value,
        "duration_ms": r.duration_ms, "output": r.output, "error": r.error,
    } for r in job.results], indent=2))


def load_results(config: TestConfig) -> List[TestResult]:
    """Load the latest saved results of every suite."""
    results = []
    for suite in ("unit", "integration", "gameplay"):
        path = _results_file(config, suite)
        for d in json.loads(path.read_text()) if path.exists() else []:
            case = TestCase(id=d["id"], name=d["name"], file_path=d["file_path"],
                            test_type=TestType(d["test_type"]))
            results.append(TestResult(test_case=case, status=TestStatus(d["status"]),
                                           duration_ms=d["duration_ms"],
                                           output=d["output"], error=d["error"]))
    return results
