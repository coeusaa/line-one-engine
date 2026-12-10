#!/usr/bin/env python3
"""JSON and Postgres JSONB serialization helpers for Line One Hebrew Bible."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import psycopg2.extras


def load_json_file(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def write_json_file(path: Path, data: Any, indent: int | None = None) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=indent), encoding="utf-8")


def format_json(data: Any, indent: int | None = 2) -> str:
    return json.dumps(data, ensure_ascii=False, indent=indent)


def pg_jsonb(value: Any) -> Any:
    return psycopg2.extras.Json(value)
