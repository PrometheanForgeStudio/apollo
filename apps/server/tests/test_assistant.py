import asyncio
import json
import sys
import time
from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace

import httpx2
import pytest
from conftest import add_user, say
from fastapi.testclient import TestClient
from pydantic_ai.messages import ModelResponse, TextPart
from pydantic_ai.models.function import AgentInfo, DeltaToolCall, FunctionModel

from prometheus.assistant import providers

OLLAMA = {"kind": "ollama", "name": "Local", "values": {"base_url": "http://127.0.0.1:1"}}


MCP_SERVER = """
import os
from mcp.server.mcpserver import MCPServer

server = MCPServer("demo")


@server.tool()
def whoami() -> str:
    return "token=" + os.environ.get("DEMO_TOKEN", "")


server.run()
"""


class Script:
    """A fake model: each request takes the next step. A str is a reply, a (name, args)
    pair a tool call."""

    def __init__(self) -> None:
        self.steps: list = []
        self.requests: list[list] = []
        self.tools: list[str] = []
        self.instructions = ""
        self.side_answer = '"Side answer"'

    async def __call__(self, messages, info: AgentInfo):
        self.requests.append(messages)
        self.tools = [t.name for t in info.function_tools]
        self.instructions = info.instructions or ""
        step = self.steps.pop(0)
        if step == "hang":
            yield "started "
            await asyncio.Event().wait()
        elif step == "cut off":  # words first, then the failure, as an external agent does
            yield "404 Provider returned error"
            raise RuntimeError("the model is down")
        elif step == "boom":
            raise RuntimeError("the model is down")
        elif isinstance(step, Exception):
            raise step
        elif isinstance(step, str):
            yield step
        else:
            name, args = step
            if isinstance(args, list):  # the arguments, written a piece at a time
                call = DeltaToolCall(name=name, json_args=args[0])
                call.tool_call_id = f"call-{len(self.requests)}"
                yield {0: call}
                for piece in args[1:]:
                    yield {0: DeltaToolCall(json_args=piece)}
                return
            call = DeltaToolCall(name=name, json_args=json.dumps(args))
            call.tool_call_id = f"call-{len(self.requests)}"
            yield {0: call}


@pytest.fixture
def script(monkeypatch: pytest.MonkeyPatch) -> Script:
    fake = Script()

    def plain(messages, info) -> ModelResponse:  # the title and advisor models
        return ModelResponse(parts=[TextPart(fake.side_answer)])

    model = FunctionModel(plain, stream_function=fake)
    monkeypatch.setattr(providers, "build_model", lambda *args: model)
    return fake


def new_chat(admin: TestClient) -> str:
    provider = admin.post("/api/ai/providers", json=OLLAMA).json()["id"]
    body = {"provider_id": provider, "model": "test"}
    return admin.post("/api/ai/conversations", json=body).json()["id"]


def events(response) -> list[tuple[str, object]]:
    assert response.status_code == 200, response.text
    out = []
    for block in response.text.strip().split("\n\n"):
        fields = dict(line.split(": ", 1) for line in block.split("\n"))
        if fields.get("event", "start") != "start":
            out.append((fields["event"], json.loads(fields["data"])))
    return out


def send(admin: TestClient, chat: str, text: str) -> list[tuple[str, object]]:
    return events(say(admin, f"/api/ai/conversations/{chat}/messages", json={"text": text}))


def decide(admin: TestClient, chat: str, decisions: dict[str, bool]):
    return say(admin, f"/api/ai/conversations/{chat}/approvals", json={"decisions": decisions})


def read(admin: TestClient, chat: str) -> dict:
    return admin.get(f"/api/ai/conversations/{chat}/chat").json()


def parts(admin: TestClient, chat: str) -> list[tuple]:
    return [
        (m["role"], p["type"], p["text"] or p["name"], p["status"])
        for m in read(admin, chat)["messages"]
        for p in m["parts"]
    ]


def update_notice(admin: TestClient) -> bool:
    return admin.get("/api/settings/update").json()["enabled"]


