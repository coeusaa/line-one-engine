#!/usr/bin/env python3
"""Postgres storage for Line One generated/canonical data."""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

import psycopg2
import psycopg2.extras

from build_genesis import BOOK_TITLES, build_data


ROOT = Path(__file__).resolve().parents[1]
SITE = ROOT / "site"
DEFAULT_JSON = SITE / "genesis_1_2.json"
DEFAULT_DSN = os.environ.get("LINEONE_DATABASE_URL", "dbname=lineone")
BOOK_ORDER = {code: idx + 1 for idx, code in enumerate(BOOK_TITLES)}


SCHEMA_SQL = """
create table if not exists lineone_corpora (
  id text primary key,
  title text not null,
  source_language text not null,
  source_notes text not null default ''
);

create table if not exists lineone_books (
  code text primary key,
  corpus_id text not null references lineone_corpora(id),
  title text not null,
  position integer not null default 0
);

create table if not exists lineone_verses (
  id text primary key,
  corpus_id text not null references lineone_corpora(id),
  book_code text not null references lineone_books(code),
  chapter integer not null,
  verse integer not null,
  status text not null,
  rootline text not null default '',
  amarline text not null default '',
  readable text not null default '',
  transliteration text not null default '',
  tags jsonb not null default '[]'::jsonb,
  trace jsonb not null default '{}'::jsonb,
  curation_points jsonb not null default '[]'::jsonb,
  watch jsonb not null default '[]'::jsonb,
  raw jsonb not null,
  unique(book_code, chapter, verse)
);

create table if not exists lineone_tokens (
  id text primary key,
  verse_id text not null references lineone_verses(id) on delete cascade,
  token_index integer not null,
  hebrew text not null default '',
  transliteration text not null default '',
  lemma text not null default '',
  morph text not null default '',
  literal text not null default '',
  raw jsonb not null
);

create table if not exists lineone_atoms (
  id text primary key,
  token_id text not null references lineone_tokens(id) on delete cascade,
  verse_id text not null references lineone_verses(id) on delete cascade,
  atom_index integer not null,
  text text not null default '',
  lemma text not null default '',
  lemma_key text not null default '',
  morph text not null default '',
  morph_hint text not null default '',
  gloss text not null default '',
  display text not null default '',
  atom_label text not null default '',
  role text not null default '',
  confidence numeric not null default 0,
  alternates jsonb not null default '[]'::jsonb,
  senses jsonb not null default '[]'::jsonb,
  selection_signals jsonb not null default '[]'::jsonb,
  raw jsonb not null
);

create table if not exists lineone_lexemes (
  corpus_id text not null references lineone_corpora(id),
  lemma_key text not null,
  glosses jsonb not null default '[]'::jsonb,
  roles jsonb not null default '[]'::jsonb,
  morphology jsonb not null default '[]'::jsonb,
  alternates jsonb not null default '[]'::jsonb,
  raw jsonb not null default '{}'::jsonb,
  primary key(corpus_id, lemma_key)
);

create table if not exists lineone_occurrences (
  corpus_id text not null references lineone_corpora(id),
  lemma_key text not null,
  atom_id text not null references lineone_atoms(id) on delete cascade,
  verse_id text not null references lineone_verses(id) on delete cascade,
  book_code text not null,
  chapter integer not null,
  verse integer not null,
  context_window text not null default '',
  primary key(corpus_id, lemma_key, atom_id)
);

create table if not exists lineone_curation_overlays (
  id bigserial primary key,
  verse_id text not null references lineone_verses(id) on delete cascade,
  field text not null,
  value jsonb not null,
  status text not null default 'draft',
  updated_at timestamptz not null default now()
);

create index if not exists idx_lineone_verses_book_chapter on lineone_verses(book_code, chapter, verse);
create index if not exists idx_lineone_tokens_verse on lineone_tokens(verse_id, token_index);
create index if not exists idx_lineone_atoms_lemma on lineone_atoms(lemma_key);
create index if not exists idx_lineone_atoms_verse on lineone_atoms(verse_id);
create index if not exists idx_lineone_atoms_token on lineone_atoms(token_id);
create index if not exists idx_lineone_occurrences_lemma on lineone_occurrences(corpus_id, lemma_key);
create index if not exists idx_lineone_occurrences_book on lineone_occurrences(book_code);
create index if not exists idx_lineone_occurrences_atom on lineone_occurrences(atom_id);
create index if not exists idx_lineone_occurrences_verse on lineone_occurrences(verse_id);
"""


