"""How AI provider and integration secrets are stored: a JSON object, encrypted."""

from __future__ import annotations

import json
import logging

from sqlmodel import Session, select

from prometheus.crypto import SecretBox, SecretError
from prometheus.db.models import AiIntegration, AiProvider

log = logging.getLogger(__name__)

# Every Fernet token starts with this (version byte and the high bytes of the timestamp).
_ENCRYPTED_PREFIX = "gAAAAA"


def seal(box: SecretBox, values: dict[str, str]) -> str | None:
    return box.encrypt(json.dumps(values)) if values else None


def unseal(box: SecretBox, stored: str | None) -> dict[str, str]:
    """The stored secrets, or none when they can't be read (they must be entered again)."""
    if not stored:
        return {}
    try:
        return json.loads(box.decrypt(stored))
    except (SecretError, ValueError) as exc:
        log.warning("%s", exc)
        return {}


def _as_values(plain: str, name: str) -> dict[str, str]:
    try:
        parsed = json.loads(plain)
    except ValueError:
        parsed = None
    if isinstance(parsed, dict):
        return {str(k): str(v) for k, v in parsed.items()}
    return {name: plain}


def encrypt_plaintext_secrets(db: Session, box: SecretBox) -> None:
    """Earlier versions saved secrets as they were sent. Encrypt any that are left."""
    changed = 0
    for model, name in ((AiProvider, "api_key"), (AiIntegration, "token")):
        for row in db.exec(select(model)).all():
            if row.secrets and not row.secrets.startswith(_ENCRYPTED_PREFIX):
                row.secrets = seal(box, _as_values(row.secrets, name))
                db.add(row)
                changed += 1
    if changed:
        db.commit()
        log.info("encrypted %d stored AI secrets", changed)
