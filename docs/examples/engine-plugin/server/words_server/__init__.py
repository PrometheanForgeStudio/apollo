"""Writes down how each run ended, and tells the plugin's page."""

from prometheus.plugin_api import Event, ServerPlugin


def register(plugin: ServerPlugin) -> None:
    log = plugin.data_dir / "runs.log"

    @plugin.on("run.*")
    def ended(event: Event) -> None:
        with log.open("a", encoding="utf-8") as out:
            out.write(f"{event.name} {event.target}\n")

    @plugin.router.get("/runs")  # GET /api/plugins/words/runs
    def runs() -> list[str]:
        return log.read_text(encoding="utf-8").splitlines() if log.exists() else []
