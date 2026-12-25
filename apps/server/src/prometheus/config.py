"""Runtime configuration for Prometheus."""

from pathlib import Path

from pydantic_settings import BaseSettings

from prometheus.identity import APP


class Settings(BaseSettings):
    """Configuration, overridable with environment variables (see app.json)."""

    # Data directory holding the SQLite database and settings file.
    data_dir: Path = Path(f"~/.local/share/{APP.slug}").expanduser()

    # SQLite database file (relative to data_dir).
    database_file: str = f"{APP.slug}.db"

    # The built web UI (`pnpm build` writes apps/web/out), served at "/" when present.
    web_dir: Path = Path(__file__).parent / "web"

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
