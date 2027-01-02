"""What the assistant, and agents over MCP, can do with the studio.

Tools that only read are also offered over MCP, so Claude Code, omp and other agents see the
library, plans and runs. Tools that change something ask an admin in the chat first.
"""

from copy import copy

from pydantic_ai import Tool

from muse_studio.agent_context import PROPOSES
from muse_studio.agent_ui import UI_TOOLS
from muse_studio.page_tools import PAGE_TOOLS
from prometheus.studio.game_tools import GAME_TOOLS
from prometheus.studio.tools.about import list_team, read_role, studio_project
from prometheus.studio.tools.library import (
    create_asset,
    create_batch,
    duplicate_model,
    export_model,
    get_batch,
    import_project_model,
    list_assets,
    list_project_models,
    log_asset,
    make_variations,
    publish_asset,
    read_asset_log,
    show_asset,
    update_asset,
)
from prometheus.studio.tools.making import (
    add_finishes,
    only_when_needed,
    open_blender,
    project_photo,
    run_build_script,
)
from prometheus.studio.tools.pipelines import (
    list_commands,
    list_pipelines,
    list_providers,
    list_runs,
    plan_pipeline,
    propose_run,
    read_run_log,
    read_script_log,
    run_command,
    run_pipeline,
)
from prometheus.studio.tools.review import (
    add_note,
    check_model,
    inspect_model,
    inspect_project_model,
    list_notes,
    reply_to_note,
    view_model,
    view_note,
    view_reference,
)
from prometheus.studio.tools.skills import list_skills, read_skill, skills_root
from prometheus.studio.tools.sources import (
    get_market_model,
    get_polyhaven,
    search_market,
    search_polyhaven,
)
from prometheus.studio.tools.workflows import (
    create_action,
    edit_workflow,
    list_workflows,
    read_workflow,
    run_workflow,
    save_workflow,
    workflow_node_types,
)

__all__ = ["TOOLS", "skills_root"]

ALWAYS_LOADED = frozenset(
    {
        "studio_project",
        "list_skills",
        "read_skill",
        "game_overview",
        "read_design",
        "game_log",
        "game_picture",
        "list_assets",
        "show_asset",
        "show_ui",
        "list_workflows",
        "read_workflow",
        "edit_workflow",
    }
)
"""The tools an agent has from the start: what every team role has, the assets and show_ui. It
searches for the others when a task needs them, so their schemas aren't loaded until then."""

_EVERY_TOOL = (
    Tool(studio_project),
    Tool(list_team),
    Tool(read_role),
    Tool(list_skills),
    Tool(read_skill),
    Tool(list_assets),
    Tool(show_asset),
    Tool(list_workflows),
    Tool(read_workflow),
    Tool(workflow_node_types),
    Tool(edit_workflow, requires_approval=True),
    Tool(save_workflow, requires_approval=True),
    Tool(run_workflow, requires_approval=True),
    Tool(create_action, requires_approval=True),
    Tool(list_pipelines),
    Tool(plan_pipeline),
    Tool(list_providers),
    Tool(list_commands),
    Tool(list_runs),
    Tool(read_run_log),
    Tool(read_script_log),
    Tool(list_notes),
    Tool(view_model),
    Tool(view_reference),
    Tool(view_note),
    Tool(check_model),
    Tool(inspect_model),
    Tool(read_asset_log),
    Tool(list_project_models),
    Tool(get_batch),
    Tool(inspect_project_model),
    Tool(search_polyhaven),
    # A download: not `proposes`, so only the chat's Approve card can start it.
    Tool(get_polyhaven, requires_approval=True),
    Tool(search_market),
    # No Approve card (ADR 0011). It runs code, so only who may propose gets it.
    Tool(run_build_script, metadata={"proposes": True, "changes": True}),
    Tool(open_blender, requires_approval=True, metadata=PROPOSES, prepare=only_when_needed),
    *(
        Tool(f, requires_approval=True, metadata=PROPOSES)
        for f in (
            create_asset,
            get_market_model,
            add_note,
            reply_to_note,
            add_finishes,
            duplicate_model,
            import_project_model,
            export_model,
            project_photo,
            propose_run,
            log_asset,
            update_asset,
            make_variations,
            create_batch,
        )
    ),
    *GAME_TOOLS,
    *PAGE_TOOLS,
    *UI_TOOLS,
    Tool(run_pipeline, requires_approval=True),
    Tool(publish_asset, requires_approval=True),
    Tool(run_command, requires_approval=True),
)



def _on_demand(tool: Tool) -> Tool:
    if tool.name in ALWAYS_LOADED:
        return tool
    deferred = copy(tool)
    deferred.defer_loading = True
    return deferred


TOOLS = tuple(_on_demand(t) for t in _EVERY_TOOL)
