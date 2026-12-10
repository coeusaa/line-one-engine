#!/usr/bin/env python3
"""Personal study workspace persistence (synced position, bookmarks, highlights, margin notes, Markdown export)."""

from __future__ import annotations

import re
from typing import Any

from psycopg2.extras import RealDictCursor

from lineone_db import DEFAULT_DSN, connect
from lineone_io import format_json

VALID_COLORS = {"gold", "sage", "sky", "rose"}
VALID_MODES = {"rootatoms", "lineone", "parallel", "hebrew", "trace"}
VALID_LENSES = {"scholarly", "book", "pmi"}
VALID_ORDERS = {"ltr", "rtl"}
VALID_ELOHIM = {"Gods", "Elohim", "God"}
VERSE_ID_RE = re.compile(r"^([1-3]?[A-Za-z]+)\.(\d+)\.(\d+)$")


def init_study_schema(dsn: str = DEFAULT_DSN) -> None:
    with connect(dsn) as conn, conn.cursor() as cur:
        cur.execute(
            """
            create table if not exists lineone_user_state (
                user_id bigint primary key references lineone_users(id) on delete cascade,
                book_code text not null default 'Gen',
                chapter integer not null default 1,
                verse_id text,
                mode text not null default 'rootatoms',
                lens text not null default 'scholarly',
                reading_order text not null default 'ltr',
                elohim_style text not null default 'Gods',
                show_markers boolean not null default true,
                show_brackets boolean not null default false,
                skip_cover boolean not null default false,
                sense_choices jsonb not null default '{}'::jsonb,
                updated_at timestamptz not null default now()
            );
            create table if not exists lineone_user_bookmarks (
                id bigserial primary key,
                user_id bigint not null references lineone_users(id) on delete cascade,
                verse_id text not null,
                book_code text not null,
                chapter integer not null,
                label text not null default '',
                created_at timestamptz not null default now(),
                unique (user_id, verse_id)
            );
            create table if not exists lineone_user_highlights (
                id bigserial primary key,
                user_id bigint not null references lineone_users(id) on delete cascade,
                verse_id text not null,
                book_code text not null,
                chapter integer not null,
                color text not null check (color in ('gold','sage','sky','rose')),
                created_at timestamptz not null default now(),
                unique (user_id, verse_id)
            );
            create table if not exists lineone_user_notes (
                id bigserial primary key,
                user_id bigint not null references lineone_users(id) on delete cascade,
                verse_id text not null,
                atom_id text not null default '',
                book_code text not null,
                chapter integer not null,
                body text not null,
                created_at timestamptz not null default now(),
                updated_at timestamptz not null default now()
            );
            create index if not exists idx_lu_bm_user on lineone_user_bookmarks(user_id, book_code, chapter);
            create index if not exists idx_lu_hl_user on lineone_user_highlights(user_id, book_code, chapter);
            create index if not exists idx_lu_notes_user on lineone_user_notes(user_id, verse_id);
            """
        )
        conn.commit()


def _parse_verse_id(verse_id: str) -> tuple[str, int]:
    m = VERSE_ID_RE.match((verse_id or "").strip())
    if not m:
        raise ValueError(f"Invalid verse_id: {verse_id}")
    return m.group(1), int(m.group(2))


