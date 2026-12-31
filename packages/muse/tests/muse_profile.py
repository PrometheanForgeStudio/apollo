"""A creative app with no game engine, for `muse` in `test_engine_alone`."""

from hephaestus.profile import Profile

PROFILE = Profile(categories=("prop", "environment", "character", "sprite", "texture", "ui", "audio", "music", "tileset", "vfx", "other"), engines=(), choices={}, files_read=lambda stage: iter(()),
                  provider_packages=("muse.providers", "muse.models"),
                  component_packages=("muse.components", "muse.models"),
                  node_catalogs=("muse.workflow.catalog",))
