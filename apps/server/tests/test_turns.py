"""A reply's events are kept: a browser can follow from the start or from where it broke off."""

import asyncio

from prometheus.assistant.turns import Emit, Turns


async def read(turns: Turns, last: str = "") -> list[str]:
    return [block async for block in turns.follow("chat", last)]


def names(blocks: list[str]) -> list[str]:
    return [line[7:] for b in blocks for line in b.split("\n") if line.startswith("event: ")]


def test_following_again_misses_nothing_and_repeats_nothing() -> None:
    async def scenario() -> None:
        turns = Turns()
        go = asyncio.Event()

        async def run(emit: Emit) -> None:
            emit("text", "a")
            await go.wait()
            emit("text", "b")

        turns.start("chat", 1, run)
        first = turns.follow("chat")
        start, a = await anext(first), await anext(first)
        await first.aclose()  # the connection broke
        assert turns.running("chat")
        go.set()
        last = a.split("\n")[0].removeprefix("id: ")
        assert names(await read(turns, last)) == ["text", "done"]
        assert names([start, a]) == ["start", "text"]
        assert names(await read(turns)) == ["start", "text", "text", "done"]
        assert names(await read(turns, "another:2"))[0] == "start"
        assert [(n.conversation_id, n.kind) for n in turns.news] == [("chat", "replied")]

    asyncio.run(scenario())


def test_output_that_grows_is_kept_once_and_a_stopped_reply_is_no_news() -> None:
    async def scenario() -> None:
        turns = Turns()

        async def run(emit: Emit) -> None:
            emit("tool_output", {"id": "1", "result": "a"})
            emit("tool_output", {"id": "1", "result": "ab"})
            await asyncio.Event().wait()

        turns.start("chat", 1, run)
        await asyncio.sleep(0)
        turns.stop("chat")
        assert names(await read(turns)) == ["start", "tool_output", "done"]
        assert not turns.news

    asyncio.run(scenario())


def test_the_person_is_told_when_the_reply_waits_for_them() -> None:
    async def scenario() -> None:
        turns = Turns()
        answered = asyncio.Event()

        async def asks_midway(emit: Emit) -> None:
            emit("permission", {"id": "1"})
            await answered.wait()

        turns.start("chat", 1, asks_midway)
        await asyncio.sleep(0)
        assert [n.kind for n in turns.news] == ["waiting"]
        answered.set()
        await read(turns)
        assert [n.kind for n in turns.news] == ["waiting", "replied"]

        async def ends_asking(emit: Emit) -> None:
            emit("waiting", None)

        turns.start("chat", 1, ends_asking)
        assert names(await read(turns)) == ["start", "done"]
        assert [n.kind for n in turns.news][2:] == ["waiting"]

    asyncio.run(scenario())
