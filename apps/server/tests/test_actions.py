"""Actions: a skill with a form, kept as a project workflow."""

import pytest
from fastapi.testclient import TestClient
from test_assistant import Script, decide, events, new_chat, parts, script, send, set_ai  # noqa: F401
from test_builds import game, identity  # noqa: F401 - fixtures
from test_studio import finished, new_asset, scratch  # noqa: F401 - fixtures

from muse_studio import agent_nodes
from prometheus.studio import actions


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
