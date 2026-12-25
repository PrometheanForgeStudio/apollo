"""Allow `python -m prometheus`."""

from prometheus.cli import main

if __name__ == "__main__":
    raise SystemExit(main())
