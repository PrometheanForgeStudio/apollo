import asyncio
import json
import os
import subprocess
import sys
import time
import zipfile
from dataclasses import replace
from pathlib import Path

import pytest
from conftest import ADMIN, add_user
from fastapi.testclient import TestClient
from pydantic_ai import Agent, FunctionToolset, RunContext
from pydantic_ai.models.test import TestModel
from pydantic_ai.usage import RunUsage

from prometheus import plugin_paths, plugins, restart
from prometheus.config import Settings
from prometheus.identity import APP
from prometheus.main import create_app
from prometheus.tooling import ToolContext


def git(repo: Path, *args: str) -> None:
    who = ["-c", "user.name=t", "-c", "user.email=t@example.com", "-c", "commit.gpgsign=false"]
    subprocess.run(["git", *who, *args], cwd=repo, check=True, capture_output=True)


def publish(repo: Path, tag: str, **manifest: object) -> None:
    repo.mkdir(exist_ok=True)
    if not (repo / ".git").exists():
        git(repo, "init", "--quiet")
    described = {"name": repo.name, "title": repo.name.title(), "version": "1.0.0", **manifest}
    (repo / "plugin.json").write_text(json.dumps(described))
    git(repo, "add", "-A")
    git(repo, "commit", "--quiet", "-m", tag)
    git(repo, "tag", tag)


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    path = tmp_path / "hello"
    publish(path, "v1")
    return path


def publish_web(repo: Path, tag: str = "v1", **web: object) -> None:
    (repo / "web").mkdir(parents=True, exist_ok=True)
    (repo / "web" / "index.js").write_text("// hello")
    publish(repo, tag, web={"script": "web/index.js", **web})


def inspect(client: TestClient, repo: Path, ref: str = "v1"):
    return client.post("/api/plugins/inspect", json={"address": str(repo), "ref": ref})


def add(client: TestClient, repo: Path, ref: str = "v1"):
    plan = inspect(client, repo, ref)
    assert plan.status_code == 200, plan.text
    return client.post("/api/plugins", json={"hash": plan.json()["hash"]})


def test_a_plugin_is_read_then_approved_and_removed(admin: TestClient, repo: Path) -> None:
    plan = inspect(admin, repo).json()
    assert (plan["name"], plan["version"], plan["files"]) == ("hello", "1.0.0", 1)
    assert (plan["installed_version"], plan["missing"]) == (None, [])
    assert admin.get("/api/plugins").json() == []  # looking installs nothing

    assert admin.post("/api/plugins", json={"hash": "0" * 64}).status_code == 409
    assert admin.post("/api/plugins", json={"hash": plan["hash"]}).status_code == 204
    [installed] = admin.get("/api/plugins").json()
    assert (installed["state"], installed["ref"], installed["commit"]) == (
        "approved",
        "v1",
        plan["commit"],
    )

    assert admin.delete("/api/plugins/hello").status_code == 204
    assert admin.get("/api/plugins").json() == []
    actions = [entry["action"] for entry in admin.get("/api/audit").json()]
    assert {"plugins.install", "plugins.remove"} <= set(actions)


def test_changed_files_are_off_until_approved_again(
    admin: TestClient, repo: Path, tmp_path: Path
) -> None:
    add(admin, repo)
    (tmp_path / "data" / "plugins" / "hello" / "extra.py").write_text("print('new')")
    [changed] = admin.get("/api/plugins").json()
    assert changed["state"] == "changed"
    url = "/api/plugins/hello/approve"
    assert admin.post(url, json={"hash": "0" * 64}).status_code == 409
    assert admin.post(url, json={"hash": changed["hash"]}).status_code == 204
    assert admin.get("/api/plugins").json()[0]["state"] == "approved"


def test_only_a_tag_or_a_commit_is_taken(admin: TestClient, repo: Path) -> None:
    branch = subprocess.run(
        ["git", "branch", "--show-current"], cwd=repo, capture_output=True, text=True
    ).stdout.strip()
    for ref in (branch, "v9", "-x"):
        assert inspect(admin, repo, ref).status_code == 409, ref
    address = {"address": "ext::sh -c id", "ref": "v1"}
    assert admin.post("/api/plugins/inspect", json=address).status_code == 409


