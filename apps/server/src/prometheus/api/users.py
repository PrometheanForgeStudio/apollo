"""Accounts: admins add, change and remove users (roles: admin or user)."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, HTTPException, Path, status
from pydantic import BaseModel, Field, field_validator
from sqlmodel import Session, col, delete, func, select

from prometheus import audit
from prometheus.api.auth import USERNAME_RE
from prometheus.auth import service
from prometheus.auth.deps import AdminUser, DbSession
from prometheus.db.models import AuthSession, User

router = APIRouter(prefix="/users", tags=["users"])

UserId = Annotated[int, Path(ge=1)]


class UserRow(BaseModel):
    id: int
    username: str
    is_admin: bool
    created_at: str

    @classmethod
    def of(cls, user: User) -> UserRow:
        assert user.id is not None
        return cls(
            id=user.id,
            username=user.username,
            is_admin=user.is_admin,
            created_at=user.created_at.isoformat(),
        )


class NewUser(BaseModel):
    username: str
    password: str = Field(min_length=service.MIN_PW_LENGTH, max_length=256)
    is_admin: bool = False

    @field_validator("username")
    @classmethod
    def valid_username(cls, value: str) -> str:
        value = value.strip()
        if not USERNAME_RE.match(value):
            raise ValueError("3 to 64 characters: letters, digits, dot, dash or underscore")
        return value


class UserUpdate(BaseModel):
    is_admin: bool | None = None
    password: str | None = Field(default=None, min_length=service.MIN_PW_LENGTH, max_length=256)
    """A new password. The user is signed out everywhere."""


def _get(db: Session, user_id: int) -> User:
    user = db.get(User, user_id)
    if user is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "No such user")
    return user


def _require_another_admin(db: Session) -> None:
    admins = db.exec(select(func.count()).select_from(User).where(col(User.is_admin))).one()
    if admins <= 1:
        raise HTTPException(status.HTTP_409_CONFLICT, "There must be at least one admin")


def _sign_out(db: Session, user_id: int) -> None:
    db.exec(delete(AuthSession).where(col(AuthSession.user_id) == user_id))


@router.get("", operation_id="listUsers")
def list_users(_user: AdminUser, db: DbSession) -> list[UserRow]:
    """List all user accounts (admins only)."""
    rows = db.exec(select(User).order_by(col(User.id))).all()
    return [UserRow.of(r) for r in rows]


@router.post("", operation_id="createUser", status_code=status.HTTP_201_CREATED)
def create_user(body: NewUser, me: AdminUser, db: DbSession) -> UserRow:
    """Add an account (admins only)."""
    taken = db.exec(select(User).where(func.lower(User.username) == body.username.lower())).first()
    if taken is not None:
        raise HTTPException(status.HTTP_409_CONFLICT, "That username is taken")
    user = service.create_user(db, body.username, body.password, is_admin=body.is_admin)
    audit.record(db, me.user.username, "user.create", user.username)
    return UserRow.of(user)


@router.patch("/{user_id}", operation_id="updateUser")
def update_user(user_id: UserId, body: UserUpdate, me: AdminUser, db: DbSession) -> UserRow:
    """Change a user's role or reset their password (admins only)."""
    user = _get(db, user_id)
    if body.is_admin is None and body.password is None:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "Nothing to change")
    if body.is_admin is not None and body.is_admin != user.is_admin:
        if user.is_admin:
            _require_another_admin(db)
        user.is_admin = body.is_admin
        db.add(user)
        _sign_out(db, user_id)
        db.commit()
        role = "user.make_admin" if body.is_admin else "user.make_user"
        audit.record(db, me.user.username, role, user.username)
    if body.password is not None:
        service.set_password(db, user, body.password)
        audit.record(db, me.user.username, "user.password_reset", user.username)
    db.refresh(user)
    return UserRow.of(user)


@router.delete("/{user_id}", operation_id="deleteUser", status_code=status.HTTP_204_NO_CONTENT)
def delete_user(user_id: UserId, me: AdminUser, db: DbSession) -> None:
    """Remove an account and everything it owns (admins only)."""
    user = _get(db, user_id)
    if user.id == me.user.id:
        raise HTTPException(status.HTTP_409_CONFLICT, "You can't delete your own account")
    # Sessions, settings and conversations go with it (ON DELETE CASCADE).
    name = user.username
    db.delete(user)
    db.commit()
    audit.record(db, me.user.username, "user.delete", name)
