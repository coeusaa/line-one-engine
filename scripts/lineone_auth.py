#!/usr/bin/env python3
"""Self-contained Postgres reader accounts and HttpOnly cookie sessions for Line One."""

from __future__ import annotations

import base64
import hashlib
import hmac
import os
import re
from datetime import datetime, timedelta, timezone
from http.cookies import SimpleCookie
from typing import Any

import psycopg2
from psycopg2.extras import RealDictCursor

from lineone_db import DEFAULT_DSN, connect

SESSION_COOKIE_NAME = "lineone_sid"
SESSION_TTL_DAYS = 30
SESSION_TTL_SECONDS = SESSION_TTL_DAYS * 24 * 3600
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
SCRYPT_N = 16384
SCRYPT_R = 8
SCRYPT_P = 1
SCRYPT_DKLEN = 32


def init_auth_schema(dsn: str = DEFAULT_DSN) -> None:
    with connect(dsn) as conn, conn.cursor() as cur:
        cur.execute(
            """
            create table if not exists lineone_users (
                id bigserial primary key,
                email text not null unique,
                display_name text not null default '',
                pass_digest text not null,
                created_at timestamptz not null default now(),
                last_login_at timestamptz not null default now()
            );
            create table if not exists lineone_sessions (
                session_hash text primary key,
                user_id bigint not null references lineone_users(id) on delete cascade,
                created_at timestamptz not null default now(),
                last_seen_at timestamptz not null default now(),
                expires_at timestamptz not null
            );
            create index if not exists idx_lineone_sessions_user on lineone_sessions(user_id);
            create index if not exists idx_lineone_sessions_exp on lineone_sessions(expires_at);
            """
        )
        conn.commit()


def google_oauth_enabled() -> bool:
    return bool(
        (os.environ.get("LINEONE_GOOGLE_CLIENT_ID") or "").strip()
        and (os.environ.get("LINEONE_GOOGLE_OAUTH_READY") or "").strip() == "1"
    )


def _normalize_email(email: str) -> str:
    clean = (email or "").strip().lower()
    if not clean or len(clean) > 254 or not EMAIL_RE.match(clean):
        raise ValueError("Please enter a valid email address.")
    return clean


def _validate_passphrase(raw_pass: str) -> str:
    val = str(raw_pass or "")
    if len(val) < 8:
        raise ValueError("Please use at least 8 characters.")
    if len(val) > 128:
        raise ValueError("Passphrase must be 128 characters or fewer.")
    return val


def _hash_passphrase(raw_pass: str) -> str:
    salt = os.urandom(16)
    dk = hashlib.scrypt(
        raw_pass.encode("utf-8"),
        salt=salt,
        n=SCRYPT_N,
        r=SCRYPT_R,
        p=SCRYPT_P,
        dklen=SCRYPT_DKLEN,
    )
    salt_b64 = base64.b64encode(salt).decode("ascii")
    dk_b64 = base64.b64encode(dk).decode("ascii")
    return f"scrypt${SCRYPT_N}${SCRYPT_R}${SCRYPT_P}${salt_b64}${dk_b64}"


def _verify_passphrase(raw_pass: str, stored_digest: str) -> bool:
    try:
        parts = stored_digest.split("$")
        if len(parts) != 6 or parts[0] != "scrypt":
            return False
        n_val, r_val, p_val = int(parts[1]), int(parts[2]), int(parts[3])
        salt = base64.b64decode(parts[4].encode("ascii"))
        expected = base64.b64decode(parts[5].encode("ascii"))
        actual = hashlib.scrypt(
            raw_pass.encode("utf-8"),
            salt=salt,
            n=n_val,
            r=r_val,
            p=p_val,
            dklen=len(expected),
        )
        return hmac.compare_digest(actual, expected)
    except Exception:
        return False


def _new_session_value() -> str:
    return base64.urlsafe_b64encode(os.urandom(32)).decode("ascii").rstrip("=")


def _digest_session(raw_value: str) -> str:
    return hashlib.sha256(raw_value.encode("utf-8")).hexdigest()


def _public_user(row: dict[str, Any]) -> dict[str, Any]:
    created = row.get("created_at")
    return {
        "id": int(row["id"]),
        "email": row["email"],
        "display_name": row.get("display_name") or "",
        "created_at": created.isoformat() if hasattr(created, "isoformat") else str(created or ""),
    }


def _create_session_row(cur, user_id: int) -> str:
    raw_val = _new_session_value()
    sess_hash = _digest_session(raw_val)
    expires_at = datetime.now(timezone.utc) + timedelta(days=SESSION_TTL_DAYS)
    cur.execute("delete from lineone_sessions where expires_at < now()")
    cur.execute(
        """
        insert into lineone_sessions (session_hash, user_id, expires_at)
        values (%s, %s, %s)
        """,
        (sess_hash, user_id, expires_at),
    )
    return raw_val


