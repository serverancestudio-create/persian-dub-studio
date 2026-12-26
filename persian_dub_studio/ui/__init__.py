"""Qt user interface package."""

from __future__ import annotations

__all__ = ["run_app"]


def run_app() -> int:
    from persian_dub_studio.ui.app import run_app as _run_app

    return _run_app()
