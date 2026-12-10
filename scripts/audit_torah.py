#!/usr/bin/env python3
"""Deterministic conservation & English-readability audit across all 5 Pentateuch books (Gen-Deut)."""

from __future__ import annotations

import collections
import re
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import genesis_engine
import scholarly_sources

FRICTION_PATTERNS = [
    ("double_the", re.compile(r"\bthe\s+\[?the\]?\b", re.I)),
    ("double_of", re.compile(r"\bof\s+\[?of\]?\b", re.I)),
    ("double_to", re.compile(r"\bto\s+to\b", re.I)),
    ("double_as", re.compile(r"\bas\s+as\b", re.I)),
    ("double_punct", re.compile(r"[,.;:!?]{2,}")),
    ("causative_obj", re.compile(r"\b(?:caused|cause|made|make)\s+to\s+\w+\s+(?:me|you|him|her|us|them)\b", re.I)),
    ("toward_there", re.compile(r"\btoward\s+there\b", re.I)),
    ("bad_ing_noun", re.compile(r"\b(?:enemies|friends|sons|daughters|kings|gods)ing\b", re.I)),
    ("bad_ed_or_pron_ing", re.compile(r"\b(?:\w+eding|hing)\b", re.I)),
    ("my_those_who", re.compile(r"\b(?:my|your|his|her|our|their)\s+(?:those|one|ones)\s+who\b", re.I)),
    ("to_verbing_poss", re.compile(r"\bto\s+\w+ing\s+(?:my|your|his|her|its|our|their)\b", re.I)),
    ("phrasal_verb_obj", re.compile(r"\b(?:brought|cast|drove|sent|took|led|lifted|poured|cut|set|put|held|kept|turned|offer|keep)\s+(?:apart as holy|holy|out|up|down|away|forth|back|off)\s+(?:me|you|him|her|it|us|them)\b", re.I)),
    ("postnominal_ordinal", re.compile(r"\b(?:day|year|month|son|river|time|man)\s+the\s+(?:first|second|third|fourth|fifth|sixth|seventh|eighth|ninth|tenth)\b", re.I)),
    ("for_because_or_and_and", re.compile(r"\b(?:for\s+because|and\s+and)\b", re.I)),
]

SAMPLES = [
    "Gen.1.1", "Gen.1.2", "Gen.2.17", "Gen.4.8", "Gen.12.1", "Gen.18.22", "Gen.20.13", "Gen.22.17", "Gen.30.11", "Gen.32.1", "Gen.50.20",
    "Exod.1.1", "Exod.3.14", "Exod.15.1", "Exod.20.2", "Exod.20.3", "Exod.34.6",
    "Lev.1.1", "Lev.19.18",
    "Num.6.24", "Num.6.25", "Num.6.26", "Num.22.28",
    "Deut.6.4", "Deut.6.5", "Deut.30.19", "Deut.34.10",
]


def main() -> None:
    t0 = time.time()
    manifest = scholarly_sources.verify_source_manifest(strict=True)
    print(f"Manifest strict SHA-256: OK ({manifest['checked_files']} files)")

    total_verses = 0
    total_atoms = 0
    conservation_failures: list[str] = []
    unresolved_words: list[str] = []
    friction_counts: collections.Counter[str] = collections.Counter()
    friction_examples: dict[str, list[tuple[str, str]]] = collections.defaultdict(list)
    tag_counts: collections.Counter[str] = collections.Counter()
    by_id: dict[str, dict] = {}
    book_counts: dict[str, int] = {}

    for book, cfg in scholarly_sources.PENTATEUCH_BOOKS.items():
        bk_v = 0
        for ch in range(1, int(cfg["chapters"]) + 1):
            vs = genesis_engine.build_pentateuch_chapter(book, ch, overlay=None, use_overlay=False)
            for v in vs:
                total_verses += 1
                bk_v += 1
                if v["id"] in SAMPLES:
                    by_id[v["id"]] = v
                for tg in v["tags"]:
                    tag_counts[tg] += 1

                atom_ids = {p["atom_id"] for t in v["tokens"] for p in t["parts"]}
                total_atoms += len(atom_ids)
                covered = set()
                for sp in v["trace"]["amar_spans"]:
                    if sp["status"] != "supplied":
                        covered.update(sp["atom_ids"])
                for ab in v["trace"]["absorbed_atoms"]:
                    covered.add(ab["atom_id"])
                if atom_ids != covered:
                    conservation_failures.append(v["id"])
                for t in v["tokens"]:
                    for p in t["parts"]:
                        if p["display"].startswith("[H"):
                            unresolved_words.append(f"{v['id']}:{p['display']}")

                line = v["deterministic_amarline_marked"]
                for name, pat in FRICTION_PATTERNS:
                    if pat.search(line):
                        friction_counts[name] += 1
                        if len(friction_examples[name]) < 4:
                            friction_examples[name].append((v["id"], line[:140]))
        book_counts[book] = bk_v

    print(f"\nTORAH AUDIT ({time.time() - t0:.1f}s): {total_verses} verses | {total_atoms} Hebrew morph atoms")
    print("  Per-book:", book_counts)
    print(f"  Conservation failures: {len(conservation_failures)} {conservation_failures[:10]}")
    print(f"  Unresolved words:      {len(unresolved_words)} {unresolved_words[:10]}")
    print(f"  Key structural tags:   VARIANT={tag_counts['VARIANT']} | VERS-DIFF={tag_counts['VERS-DIFF']} | ELO-PL-VERB={tag_counts['ELO-PL-VERB']} | INF-ABS={tag_counts['INF-ABS']} | SDBH-AMBIG={tag_counts['SDBH-AMBIG']}")
    print("\nMechanical English friction scan:")
    for name, _ in FRICTION_PATTERNS:
        cnt = friction_counts[name]
        print(f"  {name}: {cnt}")
        for vid, txt in friction_examples[name]:
            print(f"    - {vid}: {txt}")

    print("\n=== FLAGSHIP TORAH SAMPLES (0% LLM, Deterministic Westminster + Cantillation) ===")
    for sid in SAMPLES:
        v = by_id.get(sid)
        if not v:
            continue
        eng = f" [Eng {v['english_ref']}]" if v.get("english_ref") else ""
        print(f"  {sid}{eng} [{','.join(v['tags'])}]:")
        print(f"    {v['deterministic_amarline_marked']}")


if __name__ == "__main__":
    main()
