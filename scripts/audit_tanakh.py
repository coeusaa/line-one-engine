#!/usr/bin/env python3
"""Full 39-book Tanakh (929 chapters / 23,213 verses) deterministic conservation, PMI, and readability audit."""

from __future__ import annotations

import collections
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import genesis_engine
import scholarly_sources

FLAGSHIPS = [
    "Gen.1.1", "Gen.1.2", "Gen.2.15", "Gen.12.1", "Gen.22.2",
    "Exod.3.14", "Exod.10.13", "Exod.15.1", "Exod.20.2",
    "Josh.1.9", "Ruth.1.16", "1Sam.17.45", "2Sam.1.19",
    "Job.38.4", "Ps.1.1", "Ps.23.1", "Ps.23.4", "Ps.121.1",
    "Prov.1.7", "Prov.3.5", "Eccl.1.2", "Song.8.6",
    "Isa.6.3", "Isa.40.1", "Isa.53.5", "Jer.29.11",
    "Dan.2.4", "Dan.7.13", "Mic.6.8", "Mal.4.6",
]


def main() -> None:
    t0 = time.time()
    manifest = scholarly_sources.verify_source_manifest(strict=True)
    print(f"Manifest strict SHA-256: OK ({manifest['checked_files']} files)")

    total_v = 0
    total_atoms = 0
    cons_fail: list[str] = []
    unresolved: list[str] = []
    by_id: dict[str, dict] = {}
    tags: collections.Counter[str] = collections.Counter()
    choice_atoms = 0
    poetic_verses = 0

    for book, cfg in scholarly_sources.TANAKH_BOOKS.items():
        for ch in range(1, int(cfg["chapters"]) + 1):
            vs = genesis_engine.build_book_chapter(book, ch, overlay=None, use_overlay=False)
            for v in vs:
                total_v += 1
                if v.get("is_poetic"):
                    poetic_verses += 1
                if v["id"] in FLAGSHIPS:
                    by_id[v["id"]] = v
                for tg in v["tags"]:
                    tags[tg] += 1
                atom_ids = {p["atom_id"] for t in v["tokens"] for p in t["parts"]}
                total_atoms += len(atom_ids)
                covered = set()
                for sp in v["trace"]["amar_spans"]:
                    if sp["status"] != "supplied":
                        covered.update(sp["atom_ids"])
                for ab in v["trace"]["absorbed_atoms"]:
                    covered.add(ab["atom_id"])
                if atom_ids != covered:
                    cons_fail.append(v["id"])
                for t in v["tokens"]:
                    for p in t["parts"]:
                        if p.get("has_choices"):
                            choice_atoms += 1
                        if p["display"].startswith("[H"):
                            unresolved.append(f"{v['id']}:{p['display']}")

    print(f"\nFULL 39-BOOK TANAKH AUDIT ({time.time()-t0:.1f}s): {total_v} verses | {total_atoms} morph atoms | {poetic_verses} poetic verses | {choice_atoms} PMI multi-choice atoms")
    print(f"  Conservation failures: {len(cons_fail)} {cons_fail[:10]}")
    print(f"  Unresolved words:      {len(unresolved)} {unresolved[:10]}")
    print(f"  Structural tags:       VARIANT={tags['VARIANT']} | VERS-DIFF={tags['VERS-DIFF']} | ELO-PL-VERB={tags['ELO-PL-VERB']} | INF-ABS={tags['INF-ABS']} | SDBH-AMBIG={tags['SDBH-AMBIG']}")

    print("\n=== FLAGSHIP 39-BOOK TANAKH SAMPLES (0% LLM) ===")
    for sid in FLAGSHIPS:
        v = by_id.get(sid)
        if not v:
            continue
        po = " [POETRY]" if v.get("is_poetic") else ""
        print(f"  {sid}{po}: {v['deterministic_amarline_marked']}")


if __name__ == "__main__":
    main()
