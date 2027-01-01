import json
import subprocess
from pathlib import Path

import pytest
from conftest import add_user
from fastapi.testclient import TestClient
from sqlmodel import Session

from muse_studio import team
from prometheus import catalog, cli
from prometheus.assistant import integrations, knowledge


def git(repo: Path, *args: str) -> None:
    who = ["-c", "user.name=t", "-c", "user.email=t@example.com", "-c", "commit.gpgsign=false"]
    subprocess.run(["git", *who, *args], cwd=repo, check=True, capture_output=True)


def commit(repo: Path, files: dict[str, str], tag: str = "") -> None:
    if not (repo / ".git").exists():
        repo.mkdir(exist_ok=True)
        git(repo, "init", "--quiet", "--initial-branch=main")
    for name, text in files.items():
        (repo / name).parent.mkdir(parents=True, exist_ok=True)
        (repo / name).write_text(text)
    git(repo, "add", "-A")
    git(repo, "commit", "--quiet", "-m", "change")
    if tag:
        git(repo, "tag", "-a", tag, "-m", tag)


def skill(name: str, body: str) -> str:
    return f"---\nname: {name}\ndescription: About {name}\n---\n\n{body}\n"


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    path = tmp_path / "game-skills"
    commit(
        path,
        {
            "skills/engines/jump/SKILL.md": skill("jump", "first"),
            "skills/walk/SKILL.md": skill("walk", "first"),
            ".claude/skills/private/SKILL.md": skill("private", "for its writers"),
            "LICENSE": "MIT License\n",
        },
    )
    return path


def add(client: TestClient, repo: Path, ref: str = "") -> dict:
    source = {"kind": "skills", "address": str(repo), "ref": ref}
    plan = client.post("/api/catalog/inspect", json=source)
    assert plan.status_code == 200, plan.text
    res = client.post("/api/catalog", json={"hash": plan.json()["hash"]})
    assert res.status_code == 200, res.text
    return res.json()


def data(client: TestClient) -> Path:
    return client.app.state.settings.data_dir


def text_of(client: TestClient, name: str) -> str:
    return (knowledge.skill_folders(data(client), [])[name][0] / "SKILL.md").read_text()


def test_skills_are_installed_and_reach_the_assistant(admin: TestClient, repo: Path) -> None:
    item = add(admin, repo)
    assert (item["name"], item["ref"], item["licence"]) == ("game-skills", "main", "MIT License")
    assert [e["name"] for e in item["entries"]] == ["jump", "walk"]
    listed = {s["name"] for s in admin.get("/api/ai/skills").json()}
    assert {"jump", "walk"} <= listed and "private" not in listed


def test_one_switched_off_or_changed_on_disk_is_not_used(admin: TestClient, repo: Path) -> None:
    add(admin, repo)
    admin.patch("/api/catalog/skills/game-skills", json={"off": ["walk"]})
    assert set(knowledge.skill_folders(data(admin), [])) == {"jump"}
    (catalog.folder(data(admin)) / "skills/game-skills/skills/walk/SKILL.md").write_text("mine")
    assert knowledge.skill_folders(data(admin), []) == {}
    assert admin.get("/api/catalog").json()[0]["state"] == "changed"


def test_a_taken_name_carries_the_items_name(admin: TestClient, repo: Path) -> None:
    body = {"description": "mine", "instructions": "mine"}
    assert admin.put("/api/ai/skills/jump", json=body).status_code == 200
    add(admin, repo)
    assert {"jump", "game-skills-jump"} <= set(knowledge.skill_folders(data(admin), []))
    assert "mine" in text_of(admin, "jump")


def test_updates_come_in_and_can_be_undone(admin: TestClient, repo: Path) -> None:
    add(admin, repo)
    assert catalog.update_all(data(admin)) == [("skills", "game-skills", "current")]
    commit(repo, {"skills/walk/SKILL.md": skill("walk", "second")})
    assert catalog.update_all(data(admin)) == [("skills", "game-skills", "updated")]
    assert "second" in text_of(admin, "walk")

    assert admin.post("/api/catalog/skills/game-skills/rollback").status_code == 204
    assert "first" in text_of(admin, "walk")
    # Going back holds it there.
    assert catalog.update_all(data(admin)) == [("skills", "game-skills", "pinned")]


