"""
Testing/QA Pipeline for Apollo.

Handles:
1. Headless playtests (Godot --headless, Unreal -game)
2. Regression suite (unit, integration, gameplay)
3. Performance benchmarks (frame time, memory, load times)
4. Crash reporting (automated capture, minidumps, logs)
5. CI/CD integration (GitHub Actions, GitLab CI)
6. Test reporting (JUnit XML, Allure, HTML)
7. Playtest analytics (heatmaps, progression, balance)

Output: test results, reports, coverage data
"""

import json
import re
import subprocess
import sys
import shutil
import time
from pathlib import Path
from dataclasses import dataclass, asdict, field
from typing import Optional, List, Dict, Any
from datetime import datetime
from enum import Enum
from xml.sax.saxutils import escape, quoteattr

from tools.lib.jobs import batch_exit_code, record_failure
from tools.lib.paths import get_path


@dataclass
class TestConfig:
    godot_project_dir: Path = field(default_factory=lambda: get_path("godot_game"))
    unreal_project_dir: Path = field(default_factory=lambda: get_path("unreal_game"))
    output_dir: Path = field(default_factory=lambda: get_path("builds") / "test_results")

    godot_executable: str = "godot"
    python_test_dir: Path = field(default_factory=lambda: get_path("manifests").parent / "tests")

    # Test discovery
    test_dirs: List[Path] = field(default_factory=lambda: [
        get_path("godot_game") / "tests",
        get_path("godot_prototypes"),
    ])

    # Performance thresholds
    max_frame_ms: float = 16.67
    max_memory_mb: int = 12288
    max_load_time_s: float = 10.0

    def __post_init__(self):
        self.output_dir.mkdir(parents=True, exist_ok=True)
        (self.output_dir / "unit").mkdir(exist_ok=True)
        (self.output_dir / "integration").mkdir(exist_ok=True)
        (self.output_dir / "performance").mkdir(exist_ok=True)
        (self.output_dir / "playtest").mkdir(exist_ok=True)
        (self.output_dir / "crash_dumps").mkdir(exist_ok=True)
        (self.output_dir / "reports").mkdir(exist_ok=True)


class TestType(Enum):
    UNIT = "unit"
    INTEGRATION = "integration"
    GAMEPLAY = "gameplay"
    PERFORMANCE = "performance"
    SMOKE = "smoke"
    REGRESSION = "regression"
    PLAYTEST = "playtest"
    STRESS = "stress"


class TestStatus(Enum):
    PENDING = "pending"
    RUNNING = "running"
    PASSED = "passed"
    FAILED = "failed"
    SKIPPED = "skipped"
    ERROR = "error"
    TIMEOUT = "timeout"


@dataclass
class TestCase:
    id: str
    name: str
    test_type: TestType
    file_path: str
    function_name: str = ""
    tags: List[str] = field(default_factory=list)
    timeout_seconds: float = 60.0
    requires_gpu: bool = False
    requires_network: bool = False
    skip_ci: bool = False


@dataclass
class TestResult:
    test_case: TestCase
    status: TestStatus = TestStatus.PENDING
    duration_ms: float = 0.0
    output: str = ""
    error: str = ""
    assertions: int = 0
    failed_assertions: List[Dict[str, Any]] = field(default_factory=list)
    metrics: Dict[str, Any] = field(default_factory=dict)
    started_at: str = ""
    completed_at: str = ""


@dataclass
class PerformanceBenchmark:
    id: str
    name: str
    scene: str
    duration_seconds: float = 30.0

    # Results
    avg_frame_ms: float = 0.0
    min_frame_ms: float = 0.0
    max_frame_ms: float = 0.0
    p50_frame_ms: float = 0.0
    p95_frame_ms: float = 0.0
    p99_frame_ms: float = 0.0

    avg_fps: float = 0.0
    min_fps: float = 0.0

    memory_mb: float = 0.0
    vram_mb: float = 0.0
    draw_calls: int = 0
    triangles: int = 0

    load_time_ms: float = 0.0

    passed: bool = True
    violations: List[str] = field(default_factory=list)


