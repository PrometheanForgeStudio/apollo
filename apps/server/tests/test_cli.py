import io
import json
import os
from pathlib import Path

import pytest
from sqlmodel import Session, select

from prometheus import cli
from prometheus.auth import service
from prometheus.config import Settings
from prometheus.db.engine import create_database
from prometheus.db.models import AuditEntry


def test_serve_options_reach_the_app(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    calls = []
    monkeypatch.setattr(os, "environ", os.environ.copy())

    class Server:
        started, should_exit = True, False

        def __init__(self, config) -> None:
            calls.append(config)

        def run(self) -> None:
            pass

    monkeypatch.setattr(cli.uvicorn, "Server", Server)
    cli.main(["serve", "--host", "127.0.0.2", "--port", "9001", "--data-dir", str(tmp_path)])
    [config] = calls
    assert config.app == "prometheus.main:create_app"
    assert (config.host, config.port) == ("127.0.0.2", 9001)
    assert Settings().data_dir == tmp_path


def test_openapi_writes_the_schema_without_touching_data(
    tmp_path: Path, default_data_dir: Path
) -> None:
    out = tmp_path / "openapi.json"
    cli.main(["openapi", "--output", str(out)])
    assert "/api/users" in json.loads(out.read_text())["paths"]
    assert not default_data_dir.exists()


def _install(data_dir: Path):
    db = create_database(Settings(data_dir=data_dir))
    db.migrate()
    with Session(db.engine) as session:
        user = service.create_user(session, "ada", "old-password")
        token, _ = service.create_session(session, user)
    return db, token


def _type(monkeypatch: pytest.MonkeyPatch, text: str) -> None:
    monkeypatch.setattr("sys.stdin", io.StringIO(text))


def test_reset_password_changes_it_and_signs_the_user_out(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    db, token = _install(tmp_path)
    _type(monkeypatch, "new-password\n")
    assert cli.main(["reset-password", "ada", "--data-dir", str(tmp_path)]) == 0
    with Session(db.engine) as session:
        assert service.authenticate(session, "ada", "new-password")
        assert service.session_for_token(session, token) is None
        entry = session.exec(select(AuditEntry)).one()
        assert (entry.username, entry.action, entry.target) == ("cli", "user.password_reset", "ada")
    db.engine.dispose()


@pytest.mark.parametrize(
    ("username", "typed", "message"),
    [
        ("bob", "new-password\n", "Admins: ada"),
        ("ada", "short\n", "at least 8"),
        ("ada", "x" * 257 + "\n", "at most 256"),
    ],
)
def test_reset_password_refuses_without_changing_anything(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    username: str,
    typed: str,
    message: str,
) -> None:
    db, token = _install(tmp_path)
    _type(monkeypatch, typed)
    assert cli.main(["reset-password", username, "--data-dir", str(tmp_path)]) == 1
    assert message in capsys.readouterr().err
    with Session(db.engine) as session:
        assert service.authenticate(session, "ada", "old-password")
        assert service.session_for_token(session, token)
    db.engine.dispose()


def test_reset_password_does_not_create_a_database(tmp_path: Path) -> None:
    empty = tmp_path / "nothing"
    assert cli.main(["reset-password", "ada", "--data-dir", str(empty)]) == 1
    assert not empty.exists()
