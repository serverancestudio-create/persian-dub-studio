"""Locate ffmpeg/ffprobe: bundled next to the app, in ``bin/``, or on PATH."""

from __future__ import annotations

import os
import shutil
import sys
from pathlib import Path
from typing import Optional

from persian_dub_studio.utils.paths import app_root, is_frozen


def _exe(name: str) -> str:
    return f"{name}.exe" if sys.platform == "win32" else name


def _candidates(name: str):
    executable = _exe(name)
    yield app_root() / executable
    yield app_root() / "bin" / executable
    yield Path(sys.executable).resolve().parent / executable
    yield Path(sys.executable).resolve().parent / "bin" / executable
    if is_frozen():
        yield Path(getattr(sys, "_MEIPASS", app_root())) / executable
    yield Path.cwd() / executable
    yield Path.cwd() / "bin" / executable


def find_tool(name: str) -> Optional[str]:
    """Absolute path to ``ffmpeg``/``ffprobe`` or ``None`` when unavailable."""
    env = os.environ.get(f"PDS_{name.upper()}")
    if env and Path(env).is_file():
        return str(Path(env).resolve())
    for candidate in _candidates(name):
        try:
            if candidate.is_file() and os.access(candidate, os.X_OK):
                return str(candidate.resolve())
        except OSError:
            continue
    found = shutil.which(name)
    return str(Path(found).resolve()) if found else None


def find_ffmpeg() -> Optional[str]:
    return find_tool("ffmpeg")


def find_ffprobe() -> Optional[str]:
    return find_tool("ffprobe")


def require_ffmpeg() -> str:
    path = find_ffmpeg()
    if not path:
        raise RuntimeError(
            "ffmpeg was not found. Install ffmpeg (Linux: apt install ffmpeg, "
            "Windows: winget install Gyan.FFmpeg) or drop ffmpeg next to the app."
        )
    return path
