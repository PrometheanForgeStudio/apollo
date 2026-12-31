"""The `test` domain of the command line."""

import json
from pathlib import Path

from apollo_games.lib.jobs import batch_exit_code
from apollo_games.test.models import PerformanceBenchmark, PlaytestSession, TestConfig, TestJob
from apollo_games.test.pipeline import TestPipeline
from apollo_games.test.reports import write_html, write_junit_xml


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
            pipeline.discover_tests()
        job = TestJob(id=args.id, type="run_unit", config_overrides={"tags": args.tags.split(",") if args.tags else []})
        pipeline.add_job(job)
        pipeline.run_job(job)
        print(f"Results: {job.summary}")
        return 0 if job.status == "completed" else 1

    elif args.test_cmd == "integration":
        if not pipeline.test_cases:
            pipeline.discover_tests()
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
        write_junit_xml(config, pipeline.results)
        write_html(config, pipeline.results)
        return 0

    elif args.test_cmd == "batch":
        pipeline.run_batch(Path(args.manifest))
        return batch_exit_code(pipeline.jobs)

    return 1