def get_study_snapshot(user_id: int, dsn: str = DEFAULT_DSN) -> dict[str, Any]:
    with connect(dsn) as conn, conn.cursor(cursor_factory=RealDictCursor) as cur:
        cur.execute("select * from lineone_user_state where user_id = %s", (user_id,))
        st_row = cur.fetchone()
        cur.execute(
            """
            select b.id, b.verse_id, b.book_code, b.chapter, b.label, b.created_at,
                   v.raw->>'deterministic_amarline_marked' as preview
            from lineone_user_bookmarks b
            left join lineone_verses v on v.id = b.verse_id
            where b.user_id = %s
            order by b.created_at desc
            """,
            (user_id,),
        )
        bookmarks = [
            {**dict(r), "created_at": r["created_at"].isoformat()}
            for r in cur.fetchall()
        ]
        cur.execute(
            """
            select h.id, h.verse_id, h.book_code, h.chapter, h.color, h.created_at,
                   v.raw->>'deterministic_amarline_marked' as preview
            from lineone_user_highlights h
            left join lineone_verses v on v.id = h.verse_id
            where h.user_id = %s
            order by h.created_at desc
            """,
            (user_id,),
        )
        highlights = [
            {**dict(r), "created_at": r["created_at"].isoformat()}
            for r in cur.fetchall()
        ]
        cur.execute(
            """
            select n.id, n.verse_id, n.atom_id, n.book_code, n.chapter, n.body, n.created_at, n.updated_at,
                   v.raw->>'deterministic_amarline_marked' as preview
            from lineone_user_notes n
            left join lineone_verses v on v.id = n.verse_id
            where n.user_id = %s
            order by n.updated_at desc
            """,
            (user_id,),
        )
        notes = [
            {
                **dict(r),
                "created_at": r["created_at"].isoformat(),
                "updated_at": r["updated_at"].isoformat(),
            }
            for r in cur.fetchall()
        ]

    state_out = None
    if st_row:
        state_out = {
            "book_code": st_row["book_code"],
            "chapter": int(st_row["chapter"]),
            "verse_id": st_row["verse_id"],
            "mode": st_row["mode"],
            "lens": st_row["lens"],
            "reading_order": st_row["reading_order"],
            "elohim_style": st_row["elohim_style"],
            "show_markers": bool(st_row["show_markers"]),
            "show_brackets": bool(st_row["show_brackets"]),
            "skip_cover": bool(st_row["skip_cover"]),
            "sense_choices": dict(st_row["sense_choices"] or {}),
        }
    return {
        "state": state_out,
        "bookmarks": bookmarks,
        "highlights": highlights,
        "notes": notes,
    }


def upsert_user_state(user_id: int, data: dict[str, Any], dsn: str = DEFAULT_DSN) -> dict[str, Any]:
    book_code = str(data.get("book_code") or "Gen").strip()[:12]
    chapter = max(1, min(150, int(data.get("chapter") or 1)))
    verse_id = (str(data.get("verse_id")).strip()[:32] if data.get("verse_id") else None)
    mode = str(data.get("mode") or "rootatoms")
    if mode not in VALID_MODES:
        mode = "rootatoms"
    lens = str(data.get("lens") or "scholarly")
    if lens not in VALID_LENSES:
        lens = "scholarly"
    order = str(data.get("reading_order") or "ltr")
    if order not in VALID_ORDERS:
        order = "ltr"
    elohim = str(data.get("elohim_style") or "Gods")
    if elohim not in VALID_ELOHIM:
        elohim = "Gods"
    show_markers = bool(data.get("show_markers", True))
    show_brackets = bool(data.get("show_brackets", False))
    skip_cover = bool(data.get("skip_cover", False))
    raw_choices = data.get("sense_choices") if isinstance(data.get("sense_choices"), dict) else {}
    clean_choices = {str(k)[:48]: str(v)[:48] for k, v in list(raw_choices.items())[:2000] if k and v}

    with connect(dsn) as conn, conn.cursor() as cur:
        cur.execute(
            """
            insert into lineone_user_state (
                user_id, book_code, chapter, verse_id, mode, lens, reading_order,
                elohim_style, show_markers, show_brackets, skip_cover, sense_choices, updated_at
            ) values (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s::jsonb,now())
            on conflict (user_id) do update set
                book_code = excluded.book_code,
                chapter = excluded.chapter,
                verse_id = excluded.verse_id,
                mode = excluded.mode,
                lens = excluded.lens,
                reading_order = excluded.reading_order,
                elohim_style = excluded.elohim_style,
                show_markers = excluded.show_markers,
                show_brackets = excluded.show_brackets,
                skip_cover = excluded.skip_cover,
                sense_choices = excluded.sense_choices,
                updated_at = now()
            """,
            (
                user_id, book_code, chapter, verse_id, mode, lens, order,
                elohim, show_markers, show_brackets, skip_cover, format_json(clean_choices, indent=None),
            ),
        )
        conn.commit()
    return {"ok": True}


