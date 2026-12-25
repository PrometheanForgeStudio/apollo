# ruff: noqa: F811  (the `script` fixture is imported)
import shutil
import subprocess
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from test_assistant import (  # noqa: F401
    Script,
    decide,
    events,
    new_chat,
    script,
    send,
    set_ai,
)

from prometheus import workspace


def docker_shares(folder: Path) -> bool:
    """Whether containers see this folder: some setups only share the home folder."""
    if not shutil.which("docker"):
        return False
    (folder / "probe").write_text("")
    argv = ["docker", "run", "--rm", "-v", f"{folder}:/w", "python:3.13-slim", "ls", "/w/probe"]
    return subprocess.run(argv, capture_output=True, timeout=200).returncode == 0


def result_of(stream: list[tuple[str, object]]) -> str:
    return next(data["result"] for name, data in stream if name == "tool_result")


def folder(admin: TestClient) -> Path:
    return workspace.root(admin.app.state.settings.data_dir)


def test_file_and_sandbox_tools_are_not_offered_until_turned_on(
    admin: TestClient, script: Script
) -> None:
    chat = new_chat(admin)
    script.steps = ["ok"]
    send(admin, chat, "Hi")
    assert not {"read_file", "write_file", "run_in_sandbox"} & set(script.tools)


def test_files_change_only_once_approved_and_only_in_the_workspace(
    admin: TestClient, script: Script
) -> None:
    chat = new_chat(admin)
    set_ai(admin, coding_enabled=True)
    script.steps = [("write_file", {"file": "src/a.txt", "content": "one"}), "Done."]
    send(admin, chat, "Write it")
    assert not (folder(admin) / "src").exists()
    assert result_of(events(decide(admin, chat, {"call-1": True}))) == "Written."
    assert (folder(admin) / "src/a.txt").read_text() == "one"

    # A link, such as the sandbox could make, doesn't lead out either.
    (folder(admin) / "out").symlink_to(admin.app.state.settings.data_dir)
    for target in ("../../secret.key", "/etc/hosts", "out/secret.key"):
        assert workspace.path(admin.app.state.settings.data_dir, target) is None, target
    script.steps = [("read_file", {"file": "out/secret.key"}), "No."]
    assert "outside the workspace" in result_of(send(admin, chat, "Read the key"))


def test_the_sandbox_runs_without_network_once_approved(
    admin: TestClient, script: Script
) -> None:
    if not docker_shares(folder(admin)):
        pytest.skip("needs a running Docker that can mount the test folder")
    chat = new_chat(admin)
    set_ai(admin, sandbox_enabled=True)
    command = "echo hi > made.txt; ls /sys/class/net"
    script.steps = [("run_in_sandbox", {"command": command}), "Ran."]
    send(admin, chat, "Run it")
    assert not (folder(admin) / "made.txt").exists()
    result = result_of(events(decide(admin, chat, {"call-1": True})))
    assert result.startswith("Exit code 0"), result
    assert "eth0" not in result
    assert (folder(admin) / "made.txt").read_text() == "hi\n"
