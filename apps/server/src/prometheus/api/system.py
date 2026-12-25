"""System: host-wide capabilities and version reported to the UI."""

from __future__ import annotations

import logging
from typing import Literal

from fastapi import APIRouter
from pydantic import BaseModel

from prometheus import __version__
from prometheus.auth.deps import Authed

log = logging.getLogger(__name__)
router = APIRouter(prefix="/system", tags=["system"])

# Capabilities the host reports to the UI.  The UI gates platform-specific
# features on these (see docs/design/platform.md).  `capabilities` is always
# an array (never null/undefined) so the client can safely call .find/.some on it.
_CAPABILITIES: list[dict] = []


class Capability(BaseModel):
    id: str
    label: str
    status: Literal["ready", "stopped", "missing", "unsupported", "needs_privilege"]
    endpoint: str | None = None
    provider: str | None = None
    detail: str | None = None


class CapabilityManifest(BaseModel):
    capabilities: list[Capability]


class Version(BaseModel):
    version: str


@router.get("/capabilities", operation_id="getCapabilities")
def get_capabilities(_user: Authed) -> CapabilityManifest:
    """Return the host's capability manifest.

    The capabilities array is always present (possibly empty), so the UI can
    safely iterate it without guarding against undefined.
    """
    return CapabilityManifest(capabilities=[Capability(**c) for c in _CAPABILITIES])


@router.get("/version", operation_id="getVersion")
def get_version() -> Version:
    """Return the server version."""
    return Version(version=__version__)
