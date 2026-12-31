"""Connected agents."""

from __future__ import annotations

from fastapi import APIRouter

from prometheus.studio import connected
from prometheus.studio.api.common import Active, StudioRoute

router = APIRouter(route_class=StudioRoute)


@router.get("/connected")
def get_connected(project: Active) -> list:
    return connected.integrations()
