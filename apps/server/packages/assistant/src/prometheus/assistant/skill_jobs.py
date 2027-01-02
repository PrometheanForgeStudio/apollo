"""Skills that do the same job. Each skill can be tagged with its jobs, and the admin picks the
skill to use for one. Agents are then not shown the others for that job. Reading a skill by its
name still works, so a role or a workflow that names one gets it."""

import json
import re
from collections.abc import Callable, Iterable
from pathlib import Path

from pydantic import BaseModel

JOB = r"^[a-z0-9][a-z0-9-]{0,39}$"
MAX_JOBS = 5


class Jobs(BaseModel):
    jobs: dict[str, list[str]] = {}
    """The jobs of each tagged skill, by the skill's name."""
    preferred: dict[str, str] = {}
    """The skill chosen for a job."""
    scoped: dict[str, dict[str, str]] = {}
    """The same for one scope, such as a project, which goes before the choice for all."""


_scopes: dict[Path, tuple[Callable[[], dict[str, str]], Callable[[], str]]] = {}


def set_scopes(
    data_dir: Path,
    choices: Callable[[], dict[str, str]] | None,
    current: Callable[[], str] = lambda: "",
) -> None:
    """Let an app with projects, or the like, keep a choice for each. `choices` is the label of
    each by its id, `current` the id of the one being worked on."""
    if choices is None:
        _scopes.pop(data_dir, None)
    else:
        _scopes[data_dir] = (choices, current)


def scopes(data_dir: Path) -> dict[str, str]:
    found = _scopes.get(data_dir)
    return found[0]() if found else {}


def current_scope(data_dir: Path) -> str:
    found = _scopes.get(data_dir)
    return found[1]() if found else ""


def _path(data_dir: Path) -> Path:
    return data_dir / "assistant" / "skill-jobs.json"


def load(data_dir: Path) -> Jobs:
    try:
        return Jobs.model_validate_json(_path(data_dir).read_text("utf-8"))
    except (OSError, ValueError):
        return Jobs()


def _save(data_dir: Path, jobs: Jobs) -> None:
    path = _path(data_dir)
    path.parent.mkdir(parents=True, exist_ok=True)
    new = path.with_suffix(".new")
    new.write_text(json.dumps(jobs.model_dump(), indent=1, sort_keys=True), encoding="utf-8")
    new.replace(path)


def clean(names: Iterable[str]) -> list[str]:
    """Job names as they are kept: lower case with dashes, each once."""
    slugs = (re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")[:40] for name in names)
    return list(dict.fromkeys(s for s in slugs if s))[:MAX_JOBS]


def tag(data_dir: Path, skill: str, names: Iterable[str]) -> None:
    jobs = load(data_dir)
    if found := clean(names):
        jobs.jobs[skill] = found
    else:
        jobs.jobs.pop(skill, None)

    def still(chosen: dict[str, str]) -> dict[str, str]:
        return {j: s for j, s in chosen.items() if s != skill or j in found}

    jobs.preferred = still(jobs.preferred)
    jobs.scoped = {scope: still(chosen) for scope, chosen in jobs.scoped.items()}
    _save(data_dir, jobs)


def prefer(data_dir: Path, job: str, skill: str, scope: str = "") -> None:
    """Chooses the skill for a job, for all or for one scope; an empty name takes it back."""
    jobs = load(data_dir)
    if skill and job not in jobs.jobs.get(skill, []):
        raise ValueError("That skill does not do that job")
    if scope and skill and scope not in scopes(data_dir):
        raise ValueError("There is no such project")
    chosen = jobs.scoped.setdefault(scope, {}) if scope else jobs.preferred
    if skill:
        chosen[job] = skill
    else:
        chosen.pop(job, None)
    jobs.scoped = {name: choices for name, choices in jobs.scoped.items() if choices}
    _save(data_dir, jobs)


def passed_over(
    data_dir: Path, available: Iterable[str], scope: str | None = None
) -> dict[str, dict[str, str]]:
    """For each available skill, the jobs it does that another one was chosen for, with that
    one's name. A choice counts only while the chosen skill is available. `scope` is the
    current one unless given."""
    jobs = load(data_dir)
    here = set(available)
    scope = current_scope(data_dir) if scope is None else scope
    chosen: dict[str, str] = {}
    for choices in (jobs.preferred, jobs.scoped.get(scope, {})):
        chosen |= {j: s for j, s in choices.items() if s in here}
    found = {
        skill: {job: chosen[job] for job in mine if chosen.get(job, skill) != skill}
        for skill, mine in jobs.jobs.items()
        if skill in here
    }
    return {skill: lost for skill, lost in found.items() if lost}


def unlisted(data_dir: Path, available: Iterable[str], scope: str | None = None) -> set[str]:
    """The skills another was chosen over for every job they do."""
    jobs = load(data_dir).jobs
    lost_by = passed_over(data_dir, available, scope)
    return {s for s, lost in lost_by.items() if len(lost) == len(jobs[s])}
