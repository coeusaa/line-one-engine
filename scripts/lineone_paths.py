#!/usr/bin/env python3
"""Canonical filesystem and database path constants for Line One Hebrew Bible."""

from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = ROOT / "data"
OVERLAY_PATH = DATA_DIR / "genesis_1_2_overlay.json"
WEB_SRC = ROOT / "web"
SITE = ROOT / "site"
DATA_OUT = SITE / "genesis_1_2.json"
GENERATED_DATA_OUT = SITE / "genesis_1_2.generated.json"
DEFAULT_DSN = "dbname=lineone"
MORPH_ZIP = Path(
)
