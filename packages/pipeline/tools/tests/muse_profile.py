"""A creative app with no game engine, for `muse` in `test_engine_alone`."""

from tools.core.profile import Profile

PROFILE = Profile(categories=("clip",), engines=(), choices={}, files_read=lambda stage: iter(()),
                  node_catalogs=("tools.core.workflow.catalog",))
