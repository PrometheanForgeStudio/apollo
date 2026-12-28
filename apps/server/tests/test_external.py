"""Replies written by another agent over ACP (a real process, see fake_agent.py)."""

import json
import shlex
import sys
import threading
import time
from pathlib import Path

from conftest import say
from fastapi.testclient import TestClient
from test_assistant import Script, events, parts, read, script, send
from test_assistant import new_chat as new_chat_on_model

from prometheus.assistant import external
from prometheus.identity import APP

__all__ = ["script"]

AGENT = shlex.join([sys.executable, str(Path(__file__).with_name("fake_agent.py"))])


def use_agent(admin: TestClient, model: str = "default") -> str:
    body = {"kind": "acp", "name": "Fake", "values": {"command": AGENT}}
    res = admin.post("/api/ai/providers", json=body)
    assert res.status_code == 201, res.text
    ref = {"provider_id": res.json()["id"], "model": model}
    assert admin.put("/api/settings/ai", json={"default_model": ref}).status_code == 200
    return ref["provider_id"]


def new_chat(admin: TestClient) -> str:
    """A chat on the default model, which is the agent."""
    return admin.post("/api/ai/conversations", json={}).json()["id"]


def answer_when_asked(admin: TestClient, chat: str, approved: bool) -> threading.Thread:
    """The reply blocks the request until answered, so answer from the side."""

    def run() -> None:
        for _ in range(300):
            if asking := read(admin, chat)["asking"]:
                body = {"call_id": asking[0]["id"], "approved": approved}
                res = admin.post(f"/api/ai/conversations/{chat}/permissions", json=body)
                assert res.status_code == 204, res.text
                return
            time.sleep(0.1)

    thread = threading.Thread(target=run)
    thread.start()
    return thread


def test_its_models_are_listed(admin: TestClient) -> None:
    provider = use_agent(admin)
    assert admin.post(f"/api/ai/providers/{provider}/test").json() == {"models": 2}
    [listed] = admin.get("/api/ai/models").json()
    assert listed["agent"] and [m["id"] for m in listed["models"]] == ["default", "small"]


def test_it_answers_and_resumes_its_session(admin: TestClient) -> None:
    use_agent(admin, "small")
    chat = new_chat(admin)
    send(admin, chat, "Hi")
    assert parts(admin, chat)[-1] == ("assistant", "text", "fresh plain", None)
    send(admin, chat, "Again")
    assert parts(admin, chat)[-1] == ("assistant", "text", "fresh plain", None)


def test_its_tool_calls_may_take_as_long_as_the_reply(admin: TestClient) -> None:
    use_agent(admin)
    reply = events(
        say(admin, f"/api/ai/conversations/{new_chat(admin)}/messages", json={"text": "waits"})
    )
    assert "1800000 1800000" in str(reply)


def test_its_plan_and_a_running_commands_output_are_shown(admin: TestClient) -> None:
    use_agent(admin)
    chat = new_chat(admin)
    seen = events(say(admin, f"/api/ai/conversations/{chat}/messages", json={"text": "plan"}))
    step = {"id": "0", "content": "Look", "status": "in_progress"}
    assert ("plan", [step]) in seen
    assert ("tool_output", {"id": "r1", "result": "building"}) in seen
    assert read(admin, chat)["plan"] == [step]


def test_the_pictures_its_tools_return_are_kept(admin: TestClient) -> None:
    use_agent(admin)
    chat = new_chat(admin)
    seen = events(say(admin, f"/api/ai/conversations/{chat}/messages", json={"text": "look"}))
    done = next(data for name, data in seen if name == "tool_result")
    assert (done["result"], done["pictures"]) == ("crate v0001", ["data:image/png;base64,aGk="])
    part = read(admin, chat)["messages"][-1]["parts"][0]
    assert (part["result"], part["pictures"]) == (done["result"], done["pictures"])


def test_a_permission_waits_for_the_admin(admin: TestClient) -> None:
    use_agent(admin)
    for approved, said, status in ((True, "Wrote it.", "done"), (False, "Left it.", "denied")):
        chat = new_chat(admin)
        thread = answer_when_asked(admin, chat, approved)
        seen = events(say(admin, f"/api/ai/conversations/{chat}/messages", json={"text": "write"}))
        thread.join()
        assert [name for name, _ in seen if name.startswith("permission")] == [
            "permission",
            "permission_done",
        ]
        messages = read(admin, chat)["messages"]
        tool, text = messages[-1]["parts"]
        assert (tool["name"], tool["status"], text["text"]) == ("write", status, said)
        assert read(admin, chat)["asking"] == []


def test_a_chat_can_move_between_an_agent_and_a_model(admin: TestClient, script: Script) -> None:
    chat = new_chat_on_model(admin)
    script.steps = ["From the model."]
    send(admin, chat, "Hi")

    agent = use_agent(admin)
    ref = {"provider_id": agent, "model": "default"}
    events(say(admin, f"/api/ai/conversations/{chat}/messages", json={"text": "Hi", "model": ref}))
    # A new session gets what was said before as text.
    assert parts(admin, chat)[-1] == ("assistant", "text", "fresh with history", None)