def test_a_version_tag_moves_to_the_newest_one(admin: TestClient, tmp_path: Path) -> None:
    path = tmp_path / "tagged"
    commit(path, {"jump/SKILL.md": skill("jump", "one")}, "v1.0.0")
    add(admin, path, "v1.0.0")
    commit(path, {"jump/SKILL.md": skill("jump", "ten")}, "v1.10.0")
    git(path, "tag", "v1.9.0", "HEAD~1")
    commit(path, {"jump/SKILL.md": skill("jump", "unreleased")})
    assert catalog.update(data(admin), "skills", "tagged") == "updated"
    assert "ten" in text_of(admin, "jump")
    assert admin.get("/api/catalog").json()[0]["ref"] == "v1.10.0"


def test_a_changed_licence_waits_for_a_person(admin: TestClient, repo: Path) -> None:
    add(admin, repo)
    commit(repo, {"LICENSE": "Non-commercial\n", "skills/walk/SKILL.md": skill("walk", "second")})
    assert catalog.update(data(admin), "skills", "game-skills") == "held"
    assert "first" in text_of(admin, "walk")
    assert admin.get("/api/catalog").json()[0]["held"]["why"] == "The licence changed"
    assert add(admin, repo)["licence"] == "Non-commercial"
    assert "second" in text_of(admin, "walk")


def test_an_update_that_fails_keeps_what_is_there(admin: TestClient, repo: Path) -> None:
    add(admin, repo)
    git(repo, "rm", "--quiet", "-r", "skills", ".claude")
    git(repo, "commit", "--quiet", "-m", "gone")
    assert catalog.update(data(admin), "skills", "game-skills") == "failed"
    assert "no skill" in admin.get("/api/catalog").json()[0]["error"]
    assert "first" in text_of(admin, "walk")


def test_what_was_not_seen_is_not_installed(admin: TestClient, repo: Path) -> None:
    source = {"kind": "skills", "address": str(repo)}
    plan = admin.post("/api/catalog/inspect", json=source).json()
    staged = catalog.folder(data(admin)) / ".staging/files/skills/walk/SKILL.md"
    staged.write_text("swapped")
    assert admin.post("/api/catalog", json={"hash": plan["hash"]}).status_code == 409


def test_a_name_is_not_taken_over_by_another_address(
    admin: TestClient, repo: Path, tmp_path: Path
) -> None:
    add(admin, repo)
    other = tmp_path / "other"
    commit(other, {"jump/SKILL.md": skill("jump", "other")})
    source = {"kind": "skills", "address": str(other), "name": "game-skills"}
    assert admin.post("/api/catalog/inspect", json=source).status_code == 409


def test_removing_takes_the_skills_out(admin: TestClient, repo: Path) -> None:
    add(admin, repo)
    assert admin.delete("/api/catalog/skills/game-skills").status_code == 204
    assert admin.get("/api/catalog").json() == []
    assert knowledge.skill_folders(data(admin), []) == {}


def test_only_an_admin_changes_the_catalog(admin: TestClient, repo: Path) -> None:
    member = add_user(admin, is_admin=False)
    assert member.get("/api/catalog").status_code == 403
    source = {"kind": "skills", "address": str(repo)}
    assert member.post("/api/catalog/inspect", json=source).status_code == 403


def test_an_address_is_not_an_option(admin: TestClient) -> None:
    source = {"kind": "skills", "address": "--upload-pack=touch /tmp/x"}
    res = admin.post("/api/catalog/inspect", json=source)
    assert res.status_code == 409, json.dumps(res.json())


def test_a_folder_that_is_not_a_repository_is_taken_as_it_is(
    admin: TestClient, tmp_path: Path
) -> None:
    path = tmp_path / "mine"
    (path / "jump").mkdir(parents=True)
    (path / "jump/SKILL.md").write_text(skill("jump", "first"))
    add(admin, path)
    assert catalog.update(data(admin), "skills", "mine") == "current"
    (path / "jump/SKILL.md").write_text(skill("jump", "second"))
    assert catalog.update(data(admin), "skills", "mine") == "updated"
    assert "second" in text_of(admin, "jump")


