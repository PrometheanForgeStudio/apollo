from prometheus.assistant import external


def test_opencode_gets_the_search_tool(tmp_path):
    target = tmp_path / ".opencode" / "plugins" / "app-tool-search.js"
    external.add_search_tool("opencode acp", tmp_path)
    assert target.read_text() == external.SEARCH_PLUGIN.read_text()

    target.write_text("old")
    external.add_search_tool("opencode acp", tmp_path)
    assert target.read_text() == external.SEARCH_PLUGIN.read_text()


def test_other_agents_get_no_file(tmp_path):
    external.add_search_tool("omp acp", tmp_path)
    assert not list(tmp_path.iterdir())