def test_what_it_needs_comes_first(admin: TestClient, repo: Path, tmp_path: Path) -> None:
    game = tmp_path / "game"
    publish(game, "v1", requires=[{"name": "hello", "version": "1.1.0"}])
    assert inspect(admin, game).json()["missing"][0]["name"] == "hello"
    assert add(admin, game).status_code == 409
    add(admin, repo)
    assert add(admin, game).status_code == 409  # 1.0.0 is older than it asks for
    publish(repo, "v2", version="1.2.0")
    assert add(admin, repo, "v2").status_code == 204
    assert add(admin, game).status_code == 204
    refused = admin.delete("/api/plugins/hello")
    assert (refused.status_code, refused.json()["detail"]) == (409, "Game needs it")


def test_a_bad_manifest_says_why(admin: TestClient, tmp_path: Path) -> None:
    for name, extra, word in (("new", {"sdk": 2}, "SDK"), ("bad", {"version": "one"}, "version")):
        publish(tmp_path / name, "v1", **extra)
        answer = inspect(admin, tmp_path / name)
        assert answer.status_code == 409 and word in answer.json()["detail"]


def test_only_a_signed_in_admin(admin: TestClient, repo: Path) -> None:
    alice = add_user(admin, "alice")
    assert alice.get("/api/plugins").status_code == 403
    assert inspect(alice, repo).status_code == 403


def test_web_files_are_served_only_as_approved(admin: TestClient, tmp_path: Path) -> None:
    repo = tmp_path / "page"
    publish_web(repo, replaces=["/"])
    assert add(admin, repo).status_code == 204
    alice = add_user(admin, "alice")  # everyone signed in loads plugins
    [entry] = alice.get("/api/plugins/web").json()
    assert (entry["name"], entry["script"], entry["replaces"]) == ("page", "web/index.js", ["/"])
    served = alice.get("/api/plugins/page/files/web/index.js")
    assert (served.status_code, served.text) == (200, "// hello")
    assert served.headers["content-type"].startswith("text/javascript")
    assert alice.get("/api/plugins/page/files/web/%2e%2e/%2e%2e/page.json").status_code == 404
    alice.cookies.clear()
    assert alice.get("/api/plugins/page/files/web/index.js").status_code == 401

    (tmp_path / "data" / "plugins" / "page" / "web" / "index.js").write_text("// other")
    assert admin.get("/api/plugins/web").json() == []
    assert admin.get("/api/plugins/page/files/web/index.js").status_code == 404


def test_an_address_a_plugin_draws_is_not_missing(tmp_path: Path) -> None:
    web = tmp_path / "web-app"
    web.mkdir()
    (web / "index.html").write_text("home")
    (web / "404.html").write_text("not found")
    (web / "p" / "at").mkdir(parents=True)
    (web / "p" / "at" / "index.html").write_text("plugin's page")
    app = create_app(Settings(data_dir=tmp_path / "data", web_dir=web))
    repo = tmp_path / "page"
    publish_web(repo, replaces=["/runs/"])
    with TestClient(app) as client:
        res = client.post("/api/auth/setup", json=ADMIN)
        client.headers["X-CSRF-Token"] = res.json()["csrf_token"]
        assert client.get("/runs/").status_code == 404
        assert add(client, repo).status_code == 204
        for address in ("/runs/", "/runs"):
            answer = client.get(address)
            assert (answer.status_code, answer.text) == (200, "plugin's page"), address
        # What the app's router asks for ahead of a visit: nothing there, and no error.
        for asked in ("/runs/__next._tree.txt", "/runs/index.txt"):
            assert client.get(asked).status_code == 204, asked
        assert client.get("/runs/other.txt").status_code == 404
        assert client.get("/other/__next._tree.txt").status_code == 404
        assert client.get("/other/").status_code == 404
        assert client.get("/").text == "home"


def test_web_plugins_load_after_what_they_need(admin: TestClient, tmp_path: Path) -> None:
    base, extra = tmp_path / "zbase", tmp_path / "addon"
    publish_web(base)
    (extra / "web").mkdir(parents=True)
    (extra / "web" / "index.js").write_text("// addon")
    needs = [{"name": "zbase", "version": "1.0.0"}]
    publish(extra, "v1", web={"script": "web/index.js"}, requires=needs)
    add(admin, base)
    assert add(admin, extra).status_code == 204
    assert [e["name"] for e in admin.get("/api/plugins/web").json()] == ["zbase", "addon"]
    (tmp_path / "data" / "plugins" / "zbase" / "web" / "index.js").write_text("// other")
    assert admin.get("/api/plugins/web").json() == []  # and not without it