def test_a_reply_streams_and_is_saved(admin: TestClient, script: Script) -> None:
    chat = new_chat(admin)
    script.steps = ["Hello there", "Again"]
    assert send(admin, chat, "Hi\nfirst") == [("text", "Hello there"), ("done", None)]
    assert send(admin, chat, "More")[-1] == ("done", None)
    assert len(script.requests[-1]) == 3  # the earlier exchange is sent back
    assert read(admin, chat)["title"] == "Hi first"
    assert parts(admin, chat) == [
        ("user", "text", "Hi\nfirst", None),
        ("assistant", "text", "Hello there", None),
        ("user", "text", "More", None),
        ("assistant", "text", "Again", None),
    ]


def test_a_read_tool_runs_without_asking(admin: TestClient, script: Script) -> None:
    chat = new_chat(admin)
    script.steps = [("list_users", {}), "One admin."]
    seen = send(admin, chat, "Who is here?")
    assert [name for name, _ in seen] == ["tool", "tool_result", "text", "done"]
    assert "admin" in seen[1][1]["result"]
    assert parts(admin, chat)[1] == ("assistant", "tool", "list_users", "done")


@pytest.mark.parametrize("approved", [True, False])
def test_a_change_waits_for_approval(admin: TestClient, script: Script, approved: bool) -> None:
    chat = new_chat(admin)
    script.steps = [("set_update_notice", {"enabled": True}), "Done."]
    send(admin, chat, "Turn on the notice")
    assert parts(admin, chat)[1] == ("assistant", "tool", "set_update_notice", "pending")
    assert not update_notice(admin)

    assert decide(admin, chat, {"wrong": True}).status_code == 409
    events(decide(admin, chat, {"call-1": approved}))
    assert update_notice(admin) is approved
    assert [p[2] for p in parts(admin, chat)] == [
        "Turn on the notice", "set_update_notice", "Done."
    ]
    status = "done" if approved else "denied"
    assert parts(admin, chat)[1] == ("assistant", "tool", "set_update_notice", status)
    assert decide(admin, chat, {"call-1": True}).status_code == 409
    action = "assistant.approve" if approved else "assistant.deny"
    assert action in [e["action"] for e in admin.get("/api/audit").json()]


def test_a_new_message_declines_what_was_waiting(admin: TestClient, script: Script) -> None:
    chat = new_chat(admin)
    script.steps = [("set_update_notice", {"enabled": True}), "Fine, leaving it."]
    send(admin, chat, "Turn on the notice")
    send(admin, chat, "Never mind")
    assert not update_notice(admin)
    assert parts(admin, chat)[1][3] == "denied"


def test_stop_keeps_what_was_said(admin: TestClient, script: Script) -> None:
    chat = new_chat(admin)
    script.steps = ["hang", "ok"]
    turns = admin.app.state.turns

    async def stop_soon() -> None:
        while not script.requests:
            await asyncio.sleep(0.01)
        await asyncio.sleep(0.05)
        turns.stop(chat)

    stopper = admin.portal.start_task_soon(stop_soon)
    assert send(admin, chat, "Talk")[-1] == ("done", None)
    stopper.result(timeout=5)
    for _ in range(100):
        if not read(admin, chat)["running"]:
            break
        time.sleep(0.01)
    assert [p[2] for p in parts(admin, chat)] == ["Talk", "started "]
    assert send(admin, chat, "Go on")[0] == ("text", "ok")
    assert admin.post(f"/api/ai/conversations/{chat}/stop").status_code == 409


def test_a_model_error_is_reported_and_the_question_kept(
    admin: TestClient, script: Script
) -> None:
    chat = new_chat(admin)
    script.steps = ["boom", "Back again"]
    seen = send(admin, chat, "Hello?")
    assert seen[0][0] == "error" and "the model is down" in seen[0][1]
    assert parts(admin, chat) == [("user", "text", "Hello?", None)]
    assert send(admin, chat, "Retry")[0] == ("text", "Back again")


def test_no_model(admin: TestClient) -> None:
    chat = admin.post("/api/ai/conversations", json={}).json()["id"]
    res = say(admin, f"/api/ai/conversations/{chat}/messages", json={"text": "hi"})
    assert (res.status_code, res.json()["detail"]) == (422, "Pick a model first")


def test_another_admins_chat_is_hidden(admin: TestClient) -> None:
    chat = new_chat(admin)
    other = add_user(admin, "bob", is_admin=True)
    assert other.get(f"/api/ai/conversations/{chat}/chat").status_code == 404


