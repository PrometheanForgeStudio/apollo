"""/api/studio: everything Apollo adds. Admins only, because it runs programs on this machine.

One module for each area, each with its own router.
"""

from fastapi import APIRouter

from prometheus.auth.deps import require_admin
from prometheus.studio import agent_nodes, page_api
from prometheus.studio.api import (
    asset_checks,
    asset_details,
    asset_outputs,
    assets,
    conversations,
    files,
    games,
    market,
    models,
    notes,
    play,
    projects,
    providers,
    publishing,
    runs,
    team,
    workflows,
)
from prometheus.studio.api.common import StudioRoute

router = APIRouter(
    prefix="/studio",
    tags=["studio"],
    dependencies=[require_admin, agent_nodes.remember],
    route_class=StudioRoute,
)

# The order routes are matched and listed in.
_AREAS = (
    projects,
    team,
    games,
    play,
    assets,
    notes,
    conversations,
    asset_checks,
    asset_details,
    asset_outputs,
    models,
    market,
    publishing,
    workflows,
    providers,
    runs,
    files,
    page_api,
)
for area in _AREAS:
    router.include_router(area.router)
