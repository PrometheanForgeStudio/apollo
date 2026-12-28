"""How far a pipeline run has got, and about how long it still needs.

While the Studio runs a pipeline, `progress.json` in the job folder names the stage that is running,
what its tool last reported, and an estimate from how long the same stages took before (the
`seconds` in the library's version.json files). See docs/PIPELINES.md.
"""

from __future__ import annotations

import os
import re
import statistics
import threading
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

from tools.core.storage import read_json, write_json

# How many of the latest times of a stage count towards its usual time.
RECENT = 20
# A stage this far over its usual time has no believable estimate left.
SLOW_FACTOR, SLOW_MARGIN_S = 1.25, 10
LOG_TAIL = 200_000
# Where each part of pixal3d.cpp and trellis.cpp sits in the stage, by the name on its `[k/n]` line.
# Rough shares from real runs: the parts are far from equal. Anything earlier is at the start.
ENGINE_PARTS = {"SS proj": (0.0, 0.2), "sparse-structure": (0.0, 0.2), "shape SLAT": (0.2, 0.6),
                "shape decode": (0.6, 0.65), "texture SLAT": (0.65, 0.9), "cleaned dump": (0.9, 0.95),
                "write": (0.9, 0.95)}
# A cascade runs a short low-resolution pass, then the long high-resolution one.
FIRST_PASS_SHARE = 0.3


@dataclass
class Step:
    """What a tool's log says about the stage it is running."""
    fraction: float
    detail: str
    left_s: float | None = None   # the tool's own time left, for the part it is on only


def engine_step(text: str) -> Step | None:
    """pixal3d.cpp and trellis.cpp: numbered parts `[3/6]`, each with bars of `[flow] [##..]  3/8`."""
    heads = list(re.finditer(r"(?m)^\[(\d+)/(\d+)\](.*)$", text))
    if not heads:
        return None
    part, parts, name = int(heads[-1][1]), int(heads[-1][2]), heads[-1][3]
    if not 0 < part <= parts:
        return None
    flows = re.findall(r"\[flow\] \[[#.]*\]\s*(\d+)/(\d+)(?:\s+[\d.]+s\s+~(\d+)s left)?", text[heads[-1].end():])
    done, total, left = flows[-1] if flows else (0, 0, "")
    done, total = int(done), int(total)
    detail = f"part {part} of {parts}" + (f", step {done} of {total}" if total else "")
    start, end = next((span for key, span in ENGINE_PARTS.items() if key in name), (0.0, 0.0))
    within = done / total if total else 0.0
    if "cascade" in name:
        passes = sum(1 for flow in flows if flow[0] == "0")  # each pass opens with a bar at 0
        within = (FIRST_PASS_SHARE + (1 - FIRST_PASS_SHARE) * within if passes > 1
                  else FIRST_PASS_SHARE * within)
    return Step(start + (end - start) * within, detail, float(left) if left else None)


def diffusion_step(text: str) -> Step | None:
    """A sampler's tqdm bar. It has no label; bars that load or download weights do."""
    bars = re.findall(r"(?:^|[\r\n])[ \t]*\d{1,3}%\|[^|\r\n]*\|[ \t]*(\d+)/(\d+)(?:[ \t]*\[[\d:]+<([\d:]+))?", text)
    if not bars:
        return None
    done, total, clock = bars[-1]
    done, total = int(done), int(total)
    left = None
    for part in clock.split(":") if clock else []:
        left = (left or 0) * 60 + int(part)
    return Step(min(done / total, 1), f"step {done} of {total}", left) if total else None


def _key(row: dict) -> tuple:
    return row.get("capability"), row.get("provider")


class History:
    """How long stages took in this library, by stage and, failing that, by tool."""

    def __init__(self, library_root: Path):
        records = []
        for file in Path(library_root).glob("*/*/version.json"):
            try:
                records.append(read_json(file))
            except (OSError, ValueError):
                continue
        self.times: dict[tuple, list[float]] = {}
        for record in sorted(records, key=lambda r: str(r.get("started_at") or "")):
            rows = {row["id"]: row for row in record.get("plan") or []}
            for stage_id, stage in (record.get("stages") or {}).items():
                row, seconds = rows.get(stage_id), stage.get("seconds")
                if row and seconds is not None and stage.get("status") in ("completed", "awaiting-approval"):
                    for key in ((*_key(row), stage_id), _key(row)):
                        self.times.setdefault(key, []).append(float(seconds))

    def usual(self, row: dict) -> float | None:
        """The median of the latest times, or None when this has never run here."""
        times = self.times.get((*_key(row), row["id"]))
        # Apollo's own steps do unrelated things, so only the same step says anything; all are quick.
        if not times and row.get("provider") == "apollo":
            return 0.0
        times = times or self.times.get(_key(row))
        return statistics.median(times[-RECENT:]) if times else None


