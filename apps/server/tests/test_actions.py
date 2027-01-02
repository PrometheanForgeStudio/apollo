"""Actions: a skill with a form, kept as a project workflow."""

import base64
import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from test_assistant import Script, decide, events, new_chat, parts, script, send, set_ai  # noqa: F401
from test_builds import game, identity  # noqa: F401 - fixtures
from test_studio import finished, new_asset, scratch  # noqa: F401 - fixtures

from muse_server import agent_nodes
from prometheus.studio import actions

PNG = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR4nGNg+M/wHwAEAQH/RNcbLQAAAABJRU5ErkJggg=="
)


def an_input(name: str, kind: str = "text", default: str | None = None) -> actions.ActionInput:
    return actions.ActionInput(name=name, label=name.title(), kind=kind, default=default)


@pytest.mark.parametrize(
    "inputs",
    [
        [],
        [an_input("subject"), an_input("style", default="flat")],
        [an_input("subject"), an_input("reference", "picture"), an_input("model", "mesh")],
    ],
)
def test_an_action_is_a_workflow_that_runs(admin: TestClient, inputs: list) -> None:
    made = actions.graph("Draw it", "apollo-assets", "Draw what is asked.", inputs, ["image"])
    made["id"] = "action-draw"
    checked = admin.post("/api/studio/workflow-check", json={"workflow": made}).json()
    assert checked == {"problem": None}
    assert set(made["inputs"]) == {given.name for given in inputs}
    saved = admin.put("/api/studio/workflows/action-draw", json={"workflow": made, "new": True})
    assert saved.status_code == 200, saved.text


def test_two_inputs_of_one_name_are_refused() -> None:
    with pytest.raises(ValueError):
        actions.graph("A", "x", "Do.", [an_input("a"), an_input("a")], ["text"])


def test_the_assistant_makes_an_action_and_it_runs(
    admin: TestClient,
    game,  # noqa: F811
    script: Script,  # noqa: F811
    monkeypatch,
) -> None:
    monkeypatch.setattr(agent_nodes, "EVERY", 0.05)
    chat = new_chat(admin)
    asked = {
        "name": "draw",
        "title": "Draw it",
        "skill": "apollo-assets",
        "instruction": "Draw what is asked.",
        "inputs": [
            {"name": "subject", "label": "Subject"},
            {"name": "style", "label": "Style", "default": "flat colours"},
        ],
        "outputs": ["text"],
    }
    script.steps = [
        ("search_tools", {"queries": ["create action"]}),
        ("create_action", asked),
        "Made.",
    ]
    send(admin, chat, "Make an action that draws")
    waiting = [p for p in parts(admin, chat) if p[-1] == "pending"]
    assert [p[2] for p in waiting] == ["create_action"]
    assert admin.get("/api/studio/workflows/action-draw").status_code >= 400, "not before approval"

    events(decide(admin, chat, {"call-2": True}))
    saved = admin.get("/api/studio/workflows/action-draw").json()
    assert saved["problem"] is None

    provider = admin.get("/api/ai/providers").json()[0]["id"]
    set_ai(admin, default_model={"provider_id": provider, "model": "test"})
    script.steps = ["Drawn."]
    body = {"asset_id": new_asset(admin), "inputs": {"subject": "a red crate"}}
    run = admin.post("/api/studio/workflows/action-draw/run", json=body).json()
    done = finished(admin, run["id"])

    assert done["status"] == "completed", done
    told = str(script.requests[-1][-1].parts[-1].content)
    assert "Subject: a red crate" in told and "Style: flat colours" in told
    assert "read these skills with read_skill: apollo-assets" in told


@pytest.mark.parametrize("writes", [True, False])
def test_what_an_action_makes_is_the_result(
    admin: TestClient,
    game,  # noqa: F811
    script: Script,  # noqa: F811
    monkeypatch,
    writes: bool,
) -> None:
    monkeypatch.setattr(agent_nodes, "EVERY", 0.05)
    answer = agent_nodes.AgentNodes._answer

    def and_draw(self, request, reply) -> None:
        if writes:
            out = Path(json.loads(request.read_text("utf-8"))["out"])
            (out / "result.png").write_bytes(PNG)
        answer(self, request, reply)

    monkeypatch.setattr(agent_nodes.AgentNodes, "_answer", and_draw)
    local = {"kind": "ollama", "name": "Local", "values": {"base_url": "http://127.0.0.1:1"}}
    provider = admin.post("/api/ai/providers", json=local).json()["id"]
    set_ai(admin, default_model={"provider_id": provider, "model": "m"})
    script.steps = ["Drawn."]
    inputs = [an_input("reference", "picture")]
    made = actions.graph("Draw it", "apollo-assets", "Draw.", inputs, ["image"])
    body = {"workflow": made | {"id": "action-draw"}, "new": True}
    assert admin.put("/api/studio/workflows/action-draw", json=body).is_success
    asset = new_asset(admin)
    picture = Path(game) / "reference.png"
    picture.write_bytes(PNG)
    body = {"asset_id": asset, "inputs": {"reference": str(picture)}}
    run = admin.post("/api/studio/workflows/action-draw/run", json=body)
    assert run.is_success, run.text
    done = finished(admin, run.json()["id"])
    assert done["status"] == "completed", done

    version = admin.get(f"/api/studio/assets/{asset}").json()["versions_detail"][-1]
    record = admin.get(f"/api/studio/assets/{asset}/versions/{version['version']}").json()
    assert record["main_artifact"] == "agent:image"
    if writes:
        assert record["artifacts"]["agent:image"]["stage"] == "agent"
