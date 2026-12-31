"""Database package: engine, models and session factory."""

from pkgutil import extend_path

# Other packages, and the app itself, add modules here.
__path__ = extend_path(__path__, __name__)

from prometheus.db.engine import Database, create_database
from prometheus.db.models import *  # noqa: F403

__all__ = ["Database", "create_database"]
