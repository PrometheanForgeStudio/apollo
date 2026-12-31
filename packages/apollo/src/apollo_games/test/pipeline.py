"""Testing/QA Pipeline for Apollo.

Handles:
1. Headless playtests (Godot --headless, Unreal -game)
2. Regression suite (unit, integration, gameplay)
3. Performance benchmarks (frame time, memory, load times)
4. Crash reporting (automated capture, minidumps, logs)
5. CI/CD integration (GitHub Actions, GitLab CI)
6. Test reporting (JUnit XML, Allure, HTML)
7. Playtest analytics (heatmaps, progression, balance)

Output: test results, reports, coverage data"""

import json
from dataclasses import asdict
from datetime import datetime
from pathlib import Path
from typing import Dict, List

from apollo_games.lib.jobs import record_failure
from apollo_games.test import godot, unreal
from apollo_games.test.discovery import discover
from apollo_games.test.models import (
    SUITE_JOB_TYPES, PerformanceBenchmark, PlaytestSession, TestCase, TestConfig, TestJob, TestResult, TestStatus,
    TestType)
from apollo_games.test.reports import write_html, write_junit_xml
from apollo_games.test.results import load_results, save_results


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

    def discover_tests(self) -> List[TestCase]:
        self.test_cases = discover(self.config)
        print(f"Discovered {len(self.test_cases)} test cases")
        return self.test_cases

    def _discover_once(self) -> None:
        if not self.test_cases:
            self.discover_tests()

    def _unit(self, job: TestJob) -> List[TestResult]:
        self._discover_once()
        return godot.run_tests(self.config, self.test_cases, TestType.UNIT)

    def _integration(self, job: TestJob) -> List[TestResult]:
        self._discover_once()
        if job.config_overrides.get("engine") == "godot":
            return godot.run_tests(self.config, self.test_cases, TestType.INTEGRATION)
        return unreal.run_tests(self.config, TestType.INTEGRATION, in_game=False)

    def _gameplay(self, job: TestJob) -> List[TestResult]:
        """Run the tests that need a running game (Godot: prototypes with --selftest)."""
        if job.config_overrides.get("engine") == "godot":
            return godot.run_selftests(self.config)
        return unreal.run_tests(self.config, TestType.GAMEPLAY, in_game=True)

    def _run_suite(self, job: TestJob) -> None:
        run = {"unit": self._unit, "integration": self._integration,
               "gameplay": self._gameplay}[job.type.removeprefix("run_")]
        job.results = run(job)
        self.results.extend(job.results)

    def _run_report(self) -> None:
        write_junit_xml(self.config, self.results)
        write_html(self.config, self.results)

    def load_results(self) -> None:
        """Load the latest saved results of every suite."""
        self.results = load_results(self.config)

    def run_job(self, job: TestJob) -> TestJob:
        job.status = "running"
        job.started_at = datetime.now().isoformat()

        try:
            if job.type == "discover":
                self.discover_tests()
            elif job.type in SUITE_JOB_TYPES:
                self._run_suite(job)
            elif job.type == "benchmark":
                scene = job.benchmark.scene if job.benchmark else job.config_overrides.get("scene", "")
                raise NotImplementedError(f"benchmarking {scene or 'a scene'}: no frame data is captured yet")
            elif job.type == "playtest":
                level = job.playtest.level if job.playtest else job.config_overrides.get("level", "")
                raise NotImplementedError(f"automated playtest of {level or 'a level'}")
            elif job.type == "stress":
                raise NotImplementedError("stress tests")
            elif job.type == "report":
                self._run_report()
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
                save_results(self.config, job)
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
