"""Project configuration loader for tools."""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

from hephaestus import profile


def _env_file_value(key: str) -> str | None:
    """A KEY=VALUE from the app's settings file, if it names one."""
    file = profile.current().env_file
    if not file or not file.exists():
        return None
    for line in file.read_text().splitlines():
        name, sep, value = line.strip().partition("=")
        if sep and name.strip() == key:
            return value.strip().strip("\"'")
    return None


def _repo_root(data: dict[str, Any]) -> Path:
    """The game repository: the config's repo_root (a named project's), else STUDIO_REPO_ROOT from the env or the app's settings file."""
    root = data.get("repo_root") or os.environ.get("STUDIO_REPO_ROOT") or _env_file_value("STUDIO_REPO_ROOT")
    if not root:
        where = profile.current().env_file or "the environment"
        raise RuntimeError(f"STUDIO_REPO_ROOT is not set: put the game repository's path in {where}")
    return Path(root).expanduser().resolve()


class ProjectConfig:
    """Project configuration with paths relative to repo_root."""

    def __init__(self, config_path: Path | None = None):
        if config_path is None:
            config_path = profile.current().project_config

        self.config_path = config_path
        self._data = self._load(config_path)
        self.repo_root = _repo_root(self._data)
        self.paths = self._data["paths"]
        self.name = self._data.get("name", "Unknown Project")

    def _load(self, config_path: Path) -> dict[str, Any]:
        if not config_path.exists():
            raise FileNotFoundError(f"Project config not found: {config_path}")
        with open(config_path, "r") as f:
            return json.load(f)

    def resolve(self, path_key: str) -> Path:
        """Resolve a path key to an absolute Path."""
        if path_key not in self.paths:
            raise KeyError(f"Unknown path key: {path_key}")
        value = Path(self.paths[path_key]).expanduser()
        return value if value.is_absolute() else self.repo_root / value

    def get(self, path_key: str, default: str | None = None) -> str | None:
        """Get a path as string, or default."""
        return self.paths.get(path_key, default)

    def __getattr__(self, name: str) -> Path:
        """Allow attribute access: config.godot_game -> Path."""
        if name in self.paths:
            return self.resolve(name)
        raise AttributeError(f"'ProjectConfig' has no attribute '{name}'")

    @classmethod
    def from_env(cls, env_var: str = "PROJECT_CONFIG") -> ProjectConfig:
        """Load config from path in environment variable."""
        config_path = os.environ.get(env_var)
        if not config_path:
            raise ValueError(f"Environment variable {env_var} not set")
        return cls(Path(config_path))

    @classmethod
    def discover(cls, start: Path | None = None) -> ProjectConfig | None:
        """Discover config by walking up from start (default: cwd)."""
        if start is None:
            start = Path.cwd()
        current = start.resolve()
        while current != current.parent:
            candidate = current / "tools" / "config" / "project.json"
            if candidate.exists():
                return cls(candidate)
            current = current.parent
        return None


# Global config instance (loaded lazily)
_config: ProjectConfig | None = None


def get_config() -> ProjectConfig:
    """Get the global project config, loading it if needed."""
    global _config
    if _config is None:
        # Try to discover from cwd first, then fall back to default location
        _config = ProjectConfig.discover() or ProjectConfig()
    return _config


def set_config(config: ProjectConfig) -> None:
    """Set the global project config (for testing or explicit config)."""
    global _config
    _config = config


def reset_config() -> None:
    """Reset the global config (for testing)."""
    global _config
    _config = None