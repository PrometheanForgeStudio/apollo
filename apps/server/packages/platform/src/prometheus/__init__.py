"""Prometheus: self-hosted admin dashboard backend."""

import os
from pkgutil import extend_path

# Other packages, and the app itself, add modules here.
__path__ = extend_path(__path__, __name__)

# The release workflow builds the image with the tag it is releasing. A run from source is no
# release: "dev" isn't a version number, so it is never told that an update is available.
__version__ = os.environ.get("APP_VERSION", "").removeprefix("v") or "dev"
