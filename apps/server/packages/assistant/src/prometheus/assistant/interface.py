"""An interface the assistant asks the web app to draw in the chat, from a fixed set of blocks.

The agent describes what to show; the web app draws it with its own components
(packages/assistant/src/agent-ui.tsx) from the call's arguments. Nothing the model writes is run
in the app's page; a `custom` block is a page of its own, which the person may run in a sandbox.

A `model`, `image`, `audio`, `video` or `gallery` block names files the app holds. An app that
has such files gives `ui_tools` a check for them, and its web side draws them (`renderFile` in the
assistant's extension); without one those blocks are refused.
"""

import json
import math
from collections.abc import Callable
from typing import Annotated, Literal

from pydantic import BaseModel, BeforeValidator, Field
from pydantic_ai import ModelRetry, RunContext, Tool
from pydantic_ai.messages import ModelMessage, ToolCallPart, ToolReturnPart

from prometheus.tooling import ToolContext


class Entry(BaseModel):
    label: str = Field(max_length=200)
    value: str | float = ""
    message: str = Field(default="", max_length=2000)
    """actions and suggestions: what is sent as the person's message when they press it.
    test_results: why it failed."""
    status: Literal["", "pending", "running", "done", "passed", "failed", "skipped"] = ""
    """plan, task, queue and test_results: where this one stands."""
    url: str = Field(default="", max_length=2000, pattern=r"^(https?://.*)?$")
    """sources: the page."""


class Input(BaseModel):
    name: str = Field(max_length=60)
    label: str = Field(max_length=200)
    kind: Literal["text", "number", "select", "choice", "multi", "slider", "toggle"] = "text"
    options: list[str] = Field(default_factory=list, max_length=20)
    """What can be picked. select: from a list. choice: one of a few, shown as chips.
    multi: any number of them."""
    default: str | float | bool = ""
    min: float = 0
    max: float = 100


class File(BaseModel):
    asset_id: str
    version: str
    path: str
    """A file of that version."""
    label: str = Field(default="", max_length=200)


class Block(BaseModel):
    type: Literal[
        "text",
        "stats",
        "table",
        "bars",
        "line",
        "model",
        "image",
        "audio",
        "video",
        "gallery",
        "code",
        "form",
        "actions",
        "suggestions",
        "plan",
        "task",
        "queue",
        "file_tree",
        "terminal",
        "test_results",
        "stack_trace",
        "sources",
        "custom",
    ]
    id: str = Field(default="", max_length=40)
    """What a later change names the block by. One is given if left empty."""
    title: str = Field(default="", max_length=200)
    half: bool = False
    """Half the width: blocks in a row with this sit side by side."""
    tab: str = Field(default="", max_length=40)
    """A tab's name. Blocks in a row with this make one set of tabs, shown one tab at a time."""
    text: str = Field(default="", max_length=20_000)
    """custom: one complete HTML document with its CSS and JavaScript inline.
    text: Markdown. code: the source. form: the label of its button. terminal: the output.
    stack_trace: the whole traceback. terminal takes its command from `title`."""
    height: int = Field(default=360, ge=120, le=800)
    """custom: how tall it is, in pixels."""
    language: str = Field(default="", max_length=30)
    items: list[Entry] = Field(default_factory=list, max_length=50)
    """stats: label and value. bars and line: label and a number as value; for several series
    give columns and rows. actions and suggestions: label and message. plan,
    task, queue: label and status. test_results: label, status (passed, failed or skipped)
    and message. file_tree: a
    label per file path. sources: label and url."""
    columns: list[str] = Field(default_factory=list, max_length=12)
    rows: list[list[str | float]] = Field(default_factory=list, max_length=200)
    """table: its cells. bars and line with several series: a label, then a number per series,
    which `columns` names after its first entry."""
    fields: list[Input] = Field(default_factory=list, max_length=12)
    asset_id: str = ""
    version: str = ""
    path: str = ""
    """model, image, audio, video: a file of that version."""
    files: list[File] = Field(default_factory=list, max_length=48)
    """gallery: tiles that open large, for several pictures, models, sounds or videos."""


MAX_SERIES = 4
"""The chart colours checked for colour-blind readers, in packages/assistant."""

# What each type of block draws. Without it the person gets an empty box.
NEEDS = {
    "text": "text",
    "code": "text",
    "terminal": "text",
    "stack_trace": "text",
    "table": "rows",
    "form": "fields",
    "gallery": "files",
    "custom": "text",
    **dict.fromkeys(
        (
            "stats",
            "actions",
            "suggestions",
            "plan",
            "task",
            "queue",
            "file_tree",
            "test_results",
            "sources",
        ),
        "items",
    ),
}


