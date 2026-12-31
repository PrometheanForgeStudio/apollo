"""The two things each app does its own way: where an agent's work on a task happens, and how the
result is checked. A game app works on a branch and runs tests; a video app might render a draft
for someone to watch."""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING, Protocol

if TYPE_CHECKING:
    from muse_studio.projects import Project


class WorkError(ValueError):
    pass


class Work(Protocol):
    """A place of its own for a task's changes, which a person accepts or discards.

    A piece of work has an id and a status: "open", "merged" or "discarded".
    """

    def open(self, data_dir: Path, project: Project) -> dict[str, str]:
        """The open work of each task, by task id."""

    def status(self, data_dir: Path, project: Project, work_id: str) -> str:
        """Raises WorkError when it is gone."""

    def start(self, data_dir: Path, project: Project, task_id: str) -> dict:
        """The task's work, made the first time: at least its `id`."""

    def link(self, data_dir: Path, project: Project, work_id: str, key: str, chat: str) -> None:
        """Remember a chat, so that its agent works there."""

    def chats(self, data_dir: Path, project: Project, work_id: str) -> list[str]: ...

    def changes(self, data_dir: Path, project: Project, work_id: str) -> dict:
        """What was changed: `files`, and a `version` naming exactly that."""

    def blocked(self, data_dir: Path, project: Project) -> set[str]:
        """The open work that failed its checks too often."""

    def ask(self, project: Project, task: dict, work: dict) -> str:
        """What the agent is told to do the task."""

    def review_ask(self, task: dict, changes: dict, checks: list[dict]) -> str:
        """What the reviewer is told. Its reply ends `VERDICT: approve` or `VERDICT: changes`."""


class Checks(Protocol):
    def of_task(self, data_dir: Path, project: Project, task: dict) -> list[dict]:
        """Each of the task's criteria as `{"criterion", "state"}`; "failed" stops approval."""
