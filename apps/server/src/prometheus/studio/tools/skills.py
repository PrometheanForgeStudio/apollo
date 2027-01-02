"""How to work in Apollo: the skills an agent reads."""

import re
from pathlib import Path

from pydantic_ai import ModelRetry, RunContext
from sqlmodel import Session

from muse_server.agent_context import active_project
from prometheus.api.ai_settings import load_ai_settings
from prometheus.assistant import knowledge, skill_jobs
from prometheus.studio.env import pipeline_settings
from prometheus.studio.play import engines
from prometheus.tooling import ToolContext

ENGINE_SKILLS = {
    "godot": ("godot-",),
    "unity": ("unity-",),
    "unreal": ("unreal-",),
    "threejs": ("threejs-", "phaser-", "pixijs-", "web-game-"),
    "bevy": ("bevy-",),
    "defold": ("defold-",),
    "ebitengine": ("ebitengine-",),
    "love": ("love2d-",),
    "pygame": ("pygame-",),
    "roblox": ("roblox-",),
}
"""The name prefixes of the app's skills that are for one engine, by the engine's id."""


OWN_SKILLS = frozenset({"apollo-assets", "build-game", "design-game", "lead-team"})
"""The app's skills that are always listed in full. The rest of the app's are a library, listed
by name, and `about` searches them."""

MATCHES = 5
STOP_WORDS = frozenset(
    {"and", "for", "how", "the", "use", "when", "with", "in", "of", "on", "to", "my"}
)


def skills_root() -> Path:
    return pipeline_settings().pipeline_dir / "skills"


def _other_engines(ctx: RunContext[ToolContext]) -> tuple[str, ...]:
    """The prefixes to leave out of the list: none while nothing says which engine it is."""
    folder = active_project(ctx).repo_root
    mine = engines.detect(folder) if folder else None
    if not mine:
        return ()
    return tuple(p for engine, found in ENGINE_SKILLS.items() if engine != mine for p in found)


def _skill_folders(ctx: RunContext[ToolContext]) -> dict[str, tuple[Path, bool]]:
    """The skills the agent may see: the app's and the admin's own, minus the switched off."""
    with Session(ctx.deps.engine) as db:
        off = load_ai_settings(db).disabled_skills
    found = knowledge.skill_folders(ctx.deps.data_dir, [skills_root()])
    return {name: skill for name, skill in found.items() if name not in off}


def skill_names(ctx: RunContext[ToolContext]) -> set[str]:
    return set(_skill_folders(ctx))


def _entry(name: str, folder: Path, lost: dict[str, dict[str, str]]) -> dict:
    files = sorted(p.relative_to(folder).as_posix() for p in folder.rglob("*.md"))
    entry = {"name": name, "description": knowledge.read_skill_file(folder)[0], "files": files}
    # Another skill was chosen for some of what this one does.
    return {**entry, "use_instead": lost[name]} if name in lost else entry


def _score(words: set[str], entry: dict) -> int:
    name = set(entry["name"].split("-"))
    described = set(re.findall(r"[a-z0-9]+", entry["description"].lower()))
    return 3 * len(words & name) + len(words & described)


def list_skills(ctx: RunContext[ToolContext], about: str = "") -> list:
    """How to work in Apollo: read the skill that fits before creating, changing, reviewing or
    finishing an asset, or before working on the game.

    Apollo's and the admin's skills come with a description and their reference files. The rest
    are a library (engines, game design, art, audio, publishing) and come by name only: read
    one by its name, or give `about` to find the ones for a task.

    Args:
        about: The task in a few words, such as "double jump platformer". Returns the best
            matches only, with their descriptions and files.
    """
    hidden = _other_engines(ctx)
    usable = {
        name: skill
        for name, skill in sorted(_skill_folders(ctx).items())
        if skill[1] or not name.startswith(hidden)
    }
    # Among these, so a choice made for another engine's skill hides nothing here.
    project = active_project(ctx).name
    lost = skill_jobs.passed_over(ctx.deps.data_dir, usable, project)
    unlisted = skill_jobs.unlisted(ctx.deps.data_dir, usable, project)
    found = [(n, folder, own) for n, (folder, own) in usable.items() if n not in unlisted]
    words = set(re.findall(r"[a-z0-9]+", about.lower())) - STOP_WORDS
    if words:
        scored = [(_score(words, e), e) for e in (_entry(n, f, lost) for n, f, _ in found)]
        best = sorted((s for s in scored if s[0]), key=lambda s: -s[0])
        return [entry for _, entry in best[:MATCHES]]
    return [
        _entry(name, folder, lost)
        if own or name in OWN_SKILLS or name in lost
        else {"name": name}
        for name, folder, own in found
    ]


def read_skill(ctx: RunContext[ToolContext], name: str, path: str = "SKILL.md") -> str:
    """One skill, or one of its reference files.

    Args:
        name: From list_skills.
        path: From that skill's files.
    """
    found = _skill_folders(ctx).get(name)
    if found is None:
        raise ModelRetry("No such skill file; see list_skills")
    root = found[0].resolve()
    target = (root / path).resolve()
    if not target.is_relative_to(root) or not target.is_file():
        raise ModelRetry("No such skill file; see list_skills")
    return target.read_text("utf-8")
