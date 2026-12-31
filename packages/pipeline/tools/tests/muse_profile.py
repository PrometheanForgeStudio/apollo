"""A creative app with no game engine, for `muse` in `test_engine_alone`."""

from hephaestus.profile import Profile

PROFILE = Profile(categories=("clip",), engines=(), choices={}, files_read=lambda stage: iter(()),
                  provider_packages=("muse.providers",),
                  node_catalogs=("muse.workflow.catalog",))
