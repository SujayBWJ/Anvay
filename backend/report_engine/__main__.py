"""Entrypoint for `python -m report_engine`."""

from .cli import main

if __name__ == "__main__":
    raise SystemExit(main())
