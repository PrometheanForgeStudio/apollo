"""What the chat shows and does beyond text: pictures, checkpoints, helpers, errors."""

import base64

from conftest import say
from pydantic_ai.messages import (
    BinaryContent,
    ModelRequest,
    ModelResponse,
    TextPart,
    ThinkingPart,
    ToolCallPart,
    ToolReturnPart,
    UserPromptPart,
)
from test_assistant import OLLAMA, Script, script  # noqa: F401  (the fake model)

from prometheus.assistant import history
from prometheus.assistant.timing import Timed

PNG = base64.b64encode(b"\x89PNG\r\n\x1a\n....").decode()


def chat(admin) -> str:
    provider = admin.post("/api/ai/providers", json=OLLAMA).json()
    made = admin.post(
        "/api/ai/conversations",
        json={"title": "New chat", "provider_id": provider["id"], "model": "m"},
    )
    return made.json()["id"]


def send(admin, chat_id: str, **body) -> str:
    reply = say(admin, f"/api/ai/conversations/{chat_id}/messages", json=body)
    assert reply.status_code == 200, reply.text
    return reply.text


def shown(admin, chat_id: str) -> dict:
    return admin.get(f"/api/ai/conversations/{chat_id}/chat").json()


def test_a_picture_goes_to_the_model_and_shows(admin, script: Script) -> None:  # noqa: F811
    chat_id = chat(admin)
    script.steps = ["Nice."]
    send(admin, chat_id, text="Look", pictures=[{"media_type": "image/png", "data": PNG}])
    prompt = next(p for p in script.requests[0][-1].parts if isinstance(p, UserPromptPart))
    assert prompt.content[0] == "Look" and prompt.content[1].media_type == "image/png"
    mine = shown(admin, chat_id)["messages"][0]["parts"]
    assert [p["type"] for p in mine] == ["text", "file"]
    assert mine[1]["url"] == f"data:image/png;base64,{PNG}"


def test_only_pictures_are_taken(admin, script: Script) -> None:  # noqa: F811
    chat_id = chat(admin)
    for bad in ({"media_type": "text/html", "data": PNG}, {"media_type": "image/png", "data": "!"}):
        reply = say(
            admin,
            f"/api/ai/conversations/{chat_id}/messages",
            json={"text": "x", "pictures": [bad]},
        )
        assert reply.status_code == 422


def test_restoring_a_checkpoint_drops_what_came_after(admin, script: Script) -> None:  # noqa: F811
    chat_id = chat(admin)
    script.steps = ["One.", "Two.", "Three."]
    for text in ("first", "second", "third"):
        send(admin, chat_id, text=text)
    url = f"/api/ai/conversations/{chat_id}/restore"
    assert admin.post(url, json={"keep": 3}).status_code == 409
    assert admin.post(url, json={"keep": 1}).status_code == 204
    messages = shown(admin, chat_id)["messages"]
    assert [p["text"] for m in messages for p in m["parts"]] == ["first", "One."]
    script.steps = ["Again."]
    send(admin, chat_id, text="second, again")
    said = [
        p.content
        for m in script.requests[-1]
        if isinstance(m, ModelRequest)
        for p in m.parts
        if isinstance(p, UserPromptPart)
    ]
    assert said == ["first", "second, again"]


def test_a_helpers_calls_are_shown_and_kept(admin, script: Script) -> None:  # noqa: F811
    admin.put("/api/settings/ai", json={"delegation_enabled": True})
    chat_id = chat(admin)
    script.steps = [
        ("delegate_task", {"agent_name": "investigator", "task": "count the assets"}),
        ("list_assets", {}),
        "There are none.",
        "None.",
    ]
    stream = send(admin, chat_id, text="How many assets?")
    assert "event: steps" in stream
    calls = [
        p for m in shown(admin, chat_id)["messages"] for p in m["parts"] if p["type"] == "tool"
    ]
    assert [(s["name"], s["status"]) for s in calls[0]["steps"]] == [("list_assets", "done")]


