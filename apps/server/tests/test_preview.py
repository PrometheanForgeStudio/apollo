"""What the live preview shows: the last build picture and the newest files."""

import os
import time
from types import SimpleNamespace

from prometheus.studio import preview


def test_the_build_picture_while_it_is_recent(tmp_path) -> None:
    project = SimpleNamespace(library=tmp_path)
    assert preview.build_picture(project) is None
    picture = tmp_path / "crate" / "scripts" / "look" / "views.png"
    picture.parent.mkdir(parents=True)
    picture.write_bytes(b"PNG")
    assert preview.build_picture(project) == b"PNG"
    old = time.time() - preview.RECENT_S - 1
    os.utime(picture, (old, old))
    assert preview.build_picture(project) is None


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
    monkeypatch.setattr(preview, "build_picture", lambda project: None)
    assert admin.get("/api/studio/preview/blender").status_code == 404
    monkeypatch.setattr(preview, "build_picture", lambda project: b"PNG")
    assert admin.get("/api/studio/preview/blender").content == b"PNG"
    admin.cookies.clear()
    assert anon.get("/api/studio/preview/blender").status_code == 401
