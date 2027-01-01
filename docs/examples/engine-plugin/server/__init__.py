"""Writes down how each run ended."""

from prometheus.plugin_api import Event, ServerPlugin


def register(plugin: ServerPlugin) -> None:
    @plugin.on("run.*")
    def ended(event: Event) -> None:
        with (plugin.data_dir / "runs.log").open("a") as log:
            log.write(f"{event.name} {event.target}\n")
