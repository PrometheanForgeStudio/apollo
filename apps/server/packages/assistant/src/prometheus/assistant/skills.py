"""The skills an agent reads before a task: the app's and the admin's own, minus the switched off.

An app whose skills need more (hiding some for a project, searching a large set) has tools of the
same names in a feature of its own, which take the place of these.
"""

import shutil
import subprocess
import sys
from collections.abc import Sequence
from pathlib import Path

from pydantic_ai import ModelRetry, RunContext, Tool
from sqlmodel import Session

from prometheus import catalog, processes
from prometheus.api.ai_settings import load_ai_settings
from prometheus.assistant import knowledge, skill_jobs
from prometheus.tooling import ToolContext

RUNNERS = {
    ".py": sys.executable,
    ".sh": "sh",
    ".js": "node",
    ".mjs": "node",
}
"""What runs a skill's script, by its suffix. Never through a shell's command line."""
SCRIPT_TIMEOUT = 600
OUTPUT_CHARS = 20_000


def skill_tools(app_roots: Sequence[Path]) -> tuple[Tool, ...]:
    """`list_skills` and `read_skill`, over the folders of skills the app's features bring."""

    def folders(ctx: RunContext[ToolContext]) -> dict[str, tuple[Path, bool]]:
        with Session(ctx.deps.engine) as db:
            off = load_ai_settings(db).disabled_skills
        found = knowledge.skill_folders(ctx.deps.data_dir, app_roots)
        return {name: skill for name, skill in found.items() if name not in off}

    def list_skills(ctx: RunContext[ToolContext]) -> list[dict]:
        """How to do things in this app: read the skill that fits a task before you start it."""
        found = folders(ctx)
        lost = skill_jobs.passed_over(ctx.deps.data_dir, found)
        unlisted = skill_jobs.unlisted(ctx.deps.data_dir, found)
        return [
            {
                "name": name,
                "description": knowledge.read_skill_file(folder)[0],
                "files": sorted(p.relative_to(folder).as_posix() for p in folder.rglob("*.md")),
                # Another skill was chosen for some of what this one does.
                **({"use_instead": lost[name]} if name in lost else {}),
            }
            for name, (folder, _own) in sorted(found.items())
            if name not in unlisted
        ]

    def read_skill(ctx: RunContext[ToolContext], name: str, path: str = "SKILL.md") -> str:
        """One skill, or one of its reference files.

        Args:
            name: From list_skills.
            path: From that skill's files.
        """
        found = folders(ctx).get(name)
        if found:
            root = found[0].resolve()
            target = (root / path).resolve()
            if target.is_relative_to(root) and target.is_file():
                return target.read_text("utf-8")
        raise ModelRetry("No such skill file; see list_skills")

    def run_skill_script(
        ctx: RunContext[ToolContext], name: str, path: str, args: list[str] | None = None
    ) -> str:
        """Run a script that comes with an installed catalog skill, in a folder of its own.
        The admin approves each run.

        Args:
            name: The skill, from list_skills.
            path: The script in that skill's files, such as "scripts/build.py".
            args: What to pass to it.
        """
        found = folders(ctx).get(name)
        if not found or found[0] not in {
            f for _i, _e, f in catalog.entries(ctx.deps.data_dir, "skill")
        }:
            raise ModelRetry("Only scripts of installed catalog skills can be run")
        root = found[0].resolve()
        script = (root / path).resolve()
        if not script.is_relative_to(root) or not script.is_file():
            raise ModelRetry("The skill has no such file")
        program = shutil.which(RUNNERS.get(script.suffix.lower(), ""))
        if program is None:
            raise ModelRetry(f"There is nothing here to run a {script.suffix or 'such'} file with")
        # Not the agent's working folder: that may be someone's repository.
        cwd = ctx.deps.data_dir / "catalog-runs"
        cwd.mkdir(parents=True, exist_ok=True)
        try:
            done = subprocess.run(
                [program, str(script), *(args or [])],
                cwd=cwd,
                env=processes.environment(),
                capture_output=True,
                text=True,
                errors="replace",
                timeout=SCRIPT_TIMEOUT,
            )
        except subprocess.TimeoutExpired as exc:
            raise ModelRetry("The script took too long") from exc
        said = (done.stdout + done.stderr)[-OUTPUT_CHARS:]
        return f"Exit code {done.returncode}\n{said}"

    return (Tool(list_skills), Tool(read_skill), Tool(run_skill_script, requires_approval=True))