def add_bookmark(user_id: int, verse_id: str, label: str = "", dsn: str = DEFAULT_DSN) -> dict[str, Any]:
    bk, ch = _parse_verse_id(verse_id)
    clean_lbl = (label or "").strip()[:120]
    with connect(dsn) as conn, conn.cursor(cursor_factory=RealDictCursor) as cur:
        cur.execute(
            """
            insert into lineone_user_bookmarks (user_id, verse_id, book_code, chapter, label)
            values (%s, %s, %s, %s, %s)
            on conflict (user_id, verse_id) do update set label = excluded.label
            returning id, verse_id, book_code, chapter, label, created_at
            """,
            (user_id, verse_id, bk, ch, clean_lbl),
        )
        row = cur.fetchone()
        conn.commit()
    return {**dict(row), "created_at": row["created_at"].isoformat()}


def delete_bookmark(user_id: int, verse_id: str, dsn: str = DEFAULT_DSN) -> dict[str, Any]:
    with connect(dsn) as conn, conn.cursor() as cur:
        cur.execute("delete from lineone_user_bookmarks where user_id = %s and verse_id = %s", (user_id, verse_id))
        conn.commit()
    return {"ok": True, "verse_id": verse_id}


def set_highlight(user_id: int, verse_id: str, color: str, dsn: str = DEFAULT_DSN) -> dict[str, Any]:
    bk, ch = _parse_verse_id(verse_id)
    c = (color or "").strip().lower()
    if c not in VALID_COLORS:
        raise ValueError(f"Invalid highlight color: {color}")
    with connect(dsn) as conn, conn.cursor(cursor_factory=RealDictCursor) as cur:
        cur.execute(
            """
            insert into lineone_user_highlights (user_id, verse_id, book_code, chapter, color)
            values (%s, %s, %s, %s, %s)
            on conflict (user_id, verse_id) do update set color = excluded.color
            returning id, verse_id, book_code, chapter, color, created_at
            """,
            (user_id, verse_id, bk, ch, c),
        )
        row = cur.fetchone()
        conn.commit()
    return {**dict(row), "created_at": row["created_at"].isoformat()}


def delete_highlight(user_id: int, verse_id: str, dsn: str = DEFAULT_DSN) -> dict[str, Any]:
    with connect(dsn) as conn, conn.cursor() as cur:
        cur.execute("delete from lineone_user_highlights where user_id = %s and verse_id = %s", (user_id, verse_id))
        conn.commit()
    return {"ok": True, "verse_id": verse_id}


def create_note(user_id: int, verse_id: str, body: str, atom_id: str = "", dsn: str = DEFAULT_DSN) -> dict[str, Any]:
    bk, ch = _parse_verse_id(verse_id)
    clean_body = (body or "").strip()[:4000]
    if not clean_body:
        raise ValueError("Note text cannot be empty.")
    clean_atom = (atom_id or "").strip()[:48]
    with connect(dsn) as conn, conn.cursor(cursor_factory=RealDictCursor) as cur:
        cur.execute(
            """
            insert into lineone_user_notes (user_id, verse_id, atom_id, book_code, chapter, body)
            values (%s, %s, %s, %s, %s, %s)
            returning id, verse_id, atom_id, book_code, chapter, body, created_at, updated_at
            """,
            (user_id, verse_id, clean_atom, bk, ch, clean_body),
        )
        row = cur.fetchone()
        conn.commit()
    return {**dict(row), "created_at": row["created_at"].isoformat(), "updated_at": row["updated_at"].isoformat()}


def update_note(user_id: int, note_id: int, body: str, dsn: str = DEFAULT_DSN) -> dict[str, Any]:
    clean_body = (body or "").strip()[:4000]
    if not clean_body:
        raise ValueError("Note text cannot be empty.")
    with connect(dsn) as conn, conn.cursor(cursor_factory=RealDictCursor) as cur:
        cur.execute(
            """
            update lineone_user_notes set body = %s, updated_at = now()
            where id = %s and user_id = %s
            returning id, verse_id, atom_id, book_code, chapter, body, created_at, updated_at
            """,
            (clean_body, note_id, user_id),
        )
        row = cur.fetchone()
        conn.commit()
    if not row:
        raise KeyError("Note not found.")
    return {**dict(row), "created_at": row["created_at"].isoformat(), "updated_at": row["updated_at"].isoformat()}