def test_a_web_part_must_be_of_the_plugin(admin: TestClient, tmp_path: Path) -> None:
    for name, web, word in (
        ("gone", {"script": "none.js"}, "web.script"),
        ("up", {"script": "../gone/plugin.json"}, "web.script"),
        ("css", {"script": "plugin.json", "style": "none.css"}, "web.style"),
        ("lock", {"script": "plugin.json", "replaces": ["/settings/plugins/"]}, "replaced"),
    ):
        publish(tmp_path / name, "v1", web=web)
        answer = inspect(admin, tmp_path / name)
        assert answer.status_code == 409 and word in answer.json()["detail"], answer.text


HELLO = """
from prometheus.plugin_api import AdminUser, ServerPlugin

from .words import GREETING


def register(plugin: ServerPlugin) -> None:
    @plugin.router.get("/greet")
    def greet() -> dict:
        return {"said": GREETING}

    @plugin.router.post("/count")
    def count() -> int:
        file = plugin.data_dir / "count"
        number = int(file.read_text()) + 1 if file.exists() else 1
        file.write_text(str(number))
        return number

    @plugin.router.get("/secret")
    def secret(_user: AdminUser) -> str:
        return "s"

    @plugin.router.get("/later")
    def later() -> str:
        from . import extra

        return extra.WORD
"""


def publish_server(repo: Path, code: str = HELLO, tag: str = "v1", greeting: str = "hi") -> None:
    (repo / "server").mkdir(parents=True, exist_ok=True)
    (repo / "server" / "__init__.py").write_text(code)
    (repo / "server" / "words.py").write_text(f"GREETING = {greeting!r}")
    (repo / "server" / "extra.py").write_text("WORD = 'approved'")
    publish(repo, tag, server={"package": "server"})


def test_server_routes_need_a_sign_in(admin: TestClient, tmp_path: Path) -> None:
    repo = tmp_path / "hello"
    publish_server(repo)
    assert admin.get("/api/plugins/hello/greet").status_code == 404
    assert add(admin, repo).status_code == 204
    assert admin.get("/api/plugins/hello/greet").json() == {"said": "hi"}
    assert admin.post("/api/plugins/hello/count").json() == 1
    assert admin.post("/api/plugins/hello/count").json() == 2
    assert (tmp_path / "data" / "plugin-data" / "hello" / "count").read_text() == "2"

    alice = add_user(admin, "alice")
    assert alice.get("/api/plugins/hello/greet").status_code == 200
    assert alice.get("/api/plugins/hello/secret").status_code == 403
    del alice.headers["X-CSRF-Token"]
    assert alice.post("/api/plugins/hello/count").status_code == 403
    alice.cookies.clear()
    for url in ("/api/plugins/hello/greet", "/api/plugins/none/greet"):
        assert alice.get(url).status_code == 401  # which plugins exist is not told

    assert admin.delete("/api/plugins/hello").status_code == 204
    assert admin.get("/api/plugins/hello/greet").status_code == 404


def test_a_new_version_takes_over(admin: TestClient, tmp_path: Path) -> None:
    repo = tmp_path / "hello"
    publish_server(repo)
    add(admin, repo)
    publish_server(repo, tag="v2", greeting="hello")
    assert add(admin, repo, "v2").status_code == 204
    assert admin.get("/api/plugins/hello/greet").json() == {"said": "hello"}


def test_only_approved_code_is_imported(admin: TestClient, tmp_path: Path) -> None:
    repo = tmp_path / "hello"
    publish_server(repo)
    add(admin, repo)
    changed = tmp_path / "data" / "plugins" / "hello" / "server" / "extra.py"
    changed.write_text("WORD = 'changed'")
    with pytest.raises(ImportError, match="changed since"):
        admin.get("/api/plugins/hello/later")  # imported only now, and no longer approved

    # Not loaded yet when the files change: not loaded at all.
    admin.app.state.plugin_host.drop("hello")
    assert admin.get("/api/plugins/hello/greet").status_code == 404