def register_user(
    email: str,
    raw_pass: str,
    display_name: str = "",
    dsn: str = DEFAULT_DSN,
) -> tuple[dict[str, Any], str]:
    clean_email = _normalize_email(email)
    valid_pass = _validate_passphrase(raw_pass)
    clean_name = (display_name or "").strip()[:80]
    if not clean_name:
        clean_name = clean_email.split("@", 1)[0][:40]
    digest = _hash_passphrase(valid_pass)

    with connect(dsn) as conn, conn.cursor(cursor_factory=RealDictCursor) as cur:
        try:
            cur.execute(
                """
                insert into lineone_users (email, display_name, pass_digest)
                values (%s, %s, %s)
                returning id, email, display_name, created_at
                """,
                (clean_email, clean_name, digest),
            )
            row = cur.fetchone()
            sess_val = _create_session_row(cur, int(row["id"]))
            conn.commit()
        except psycopg2.IntegrityError:
            conn.rollback()
            raise ValueError("An account with that email already exists. Try signing in instead.")
    return _public_user(dict(row)), sess_val


def login_user(
    email: str,
    raw_pass: str,
    dsn: str = DEFAULT_DSN,
) -> tuple[dict[str, Any], str]:
    clean_email = _normalize_email(email)
    val = str(raw_pass or "")
    if not val:
        raise ValueError("Email or passphrase is incorrect.")

    with connect(dsn) as conn, conn.cursor(cursor_factory=RealDictCursor) as cur:
        cur.execute(
            """
            select id, email, display_name, pass_digest, created_at
            from lineone_users
            where email = %s
            """,
            (clean_email,),
        )
        row = cur.fetchone()
        if not row or not _verify_passphrase(val, row["pass_digest"]):
            raise ValueError("Email or passphrase is incorrect.")
        cur.execute("update lineone_users set last_login_at = now() where id = %s", (row["id"],))
        sess_val = _create_session_row(cur, int(row["id"]))
        conn.commit()
    return _public_user(dict(row)), sess_val


def extract_session_cookie(cookie_header: str | None) -> str | None:
    if not cookie_header:
        return None
    jar = SimpleCookie()
    try:
        jar.load(cookie_header)
    except Exception:
        return None
    morsel = jar.get(SESSION_COOKIE_NAME)
    if not morsel:
        return None
    val = (morsel.value or "").strip()
    return val if 16 <= len(val) <= 128 else None


def get_session_user(raw_cookie: str | None, dsn: str = DEFAULT_DSN) -> dict[str, Any] | None:
    if not raw_cookie:
        return None
    sess_hash = _digest_session(raw_cookie)
    with connect(dsn) as conn, conn.cursor(cursor_factory=RealDictCursor) as cur:
        cur.execute(
            """
            select u.id, u.email, u.display_name, u.created_at, s.last_seen_at, s.expires_at
            from lineone_sessions s
            join lineone_users u on u.id = s.user_id
            where s.session_hash = %s and s.expires_at > now()
            """,
            (sess_hash,),
        )
        row = cur.fetchone()
        if not row:
            return None
        now = datetime.now(timezone.utc)
        last_seen = row["last_seen_at"]
        if last_seen and (now - last_seen) > timedelta(hours=24):
            new_exp = now + timedelta(days=SESSION_TTL_DAYS)
            cur.execute(
                "update lineone_sessions set last_seen_at = now(), expires_at = %s where session_hash = %s",
                (new_exp, sess_hash),
            )
            conn.commit()
        return _public_user(dict(row))


def revoke_session(raw_cookie: str | None, dsn: str = DEFAULT_DSN) -> None:
    if not raw_cookie:
        return
    sess_hash = _digest_session(raw_cookie)
    with connect(dsn) as conn, conn.cursor() as cur:
        cur.execute("delete from lineone_sessions where session_hash = %s", (sess_hash,))
        conn.commit()


def format_session_set_cookie(session_value: str, *, secure: bool = False) -> str:
    parts = [
        f"{SESSION_COOKIE_NAME}={session_value}",
        "Path=/",
        "HttpOnly",
        "SameSite=Lax",
        f"Max-Age={SESSION_TTL_SECONDS}",
    ]
    if secure:
        parts.append("Secure")
    return "; ".join(parts)


def format_session_clear_cookie(*, secure: bool = False) -> str:
    parts = [
        f"{SESSION_COOKIE_NAME}=",
        "Path=/",
        "HttpOnly",
        "SameSite=Lax",
        "Max-Age=0",
    ]
    if secure:
        parts.append("Secure")
    return "; ".join(parts)
