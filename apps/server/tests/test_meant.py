"""Asset details, variations, batches, grouped uploads and the phone's finishes."""

import urllib.request
from pathlib import Path

from fastapi.testclient import TestClient
from test_studio import scratch  # noqa: F401  (a library of its own)

from prometheus.studio import phone
from prometheus.studio.projects import Project


def test_details_and_batches(admin: TestClient) -> None:
    made = admin.post(
        "/api/studio/batches",
        json={"title": "Tavern", "tier": "balanced", "items": [{"name": "Stool"}, {"name": "Mug"}]},
    )
    assert made.status_code == 201, made.text
    assert made.json()["counts"] == {"to do": 2}
    asset = made.json()["items"][0]["asset_id"]
    changed = admin.put(f"/api/studio/assets/{asset}/details", json={"tags": ["wood"]})
    assert changed.json()["tags"] == ["wood"] and changed.json()["tier"] == "balanced"
    refused = admin.put(f"/api/studio/assets/{asset}/details", json={"tier": "huge"})
    assert refused.status_code >= 400
    assert admin.put("/api/studio/asset-defaults", json={"target": "web"}).json() == {
        "target": "web"
    }
    assert admin.get("/api/studio/batches").json()[0]["title"] == "Tavern"


def test_files_uploaded_together_keep_their_names(
    admin: TestClient, tmp_path: Path, monkeypatch
) -> None:
    # Never the person's own uploads folder.
    monkeypatch.setattr(Project, "uploads", property(lambda _: tmp_path / "uploads"))
    first = admin.put("/api/studio/uploads?name=chair.obj&group=ab12", content=b"o x").json()
    second = admin.put("/api/studio/uploads?name=chair.mtl&group=ab12", content=b"newmtl x").json()
    assert Path(first["path"]).parent == Path(second["path"]).parent
    assert Path(second["path"]).name == "chair.mtl"
    again = admin.put("/api/studio/uploads?name=chair.mtl&group=ab12", content=b"other")
    assert again.status_code >= 400 and Path(second["path"]).read_bytes() == b"newmtl x"


def test_the_phone_page_offers_each_finish(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setenv(phone.BIND, "127.0.0.1")
    for name in ("a.glb", "b.glb", "c.glb"):
        (tmp_path / name).write_bytes(name.encode())
    finishes = [
        {"name": "Red", "files": {"glb": tmp_path / "b.glb"}},
        {"name": "Blue", "files": {"glb": tmp_path / "c.glb"}},
    ]
    share = phone.PhoneShare()
    try:
        url = share.link("Stool", {"glb": tmp_path / "a.glb"}, finishes)["url"]
        page = urllib.request.urlopen(url).read().decode()
        assert ">Red</button>" in page and "model-1.glb" in page
        assert urllib.request.urlopen(url + "model-1.glb").read() == b"c.glb"
        assert urllib.request.urlopen(url + "model.glb").read() == b"a.glb"
    finally:
        share.stop()