def test_web_results_give_sources_and_long_results_keep_their_end() -> None:
    found = history.sources_of(
        [
            {"url": "https://a.example/x", "title": "A"},
            {"web": {"uri": "https://b.example"}},
            {"url": "javascript:alert(1)"},
        ]
    )
    assert [(s.url, s.title) for s in found] == [
        ("https://a.example/x", "A"),
        ("https://b.example", None),
    ]
    long = history.text_of("start" + "x" * 40_000 + "ValueError: the end")
    assert long.startswith("start") and long.endswith("ValueError: the end")


def test_pictures_a_call_returns_are_not_its_text() -> None:
    picture = BinaryContent(b"hi", media_type="image/png")
    reply = ModelResponse(parts=[ToolCallPart("view_model", {}, "1")])
    result = ModelRequest(parts=[ToolReturnPart("view_model", ["crate v0001", picture], "1")])
    part = history.ui_messages(history.load(history.dump([reply, result])))[0].parts[0]
    assert (part.result, part.pictures) == ("crate v0001", ["data:image/png;base64,aGk="])


def test_a_failed_call_is_told_apart() -> None:
    assert history.failed(ToolReturnPart("t", "bad", "1", outcome="retried"))
    assert history.failed(ToolReturnPart("t", "x", "1", outcome="failed"))
    assert not history.failed(ToolReturnPart("t", "x", "1"))


def test_generated_interface_takes_only_the_fixed_blocks(admin, script: Script) -> None:  # noqa: F811
    chat_id = chat(admin)
    good = {"blocks": [{"type": "stats", "items": [{"label": "Triangles", "value": 1200}]}]}
    missing = {"asset_id": "crate", "version": "v0001", "path": "../../x.glb", "type": "model"}
    script.steps = [("show_ui", good), ("show_ui", {"blocks": [missing]}), "Done."]
    send(admin, chat_id, text="Show me")
    calls = [
        p for m in shown(admin, chat_id)["messages"] for p in m["parts"] if p["type"] == "tool"
    ]
    assert [c["status"] for c in calls] == ["done", "error"]


def test_a_reply_can_be_rated(admin, script: Script) -> None:  # noqa: F811
    chat_id = chat(admin)
    script.steps = ["One.", "Two."]
    send(admin, chat_id, text="first")
    send(admin, chat_id, text="second")
    url = f"/api/ai/conversations/{chat_id}/feedback"
    assert admin.post(url, json={"turn": 0, "rating": "good"}).status_code == 204
    assert admin.post(url, json={"turn": 2, "rating": "good"}).status_code == 409
    assert [m["rating"] for m in shown(admin, chat_id)["messages"]] == [None, "good", None, None]
    admin.post(url, json={"turn": 0, "rating": None})
    assert shown(admin, chat_id)["messages"][1]["rating"] is None


def test_a_text_file_goes_to_the_model_but_is_not_the_question(admin, script: Script) -> None:  # noqa: F811
    chat_id = chat(admin)
    script.steps = ["Read."]
    send(admin, chat_id, text="Look", files=[{"name": "a.py", "text": "print(1)"}])
    prompt = next(p for p in script.requests[0][-1].parts if isinstance(p, UserPromptPart))
    assert prompt.content == ["Look", "Attached file a.py:\n```\nprint(1)\n```"]
    mine = shown(admin, chat_id)["messages"][0]["parts"]
    assert [(p["type"], p["name"], p["text"]) for p in mine] == [
        ("text", "", "Look"),
        ("file", "a.py", "print(1)"),
    ]


def test_thinking_is_timed() -> None:
    told: list = []
    timed = Timed(lambda event, data: told.append((event, data)))
    timed("thinking", "Hm")
    timed("thinking", "m.")
    timed("text", "Yes")
    assert ("thought", {"seconds": 1}) in told
    reply = ModelResponse(parts=[ThinkingPart("Hmm."), TextPart("Yes")])
    timed.note([reply])
    assert history.ui_messages([reply])[0].parts[0].seconds == 1