def _check_chart(block: Block) -> None:
    """A value that is no number would be drawn as a gap, so it is sent back."""
    if block.rows:
        series = len(block.columns) - 1
        if not 0 < series <= MAX_SERIES or any(len(r) != series + 1 for r in block.rows):
            raise ModelRetry(
                f"A {block.type} block's rows are a label and a number per series, up to "
                f"{MAX_SERIES}, which `columns` names after its first entry"
            )
        values = [v for row in block.rows for v in row[1:]]
    elif block.items:
        values = [entry.value for entry in block.items]
    else:
        raise ModelRetry(f"A {block.type} block needs `items`, or `columns` and `rows`")
    for value in values:
        try:
            finite = math.isfinite(float(value))
        except ValueError:
            finite = False
        if not finite:
            raise ModelRetry(f"A {block.type} block takes numbers without units, not {value!r}")


FileCheck = Callable[[ToolContext, File | Block], None]
"""Raises ModelRetry for a file the app does not have. Gets what names it: `asset_id`,
`version` and `path`."""


def _check(context: ToolContext, check_file: FileCheck | None, block: Block) -> None:
    """Sends the model back for a block that would draw wrong."""
    if (needed := NEEDS.get(block.type)) and not getattr(block, needed):
        raise ModelRetry(f"A {block.type} block needs `{needed}`")
    if block.type in ("bars", "line"):
        _check_chart(block)
    for field in block.fields:
        if field.kind in ("select", "choice", "multi") and not field.options:
            raise ModelRetry(f"A {field.kind} field needs `options`")
    if block.type == "gallery":
        named = block.files
    elif block.type in ("model", "image", "audio", "video"):
        named = [block]
    else:
        return
    if check_file is None:
        raise ModelRetry(f"This app has no files to show: leave out the {block.type} block")
    for file in named:
        check_file(context, file)


def listed(value: object) -> object:
    """A list that a model sent as JSON text, which some do, at times with a closing bracket
    too many. Anything else is given back as it is. The web app does the same
    (packages/assistant/src/surfaces.ts)."""
    if not isinstance(value, str):
        return value
    text = value.strip()
    try:
        found, end = json.JSONDecoder().raw_decode(text)
    except ValueError:
        return value
    return found if isinstance(found, list) and not text[end:].strip("]} \n") else value


def _list_given(value: object) -> object:
    """`listed`, saying where the text breaks: "not a list" alone gets the same text again."""
    found = listed(value)
    if isinstance(found, str):
        try:
            json.loads(found)
        except json.JSONDecodeError as exc:
            near = found[max(exc.pos - 40, 0) : exc.pos + 40]
            raise ValueError(
                f"Send a JSON array, not text. This text also breaks at character {exc.pos} "
                f"({exc.msg}), near: {near}"
            ) from None
    return found


def applied(surface: list[dict], blocks: list[dict], remove: list[str]) -> list[dict]:
    """A surface with a change on it: a block with a known id takes that one's place, any other
    goes at the end. The web app does the same (packages/assistant/src/surfaces.ts)."""
    found = [b for b in surface if b["id"] not in remove]
    used = {b["id"] for b in found} | {b.get("id") for b in blocks}
    for block in blocks:
        name, number = block.get("id"), 1
        if not name:
            while f"b{number}" in used:
                number += 1
            name = f"b{number}"
            used.add(name)
        at = next((i for i, b in enumerate(found) if b["id"] == name), len(found))
        found[at : at + 1] = [{**block, "id": name}]
    return found


def current(messages: list[ModelMessage]) -> list[dict]:
    """The surface the chat's earlier calls left, as far as the history still holds them. A
    question alone stays in the chat, so it is not one."""
    # A call that was sent back has a return too, marked as such.
    shown = {
        p.tool_call_id
        for m in messages
        for p in m.parts
        if isinstance(p, ToolReturnPart) and p.outcome not in ("failed", "retried", "denied")
    }
    surface: list[dict] = []
    for message in messages:
        for part in message.parts:
            if not isinstance(part, ToolCallPart) or part.tool_name != "show_ui":
                continue
            if part.tool_call_id not in shown:
                continue
            try:
                args = part.args_as_dict()
                base = surface if args.get("change") is True else []
                blocks, remove = listed(args.get("blocks")), listed(args.get("remove"))
                found = applied(base, blocks or [], remove or [])
            except (ValueError, TypeError, AttributeError, KeyError):
                continue
            if any(b.get("type") != "form" for b in found):
                surface = found
    return surface


