"""Allow invoking lark-detox via `python3 -m lark_detox`."""

from .cli import main

if __name__ == "__main__":
    raise SystemExit(main())
