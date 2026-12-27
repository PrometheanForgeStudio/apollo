"""What the live preview shows: Blender's viewport and the newest files."""

import json
import os
import re
import socket
import threading
from types import SimpleNamespace

from prometheus.studio import preview


def blender(reply: dict, picture: bytes | None) -> int:
    """One answer from a stand-in for the add-on, which writes the picture asked for."""
    server = socket.create_server(("127.0.0.1", 0))

    def serve() -> None:
        with server, server.accept()[0] as connection:
            data = bytearray()
            while b"\0" not in data:
                data.extend(connection.recv(65536))
            code = json.loads(data[:-1])["code"]
            if picture:
                path = re.search(r"filepath=(.+)\)$", code, re.M)[1][1:-1]
                with open(path.replace("\\\\", "\\"), "wb") as out:
                    out.write(picture)
            connection.sendall(json.dumps(reply).encode() + b"\0")

    threading.Thread(target=serve, daemon=True).start()
    return server.getsockname()[1]


def test_the_viewport_of_the_open_blender() -> None:
    assert preview.screenshot(blender({"status": "ok"}, b"PNG")) == b"PNG"


def test_no_blender_and_no_view() -> None:
    with socket.create_server(("127.0.0.1", 0)) as free:
        port = free.getsockname()[1]
    assert preview.screenshot(port) is None
    try:
        preview.screenshot(blender({"status": "ok"}, None))
    except preview.Busy:
        return
    raise AssertionError("a Blender with no 3D view gave a picture")


def test_the_newest_files_of_one_version(tmp_path) -> None:
    project = SimpleNamespace(library=tmp_path)
    assert preview.latest(project) == {}
    for at, name in enumerate(
        [
            "crate/v0001/stages/a/old.png",
            "barrel/v0002/stages/b/model.glb",
            "barrel/v0002/stages/b/view.png",
            "barrel/v0002/stages/b/log.txt",
        ]
    ):
        path = tmp_path / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(b"x")
        os.utime(path, (1000 + at, 1000 + at))
    (tmp_path / "barrel" / "asset.json").write_text('{"name": "Barrel"}')
    found = preview.latest(project)
    assert (found["asset"], found["version"], found["name"]) == ("barrel", "v0002", "Barrel")
    assert [f["path"] for f in found["files"]] == ["stages/b/view.png", "stages/b/model.glb"]
    assert preview.files(project, "crate", "v0001")["files"][0]["path"] == "stages/a/old.png"
    assert preview.files(project, "crate", "v0009") == {}


def test_the_routes_are_for_admins(anon, admin, monkeypatch) -> None:
    monkeypatch.setattr(preview, "screenshot", lambda: None)
    assert admin.get("/api/studio/preview/blender").status_code == 404
    monkeypatch.setattr(preview, "screenshot", lambda: b"PNG")
    assert admin.get("/api/studio/preview/blender").content == b"PNG"
    admin.cookies.clear()
    assert anon.get("/api/studio/preview/blender").status_code == 401
