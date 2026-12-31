"""Assets from a model marketplace."""

import re
from pathlib import Path

from hephaestus_server.asset_runs import start_run
from hephaestus_server.process import run_json
from hephaestus_server.runs import RunStore
from muse_studio.assets import check, create
from muse_studio.projects import Project
from prometheus.studio import market_keys

MARKET_ID = re.compile(r"^[A-Za-z0-9_-]{1,64}$")


def from_market(
    runs: RunStore, project: Project, source: str, model_id: str, name: str, category: str
) -> dict:
    """An asset from a marketplace model. The run stops before the download, for a person."""
    if source not in market_keys.MARKETS:
        raise ValueError(f"source is one of {', '.join(market_keys.MARKETS)}")
    params = {"source": source, "model_id": check(MARKET_ID, model_id, "model id")}
    record = create(project, name, category, "godot", "")
    params["engine"] = record["engine"]
    run = start_run(runs, project, record["id"], "market-3d", params)
    return {"asset_id": record["id"], "run_id": run["id"]}


def search_market(data_dir: Path, project: Project, source: str, query: str) -> list:
    if source not in market_keys.MARKETS:
        raise ValueError(f"source is one of {', '.join(market_keys.MARKETS)}")
    args = ["market", "search", f"--source={source}", f"--query={query[:100]}"]
    return run_json(project, *args, env=market_keys.env(data_dir))["results"]
