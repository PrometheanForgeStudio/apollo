"""What the admin configures about the agent besides models and tools: skills and notes."""

import json
import shutil
from pathlib import Path
from typing import Annotated

from fastapi import APIRouter, HTTPException, Request, status
from fastapi import Path as PathParam
from pydantic import BaseModel, Field
from sqlmodel import col, select

from prometheus import audit
from prometheus.api.ai_settings import load_ai_settings
from prometheus.assistant import knowledge
from prometheus.auth.deps import AdminUser, DbSession
from prometheus.db.models import AiNote

router = APIRouter(prefix="/ai", tags=["ai"])

SkillName = Annotated[str, PathParam(pattern=knowledge.SKILL_NAME.pattern)]


class SkillOut(BaseModel):
    name: str
    description: str
    own: bool
    """Written by the admin, so it can be changed. The others come with the app."""
    enabled: bool


class SkillDetail(SkillOut):
    instructions: str


class SkillIn(BaseModel):
    description: str = Field(min_length=1, max_length=500)
    instructions: str = Field(min_length=1, max_length=50_000)


class NoteOut(BaseModel):
    id: int
    text: str


def _folders(request: Request) -> dict[str, tuple[Path, bool]]:
    roots = [f.skills() for f in request.app.state.features if f.skills]
    return knowledge.skill_folders(request.app.state.settings.data_dir, roots)


def _detail(name: str, folder: Path, own: bool, disabled: list[str]) -> SkillDetail:
    description, instructions = knowledge.read_skill_file(folder)
    return SkillDetail(
        name=name,
        description=description,
        instructions=instructions,
        own=own,
        enabled=name not in disabled,
    )


@router.get("/skills", operation_id="listAiSkills")
def list_skills(request: Request, _me: AdminUser, db: DbSession) -> list[SkillOut]:
    """The agent's skills (admins only)."""
    disabled = load_ai_settings(db).disabled_skills
    return [
        _detail(name, folder, own, disabled)
        for name, (folder, own) in sorted(_folders(request).items())
    ]


@router.get("/skills/{name}", operation_id="getAiSkill")
def get_skill(name: SkillName, request: Request, _me: AdminUser, db: DbSession) -> SkillDetail:
    """One skill with its instructions (admins only)."""
    found = _folders(request).get(name)
    if found is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "No such skill")
    return _detail(name, *found, load_ai_settings(db).disabled_skills)


@router.put("/skills/{name}", operation_id="saveAiSkill")
def save_skill(
    name: SkillName, body: SkillIn, request: Request, me: AdminUser, db: DbSession
) -> SkillDetail:
    """Write one of the admin's own skills (admins only)."""
    found = _folders(request).get(name)
    if found and not found[1]:
        raise HTTPException(status.HTTP_409_CONFLICT, "The app has a skill of that name")
    folder = knowledge.own_skills(request.app.state.settings.data_dir) / name
    folder.mkdir(parents=True, exist_ok=True)
    # JSON strings are YAML strings, so any description stays one.
    text = f"---\nname: {name}\ndescription: {json.dumps(body.description)}\n---\n\n"
    (folder / "SKILL.md").write_text(text + body.instructions.strip() + "\n", encoding="utf-8")
    audit.record(db, me.user.username, "assistant.skill.save", name)
    return _detail(name, folder, True, load_ai_settings(db).disabled_skills)


@router.delete(
    "/skills/{name}", operation_id="deleteAiSkill", status_code=status.HTTP_204_NO_CONTENT
)
def delete_skill(name: SkillName, request: Request, me: AdminUser, db: DbSession) -> None:
    """Delete one of the admin's own skills (admins only)."""
    found = _folders(request).get(name)
    if found is None or not found[1]:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "No such skill of yours")
    shutil.rmtree(found[0])
    audit.record(db, me.user.username, "assistant.skill.delete", name)


@router.get("/notes", operation_id="listAiNotes")
def list_notes(me: AdminUser, db: DbSession) -> list[NoteOut]:
    """What the assistant remembers about your chats."""
    query = select(AiNote).where(AiNote.user_id == me.user.id).order_by(col(AiNote.id))
    return [NoteOut(id=n.id, text=n.text) for n in db.exec(query).all()]


@router.delete(
    "/notes/{note_id}", operation_id="deleteAiNote", status_code=status.HTTP_204_NO_CONTENT
)
def delete_note(note_id: int, me: AdminUser, db: DbSession) -> None:
    """Make the assistant forget one note."""
    row = db.get(AiNote, note_id)
    if row is None or row.user_id != me.user.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "No such note")
    db.delete(row)
    db.commit()
