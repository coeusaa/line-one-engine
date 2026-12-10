#!/usr/bin/env python3
"""Render docs/LINE_ONE_TECHNICAL_EXPOSITION.md into a publication-grade typeset PDF via Chromium Playwright."""

from __future__ import annotations

import html
import re
from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
MD_PATH = ROOT / "docs" / "LINE_ONE_TECHNICAL_EXPOSITION.md"
OUT_PDF = ROOT / "site" / "methodology" / "Line-One-Technical-Exposition.pdf"


def _inline_md(text: str) -> str:
    s = html.escape(text)
    s = re.sub(r"`([^`]+)`", r"<code>\1</code>", s)
    s = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", s)
    s = re.sub(r"\*([^*]+)\*", r"<em>\1</em>", s)
    s = re.sub(r"(https://[^\s<]+)", r'<a href="\1">\1</a>', s)
    return s


def md_to_html_body(md: str) -> str:
    lines = md.splitlines()
    out: list[str] = []
    i = 0
    in_ul = False
    in_ol = False

    def close_lists() -> None:
        nonlocal in_ul, in_ol
        if in_ul:
            out.append("</ul>")
            in_ul = False
        if in_ol:
            out.append("</ol>")
            in_ol = False

    while i < len(lines):
        line = lines[i]
        stripped = line.strip()

        if stripped.startswith("```"):
            close_lists()
            code_lines: list[str] = []
            i += 1
            while i < len(lines) and not lines[i].strip().startswith("```"):
                code_lines.append(lines[i])
                i += 1
            out.append("<pre><code>" + html.escape("\n".join(code_lines)) + "</code></pre>")
            i += 1
            continue

        if stripped.startswith("$$") and stripped.endswith("$$") and len(stripped) > 4:
            close_lists()
            eq = stripped[2:-2].strip()
            eq = (
                eq.replace(r"\forall", "∀")
                .replace(r"\in", "∈")
                .replace(r"\cup", "∪")
                .replace(r"\quad", "  ")
                .replace(r"\cdot", "·")
                .replace(r"\times", "×")
                .replace(r"\le", "≤")
                .replace(r"\ge", "≥")
                .replace(r"\dots", "…")
                .replace(r"\;", " ")
                .replace(r"\!", "")
                .replace(r"\text{", "")
                .replace(r"\mathrm{", "")
                .replace(r"\left(", "(")
                .replace(r"\right)", ")")
                .replace(r"\ln", "ln")
                .replace(r"\log_2", "log₂")
                .replace(r"\exp", "exp")
                .replace(r"\min", "min")
                .replace(r"\max_j", "maxⱼ")
                .replace(r"\sum_{n \in W(w)}", "Σ_{n ∈ W(w)}")
                .replace(r"\sum_{j=1}^{k}", "Σ_{j=1..k}")
                .replace(r"\frac{", "(")
                .replace("}{", ") / (")
                .replace("}", "")
                .replace("{", "")
            )
            out.append('<div class="eq-box">' + html.escape(eq) + "</div>")
            i += 1
            continue

        if stripped.startswith("|") and i + 1 < len(lines) and lines[i + 1].strip().startswith("|"):
            close_lists()
            headers = [c.strip() for c in stripped.strip("|").split("|")]
            i += 2
            rows: list[list[str]] = []
            while i < len(lines) and lines[i].strip().startswith("|"):
                rows.append([c.strip() for c in lines[i].strip().strip("|").split("|")])
                i += 1
            th = "".join(f"<th>{_inline_md(h)}</th>" for h in headers)
            tb = "".join("<tr>" + "".join(f"<td>{_inline_md(c)}</td>" for c in r) + "</tr>" for r in rows)
            out.append(f"<table><thead><tr>{th}</tr></thead><tbody>{tb}</tbody></table>")
            continue

        if not stripped:
            close_lists()
            i += 1
            continue

        if stripped == "---":
            close_lists()
            out.append("<hr>")
            i += 1
            continue

        if stripped.startswith("# "):
            close_lists()
            out.append(f"<h1>{_inline_md(stripped[2:])}</h1>")
            i += 1
            continue
        if stripped.startswith("## "):
            close_lists()
            out.append(f"<h2>{_inline_md(stripped[3:])}</h2>")
            i += 1
            continue
        if stripped.startswith("### "):
            close_lists()
            out.append(f"<h3>{_inline_md(stripped[4:])}</h3>")
            i += 1
            continue

        m_ol = re.match(r"^(\d+)\.\s+(.*)$", stripped)
        if m_ol:
            if in_ul:
                out.append("</ul>")
                in_ul = False
            if not in_ol:
                out.append("<ol>")
                in_ol = True
            out.append(f"<li>{_inline_md(m_ol.group(2))}</li>")
            i += 1
            continue

        if stripped.startswith("- "):
            if in_ol:
                out.append("</ol>")
                in_ol = False
            if not in_ul:
                out.append("<ul>")
                in_ul = True
            out.append(f"<li>{_inline_md(stripped[2:])}</li>")
            i += 1
            continue

        close_lists()
        para = [stripped]
        i += 1
        while i < len(lines) and lines[i].strip() and not lines[i].strip().startswith(("#", "|", "-", "```", "$$", "---")) and not re.match(r"^\d+\.\s+", lines[i].strip()):
            para.append(lines[i].strip())
            i += 1
        out.append("<p>" + _inline_md(" ".join(para)) + "</p>")

    close_lists()
    return "\n".join(out)


