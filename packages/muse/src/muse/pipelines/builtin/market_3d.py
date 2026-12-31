"""The `market-3d` pipeline."""

from __future__ import annotations

from muse import market
from hephaestus import profile
from hephaestus.pipeline import ParamSpec, Pipeline, Stage
from muse.pipelines.builtin.copy_3d import report_stages
from muse.pipelines.params import ENGINE, required
from muse.pipelines.steps.market import market_download, market_listing


def _market_stages(p: dict) -> list[Stage]:
    params = {
        "source": required(p, "source", "sketchfab or polypizza"),
        "model_id": required(p, "model_id", "a model's id, from a search"),
    }
    return [
        Stage("listing", builtin=market_listing, title="Read the listing", params=params),
        # "before": the person sees the name, author, licence and size, then decides.
        Stage(
            "download",
            builtin=market_download,
            title="Download the model",
            approval="before",
            inputs={"listing": "listing:listing"},
            marks="generated",
        ),
        *report_stages(p, "download:mesh"),
        *profile.current().delivery( p, "download:mesh", engine_marks="engine-verified"),
    ]


MARKET_3D = Pipeline(
    id="market-3d",
    title="Model from Sketchfab or Poly Pizza",
    category="prop",
    description="Download a model from a marketplace, after you have seen who made it and its licence.",
    params=[
        ParamSpec("source", "Marketplace", "choice", "sketchfab", list(market.SOURCES), required=True),
        ParamSpec("model_id", "Model id", "text", None, required=True),
        ENGINE,
    ],
    build=_market_stages,
    main_artifact="download:mesh",
)
