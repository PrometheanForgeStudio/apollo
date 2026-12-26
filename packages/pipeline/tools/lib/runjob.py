"""Run one Studio job: `python -m tools.lib.runjob <job_dir> -- <argv...>`.

Writes the command's output to <job_dir>/log and its exit code to <job_dir>/exit, on Windows,
Linux and macOS (it replaces the old `/bin/sh -c` wrapper). The web app starts it detached, in
its own process group, so the job outlives the web server.

Stop: the web app signals the whole group (POSIX) or runs `taskkill /T` (Windows). The child gets
the signal too; this wrapper waits for it so the child can record that it was cancelled, then
writes the exit code. After a grace period it ends the child by force.

While the child runs, <job_dir>/alive is touched, so the web app can tell this job from another
process that was later given the same pid. A stop signal leaves <job_dir>/signalled: unless a
person stopped the run in the web app, it was interrupted (a shutdown) and can be taken up again.
"""

from __future__ import annotations

import signal
import subprocess
import sys
import time
from pathlib import Path

GRACE_S = 20


def main(argv: list[str]) -> int:
    if len(argv) < 3 or argv[1] != "--":
        print("usage: python -m tools.lib.runjob <job_dir> -- <command...>", file=sys.stderr)
        return 2
    job_dir = Path(argv[0])
    cmd = argv[2:]
    stopping = {"at": None}

    def on_stop(signum, frame):  # noqa: ARG001
        stopping["at"] = stopping["at"] or time.monotonic()
        try:
            (job_dir / "signalled").touch()
        except OSError:
            pass

    for name in ("SIGTERM", "SIGINT", "SIGBREAK", "SIGHUP"):
        sig = getattr(signal, name, None)
        if sig is not None:
            try:
                signal.signal(sig, on_stop)
            except (ValueError, OSError):
                pass
    with open(job_dir / "log", "ab") as log:
        if stopping["at"]:  # stopped before there was anything to stop
            (job_dir / "exit").write_text("130\n")
            return 130
        try:
            child = subprocess.Popen(cmd, stdout=log, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL)
        except OSError as e:
            log.write(f"Could not start {cmd[0]}: {e}\n".encode())
            (job_dir / "exit").write_text("127\n")
            return 127
        # A stop that arrived while the child was starting never reached it: pass it on.
        # (On Windows the web app ends the whole tree itself.)
        if stopping["at"] and sys.platform != "win32":
            child.send_signal(signal.SIGTERM)
        while True:
            try:
                (job_dir / "alive").touch()
            except OSError:
                pass
            try:
                code = child.wait(timeout=0.5)
                break
            except subprocess.TimeoutExpired:
                if stopping["at"] and time.monotonic() - stopping["at"] > GRACE_S:
                    child.kill()
    (job_dir / "exit").write_text(f"{code}\n")
    return code


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
