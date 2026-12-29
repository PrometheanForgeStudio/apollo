"""What an agent can do with the game itself: know it, design it, plan it, run it and play it.

Running and exporting execute the game's code, so they ask the admin in the chat each time, unless
the person turned that off for the project. Playing a game that is already running does not ask.
"""

from pydantic_ai import Tool

from prometheus.studio.agent_context import PROPOSES
from prometheus.studio.game_tools.board import (
    edit_design,
    game_overview,
    plan_task,
    read_design,
    update_task,
    write_design,
)
from prometheus.studio.game_tools.running import (
    RUNS,
    GameEvent,
    export_game,
    game_input,
    game_log,
    game_picture,
    game_watch,
    install_packages,
    run_editor_script,
    simulate_game,
    start_game,
    stop_game,
)

__all__ = [
    "GAME_TOOLS",
    "GameEvent",
    "edit_design",
    "export_game",
    "game_input",
    "game_log",
    "game_overview",
    "game_picture",
    "game_watch",
    "install_packages",
    "plan_task",
    "read_design",
    "run_editor_script",
    "simulate_game",
    "start_game",
    "stop_game",
    "update_task",
    "write_design",
]

GAME_TOOLS = (
    Tool(game_overview),
    Tool(read_design),
    Tool(game_log),
    Tool(game_picture),
    Tool(game_watch),
    Tool(game_input, metadata={"proposes": True, "changes": True}),
    Tool(stop_game, metadata={"proposes": True, "changes": True}),
    *(
        Tool(f, requires_approval=True, metadata=PROPOSES)
        for f in (write_design, edit_design, plan_task, update_task)
    ),
    # Not `proposes`: they run code, so only the chat's Approve card can start them.
    Tool(start_game, requires_approval=True, metadata=RUNS),
    Tool(simulate_game, requires_approval=True, metadata=RUNS),
    Tool(run_editor_script, requires_approval=True, metadata=RUNS),
    Tool(export_game, requires_approval=True, metadata=RUNS),
    Tool(install_packages, requires_approval=True),
)