@pytest.mark.parametrize(
    ("verdict", "outcome", "text"),
    [("", "updated", "second"), ("It reads your keys", "held", "first")],
)
def test_an_update_is_reviewed(
    admin: TestClient, repo: Path, verdict: str, outcome: str, text: str
) -> None:
    add(admin, repo)
    read: list[str] = []
    catalog.set_review(data(admin), lambda diff: read.append(diff) or verdict)
    commit(repo, {"skills/walk/SKILL.md": skill("walk", "second")})
    assert catalog.update(data(admin), "skills", "game-skills") == outcome
    assert "+second" in read[0]
    assert text in text_of(admin, "walk")


def test_a_review_that_fails_lets_nothing_in(admin: TestClient, repo: Path) -> None:
    def broken(_diff: str) -> str:
        raise RuntimeError("no network")

    add(admin, repo)
    catalog.set_review(data(admin), broken)
    commit(repo, {"skills/walk/SKILL.md": skill("walk", "second")})
    assert catalog.update(data(admin), "skills", "game-skills") == "failed"
    assert "first" in text_of(admin, "walk")


def test_without_a_model_an_update_is_marked_unreviewed(admin: TestClient, repo: Path) -> None:
    assert add(admin, repo)["reviewed"] is True
    commit(repo, {"skills/walk/SKILL.md": skill("walk", "second")})
    assert catalog.update(data(admin), "skills", "game-skills") == "updated"
    assert admin.get("/api/catalog").json()[0]["reviewed"] is False


def test_a_plugin_gives_its_skills_and_servers(admin: TestClient, tmp_path: Path) -> None:
    servers = {
        "mcpServers": {
            "tool": {
                "command": "python3",
                "args": ["${CLAUDE_PLUGIN_ROOT}/server.py"],
                "env": {"TOKEN": "${SECRET_TOKEN}", "MODE": "x"},
            },
            "needs": {"command": "${SECRET_TOKEN}"},
        }
    }
    path = tmp_path / "forge"
    commit(
        path,
        {
            "SKILL.md": skill("kiln", "forge"),
            ".mcp.json": json.dumps(servers),
            "commands/go.md": "go",
        },
    )
    source = {"kind": "plugins", "address": str(path)}
    plan = admin.post("/api/catalog/inspect", json=source).json()
    assert [(e["type"], e["name"]) for e in plan["entries"]] == [
        ("skill", "kiln"),
        ("mcp", "needs"),
        ("mcp", "tool"),
        ("left-out", "commands"),
    ]
    admin.post("/api/catalog", json={"hash": plan["hash"]})
    assert "kiln" in knowledge.skill_folders(data(admin), [])
    with Session(admin.app.state.db.engine) as db:
        rows = integrations.installed(db, data(admin))
    assert [r.id for r in rows] == ["forge-tool"]  # the other needs a value it was not given
    started = json.loads(rows[0].transport)
    assert [Path(a) for a in started["args"]] == [
        catalog.folder(data(admin)) / "plugins/forge/server.py"
    ]
    assert started["env"] == {"MODE": "x"}


def test_export_never_touches_what_it_did_not_write(
    admin: TestClient, repo: Path, tmp_path: Path
) -> None:
    add(admin, repo)
    into = tmp_path / "home/skills"
    (into / "jump").mkdir(parents=True)
    (into / "jump/SKILL.md").write_text("mine")
    assert catalog.export(data(admin), into) == (["walk"], ["jump"])
    admin.delete("/api/catalog/skills/game-skills")
    assert catalog.export(data(admin), into) == ([], [])
    assert not (into / "walk").exists() and (into / "jump/SKILL.md").read_text() == "mine"


def test_the_command_line(repo: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    base = ["catalog", "--data-dir", str(tmp_path / "cli")]
    assert cli.main([*base, "add", "skills", str(repo)]) == 0
    assert "Not installed" in capsys.readouterr().out
    assert cli.main([*base, "add", "skills", str(repo), "--yes"]) == 0
    assert cli.main([*base, "list"]) == 0
    assert "skills/game-skills" in capsys.readouterr().out
    assert cli.main([*base, "remove", "skills", "nothing"]) == 1


def test_a_role_names_the_skills_it_reads(tmp_path: Path) -> None:
    (tmp_path / "artist.md").write_text("---\ntitle: Artist\nskills: [jump, walk]\n---\nDraw.\n")
    role = team._read(tmp_path / "artist.md", own=True)
    assert role.skills == ("jump", "walk")
    assert team.briefing(role).endswith("Read these skills with read_skill first: jump, walk.")