def build_pdf() -> Path:
    md_text = MD_PATH.read_text(encoding="utf-8")
    body = md_to_html_body(md_text)
    full_html = f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<style>
  @page {{ size: Letter; margin: 0.78in 0.78in 0.82in 0.78in; }}
  body {{
    font-family: "Iowan Old Style", "Palatino Linotype", Palatino, Georgia, "SBL Hebrew", "Ezra SIL", "DejaVu Serif", serif;
    color: #18181b; font-size: 10.4pt; line-height: 1.52; margin: 0;
  }}
  h1 {{ font-size: 20pt; line-height: 1.2; margin: 0 0 8pt; color: #0f172a; border-bottom: 2px solid #0f766e; padding-bottom: 7pt; }}
  h2 {{ font-size: 13.5pt; color: #0f766e; margin: 16pt 0 6pt; page-break-after: avoid; border-bottom: 0.75pt solid #d6d3cb; padding-bottom: 3pt; }}
  h3 {{ font-size: 11.2pt; color: #18181b; margin: 11pt 0 4pt; page-break-after: avoid; }}
  p {{ margin: 0 0 7.5pt; text-align: left; }}
  ul, ol {{ margin: 4pt 0 9pt; padding-left: 18pt; }}
  li {{ margin-bottom: 4pt; }}
  hr {{ border: none; border-top: 0.75pt solid #d6d3cb; margin: 10pt 0; }}
  code {{ font-family: "DejaVu Sans Mono", ui-monospace, monospace; font-size: 8.6pt; background: #f4f1ea; padding: 1pt 3.5pt; border-radius: 3pt; }}
  pre {{ background: #18181b; color: #f4f4f5; padding: 9pt 11pt; border-radius: 6pt; font-size: 8.4pt; line-height: 1.45; white-space: pre-wrap; page-break-inside: avoid; }}
  pre code {{ background: transparent; color: inherit; padding: 0; font-size: inherit; }}
  .eq-box {{ background: #f7f4ec; border-left: 3pt solid #0f766e; padding: 7pt 11pt; margin: 8pt 0; font-family: "DejaVu Sans Mono", ui-monospace, monospace; font-size: 8.9pt; page-break-inside: avoid; }}
  table {{ width: 100%; border-collapse: collapse; font-size: 8.7pt; line-height: 1.38; margin: 8pt 0 11pt; page-break-inside: auto; }}
  tr {{ page-break-inside: avoid; }}
  th, td {{ border: 0.6pt solid #d6d3cb; padding: 5pt 6.5pt; text-align: left; vertical-align: top; }}
  th {{ background: #edf8f6; color: #0f4c46; font-family: ui-sans-serif, system-ui, sans-serif; font-size: 8pt; text-transform: uppercase; letter-spacing: 0.04em; }}
  a {{ color: #0f766e; text-decoration: none; }}
</style>
</head>
<body>
{body}
</body>
</html>"""

    OUT_PDF.parent.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as p:
        b = p.chromium.launch()
        page = b.new_page()
        page.set_content(full_html, wait_until="load")
        page.pdf(
            path=str(OUT_PDF),
            format="Letter",
            print_background=True,
            display_header_footer=True,
            header_template='<div style="width:100%;font-size:8px;color:#6b6b76;padding:0 54px;display:flex;justify-content:space-between;font-family:sans-serif;"><span>LINE ONE — HEBREW BIBLE (OLD TESTAMENT)</span><span>TECHNICAL MANUAL &amp; ACADEMIC EXPOSITION</span></div>',
            footer_template='<div style="width:100%;font-size:8px;color:#6b6b76;padding:0 54px;display:flex;justify-content:space-between;font-family:sans-serif;"><span>https://lineone.ioeval.com/methodology/ · 0% LLM · 946 SHA-256 Pinned Files</span><span>Page <span class="pageNumber"></span> of <span class="totalPages"></span></span></div>',
            margin={"top": "0.78in", "bottom": "0.82in", "left": "0.72in", "right": "0.72in"},
        )
        b.close()
    print(f"Built PDF: {OUT_PDF} ({OUT_PDF.stat().st_size:,} bytes)")
    return OUT_PDF


if __name__ == "__main__":
    build_pdf()
