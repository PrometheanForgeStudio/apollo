"""An app with nothing of its own, for the engine in `test_engine_alone`."""

from hephaestus.profile import Profile

PROFILE = Profile(categories=(), engines=(), choices={}, files_read=lambda stage: iter(()))
