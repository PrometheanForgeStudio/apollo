"""Prometheus: self-hosted admin dashboard backend."""

import os

# The release workflow builds the image with the tag it is releasing. A run from source is no
# release: "dev" isn't a version number, so it is never told that an update is available.
__version__ = os.environ.get("APP_VERSION", "").removeprefix("v") or "dev"
