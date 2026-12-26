"""Pipeline runs that outlive the server.

Each runs detached through `tools.lib.runjob`, which writes its log and exit code into
`<data dir>/studio/runs/<id>/`. The template's in-memory jobs forget on a restart; a 3D
generation that takes twenty minutes must not. Heavy runs wait in one queue for the machine.
There is no time limit; stopping is only ever asked for by a person. An asset run that something
else ended (a reboot, a crash, a kill) is queued once more, continuing its version.
"""

import contextlib
import json
import os
import re
import signal
import subprocess
import threading
import time
import uuid
from datetime import UTC, datetime
from pathlib import Path

from prometheus.studio import commands, market_keys
from prometheus.studio.env import pipeline_settings
from prometheus.studio.projects import Project, ProjectError, ProjectStore

ID = re.compile(r"^[0-9a-f]{32}$")
ACTIVE = ("queued", "running")
ANSI = re.compile(r"\x1b\[[0-9;]*m")
_lock = threading.RLock()
_children: dict[str, subprocess.Popen] = {}
"""Runs this process started, kept so their exits are collected (no zombies)."""
QUIET = 30
"""Seconds without a heartbeat before a job's pid is taken to belong to something else."""
_quiet: dict[str, tuple[float, float]] = {}
"""Per run: the old heartbeat seen, and when. Watched again, as a machine may just have woken."""


def _now() -> str:
    return datetime.now(UTC).isoformat(timespec="milliseconds")


def _alive(pid: int | None) -> bool:
    if not pid:
        return False
    if os.name == "nt":  # os.kill(pid, 0) would send Ctrl+C on Windows
        import ctypes

        handle = ctypes.windll.kernel32.OpenProcess(0x1000, False, pid)
        if handle:
            ctypes.windll.kernel32.CloseHandle(handle)
        return bool(handle)
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    return True


