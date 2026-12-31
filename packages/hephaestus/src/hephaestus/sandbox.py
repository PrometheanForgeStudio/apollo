"""Run what an agent wrote with less than the person's rights. macOS only so far.

A sandboxed program has no network, can't ask the system to start programs or hand out secrets
(Keychain, Apple events, launch services), and reads nothing under the home folder, other volumes
or the temporary folders beyond what it is given. It writes only where it is told to, and makes no links.

Everything else on the disk stays readable, so this is not a container. Linux and Windows have no
sandbox here yet: `available()` is false there, and callers must say so rather than pretend.

Also a program of its own, for callers outside the pipeline:

    python3 sandbox.py [--window] --write DIR [--read PATH] [--keep PATTERN] -- program args...
"""

from __future__ import annotations

import os
import shutil
import sys
from pathlib import Path
from typing import Sequence

SANDBOX = "/usr/bin/sandbox-exec"
OFF = "APOLLO_SANDBOX"
"""Set to 0 by a person whose game or script can't run sandboxed."""
_HIDDEN = ("/Users", "/Volumes", "/private/tmp", "/private/var/folders")
_KEPT = ("PATH", "LANG", "LC_ALL", "LC_CTYPE")
_WINDOW = (
    "com.apple.windowserver.active", "com.apple.CARenderServer", "com.apple.MTLCompilerService",
    "com.apple.coreservices.launchservicesd", "com.apple.CoreServices.coreservicesd",
    "com.apple.distributed_notifications@Uv3", "com.apple.system.notification_center",
    "com.apple.iohideventsystem", "com.apple.bsd.dirhelper",
    "com.apple.system.opendirectoryd.libinfo", "com.apple.system.opendirectoryd.membership",
    "com.apple.audio.audiohald", "com.apple.audio.AudioComponentRegistrar",
)
"""The system services a window, its drawing and its sound need. The clipboard, the Keychain,
the permission service and the Launch Services database are not among them."""


def available() -> bool:
    return sys.platform == "darwin" and Path(SANDBOX).exists() and os.environ.get(OFF) != "0"


def _quoted(path: Path | str) -> str:
    return '"' + str(path).replace("\\", "\\\\").replace('"', '\\"') + '"'


def _install(program: str) -> Path:
    """What a program needs to read of itself: its app bundle, or only its own file. A folder
    above it could be the person's home."""
    path = Path(program).resolve()
    return next((p for p in path.parents if p.suffix == ".app"), path)


def profile(read: Sequence[Path], write: Sequence[Path], keep: str = "", window: bool = False) -> str:
    """The sandbox profile. `keep` is a pattern of files that may not be written even inside
    `write`. `window` lets the program open one."""
    hidden = dict.fromkeys([*_HIDDEN, str(Path.home().resolve())])
    allowed = [Path(p).resolve() for p in (*read, *write)]
    lines = [
        "(version 1)",
        "(allow default)",
        "(deny network*)",
        "(deny mach-lookup)",
        "(deny lsopen)",
        "(deny appleevent-send)",
        "(deny job-creation)",
        "(deny signal (target others))",
        "(deny file-read* " + " ".join(f"(subpath {_quoted(p)})" for p in hidden) + ")",
        # Finding a file takes looking at the folders above it, not reading what is in them.
        "(allow file-read-metadata)",
        "(allow file-read* " + " ".join(f"(subpath {_quoted(p)})" for p in allowed) + ")",
        "(deny file-write*)",
        "(allow file-write* "
        + " ".join(f"(subpath {_quoted(Path(p).resolve())})" for p in write)
        + ' (literal "/dev/null") (literal "/dev/dtracehelper"))',
        # A link left behind would send what Apollo writes later, unsandboxed, somewhere else.
        "(deny file-write-create (vnode-type SYMLINK))",
    ]
    if window:
        lines.append("(allow mach-lookup " + " ".join(f"(global-name {_quoted(n)})" for n in _WINDOW) + ")")
    if keep:
        # A regex string is read as written: escaping it as a path would change what it matches.
        lines.append(f'(deny file-write* (regex #"{keep}"))')
    return "\n".join(lines)


def command(argv: Sequence[str], read: Sequence[Path] = (), write: Sequence[Path] = (), keep: str = "",
            window: bool = False) -> list[str]:
    """`argv` to run sandboxed. The first item is the program."""
    program = shutil.which(str(argv[0])) or str(argv[0])
    rules = profile([_install(program), *read], write, keep, window)
    return [SANDBOX, "-p", rules, program, *map(str, argv[1:])]


def environment(home: Path) -> dict[str, str]:
    """Without the person's variables, which may hold keys. `home` must be writable."""
    env = {k: v for k, v in os.environ.items() if k in _KEPT}
    return env | {"HOME": str(home), "TMPDIR": str(home)}


def main(args: list[str]) -> None:
    split = args.index("--")
    window = "--window" in args[:split]
    if window:
        args = [a for i, a in enumerate(args) if i >= split or a != "--window"]
        split -= 1
    given: dict[str, list[str]] = {"--read": [], "--write": [], "--keep": []}
    for flag, value in zip(args[:split:2], args[1:split:2]):
        given[flag].append(value)
    wrapped = command(args[split + 1:], [Path(p) for p in given["--read"]],
                      [Path(p) for p in given["--write"]], "|".join(given["--keep"]), window)
    # The caller made the environment: only the temporary folder has to be one of ours.
    os.execve(SANDBOX, wrapped, os.environ | {"TMPDIR": given["--write"][-1]})


if __name__ == "__main__":
    main(sys.argv[1:])
