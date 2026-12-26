"""Device / threading helpers usable in both GUI and CLI."""

from __future__ import annotations

import os
from typing import Optional


def cpu_count() -> int:
    try:
        return max(1, os.cpu_count() or 2)
    except Exception:
        return 2


def default_threads() -> int:
    """Leave headroom for the UI thread on low-core laptops."""
    c = cpu_count()
    if c <= 2:
        return 1
    if c <= 4:
        return 2
    return min(8, max(2, c // 2))


def resolve_threads(value: Optional[int]) -> int:
    try:
        n = int(value or 0)
    except Exception:
        n = 0
    return max(1, min(cpu_count(), n or default_threads()))
