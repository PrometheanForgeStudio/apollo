"""A workflow's agent node, run for real: the pipeline asks, a chat with a fake model answers."""

import time
from pathlib import Path

from fastapi.testclient import TestClient
from test_assistant import Script, decide, events, script, set_ai  # noqa: F401 - fixtures
from test_builds import game, identity  # noqa: F401 - fixtures
from test_studio import finished, new_asset, scratch  # noqa: F401 - fixtures

from prometheus.studio import agent_nodes


def run(admin: TestClient, monkeypatch, params: dict) -> dict:
    return finished(admin, start(admin, monkeypatch, params)["id"])


def start(admin: TestClient, monkeypatch, params: dict) -> dict:
    """A run of a workflow with one agent step, not waited for."""
    monkeypatch.setattr(agent_nodes, "EVERY", 0.05)
    graph = {
        "schema": "apollo.workflow/1",
        "id": "ask",
        "nodes": [
            {"id": "value", "type": "text.value", "params": {"text": "a red crate"}},
            {"id": "run", "type": "agent.run", "params": params},
        ],
        "edges": [
            {"source": "value", "sourcePort": "text", "target": "run", "targetPort": "context_1"}
        ],
    }
    saved = admin.put("/api/studio/workflows/ask", json={"workflow": graph, "new": True})
    assert saved.is_success and saved.json()["problem"] is None, saved.text
    body = {"asset_id": new_asset(admin), "inputs": {}}
    started = admin.post("/api/studio/workflows/ask/run", json=body)
    assert started.is_success, started.text
    return started.json()


def chats(admin: TestClient) -> list[dict]:
    return admin.get("/api/ai/conversations").json()


def test_the_agent_gets_the_prompt_and_context_and_answers(
    admin: TestClient,
    game: Path,  # noqa: F811
    script: Script,  # noqa: F811
    monkeypatch,
) -> None:
    local = {"kind": "ollama", "name": "Local", "values": {"base_url": "http://127.0.0.1:1"}}
    provider = admin.post("/api/ai/providers", json=local).json()["id"]
    set_ai(admin, default_model={"provider_id": provider, "model": "m"})
    script.steps = ["A crate, painted red."]

    done = run(admin, monkeypatch, {"prompt": "Describe it.", "instructions": "Be brief."})

    assert done["status"] == "completed", done
    asked = str(script.requests[0][-1].parts[-1].content)
    assert "Describe it." in asked and "Be brief." in asked and "a red crate" in asked
    assert [c["title"] for c in chats(admin)] == ["Workflow step: run"]


def test_a_step_waiting_for_approval_says_so_and_goes_on_once_approved(
    admin: TestClient,
    game: Path,  # noqa: F811
    script: Script,  # noqa: F811
    monkeypatch,
) -> None:
    local = {"kind": "ollama", "name": "Local", "values": {"base_url": "http://127.0.0.1:1"}}
    provider = admin.post("/api/ai/providers", json=local).json()["id"]
    set_ai(admin, default_model={"provider_id": provider, "model": "m"})
    script.steps = [("set_update_notice", {"enabled": True}), "Done."]

    going = start(admin, monkeypatch, {"prompt": "Turn on the notice."})

    asset = f"/api/studio/assets/{going['args'][2]}"
    for _ in range(300):
        versions = admin.get(asset).json()["versions_detail"]
        if versions:
            version = f"{asset}/versions/{versions[-1]['version']}"
            step = admin.get(version).json()["stages"].get("run", {})
            if "waiting" in step:
                break
        time.sleep(0.1)
    else:
        raise AssertionError("the step never said it was waiting")
    chat = step["waiting"]["chat"]
    assert [c["id"] for c in chats(admin)] == [chat]

    events(decide(admin, chat, {"call-1": True}))

    assert finished(admin, going["id"])["status"] == "completed"
    assert "waiting" not in admin.get(version).json()["stages"]["run"]


def test_a_reply_that_broke_off_fails_the_step(
    admin: TestClient,
    game: Path,  # noqa: F811
    script: Script,  # noqa: F811
    monkeypatch,
) -> None:
    local = {"kind": "ollama", "name": "Local", "values": {"base_url": "http://127.0.0.1:1"}}
    provider = admin.post("/api/ai/providers", json=local).json()["id"]
    set_ai(admin, default_model={"provider_id": provider, "model": "m"})
    script.steps = ["cut off"]

    done = run(admin, monkeypatch, {"prompt": "Describe it."})

    assert done["status"] == "failed", done


def test_no_model_to_use_fails_the_step_and_says_why(
    admin: TestClient,
    game: Path,  # noqa: F811
    monkeypatch,
) -> None:
    done = run(admin, monkeypatch, {"prompt": "Describe it."})

    assert done["status"] == "failed"
    assert "Choose a model" in admin.get(f"/api/studio/runs/{done['id']}/log").text
