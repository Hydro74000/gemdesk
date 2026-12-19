"""PyInstaller entry point (avoids relative-import error on __main__.py)."""

from gemdesk.__main__ import main

if __name__ == "__main__":
    raise SystemExit(main())
