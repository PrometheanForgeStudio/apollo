"""Running a program for an assistant tool, and stopping it with the reply."""

import asyncio
import os
import signal

OUTPUT_CHARS = 20_000


# What Windows programs cannot do without: its network calls fail with no SystemRoot, and it
# names the home and temporary folders its own way.
WINDOWS = (
    "SYSTEMROOT",
    "SYSTEMDRIVE",
    "COMSPEC",
    "PATHEXT",
    "TEMP",
    "TMP",
    "USERPROFILE",
    "APPDATA",
    "LOCALAPPDATA",
)


def environment(*extra: str) -> dict[str, str]:
    """Only what a program needs: this process's environment can hold keys."""
    names = ("PATH", "HOME", "LANG", *(WINDOWS if os.name == "nt" else ()), *extra)
    return {k: os.environ[k] for k in names if k in os.environ}


async def run(argv: list[str], timeout: float, env: dict[str, str]) -> str:
    """Run one program, without a shell, and return its exit code and output."""
    try:
        process = await asyncio.create_subprocess_exec(
            *argv,
            stdin=asyncio.subprocess.DEVNULL,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.STDOUT,
            env=env,
            start_new_session=True,
        )
    except OSError as exc:
        return f"Couldn't start it: {exc}"
    output = bytearray()

    async def read() -> None:
        assert process.stdout is not None
        while chunk := await process.stdout.read(4096):
            output.extend(chunk)
            del output[:-OUTPUT_CHARS]
        await process.wait()

    try:
        await asyncio.wait_for(read(), timeout)
    except TimeoutError:
        return f"Stopped after {timeout} seconds.\n{output.decode(errors='replace')}"
    finally:
        # Also on cancel (the admin pressed Stop): don't leave it, or its children, running.
        if process.returncode is None:
            if hasattr(os, "killpg"):
                os.killpg(process.pid, signal.SIGKILL)
            else:
                process.kill()
    return f"Exit code {process.returncode}\n{output.decode(errors='replace')}"
