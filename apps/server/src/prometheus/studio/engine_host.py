"""What Apollo gives the engine's server package: its projects, keys and file names."""

from hephaestus_server.host import Host, configure
from muse_studio.projects import ProjectStore
from prometheus.studio import market_keys
from prometheus.studio.env import pipeline_settings
from prometheus.studio.names import HOME

configure(
    Host(
        settings=pipeline_settings,
        workspaces=ProjectStore,
        run_env=market_keys.env,
        home=HOME,
        workflow_schema="apollo.workflow/1",
        asset_schema_prefix="apollo.asset/",
    )
)
