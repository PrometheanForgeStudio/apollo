"""Runtime configuration for Prometheus."""

from pathlib import Path

from pydantic_settings import BaseSettings

from prometheus.identity import APP, APP_DIR


class Settings(BaseSettings):
    """Configuration, overridable with environment variables (see app.json)."""

    # Data directory holding the SQLite database and settings file.
    data_dir: Path = Path(f"~/.local/share/{APP.slug}").expanduser()

    # Folders of plugins being written, taken as they are at each start (`serve --plugin`).
    # Several are separated as in PATH.
    dev_plugins: str = ""

    # Whether to install what app.json ships with. Off where nothing is to be fetched.
    bundled_plugins: bool = True

    # Whether installed catalog items update by themselves.
    catalog_updates: bool = True

    # SQLite database file (relative to data_dir).
    database_file: str = f"{APP.slug}.db"

    # The built web UI (`pnpm build` writes apps/web/out), served at "/" when present.
    web_dir: Path = APP_DIR / "web"

    # Session lifetime (seconds).
    session_ttl_seconds: int = 30 * 24 * 60 * 60  # 30 days

    # Minimum password length.
    min_password_length: int = 8

    # Bind address / port for `serve`.
    host: str = "127.0.0.1"
    port: int = 8420

    model_config = {
        "env_prefix": APP.env_prefix,
        "extra": "ignore",
    }

    @property
    def database_path(self) -> Path:
        return self.data_dir / self.database_file

    @property
    def database_url(self) -> str:
        return f"sqlite:///{self.database_path.as_posix()}"
