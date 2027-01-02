"""Skills that do the same job. Each skill can be tagged with its jobs, and the admin picks the
skill to use for one. Agents are then not shown the others for that job. Reading a skill by its
name still works, so a role or a workflow that names one gets it."""

import json
import re
from collections.abc import Iterable
from pathlib import Path

from pydantic import BaseModel

JOB = r"^[a-z0-9][a-z0-9-]{0,39}$"
MAX_JOBS = 5


class Jobs(BaseModel):
    jobs: dict[str, list[str]] = {}
    """The jobs of each tagged skill, by the skill's name."""
    preferred: dict[str, str] = {}
    """The skill chosen for a job."""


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
    jobs.preferred = {j: s for j, s in jobs.preferred.items() if s != skill or j in found}
    _save(data_dir, jobs)


def prefer(data_dir: Path, job: str, skill: str) -> None:
    """Chooses the skill for a job; an empty name takes the choice back."""
    jobs = load(data_dir)
    if not skill:
        jobs.preferred.pop(job, None)
    elif job not in jobs.jobs.get(skill, []):
        raise ValueError("That skill does not do that job")
    else:
        jobs.preferred[job] = skill
    _save(data_dir, jobs)


def passed_over(data_dir: Path, available: Iterable[str]) -> dict[str, dict[str, str]]:
    """For each available skill, the jobs it does that another one was chosen for, with that
    one's name. A choice counts only while the chosen skill is available."""
    jobs = load(data_dir)
    here = set(available)
    chosen = {j: s for j, s in jobs.preferred.items() if s in here}
    found = {
        skill: {job: chosen[job] for job in mine if chosen.get(job, skill) != skill}
        for skill, mine in jobs.jobs.items()
        if skill in here
    }
    return {skill: lost for skill, lost in found.items() if lost}


def unlisted(data_dir: Path, available: Iterable[str]) -> set[str]:
    """The skills another was chosen over for every job they do."""
    jobs = load(data_dir).jobs
    return {s for s, lost in passed_over(data_dir, available).items() if len(lost) == len(jobs[s])}
