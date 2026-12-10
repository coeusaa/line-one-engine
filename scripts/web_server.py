#!/usr/bin/env python3
"""Serve Line One static assets, public Tanakh API, and authenticated personal study workspace."""

from __future__ import annotations

import argparse
import json
import sys
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlparse

import psycopg2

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
from lineone_db import chapter_payload, metadata
from lineone_search import provenance_payload, search_verses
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

ROOT = Path(__file__).resolve().parents[1]
SITE = ROOT / "site"
MAX_JSON_BODY = 256 * 1024


class LineOneWebHandler(SimpleHTTPRequestHandler):
    server_version = "LineOneWeb/0.3"

    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(SITE), **kwargs)

    def _is_https(self) -> bool:
        proto = (self.headers.get("X-Forwarded-Proto") or "").lower()
        return proto == "https"

    def _current_user(self) -> dict | None:
        raw_cookie = extract_session_cookie(self.headers.get("Cookie"))
        return get_session_user(raw_cookie)

    def _read_json_body(self) -> dict:
        try:
            length = int(self.headers.get("Content-Length") or "0")
        except ValueError:
            raise ValueError("Invalid Content-Length.")
        if length <= 0:
            return {}
        if length > MAX_JSON_BODY:
            raise ValueError("Request body too large.")
        raw = self.rfile.read(length)
        try:
            data = json.loads(raw.decode("utf-8"))
        except Exception:
            raise ValueError("Invalid JSON payload.")
        if not isinstance(data, dict):
            raise ValueError("Expected JSON object.")
        return data

    def send_json(
        self,
        status: int,
        payload: dict,
        *,
        private: bool = False,
        extra_headers: list[tuple[str, str]] | None = None,
    ) -> None:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("content-type", "application/json; charset=utf-8")
        self.send_header("cache-control", "no-store, private" if private else "public, max-age=30")
        for k, v in extra_headers or []:
            self.send_header(k, v)
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def send_error_json(self, status: int, message: str, *, private: bool = True) -> None:
        self.send_json(status, {"error": message}, private=private)

    def do_HEAD(self) -> None:
        parsed = urlparse(self.path)
        if parsed.path.startswith("/api/"):
            self.do_GET()
            return
        super().do_HEAD()

    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        path = parsed.path

        if path == "/api/metadata":
            try:
                self.send_json(200, metadata())
            except psycopg2.Error as exc:
                self.send_error_json(503, f"database unavailable: {exc.pgerror or exc}")
            return
        if path == "/api/provenance":
            try:
                self.send_json(200, provenance_payload())
            except Exception as exc:
                self.send_error_json(500, str(exc))
            return
        if path == "/api/search":
            qs = parse_qs(parsed.query)
            q = (qs.get("q") or [""])[0]
            book = (qs.get("book") or ["Gen"])[0]
            tag = (qs.get("tag") or [""])[0]
            try:
                limit = int((qs.get("limit") or ["40"])[0])
            except ValueError:
                limit = 40
            try:
                self.send_json(200, search_verses(q, book=book, tag=tag, limit=limit))
            except psycopg2.Error as exc:
                self.send_error_json(503, f"database unavailable: {exc.pgerror or exc}")
            return
        if path.startswith("/api/chapters/"):
            parts = path.strip("/").split("/")
            if len(parts) != 4:
                self.send_error_json(404, "expected /api/chapters/{book}/{chapter}")
                return
            _, _, book, chapter_text = parts
            try:
                self.send_json(200, chapter_payload(book, int(chapter_text)))
            except ValueError:
                self.send_error_json(400, "chapter must be a number")
            except KeyError as exc:
                self.send_error_json(404, str(exc))
            except psycopg2.Error as exc:
                self.send_error_json(503, f"database unavailable: {exc.pgerror or exc}")
            return

        if path == "/api/auth/me":
            try:
                user = self._current_user()
                self.send_json(
                    200,
                    {"authenticated": bool(user), "user": user, "google_enabled": google_oauth_enabled()},
                    private=True,
                )
            except psycopg2.Error as exc:
                self.send_error_json(503, f"database unavailable: {exc.pgerror or exc}")
            return

        if path == "/api/study/snapshot":
            user = self._current_user()
            if not user:
                self.send_error_json(401, "Sign in to load your synced study workspace.")
                return
            try:
                self.send_json(200, get_study_snapshot(user["id"]), private=True)
            except psycopg2.Error as exc:
                self.send_error_json(503, f"database unavailable: {exc.pgerror or exc}")
            return

        if path == "/api/study/export.md":
            user = self._current_user()
            if not user:
                self.send_error_json(401, "Sign in to export your study notes.")
                return
            md = export_study_markdown(user).encode("utf-8")
            self.send_response(200)
            self.send_header("content-type", "text/markdown; charset=utf-8")
            self.send_header("content-disposition", 'attachment; filename="line-one-study-notes.md"')
            self.send_header("cache-control", "no-store, private")
            self.end_headers()
            if self.command != "HEAD":
                self.wfile.write(md)
            return

        super().do_GET()

    def do_POST(self) -> None:
        parsed = urlparse(self.path)
        path = parsed.path
        try:
            body = self._read_json_body()
        except ValueError as exc:
            self.send_error_json(400, str(exc))
            return

        if path == "/api/auth/register":
            try:
                user, sess_val = register_user(
                    body.get("email", ""),
                    body.get("password", ""),
                    body.get("display_name", ""),
                )
                merge_local_sync(user["id"], body.get("local_sync"))
                snap = get_study_snapshot(user["id"])
                cookie_hdr = format_session_set_cookie(sess_val, secure=self._is_https())
                self.send_json(
                    201,
                    {"authenticated": True, "user": user, "study": snap},
                    private=True,
                    extra_headers=[("Set-Cookie", cookie_hdr)],
                )
            except ValueError as exc:
                self.send_error_json(400, str(exc))
            except psycopg2.Error as exc:
                self.send_error_json(503, f"database unavailable: {exc.pgerror or exc}")
            return

        if path == "/api/auth/login":
            try:
                user, sess_val = login_user(body.get("email", ""), body.get("password", ""))
                merge_local_sync(user["id"], body.get("local_sync"))
                snap = get_study_snapshot(user["id"])
                cookie_hdr = format_session_set_cookie(sess_val, secure=self._is_https())
                self.send_json(
                    200,
                    {"authenticated": True, "user": user, "study": snap},
                    private=True,
                    extra_headers=[("Set-Cookie", cookie_hdr)],
                )
            except ValueError as exc:
                self.send_error_json(401, str(exc))
            except psycopg2.Error as exc:
                self.send_error_json(503, f"database unavailable: {exc.pgerror or exc}")
            return

        if path == "/api/auth/logout":
            raw_cookie = extract_session_cookie(self.headers.get("Cookie"))
            revoke_session(raw_cookie)
            cookie_hdr = format_session_clear_cookie(secure=self._is_https())
            self.send_json(200, {"authenticated": False}, private=True, extra_headers=[("Set-Cookie", cookie_hdr)])
            return

        user = self._current_user()
        if not user:
            self.send_error_json(401, "Sign in required.")
            return

        if path == "/api/study/bookmarks":
            try:
                res = add_bookmark(user["id"], body.get("verse_id", ""), body.get("label", ""))
                self.send_json(201, res, private=True)
            except ValueError as exc:
                self.send_error_json(400, str(exc))
            return

        if path == "/api/study/notes":
            try:
                res = create_note(user["id"], body.get("verse_id", ""), body.get("body", ""), atom_id=body.get("atom_id", ""))
                self.send_json(201, res, private=True)
            except ValueError as exc:
                self.send_error_json(400, str(exc))
            return

        self.send_error_json(404, f"Unknown endpoint: {path}")

    def do_PUT(self) -> None:
        parsed = urlparse(self.path)
        path = parsed.path
        user = self._current_user()
        if not user:
            self.send_error_json(401, "Sign in required.")
            return
        try:
            body = self._read_json_body()
        except ValueError as exc:
            self.send_error_json(400, str(exc))
            return

        if path == "/api/study/state":
            try:
                res = upsert_user_state(user["id"], body)
                self.send_json(200, res, private=True)
            except ValueError as exc:
                self.send_error_json(400, str(exc))
            return

        if path == "/api/study/highlights":
            try:
                res = set_highlight(user["id"], body.get("verse_id", ""), body.get("color", "gold"))
                self.send_json(200, res, private=True)
            except ValueError as exc:
                self.send_error_json(400, str(exc))
            return

        if path.startswith("/api/study/notes/"):
            note_id_s = path.rsplit("/", 1)[-1]
            try:
                res = update_note(user["id"], int(note_id_s), body.get("body", ""))
                self.send_json(200, res, private=True)
            except ValueError as exc:
                self.send_error_json(400, str(exc))
            except KeyError as exc:
                self.send_error_json(404, str(exc))
            return

        self.send_error_json(404, f"Unknown endpoint: {path}")

    def do_DELETE(self) -> None:
        parsed = urlparse(self.path)
        path = parsed.path
        user = self._current_user()
        if not user:
            self.send_error_json(401, "Sign in required.")
            return

        if path.startswith("/api/study/bookmarks/"):
            vid = unquote(path.rsplit("/", 1)[-1])
            self.send_json(200, delete_bookmark(user["id"], vid), private=True)
            return

        if path.startswith("/api/study/highlights/"):
            vid = unquote(path.rsplit("/", 1)[-1])
            self.send_json(200, delete_highlight(user["id"], vid), private=True)
            return

        if path.startswith("/api/study/notes/"):
            try:
                nid = int(path.rsplit("/", 1)[-1])
            except ValueError:
                self.send_error_json(400, "Invalid note id.")
                return
            self.send_json(200, delete_note(user["id"], nid), private=True)
            return

        self.send_error_json(404, f"Unknown endpoint: {path}")

    def log_message(self, fmt: str, *args) -> None:
        sys.stderr.write("%s - - [%s] %s\n" % (self.address_string(), self.log_date_time_string(), fmt % args))


def main() -> None:
    parser = argparse.ArgumentParser(description="Run the Line One public web/API server.")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8783)
    args = parser.parse_args()
    init_auth_schema()
    init_study_schema()
    server = ThreadingHTTPServer((args.host, args.port), LineOneWebHandler)
    print(f"Line One web/API listening on http://{args.host}:{args.port}")
    server.serve_forever()


if __name__ == "__main__":
    raise SystemExit(main())