@pytest.mark.parametrize(
    ("code", "why"),
    [
        ("raise RuntimeError('broken')", "broken"),
        ("import not_installed_here", "not_installed_here"),
        ("def register(p):\n    p.router.get('/files/x')(lambda: 1)", "are kept"),
        ("import time\ntime.sleep(2)", "did not load within"),
    ],
)
def test_a_server_part_that_fails_says_why(
    admin: TestClient, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, code: str, why: str
) -> None:
    monkeypatch.setattr("prometheus.plugin_host.PATIENCE_SECONDS", 0.5)
    repo = tmp_path / "bad"
    publish_server(repo, code)
    assert add(admin, repo).status_code == 204  # installed, and the app carries on
    assert why in admin.get("/api/plugins").json()[0]["error"]
    assert admin.get("/api/plugins/bad/greet").status_code == 404


TOOLS = """
from prometheus.plugin_api import ServerPlugin


def register(plugin: ServerPlugin) -> None:
    @plugin.tool
    def hello_word() -> str:
        '''A word.'''
        return "hi"

    @plugin.tool(requires_approval=True)
    def hello_forget() -> None:
        '''Forget.'''

    @plugin.on("user.*")
    @plugin.on("job.*")
    def noted(event) -> None:
        with (plugin.data_dir / "events").open("a") as log:
            log.write(f"{event.name} {event.target}\\n")

    @plugin.on("*")
    def broken(event) -> None:
        raise RuntimeError("a listener that fails stops nothing")
"""


def tool_names(client: TestClient) -> set[str]:
    return {tool.name for tool in client.app.state.tools}


def heard(file: Path, line: str) -> bool:
    for _ in range(200):
        if file.exists() and line in file.read_text():
            return True
        time.sleep(0.01)
    return False


def test_a_plugin_gives_the_assistant_tools(admin: TestClient, tmp_path: Path) -> None:
    repo = tmp_path / "hello"
    publish_server(repo, TOOLS)
    before = tool_names(admin)
    assert add(admin, repo).status_code == 204
    assert tool_names(admin) - before == {"hello_word", "hello_forget"}
    assert admin.delete("/api/plugins/hello").status_code == 204
    assert tool_names(admin) == before


def test_a_plugin_may_not_take_a_tool_name(admin: TestClient, tmp_path: Path) -> None:
    repo = tmp_path / "bad"
    code = "def register(p):\n    @p.tool\n    def list_users() -> str:\n        return ''"
    publish_server(repo, code)
    assert add(admin, repo).status_code == 204
    assert "already a tool" in admin.get("/api/plugins").json()[0]["error"]


def test_a_plugin_hears_what_happens(admin: TestClient, tmp_path: Path) -> None:
    repo = tmp_path / "hello"
    publish_server(repo, TOOLS)
    add(admin, repo)
    events = tmp_path / "data" / "plugin-data" / "hello" / "events"
    add_user(admin, "alice")
    assert heard(events, "user.create alice\n")

    async def fails(_job) -> None:
        raise RuntimeError("no")

    async def run() -> None:
        admin.app.state.jobs.start("Copy files", fails)

    admin.portal.call(run)
    assert heard(events, "job.failed Copy files\n")
    assert "plugins.install" not in events.read_text()  # only what it asked for


def test_server_parts_load_when_the_app_starts(tmp_path: Path) -> None:
    repo = tmp_path / "hello"
    publish_server(repo, TOOLS)
    config = Settings(data_dir=tmp_path / "data")
    with TestClient(create_app(config)) as client:
        made = client.post("/api/auth/setup", json=ADMIN)
        client.headers["X-CSRF-Token"] = made.json()["csrf_token"]
        add(client, repo)
    again = create_app(config)
    with TestClient(again):
        assert "hello_word" in {tool.name for tool in again.state.tools}


def needs(name: str, version: str, address: Path | str = "", **more: str) -> dict:
    return {"name": name, "version": version, "address": str(address), **more}


