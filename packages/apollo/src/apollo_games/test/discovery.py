"""Finding the tests there are to run."""

import re
from typing import List

from apollo_games.test.models import TestCase, TestConfig, TestType


def discover(config: TestConfig) -> List[TestCase]:
    """Discover test cases from test directories."""
    discovered = []

    # Python tests for the pipelines themselves (run as one suite).
    if config.python_test_dir.is_dir():
        discovered.append(TestCase(id="tools_python", name="tools/tests",
                                   test_type=TestType.UNIT,
                                   file_path=str(config.python_test_dir)))

    # Scene runners: *_runner.tscn prints "ok <label>" / "FAIL <label>" per
    # check and a "Results:" line, and exits non-zero on failure.
    for scene in sorted((config.godot_project_dir / "tests").glob("*_runner.tscn")):
        discovered.append(TestCase(id=scene.stem, name=scene.stem,
                                   test_type=TestType.INTEGRATION, file_path=str(scene)))

    for test_dir in config.test_dirs:
        if not test_dir.exists():
            continue

        # Find *_test.gd files
        for test_file in test_dir.rglob("*_test.gd"):
            # Parse for test functions
            content = test_file.read_text()
            # Simple regex for func test_*()
            functions = re.findall(r'func\s+(test_\w+)\s*\(', content)

            for func in functions:
                case = TestCase(
                    id=f"{test_file.stem}_{func}",
                    name=func,
                    test_type=TestType.UNIT,
                    file_path=str(test_file),
                    function_name=func,
                )
                discovered.append(case)

        # Find integration tests
        for test_file in test_dir.rglob("*_integration.gd"):
            content = test_file.read_text()
            functions = re.findall(r'func\s+(test_\w+)\s*\(', content)
            for func in functions:
                case = TestCase(
                    id=f"{test_file.stem}_{func}",
                    name=func,
                    test_type=TestType.INTEGRATION,
                    file_path=str(test_file),
                    function_name=func,
                    timeout_seconds=120.0,
                )
                discovered.append(case)

    return discovered
