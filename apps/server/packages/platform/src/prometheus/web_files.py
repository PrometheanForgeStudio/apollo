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
    app's page for such addresses, and the plugin draws in it.

    The app's router also asks ahead for the data files of an address it has a link to. A plugin's
    has none: "no content" tells the router so, without an error in the browser."""

    def __init__(self, data_dir: Path, **kwargs: Any) -> None:
        super().__init__(**kwargs)
        self.data_dir = data_dir

    async def get_response(self, path: str, scope: Scope) -> Response:
        response = await super().get_response(path, scope)
        if response.status_code == 404:
            folder, _, file = scope["path"].rpartition("/")
            ahead = file.endswith(".txt") and (file.startswith("__next.") or file == "index.txt")
            address = f"{folder}/" if ahead else f"{scope['path'].rstrip('/')}/"
            entries = await run_in_threadpool(plugins.web_entries, self.data_dir)
            if any(address in entry.replaces for entry in entries):
                if ahead:
                    return Response(status_code=204)
                return await super().get_response("p/at/index.html", scope)
        return response
