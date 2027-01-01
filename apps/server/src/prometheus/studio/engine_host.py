"""What Apollo gives the engine's server package: its projects, keys and file names."""

from pathlib import Path

from sqlalchemy import Engine

from hephaestus_server.host import Host, configure
from muse_studio.projects import ProjectStore
from prometheus import events
from prometheus.studio import market_keys
from prometheus.studio.env import pipeline_settings
from prometheus.studio.names import HOME

_databases: dict[Path, Engine] = {}


def watch_runs(data_dir: Path, database: Engine | None) -> None:
    """Whose plugins hear of this data directory's runs, while its app runs."""
    if database is None:
        _databases.pop(data_dir.resolve(), None)
    else:
        _databases[data_dir.resolve()] = database


def _run_ended(data_dir: Path, run: dict) -> None:
    if database := _databases.get(data_dir.resolve()):
        events.emit(database, events.Event(f"run.{run['status']}", run["title"]))


configure(
    Host(
        run_ended=_run_ended,
        settings=pipeline_settings,
        workspaces=ProjectStore,
        run_env=market_keys.env,
        home=HOME,
        workflow_schema="apollo.workflow/1",
        asset_schema_prefix="apollo.asset/",
    )
)
