"""What a run's log says: errors, what the tests said of each criterion, and what is shown."""

import re

from prometheus.studio.play.model import Run

TAIL_BYTES = 40_000
ERROR = re.compile(r"^(?:SCRIPT |USER SCRIPT |USER )?(?:ERROR|Parse Error)\b", re.MULTILINE)
# A test's word on one acceptance criterion. Not anchored: Unreal puts its own words before it.
# The list an agent reads shows keys in brackets, so one may print them that way.
_CHECK = re.compile(r"APOLLO-CHECK \[?([0-9a-f]{8})\]? (ok|fail)\b")
_COLOUR = re.compile(r"\x1b\[[0-9;]*m")
# Said by every sandboxed run: Godot looks for certificates it has no network to use.
NO_CERTIFICATES = re.compile(r'^ERROR: Condition "ret != noErr".*\n +at: get_system_ca_.*\n', re.M)
# A sandboxed build's app asks for system services it may not have, and macOS says so hundreds of
# times: enough to push the game's own lines out of the log that is shown.
_REFUSED = re.compile(
    r"^\d{4}-\d\d-\d\d [\d:.]+ [^\n]*\[\d+:\d+\] [^\n]*Connection [Ii]nvalid[^\n]*\n", re.M
)
_BLANKS = re.compile(r"\n{3,}")
# Godot's import progress: hundreds of lines that hide the game's own.
_PROGRESS = re.compile(r"^\[ *(?:\d+%|DONE) *\] .*\n", re.MULTILINE)


def printed(run: Run, start: int) -> str:
    """What the log holds from `start`, without colours."""
    with run.log.open("rb") as log_file:
        log_file.seek(start)
        text = log_file.read().decode("utf-8", errors="replace")
    return _COLOUR.sub("", text)


def checks(run: Run, start: int, ended_well: bool) -> dict[str, str]:
    """What the tests said of each criterion. One "fail" outweighs any "ok", and an "ok" from a run
    that failed counts for nothing: a test may have passed on code that never loaded."""
    found: dict[str, str] = {}
    for key, said in _CHECK.findall(printed(run, start)):
        if said == "fail" or (ended_well and key not in found):
            found[key] = said
    return found


def shown(run: Run) -> str:
    """The end of the log, as the person and the agent see it."""
    try:
        with run.log.open("rb") as f:
            # More than is shown: what is taken out below would otherwise leave little.
            f.seek(max(0, run.log.stat().st_size - TAIL_BYTES * 10))
            # Godot colours its import progress even into a file.
            text = _PROGRESS.sub("", _COLOUR.sub("", f.read().decode(errors="replace")))
            text = _REFUSED.sub("", text)
            text = NO_CERTIFICATES.sub("", text)
            return _BLANKS.sub("\n\n", text)[-TAIL_BYTES:]
    except OSError:
        return ""
