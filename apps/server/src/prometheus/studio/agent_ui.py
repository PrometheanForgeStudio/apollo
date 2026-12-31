"""What Apollo adds to the interface an agent draws in the chat: its files are this project's asset
files, named by id, and its guidance is about the library. The tool itself is the template's
(prometheus.assistant.interface); the web app draws the files (components/studio/agent-ui.tsx).
"""

from pydantic_ai import ModelRetry

from prometheus.assistant.interface import (
    Block,
    File,
    Input,
    applied,
    current,
    listed,
    ui_tools,
)
from prometheus.studio import assets
from prometheus.studio.projects import ProjectStore
from prometheus.tooling import ToolContext

__all__ = ["GUIDE", "UI_TOOLS", "Block", "File", "Input", "applied", "current", "listed", "ready",
           "show_ui"]


def _check_file(context: ToolContext, file: File | Block) -> None:
    """Sends the model back for a file this project's library does not have."""
    project = ProjectStore(context.data_dir).active()
    try:
        found = assets.version_file(project, file.asset_id, file.version, file.path)
    except ValueError as exc:
        raise ModelRetry(str(exc)) from None
    if found is None:
        raise ModelRetry(f"No file {file.path!r} in {file.asset_id} {file.version}: see show_asset")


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
- The newest interface may stay on a canvas beside the chat. To change it, call show_ui with \
change set and only the blocks that differ or are new, by their ids; name ids in `remove` to \
take blocks away. Leave change unset for something else altogether.
- When asked what to do next, look at the project first, then offer actions.
Use this app's tools to read the library, not the files in its folder."""

UI_TOOLS = ui_tools(_check_file, GUIDE)
show_ui = UI_TOOLS[0].function
ready = UI_TOOLS[0].metadata["ready"]
