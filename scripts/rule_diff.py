#!/usr/bin/env python3
"""Deterministic regression diff harness for Line One Hebrew-to-English rules (0% LLM)."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import genesis_engine
import scholarly_sources

SCOPES = {
    "Gen": ["Gen"],
    "Torah": ["Gen", "Exod", "Lev", "Num", "Deut"],
    "Tanakh": list(scholarly_sources.TANAKH_BOOKS.keys()),
}


def build_snapshot(scope: str) -> dict[str, str]:
    books = SCOPES.get(scope, [scope])
    snap: dict[str, str] = {}
    for bk in books:
        max_ch = int(scholarly_sources.TANAKH_BOOKS[bk]["chapters"])
        for ch in range(1, max_ch + 1):
            for v in genesis_engine.build_book_chapter(bk, ch, overlay=None, use_overlay=False):
                snap[v["id"]] = v["deterministic_amarline_marked"]
    return snap


def main() -> int:
    parser = argparse.ArgumentParser(description="Snapshot or diff deterministic Line One verse outputs.")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_snap = sub.add_parser("snapshot", help="Save a deterministic verse snapshot to JSON")
    p_snap.add_argument("--scope", default="Gen", help="Gen, Torah, Tanakh, or a single OSIS book code")
    p_snap.add_argument("--out", type=Path, required=True)

    p_diff = sub.add_parser("diff", help="Diff current engine output against a saved snapshot")
    p_diff.add_argument("--baseline", type=Path, required=True)
    p_diff.add_argument("--scope", default="Gen")
    p_diff.add_argument("--limit", type=int, default=40)

    args = parser.parse_args()
    if args.cmd == "snapshot":
        snap = build_snapshot(args.scope)
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(json.dumps(snap, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(f"Wrote {len(snap)} verses to {args.out}")
        return 0

    base = json.loads(args.baseline.read_text(encoding="utf-8"))
    cur = build_snapshot(args.scope)
    changed = []
    for vid, new_txt in cur.items():
        old_txt = base.get(vid)
        if old_txt is not None and old_txt != new_txt:
            changed.append((vid, old_txt, new_txt))
    print(f"Scope={args.scope} | compared={len(cur)} | changed={len(changed)}")
    for vid, old_t, new_t in changed[: args.limit]:
        print(f"\n  {vid}")
        print(f"    - {old_t}")
        print(f"    + {new_t}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
