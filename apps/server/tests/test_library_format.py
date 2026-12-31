"""`hephaestus_server/library_format.py` says what the engine says."""

import json
import subprocess
import sys
from pathlib import Path

from hephaestus_server import library_format
from hephaestus_server.host import host

PIPELINE = Path(__file__).resolve().parents[3] / "packages" / "pipeline"


def test_matches_the_engine():
    script = (
        "import json, inspect\n"
        "from tools.core import assets\n"
        "from tools.core.providers.importer import MODELS\n"
        "source = inspect.getsource(assets)\n"
        "print(json.dumps([assets.ASSET_SCHEMA, list(MODELS), "
        "'\"asset.json\"' in source, '\"version.json\"' in source]))\n"
    )
    done = subprocess.run(
        [sys.executable, "-c", script], cwd=PIPELINE, capture_output=True, text=True, check=True
    )
    schema, models, asset_file, version_file = json.loads(done.stdout.splitlines()[-1])
    assert schema.startswith(host().asset_schema_prefix)
    assert tuple(models) == library_format.MODEL_FILES
    assert asset_file and version_file
    names = (library_format.ASSET_FILE, library_format.VERSION_FILE)
    assert names == ("asset.json", "version.json")
