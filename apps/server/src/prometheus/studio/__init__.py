"""Apollo's studio: the asset pipeline behind the template's API.

The pipeline itself lives in packages/pipeline and runs as a separate process (`python -m
tools`), so what the web does is exactly what the command line does.
"""

from prometheus.studio import engine_host as engine_host
from prometheus.studio import studio_host as studio_host
