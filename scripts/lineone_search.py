#!/usr/bin/env python3
"""Search and provenance API helpers for Line One Hebrew Bible."""

from __future__ import annotations

import psycopg2
import psycopg2.extras

from hebrew_morph import LEXICAL_POLICY
from lineone_io import format_json
from lineone_paths import DEFAULT_DSN
from scholarly_sources import verify_source_manifest


def search_verses(query: str, book: str | None = "Gen", tag: str | None = None, limit: int = 50, dsn: str = DEFAULT_DSN) -> dict:
    q = (query or "").strip()
    t = (tag or "").strip()
    if not q and not t:
        return {"query": q, "book": book or "Gen", "tag": t, "count": 0, "results": []}
    with psycopg2.connect(dsn) as conn, conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
        clauses = []
        params: list = []
        if book == "Torah":
            clauses.append("v.book_code in ('Gen', 'Exod', 'Lev', 'Num', 'Deut')")
        elif book and book != "all":
            clauses.append("v.book_code = %s")
            params.append(book)
        if t:
            clauses.append("v.tags @> %s::jsonb")
            params.append(format_json([t], indent=None))
        if q:
            like = f"%{q}%"
            clauses.append(
                "(v.readable ilike %s or v.rootline ilike %s or v.amarline ilike %s "
                "or v.transliteration ilike %s or v.id ilike %s "
                "or exists (select 1 from lineone_atoms a where a.verse_id = v.id "
                "and (a.text ilike %s or a.gloss ilike %s or a.lemma_key = %s)))"
            )
            params.extend([like, like, like, like, like, like, like, q.lstrip("Hh0")])
        where = " and ".join(clauses)
        params.append(min(max(1, limit), 100))
        cur.execute(
            f"""
            select v.id, v.book_code, b.title as book_title, v.chapter, v.verse,
                   v.status, v.rootline, v.amarline, v.readable, v.tags,
                   v.raw->>'deterministic_amarline_marked' as det_amar,
                   v.raw->>'english_ref' as english_ref,
                   v.raw->'variants' as variants
            from lineone_verses v
            join lineone_books b on b.code = v.book_code
            where {where}
            order by b.position, v.chapter, v.verse
            limit %s
            """,
            params,
        )
        rows = [dict(r) for r in cur.fetchall()]
    return {"query": q, "book": book or "all", "tag": t, "count": len(rows), "results": rows}


def provenance_payload() -> dict:
    manifest = verify_source_manifest(strict=False)
    return {
        "manifest": manifest,
        "lexical_policy": LEXICAL_POLICY,
        "notes": [
            "Zero LLM-generated translations across all 39 Tanakh books (929 chapters / 23,213 verses) in the deterministic Westminster Syntax + TAHOT + SDBH + BDB engine.",
            "All glosses, morphology, syntax trees, semantic domains, LXX Greek parallels, and textual witness variants are derived deterministically from the four pinned scholarly datasets.",
            "Probabilistic multiple-choice word rankings use deterministic leave-one-out Pointwise Mutual Information (PMI) over ±4-word neighbor collocations across all 23,213 Tanakh verses (0% LLM).",
            "Genesis 1-2 retains an optional reversible curated overlay alongside the pure deterministic syntax-tree layer.",
        ],
    }