@dataclass
class PlaytestSession:
    id: str
    name: str
    level: str
    player_count: int = 1
    duration_seconds: float = 300.0

    # Metrics
    completion_rate: float = 0.0
    avg_completion_time: float = 0.0
    avg_deaths: float = 0.0
    quit_rate: float = 0.0

    # Heatmaps
    death_heatmap: Dict[str, int] = field(default_factory=dict)
    visit_heatmap: Dict[str, int] = field(default_factory=dict)
    progression_funnel: List[Dict[str, Any]] = field(default_factory=list)

    # Feedback
    fun_rating: float = 0.0
    difficulty_rating: float = 0.0
    clarity_rating: float = 0.0


@dataclass
class TestJob:
    id: str
    type: str  # "discover", "run_unit", "run_integration", "run_gameplay", "benchmark", "playtest", "stress", "report"
    name: str = ""
    test_cases: List[TestCase] = field(default_factory=list)
    benchmark: Optional[PerformanceBenchmark] = None
    playtest: Optional[PlaytestSession] = None
    config_overrides: Dict[str, Any] = field(default_factory=dict)
    status: str = "pending"
    started_at: Optional[str] = None
    completed_at: Optional[str] = None
    error: Optional[str] = None
    results: List[TestResult] = field(default_factory=list)
    timings: Dict[str, float] = field(default_factory=dict)
    summary: Dict[str, Any] = field(default_factory=dict)


SUITE_JOB_TYPES = ("run_unit", "unit", "run_integration", "integration", "run_gameplay", "gameplay")


