"""What the app built on the engine says about itself. The engine asks; it does not know.

The app gives its name and names its module in `use`. The name is known at once; the module is
imported the first time something asks for more, so that it can import what uses the name."""

from __future__ import annotations

from collections.abc import Callable, Iterator
import os
from dataclasses import dataclass
from importlib import import_module
from pathlib import Path


@dataclass(frozen=True)
class Profile:
    categories: tuple[str, ...]  # what an asset can be
    engines: tuple[str, ...]  # what an asset can be made for
    choices: dict[str, tuple[str, ...]]  # the other settings of an asset that take one of a few values
    # The files a stage would read from disk, each given before it is opened. Raises `PlanError`
    # for a stage that reads files of its own choosing.
    files_read: Callable[[object], Iterator[Path]]
    # The steps that end a model's pipeline, given the run's params and the mesh to deliver.
    delivery: Callable[..., list] = lambda params, mesh, **options: []
    templates: Callable[[], dict] = dict  # workflow templates written as graphs, by id
    asset_commands: tuple[str, ...] = ()  # modules with more `asset` subcommands
    command_packages: tuple[str, ...] = ()  # packages of more commands
    # The project a library folder belongs to, if any, for its custom nodes.
    project_folder: Callable[[Path], Path | None] = lambda library: None
    component_packages: tuple[str, ...] = ()  # packages of model folders and rows of the Downloads tab
    launch_folder: Path | None = None  # where `python -m tools` runs, for the installs
    provider_packages: tuple[str, ...] = ()  # packages whose modules name `PROVIDERS`
    code_packages: tuple[str, ...] = ()  # changing their code ends the reuse of stage results
    project_config: Path | None = None  # the game or project settings read when a folder has none
    node_catalogs: tuple[str, ...] = ()  # modules whose `NODE_TYPES` the app's workflows can use
    env_file: Path | None = None  # KEY=VALUE settings read when the environment has none


_module = _name = ""


def use(module: str, name: str) -> None:
    global _module, _name
    _module, _name = module, name


def name() -> str:
    """Also the data folder's name and the prefix of schemas, and in capitals of variables."""
    if not _name:
        raise RuntimeError("no app profile: call hephaestus.profile.use first")
    return _name


def home() -> Path:
    """Where the app keeps what is not in a project: `~/<name>`."""
    return Path.home() / name()


def env(key: str) -> str | None:
    """The app's environment variable, such as `APOLLO_LIBRARY` for `LIBRARY`."""
    return os.environ.get(f"{name().upper()}_{key}")


def schema(kind: str, version: int = 1) -> str:
    return f"{name()}.{kind}/{version}"


def current() -> Profile:
    if not _module:
        raise RuntimeError("no app profile: call hephaestus.profile.use first")
    return import_module(_module).PROFILE
