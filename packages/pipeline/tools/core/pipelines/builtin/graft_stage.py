"""The stage that puts a new head on the body."""

from __future__ import annotations

from tools.core.pipeline import Stage
from tools.core.pipelines.steps.graft import neck_cut


def graft_stage(p: dict, inputs: dict) -> Stage:
    cut = neck_cut(p)
    return Stage(
        "graft",
        capability="mesh.graft-head",
        provider="head-graft",
        title="Put the new head on the body",
        inputs=inputs,
        params={} if cut is None else {"neck_cut": cut},
        marks="generated",
        timeout_s=900,
    )