def test_memory(admin: TestClient, script: Script) -> None:
    chat = new_chat(admin)
    script.steps = [("remember", {"note": "Likes  short answers"}), "Noted.", "Yes."]
    send(admin, chat, "Remember that")
    send(admin, chat, "What do I like?")
    assert "[1] Likes short answers" in script.instructions

    admin.put("/api/settings/ai", json={"memory_enabled": False})
    script.steps = ["Ok."]
    send(admin, chat, "And now?")
    assert "remember" not in script.tools and "short answers" not in script.instructions


def test_title_and_advisor_models(admin: TestClient, script: Script) -> None:
    chat = new_chat(admin)
    ref = {"provider_id": admin.get("/api/ai/providers").json()[0]["id"], "model": "other"}
    admin.put("/api/settings/ai", json={"title_model": ref, "advisor_model": ref})
    script.steps = [("ask_advisor", {"question": "Well?"}), "Done."]
    seen = send(admin, chat, "Ask around")
    assert ("tool_result", {"id": "call-1", "result": '"Side answer"'}) in seen
    assert read(admin, chat)["title"] == "Side answer"


def test_an_unreachable_integration_is_skipped(admin: TestClient, script: Script) -> None:
    chat = new_chat(admin)
    body = {
        "id": "gone",
        "kind": "mcp-git",
        "name": "Gone",
        "transport": {"type": "stdio", "command": "/does/not/exist"},
    }
    assert admin.post("/api/ai/integrations", json=body).status_code == 201
    script.steps = ["Still here."]
    seen = send(admin, chat, "Hi")
    assert seen[0] == ("error", "Couldn't use the integration “Gone”")
    assert ("text", "Still here.") in seen


def test_an_integrations_tools_need_approval(
    admin: TestClient, script: Script, tmp_path: Path
) -> None:
    server = tmp_path / "server.py"
    server.write_text(MCP_SERVER)
    chat = new_chat(admin)
    body = {
        "id": "demo",
        "kind": "mcp-memory",
        "name": "Demo",
        "transport": {"type": "stdio", "command": sys.executable, "args": [str(server)]},
        "token_env": "DEMO_TOKEN",
        "token": "s3cret",
    }
    assert admin.post("/api/ai/integrations", json=body).status_code == 201
    script.steps = [("search_tools", {"queries": ["whoami"]}), ("demo_whoami", {}), "Done."]
    send(admin, chat, "Ask the server")
    assert ("assistant", "tool", "demo_whoami", "pending") in parts(admin, chat)
    seen = events(decide(admin, chat, {"call-2": True}))
    assert any(name == "tool_result" and "s3cret" in data["result"] for name, data in seen)


@pytest.mark.parametrize(
    ("kind", "answer", "url"),
    [
        ("anthropic", {"data": [{"id": "b"}, {"id": "a"}]}, "/v1/models"),
        ("openai-compatible", {"data": [{"id": "b"}, {"id": "a"}]}, "/models"),
        ("ollama", {"models": [{"name": "b"}, {"name": "a"}]}, "/api/tags"),
    ],
)
def test_listing_a_providers_models(kind: str, answer: dict, url: str) -> None:
    def handler(request: httpx2.Request) -> httpx2.Response:
        assert request.url.path == url
        return httpx2.Response(200, json=answer)

    transport = httpx2.MockTransport(handler)
    values = {"base_url": "http://provider", "api_key": "k"}
    assert asyncio.run(providers.list_models(kind, values, transport)) == ["a", "b"]


def test_provider_that_is_down(admin: TestClient) -> None:
    provider = admin.post("/api/ai/providers", json=OLLAMA).json()["id"]
    assert admin.post(f"/api/ai/providers/{provider}/test").status_code == 502
    [listed] = admin.get("/api/ai/models").json()
    assert listed["models"] == [] and listed["error"]


def set_ai(admin: TestClient, **values: object) -> None:
    assert admin.put("/api/settings/ai", json=values).status_code == 200


