"""Changed files, as topics the open page is told about."""

import asyncio
from pathlib import Path

from prometheus.studio.changes import topics, watch

RUNS = Path("/data/studio/runs")
LIBRARY = Path("/game/apollo/assets")


def of(path: Path) -> set[str]:
    return topics(path, RUNS, LIBRARY)


def test_a_run_and_its_heartbeat():
    assert of(RUNS / "abc" / "record.json") == {"runs", "run:abc"}
    assert of(RUNS / "abc" / "log") == {"runs", "run:abc"}
    assert of(RUNS / "abc" / "alive") == set()
    assert of(RUNS / "abc" / "record.tmp") == set()
    assert of(RUNS / "abc") == set()
    assert topics(RUNS / "abc", RUNS, LIBRARY, added=True) == {"runs", "run:abc"}


def test_the_library():
    assert of(LIBRARY / "crate" / "notes.json") == {"assets", "asset:crate"}
    record = LIBRARY / "crate" / "versions" / "v0001" / "version.json"
    assert of(record) == {"assets", "asset:crate", "versions"}
    assert of(LIBRARY / "batches" / "b1.json") == {"batches"}
    assert of(LIBRARY / ".crate.part" / "asset.json") == set()
    assert of(Path("/elsewhere/file")) == set()


def test_watching_says_what_changed_also_in_a_library_made_later(tmp_path: Path):
    runs, library = tmp_path / "runs", tmp_path / "library"

    async def main() -> None:
        stop = asyncio.Event()
        found = watch(runs, library, stop)

        async def until(topic: str) -> None:
            while topic not in await anext(found):
                pass

        assert await asyncio.wait_for(anext(found), 10) == set()
        assert not library.exists()
        (runs / "abc").mkdir()
        (runs / "abc" / "record.json").write_text("{}")
        await asyncio.wait_for(until("run:abc"), 10)
        library.mkdir()
        await asyncio.wait_for(until("versions"), 10)
        # The watcher now covers the library itself.
        waiting = asyncio.ensure_future(until("asset:crate"))
        for _ in range(20):
            (library / "crate").mkdir(exist_ok=True)
            (library / "crate" / "notes.json").write_text("[]")
            if (await asyncio.wait({waiting}, timeout=0.5))[0]:
                break
        await asyncio.wait_for(waiting, 10)
        stop.set()
        await found.aclose()

    asyncio.run(main())
