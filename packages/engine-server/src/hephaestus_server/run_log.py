"""What a run's files say: the end of its log, and how far it has got."""

import json
import re
from pathlib import Path

ANSI = re.compile(r"\x1b\[[0-9;]*m")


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
