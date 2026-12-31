"""Short, read-or-decide pipeline commands: run one and parse its --json answer."""

import json
import subprocess
from typing import Any

from hephaestus_server.host import Workspace, host

TIMEOUT = 120


class PipelineError(RuntimeError):
    pass


def _run(
    project: Workspace, argv: list[str], timeout: float, env: dict[str, str] | None = None
) -> subprocess.CompletedProcess[str]:
    settings = host().settings()
    try:
        return subprocess.run(
            [settings.python, *argv],
            cwd=settings.pipeline_dir,
            env={**project.env(), **(env or {})},
            stdin=subprocess.DEVNULL,
            capture_output=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise PipelineError(f"The pipeline didn't answer: {exc}") from exc


def _last_lines(text: str) -> str:
    return " ".join(text.strip().splitlines()[-3:]) or "The pipeline failed without saying why"


def run_json(
    project: Workspace, *args: str, timeout: float = TIMEOUT, env: dict[str, str] | None = None
) -> Any:
    """`python -m tools <args> --json`. A refusal (`{"ok": false}`) raises too."""
    done = _run(project, ["-m", "tools", *args, "--json"], timeout, env)
    try:
        out = json.loads(done.stdout)
    except ValueError:
        raise PipelineError(_last_lines(done.stderr or done.stdout)) from None
    if done.returncode and isinstance(out, dict) and out.get("ok") is False:
        raise PipelineError(str(out.get("error") or "The pipeline refused"))
    return out


def run_text(project: Workspace, *args: str, timeout: float = TIMEOUT) -> str:
    """For commands without --json output: what they printed, or an error."""
    done = _run(project, ["-m", "tools", *args], timeout)
    if done.returncode:
        raise PipelineError(_last_lines(done.stderr or done.stdout))
    return done.stdout


def read_schema(project: Workspace) -> dict:
    done = _run(project, ["-m", "tools.lib.schema"], TIMEOUT)
    if done.returncode:
        raise PipelineError(_last_lines(done.stderr))
    return json.loads(done.stdout)
