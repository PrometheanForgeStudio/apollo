"""The steps that read a marketplace listing and download it."""

from __future__ import annotations

import shutil

from tools.core import market, outputs
from tools.core.pipeline import RunState, StageFailed
from tools.core.providers import StageContext, StageOutput
from tools.core.storage import read_json, write_json


def market_listing(state: RunState, ctx: StageContext) -> StageOutput:
    """What is about to be downloaded, for the person to read. Nothing of the model is fetched."""
    try:
        listing = market.info(ctx.params["source"], ctx.params["model_id"])
    except (OSError, ValueError) as e:
        raise StageFailed(str(e)) from None
    out = ctx.work_dir / "listing.json"
    write_json(out, listing)
    return StageOutput({"listing": out}, kinds={"listing": "data.json"}, metadata=listing)


def market_download(state: RunState, ctx: StageContext) -> StageOutput:
    listing = read_json(ctx.inputs["listing"])
    out = ctx.work_dir / "mesh.glb"
    try:
        # This stage runs only past its approval gate, so the licence in the listing is accepted.
        model = market.download(
            listing["source"], listing["id"], ctx.work_dir / "files", accepted=listing.get("licence")
        )
        outputs.to_glb(model, out, ctx.work_dir)
    except (OSError, ValueError) as e:
        raise StageFailed(str(e)) from None
    finally:
        shutil.rmtree(ctx.work_dir / "files", ignore_errors=True)
    return StageOutput({"mesh": out}, kinds={"mesh": "mesh.glb"}, licences=[market.licence(listing)])
