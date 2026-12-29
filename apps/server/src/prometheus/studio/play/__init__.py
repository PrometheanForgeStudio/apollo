"""Run the game, or a task's branch of it: its log, a picture of it, its tests and its export.

Godot games, three.js games built with Vite, Unreal games and Unity games (see `engines`).

A run from Apollo keeps its own save files in `<data dir>/studio/saves/<project>`, so trying a
game never touches the save of the person who plays it.

One run at a time, held by this server process. The log is in `<data dir>/studio/play/`,
pictures in the project's `apollo/shots/`,
exported builds in `<data dir>/studio/exports/`.
"""

from prometheus.studio.play.consent import set_unattended, unattended
from prometheus.studio.play.live import screenshot, send_input, shot
from prometheus.studio.play.model import PlayError
from prometheus.studio.play.results import (
    branch_tests,
    compared,
    criteria_states,
    last_results,
    task_checks,
)
from prometheus.studio.play.session import program, start, status, stop

__all__ = [
    "PlayError",
    "branch_tests",
    "compared",
    "criteria_states",
    "last_results",
    "program",
    "screenshot",
    "send_input",
    "set_unattended",
    "shot",
    "start",
    "status",
    "stop",
    "task_checks",
    "unattended",
]
