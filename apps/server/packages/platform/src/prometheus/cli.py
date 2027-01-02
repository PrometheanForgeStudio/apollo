"""Command line: `prometheus serve`."""

from __future__ import annotations

import argparse
import contextlib
import getpass
import json
import os
import sys
import tempfile
from collections.abc import Sequence
from pathlib import Path

import uvicorn

import prometheus
from prometheus import catalog_cli, restart
from prometheus.config import Settings
from prometheus.identity import APP


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog=APP.slug)
    commands = parser.add_subparsers(dest="command", required=True)
    serve = commands.add_parser("serve", help="run the API server")
    serve.add_argument("--host", help=f"address to listen on ({APP.env_prefix}HOST)")
    serve.add_argument("--port", type=int, help=f"port to listen on ({APP.env_prefix}PORT)")
    serve.add_argument(
        "--data-dir", type=Path, help=f"folder for the database ({APP.env_prefix}DATA_DIR)"
    )
    serve.add_argument("--reload", action="store_true", help="restart on code changes")
    serve.add_argument(
        "--plugin",
        action="append",
        type=Path,
        metavar="FOLDER",
        help=f"run a plugin being written, from its folder ({APP.env_prefix}DEV_PLUGINS)",
    )
    pin = commands.add_parser(
        "pin-plugin", help="print what app.json says to ship with a plugin, after reading it"
    )
    pin.add_argument("address", help="its Git repository")
    pin.add_argument("ref", help="a tag or a commit")
    check = commands.add_parser(
        "check-plugin", help="hold a plugin to docs/PLUGIN_STANDARD.md and load it"
    )
    check.add_argument("folder", type=Path)
    check.add_argument(
        "--with",
        dest="needed",
        action="append",
        type=Path,
        default=[],
        metavar="FOLDER",
        help="a plugin it needs; those they need come first",
    )
    reset = commands.add_parser(
        "reset-password", help="set a user's password, for when nobody can sign in"
    )
    reset.add_argument("username")
    reset.add_argument(
        "--data-dir", type=Path, help=f"folder for the database ({APP.env_prefix}DATA_DIR)"
    )
    catalog_cli.add(commands)
    openapi = commands.add_parser("openapi", help="print or write the OpenAPI schema")
    openapi.add_argument("--output", "-o", type=Path)
    return parser


def _openapi(output: Path | None) -> int:
    from prometheus import features
    from prometheus.main import create_app

    # Building the app migrates a database: give it a throwaway one.
    with tempfile.TemporaryDirectory() as data_dir:
        # Every feature: the typed client must cover the ones this app has off, too.
        settings = Settings(data_dir=Path(data_dir), bundled_plugins=False)
        app = create_app(settings, enabled=features.available())
        spec = app.openapi()
        app.state.db.engine.dispose()
    # A fixed version, so a release bump doesn't make the generated client stale.
    spec["info"]["version"] = "0"
    text = json.dumps(spec, indent=2) + "\n"
    if output is None:
        print(text, end="")
    else:
        output.write_text(text, encoding="utf-8")
    return 0


def _read_password() -> str:
    """Ask twice at a terminal, or take one line from a pipe. Never a command argument."""
    if not sys.stdin.isatty():
        return sys.stdin.readline().rstrip("\r\n")
    password = getpass.getpass("New password: ")
    if getpass.getpass("Repeat it: ") != password:
        raise ValueError("The passwords don't match")
    return password


def _reset_password(username: str, data_dir: Path | None) -> int:
    from sqlmodel import Session, select

    from prometheus import audit
    from prometheus.auth import service
    from prometheus.db.engine import create_database
    from prometheus.db.models import User

    settings = Settings() if data_dir is None else Settings(data_dir=data_dir)
    # Opening a database creates it: a wrong folder must not look like an empty install.
    if not settings.database_path.is_file():
        print(f"No database at {settings.database_path}. Use --data-dir.", file=sys.stderr)
        return 1
    db = create_database(settings)
    try:
        db.migrate()
        with Session(db.engine) as session:
            user = session.exec(select(User).where(User.username == username)).first()
            if user is None:
                admins = session.exec(select(User.username).where(User.is_admin)).all()
                print(
                    f"No user {username!r}. Admins: {', '.join(admins) or 'none'}",
                    file=sys.stderr,
                )
                return 1
            try:
                password = _read_password()
                if len(password) > 256:
                    raise ValueError("Password must be at most 256 characters")
                service.set_password(session, user, password)
            except ValueError as error:
                print(error, file=sys.stderr)
                return 1
            audit.record(session, "cli", "user.password_reset", username)
    finally:
        db.engine.dispose()
    print(f"Password changed. {username} is signed out everywhere.")
    return 0


def _pin_plugin(address: str, ref: str) -> int:
    from prometheus import plugins

    with tempfile.TemporaryDirectory() as data_dir:
        try:
            plan = plugins.inspect(Path(data_dir), address, ref)
        except plugins.PluginError as error:
            print(error, file=sys.stderr)
            return 1
    print(json.dumps({"address": address, "ref": ref, "hash": plan.hash}))
    return 0


def _check_plugin(folder: Path, needed: list[Path]) -> int:
    from prometheus import plugin_check, plugins

    try:
        # Loading is tried even when the layout is off: both are worth hearing at once.
        problems = plugin_check.layout(folder)
        problems += plugin_check.load([*needed, folder])
    except plugins.PluginError as error:
        problems = [str(error)]
    for problem in problems:
        print(problem, file=sys.stderr)
    if not problems:
        print("The plugin follows the standard and loads.")
    return 1 if problems else 0


def main(argv: Sequence[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    if args.command == "catalog":
        return catalog_cli.run(args)
    if args.command == "openapi":
        return _openapi(args.output)
    if args.command == "reset-password":
        return _reset_password(args.username, args.data_dir)
    if args.command == "check-plugin":
        return _check_plugin(args.folder.resolve(), [each.resolve() for each in args.needed])
    if args.command == "pin-plugin":
        return _pin_plugin(args.address, args.ref)
    if args.plugin:
        folders = os.pathsep.join(str(folder.resolve()) for folder in args.plugin)
        os.environ[f"{APP.env_prefix}DEV_PLUGINS"] = folders
    # The app is built by uvicorn, in a child process with --reload: the environment is
    # what reaches it.
    for name in ("host", "port", "data_dir"):
        value = getattr(args, name)
        if value is not None:
            os.environ[f"{APP.env_prefix}{name.upper()}"] = str(value)
    settings = Settings()
    options: dict = dict(
        app="prometheus.main:create_app",
        factory=True,
        host=settings.host,
        port=settings.port,
        # An open event stream would otherwise hold up shutdown until its job ends.
        timeout_graceful_shutdown=5,
    )
    if args.reload:
        # A plugin being written is taken anew with the app's own code, web files too.
        plugins = [folder for folder in settings.dev_plugins.split(os.pathsep) if folder]
        uvicorn.run(
            **options,
            reload=True,
            reload_dirs=[*prometheus.__path__, *plugins],
            reload_includes=["*.py", "*.js", "*.css", "*.json"],
        )
    else:
        server = uvicorn.Server(uvicorn.Config(**options))
        restart.on_request(lambda: setattr(server, "should_exit", True))
        with contextlib.suppress(KeyboardInterrupt):
            server.run()
        restart.again(sys.argv[1:] if argv is None else argv)
        restart.on_request(None)
        if not server.started:
            return 3  # as uvicorn.run does
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
