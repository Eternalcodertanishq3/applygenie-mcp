"""Bundled self-contained MCP App HTML loaders (SEP-1865)."""

from __future__ import annotations

import os
from pathlib import Path

_UI_DIR = Path(__file__).resolve().parent


def load_ui_html(filename: str) -> str:
    """Load an MCP App HTML bundle from APPLYGENIE_UI_DIR or the package ui/ folder."""
    override_dir = os.getenv("APPLYGENIE_UI_DIR")
    if override_dir:
        override_path = Path(override_dir) / filename
        if override_path.exists():
            return override_path.read_text(encoding="utf-8")
    target = _UI_DIR / filename
    if not target.exists():
        raise FileNotFoundError(f"MCP App bundle not found: {target}")
    return target.read_text(encoding="utf-8")
