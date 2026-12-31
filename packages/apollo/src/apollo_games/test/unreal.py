"""Unreal's C++ automation tests."""

import json
import shutil
from pathlib import Path
from typing import List

from apollo_games.test.models import TestCase, TestConfig, TestResult, TestStatus, TestType
from apollo_games.test.process import run_process


def run_tests(config: TestConfig, test_type: TestType, in_game: bool) -> List[TestResult]:
    """Run the project's C++ automation tests. in_game: in a running game, with real key presses."""
    from tools.unreal.runner import find_editor, project_file, wait_for_turn

    project = project_file(config.unreal_project_dir)
    wait_for_turn(project)
    report = config.output_dir / ("unreal_game" if in_game else "unreal")
    shutil.rmtree(report, ignore_errors=True)  # an old report must not pass for this run's
    tests = Path(project).stem  # Unreal names a project's automation tests after its .uproject
    case = TestCase(id="unreal", name=tests, test_type=test_type, file_path=str(project))
    run = run_process(case, [
        str(find_editor()), str(project), f"-ExecCmds=t.MaxFPS 60, Automation RunTests {tests}",
        "-TestExit=Automation Test Queue Empty", f"-ReportExportPath={report}", "-unattended", "-nullrhi",
        "-nosound", "-nosplash", "-stdout", *(["-game"] if in_game else [])])
    index = report / "index.json"
    tests = json.loads(index.read_text(encoding="utf-8-sig")).get("tests", []) if index.exists() else []
    if not tests:
        run.status, run.error = TestStatus.ERROR, f"Unreal ran no tests\n{run.output[-2000:]}"
        return [run]
    results = []
    for test in tests:
        passed = test.get("state") == "Success"
        errors = [e["event"]["message"] for e in test.get("entries", []) if e["event"]["type"] == "Error"]
        results.append(TestResult(
            test_case=TestCase(id=test["fullTestPath"], name=test["fullTestPath"], test_type=test_type,
                               file_path=str(project)),
            status=TestStatus.PASSED if passed else TestStatus.FAILED,
            duration_ms=test.get("duration", 0) * 1000,
            error="" if passed else "; ".join(errors) or str(test.get("state"))))
    return results
