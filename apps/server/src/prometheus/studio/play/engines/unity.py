"""Unity games. A Unity game is built into a player from Apollo's own copy of the project,
which holds the capture script."""

import shutil
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

from prometheus.studio.play.engines.base import (
    EXPORT_TIMEOUT,
    HOST,
    IMPORT_TIMEOUT,
    SCRIPT_TIMEOUT,
    TEST_TIMEOUT,
    Engine,
)
from prometheus.studio.play.model import PlayError, Run, Step

UNITY_RUN = Path(__file__).parents[2] / "unity_run.py"
_UNITY_HOST = {"Mac": "-buildOSXUniversalPlayer", "Win64": "-buildWindows64Player"}
_UNITY_PLAYER = {"Mac": "game.app", "Win64": "game.exe"}
"""How Unity builds for this machine with no build profile, and what it then makes."""


def _unity_profile(folder: Path, name: str) -> Path:
    return folder / "Assets" / "Settings" / "Build Profiles" / f"{name}.asset"


def _unity_file(profile: str) -> str:
    """What a Unity build profile's output is called: some platforms insist on an extension."""
    name = profile.lower()
    return "game.exe" if "windows" in name else "game.app" if "mac" in name else "game"


def _unity_results(run: Run) -> Path:
    return run.log.with_name("unity-tests.xml")


class Unity(Engine):
    id = "unity"
    missing = "Unity isn't installed on the server (or set APOLLO_UNITY)"
    script_suffix = "cs"
    strict = True

    @classmethod
    def claims(cls, folder: Path) -> bool:
        return (folder / "ProjectSettings" / "ProjectVersion.txt").is_file()

    def has_tests(self, folder: Path) -> bool:
        return (folder / "Assets" / "Tests").is_dir()

    def presets(self, folder: Path) -> list[dict]:
        profiles = sorted((folder / "Assets" / "Settings" / "Build Profiles").glob("*.asset"))
        if not profiles:
            file = _UNITY_PLAYER.get(HOST, "game")
            return [{"name": HOST, "platform": HOST, "file": file}]
        return [{"name": p.stem, "platform": "", "file": _unity_file(p.stem)} for p in profiles]

    def check_script(self, folder: Path) -> None:
        if (folder / "Assets" / "Editor" / "ApolloScript.cs").exists():
            raise PlayError("The game has its own Assets/Editor/ApolloScript.cs")

    def place_script(self, run: Run, work: Path) -> None:
        # Unity only compiles what is in the project: put there, and taken away after.
        editor = run.folder / "Assets" / "Editor"
        run.script = editor / "ApolloScript.cs"
        made = [run.script, run.script.with_name("ApolloScript.cs.meta")]
        if not editor.exists():
            made += [editor, editor.with_name("Editor.meta")]
        run.temporary = made
        editor.mkdir(parents=True, exist_ok=True)

    def steps(self, run: Run, folder: Path, data_dir: Path) -> list[Step]:
        def editor(project: Path) -> list[str]:
            return [self.program, "-batchmode", "-projectPath", str(project), "-logFile", "-"]

        host = _UNITY_HOST.get(HOST, "-buildLinux64Player")
        if run.kind == "script":
            method = ["-quit", "-executeMethod", "ApolloScript.Run"]
            return [([*editor(folder), *method], SCRIPT_TIMEOUT)]
        if run.kind == "tests":
            # Never with -quit: the editor would leave before the tests end.
            results = _unity_results(run)
            tests = [*editor(folder), "-runTests", "-testPlatform", "EditMode"]
            return [([*tests, "-testResults", str(results)], TEST_TIMEOUT)]
        if run.kind == "export":
            profile = _unity_profile(folder, run.preset)
            chosen = (
                ["-activeBuildProfile", str(profile.relative_to(folder)), "-build", str(run.output)]
                if profile.is_file()
                else [host, str(run.output)]
            )
            return [([*editor(folder), "-quit", *chosen], EXPORT_TIMEOUT)]
        work = data_dir / "studio" / "unity" / run.project
        project, built = work / "project", work / "player" / _UNITY_PLAYER.get(HOST, "game")
        shutil.rmtree(built.parent, ignore_errors=True)
        helper = [sys.executable, "-I", str(UNITY_RUN)]
        window = ["-screen-fullscreen", "0", "-screen-width", "1280", "-screen-height", "720"]
        return [
            ([*helper, "copy", str(folder), str(project)], IMPORT_TIMEOUT),
            ([*editor(project), "-quit", host, str(built)], EXPORT_TIMEOUT),
            ([*helper, "play", str(built), *window, "-logFile", "-"], None),
        ]

    def clean(self, run: Run) -> None:
        _unity_results(run).unlink(missing_ok=True)

    def test_failures(self, run: Run) -> str:
        """Which tests failed and why: Unity says it only in the results file."""
        """Which tests failed and why: Unity says it only in the results file."""
        try:
            found = ET.parse(_unity_results(run)).getroot()
        except (OSError, ET.ParseError):
            return ""
        lines = [
            f"ERROR: {case.get('fullname')}: "
            f"{(case.findtext('failure/message') or '').strip()[:1000]}"
            for case in found.iter("test-case")
            if case.get("result") == "Failed"
        ]
        total = f"Tests: {found.get('passed')} passed, {found.get('failed')} failed."
        return "\n".join(["", *lines[:50], total, ""])
