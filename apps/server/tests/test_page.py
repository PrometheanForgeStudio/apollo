"""The open page, as agents see and drive it."""

import base64
import threading
import time
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient
from test_mcp_server import names, token
from test_studio import scratch  # noqa: F401  (its own project, never the person's)

from prometheus.studio.page import NoPage, PageHub, png
from prometheus.studio.tools import TOOLS
from prometheus.tooling import ToolContext


def test_nothing_open():
    hub = PageHub()
    with pytest.raises(NoPage):
        hub.state("game")


def test_the_tab_used_last_answers_and_only_it():
    hub = PageHub()
    hub.report("game", "tab-one-1", {"asset": "a"}, used=True)
    hub.report("game", "tab-two-2", {"asset": "b"}, used=True)
    hub.report("other", "tab-six-6", {"asset": "z"}, used=True)
    assert hub.state("game") == {"asset": "b"}

    got: list[dict] = []
    thread = threading.Thread(target=lambda: got.append(hub.send("game", "camera", {}, wait=5)))
    thread.start()
    for _ in range(100):
        if commands := hub.take("game", "tab-two-2"):
            break
        time.sleep(0.01)
    assert hub.take("game", "tab-one-1") == []
    number = commands[0]["id"]
    assert not hub.answer("game", "tab-one-1", number, {"ok": "no"})
    assert hub.answer("game", "tab-two-2", number, {"ok": "yes"})
    thread.join(5)
    assert got == [{"ok": "yes"}]


def test_a_silent_page_and_a_failed_command():
    hub = PageHub()
    hub.report("game", "tab-one-1", {}, used=True)
    with pytest.raises(NoPage, match="did not answer"):
        hub.send("game", "shot", {}, wait=0.05)


def test_only_a_png_data_url_is_a_picture():
    data = b"\x89PNG\r\n\x1a\nrest"
    assert png("data:image/png;base64," + base64.b64encode(data).decode()) == data
    for bad in ("", "data:image/png;base64,!!", "data:text/html;base64,aGk="):
        with pytest.raises(NoPage):
            png(bad)


def test_the_page_says_what_it_shows_and_a_token_cannot(app, admin: TestClient) -> None:
    tab = {"tab": "tab-one-1234"}
    body = {"state": {"asset": "crate", "version": "v0001"}, "used": True}
    assert admin.post("/api/studio/page/state", params=tab, json=body).status_code == 204
    ctx = SimpleNamespace(
        deps=ToolContext(app.state.db.engine, 1, "admin", app.state.settings.data_dir)
    )
    by_name = {t.name: t.function for t in TOOLS}
    assert by_name["get_selection"](ctx)["asset"] == "crate"

    agent = token(admin, full_control=True)
    offered = names(admin, agent)
    drive = {"get_selection", "get_view_image", "open_model", "set_camera", "set_view"}
    assert drive | {"compare", "play_clip", "present"} <= offered
    assert not {n for n in offered if n.startswith(("put_page", "page_commands"))}
    assert drive <= names(admin, token(admin))
    res = TestClient(app).post(
        "/api/studio/page/state",
        params=tab,
        json=body,
        headers={"Authorization": f"Bearer {agent}"},
    )
    assert res.status_code in (401, 403)