def connect(dsn: str = DEFAULT_DSN):
    return psycopg2.connect(dsn)


def ensure_database(dbname: str = "lineone") -> None:
    try:
        with connect():
            return
    except psycopg2.OperationalError:
        subprocess.run(["createdb", dbname], check=True)


def lemma_key(raw: str) -> str:
    import re

    match = re.search(r"0*(\d+)", raw or "")
    return match.group(1) if match else raw or ""


def init_schema(conn) -> None:
    with conn.cursor() as cur:
        cur.execute(SCHEMA_SQL)
    conn.commit()


def import_payload(payload: dict, source: str = "generated", dsn: str = DEFAULT_DSN) -> dict:
    corpus_id = "hebrew-bible"
    book_code = payload.get("book_code") or "Gen"
    book_title = payload.get("book") or "Genesis"
    verses = payload.get("verses", [])
    lexicon = payload.get("lexicon", {})

    ensure_database()
    with connect(dsn) as conn:
        init_schema(conn)
        with conn.cursor() as cur:
            cur.execute(
                """
                insert into lineone_corpora(id, title, source_language, source_notes)
                values (%s, %s, %s, %s)
                on conflict (id) do update set title=excluded.title, source_language=excluded.source_language, source_notes=excluded.source_notes
                """,
                (corpus_id, "Hebrew Bible", "Hebrew/Aramaic", "WLC/OSHB morphhb generated Line One data"),
            )
            cur.execute(
                """
                insert into lineone_books(code, corpus_id, title, position)
                values (%s, %s, %s, %s)
                on conflict (code) do update set title=excluded.title, corpus_id=excluded.corpus_id
                """,
                (book_code, corpus_id, book_title, BOOK_ORDER.get(book_code, 999)),
            )
            cur.execute("delete from lineone_occurrences where book_code=%s", (book_code,))
            cur.execute(
                """
                delete from lineone_atoms
                where verse_id in (select id from lineone_verses where book_code=%s)
                """,
                (book_code,),
            )
            cur.execute(
                """
                delete from lineone_tokens
                where verse_id in (select id from lineone_verses where book_code=%s)
                """,
                (book_code,),
            )
            cur.execute("delete from lineone_verses where book_code=%s", (book_code,))

            for verse in verses:
                cur.execute(
                    """
                    insert into lineone_verses(
                      id, corpus_id, book_code, chapter, verse, status, rootline, amarline, readable,
                      transliteration, tags, trace, curation_points, watch, raw
                    )
                    values (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
                    """,
                    (
                        verse["id"],
                        corpus_id,
                        book_code,
                        verse["chapter"],
                        verse["verse"],
                        verse.get("translation_status", "generated-provisional"),
                        verse.get("rootline", ""),
                        verse.get("amarline", ""),
                        verse.get("readable", ""),
                        verse.get("transliteration", ""),
                        psycopg2.extras.Json(verse.get("tags", [])),
                        psycopg2.extras.Json(verse.get("trace", {})),
                        psycopg2.extras.Json(verse.get("curation_points", [])),
                        psycopg2.extras.Json(verse.get("watch", [])),
                        psycopg2.extras.Json(verse),
                    ),
                )
                for token in verse.get("tokens", []):
                    token_id = token.get("id") or f"{verse['id']}.{token['index']}"
                    cur.execute(
                        """
                        insert into lineone_tokens(id, verse_id, token_index, hebrew, transliteration, lemma, morph, literal, raw)
                        values (%s,%s,%s,%s,%s,%s,%s,%s,%s)
                        """,
                        (
                            token_id,
                            verse["id"],
                            token.get("index", 0),
                            token.get("hebrew", ""),
                            token.get("transliteration", ""),
                            token.get("lemma", ""),
                            token.get("morph", ""),
                            token.get("literal", ""),
                            psycopg2.extras.Json(token),
                        ),
                    )
                    for atom_index, atom in enumerate(token.get("parts", []), start=1):
                        atom_id = atom.get("atom_id") or f"{token_id}.{atom_index}"
                        key = lemma_key(atom.get("lemma", ""))
                        cur.execute(
                            """
                            insert into lineone_atoms(
                              id, token_id, verse_id, atom_index, text, lemma, lemma_key, morph, morph_hint, gloss,
                              display, atom_label, role, confidence, alternates, senses, selection_signals, raw
                            )
                            values (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
                            """,
                            (
                                atom_id,
                                token_id,
                                verse["id"],
                                atom_index,
                                atom.get("text", ""),
                                atom.get("lemma", ""),
                                key,
                                atom.get("morph", ""),
                                atom.get("morph_hint", ""),
                                atom.get("gloss", ""),
                                atom.get("display", ""),
                                atom.get("atom_label", ""),
                                atom.get("role", ""),
                                atom.get("confidence", 0),
                                psycopg2.extras.Json(atom.get("alternates", [])),
                                psycopg2.extras.Json(atom.get("senses", [])),
                                psycopg2.extras.Json(atom.get("selection_signals", [])),
                                psycopg2.extras.Json(atom),
                            ),
                        )
                        cur.execute(
                            """
                            insert into lineone_occurrences(corpus_id, lemma_key, atom_id, verse_id, book_code, chapter, verse, context_window)
                            values (%s,%s,%s,%s,%s,%s,%s,%s)
                            on conflict do nothing
                            """,
                            (corpus_id, key, atom_id, verse["id"], book_code, verse["chapter"], verse["verse"], verse.get("rootline", "")),
                        )

            for key, entry in lexicon.items():
                cur.execute(
                    """
                    insert into lineone_lexemes(corpus_id, lemma_key, glosses, roles, morphology, alternates, raw)
                    values (%s,%s,%s,%s,%s,%s,%s)
                    on conflict (corpus_id, lemma_key) do update set
                      glosses=excluded.glosses,
                      roles=excluded.roles,
                      morphology=excluded.morphology,
                      alternates=excluded.alternates,
                      raw=excluded.raw
                    """,
                    (
                        corpus_id,
                        key,
                        psycopg2.extras.Json(entry.get("glosses", [])),
                        psycopg2.extras.Json(entry.get("roles", [])),
                        psycopg2.extras.Json(entry.get("morphology", [])),
                        psycopg2.extras.Json(entry.get("alternates", [])),
                        psycopg2.extras.Json(entry),
                    ),
                )
        conn.commit()
    return {"book": book_code, "verses": len(verses), "source": source}


