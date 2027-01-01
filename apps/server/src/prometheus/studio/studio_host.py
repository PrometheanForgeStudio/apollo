"""What Apollo gives the production studio package."""

from pathlib import Path

from muse_studio.host import Host, configure
from prometheus.identity import APP
from prometheus.studio.branches import Branches, Tests
from prometheus.studio.names import HOME

EVERYONE = (
    "studio_project",
    "list_skills",
    "read_skill",
    "game_overview",
    "read_design",
    "game_log",
    "game_picture",
)
TOOL_GROUPS = {
    "design": ("write_design", "edit_design"),
    "plan": ("plan_task", "update_task"),
    "code": ("run_editor_script", "install_packages"),
    "play": ("start_game", "game_input", "game_watch", "stop_game"),
    "balance": ("simulate_game",),
    "export": ("export_game",),
    "assets": (
        "list_assets",
        "show_asset",
        "view_model",
        "view_reference",
        "check_model",
        "list_pipelines",
        "plan_pipeline",
        "list_providers",
        "list_commands",
        "run_command",
        "list_runs",
        "read_run_log",
        "read_script_log",
        "create_asset",
        "propose_run",
        "run_build_script",
        "open_blender",
        "search_polyhaven",
        "get_polyhaven",
    ),
}

configure(
    Host(
        name="Apollo",
        noun="game",
        home=HOME,
        project_schema="apollo.project/1",
        tasks_schema="apollo.tasks/1",
        env_prefix=APP.env_prefix,
        source_assets="~/apollo/source-assets",
        ignore_files=(".gdignore",),
        roles=Path(__file__).with_name("roles"),
        everyone_tools=EVERYONE,
        tool_groups=TOOL_GROUPS,
        categories=(
            "prop",
            "environment",
            "character",
            "sprite",
            "texture",
            "ui",
            "audio",
            "music",
            "vfx",
            "other",
        ),
        targets=("godot", "unreal", "unity", "generic"),
        repo_folders=("docs", "tools/manifests", "unreal/game/Saved/Screenshots"),
        work=Branches(),
        checks=Tests(),
    )
)
