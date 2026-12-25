import shutil
from pathlib import Path

import pytest
from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext
from alembic.script import ScriptDirectory
from sqlalchemy import inspect
from sqlmodel import SQLModel

import prometheus.db.app_models
import prometheus.db.models  # noqa: F401
from prometheus.config import Settings
from prometheus.db import create_database, engine


def test_migrates_the_database_it_is_given(tmp_path: Path, default_data_dir: Path) -> None:
    """Migrations once always ran on the default database, whatever was configured."""
    db = create_database(Settings(data_dir=tmp_path / "data"))
    db.migrate()
    assert {"users", "sessions", "alembic_version"} <= set(inspect(db.engine).get_table_names())
    assert not default_data_dir.exists()


def test_migrate_is_idempotent(tmp_path: Path) -> None:
    db = create_database(Settings(data_dir=tmp_path / "data"))
    db.migrate()
    db.migrate()


def test_models_match_migrations(tmp_path: Path) -> None:
    """Fails when a model changes without a matching Alembic migration."""
    db = create_database(Settings(data_dir=tmp_path / "data"))
    db.migrate()
    with db.engine.connect() as conn:
        diff = compare_metadata(MigrationContext.configure(conn), SQLModel.metadata)
    assert diff == [], f"models and migrations differ; add a migration: {diff}"


def _migration(folder: Path, revision: str, table: str, **links: object) -> None:
    lines = [
        "import sqlalchemy as sa",
        "from alembic import op",
        f"revision = {revision!r}",
        *(f"{name} = {links.get(name)!r}" for name in ("down_revision", "branch_labels")),
        f"depends_on = {links.get('depends_on')!r}",
        "def upgrade():",
        f"    op.create_table({table!r}, sa.Column('id', sa.Integer(), primary_key=True))",
    ]
    (folder / f"{revision}.py").write_text("\n".join(lines) + "\n")


@pytest.mark.parametrize("start_with", ["nothing", "app", "template"])
def test_app_and_template_migrations_grow_independently(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, start_with: str
) -> None:
    """An app adds a migration, and a later template update adds one too, in any order."""
    template = tmp_path / "migrations"
    shutil.copytree(engine.MIGRATIONS, template, ignore=shutil.ignore_patterns("__pycache__"))
    app = tmp_path / "app_migrations"
    app.mkdir()
    monkeypatch.setattr(engine, "MIGRATIONS", template)
    monkeypatch.setattr(engine, "APP_MIGRATIONS", app)

    db = create_database(Settings(data_dir=tmp_path / "data"))
    db.migrate()
    newest = ScriptDirectory.from_config(engine.alembic_config(db.url)).get_current_head()

    def add_app() -> None:
        _migration(app, "app_0001", "notes", branch_labels=("app",), depends_on=newest)

    def add_template() -> None:
        _migration(template / "versions", "9999_later", "later", down_revision=newest)

    steps = {"nothing": [], "app": [add_app], "template": [add_template]}[start_with]
    for step in steps:
        step()
        db.migrate()
    for step in (add_app, add_template):
        if step not in steps:
            step()
    db.migrate()
    db.migrate()

    assert {"users", "notes", "later"} <= set(inspect(db.engine).get_table_names())
    # And a brand new install of the same code gets there too.
    fresh = create_database(Settings(data_dir=tmp_path / "fresh"))
    fresh.migrate()
    assert {"users", "notes", "later"} <= set(inspect(fresh.engine).get_table_names())
    # The app's next migration follows its own branch.
    _migration(app, "app_0002", "more", down_revision="app_0001")
    db.migrate()
    assert "more" in inspect(db.engine).get_table_names()
