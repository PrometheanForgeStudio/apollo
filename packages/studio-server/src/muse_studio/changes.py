"""What changed on disk, as topics for the open page.

Pipelines and agents write the library and the run records themselves, so the files are watched
rather than the server's own routes. A topic says what to load again, never what it now holds:

    runs, run:<id>                 run records, progress and logs
    assets, asset:<id>             anything in an asset's folder
    versions                       an asset or version record (approval gates live there)
    batches                        batch records
"""

import asyncio
from collections.abc import AsyncIterator
from pathlib import Path

from watchfiles import Change, DefaultFilter, awatch

from hephaestus_server.library_format import ASSET_FILE, VERSION_FILE

RECHECK_MS = 1000
"""How often a folder that did not exist yet is looked for."""


def topics(path: Path, runs: Path, library: Path, added: bool = False) -> set[str]:
    """The topics one changed file stands for. Paths are resolved."""
    if path.is_relative_to(runs):
        parts = path.relative_to(runs).parts
        # `alive` is a heartbeat, touched twice a second.
        # A new run's folder counts: on Linux what is written into it right away can go unseen.
        if added and len(parts) == 1:
            return {"runs", f"run:{parts[0]}"}
        if len(parts) < 2 or parts[-1] == "alive" or parts[-1].endswith(".tmp"):
            return set()
        return {"runs", f"run:{parts[0]}"}
    if path.is_relative_to(library):
        parts = path.relative_to(library).parts
        if not parts or parts[0].startswith(".") or parts[-1].endswith(".tmp"):
            return set()
        if parts[0] == "batches":
            return {"batches"}
        found = {"assets", f"asset:{parts[0]}"}
        if parts[-1] in (ASSET_FILE, VERSION_FILE):
            found.add("versions")
        return found
    return set()


async def watch(runs: Path, library: Path, stop: asyncio.Event) -> AsyncIterator[set[str]]:
    """Sets of topics as files change, until `stop`. The first one is empty: watching has begun."""
    runs.mkdir(parents=True, exist_ok=True)
    runs = runs.resolve()
    started = False
    while not stop.is_set():
        roots = [runs]
        if library.is_dir():  # never made here: it may be inside a game repository
            library = library.resolve()
            roots.append(library)
        async for changes in awatch(
            *roots,
            watch_filter=DefaultFilter(),
            debounce=1000,
            step=200,
            rust_timeout=RECHECK_MS,
            yield_on_timeout=True,
            stop_event=stop,
        ):
            found = set().union(
                *(topics(Path(p), runs, library, c == Change.added) for c, p in changes)
            )
            if found or not started:
                started = True
                yield found
            if len(roots) == 1 and library.is_dir():
                found = {"assets", "versions", "batches"}  # it appeared, maybe with files in it
                yield found
                break
