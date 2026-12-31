"""
Unified CLI for Apollo's asset pipelines.

Usage:
    python -m tools asset <command> [args]
    python -m tools audio <command> [args]
    python -m tools blender <command> [args]
    python -m tools validate <command> [args]
    python -m tools manifest <command> [args]
"""

import sys
from pathlib import Path

# Stage messages use symbols such as "▶". Windows gives a pipe or log file a legacy code page
# that can't encode them, which would end the run with UnicodeEncodeError.
for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, "reconfigure"):
        _stream.reconfigure(encoding="utf-8", errors="replace")

# Add tools to path for submodule imports
TOOLS_ROOT = Path(__file__).parent
sys.path.insert(0, str(TOOLS_ROOT))

from tools.core import profile
from tools.lib.cli import main

profile.use("tools.core.apollo_profile", name="apollo")

if __name__ == "__main__":
    main()