def import_json(path: Path = DEFAULT_JSON, dsn: str = DEFAULT_DSN) -> dict:
    payload = json.loads(path.read_text(encoding="utf-8"))
    return import_payload(payload, source=str(path), dsn=dsn)


def import_generated_book(book: str, chapters: str = "all", use_overlay: bool = False, dsn: str = DEFAULT_DSN) -> dict:
    payload = build_data(use_overlay=use_overlay, book=book, chapters=chapters, enrich_usage=False)
    return import_payload(payload, source=f"generated:{book}:{chapters}", dsn=dsn)


def import_all_hebrew(chapters: str = "all", dsn: str = DEFAULT_DSN) -> list[dict]:
    results = []
    for book in BOOK_TITLES:
        result = import_generated_book(book=book, chapters=chapters, use_overlay=(book == "Gen"), dsn=dsn)
        results.append(result)
        print(json.dumps(result), flush=True)
    return results


def metadata(dsn: str = DEFAULT_DSN) -> dict:
    with connect(dsn) as conn, conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
        cur.execute(
            """
            select b.code, b.title, array_agg(distinct v.chapter order by v.chapter) as chapters, count(*) as verse_count
            from lineone_books b
            join lineone_verses v on v.book_code = b.code
            group by b.code, b.title
            order by b.position, b.code
            """
        )
        books = [dict(row) for row in cur.fetchall()]
    return {"books": books}


