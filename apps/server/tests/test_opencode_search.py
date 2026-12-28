from prometheus.assistant import external
from prometheus.identity import APP


def test_opencode_gets_the_plugin(tmp_path):
    target = tmp_path / ".opencode" / "plugins" / "app-tool-search.js"
    external.add_opencode_plugin("opencode acp", tmp_path)
    written = target.read_text()
    # This app's server is named, so its tools stay out of Code Mode and `show_ui` draws.
    assert f'const APP = "{APP.slug}"' in written

    target.write_text("old")
    external.add_opencode_plugin("opencode2 acp", tmp_path)
    assert target.read_text() == written


def test_other_agents_get_no_file(tmp_path):
    external.add_opencode_plugin("omp acp", tmp_path)
    assert not list(tmp_path.iterdir())
