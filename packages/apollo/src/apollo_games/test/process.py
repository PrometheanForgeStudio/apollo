"""Run one test command."""

import subprocess
import time
from datetime import datetime
from typing import List

from hephaestus.lib.paths import REPO_ROOT
from apollo_games.test.models import TestCase, TestResult, TestStatus


def run_process(case: TestCase, cmd: List[str]) -> TestResult:
    """Run one command; passed means it exited 0."""
    result = TestResult(test_case=case, started_at=datetime.now().isoformat())
    start = time.time()
    try:
        proc = subprocess.run(cmd, capture_output=True, text=True, cwd=REPO_ROOT())
        result.output, result.error = proc.stdout, proc.stderr
        result.status = TestStatus.PASSED if proc.returncode == 0 else TestStatus.FAILED
    except OSError as e:
        result.status, result.error = TestStatus.ERROR, str(e)
    result.duration_ms = (time.time() - start) * 1000
    result.completed_at = datetime.now().isoformat()
    return result