def test_what_it_needs_is_fetched_and_approved_at_once(admin: TestClient, tmp_path: Path) -> None:
    base, middle, top = tmp_path / "base", tmp_path / "middle", tmp_path / "top"
    publish(base, "v1.0.0", licence="MIT", engine={"nodes": "nodes"})
    publish(middle, "v1.0.0", requires=[needs("base", "1.0.0", base)])
    publish(top, "v1", requires=[needs("middle", "1.0.0", middle), needs("base", "1.0.0", base)])
    plan = inspect(admin, top).json()
    assert [p["name"] for p in plan["also"]] == ["middle", "base"] and plan["missing"] == []
    assert (plan["also"][1]["licence"], plan["also"][1]["other"]) == ("MIT", ["engine"])
    assert admin.get("/api/plugins").json() == []
    assert admin.post("/api/plugins", json={"hash": plan["hash"]}).status_code == 204
    assert {p["name"]: p["state"] for p in admin.get("/api/plugins").json()} == {
        "base": "approved",
        "middle": "approved",
        "top": "approved",
    }


def test_the_newest_asked_for_is_taken_or_it_says_why(admin: TestClient, tmp_path: Path) -> None:
    base, middle, top = tmp_path / "base", tmp_path / "middle", tmp_path / "top"
    for tag in ("1.0.0", "1.1.0", "2.0.0"):
        publish(base, f"v{tag}", version=tag)
    publish(middle, "v1.0.0", requires=[needs("base", "1.1.0", base)])
    publish(top, "v1", requires=[needs("base", "1.0.0", base), needs("middle", "1.0.0", middle)])
    plan = inspect(admin, top).json()
    assert {p["name"]: p["version"] for p in plan["also"]} == {"base": "1.1.0", "middle": "1.0.0"}
    added = add(admin, top)
    assert added.status_code == 204, added.text

    publish(tmp_path / "newer", "v1", requires=[needs("base", "2.0.0", base)])
    refused = inspect(admin, tmp_path / "newer")
    assert refused.status_code == 409, refused.text


def wheel(folder: Path, name: str, code: str) -> None:
    """The least that installs: one module and what says what it is."""
    folder.mkdir(exist_ok=True)
    info = f"{name}-1.0.dist-info"
    with zipfile.ZipFile(folder / f"{name}-1.0-py3-none-any.whl", "w") as out:
        out.writestr(f"{name}.py", code)
        metadata = f"Metadata-Version: 2.1\nName: {name}\nVersion: 1.0\n"
        tags = "Wheel-Version: 1.0\nRoot-Is-Purelib: true\nTag: py3-none-any\n"
        out.writestr(f"{info}/METADATA", metadata)
        out.writestr(f"{info}/WHEEL", tags)
        out.writestr(f"{info}/RECORD", "")


NEEDY = """
def register(plugin):
    @plugin.router.get("/word")
    def word() -> str:
        import plugin_word

        return plugin_word.WORD
"""


