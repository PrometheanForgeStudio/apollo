"""The built web app, served as files."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from fastapi.concurrency import run_in_threadpool
from fastapi.staticfiles import StaticFiles
from starlette.responses import Response
from starlette.types import Scope

from prometheus import plugins


class WebFiles(StaticFiles):
    """An address with no file, which an approved plugin draws, is not "not found": it gets the
    app's page for such addresses, and the plugin draws in it."""

    def __init__(self, data_dir: Path, **kwargs: Any) -> None:
        super().__init__(**kwargs)
        self.data_dir = data_dir

    async def get_response(self, path: str, scope: Scope) -> Response:
        response = await super().get_response(path, scope)
        if response.status_code == 404:
            address = f"{scope['path'].rstrip('/')}/"
            entries = await run_in_threadpool(plugins.web_entries, self.data_dir)
            if any(address in entry.replaces for entry in entries):
                return await super().get_response("p/at/index.html", scope)
        return response
