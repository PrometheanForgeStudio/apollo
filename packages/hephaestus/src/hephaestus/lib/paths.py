"""Repository paths, derived from project configuration."""

from pathlib import Path
from typing import Optional

from hephaestus.lib.config import get_config, ProjectConfig

# Backward compatibility: REPO_ROOT() works as a function
_config: Optional[ProjectConfig] = None


def _get_config() -> ProjectConfig:
    global _config
    if _config is None:
        _config = get_config()
    return _config


def REPO_ROOT() -> Path:
    """Get the repository root from project config."""
    return _get_config().repo_root


def get_path(key: str) -> Path:
    """Get a configured path by key."""
    return _get_config().resolve(key)


def get_path_str(key: str, default: str | None = None) -> str | None:
    """Get a configured path as string."""
    return _get_config().get(key, default)
