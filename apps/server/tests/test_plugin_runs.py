"""Plugins hear how each run ends."""

import os
from pathlib import Path

from fastapi.testclient import TestClient

from hephaestus_server.runs import RunStore
from prometheus import events
from prometheus.config import Settings
from prometheus.main import create_app


class Heard:
    def __init__(self) -> None:
        self.events: list[events.Event] = []

    def hear(self, event: events.Event) -> None:
        self.events.append(event)


def test_a_run_that_ends_is_an_event(tmp_path: Path) -> None:
    app = create_app(Settings(data_dir=tmp_path / "data"))
    heard = Heard()
    events.subscribe(app.state.db.engine, heard.hear)
    with TestClient(app):
        # The engine's processes are told where the plugins are.
        assert os.environ["APOLLO_PLUGIN_DIR"] == str(tmp_path / "data" / "plugins")
        runs = RunStore(tmp_path / "data")
        run = runs._record("default", ["hardware"], ["hardware"])
        runs.cancel(run["id"])
        runs.get(run["id"])  # told once
    assert [e.name for e in heard.events if e.name.startswith("run.")] == ["run.cancelled"]
    assert "hardware" in heard.events[-1].target
    assert "APOLLO_PLUGIN_DIR" not in os.environ
