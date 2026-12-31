"""Engine creation and Alembic upgrades, configured in code so migrations ship in the wheel."""

from __future__ import annotations

import contextlib
import logging
import os
import sys
from collections.abc import Iterator
from pathlib import Path

from alembic import command
from alembic.config import Config
from sqlalchemy import Engine, event
from sqlmodel import Session, create_engine

from prometheus.config import Settings
from prometheus.identity import APP_DIR

log = logging.getLogger(__name__)

MIGRATIONS = Path(__file__).parent / "migrations"
# An app's own migrations: a second Alembic branch, so they never collide with the template's.
APP_MIGRATIONS = APP_DIR / "db" / "app_migrations"


def alembic_config(url: str) -> Config:
    cfg = Config()
    cfg.set_main_option("script_location", str(MIGRATIONS))
    cfg.set_main_option("path_separator", "os")
    locations = os.pathsep.join(map(str, (MIGRATIONS / "versions", APP_MIGRATIONS)))
    cfg.set_main_option("version_locations", locations.replace("%", "%%"))
    cfg.set_main_option("sqlalchemy.url", url)
    return cfg


def _sqlite_pragmas(dbapi_conn, _record) -> None:
    cursor = dbapi_conn.cursor()
    cursor.execute("PRAGMA foreign_keys=ON")
    cursor.execute("PRAGMA journal_mode=WAL")
    cursor.close()


def _private(path: Path) -> None:
    """Make the database readable by its owner only (POSIX).

    It holds share and webhook tokens, password hashes and session tokens.
    """
    created = not path.parent.exists()
    path.parent.mkdir(parents=True, exist_ok=True)
    if sys.platform == "win32":
        return
    with contextlib.suppress(OSError):
        if created:
            path.parent.chmod(0o700)
        else:
            mode = path.parent.stat().st_mode & 0o777
            if mode & 0o077:
                log.warning(
                    "Data folder %s can be read by other users (mode %o). "
                    "Consider restricting it with chmod 700.",
                    path.parent,
                    mode,
                )
        path.touch(mode=0o600, exist_ok=True)
        path.chmod(0o600)


class Database:
    def __init__(self, settings: Settings) -> None:
        _private(settings.database_path)
        self.url = settings.database_url
        self.engine: Engine = create_engine(
            self.url, connect_args={"check_same_thread": False}
        )
        event.listen(self.engine, "connect", _sqlite_pragmas)

    def migrate(self) -> None:
        """Bring the schema to the latest migration. Safe to run on every start."""
        with self.engine.begin() as conn:
            cfg = alembic_config(self.url)
            cfg.attributes["connection"] = conn
            command.upgrade(cfg, "heads")
        log.info("database ready at %s", self.url)

    def session(self) -> Iterator[Session]:
        with Session(self.engine) as session:
            yield session


def create_database(settings: Settings | None = None) -> Database:
    return Database(settings or Settings())