def delete_note(user_id: int, note_id: int, dsn: str = DEFAULT_DSN) -> dict[str, Any]:
    with connect(dsn) as conn, conn.cursor() as cur:
        cur.execute("delete from lineone_user_notes where id = %s and user_id = %s", (note_id, user_id))
        conn.commit()
    return {"ok": True, "id": note_id}


def merge_local_sync(user_id: int, local_sync: dict[str, Any] | None, dsn: str = DEFAULT_DSN) -> None:
    """Seamlessly import anonymous localStorage bookmarks, highlights, notes, and choices upon sign-in/register."""
    if not isinstance(local_sync, dict):
        return
    snap = get_study_snapshot(user_id, dsn=dsn)
    existing_choices = (snap["state"] or {}).get("sense_choices") or {}
    local_choices = local_sync.get("sense_choices") if isinstance(local_sync.get("sense_choices"), dict) else {}
    merged_choices = {**local_choices, **existing_choices}
    if not snap["state"] and isinstance(local_sync.get("state"), dict):
        st = {**local_sync["state"], "sense_choices": merged_choices}
        upsert_user_state(user_id, st, dsn=dsn)
    elif local_choices and snap["state"]:
        st = {**snap["state"], "sense_choices": merged_choices}
        upsert_user_state(user_id, st, dsn=dsn)

    for bm in (local_sync.get("bookmarks") or [])[:200]:
        try:
            add_bookmark(user_id, bm.get("verse_id", ""), bm.get("label", ""), dsn=dsn)
        except Exception:
            pass
    for hl in (local_sync.get("highlights") or [])[:500]:
        try:
            set_highlight(user_id, hl.get("verse_id", ""), hl.get("color", "gold"), dsn=dsn)
        except Exception:
            pass
    existing_note_pairs = {(n["verse_id"], n["body"]) for n in snap["notes"]}
    for nt in (local_sync.get("notes") or [])[:200]:
        try:
            vid = nt.get("verse_id", "")
            body = (nt.get("body") or "").strip()
            if vid and body and (vid, body) not in existing_note_pairs:
                create_note(user_id, vid, body, atom_id=nt.get("atom_id", ""), dsn=dsn)
        except Exception:
            pass


def export_study_markdown(user: dict[str, Any], dsn: str = DEFAULT_DSN) -> str:
    snap = get_study_snapshot(user["id"], dsn=dsn)
    lines = [
        f"# Line One — Personal Hebrew Bible Study Export",
        f"",
        f"- **Reader:** {user.get('display_name') or user.get('email')}",
        f"- **Source:** https://lineone.ioeval.com/ (0% LLM · Pinned Scholarly Canon)",
        f"",
    ]
    if snap["bookmarks"]:
        lines.append("## Bookmarks")
        for b in snap["bookmarks"]:
            lbl = f" — *{b['label']}*" if b.get("label") else ""
            lines.append(f"- **{b['verse_id']}**{lbl}: {b.get('preview') or ''}")
        lines.append("")
    if snap["highlights"]:
        lines.append("## Highlights")
        for h in snap["highlights"]:
            lines.append(f"- **{h['verse_id']}** (`{h['color']}`): {h.get('preview') or ''}")
        lines.append("")
    if snap["notes"]:
        lines.append("## Margin Notes")
        for n in snap["notes"]:
            anchor = f" (atom `{n['atom_id']}`)" if n.get("atom_id") else ""
            lines.append(f"### {n['verse_id']}{anchor}")
            if n.get("preview"):
                lines.append(f"> {n['preview']}")
            lines.append("")
            lines.append(n["body"])
            lines.append("")
    choices = (snap["state"] or {}).get("sense_choices") or {}
    if choices:
        lines.append("## Personal Word-Meaning Choices")
        for aid, lbl in sorted(choices.items()):
            lines.append(f"- `{aid}` → **{lbl}**")
        lines.append("")
    return "\n".join(lines).strip() + "\n"