def test_stopping_while_it_asks_keeps_the_call_as_not_run(admin: TestClient) -> None:
    use_agent(admin)
    chat = new_chat(admin)

    def stop() -> None:
        for _ in range(300):
            if read(admin, chat)["asking"]:
                assert admin.post(f"/api/ai/conversations/{chat}/stop").status_code == 202
                return
            time.sleep(0.1)

    thread = threading.Thread(target=stop)
    thread.start()
    send(admin, chat, "write")
    thread.join()
    [tool] = read(admin, chat)["messages"][-1]["parts"]
    assert tool["status"] == "error" and "Interrupted" in tool["result"]
    assert read(admin, chat)["asking"] == []


def test_the_apps_read_only_tools_need_no_approval(admin: TestClient) -> None:
    use_agent(admin)
    chat = new_chat(admin)
    seen = send(admin, chat, f"call mcp__{APP.slug}_list_users")
    assert not [name for name, _ in seen if name.startswith("permission")]
    assert parts(admin, chat)[-1] == ("assistant", "text", "Used it.", None)


def test_a_namesake_tool_still_asks(admin: TestClient) -> None:
    use_agent(admin)
    chat = new_chat(admin)
    thread = answer_when_asked(admin, chat, False)
    seen = send(admin, chat, f"call mcp__{APP.slug}_delete_series")
    thread.join()
    assert "permission" in [name for name, _ in seen]
    assert parts(admin, chat)[-1] == ("assistant", "text", "Left it.", None)


def test_the_command_must_exist(admin: TestClient) -> None:
    body = {"kind": "acp", "name": "Gone", "values": {"command": "no-such-agent acp"}}
    provider = admin.post("/api/ai/providers", json=body).json()["id"]
    res = admin.post(f"/api/ai/providers/{provider}/test")
    assert res.status_code == 502 and "isn't installed" in res.text
    body = {"kind": "acp", "name": "Empty", "values": {}}
    assert admin.post("/api/ai/providers", json=body).status_code == 422


def test_its_question_waits_for_the_answer(admin: TestClient) -> None:
    use_agent(admin)
    chat = new_chat(admin)
    answers = [
        {"header": "Colour", "custom": "Blue"},
        {"header": "Question 2", "selected": ["Lid"]},
        {"header": "Question 3", "custom": "4"},
    ]
    thread = reply_to_question(admin, chat, answers)
    send(admin, chat, "question")
    thread.join()
    said = parts(admin, chat)[-1][2]
    assert json.loads(said) == ["accept", {"q0__other": "Blue", "q1": ["lid"], "q2": 4}]


def test_its_question_can_be_skipped(admin: TestClient) -> None:
    use_agent(admin)
    chat = new_chat(admin)
    thread = reply_to_question(admin, chat, None)
    send(admin, chat, "question")
    thread.join()
    assert json.loads(parts(admin, chat)[-1][2]) == ["decline", None]


def test_the_card_takes_the_place_of_the_agents_question_call(admin: TestClient) -> None:
    use_agent(admin)
    chat = new_chat(admin)
    thread = reply_to_question(admin, chat, None)
    send(admin, chat, "tool question")
    thread.join()
    calls = [p[2] for p in parts(admin, chat) if p[1] == "tool"]
    assert calls == ["ask_user_question"]


def test_input_sent_after_a_call_is_announced_is_kept(admin: TestClient) -> None:
    use_agent(admin)
    chat = new_chat(admin)
    send(admin, chat, "late input")
    [call] = [p for p in read(admin, chat)["messages"][-1]["parts"] if p["type"] == "tool"]
    assert json.loads(call["args"]) == {"path": "a.txt"}


def reply_to_question(admin: TestClient, chat: str, answers: list | None) -> threading.Thread:
    def run() -> None:
        for _ in range(300):
            if asking := read(admin, chat)["asking"]:
                first, *_ = asking[0]["questions"]
                assert [o["label"] for o in first["options"]] == ["Red", "Green"]
                assert first["custom"] and not asking[0]["questions"][1]["custom"]
                body = {"call_id": asking[0]["id"], "answers": answers}
                res = admin.post(f"/api/ai/conversations/{chat}/permissions", json=body)
                assert res.status_code == 204, res.text
                return
            time.sleep(0.1)

    thread = threading.Thread(target=run)
    thread.start()
    return thread


def test_only_omp_is_told_to_give_the_model_every_tool() -> None:
    launched = external.own_settings(["/usr/bin/omp", "acp"])
    assert launched == ["/usr/bin/omp", "acp", f"--config={external.OMP_SETTINGS}"]
    assert external.OMP_SETTINGS.is_file()
    assert external.own_settings(["opencode", "acp"]) == ["opencode", "acp"]
