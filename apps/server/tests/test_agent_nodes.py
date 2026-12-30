"""A workflow's agent node, run for real: the pipeline asks, a chat with a fake model answers."""

from pathlib import Path

from fastapi.testclient import TestClient
from test_assistant import Script, script, set_ai  # noqa: F401 - fixtures
from test_builds import game, identity  # noqa: F401 - fixtures
from test_studio import finished, new_asset, scratch  # noqa: F401 - fixtures

from prometheus.studio import agent_nodes


def run(admin: TestClient, monkeypatch, params: dict) -> dict:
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
    return finished(admin, started.json()["id"])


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


def test_no_model_to_use_fails_the_step_and_says_why(
    admin: TestClient,
    game: Path,  # noqa: F811
    monkeypatch,
) -> None:
    done = run(admin, monkeypatch, {"prompt": "Describe it."})

    assert done["status"] == "failed"
    assert "Choose a model" in admin.get(f"/api/studio/runs/{done['id']}/log").text