class TestPipeline:
    def __init__(self, config: TestConfig):
        self.config = config
        self.jobs: List[TestJob] = []
        self.test_cases: List[TestCase] = []
        self.results: List[TestResult] = []
        self.benchmarks: Dict[str, PerformanceBenchmark] = {}
        self.playtests: Dict[str, PlaytestSession] = {}

    def add_job(self, job: TestJob):
        self.jobs.append(job)

    def discover_tests(self, job: TestJob) -> List[TestCase]:
        """Discover test cases from test directories."""
        discovered = []

        # Python tests for the pipelines themselves (run as one suite).
        if self.config.python_test_dir.is_dir():
            discovered.append(TestCase(id="tools_python", name="tools/tests",
                                       test_type=TestType.UNIT,
                                       file_path=str(self.config.python_test_dir)))

        # Scene runners: *_runner.tscn prints "ok <label>" / "FAIL <label>" per
        # check and a "Results:" line, and exits non-zero on failure.
        for scene in sorted((self.config.godot_project_dir / "tests").glob("*_runner.tscn")):
            discovered.append(TestCase(id=scene.stem, name=scene.stem,
                                       test_type=TestType.INTEGRATION, file_path=str(scene)))

        for test_dir in self.config.test_dirs:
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

        self.test_cases = discovered
        print(f"Discovered {len(discovered)} test cases")

        return discovered

    def run_godot_tests(self, test_type: TestType, filter_tags: List[str] = None) -> List[TestResult]:
        """Run Godot headless tests."""
        results = []

        # Filter test cases
        cases = [tc for tc in self.test_cases if tc.test_type == test_type]
        if filter_tags:
            cases = [tc for tc in cases if any(tag in tc.tags for tag in filter_tags)]

        for case in cases:
            if case.file_path.endswith("_runner.tscn"):
                results.extend(self._run_scene_runner(case))
                continue
            if not case.file_path.endswith(".gd"):
                results.append(self._run_python_suite(case))
                continue
            result = TestResult(test_case=case)
            result.started_at = datetime.now().isoformat()
            result.status = TestStatus.RUNNING

            # Run Godot with specific test
            cmd = [
                self.config.godot_executable,
                "--headless",
                "--path", str(self.config.godot_project_dir),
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

    def _run_process(self, case: TestCase, cmd: List[str]) -> TestResult:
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

    def _run_python_suite(self, case: TestCase) -> TestResult:
        # -t: import as tools.tests.*, so "tools" resolves to this checkout.
        return self._run_process(case, [
            sys.executable, "-m", "unittest", "discover", "-s", case.file_path, "-t", str(REPO_ROOT())])

    def _run_scene_runner(self, case: TestCase) -> List[TestResult]:
        """Run a test scene and return one result per check it printed."""
        scene = Path(case.file_path).relative_to(self.config.godot_project_dir)
        run = self._run_process(case, [
            self.config.godot_executable, "--headless",
            "--path", str(self.config.godot_project_dir), f"res://{scene.as_posix()}"])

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

    def run_unit_tests(self, job: TestJob) -> List[TestResult]:
        results = self.run_godot_tests(TestType.UNIT)
        self.results.extend(results)
        return results

    def run_unreal_tests(self, test_type: TestType, in_game: bool) -> List[TestResult]:
        """Run the project's C++ automation tests. in_game: in a running game, with real key presses."""
        from tools.unreal.runner import find_editor, project_file, wait_for_turn

        project = project_file(self.config.unreal_project_dir)
        wait_for_turn(project)
        report = self.config.output_dir / ("unreal_game" if in_game else "unreal")
        shutil.rmtree(report, ignore_errors=True)  # an old report must not pass for this run's
        tests = Path(project).stem  # Unreal names a project's automation tests after its .uproject
        case = TestCase(id="unreal", name=tests, test_type=test_type, file_path=str(project))
        run = self._run_process(case, [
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

    def run_integration_tests(self, job: TestJob) -> List[TestResult]:
        if job.config_overrides.get("engine") == "godot":
            results = self.run_godot_tests(TestType.INTEGRATION)
        else:
            results = self.run_unreal_tests(TestType.INTEGRATION, in_game=False)
        self.results.extend(results)
        return results

    def run_gameplay_tests(self, job: TestJob) -> List[TestResult]:
        """Run the tests that need a running game (Godot: prototypes with --selftest)."""
        if job.config_overrides.get("engine") != "godot":
            results = self.run_unreal_tests(TestType.GAMEPLAY, in_game=True)
            self.results.extend(results)
            return results
        results = []

        for proto_dir in self.config.godot_project_dir.parent.glob("prototypes/*"):
            if not proto_dir.is_dir():
                continue

            # Prototypes that answer `-- --selftest` handle it in their main scene.
            main_script = proto_dir / "scenes/main.gd"
            if not main_script.exists() or "--selftest" not in main_script.read_text():
                continue
            case = TestCase(id=f"selftest_{proto_dir.name}", name=proto_dir.name,
                            test_type=TestType.GAMEPLAY, file_path=str(proto_dir))
            result = self._run_process(case, [
                self.config.godot_executable, "--headless", "--path", str(proto_dir),
                "--", "--selftest"])
            # Not every prototype turns a failed check into an exit code.
            if "[selftest]" not in result.output:
                result.status = TestStatus.ERROR
                result.error = f"no self-test output\n{result.error[-2000:]}"
            elif re.search(r"^\[selftest\] FAIL", result.output, re.MULTILINE):
                result.status = TestStatus.FAILED
            results.append(result)

        self.results.extend(results)
        return results

    def run_benchmark(self, job: TestJob) -> PerformanceBenchmark:
        bench = job.benchmark or PerformanceBenchmark(
            id=job.id,
            name=job.name or job.id,
            scene=job.config_overrides.get("scene", ""),
            duration_seconds=job.config_overrides.get("duration", 30.0),
        )

        raise NotImplementedError(f"benchmarking {bench.scene or 'a scene'}: no frame data is captured yet")

    def run_playtest(self, job: TestJob) -> PlaytestSession:
        session = job.playtest or PlaytestSession(
            id=job.id,
            name=job.name or job.id,
            level=job.config_overrides.get("level", ""),
            player_count=job.config_overrides.get("players", 1),
            duration_seconds=job.config_overrides.get("duration", 300.0),
        )

        raise NotImplementedError(f"automated playtest of {session.level or 'a level'}")

    def run_stress_test(self, job: TestJob) -> List[TestResult]:
        """Run stress tests (many entities, long duration)."""
        raise NotImplementedError("stress tests")

    # Each suite runs as its own command, so results are kept on disk for
    # `test report` to collect.
    def _results_file(self, suite: str) -> Path:
        return self.config.output_dir / "reports" / f"results_{suite}.json"

    def _save_results(self, job: TestJob) -> None:
        suite = job.type.removeprefix("run_")
        self._results_file(suite).write_text(json.dumps([{
            "id": r.test_case.id, "name": r.test_case.name, "file_path": r.test_case.file_path,
            "test_type": r.test_case.test_type.value, "status": r.status.value,
            "duration_ms": r.duration_ms, "output": r.output, "error": r.error,
        } for r in job.results], indent=2))

    def load_results(self) -> None:
        """Load the latest saved results of every suite."""
        self.results = []
        for suite in ("unit", "integration", "gameplay"):
            path = self._results_file(suite)
            for d in json.loads(path.read_text()) if path.exists() else []:
                case = TestCase(id=d["id"], name=d["name"], file_path=d["file_path"],
                                test_type=TestType(d["test_type"]))
                self.results.append(TestResult(test_case=case, status=TestStatus(d["status"]),
                                               duration_ms=d["duration_ms"],
                                               output=d["output"], error=d["error"]))

    def generate_junit_xml(self, job: TestJob) -> Path:
        """Generate JUnit XML report for CI."""
        out_path = self.config.output_dir / "reports" / f"junit_{datetime.now().strftime('%Y%m%d_%H%M%S')}.xml"

        xml_lines = ['<?xml version="1.0" encoding="UTF-8"?>']
        xml_lines.append(f'<testsuites name="Apollo" timestamp="{datetime.now().isoformat()}">')

        # Group by test type
        by_type: Dict[TestType, List[TestResult]] = {}
        for result in self.results:
            by_type.setdefault(result.test_case.test_type, []).append(result)

        for test_type, type_results in by_type.items():
            xml_lines.append(f'  <testsuite name="{test_type.value}" tests="{len(type_results)}">')
            for result in type_results:
                xml_lines.append(f'    <testcase name={quoteattr(result.test_case.name)} classname={quoteattr(result.test_case.file_path)} time="{result.duration_ms/1000:.3f}">')
                if result.status == TestStatus.FAILED:
                    xml_lines.append(f'      <failure message="Test failed">{escape(result.error)}</failure>')
                elif result.status == TestStatus.ERROR:
                    xml_lines.append(f'      <error message="Test error">{escape(result.error)}</error>')
                elif result.status == TestStatus.TIMEOUT:
                    xml_lines.append(f'      <failure message="Timeout">Test timed out after {result.test_case.timeout_seconds}s</failure>')
                elif result.status == TestStatus.SKIPPED:
                    xml_lines.append(f'      <skipped/>')
                xml_lines.append('    </testcase>')
            xml_lines.append('  </testsuite>')

        xml_lines.append('</testsuites>')
        out_path.write_text("\n".join(xml_lines))

        return out_path

    def generate_html_report(self, job: TestJob) -> Path:
        """Generate HTML test report."""
        out_path = self.config.output_dir / "reports" / f"test_report_{datetime.now().strftime('%Y%m%d_%H%M%S')}.html"

        passed = sum(1 for r in self.results if r.status == TestStatus.PASSED)
        failed = sum(1 for r in self.results if r.status == TestStatus.FAILED)
        errors = sum(1 for r in self.results if r.status == TestStatus.ERROR)
        skipped = sum(1 for r in self.results if r.status == TestStatus.SKIPPED)
        total = len(self.results)

        html = f"""<!DOCTYPE html>
<html>
<head>
    <title>Apollo - Test Report</title>
    <style>
        body {{ font-family: system-ui; margin: 2rem; }}
        .summary {{ display: flex; gap: 1rem; margin-bottom: 2rem; }}
        .card {{ padding: 1rem; border-radius: 8px; color: white; min-width: 120px; }}
        .passed {{ background: #27ae60; }}
        .failed {{ background: #c0392b; }}
        .error {{ background: #e74c3c; }}
        .skipped {{ background: #f39c12; }}
        .total {{ background: #2c3e50; }}
        table {{ border-collapse: collapse; width: 100%; }}
        th, td {{ padding: 0.5rem; text-align: left; border-bottom: 1px solid #ddd; }}
        th {{ background: #f8f9fa; }}
        .status-passed {{ color: #27ae60; }}
        .status-failed {{ color: #c0392b; }}
        .status-error {{ color: #e74c3c; }}
        .status-skipped {{ color: #f39c12; }}
    </style>
</head>
<body>
    <h1>Apollo - Test Report</h1>
    <p>Generated: {datetime.now().isoformat()}</p>

    <div class="summary">
        <div class="card total">Total: {total}</div>
        <div class="card passed">Passed: {passed}</div>
        <div class="card failed">Failed: {failed}</div>
        <div class="card error">Errors: {errors}</div>
        <div class="card skipped">Skipped: {skipped}</div>
    </div>

    <h2>Test Results</h2>
    <table>
        <thead>
            <tr><th>Test</th><th>Type</th><th>Status</th><th>Duration (ms)</th><th>Output</th></tr>
        </thead>
        <tbody>
"""

        for result in self.results:
            status_class = f"status-{result.status.value.lower()}"
            output_preview = (result.output[:200] + "...") if len(result.output) > 200 else result.output
            output_preview = output_preview.replace("<", "&lt;").replace(">", "&gt;")
            html += f"""
            <tr>
                <td>{result.test_case.name}</td>
                <td>{result.test_case.test_type.value}</td>
                <td class="{status_class}">{result.status.value.upper()}</td>
                <td>{result.duration_ms:.1f}</td>
                <td><pre>{output_preview}</pre></td>
            </tr>"""

        html += """
        </tbody>
    </table>
</body>
</html>"""

        out_path.write_text(html)
        return out_path

    def run_job(self, job: TestJob) -> TestJob:
        job.status = "running"
        job.started_at = datetime.now().isoformat()

        try:
            if job.type == "discover":
                self.discover_tests(job)
            elif job.type in ("run_unit", "unit"):
                if not self.test_cases:
                    self.discover_tests(TestJob(id="discover", type="discover"))
                job.results = self.run_unit_tests(job)
            elif job.type in ("run_integration", "integration"):
                if not self.test_cases:
                    self.discover_tests(TestJob(id="discover", type="discover"))
                job.results = self.run_integration_tests(job)
            elif job.type in ("run_gameplay", "gameplay"):
                job.results = self.run_gameplay_tests(job)
            elif job.type == "benchmark":
                self.run_benchmark(job)
            elif job.type == "playtest":
                self.run_playtest(job)
            elif job.type == "stress":
                job.results = self.run_stress_test(job)
            elif job.type == "report":
                self.generate_junit_xml(job)
                self.generate_html_report(job)
            else:
                raise ValueError(f"Unknown job type: {job.type}")

            # Compute summary
            job.summary = {
                "total": len(job.results),
                "passed": sum(1 for r in job.results if r.status == TestStatus.PASSED),
                "failed": sum(1 for r in job.results if r.status == TestStatus.FAILED),
                "errors": sum(1 for r in job.results if r.status == TestStatus.ERROR),
                "skipped": sum(1 for r in job.results if r.status == TestStatus.SKIPPED),
                "timeout": sum(1 for r in job.results if r.status == TestStatus.TIMEOUT),
            }

            if job.type in SUITE_JOB_TYPES:
                self._save_results(job)
                if not job.results:
                    raise RuntimeError("no tests found, so nothing was checked")
                not_passed = [r for r in job.results if r.status != TestStatus.PASSED]
                if not_passed:
                    raise RuntimeError(f"{len(not_passed)} of {len(job.results)} tests did not pass: "
                                       + "; ".join(r.test_case.name for r in not_passed))

            job.status = "completed"
            job.completed_at = datetime.now().isoformat()

        except Exception as e:
            record_failure(job, e)
            job.completed_at = datetime.now().isoformat()

        return job

    def run_batch(self, manifest_path: Path):
        with open(manifest_path) as f:
            manifest = json.load(f)

        for item in manifest.get("jobs", []):
            job = TestJob(
                id=item["id"],
                type=item["type"],
                config_overrides={**item.get("config", {}), **item.get("config_overrides", {})},
            )
            if "test_cases" in item:
                job.test_cases = [TestCase(**tc) for tc in item["test_cases"]]
            if "benchmark" in item:
                job.benchmark = PerformanceBenchmark(**item["benchmark"])
            if "playtest" in item:
                job.playtest = PlaytestSession(**item["playtest"])
            self.add_job(job)

        for job in self.jobs:
            if job.status == "pending":
                self.run_job(job)

        self.generate_report()

    def generate_report(self):
        report_path = self.config.output_dir / f"test_report_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
        report = {
            "timestamp": datetime.now().isoformat(),
            "test_cases": len(self.test_cases),
            "results": len(self.results),
            "benchmarks": len(self.benchmarks),
            "playtests": len(self.playtests),
            "summary": {
                "total": len(self.results),
                "passed": sum(1 for r in self.results if r.status == TestStatus.PASSED),
                "failed": sum(1 for r in self.results if r.status == TestStatus.FAILED),
                "errors": sum(1 for r in self.results if r.status == TestStatus.ERROR),
                "skipped": sum(1 for r in self.results if r.status == TestStatus.SKIPPED),
            },
            "jobs": [asdict(job) for job in self.jobs],
        }
        with open(report_path, "w") as f:
            json.dump(report, f, indent=2, default=str)
        print(f"Report saved: {report_path}")


def handle_test(args) -> int:
    config = TestConfig()
    pipeline = TestPipeline(config)

    if args.test_cmd == "discover":
        job = TestJob(id=args.id, type="discover")
        pipeline.add_job(job)
        pipeline.run_job(job)
        print(f"Discovered {len(pipeline.test_cases)} tests")
        return 0 if job.status == "completed" else 1

    elif args.test_cmd == "unit":
        if not pipeline.test_cases:
            pipeline.discover_tests(TestJob(id="discover", type="discover"))
        job = TestJob(id=args.id, type="run_unit", config_overrides={"tags": args.tags.split(",") if args.tags else []})
        pipeline.add_job(job)
        pipeline.run_job(job)
        print(f"Results: {job.summary}")
        return 0 if job.status == "completed" else 1

    elif args.test_cmd == "integration":
        if not pipeline.test_cases:
            pipeline.discover_tests(TestJob(id="discover", type="discover"))
        job = TestJob(id=args.id, type="run_integration", config_overrides={"engine": args.engine})
        pipeline.add_job(job)
        pipeline.run_job(job)
        print(f"Results: {job.summary}")
        return 0 if job.status == "completed" else 1

    elif args.test_cmd == "gameplay":
        job = TestJob(id=args.id, type="run_gameplay", config_overrides={"engine": args.engine})
        pipeline.add_job(job)
        pipeline.run_job(job)
        print(f"Results: {job.summary}")
        return 0 if job.status == "completed" else 1

    elif args.test_cmd == "benchmark":
        bench = PerformanceBenchmark(
            id=args.id,
            name=args.name or args.id,
            scene=args.scene,
            duration_seconds=args.duration,
        )
        job = TestJob(id=args.id, type="benchmark", benchmark=bench)
        pipeline.add_job(job)
        pipeline.run_job(job)
        return 0 if job.status == "completed" else 1

    elif args.test_cmd == "playtest":
        session = PlaytestSession(
            id=args.id,
            name=args.name or args.id,
            level=args.level,
            duration_seconds=args.duration,
        )
        job = TestJob(id=args.id, type="playtest", playtest=session)
        pipeline.add_job(job)
        pipeline.run_job(job)
        return 0 if job.status == "completed" else 1

    elif args.test_cmd == "stress":
        job = TestJob(id=args.id, type="stress", config_overrides={"scenarios": json.loads(args.scenarios) if args.scenarios else []})
        pipeline.add_job(job)
        pipeline.run_job(job)
        return 0 if job.status == "completed" else 1

    elif args.test_cmd == "report":
        pipeline.load_results()
        if not pipeline.results:
            print("✗ no saved results: run test unit, integration or gameplay first")
            return 1
        pipeline.generate_junit_xml(TestJob(id="report", type="report"))
        pipeline.generate_html_report(TestJob(id="report", type="report"))
        return 0

    elif args.test_cmd == "batch":
        pipeline.run_batch(Path(args.manifest))
        return batch_exit_code(pipeline.jobs)

    return 1