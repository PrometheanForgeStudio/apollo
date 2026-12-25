"""Entry point for `python -m tools`."""

import sys

from tools.lib.cli import main

if __name__ == "__main__":
    sys.exit(main() or 0)