def _group_alive(pid: int) -> bool:
    """Whether anything the wrapper started is still running (it leads their process group)."""
    if os.name == "nt":
        return False
    try:
        os.killpg(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    return True


def _job_alive(run: dict, folder: Path) -> bool:
    pid = run.get("pid")
    if run["id"] in _children:
        return True
    if not pid:
        return False
    if not _alive(pid):
        return _group_alive(pid)  # the wrapper was killed, its work carries on
    try:
        beat = (folder / "alive").stat().st_mtime
    except OSError:
        return True  # a job from before heartbeats
    if time.time() - beat < QUIET:
        return True
    seen, since = _quiet.get(run["id"], (None, 0.0))
    if seen != beat:
        _quiet[run["id"]] = (beat, time.monotonic())
        return True
    return time.monotonic() - since < QUIET


def tail(file: Path, limit: int = 8192) -> str:
    try:
        with file.open("rb") as handle:
            handle.seek(max(0, file.stat().st_size - limit))
            return handle.read().decode("utf-8", "replace")
    except OSError:
        return ""


def parse_progress(text: str) -> dict | None:
    """How far a run has got, from the end of its log: a tqdm bar, or the last "n/m"."""
    text = ANSI.sub("", text)
    bars = re.findall(
        r"(?:^|[\r\n])([^\r\n|]{0,40}?):?\s*(\d{1,3})%\|[^|]*\|\s*(\d+)/(\d+)\s*"
        r"\[[\d:]+<([\d:?]+)",
        text,
    )
    if bars:
        label, percent, done, total, left = bars[-1]
        fraction = int(done) / int(total) if int(total) else int(percent) / 100
        label = re.sub(r"^[^\w]+", "", label.strip())
        return {
            "fraction": min(fraction, 1),
            "label": f"{label} {done}/{total}".strip(),
            "remaining": None if left == "?" else left,
        }
    step = re.compile(
        r"(?:^|[\s\[(])(?:step|stage|phase|view|round|build|frame|batch)?s?\s*\[?(\d{1,5})\s*"
        r"(?:/|of)\s*(\d{1,5})\]?",
        re.I,
    )
    for line in reversed([ln for ln in re.split(r"[\r\n]+", text) if ln][-12:]):
        found = [m for m in step.findall(line) if 1 < int(m[1]) >= int(m[0])]
        if found:
            done, total = found[-1]
            return {
                "fraction": int(done) / int(total),
                "label": line.strip()[:80],
                "remaining": None,
            }
    return None


def pipeline_progress(file: Path) -> dict | None:
    """What a pipeline run reports about itself (`progress.json`, written by the pipeline)."""
    try:
        data = json.loads(file.read_text("utf-8"))
    except (OSError, ValueError):
        return None
    return {**data, "remaining": None} if isinstance(data, dict) else None


class RunStore:
    def __init__(self, data_dir: Path) -> None:
        self.data_dir = data_dir.resolve()
        self.root = self.data_dir / "studio" / "runs"
        self.projects = ProjectStore(data_dir)

    def dir(self, run_id: str) -> Path:
        if not ID.match(run_id):
            raise KeyError(run_id)
        return self.root / run_id

    def log_path(self, run_id: str) -> Path:
        return self.dir(run_id) / "log"

    def _write(self, run: dict) -> None:
        folder = self.dir(run["id"])
        folder.mkdir(parents=True, exist_ok=True)
        tmp = folder / "record.tmp"
        tmp.write_text(json.dumps(run, indent=2), "utf-8")
        tmp.replace(folder / "record.json")

    def get(self, run_id: str) -> dict | None:
        """The record, brought up to date with what its process did."""
        with _lock:
            try:
                folder = self.dir(run_id)
                run = json.loads((folder / "record.json").read_text("utf-8"))
            except (KeyError, OSError, ValueError):
                return None
            if run["status"] not in ("running", "cancelled") or run.get("exit_code") is not None:
                return run
            child = _children.get(run_id)
            if child is not None and child.poll() is not None:
                del _children[run_id]
            exit_file = folder / "exit"
            text = tail(exit_file).strip()
            if text:
                run["exit_code"] = int(text) if text.lstrip("-").isdigit() else -1
                if run["status"] == "running":
                    if run["exit_code"] == 0:
                        run["status"] = "completed"
                    elif (folder / "signalled").exists():  # stopped, but not from here
                        run["status"] = "lost"
                    else:
                        run["status"] = "failed"
                run["ended_at"] = run.get("ended_at") or _now()
                if run["status"] == "lost":
                    self._recover(run)
                self._write(run)
            elif run["status"] == "running" and not _job_alive(run, folder):
                run["status"], run["ended_at"] = "lost", _now()
                self._recover(run)
                self._write(run)
            return run

    def _recover(self, run: dict) -> None:
        """Queue an interrupted asset run again. Finished stages are not redone.

        Once only, so a run that takes the machine down can't do it for ever. Never one that
        was allowed to send to a paid provider: that stays a person's decision.
        """
        if run["command"][:1] != ["asset"] or run["command"][1:] not in (["run"], ["resume"]):
            return
        if run.get("recovered_from") or "--allow-remote" in run["args"]:
            return
        if run["command"][1] == "resume":
            version = run["args"][3]
        else:
            version = tail(self.dir(run["id"]) / "version").strip()
        if not version:
            return  # it ended before making a version: nothing to continue
        args = ["asset", "resume", run["args"][2], version]
        new = self._record(run["project"], args, ["asset", "resume"], recovered_from=run["id"])
        run["recovered_by"] = new["id"]
        with self.log_path(run["id"]).open("a", encoding="utf-8") as log:
            log.write(f"\nInterrupted. Queued again to continue {version}.\n")

    def all(self) -> list[dict]:
        """Newest first, with the queue position and progress."""
        if not self.root.is_dir():
            return []
        runs = [r for d in self.root.iterdir() if ID.match(d.name) and (r := self.get(d.name))]
        runs.sort(key=lambda r: r["created_at"], reverse=True)
        queued = [r for r in reversed(runs) if r["status"] == "queued" and r["lane"] == "heavy"]
        for position, run in enumerate(queued, 1):
            run["queue_position"] = position
        return [self.with_progress(run) for run in runs]

    def with_progress(self, run: dict) -> dict:
        """A copy with how far it has got. Never part of the saved record."""
        if run["status"] != "running":
            return run
        progress = pipeline_progress(self.dir(run["id"]) / "progress.json")
        # A pipeline's own log only names its stages; other commands print bars and counts.
        if progress is None and run["command"][:1] != ["asset"]:
            progress = parse_progress(tail(self.log_path(run["id"])))
        return {**run, "progress": progress}

    def start(self, project: Project, args: list[str], path: list[str]) -> dict:
        """`python -m tools <args>`: light runs start now, heavy ones join the queue."""
        with _lock:
            run = self._record(project.name, args, path)
            if run["lane"] != "heavy" or not self._heavy_busy(run["id"]):
                self._launch(run)
            return run

    def _record(self, project: str, args: list[str], path: list[str], **extra: str) -> dict:
        """A new queued run, on disk."""
        run = {
            "id": uuid.uuid4().hex,
            "project": project,
            "title": commands.shell_line(args)[:300],  # a script can be long
            "args": args,
            "command": path,
            "lane": commands.lane(path),
            "status": "queued",
            "created_at": _now(),
            "started_at": None,
            "ended_at": None,
            "pid": None,
            "exit_code": None,
            **extra,
        }
        self._write(run)
        return run

    def _heavy_busy(self, except_id: str) -> bool:
        return any(
            r["lane"] == "heavy" and r["status"] in ACTIVE and r["id"] != except_id
            for r in self.all()
        )

    def _launch(self, run: dict) -> None:
        folder = self.dir(run["id"])
        (folder / "log").touch()
        settings = pipeline_settings()
        try:
            project = self.projects.get(run["project"])
            env = {
                **project.env(),
                **market_keys.env(self.data_dir),
                "STUDIO_JOB_DIR": str(folder),
            }
            flags: dict = (
                {"creationflags": subprocess.CREATE_NEW_PROCESS_GROUP}
                if os.name == "nt"
                else {"start_new_session": True}
            )
            command = [settings.python, "-m", "tools", *run["args"]]
            child = subprocess.Popen(
                [settings.python, "-m", "tools.lib.runjob", str(folder), "--", *command],
                cwd=settings.pipeline_dir,
                env=env,
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                **flags,
            )
        except (OSError, ProjectError) as exc:
            with (folder / "log").open("a", encoding="utf-8") as log:
                log.write(f"Could not start: {exc}\n")
            run["status"], run["ended_at"], run["exit_code"] = "failed", _now(), 127
            self._write(run)
            return
        _children[run["id"]] = child
        run.update(status="running", pid=child.pid, started_at=_now())
        self._write(run)

    def run_now(self, run_id: str) -> dict | None:
        """Start a queued run ahead of the queue (a person confirmed the memory risk)."""
        with _lock:
            run = self.get(run_id)
            if run is None or run["status"] != "queued":
                return None
            self._launch(run)
            return run

    def cancel(self, run_id: str) -> dict | None:
        with _lock:
            run = self.get(run_id)
            if run is None or run["status"] not in ACTIVE:
                return None
            if run["status"] == "running" and _job_alive(run, self.dir(run_id)):
                if os.name == "nt":
                    subprocess.run(
                        ["taskkill", "/PID", str(run["pid"]), "/T", "/F"], capture_output=True
                    )
                else:
                    with contextlib.suppress(ProcessLookupError, PermissionError):
                        os.killpg(run["pid"], signal.SIGTERM)  # the wrapper and all it started
            run["status"], run["ended_at"] = "cancelled", _now()
            self._write(run)
            return run

    def tick(self) -> None:
        """Start the oldest queued heavy run when none is running."""
        with _lock:
            runs = self.all()
            if any(r["lane"] == "heavy" and r["status"] == "running" for r in runs):
                return
            for run in reversed(runs):
                if run["lane"] == "heavy" and run["status"] == "queued":
                    self._launch(run)
                    return

    def outputs(self, run: dict, limit: int = 300) -> dict:
        """What the run wrote: as it recorded, else what changed while it ran (a guess)."""
        try:
            project = self.projects.get(run["project"])
        except ProjectError:
            return {"method": "recorded", "files": []}
        recorded = tail(self.dir(run["id"]) / "outputs.txt", 200_000).splitlines()
        files: list[dict] = []
        for line in dict.fromkeys(recorded):
            if line.startswith("source-assets/"):
                full = project.source_assets / line.removeprefix("source-assets/")
            elif project.repo_root:
                full = project.repo_root / line
            else:
                continue
            if full.is_file():
                files.append({"path": line, "size": full.stat().st_size})
        return {"method": "recorded", "files": files[:limit]}
