import re

from prometheus.auth.deps import COOKIE_NAME
from prometheus.config import Settings
from prometheus.identity import APP


def test_app_json_is_usable() -> None:
    assert APP.name and APP.description
    assert re.fullmatch(r"[a-z][a-z0-9-]*", APP.slug)
    assert re.fullmatch(r"[\w.-]+/[\w.-]+", APP.repo)


def test_names_follow_the_slug() -> None:
    assert f"{APP.slug}_session" == COOKIE_NAME
    assert Settings.model_config["env_prefix"] == APP.env_prefix
    assert Settings.model_fields["database_file"].default == f"{APP.slug}.db"
    assert Settings.model_fields["data_dir"].default.name == APP.slug
