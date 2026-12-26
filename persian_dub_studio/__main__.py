"""python -m persian_dub_studio — launches the desktop app (or forwards CLI args)."""

from __future__ import annotations

import sys


def main() -> int:
    if len(sys.argv) > 1:
        from persian_dub_studio.cli import main as cli_main

        return cli_main()
    from persian_dub_studio.ui.app import run_app

    return run_app()


if __name__ == "__main__":
    raise SystemExit(main())
