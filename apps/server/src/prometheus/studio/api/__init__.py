"""/api/studio: everything Apollo adds. Admins only, because it runs programs on this machine.

One module for each area, each with its own router.
"""

from fastapi import APIRouter

from hephaestus_server.api import providers, runs, workflows
from muse_server import agent_nodes
from muse_server.api import (
    asset_checks,
    asset_details,
    asset_outputs,
    assets,
    conversations,
    files,
    notes,
    page,
)
from prometheus.auth.deps import require_admin
from prometheus.studio.api import (
    connected,
    games,
    market,
    models,
    play,
    projects,
    publishing,
    team,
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
    connected,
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
    page,
)
for area in _AREAS:
    router.include_router(area.router)
