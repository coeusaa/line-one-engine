"""Live browser smoke verification for Line One (desktop + mobile Playwright), including Vision, Accounts & Study Sync."""

from __future__ import annotations

import argparse
import json
import sys
import uuid
from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))


def _cleanup_smoke_user(email: str) -> None:
    try:
        from lineone_db import connect

        with connect() as conn, conn.cursor() as cur:
            cur.execute("delete from lineone_users where email = %s", (email,))
            conn.commit()
    except Exception:
        pass


def run(url: str, screenshot_dir: Path | None = None) -> dict:
    console_errors: list[str] = []
    http_errors: list[str] = []
    checks: list[str] = []
    smoke_email = f"smoke_lineone_{uuid.uuid4().hex[:10]}@example.invalid"

    def wire_listeners(page) -> None:
        page.on(
            "console",
            lambda msg: console_errors.append(msg.text)
            if msg.type == "error" and not msg.text.startswith("Failed to load resource:")
            else None,
        )
        page.on(
            "response",
            lambda resp: http_errors.append(f"{resp.status} {resp.url}")
            if resp.status >= 400 and not resp.url.endswith("/favicon.ico")
            else None,
        )

    try:
        with sync_playwright() as p:
            browser = p.chromium.launch()

            # ── DESKTOP (1440x1000) ───────────────────────────────────────────
            desktop = browser.new_context(viewport={"width": 1440, "height": 1000})
            page = desktop.new_page()
            wire_listeners(page)

            resp = page.goto(url, wait_until="networkidle")
            assert resp and resp.ok, f"desktop HTTP failure: {resp}"
            page.locator("#entry-cover .cover-title").wait_for(state="visible")
            assert page.locator("#entry-cover .cover-vision").is_visible(), "Expected Vision section on Cover"
            assert page.locator("#entry-cover .how-card").count() == 4, "Expected 4-step How It Works cards on Cover"
            assert page.locator("#entry-cover .toc-book-btn").count() == 39, "Expected 39 books on Cover TOC"
            assert page.locator("#entry-cover .toc-book-btn").last.get_attribute("data-cover-open-book") == "Mal", "Expected Malachi last in OT order"
            page.locator('#entry-cover [data-canon-order="tanakh"]').click()
            assert page.locator("#entry-cover .toc-book-btn").count() == 39, "Expected 39 books in Tanakh order"
            assert page.locator("#entry-cover .toc-book-btn").last.get_attribute("data-cover-open-book") == "2Chr", "Expected 2 Chronicles last in Tanakh order"
            page.locator('#entry-cover [data-canon-order="ot"]').click()
            checks.append("desktop: Cover shows Vision, 4-step How It Works, and 39-book TOC")

            page.locator('#entry-cover [data-cover-open-book="Gen"]').first.click()
            page.locator("#v-Gen\\.1\\.1 .parallel-stack").wait_for(state="visible")
            assert page.locator("#book-select option").count() == 39, "Expected 39 books"
            assert page.locator(".verse").count() == 31, "Expected 31 verses in Genesis 1"
            mode_order = page.eval_on_selector_all(".mode-bar [data-mode]", "els => els.map(e => e.dataset.mode)")
            assert mode_order == ["parallel", "rootatoms", "lineone", "hebrew", "trace"], f"Unexpected mode tab order: {mode_order}"
            assert "active" in (page.locator('[data-mode="parallel"]').get_attribute("class") or ""), "Expected Parallel as default active mode"
            assert page.locator("#toggle-rootline-wrap").is_visible(), "Expected + Rootline toggle visible in Parallel default"
            assert page.locator("#v-Gen\\.1\\.1 .literal-token").count() == 0, "Expected Rootline OFF by default in Parallel"
            assert page.locator("#quick-legend").is_visible(), "Expected quick legend visible"
            checks.append("desktop: Cover enters Parallel default cleanly (tab order: Parallel | Rootline | English | Hebrew | Trace)")

            # Switch to Rootline (tab #2) for RTL geometry & stacked dual-meaning verification
            page.locator('[data-mode="rootatoms"]').click()
            page.locator("#v-Gen\\.1\\.1 .literal-token").first.wait_for(state="visible")

            # Verify REAL RTL bounding-box geometry on Rootline
            a1_ltr = page.locator("#v-Gen\\.1\\.2 .literal-token").nth(0).bounding_box()
            a2_ltr = page.locator("#v-Gen\\.1\\.2 .literal-token").nth(1).bounding_box()
            assert a1_ltr and a2_ltr and a1_ltr["x"] < a2_ltr["x"], f"LTR geometry wrong: {a1_ltr} vs {a2_ltr}"
            page.locator('[data-order="rtl"]').click()
            a1_rtl = page.locator("#v-Gen\\.1\\.2 .literal-token").nth(0).bounding_box()
            a2_rtl = page.locator("#v-Gen\\.1\\.2 .literal-token").nth(1).bounding_box()
            alast_rtl = page.locator("#v-Gen\\.1\\.2 .literal-token").last.bounding_box()
            assert a1_rtl and a2_rtl and alast_rtl
            assert a1_rtl["x"] > a2_rtl["x"], f"RTL Atom #1 not strictly RIGHT of Atom #2: {a1_rtl} vs {a2_rtl}"
            assert a1_rtl["y"] <= alast_rtl["y"], f"RTL Atom #1 buried below last atom: {a1_rtl} vs {alast_rtl}"
            page.locator('[data-order="ltr"]').click()
            checks.append("desktop: RTL geometry verified (Atom #1 strictly top-right)")

            # Verify stacked dual-meaning close call, hover popover, click swap + Reset
            assert page.locator("#v-Gen\\.1\\.1 .literal-alt").count() >= 2, "Expected stacked dual-meaning chips on Gen 1:1 (skies/heavens + land/earth)"
            assert page.locator("#v-Gen\\.1\\.2 .literal-alt").count() >= 2, "Expected stacked dual-meaning chips on Gen 1:2"
            root_choice = page.locator("#v-Gen\\.1\\.2 .literal-token.has-choices").first
            root_choice.hover()
            page.locator('#sense-popover[aria-hidden="false"] .pop-choice').first.wait_for(state="visible")
            root_choice.click()
            page.locator("#term-panel .choices-box .choice-row").nth(1).wait_for(state="visible")
            alt_btn = page.locator("#term-panel .choices-box .choice-row").nth(1)
            alt_label = alt_btn.get_attribute("data-choose-label") or ""
            alt_btn.click()
            assert page.locator("#v-Gen\\.1\\.2 .literal-token.user-choice").first.is_visible()
            assert alt_label.lower() in page.locator("#v-Gen\\.1\\.2 .literal-token.user-choice .literal-english").first.inner_text().lower()
            assert page.locator("#reset-choices-btn").is_visible()
            page.locator("#reset-choices-btn").click()
            assert page.locator("#v-Gen\\.1\\.2 .literal-token.user-choice").count() == 0
            checks.append("desktop: stacked dual meanings, hover popover, inline swap + Reset verified")

            # Anonymous study actions BEFORE signing in: Bookmark + Highlight (Sage) + Margin Note on Gen 1:2
            page.locator('#v-Gen\\.1\\.2 [data-toggle-bm="Gen.1.2"]').click()
            assert "active-bm" in (page.locator('#v-Gen\\.1\\.2 [data-toggle-bm="Gen.1.2"]').get_attribute("class") or "")
            page.locator('#v-Gen\\.1\\.2 [data-toggle-hl-palette="Gen.1.2"]').click()
            page.locator('#v-Gen\\.1\\.2 [data-set-hl-color="sage"]').click()
            assert "hl-sage" in (page.locator("#v-Gen\\.1\\.2").get_attribute("class") or "")
            page.locator('#v-Gen\\.1\\.2 [data-open-note-composer="Gen.1.2"]').click()
            page.locator('[data-note-input="Gen.1.2"]').fill("Ruach hovering over waters — wind vs spirit.")
            page.locator('[data-note-form="Gen.1.2"] button[type="submit"]').click()
            page.locator("#v-Gen\\.1\\.2 .margin-note-card").first.wait_for(state="visible")
            assert "My Study (3)" in page.locator("#open-study").inner_text()
            checks.append("desktop: anonymous local Bookmark + Sage Highlight + Margin Note work immediately")

            # Create account -> verify automatic local_sync import -> reload page -> verify Postgres persistence!
            page.locator("#open-auth").click()
            page.locator('#auth-modal[aria-hidden="false"]').wait_for(state="visible")
            page.locator('[data-auth-tab="register"]').click()
            page.locator("#auth-name").fill("Smoke Reader")
            page.locator("#auth-email").fill(smoke_email)
            page.locator("#auth-pass").fill("LineOneSmokePass2026!")
            page.locator("#auth-form button[type='submit']").click()
            page.locator("#open-auth.signed-in-btn").wait_for(state="visible")
            assert "Smoke" in page.locator("#open-auth").inner_text()

            # Reload page with fresh state from Postgres (skip hash to verify synced session + My Study)
            page.reload(wait_until="networkidle")
            page.locator("#open-auth.signed-in-btn").wait_for(state="visible")
            page.locator("#open-study").click()
            page.locator('#study-modal[aria-hidden="false"]').wait_for(state="visible")
            assert "Synced to" in page.locator("#study-modal-content").inner_text()
            assert "Bookmarks (1)" in page.locator("#study-modal-content").inner_text()
            assert "Highlights (1)" in page.locator("#study-modal-content").inner_text()
            assert "Notes (1)" in page.locator("#study-modal-content").inner_text()
            page.locator('[data-drawer-tab="notes"]').click()
            assert "Ruach hovering over waters" in page.locator("#study-modal-content").inner_text()
            page.locator('[data-study-jump="Gen.1.2"]').first.click()
            page.locator("#v-Gen\\.1\\.2 .margin-note-card").first.wait_for(state="visible")
            assert "hl-sage" in (page.locator("#v-Gen\\.1\\.2").get_attribute("class") or "")
            checks.append("desktop: Account registration auto-imported local study items & persisted across reload via Postgres")

            # Sign out cleanly
            page.locator("#open-auth").click()
            page.locator("#auth-signout-btn").wait_for(state="visible")
            page.locator("#auth-signout-btn").click()
            page.locator("#open-auth:not(.signed-in-btn)").wait_for(state="visible")
            checks.append("desktop: Sign out clears session cleanly")

            # Verify Vision & Guide modal + English Book lens + Poetry Psalm 23
            page.locator("#open-guide").click()
            assert page.locator("#guide-modal").get_attribute("aria-hidden") == "false"
            assert "Why Line One Exists" in page.locator("#guide-modal").inner_text()
            page.locator("[data-close-guide]").last.click()
            assert page.locator("#toggle-markers-wrap").is_hidden(), "Expected -> cues hidden in Rootline"
            page.locator('[data-mode="lineone"]').click()
            assert page.locator("#toggle-markers-wrap").is_visible(), "Expected -> cues visible in English mode"
            assert "[of]" not in page.locator("#v-Gen\\.1\\.2").inner_text(), "Expected Option 3 plain English without [of] brackets"
            page.locator("#book-select").select_option("Ps")
            page.locator("#chapter-select").select_option("23")
            page.locator("#v-Ps\\.23\\.1 .poetic-stanza").wait_for(state="visible")
            page.locator('[data-mode="parallel"]').click()
            assert page.locator("#toggle-rootline-wrap").is_visible(), "Expected + Rootline toggle visible in Parallel mode"
            assert page.locator("#v-Ps\\.23\\.1 .literal-token").count() == 0, "Expected Rootline OFF by default in Parallel mode"
            page.locator("#toggle-rootline").check()
            assert page.locator("#v-Ps\\.23\\.1 .literal-token").count() > 0, "Expected Rootline visible when + Rootline checked"
            page.locator("#toggle-rootline").uncheck()
            checks.append("desktop: Guide modal, Option 3 plain prose, Psalm 23 poetry, and Parallel (+ Rootline off by default) verified")

            if screenshot_dir:
                screenshot_dir.mkdir(parents=True, exist_ok=True)
                page.screenshot(path=screenshot_dir / "desktop.png", full_page=False)
            desktop.close()

            # ── MOBILE (390x844 phone) ────────────────────────────────────────
            mobile = browser.new_context(
                viewport={"width": 390, "height": 844},
                device_scale_factor=2,
                is_mobile=True,
                has_touch=True,
                reduced_motion="reduce",
            )
            phone = mobile.new_page()
            wire_listeners(phone)

            resp = phone.goto(url, wait_until="networkidle")
            assert resp and resp.ok, f"phone HTTP failure: {resp}"
            phone.locator("#entry-cover .cover-title").wait_for(state="visible")
            assert phone.locator("#entry-cover .cover-vision").is_visible()
            phone.locator('#entry-cover [data-cover-open-book="Gen"]').first.click()
            phone.locator("#v-Gen\\.1\\.1 .parallel-stack").wait_for(state="visible")
            box = phone.locator("#chapter-select").bounding_box()
            assert box and box["y"] < 140, f"Mobile chapter selector buried at y={box}"
            checks.append(f"mobile: Cover enters Parallel default with sticky nav (y={round(box['y'], 1)}px)")

            # Switch to Rootline -> tap chip -> Inspector bottom sheet -> tap '+ Margin note on word'
            phone.locator('[data-mode="rootatoms"]').click()
            phone.locator("#v-Gen\\.1\\.2 .literal-token.has-choices").first.wait_for(state="visible")
            phone.locator("#v-Gen\\.1\\.2 .literal-token.has-choices").first.click()
            assert phone.locator("#detail-modal").get_attribute("aria-hidden") == "false"
            assert phone.locator("#detail-content .choices-box").is_visible()
            phone.locator("#detail-content [data-add-word-note]").click()
            assert phone.locator("#detail-modal").get_attribute("aria-hidden") == "true"
            phone.locator('[data-note-input="Gen.1.2"]').wait_for(state="visible")
            phone.locator('[data-note-input="Gen.1.2"]').fill("Mobile word-anchored note")
            phone.locator('[data-note-form="Gen.1.2"] button[type="submit"]').click()
            phone.locator("#v-Gen\\.1\\.2 .note-atom-tag").wait_for(state="visible")
            checks.append("mobile: Inspector bottom sheet + word-anchored margin note works cleanly")

            if screenshot_dir:
                phone.screenshot(path=screenshot_dir / "mobile.png", full_page=False)
            mobile.close()
            browser.close()
    finally:
        _cleanup_smoke_user(smoke_email)

    assert not console_errors, f"browser console errors: {console_errors}"
    assert not http_errors, f"browser HTTP errors: {http_errors}"
    return {
        "ok": True,
        "checks": checks,
        "console_errors": console_errors,
        "http_errors": http_errors,
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("url", nargs="?", default="https://lineone.ioeval.com/")
    parser.add_argument("--screenshots", type=Path)
    args = parser.parse_args()
    print(json.dumps(run(args.url, args.screenshots), indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
