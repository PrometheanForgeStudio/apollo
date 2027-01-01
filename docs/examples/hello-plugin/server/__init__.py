"""The example's server part: a route that remembers how often it was asked, a tool that
lets the assistant tell, and a listener."""

from prometheus.plugin_api import Authed, Event, ServerPlugin


def register(plugin: ServerPlugin) -> None:
    def greetings() -> int:
        file = plugin.data_dir / "greetings"
        return int(file.read_text()) if file.exists() else 0

    @plugin.tool
    def hello_greetings() -> int:
        """How often the hello plugin has greeted someone."""
        return greetings()

    @plugin.on("user.*")
    def noted(event: Event) -> None:
        with (plugin.data_dir / "events.log").open("a") as log:
            log.write(f"{event.name} {event.target}\n")

    @plugin.router.post("/greet")  # POST /api/plugins/hello/greet
    def greet(user: Authed) -> dict:
        times = greetings() + 1
        (plugin.data_dir / "greetings").write_text(str(times))
        return {"name": user.user.username, "times": times}
