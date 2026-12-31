"""Update checks: the daily notice toggle and the latest release of the app's repo.

The app ships as a container image, so it never replaces itself: the UI shows the command
that pulls the new image.
"""

from __future__ import annotations

import logging
from datetime import UTC, datetime, timedelta

import httpx2
from fastapi import APIRouter, HTTPException, status
from packaging.version import InvalidVersion, Version
from pydantic import BaseModel, Field
from sqlmodel import select

from prometheus import __version__, audit
from prometheus.auth.deps import AdminUser, Authed, DbSession, require_admin
from prometheus.db.models import Setting
from prometheus.identity import APP

log = logging.getLogger(__name__)
router = APIRouter(prefix="/settings", tags=["settings"])

GITHUB_API = f"https://api.github.com/repos/{APP.repo}/releases"

ENABLED_KEY = "updates.enabled"
LATEST_KEY = "updates.latest"
LAST_CHECKED_KEY = "updates.last_checked"
CHECK_EVERY = timedelta(days=1)


class UpdateStatus(BaseModel):
    enabled: bool
    """Whether the update notice is shown."""
    installed: str
    """Version running on this server."""
    latest: str | None = None
    """Latest release tag known to the server (null until first check)."""
    last_checked: str | None = None
    """ISO timestamp of the last successful check."""
    update_available: bool = False
    """Whether the latest release is newer than the running version."""


class UpdateToggle(BaseModel):
    enabled: bool = Field(description="Turn the daily update check on or off.")


def _parse_version(tag: str):
    """Parse a GitHub tag into a comparable version, stripping a leading ``v``.

    Returns None for tags that aren't parseable (so they never win the max).
    ``packaging.version`` understands ``rc`` (``0.1.0-rc.10``), which a plain string
    comparison gets wrong.
    """
    tag = tag.strip()
    if tag.startswith("v"):
        tag = tag[1:]
    try:
        return Version(tag)
    except InvalidVersion:
        return None


def _get_setting(db: DbSession, key: str) -> str | None:
    row = (
        db.exec(select(Setting).where(Setting.key == key).where(Setting.user_id.is_(None)))
        .first()
    )
    return row.value if row else None


def _set_setting(db: DbSession, key: str, value: str) -> None:
    row = (
        db.exec(select(Setting).where(Setting.key == key).where(Setting.user_id.is_(None)))
        .first()
    )
    if row is None:
        row = Setting(key=key, value=value, user_id=None)
        db.add(row)
    else:
        row.value = value
    db.commit()


def current_status(db: DbSession) -> UpdateStatus:
    latest = _get_setting(db, LATEST_KEY)
    newest = _parse_version(latest) if latest else None
    running = _parse_version(__version__)
    return UpdateStatus(
        enabled=_get_setting(db, ENABLED_KEY) == "true",
        installed=__version__,
        latest=latest,
        last_checked=_get_setting(db, LAST_CHECKED_KEY),
        update_available=bool(newest and running and newest > running),
    )


def save_enabled(db: DbSession, enabled: bool) -> None:
    _set_setting(db, ENABLED_KEY, "true" if enabled else "false")


def check_due(db: DbSession) -> bool:
    """Whether the daily check is on and the last one is a day old."""
    if _get_setting(db, ENABLED_KEY) != "true":
        return False
    last = _get_setting(db, LAST_CHECKED_KEY)
    return not last or datetime.now(UTC) - datetime.fromisoformat(last) >= CHECK_EVERY


def _latest_release(releases: list) -> str | None:
    """The highest version among full releases: pre-releases don't move the `latest` image."""
    found = []
    for release in releases:
        if not isinstance(release, dict) or release.get("draft") or release.get("prerelease"):
            continue
        tag = release.get("tag_name")
        version = _parse_version(tag) if isinstance(tag, str) else None
        if version is not None and not version.is_prerelease:
            found.append((version, tag))
    return max(found)[1] if found else None


@router.get("/update", operation_id="getUpdateStatus")
def get_update_status(user: Authed, db: DbSession) -> UpdateStatus:
    """Return the cached update status for the host."""
    return current_status(db)


@router.put("/update", operation_id="setUpdateNotice", dependencies=[require_admin])
def set_update_notice(body: UpdateToggle, me: AdminUser, db: DbSession) -> UpdateToggle:
    """Turn the daily update check on or off (admins only)."""
    save_enabled(db, body.enabled)
    audit.record(db, me.user.username, "settings.update_notice")
    return body


@router.post("/update/check", operation_id="checkForUpdate", dependencies=[require_admin])
def check_for_update(db: DbSession) -> UpdateStatus:
    """Ask GitHub for the latest release and cache it (admins only)."""
    try:
        with httpx2.Client(timeout=10.0) as client:
            response = client.get(GITHUB_API, headers={"Accept": "application/vnd.github+json"})
            response.raise_for_status()
            releases = response.json()
    except Exception as exc:  # network or GitHub failure
        log.warning("couldn't check for updates: %s", exc)
        raise HTTPException(status.HTTP_502_BAD_GATEWAY, "Couldn't check for updates") from exc

    if latest := _latest_release(releases):
        _set_setting(db, LATEST_KEY, latest)
    _set_setting(db, LAST_CHECKED_KEY, datetime.now(UTC).isoformat())
    return current_status(db)
