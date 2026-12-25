"""API package: all FastAPI routers."""

from prometheus.api import ai, auth, settings

__all__ = ["ai", "auth", "settings"]
