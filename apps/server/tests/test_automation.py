import logging
import time
from datetime import datetime

import pytest
from conftest import add_user, user_id
from fastapi.testclient import TestClient
from test_assistant import OLLAMA, Script, script  # noqa: F401

from prometheus.api import update


def make(admin: TestClient, **body: object) -> dict:
    res = admin.post("/api/automation", json={"name": "Nightly", **body})
    assert res.status_code == 201, res.text
    return res.json()


def done(admin: TestClient) -> dict:
    for _ in range(200):
        [row] = admin.get("/api/automation").json()
        if row["last_status"] not in (None, "running"):
            return row
        time.sleep(0.01)
    raise AssertionError("it did not finish")


def test_run_now_as_a_job(admin: TestClient, monkeypatch) -> None:
    monkeypatch.setattr(update, "check_for_update", lambda db: None)
    assert {a["id"] for a in admin.get("/api/automation/actions").json()} == {
        "check_for_updates",
        "ask_assistant",
    }
    trigger = make(admin, action="check_for_updates", cron="0 3 * * *")
    assert trigger["webhook_path"] is None
    job = admin.post(f"/api/automation/{trigger['id']}/run").json()
    assert done(admin)["last_status"] == "succeeded"
    assert admin.get(f"/api/jobs/{job}").json()["title"] == "Nightly"


def test_schedules_fire_once_in_their_minute(admin: TestClient, monkeypatch) -> None:
    runs = []
    monkeypatch.setattr(update, "check_for_update", lambda db: runs.append(1))
    trigger = make(admin, action="check_for_updates", cron="30 3 * * *")

    async def tick(hour: int, minute: int, second: int = 0) -> None:
        admin.app.state.runner.tick(datetime(2030, 1, 1, hour, minute, second))

    for when in ((3, 29), (3, 30, 5), (3, 30, 25)):
        admin.portal.call(tick, *when)
    done(admin)
    assert len(runs) == 1

    admin.patch(f"/api/automation/{trigger['id']}", json={"enabled": False})
    admin.portal.call(tick, 3, 30, 45)
    assert len(runs) == 1


def test_bad_triggers(admin: TestClient) -> None:
    for body in (
        {"action": "nope", "cron": "* * * * *"},
        {"action": "check_for_updates", "cron": "every day"},
        {"action": "check_for_updates", "cron": "* * * * * *"},
        {"action": "ask_assistant"},
    ):
        assert admin.post("/api/automation", json={"name": "x", **body}).status_code == 422


def test_a_webhook_is_its_own_key_and_cannot_be_hammered(
    admin: TestClient, monkeypatch
) -> None:
    monkeypatch.setattr(update, "check_for_update", lambda db: None)
    path = make(admin, action="check_for_updates")["webhook_path"]
    anon = TestClient(admin.app)
    anon.portal = admin.portal
    assert anon.post("/api/automation/hooks/wrong").status_code == 404
    assert anon.post(path).status_code == 202
    done(admin)
    assert anon.post(path).status_code == 429


def test_a_demoted_owners_trigger_stops(admin: TestClient) -> None:
    bob = add_user(admin, "bob", is_admin=True)
    path = make(bob, action="check_for_updates")["webhook_path"]
    admin.patch(f"/api/users/{user_id(admin, 'bob')}", json={"is_admin": False})
    assert admin.post(path).status_code == 409


def test_the_assistant_action_can_look_but_not_change(
    admin: TestClient, script: Script  # noqa: F811
) -> None:
    provider = admin.post("/api/ai/providers", json=OLLAMA).json()["id"]
    admin.put(
        "/api/settings/ai", json={"default_model": {"provider_id": provider, "model": "m"}}
    )
    trigger = make(admin, action="ask_assistant", prompt="Who is here?")
    script.steps = [("list_users", {}), "Just the admin."]
    job = admin.post(f"/api/automation/{trigger['id']}/run").json()
    assert done(admin)["last_status"] == "succeeded"
    assert "set_update_notice" not in script.tools and "remember" not in script.tools
    assert admin.get(f"/api/jobs/{job}").json()["lines"] == ["Used list_users", "Just the admin."]
    assert [c["title"] for c in admin.get("/api/ai/conversations").json()] == ["Nightly"]


def test_the_access_log_hides_a_webhooks_secret(
    admin: TestClient, caplog: pytest.LogCaptureFixture
) -> None:
    access = logging.getLogger("uvicorn.access")
    with caplog.at_level(logging.INFO, logger="uvicorn.access"):
        caplog.handler.setLevel(logging.INFO)
        access.addHandler(caplog.handler)
        access.info(
            '%s - "%s %s HTTP/%s" %d', "1.2.3.4", "POST", "/api/automation/hooks/s3cret?x=1",
            "1.1", 202,
        )
        access.removeHandler(caplog.handler)
    assert "s3cret" not in caplog.text
    assert "/api/automation/hooks/[hidden]?x=1" in caplog.text
