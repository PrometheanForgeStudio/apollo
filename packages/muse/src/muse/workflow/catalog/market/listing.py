"""Read the listing: the `market.listing` node."""

from __future__ import annotations

from muse.market import SOURCES
from muse.pipelines.steps.market import market_listing
from hephaestus.workflow.node_type import NodeType


TYPE = "market.listing"


NODE = NodeType(
    outputs={"listing": ("listing", "listing")},
    params={"source": str, "model_id": str},
    required=("source", "model_id"),
    title="Read the listing",
    builtin=market_listing,
    choices={"source": SOURCES},
    stage_name="listing",
)
