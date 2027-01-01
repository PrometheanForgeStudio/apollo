"""What the assistant can draw on besides its tools.

- Skills: `<data-dir>/assistant/skills/<name>/SKILL.md`, written by whoever runs the app.
  The model sees each one's name and description and loads the rest when it needs it.
- Search of the admin's own past chats.
- The plan of a chat, one per conversation in `<data-dir>/assistant/plans.db`.
"""

from __future__ import annotations

import asyncio
import posixpath
import re
from collections.abc import Sequence
from pathlib import Path
from typing import Any

import yaml
from pydantic_ai.capabilities import AbstractCapability
from pydantic_ai.messages import ModelMessage, TextPart, UserPromptPart
from pydantic_ai.workspaces import FileEntry, WorkspaceRef
from pydantic_ai_harness import ConversationSearch, Planning, Skills
from pydantic_ai_harness.conversation_search import HistoryMatch
from pydantic_ai_harness.planning import PlanItem, SqlitePlanStore
from sqlalchemy import Engine
from sqlmodel import Session, col, select

from prometheus import catalog
from prometheus.assistant import history
from prometheus.db.models import AiConversation

PLAN_TOOL = "write_plan"
SKILLS_ROOT = "/skills"
SKILL_CATALOG = "skills"
SEARCHED_CHATS = 200
SKILL_NAME = re.compile(r"^[a-z0-9][a-z0-9-]{0,63}$")


def own_skills(data_dir: Path) -> Path:
    return data_dir / "assistant" / "skills"


def skill_folders(data_dir: Path, app_roots: Sequence[Path]) -> dict[str, tuple[Path, bool]]:
    """Every skill by name, with whether it is the admin's own. The app's win, then the
    admin's, then the catalog's, which takes its item's name too if the name is taken.

    The app may group its skills in folders, one level deep. The admin's are not grouped."""
    found: dict[str, tuple[Path, bool]] = {}
    for root, own in [*((r, False) for r in app_roots), (own_skills(data_dir), True)]:
        grouped = [] if own else root.glob("*/*/SKILL.md")
        for skill in sorted([*root.glob("*/SKILL.md"), *grouped]):
            if SKILL_NAME.fullmatch(skill.parent.name):
                found.setdefault(skill.parent.name, (skill.parent, own))
    for item, entry, folder in catalog.entries(data_dir, "skill"):
        name = entry.name
        taken = f"{item}-{name}"[:64] if name in found else name
        found.setdefault(taken, (folder, False))
    return found


def read_skill_file(folder: Path) -> tuple[str, str]:
    """A skill's description and instructions. A hand-written file may have no header."""
    text = (folder / "SKILL.md").read_text("utf-8")
    header = re.match(r"---\n(.*?)\n---\n(.*)", text, re.S)
    if not header:
        return "", text.strip()
    try:
        about = yaml.safe_load(header[1])
    except yaml.YAMLError:
        about = None
    description = about.get("description") if isinstance(about, dict) else None
    return str(description or ""), header[2].strip()


class SkillsFolder:
    """A read-only workspace over the skills folder, on every OS."""

    def __init__(self, folder: Path, hidden: Sequence[str] = ()) -> None:
        self._folder = folder.resolve()
        self._hidden = frozenset(hidden)
        self.ref = WorkspaceRef(provider="skills", id="skills")

    async def working_dir(self) -> str:
        return SKILLS_ROOT

    def _host(self, path: str) -> Path:
        clean = posixpath.normpath(path)
        if clean == SKILLS_ROOT:
            return self._folder
        if not clean.startswith(SKILLS_ROOT + "/"):
            raise PermissionError(f"outside the skills folder: {path!r}")
        found = self._folder.joinpath(*clean[len(SKILLS_ROOT) + 1 :].split("/")).resolve()
        inside = found.is_relative_to(self._folder)
        if not inside or self._hidden.intersection(found.relative_to(self._folder).parts[:1]):
            raise PermissionError(f"outside the skills folder: {path!r}")
        return found

    def _entry(self, path: str, host: Path) -> FileEntry:
        is_dir = host.is_dir()
        size = None if is_dir else host.stat().st_size
        return FileEntry(name=posixpath.basename(path), path=path, is_dir=is_dir, size=size)

    async def read_bytes(self, path: str) -> bytes:
        return await asyncio.to_thread(self._host(path).read_bytes)

    async def stat(self, path: str) -> FileEntry:
        return await asyncio.to_thread(self._entry, path, self._host(path))

    async def list_dir(self, path: str) -> Sequence[FileEntry]:
        host = self._host(path)
        base = posixpath.normpath(path)

        def entries() -> list[FileEntry]:
            return [
                self._entry(posixpath.join(base, child.name), child)
                for child in sorted(host.iterdir(), key=lambda c: c.name)
                if not (host == self._folder and child.name in self._hidden)
            ]

        return await asyncio.to_thread(entries)

    async def exists(self, path: str) -> bool:
        try:
            host = self._host(path)
        except PermissionError:
            return False
        return await asyncio.to_thread(host.exists)

    async def realpath(self, path: str) -> str:
        return posixpath.normpath(path)

    async def write_bytes(self, path: str, data: bytes) -> None:
        raise PermissionError("the skills folder is read-only")

    async def make_dir(self, path: str) -> None:
        raise PermissionError("the skills folder is read-only")

    async def remove(self, path: str) -> None:
        raise PermissionError("the skills folder is read-only")


