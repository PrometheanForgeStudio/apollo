"""Interface an agent asks Apollo to draw in the chat, from a fixed set of blocks.

The agent describes what to show; the web app draws it with its own components
(components/studio/agent-ui.tsx) from the call's arguments. Files are only ever this project's
asset files, named by id. Nothing the model writes is run in the app's page; a `custom` block is
a page of its own, which the person may run in a sandbox (ADR 0012: what that does not stop).
"""

import math
from typing import Literal

from pydantic import BaseModel, Field
from pydantic_ai import ModelRetry, RunContext, Tool

from prometheus.studio import assets
from prometheus.studio.projects import Project, ProjectStore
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
    """A file of that version, as show_asset lists it."""
    label: str = Field(default="", max_length=200)


class Block(BaseModel):
    type: Literal[
        "text", "stats", "table", "bars", "line", "model", "image", "audio", "video",
        "gallery", "code", "form", "actions",
        "suggestions", "plan", "task", "queue", "file_tree", "terminal", "test_results",
        "stack_trace", "sources", "custom",
    ]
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
    """model, image, audio, video: a file of that version, as show_asset lists it."""
    files: list[File] = Field(default_factory=list, max_length=48)
    """gallery: tiles that open large, for several pictures, models, sounds or videos."""


MAX_SERIES = 4
"""The chart colours checked for colour-blind readers, in packages/assistant."""

# What each type of block draws. Without it the person gets an empty box.
NEEDS = {
    "text": "text", "code": "text", "terminal": "text", "stack_trace": "text",
    "table": "rows", "form": "fields", "gallery": "files", "custom": "text",
    **dict.fromkeys(
        ("stats", "actions", "suggestions", "plan", "task", "queue", "file_tree",
         "test_results", "sources"),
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


def _check(project: Project, block: Block) -> None:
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
    for file in named:
        try:
            found = assets.version_file(project, file.asset_id, file.version, file.path)
        except ValueError as exc:
            raise ModelRetry(str(exc)) from None
        if found is None:
            raise ModelRetry(
                f"No file {file.path!r} in {file.asset_id} {file.version}: see show_asset"
            )


def show_ui(ctx: RunContext[ToolContext], blocks: list[Block]) -> str:
    """Show the person an interface in the chat, when it says more than text would: numbers,
    a comparison table, a chart, a model, picture, sound or video of an asset, a gallery of
    several of them, code, a form to collect settings before you make something, or buttons
    for the next step. It also draws
    the chat's own components: a plan you propose, a task with its steps, a to-do queue, a
    file tree, a terminal, test results, a stack trace and a list of sources. A form's answers
    and a button's message come back as the person's next message, so end your reply after
    calling this. It can't ask for approval: tools that need it ask by themselves.

    Args:
        blocks: Shown top to bottom.
    """
    if not 0 < len(blocks) <= 20:
        raise ModelRetry("Give between 1 and 20 blocks")
    project = ProjectStore(ctx.deps.data_dir).active()
    for block in blocks:
        _check(project, block)
    return "Shown to the person."


def ready(context: ToolContext, args: dict, complete: bool) -> dict | None:
    """What of a call still being written can be drawn: the blocks from the top that are whole
    and would be accepted."""
    blocks = args.get("blocks")
    if not isinstance(blocks, list):
        return None
    # Until the call is complete, its last block may still grow.
    blocks = blocks[: 20 if complete else min(len(blocks) - 1, 20)]
    drawn = []
    project = ProjectStore(context.data_dir).active()
    for given in blocks:
        try:
            _check(project, Block.model_validate(given))
        except (ValueError, ModelRetry):
            break
        drawn.append(given)
    return {"blocks": drawn} if drawn else None


# Told to every agent that has the tool: without it, models answer in text, or read the
# library's files, and go on to make something while a form still waits.
GUIDE = """\
Show things in the chat with show_ui instead of describing them or sending the person to \
another page:
- To show an asset, find its files with show_asset and use a model, image, audio or video \
block. It doesn't have to be published or approved first.
- To compare, use a table of what differs and a gallery of the files.
- For counts or sizes across several things, use bars or stats, and line for a change over time \
or steps.
- When you need settings or a choice before making something, show a form or actions and end \
your reply: make nothing until the person answers.
- Only for what no other block can do, such as a calculator, a diagram or a small tool to try, \
use a custom block: a self-contained page. It has no network and no libraries, can't read the \
project, and nothing comes back from it, so ask for choices with a form instead.
- Keep it short to scroll: set half on two small blocks to put them side by side, and tab to \
keep alternatives or details apart.
- The newest interface may stay on a canvas beside the chat. To change it, call show_ui again \
with the whole of it as it should be now, not only what changed.
- When asked what to do next, look at the project first, then offer actions.
Use this app's tools to read the library, not the files in its folder."""

# Small models often need a second or third go at the blocks.
UI_TOOLS = (Tool(show_ui, metadata={"guide": GUIDE, "ready": ready}, max_retries=3),)
