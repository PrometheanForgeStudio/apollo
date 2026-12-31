"""How tests and exports ended, and where each task's acceptance criteria stand."""

import json
import logging
from datetime import UTC, datetime
from pathlib import Path

from muse_studio import task_list
from muse_studio.projects import Project
from prometheus.studio import builds
from prometheus.studio.play.model import Run

log = logging.getLogger(__name__)


def _results(data_dir: Path, project: Project) -> dict:
    try:
        found = json.loads((data_dir / "studio" / "play" / "results.json").read_text("utf-8"))
        return found.get(project.name, {})
    except (OSError, ValueError, AttributeError):
        return {}


def last_results(data_dir: Path, project: Project) -> dict:
    """The newest finished tests and export of the project, by kind."""
    return {k: r for k, r in _results(data_dir, project).items() if k != "branches"}


def branch_tests(data_dir: Path, project: Project, build_id: str) -> dict | None:
    """The newest finished tests of one branch, whatever ran elsewhere since."""
    return _results(data_dir, project).get("branches", {}).get(build_id)


def compared(results: dict, folder: Path) -> dict:
    """The results, each saying whether `folder` still holds the code it ran."""
    now = builds.code(folder) if any(r.get("code") for r in results.values()) else None
    return {
        kind: {**r, "current": r["code"]["tree"] == now["tree"] if r.get("code") and now else None}
        for kind, r in results.items()
    }


def criteria_states(criteria: list[str], result: dict | None) -> list[dict]:
    """Each criterion with what the tests said of it, from a result of `compared`. One that no test
    reported, or that was reported for other code than is there now, is not checked."""
    said = result.get("checks", {}) if result and result.get("current") else {}
    states = {"ok": "passed", "fail": "failed"}
    keyed = [(task_list.check_key(c), c) for c in criteria]
    return [
        {"key": key, "criterion": c, "state": states.get(said.get(key), "unchecked")}
        for key, c in keyed
    ]


def task_checks(data_dir: Path, project: Project, items: list[dict]) -> dict[str, list[dict]]:
    """The criteria states of each task that has criteria: from its branch while it has one, and
    from the game's own tests otherwise."""
    wanted = [t for t in items if t.get("criteria")]
    if not wanted or not project.folder:
        return {}
    branches = builds.open_builds(data_dir, project)
    game = compared(last_results(data_dir, project), project.folder).get("tests")
    found = {}
    for task in wanted:
        result = game
        if build_id := branches.get(task["id"]):
            result = branch_tests(data_dir, project, build_id)
            copy = Path(builds.get(data_dir, project, build_id)["worktree"])
            result = compared({"tests": result}, copy)["tests"] if result else None
        found[task["id"]] = criteria_states(task["criteria"], result)
    return found


def remember(run: Run) -> None:
    """Keep how tests and exports ended. Called by the one thread that drives the run."""
    if run.kind not in ("tests", "simulate", "export", "build") or run.exit_code is None:
        return
    path = run.log.with_name("results.json")
    try:
        found = json.loads(path.read_text("utf-8"))
    except (OSError, ValueError):
        found = {}
    at = datetime.now(UTC).isoformat(timespec="seconds")
    result = {"exit_code": run.exit_code, "at": at, "build": run.build, "code": run.code}
    if run.kind == "tests":
        result["checks"] = run.checks
    mine = found.setdefault(run.project, {})
    mine[run.kind] = result
    if run.kind == "tests" and run.build:
        mine.setdefault("branches", {})[run.build] = result
        # The log is in <data dir>/studio/play/.
        try:
            tail = run.log.read_bytes()[-builds.EVIDENCE_CHARS :].decode(errors="replace")
            builds.tested(run.log.parents[2], run.build, run.exit_code, tail)
        except (OSError, builds.BuildError):
            log.warning("couldn't count the test run", exc_info=True)
    try:
        path.write_text(json.dumps(found), "utf-8")
    except OSError:
        log.warning("couldn't keep the result", exc_info=True)
