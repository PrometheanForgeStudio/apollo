"""Append-only log of who did what. Never record a password, key or token here."""

import logging

from sqlmodel import Session

from prometheus.db.models import AuditEntry

log = logging.getLogger("prometheus.audit")


def record(db: Session, username: str, action: str, target: str | None = None) -> None:
    """Save an entry and commit. `action` is a dotted verb, like "user.create"."""
    db.add(AuditEntry(username=username, action=action, target=target))
    db.commit()
    log.info("%s %s %s", username, action, target or "")