def test_python_packages_come_with_the_plugin(
    admin: TestClient, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    index = tmp_path / "index"
    wheel(index, "plugin_word", "WORD = 'packaged'")
    for tool in ("UV", "PIP"):  # no network: only what is in this folder
        monkeypatch.setenv(f"{tool}_NO_INDEX", "1")
        monkeypatch.setenv(f"{tool}_FIND_LINKS", str(index))
    repo = tmp_path / "needy"
    publish_server(repo, NEEDY)
    manifest = json.loads((repo / "plugin.json").read_text())

    def ask(tag: str, requirement: str) -> None:
        manifest["python"] = {"requirements": [requirement]}
        (repo / "plugin.json").write_text(json.dumps(manifest))
        git(repo, "commit", "--quiet", "-am", tag)
        git(repo, "tag", tag)

    for bad in ("plugin_word", "--index-url=x==1", "plugin_word @ https://example.com/x.whl"):
        ask(f"bad{len(bad)}", bad)
        assert inspect(admin, repo, f"bad{len(bad)}").status_code == 409, bad

    ask("absent", "not_there==1.0")
    failed = add(admin, repo, "absent")
    assert failed.status_code == 409 and "did not install" in failed.json()["detail"]
    assert admin.get("/api/plugins").json() == []  # nothing of it was put in

    ask("v2", "plugin_word==1.0")
    assert add(admin, repo, "v2").status_code == 204
    assert admin.get("/api/plugins/needy/word").json() == "packaged"
    installed_to = tmp_path / "data" / "plugin-packages" / "needy"
    assert (installed_to / "plugin_word.py").is_file()
    assert admin.delete("/api/plugins/needy").status_code == 204
    assert not installed_to.exists()


GUARD = """
def register(plugin):
    @plugin.tool
    def hello_echo(word: str) -> str:
        return word

    @plugin.before_tool("hello_*")
    def guard(call):
        if call.args["word"] == "broken":
            raise RuntimeError("no")
        return "not that word" if call.args["word"] == "stop" else None

    @plugin.on("tool.*")
    def heard(event):
        with open(plugin.data_dir / "events", "a") as out:
            out.write(f"{event.name} {event.target}\\n")
"""


def test_a_plugin_watches_and_stops_tool_calls(admin: TestClient, tmp_path: Path) -> None:
    repo = tmp_path / "hello"
    publish_server(repo, GUARD)
    assert add(admin, repo).status_code == 204
    (echo,) = [tool for tool in admin.app.state.tools if tool.name == "hello_echo"]
    context = ToolContext(admin.app.state.db.engine, 1, "admin", tmp_path)

    def call(word: str) -> str:
        run = RunContext(deps=context, model=TestModel(), usage=RunUsage())
        return asyncio.run(echo.function_schema.call({"word": word}, run))

    assert call("fine") == "fine"
    assert call("stop") == "The call was stopped: not that word (plugin hello)"
    assert "could not check it" in call("broken")
    events = tmp_path / "data" / "plugin-data" / "hello" / "events"
    assert heard(events, "tool.stopped hello_echo\n")
    assert events.read_text().startswith("tool.call hello_echo\n")
    # The chat's own way to it: an agent running the tool.
    events.unlink()
    agent = Agent(TestModel(call_tools=["hello_echo"]), deps_type=ToolContext)
    agent.run_sync("go", deps=context, toolsets=[FunctionToolset([echo])])
    assert heard(events, "tool.call hello_echo\n")
    assert admin.delete("/api/plugins/hello").status_code == 204


PART = """
from fastapi import APIRouter

from prometheus.plugin_api import Feature, ServerPlugin

from engine_of_part import WORD

router = APIRouter(prefix="/part", tags=["part"])


@router.get("/word")
def word() -> str:
    return WORD


def register(plugin: ServerPlugin) -> None:
    plugin.feature = Feature(routers=(router,))
"""


def publish_part(repo: Path, tag: str = "v1", word: str = "one", **server: object) -> None:
    for package, code in (("part_of_app", PART), ("engine_of_part", f"WORD = {word!r}\n")):
        (repo / package).mkdir(parents=True, exist_ok=True)
        (repo / package / "__init__.py").write_text(code)
    server = {"package": "part_of_app", "imports": ["engine_of_part"], "startup": True, **server}
    publish(repo, tag, server=server)


def signed_in(client: TestClient) -> TestClient:
    res = client.post("/api/auth/setup", json=ADMIN)
    if res.status_code != 201:
        res = client.post("/api/auth/login", json=ADMIN)
    client.headers["X-CSRF-Token"] = res.json()["csrf_token"]
    return client


def test_a_plugin_can_be_a_part_of_the_app(tmp_path: Path) -> None:
    settings = Settings(data_dir=tmp_path / "data")
    repo = tmp_path / "part"
    publish_part(repo)
    with TestClient(create_app(settings)) as client:
        signed_in(client)
        assert add(client, repo).status_code == 204
        [installed] = client.get("/api/plugins").json()
        assert (installed["restart"], installed["error"]) == (True, None)
        assert client.get("/api/part/word").status_code == 404

    with TestClient(create_app(settings)) as client:
        signed_in(client)
        assert client.get("/api/plugins").json()[0]["restart"] is False
        assert client.get("/api/part/word").json() == "one"
        client.cookies.clear()
        assert client.get("/api/part/word").status_code == 401

        signed_in(client)
        publish_part(repo, "v2", word="two")
        assert add(client, repo, "v2").status_code == 204
        assert client.get("/api/plugins").json()[0]["restart"] is True
        assert client.get("/api/part/word").json() == "one"  # until it starts again
    assert "engine_of_part" not in sys.modules


def test_a_part_of_the_app_takes_no_name_that_is_taken(tmp_path: Path) -> None:
    settings = Settings(data_dir=tmp_path / "data")
    repo = tmp_path / "part"
    (repo / "json").mkdir(parents=True)
    (repo / "json" / "__init__.py").write_text("")
    publish_part(repo, imports=["json"])
    with TestClient(create_app(settings)) as client:
        add(signed_in(client), repo)
    with TestClient(create_app(settings)) as client:
        [installed] = signed_in(client).get("/api/plugins").json()
        assert "json" in installed["error"]


def test_what_the_app_ships_with_is_installed_once(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, repo: Path
) -> None:
    pinned = plugins.inspect(tmp_path / "elsewhere", str(repo), "v1").hash
    entry = {"address": str(repo), "ref": "v1", "hash": "0" * 64}
    monkeypatch.setattr("prometheus.main.APP", replace(APP, plugins=[entry]))
    settings = Settings(data_dir=tmp_path / "data")
    create_app(settings)
    assert plugins.installed(settings.data_dir) == []  # not the files it was made with
    entry["hash"] = pinned
    create_app(settings)
    assert [p.name for p in plugins.installed(settings.data_dir)] == ["hello"]
    plugins.remove(settings.data_dir, "hello")
    create_app(settings)
    assert plugins.installed(settings.data_dir) == []  # what someone removed stays removed


def test_a_plugin_being_written_is_run_from_its_folder(tmp_path: Path) -> None:
    folder = tmp_path / "part"
    publish_part(folder)
    settings = Settings(data_dir=tmp_path / "data", dev_plugins=str(folder))
    with TestClient(create_app(settings)) as client:
        assert signed_in(client).get("/api/part/word").json() == "one"
    (folder / "engine_of_part" / "__init__.py").write_text("WORD = 'edited'")
    with TestClient(create_app(settings)) as client:
        assert signed_in(client).get("/api/part/word").json() == "edited"


def test_another_process_can_import_what_a_part_of_the_app_brings(tmp_path: Path) -> None:
    folder = tmp_path / "part"
    publish_part(folder)
    data = tmp_path / "data"
    script = "from prometheus import plugin_paths; plugin_paths.add(); import engine_of_part as e"
    script += "; print(e.WORD)"

    def run(env: dict[str, str]) -> str:
        done = subprocess.run(
            [sys.executable, "-c", script],
            env={**env, f"{APP.env_prefix}DATA_DIR": str(data)},
            capture_output=True,
            text=True,
        )
        return done.stdout.strip()

    clean = {k: v for k, v in os.environ.items() if k != plugin_paths.ENV}
    with TestClient(create_app(Settings(data_dir=data, dev_plugins=str(folder)))) as client:
        assert run(dict(os.environ)) == "one"  # started by the app
        assert run(clean) == "one"  # by hand
        # Nothing written beside the plugin's files, which would have turned it off.
        assert signed_in(client).get("/api/plugins").json()[0]["state"] == "approved"
    assert plugin_paths.ENV not in os.environ
    (data / "plugins" / "part" / "engine_of_part" / "__init__.py").write_text("WORD = 'changed'")
    assert run(clean) == ""  # only files as they were approved


def test_an_admin_restarts_the_app(admin: TestClient) -> None:
    assert admin.post("/api/system/restart").status_code == 409  # nothing here to start again
    stopped = []
    restart.on_request(lambda: stopped.append(True))
    try:
        assert add_user(admin, "alice").post("/api/system/restart").status_code == 403
        assert admin.post("/api/system/restart").status_code == 202
        assert stopped == [True]
    finally:
        restart.on_request(None)


def test_a_missing_shipped_plugin_is_named(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    entry = {"address": str(tmp_path / "gone"), "ref": "v1", "hash": "0" * 64}
    monkeypatch.setattr("prometheus.main.APP", replace(APP, plugins=[entry]))

    def needs_it(ids: object) -> list:
        raise ModuleNotFoundError("No module named 'engine'")

    monkeypatch.setattr("prometheus.main.features.load", needs_it)
    with pytest.raises(RuntimeError, match="gone"):
        create_app(Settings(data_dir=tmp_path / "data"))