def test_spend_limit(
    admin: TestClient, script: Script, monkeypatch: pytest.MonkeyPatch
) -> None:
    def price(response: ModelResponse, **kwargs: object) -> None:
        response.usage.cost = Decimal("0.6")

    monkeypatch.setattr("pydantic_ai._agent_graph.fill_response_cost", price)
    monkeypatch.setattr(
        "pydantic_ai._agent_graph.best_effort_price",
        lambda *a, **k: SimpleNamespace(total_price=Decimal("0.6")),
    )
    chat = new_chat(admin)
    set_ai(admin, spend_limit_usd=1.0)
    script.steps = ["one", "two"]
    send(admin, chat, "first")
    seen = send(admin, chat, "second")  # takes it to $1.20
    assert any(name == "error" and "cost_limit" in data for name, data in seen)
    res = say(admin, f"/api/ai/conversations/{chat}/messages", json={"text": "third"})
    assert res.status_code == 422 and "spend limit" in res.json()["detail"]


@pytest.mark.parametrize("verdict", ["SAFE", "ASK"])
def test_review_approves_only_what_it_calls_safe(
    admin: TestClient, script: Script, verdict: str
) -> None:
    chat = new_chat(admin)
    ref = {"provider_id": admin.get("/api/ai/providers").json()[0]["id"], "model": "review"}
    set_ai(admin, review_model=ref, review_tool_calls=True)
    script.side_answer = verdict
    script.steps = [("set_update_notice", {"enabled": True}), "Done."]
    send(admin, chat, "Turn on the notice")
    assert update_notice(admin) is (verdict == "SAFE")
    status = "done" if verdict == "SAFE" else "pending"
    assert parts(admin, chat)[1] == ("assistant", "tool", "set_update_notice", status)


def shell_chat(admin: TestClient, programs: list[str]) -> str:
    chat = new_chat(admin)
    ref = {"provider_id": admin.get("/api/ai/providers").json()[0]["id"], "model": "review"}
    set_ai(
        admin,
        shell_enabled=True,
        shell_commands=programs,
        review_model=ref,
        review_tool_calls=True,
    )
    return chat


def test_shell_runs_only_allowed_programs_once_approved(
    admin: TestClient, script: Script
) -> None:
    chat = shell_chat(admin, ["echo"])
    script.side_answer = "SAFE"  # the reviewer is never trusted with programs
    script.steps = [("run_program", {"argv": ["echo", "a;", "$HOME"]}), "Ran."]
    send(admin, chat, "Echo something")
    assert parts(admin, chat)[1][3] == "pending"
    seen = events(decide(admin, chat, {"call-1": True}))
    result = next(data["result"] for name, data in seen if name == "tool_result")
    assert result == "Exit code 0\na; $HOME\n"  # no shell interpreted it

    script.steps = [("run_program", {"argv": ["cat", "/etc/hosts"]}), "No."]
    send(admin, chat, "Read a file")
    seen = events(decide(admin, chat, {"call-3": True}))
    assert "isn't allowed" in next(d["result"] for n, d in seen if n == "tool_result")


def test_shell_is_not_offered_until_turned_on(admin: TestClient, script: Script) -> None:
    chat = new_chat(admin)
    script.steps = ["ok"]
    send(admin, chat, "Hi")
    assert "run_program" not in script.tools
    assert admin.put("/api/settings/ai", json={"shell_commands": ["rm -rf"]}).status_code == 422


def test_an_interface_is_drawn_block_by_block(admin: TestClient, script: Script) -> None:
    chat = new_chat(admin)
    args = [
        '{"blocks": [{"type": "text", "text": "One"}',
        ', {"type": "text", "text": "Tw',
        'o"}',
        ', {"type": "stats"}',  # nothing to draw: not shown, and sent back
        "]}",
    ]
    script.steps = [("show_ui", args), ("show_ui", {"blocks": []}), "Sorry"]
    sent = send(admin, chat, "Show me")
    drawn = [
        [b["text"] for b in json.loads(data["args"])["blocks"]]
        for name, data in sent
        if name == "tool" and data.get("status") == "streaming"
    ]
    assert drawn == [["One"], ["One", "Two"]]


def test_a_reply_that_stops_for_approval_says_so(admin: TestClient, script: Script) -> None:
    chat = new_chat(admin)
    script.steps = [("set_update_notice", {"enabled": True}), "Done."]
    send(admin, chat, "Turn on the notice")
    events(decide(admin, chat, {"call-1": True}))
    assert [n.kind for n in admin.app.state.turns.news] == ["waiting", "replied"]