# Told to every agent that has the tool: without it, models answer in text.
GUIDE = """\
Show things in the chat with show_ui instead of describing them or sending the person to \
another page:
- To compare, use a table of what differs.
- For counts or sizes across several things, use bars or stats, and line for a change over time \
or steps.
- When you need settings or a choice before doing something, show a form or actions and end \
your reply: do nothing until the person answers.
- Only for what no other block can do, such as a calculator, a diagram or a small tool to try, \
use a custom block: a self-contained page. It has no network and no libraries, and nothing \
comes back from it, so ask for choices with a form instead.
- Keep it short to scroll: set half on two small blocks to put them side by side, and tab to \
keep alternatives or details apart.
- The newest interface may stay on a canvas beside the chat. To change it, call show_ui with \
change set and only the blocks that differ or are new, by their ids; name ids in `remove` to \
take blocks away. Leave change unset for something else altogether."""


def ui_tools(check_file: FileCheck | None = None, guide: str = GUIDE) -> tuple[Tool, ...]:
    """The `show_ui` tool. A feature of the app with files of its own returns this with its
    check, and takes the place of the default one."""

    def show_ui(
        ctx: RunContext[ToolContext],
        change: bool = False,
        blocks: Annotated[list[Block] | None, BeforeValidator(_list_given)] = None,
        remove: Annotated[list[str] | None, BeforeValidator(_list_given)] = None,
    ) -> str:
        """Show the person an interface in the chat, when it says more than text would: numbers,
        a comparison table, a chart, a model, picture, sound or video the app holds, a gallery of
        several of them, code, a form to collect settings before you make something, or buttons
        for the next step. It also draws
        the chat's own components: a plan you propose, a task with its steps, a to-do queue, a
        file tree, a terminal, test results, a stack trace and a list of sources. A form's answers
        and a button's message come back as the person's next message, so end your reply after
        calling this. It can't ask for approval: tools that need it ask by themselves.

        Args:
            change: Change the interface already shown instead of showing a new one. Send only the
                blocks that differ or are new.
            blocks: Shown top to bottom. In a change, a block takes the place of the one with its
                id, and one with a new id is added at the end.
            remove: In a change, the ids of blocks to take away.
        """
        given = [b.model_dump(exclude_unset=True) for b in blocks or []]
        named = [b["id"] for b in given if b.get("id")]
        if len(named) != len(set(named)):
            raise ModelRetry("Each block needs its own id")
        before = current(ctx.messages) if change else []
        # An agent outside the app's own models brings no history: its change can't be checked.
        known = not change or bool(before)
        if known and (missing := set(remove or []) - {b["id"] for b in before}):
            raise ModelRetry(f"No block {sorted(missing)}: there are {[b['id'] for b in before]}")
        for block in given:
            # Without an id it would be added beside the one it was meant to replace.
            same = [b["id"] for b in before if b["type"] == block["type"]]
            if same and not block.get("id"):
                raise ModelRetry(
                    f"To replace a {block['type']} block give its id ({', '.join(same)}). "
                    "To add another, give it a new id"
                )
        after = applied(before, given, remove or [])
        if not (0 < len(after) <= 20 if known else len(after) <= 20 and (given or remove)):
            raise ModelRetry("Give between 1 and 20 blocks")
        for block in blocks or []:
            _check(ctx.deps, check_file, block)
        if not known:
            return "Shown to the person."
        listed = ", ".join(
            f"{b['id']} ({b['type']}{': ' + b['title'] if b.get('title') else ''})" for b in after
        )
        return (
            f"Shown to the person. Blocks, by id: {listed}. To change it, call show_ui with "
            "change=true and only the blocks that differ."
        )

    def ready(context: ToolContext, args: dict, complete: bool) -> dict | None:
        """What of a call still being written can be drawn: the blocks from the top that are whole
        and would be accepted."""
        change = args.get("change") is True
        remove = listed(args.get("remove")) if change and complete else None
        blocks = listed(args.get("blocks", [] if remove else None))
        if not isinstance(blocks, list):
            return None
        # Until the call is complete, its last block may still grow.
        blocks = blocks[: 20 if complete else min(len(blocks) - 1, 20)]
        drawn = []
        for given in blocks:
            try:
                _check(context, check_file, Block.model_validate(given))
            except (ValueError, ModelRetry):
                break
            drawn.append(given)
        if not change:
            return {"blocks": drawn} if drawn else None
        if not drawn and not remove:
            return None
        return {"change": True, "blocks": drawn, **({"remove": remove} if remove else {})}

    # Small models often need a second or third go at the blocks.
    return (Tool(show_ui, metadata={"guide": guide, "ready": ready}, max_retries=3),)