def add_usual(rows: list[dict], library_root: Path) -> None:
    """Put `usual_s` on the plan rows whose stage has taken a second or more here before. A stage
    that never ran, or is over at once, gets nothing."""
    history = History(library_root)
    for row in rows:
        usual = history.usual(row)
        if usual is not None and usual >= 1 and not row.get("skip_reason"):
            row["usual_s"] = round(usual)


@dataclass
class _Current:
    title: str
    index: int
    count: int
    usual: float | None
    before: list[float | None]
    after: list[float | None]
    until_approval: bool
    log: Path
    parse: Callable[[str], Step | None] | None
    started: float


class Reporter:
    """Keeps `progress.json` current from a background thread. It must never break the run."""

    def __init__(self, file: Path, history: History, interval_s: float = 1.0):
        self.file, self.history, self.interval_s = file, history, interval_s
        self._current: _Current | None = None
        self._furthest = 0.0
        self._lock = threading.Lock()
        self._stop = threading.Event()
        self._thread = threading.Thread(target=self._loop, daemon=True)
        self._thread.start()

    @classmethod
    def for_job(cls, library_root: Path) -> "Reporter | None":
        """A reporter when the Studio started this run, else None."""
        job_dir = os.environ.get("STUDIO_JOB_DIR")
        if not job_dir or not Path(job_dir).is_dir():
            return None
        try:
            return cls(Path(job_dir) / "progress.json", History(library_root))
        except Exception:  # noqa: BLE001
            return None

    def stage(self, row: dict, done: list[dict], ahead: list[dict], until_approval: bool,
              log: Path, parse: Callable[[str], Step | None] | None) -> None:
        """A stage starts. `done` and `ahead` are the plan rows before and after it."""
        usual = self.history.usual
        with self._lock:
            self._current = _Current(row.get("title") or row["id"], len(done) + 1, len(done) + 1 + len(ahead),
                                     usual(row), [usual(r) for r in done], [usual(r) for r in ahead],
                                     until_approval, log, parse, time.monotonic())
        self.write()

    def snapshot(self) -> dict | None:
        with self._lock:
            now = self._current
        if not now:
            return None
        step = None
        if now.parse:
            try:
                with open(now.log, "rb") as f:
                    f.seek(max(0, f.seek(0, 2) - LOG_TAIL))
                    step = now.parse(f.read().decode("utf-8", "replace"))
            except OSError:
                pass
        elapsed = time.monotonic() - now.started
        known = now.usual is not None and None not in now.after
        slow = now.usual is not None and elapsed > now.usual * SLOW_FACTOR + SLOW_MARGIN_S
        total = sum(t or 0 for t in now.before) + now.usual + sum(now.after) if known else 0
        if total > 0:
            # Where the tool says it is; without that, by time, stopping short of the stage's end.
            # Time alone would leave the bar still for as long as a stage overruns.
            within = step.fraction if step else min(elapsed / now.usual, 0.95) if now.usual else 0
            fraction = (sum(t or 0 for t in now.before) + within * now.usual) / total
        else:
            fraction = (now.index - 1 + (step.fraction if step else 0)) / now.count
        self._furthest = max(self._furthest, min(fraction, 0.99))  # never goes back
        remaining = max(now.usual - elapsed, 0) + sum(now.after) if known and not slow else None
        # The tool knows its own pace today (a busy machine), but only for the part it is on: when
        # that alone is more than the estimate, say it is at least that much.
        at_least = False
        if step and step.left_s and (remaining is None or step.left_s > remaining):
            floor = step.left_s + sum(t or 0 for t in now.after)
            if remaining is None or floor > remaining:
                remaining, at_least = floor, True
        return {
            "fraction": round(self._furthest, 3),
            "label": f"Stage {now.index} of {now.count}: {now.title}",
            "detail": step.detail if step else None,
            "remaining_s": None if remaining is None else round(remaining),
            "at_least": at_least,
            "slow": slow,
            "until_approval": now.until_approval,
        }

    def write(self) -> None:
        try:
            data = self.snapshot()
            if data:
                write_json(self.file, data)
        except Exception:  # noqa: BLE001 - e.g. Windows refuses to replace a file being read
            pass

    def _loop(self) -> None:
        while not self._stop.wait(self.interval_s):
            self.write()

    def close(self) -> None:
        self._stop.set()
        self._thread.join(timeout=5)