def chapter_payload(book: str, chapter: int, dsn: str = DEFAULT_DSN) -> dict:
    with connect(dsn) as conn, conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
        cur.execute("select title from lineone_books where code=%s", (book,))
        book_row = cur.fetchone()
        if not book_row:
            raise KeyError(f"unknown book {book}")
        cur.execute(
            """
            select raw
            from lineone_verses
            where book_code=%s and chapter=%s
            order by verse
            """,
            (book, chapter),
        )
        verses = [row["raw"] for row in cur.fetchall()]
        if not verses:
            raise KeyError(f"no verses for {book} {chapter}")
        cur.execute("select chapter from lineone_verses where book_code=%s group by chapter order by chapter", (book,))
        chapters = [row["chapter"] for row in cur.fetchall()]
        lemma_keys = sorted({
            atom.get("lemma", "")
            for verse in verses
            for token in verse.get("tokens", [])
            for atom in token.get("parts", [])
            if atom.get("lemma")
        })
        normalized_keys = sorted({lemma_key(key) for key in lemma_keys})
        cur.execute(
            "select lemma_key, raw from lineone_lexemes where corpus_id=%s and lemma_key = any(%s)",
            ("hebrew-bible", normalized_keys),
        )
        lexicon = {row["lemma_key"]: row["raw"] for row in cur.fetchall()}
        cur.execute(
            """
            with ranked as (
              select
                o.lemma_key,
                o.atom_id,
                o.verse_id,
                o.book_code,
                b.title as book_title,
                b.position as book_position,
                o.chapter,
                o.verse,
                o.context_window,
                a.text as hebrew,
                a.display,
                a.atom_label,
                a.gloss,
                a.role,
                a.morph,
                t.hebrew as token_hebrew,
                t.transliteration,
                v.rootline as verse_context,
                v.readable as readable,
                count(*) over(partition by o.lemma_key) as total,
                row_number() over(partition by o.lemma_key, o.book_code order by o.chapter, o.verse, a.atom_index) as book_rank
              from lineone_occurrences o
              join lineone_atoms a on a.id = o.atom_id
              join lineone_tokens t on t.id = a.token_id
              join lineone_verses v on v.id = o.verse_id
              join lineone_books b on b.code = o.book_code
              where o.corpus_id=%s and o.lemma_key = any(%s)
            )
            select *
            from ranked
            where (book_code = %s and book_rank <= 6) or (book_code != %s and book_rank <= 1)
            order by lemma_key, (case when book_code = %s then 0 else 1 end), book_position, chapter, verse
            """,
            ("hebrew-bible", normalized_keys, book, book, book),
        )
        for row in cur.fetchall():
            key = row["lemma_key"]
            entry = lexicon.setdefault(
                key,
                {
                    "lemma_key": key,
                    "glosses": [],
                    "roles": [],
                    "morphology": [],
                    "alternates": [],
                },
            )
            occurrence = {
                "verse": row["verse_id"],
                "book_code": row["book_code"],
                "book_title": row["book_title"],
                "chapter": row["chapter"],
                "verse_number": row["verse"],
                "token_id": "",
                "atom_id": row["atom_id"],
                "hebrew": row["hebrew"],
                "token_hebrew": row["token_hebrew"],
                "transliteration": row["transliteration"],
                "display": row["display"],
                "atom_label": row["atom_label"],
                "gloss": row["gloss"],
                "role": row["role"],
                "morph": row["morph"],
                "verse_hebrew": row["token_hebrew"],
                "verse_context": row["verse_context"],
                "context_window": row["context_window"],
                "readable": row["readable"],
                "total": row["total"],
            }
            entry.setdefault("global_occurrences", []).append(occurrence)
            entry["global_occurrence_count"] = row["total"]
    return {
        "book": book_row["title"],
        "book_code": book,
        "scope": f"{book_row['title']} {chapter}",
        "selected_chapters": chapters,
        "available_chapters": chapters,
        "verses": verses,
        "lexicon": lexicon,
        "source": {"storage": "postgres"},
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Manage Line One Postgres storage.")
    sub = parser.add_subparsers(dest="cmd", required=True)
    sub.add_parser("init")
    import_cmd = sub.add_parser("import")
    import_cmd.add_argument("--json", default=str(DEFAULT_JSON))
    import_book_cmd = sub.add_parser("import-book")
    import_book_cmd.add_argument("--book", required=True, choices=sorted(BOOK_TITLES))
    import_book_cmd.add_argument("--chapters", default="all")
    import_book_cmd.add_argument("--overlay", action="store_true")
    import_all_cmd = sub.add_parser("import-all-hebrew")
    import_all_cmd.add_argument("--chapters", default="all")
    meta_cmd = sub.add_parser("metadata")
    chapter_cmd = sub.add_parser("chapter")
    chapter_cmd.add_argument("book")
    chapter_cmd.add_argument("chapter", type=int)
    args = parser.parse_args()

    if args.cmd == "init":
        ensure_database()
        with connect() as conn:
            init_schema(conn)
        print("initialized")
    elif args.cmd == "import":
        print(json.dumps(import_json(Path(args.json)), indent=2))
    elif args.cmd == "import-book":
        print(json.dumps(import_generated_book(args.book, args.chapters, args.overlay), indent=2))
    elif args.cmd == "import-all-hebrew":
        results = import_all_hebrew(args.chapters)
        print(json.dumps({"books": len(results), "verses": sum(item["verses"] for item in results)}, indent=2))
    elif args.cmd == "metadata":
        print(json.dumps(metadata(), ensure_ascii=False, indent=2))
    elif args.cmd == "chapter":
        print(json.dumps(chapter_payload(args.book, args.chapter), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
