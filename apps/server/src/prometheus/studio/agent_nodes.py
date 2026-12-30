"""Answers a workflow's agent nodes (`tools.core.providers.agent`).

A run waiting on one has `agent-<node>.request.json` in its job folder. Each is answered by a chat
of its own, with the admin's models, agents and tools, so what it does is seen there and what
changes something waits for approval there, as in any chat.
"""

import asyncio
import json
import logging
import mimetypes
import os
import uuid
from pathlib import Path

from fastapi import Depends, FastAPI, HTTPException, Request
from pydantic_ai import BinaryContent
from sqlmodel import Session, col, select

from prometheus.api.chat import start_reply
from prometheus.api.settings import load_ai_settings
from prometheus.assistant import history
from prometheus.auth.deps import AdminUser
from prometheus.db.models import AiConversation, User
from prometheus.studio import team
from prometheus.studio.projects import ProjectStore
from prometheus.studio.runs import RunStore

log = logging.getLogger(__name__)

EVERY = 1.0
INLINE_CHARS = 20_000
PICTURE_BYTES = 5 * 1024 * 1024
PICTURES = 6


def _remember(request: Request, me: AdminUser) -> None:
    """Who is using the studio and where this server listens, for the chats of agent nodes."""
    request.app.state.agent_nodes_caller = (request.scope.get("server"), me.user.id)


remember = Depends(_remember)


def _message(project, asked: dict) -> tuple[str, list]:
    """The message that starts the chat, and what is attached to it."""
    parts = []
    if asked.get("role"):
        role = team.roles(project).get(asked["role"])
        if role is None:
            raise ValueError(f"There is no role {asked['role']}")
        parts.append(team.briefing(role))
    parts += [asked.get("instructions"), asked["prompt"]]
    attached: list = []
    pictures = 0
    listed = []
    for given in asked.get("files") or []:
        path = Path(given)
        listed.append(f"- {path}")
        media = mimetypes.guess_type(path.name)[0] or ""
        if media in ("image/png", "image/jpeg", "image/webp", "image/gif"):
            if pictures < PICTURES and path.stat().st_size <= PICTURE_BYTES:
                attached.append(BinaryContent(path.read_bytes(), media_type=media))
                pictures += 1
        elif path.stat().st_size <= INLINE_CHARS * 4:
            try:
                text = path.read_text(encoding="utf-8")
            except UnicodeDecodeError:
                continue
            if len(text) <= INLINE_CHARS:
                attached.append(history.attached(path.name, text))
    if listed:
        parts.append("Files you were given:\n" + "\n".join(listed))
    parts.append(
        "You are one step of an automated workflow. Your reply is this step's text output, so "
        "reply with the result itself. If the task is to make files (.png, .jpg, .webp, .glb, "
        f".wav, .ogg, .mp3, .py or .json), write them into {asked['out']}"
    )
    return "\n\n".join(filter(None, parts)), attached


class AgentNodes:
    def __init__(self, app: FastAPI) -> None:
        self.app = app
        self.chats: dict[Path, tuple[str, str]] = {}  # request file -> chat, model

    async def run(self) -> None:
        while True:
            try:
                self.step()
            except Exception:
                log.exception("couldn't advance the agent nodes")
            await asyncio.sleep(EVERY)

    def step(self) -> None:
        """Start a chat for each new request and answer those that finished. On the event loop."""
        runs = RunStore(self.app.state.settings.data_dir)
        waiting = set()
        for run in runs.all():
            if run["status"] != "running":
                continue
            for request in runs.dir(run["id"]).glob("agent-*.request.json"):
                if not request.with_name(_response(request)).exists():
                    waiting.add(request)
                    try:
                        self._advance(run, request)
                    except Exception as exc:  # the run must not wait on a step that broke
                        log.warning("agent node of run %s failed", run["id"], exc_info=True)
                        why = exc.detail if isinstance(exc, HTTPException) else str(exc)
                        self._answer(request, {"ok": False, "error": why})
        # The run was cancelled or gave up: nobody waits for these any more.
        for request in set(self.chats) - waiting:
            self.app.state.turns.stop(self.chats.pop(request)[0])

    def _advance(self, run: dict, request: Path) -> None:
        if request not in self.chats:
            self._start(run, request)
            return
        chat, model = self.chats[request]
        if self.app.state.turns.running(chat):
            return
        with Session(self.app.state.db.engine) as db:
            row = db.get(AiConversation, chat)
            messages = history.load(row.history if row else None)
        if history.unanswered(messages):
            return  # the admin has yet to approve a call or answer a question in the chat
        said = [
            p.text
            for m in history.ui_messages(messages)
            if m.role == "assistant"
            for p in m.parts
            if p.type == "text"
        ]
        turn = self.app.state.turns.get(chat)
        errors = turn.errors if turn else []
        if row is None:
            reply = {"ok": False, "error": "The agent's chat was deleted"}
        elif said:
            reply = {"ok": True, "text": said[-1], "chat": chat, "model": model}
        else:
            reply = {"ok": False, "error": str(errors[0]) if errors else "The agent said nothing"}
        self._answer(request, reply)

    def _start(self, run: dict, request: Path) -> None:
        asked = json.loads(request.read_text("utf-8"))
        data = self.app.state.settings.data_dir
        project = ProjectStore(data).get(run["project"])
        server, user_id = getattr(self.app.state, "agent_nodes_caller", (None, None))
        chat = uuid.uuid4().hex
        with Session(self.app.state.db.engine) as db:
            user = db.get(User, user_id) if user_id else None
            if user is None:  # the server restarted, and nobody has opened the studio since
                user = db.exec(select(User).where(col(User.is_admin)).order_by(User.id)).first()
            default = load_ai_settings(db).default_model
            provider = asked.get("agent") or (default.provider_id if default else None)
            model = asked.get("model") or (
                default.model if default and default.provider_id == provider else None
            )
            if not provider or not model:
                raise ValueError("Choose a model on the node, or set a default one in Settings, AI")
            text, attached = _message(project, asked)
            db.add(
                AiConversation(
                    id=chat,
                    user_id=user.id,
                    title=f"Workflow step: {asked['stage']}"[:100],
                    provider_id=provider,
                    model=model,
                )
            )
            db.commit()
            db.refresh(user)  # the commit expired it, and the reply reads it
        start_reply(self.app, server or ("127.0.0.1", None), user, chat, text, attached)
        self.chats[request] = (chat, model)

    def _answer(self, request: Path, reply: dict) -> None:
        answer = request.with_name(_response(request))
        part = answer.with_suffix(".part")
        part.write_text(json.dumps(reply), "utf-8")
        os.replace(part, answer)
        self.chats.pop(request, None)


def _response(request: Path) -> str:
    return request.name.replace(".request.json", ".response.json")
