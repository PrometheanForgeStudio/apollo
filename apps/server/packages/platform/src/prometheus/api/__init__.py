"""API package: all FastAPI routers."""

from pkgutil import extend_path

# Other packages, and the app itself, add modules here.
__path__ = extend_path(__path__, __name__)

from prometheus.api import auth, settings

__all__ = ["auth", "settings"]
