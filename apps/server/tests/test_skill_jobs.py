from pathlib import Path
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient
from pydantic_ai.models.test import TestModel

from prometheus.assistant import job_questions, skill_jobs
from prometheus.assistant.skills import skill_tools


def write(client: TestClient, name: str) -> None:
    body = {"description": f"About {name}", "instructions": "do it"}
    assert client.put(f"/api/ai/skills/{name}", json=body).status_code == 200


def tag(client: TestClient, name: str, *jobs: str) -> None:
    assert client.put(f"/api/ai/skill-jobs/{name}", json={"jobs": list(jobs)}).status_code == 204


def prefer(client: TestClient, job: str, skill: str) -> int:
    body = {"job": job, "skill": skill}
    return client.put("/api/ai/skill-jobs/preferred", json=body).status_code


def data(client: TestClient) -> Path:
    return client.app.state.settings.data_dir


def test_two_skills_for_one_job_and_the_chosen_one_wins(admin: TestClient) -> None:
    for name in ("paint", "bake", "rig"):
        write(admin, name)
    tag(admin, "paint", "Texturing")
    tag(admin, "bake", "texturing", "lighting")
    tag(admin, "rig", "rigging")
    said = admin.get("/api/ai/skill-jobs").json()
    assert said["jobs"] == [
        {"job": "texturing", "skills": ["bake", "paint"], "preferred": "", "scoped": {}}
    ]

    assert prefer(admin, "texturing", "rig") == 409
    assert prefer(admin, "texturing", "paint") == 204
    names = ["paint", "bake", "rig"]
    # It still lights, so it is still listed, with who to use for the rest.
    assert skill_jobs.passed_over(data(admin), names) == {"bake": {"texturing": "paint"}}
    assert skill_jobs.unlisted(data(admin), names) == set()
    tag(admin, "bake", "texturing")
    assert skill_jobs.unlisted(data(admin), names) == {"bake"}
    # With the chosen skill gone or off, the other is used again.
    assert skill_jobs.unlisted(data(admin), ["bake", "rig"]) == set()


def test_a_choice_goes_when_the_skill_stops_doing_the_job(admin: TestClient) -> None:
    write(admin, "paint")
    tag(admin, "paint", "texturing")
    assert prefer(admin, "texturing", "paint") == 204
    tag(admin, "paint", "lighting")
    assert skill_jobs.load(data(admin)).preferred == {}


def test_suggestions_need_a_model_and_are_not_saved(
    admin: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    write(admin, "paint")
    assert admin.post("/api/ai/skill-jobs/suggest").status_code == 409
    monkeypatch.setattr(job_questions, "suggest", lambda app, described: {"paint": ["texturing"]})
    assert admin.post("/api/ai/skill-jobs/suggest").json() == {"paint": ["texturing"]}
    assert skill_jobs.load(data(admin)).jobs == {}


def test_agents_are_not_shown_the_one_passed_over(admin: TestClient) -> None:
    for name in ("paint", "bake"):
        write(admin, name)
        tag(admin, name, "texturing")
    prefer(admin, "texturing", "paint")
    list_skills, read_skill, _run = (tool.function for tool in skill_tools([]))
    deps = SimpleNamespace(engine=admin.app.state.db.engine, data_dir=data(admin))
    ctx = SimpleNamespace(deps=deps)
    assert [s["name"] for s in list_skills(ctx)] == ["paint"]
    # A role or a workflow that names it still gets it.
    assert "do it" in read_skill(ctx, "bake")


def test_a_models_proposal_is_cleaned_and_kept_to_real_skills(
    admin: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    ollama = {"kind": "ollama", "name": "local", "values": {"base_url": "http://localhost:11434"}}
    provider = admin.post("/api/ai/providers", json=ollama).json()["id"]
    model = {"provider_id": provider, "model": "m"}
    assert admin.put("/api/settings/ai", json={"default_model": model}).status_code == 200
    said = [
        {"skill": "paint", "jobs": ["Texturing", "texturing", "Bake Maps!"]},
        {"skill": "made-up", "jobs": ["x"]},
    ]
    stand_in = TestModel(custom_output_args={"skills": said})
    monkeypatch.setattr("prometheus.api.chat.build_model", lambda *_: ("m", stand_in))
    write(admin, "paint")
    found = admin.post("/api/ai/skill-jobs/suggest")
    assert found.json() == {"paint": ["texturing", "bake-maps"]}, found.text


def test_a_project_can_choose_another(admin: TestClient) -> None:
    for name in ("paint", "bake"):
        write(admin, name)
        tag(admin, name, "texturing")
    skill_jobs.set_scopes(data(admin), lambda: {"cars": "Cars"}, lambda: "cars")
    try:
        assert prefer(admin, "texturing", "paint") == 204
        body = {"job": "texturing", "skill": "bake", "scope": "cars"}
        assert admin.put("/api/ai/skill-jobs/preferred", json=body).status_code == 204
        elsewhere = body | {"scope": "no"}
        assert admin.put("/api/ai/skill-jobs/preferred", json=elsewhere).status_code == 409
        said = admin.get("/api/ai/skill-jobs").json()
        assert said["scopes"] == {"cars": "Cars"}
        assert said["jobs"][0]["scoped"] == {"cars": "bake"}
        names = ["paint", "bake"]
        assert skill_jobs.unlisted(data(admin), names) == {"paint"}
        assert skill_jobs.unlisted(data(admin), names, "") == {"bake"}
        # Gone from the project's choice, the choice for all holds again.
        assert skill_jobs.unlisted(data(admin), ["paint"]) == set()
        admin.put("/api/ai/skill-jobs/preferred", json=body | {"skill": ""})
        assert skill_jobs.unlisted(data(admin), names) == {"bake"}
    finally:
        skill_jobs.set_scopes(data(admin), None)


def test_an_external_agent_answers_in_json(
    admin: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    write(admin, "paint")
    write(admin, "bake")
    tag(admin, "paint", "texturing")
    tag(admin, "bake", "texturing")
    asked: list[str] = []

    async def ask_once(command: str, model: str, prompt: str) -> str:
        asked.append(prompt)
        # A free model repeated what it was shown before answering, which has brackets too.
        shape = '{"found": ["an example"]}'
        answer = '{"found": ["paint saves over the file, bake keeps versions."]}'
        return f"{shape}\n```json\n{answer}\n```"

    monkeypatch.setattr("prometheus.assistant.external.ask_once", ask_once)
    agent = SimpleNamespace(command="omp acp", model="default")
    monkeypatch.setattr("prometheus.api.chat.build_agent", lambda *_: agent)
    body = {"kind": "ollama", "name": "x", "values": {"base_url": "http://localhost:11434"}}
    provider = admin.post("/api/ai/providers", json=body).json()["id"]
    admin.put("/api/settings/ai", json={"default_model": {"provider_id": provider, "model": "m"}})
    found = admin.post("/api/ai/skill-jobs/compare", json={"job": "texturing"})
    assert found.json() == ["paint saves over the file, bake keeps versions."], found.text
    assert "do it" in asked[0]
    assert admin.post("/api/ai/skill-jobs/compare", json={"job": "rigging"}).status_code == 409
