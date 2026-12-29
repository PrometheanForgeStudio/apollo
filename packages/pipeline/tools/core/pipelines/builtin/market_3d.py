"""The `market-3d` pipeline."""

from __future__ import annotations

from tools.core import engines, market
from tools.core.pipeline import ParamSpec, Pipeline, Stage
from tools.core.pipelines.builtin.copy_3d import report_stages
from tools.core.pipelines.params import ENGINE, required
from tools.core.pipelines.steps.market import market_download, market_listing


def _market_stages(p: dict) -> list[Stage]:
    params = {
        "source": required(p, "source", "sketchfab or polypizza"),
        "model_id": required(p, "model_id", "a model's id, from a search"),
    }
    engine = engines.get(p.get("engine") or "godot")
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
        *engines.engine_tail_stages(engine, p, "download:mesh", engine_marks="engine-verified"),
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