def skills(data_dir: Path, hidden: Sequence[str] = ()) -> list[AbstractCapability[Any]]:
    folder = own_skills(data_dir)
    folder.mkdir(parents=True, exist_ok=True)
    return [
        Skills(
            SKILLS_ROOT,
            workspace=SkillsFolder(folder, hidden),
            missing_directories="skip",
            duplicate_names="keep_first",
        )
    ]


def _words(text: str) -> list[str]:
    return re.findall(r"\w+", text.casefold())


def _said(message: ModelMessage) -> str:
    """What was typed and answered. Tool results are left out: they were data."""
    return " ".join(
        part.content
        for part in message.parts
        if isinstance(part, TextPart | UserPromptPart) and isinstance(part.content, str)
    )


class PastChats:
    """Searches one admin's chats, the current one included."""

    def __init__(self, engine: Engine, user_id: int) -> None:
        self.engine = engine
        self.user_id = user_id

    def _search(self, query: str, limit: int, context_lines: int) -> list[HistoryMatch]:
        wanted = set(_words(query))
        statement = (
            select(AiConversation)
            .where(AiConversation.user_id == self.user_id)
            .order_by(col(AiConversation.updated_at).desc())
            .limit(SEARCHED_CHATS)
        )
        with Session(self.engine) as db:
            rows = db.exec(statement).all()
        found: list[tuple[int, int, str, list[ModelMessage]]] = []
        for age, row in enumerate(rows):
            messages = history.load(row.transcript or row.history)
            seen = -1
            for i, message in enumerate(messages):
                score = len(wanted.intersection(_words(_said(message))))
                if score and i > seen:
                    start = max(0, i - context_lines)
                    seen = i + context_lines
                    found.append((-score, age, row.id, messages[start : seen + 1]))
        found.sort(key=lambda f: f[:2])
        return [
            HistoryMatch(messages=messages, conversation_id=chat)
            for _, _, chat, messages in found[:limit]
        ]

    async def search(
        self,
        query: str,
        *,
        conversation_id: str | None,
        run_id: str | None,
        limit: int,
        context_lines: int,
    ) -> list[HistoryMatch]:
        return await asyncio.to_thread(self._search, query, limit, context_lines)


def past_chats(engine: Engine, user_id: int) -> list[AbstractCapability[Any]]:
    # "all" is the source's whole corpus, which is this admin's chats and no one else's.
    return [ConversationSearch(PastChats(engine, user_id), scope="all", context_lines=2)]


# --------------------------------------------------------------------------------- plans


def _plan_store(data_dir: Path, conversation_id: str) -> SqlitePlanStore:
    folder = data_dir / "assistant"
    folder.mkdir(parents=True, exist_ok=True)
    return SqlitePlanStore(str(folder / "plans.db"), session=f"conv-{conversation_id}")


def planning(data_dir: Path, conversation_id: str) -> list[AbstractCapability[Any]]:
    # One tool: every schema is paid for on every request, and local models are small.
    return [Planning(store=_plan_store(data_dir, conversation_id), tools=[PLAN_TOOL])]


async def plan_of(data_dir: Path, conversation_id: str) -> list[PlanItem]:
    if not (data_dir / "assistant" / "plans.db").exists():
        return []
    return await _plan_store(data_dir, conversation_id).get_items()


async def delete_plan(data_dir: Path, conversation_id: str) -> None:
    if (data_dir / "assistant" / "plans.db").exists():
        await _plan_store(data_dir, conversation_id).set_items([])
