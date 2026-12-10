#!/usr/bin/env python3
"""Unit tests for Line One Postgres accounts and personal study workspace."""

from __future__ import annotations

import sys
import unittest
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from lineone_auth import (
    extract_session_cookie,
    format_session_clear_cookie,
    format_session_set_cookie,
    get_session_user,
    google_oauth_enabled,
    init_auth_schema,
    login_user,
    register_user,
    revoke_session,
)
from lineone_db import connect
from lineone_study import (
    add_bookmark,
    create_note,
    delete_bookmark,
    delete_highlight,
    delete_note,
    export_study_markdown,
    get_study_snapshot,
    init_study_schema,
    merge_local_sync,
    set_highlight,
    update_note,
    upsert_user_state,
)


class AuthAndStudyTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        init_auth_schema()
        init_study_schema()

    def setUp(self) -> None:
        self.created_emails: list[str] = []

    def tearDown(self) -> None:
        if not self.created_emails:
            return
        with connect() as conn, conn.cursor() as cur:
            cur.execute("delete from lineone_users where email = any(%s)", (self.created_emails,))
            conn.commit()

    def _fresh_email(self) -> str:
        addr = f"test_lineone_unit_{uuid.uuid4().hex[:10]}@example.invalid"
        self.created_emails.append(addr)
        return addr

    def test_register_login_session_and_cookie_roundtrip(self) -> None:
        email = self._fresh_email()
        pass_val = "HebrewRootline2026!"
        user, sess_val = register_user(email, pass_val, "Reader One")
        self.assertEqual(user["email"], email)
        self.assertEqual(user["display_name"], "Reader One")
        self.assertFalse(google_oauth_enabled())

        # Duplicate email rejected
        with self.assertRaises(ValueError):
            register_user(email, pass_val, "Duplicate")

        # Short passphrase rejected
        with self.assertRaises(ValueError):
            register_user(self._fresh_email(), "short", "Too Short")

        # Cookie header parsing & lookup
        hdr = format_session_set_cookie(sess_val, secure=True)
        self.assertIn("HttpOnly", hdr)
        self.assertIn("SameSite=Lax", hdr)
        self.assertIn("Secure", hdr)
        extracted = extract_session_cookie(f"other=1; lineone_sid={sess_val}")
        self.assertEqual(extracted, sess_val)
        loaded = get_session_user(extracted)
        self.assertIsNotNone(loaded)
        self.assertEqual(loaded["id"], user["id"])

        # Wrong passphrase rejected; valid login succeeds
        with self.assertRaises(ValueError):
            login_user(email, "wrong-value-here")
        user2, sess2 = login_user(email, pass_val)
        self.assertEqual(user2["id"], user["id"])
        self.assertNotEqual(sess2, sess_val)

        # Revoking session invalidates lookup
        revoke_session(sess_val)
        self.assertIsNone(get_session_user(sess_val))
        self.assertIsNotNone(get_session_user(sess2))
        clear_hdr = format_session_clear_cookie(secure=True)
        self.assertIn("Max-Age=0", clear_hdr)

    def test_study_crud_local_merge_and_markdown_export(self) -> None:
        email = self._fresh_email()
        user, _ = register_user(email, "TanakhStudy2026!", "Ezra Reader")
        uid = user["id"]

        # Local sync import (anonymous -> signed-in)
        merge_local_sync(
            uid,
            {
                "state": {
                    "book_code": "Exod",
                    "chapter": 3,
                    "verse_id": "Exod.3.14",
                    "mode": "rootatoms",
                    "lens": "scholarly",
                    "reading_order": "rtl",
                    "elohim_style": "Elohim",
                    "skip_cover": True,
                },
                "sense_choices": {"Gen.1.2.w10.p1": "spirit"},
                "bookmarks": [{"verse_id": "Gen.1.2", "label": "Ruach"}],
                "highlights": [{"verse_id": "Gen.1.2", "color": "gold"}],
                "notes": [{"verse_id": "Gen.1.2", "atom_id": "Gen.1.2.w10.p1", "body": "Wind vs spirit hovering"}],
            },
        )
        # Re-merging identical local note must not duplicate
        merge_local_sync(
            uid,
            {
                "notes": [{"verse_id": "Gen.1.2", "atom_id": "Gen.1.2.w10.p1", "body": "Wind vs spirit hovering"}],
            },
        )

        snap = get_study_snapshot(uid)
        self.assertEqual(snap["state"]["book_code"], "Exod")
        self.assertEqual(snap["state"]["chapter"], 3)
        self.assertEqual(snap["state"]["reading_order"], "rtl")
        self.assertEqual(snap["state"]["sense_choices"]["Gen.1.2.w10.p1"], "spirit")
        self.assertEqual(len(snap["bookmarks"]), 1)
        self.assertEqual(len(snap["highlights"]), 1)
        self.assertEqual(len(snap["notes"]), 1)
        self.assertTrue(snap["bookmarks"][0]["preview"])

        # CRUD mutations
        upsert_user_state(uid, {"book_code": "Ps", "chapter": 23, "mode": "parallel", "sense_choices": {"Gen.1.2.w10.p1": "wind"}})
        bm = add_bookmark(uid, "Ps.23.1", "Shepherd psalm")
        self.assertEqual(bm["book_code"], "Ps")
        hl = set_highlight(uid, "Ps.23.1", "sage")
        self.assertEqual(hl["color"], "sage")
        note = create_note(uid, "Ps.23.1", "Initial shepherd note")
        upd = update_note(uid, note["id"], "Updated shepherd note")
        self.assertEqual(upd["body"], "Updated shepherd note")

        md = export_study_markdown(user)
        self.assertIn("# Line One — Personal Hebrew Bible Study Export", md)
        self.assertIn("Ezra Reader", md)
        self.assertIn("**Ps.23.1**", md)
        self.assertIn("(`sage`)", md)
        self.assertIn("Updated shepherd note", md)
        self.assertIn("`Gen.1.2.w10.p1` → **wind**", md)

        delete_bookmark(uid, "Ps.23.1")
        delete_highlight(uid, "Ps.23.1")
        delete_note(uid, note["id"])
        snap2 = get_study_snapshot(uid)
        self.assertEqual(len(snap2["bookmarks"]), 1)
        self.assertEqual(len(snap2["highlights"]), 1)
        self.assertEqual(len(snap2["notes"]), 1)


if __name__ == "__main__":
    unittest.main()
