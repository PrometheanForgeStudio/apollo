"""Godot headless tests: test scripts, scene runners, prototype self-tests and the tools' own suite."""

import re
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path
from typing import List

from hephaestus.lib.paths import REPO_ROOT
from apollo_games.test.models import TestCase, TestConfig, TestResult, TestStatus, TestType
from apollo_games.test.process import run_process


def run_tests(config: TestConfig, cases: List[TestCase], test_type: TestType,
              filter_tags: List[str] = None) -> List[TestResult]:
    """Run Godot headless tests."""
    results = []

    # Filter test cases
    cases = [tc for tc in cases if tc.test_type == test_type]
    if filter_tags:
        cases = [tc for tc in cases if any(tag in tc.tags for tag in filter_tags)]

    for case in cases:
        if case.file_path.endswith("_runner.tscn"):
            results.extend(_run_scene_runner(config, case))
            continue
        if not case.file_path.endswith(".gd"):
            results.append(_run_python_suite(case))
            continue
        result = TestResult(test_case=case)
        result.started_at = datetime.now().isoformat()
        result.status = TestStatus.RUNNING

        # Run Godot with specific test
        cmd = [
            config.godot_executable,
            "--headless",
            "--path", str(config.godot_project_dir),
            "--script", case.file_path,
            "--", "--test", case.function_name
        ]

        try:
            start = time.time()
            proc = subprocess.run(cmd, capture_output=True, text=True)
            result.duration_ms = (time.time() - start) * 1000
            result.output = proc.stdout
            result.error = proc.stderr

            if proc.returncode == 0:
                result.status = TestStatus.PASSED
            else:
                result.status = TestStatus.FAILED

        except Exception as e:
            result.status = TestStatus.ERROR
            result.error = str(e)

        result.completed_at = datetime.now().isoformat()
        results.append(result)

    return results


def _run_python_suite(case: TestCase) -> TestResult:
    # -t: import as tools.tests.*, so "tools" resolves to this checkout.
    return run_process(case, [
        sys.executable, "-m", "unittest", "discover", "-s", case.file_path, "-t", str(REPO_ROOT())])


def _run_scene_runner(config: TestConfig, case: TestCase) -> List[TestResult]:
    """Run a test scene and return one result per check it printed."""
    scene = Path(case.file_path).relative_to(config.godot_project_dir)
    run = run_process(case, [
        config.godot_executable, "--headless",
        "--path", str(config.godot_project_dir), f"res://{scene.as_posix()}"])

    results = []
    for status, pattern, text in (
            (TestStatus.PASSED, r"^\s*ok\s+(.+)$", run.output),
            (TestStatus.FAILED, r"\bFAIL (.+)$", run.error)):
        for label in re.findall(pattern, text, re.MULTILINE):
            check = TestCase(id=f"{case.id}:{label}", name=label.strip(),
                             test_type=case.test_type, file_path=case.file_path)
            results.append(TestResult(test_case=check, status=status,
                                      error="" if status == TestStatus.PASSED else label))
    totals = re.search(r"^Results: (\d+) passed, (\d+) failed", run.output, re.MULTILINE)
    finished = totals is not None and int(totals[1]) + int(totals[2]) > 0
    if "SCRIPT ERROR" in run.error:
        finished = False  # checks after the error may have been skipped
    any_failed = any(r.status == TestStatus.FAILED for r in results)
    if not finished or (run.status != TestStatus.PASSED and not any_failed):
        # Crashed, never reached the end, or failed without naming a check.
        run.status = TestStatus.ERROR
        run.error = f"test scene did not finish cleanly\n{run.error[-2000:]}"
        results.append(run)
    return results


def run_selftests(config: TestConfig) -> List[TestResult]:
    """Run the tests that need a running game (Godot: prototypes with --selftest)."""
    results = []

    for proto_dir in config.godot_project_dir.parent.glob("prototypes/*"):
        if not proto_dir.is_dir():
            continue

        # Prototypes that answer `-- --selftest` handle it in their main scene.
        main_script = proto_dir / "scenes/main.gd"
        if not main_script.exists() or "--selftest" not in main_script.read_text():
            continue
        case = TestCase(id=f"selftest_{proto_dir.name}", name=proto_dir.name,
                        test_type=TestType.GAMEPLAY, file_path=str(proto_dir))
        result = run_process(case, [
            config.godot_executable, "--headless", "--path", str(proto_dir),
            "--", "--selftest"])
        # Not every prototype turns a failed check into an exit code.
        if "[selftest]" not in result.output:
            result.status = TestStatus.ERROR
            result.error = f"no self-test output\n{result.error[-2000:]}"
        elif re.search(r"^\[selftest\] FAIL", result.output, re.MULTILINE):
            result.status = TestStatus.FAILED
        results.append(result)

    return results
