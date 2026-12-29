"""Models from a marketplace."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException, status
from pydantic import BaseModel, Field

from prometheus import audit
from prometheus.auth.deps import AdminUser, DbSession
from prometheus.studio import assets, market_keys
from prometheus.studio.api.common import Active, Runs, StudioRoute

router = APIRouter(route_class=StudioRoute)


class MarketKeyIn(BaseModel):
    key: str = Field(max_length=500)


class MarketModelIn(BaseModel):
    model_id: str = Field(min_length=1, max_length=64)
    name: str = Field(min_length=1, max_length=200)
    category: str = "prop"


@router.get("/market")
def market_state(runs: Runs) -> list:
    """Sketchfab and Poly Pizza: whether each has a key. Never the key."""
    return market_keys.state(runs.data_dir)


# A person's key: typed by them in the web app, never set by an agent.
@router.put("/market/{source}/key", openapi_extra={"x-mcp": False})
def put_market_key(
    source: str, body: MarketKeyIn, runs: Runs, me: AdminUser, db: DbSession
) -> list:
    """Keep or (when empty) forget the key for one marketplace."""
    if not me.session.token_hash:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "A person enters keys, in the web app")
    market_keys.save(runs.data_dir, source, body.key)
    audit.record(db, me.user.username, "studio.market.key", source[:40])
    return market_keys.state(runs.data_dir)


@router.get("/market/{source}/search")
def search_market(source: str, query: str, project: Active, runs: Runs) -> list:
    return assets.search_market(runs.data_dir, project, source, query)


@router.post("/market/{source}/models")
def add_market_model(
    source: str, body: MarketModelIn, project: Active, runs: Runs, me: AdminUser, db: DbSession
) -> dict:
    """Make an asset from a marketplace model. A person approves the download on its page."""
    name = body.name.strip()
    out = assets.from_market(runs, project, source, body.model_id, name, body.category)
    audit.record(db, me.user.username, "studio.asset.create", out["asset_id"])
    return out
