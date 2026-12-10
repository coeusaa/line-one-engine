#!/usr/bin/env python3
"""Build Line One Hebrew Bible book/chapter data and sync static web assets."""

from __future__ import annotations

import argparse
import re
import shutil
import unicodedata
import zipfile
from dataclasses import dataclass
from xml.etree import ElementTree as ET

from genesis_engine import build_book_chapter
from scholarly_sources import TANAKH_BOOKS
from hebrew_morph import (
    LEXICAL_POLICY,
    SUFFIX_OBJ,
    SUFFIX_POSS,
    decode_morph_plain,
    normalize_strong_num,
)
from lineone_io import load_json_file, write_json_file
from lineone_paths import DATA_OUT, GENERATED_DATA_OUT, MORPH_ZIP, OVERLAY_PATH, ROOT, SITE, WEB_SRC
from scholarly_sources import get_lexicon, verify_source_manifest

DEFAULT_BOOK = "Gen"
DEFAULT_CHAPTERS = "1-50"

BOOK_TITLES = {
    "Gen": "Genesis", "Exod": "Exodus", "Lev": "Leviticus", "Num": "Numbers", "Deut": "Deuteronomy",
    "Josh": "Joshua", "Judg": "Judges", "Ruth": "Ruth", "1Sam": "1 Samuel", "2Sam": "2 Samuel",
    "1Kgs": "1 Kings", "2Kgs": "2 Kings", "1Chr": "1 Chronicles", "2Chr": "2 Chronicles",
    "Ezra": "Ezra", "Neh": "Nehemiah", "Esth": "Esther", "Job": "Job", "Ps": "Psalms",
    "Prov": "Proverbs", "Eccl": "Ecclesiastes", "Song": "Song of Songs", "Isa": "Isaiah",
    "Jer": "Jeremiah", "Lam": "Lamentations", "Ezek": "Ezekiel", "Dan": "Daniel", "Hos": "Hosea",
    "Joel": "Joel", "Amos": "Amos", "Obad": "Obadiah", "Jonah": "Jonah", "Mic": "Micah",
    "Nah": "Nahum", "Hab": "Habakkuk", "Zeph": "Zephaniah", "Hag": "Haggai", "Zech": "Zechariah",
    "Mal": "Malachi",
}

PREFIX_GLOSSES = {
    "b": "in", "c": "and", "d": "the", "l": "to", "m": "from", "k": "as", "s": "that", "i": "there is",
}

TRANSLITERATION = {
    "א": "ʾ", "ב": "b", "ג": "g", "ד": "d", "ה": "h", "ו": "w", "ז": "z", "ח": "ḥ",
    "ט": "ṭ", "י": "y", "כ": "k", "ך": "k", "ל": "l", "מ": "m", "ם": "m", "נ": "n",
    "ן": "n", "ס": "s", "ע": "ʿ", "פ": "p", "ף": "p", "צ": "ṣ", "ץ": "ṣ", "ק": "q",
    "ר": "r", "ש": "š", "ת": "t",
}

HEBREW_VOWELS = {
    "\u05b0": "ə", "\u05b1": "ĕ", "\u05b2": "ă", "\u05b3": "ŏ", "\u05b4": "i",
    "\u05b5": "ē", "\u05b6": "e", "\u05b7": "a", "\u05b8": "ā", "\u05b9": "ō",
    "\u05ba": "ō", "\u05bb": "u",
}


@dataclass
class Part:
    text: str
    lemma: str
    morph: str
    gloss: str
    display: str
    role: str
    confidence: float
    alternates: list[dict]
    note: str = ""
    senses: list[dict] | None = None
    selection_signals: list[dict] | None = None
    morph_full: str = ""


def _xml_ns(root: ET.Element) -> dict[str, str]:
    if root.tag.startswith("{") and "}" in root.tag:
        return {"osis": root.tag[1:].split("}", 1)[0]}
    return {}


def load_xml(book: str = DEFAULT_BOOK) -> ET.Element:
    if not MORPH_ZIP.exists():
        raise FileNotFoundError(f"Missing morphology archive: {MORPH_ZIP}")
    xml_name = "morphhb-master/wlc/" + book + ".xml"
    with zipfile.ZipFile(MORPH_ZIP) as zf:
        return ET.fromstring(zf.read(xml_name))


def parse_chapters(chapters: str | None, available: list[int]) -> set[int]:
    if not available:
        return set()
    if not chapters or chapters == "all":
        return set(available)
    selected: set[int] = set()
    for part in chapters.split(","):
        part = part.strip()
        if not part:
            continue
        if "-" in part:
            start, end = part.split("-", 1)
            selected.update(range(int(start), int(end) + 1))
        else:
            selected.add(int(part))
    return selected & set(available)


def format_chapter_scope(chapters: set[int]) -> str:
    if not chapters:
        return "no chapters"
    ordered = sorted(chapters)
    if len(ordered) == 1:
        return str(ordered[0])
    ranges = []
    start = prev = ordered[0]
    for chapter in ordered[1:]:
        if chapter == prev + 1:
            prev = chapter
            continue
        ranges.append(f"{start}-{prev}" if start != prev else str(start))
        start = prev = chapter
    ranges.append(f"{start}-{prev}" if start != prev else str(start))
    return ",".join(ranges)


def available_chapters(root: ET.Element, book: str) -> list[int]:
    ns = _xml_ns(root)
    chapters = set()
    xpath = ".//osis:verse" if ns else ".//verse"
    for verse in root.findall(xpath, ns):
        osis_id = verse.attrib.get("osisID", "")
        if osis_id.startswith(f"{book}."):
            parts = osis_id.split(".")
            if len(parts) >= 3:
                chapters.add(int(parts[1]))
    return sorted(chapters)


def empty_overlay() -> dict:
    return {
        "book": "Genesis",
        "scope": "Genesis 1-50",
        "edition": "scholarly-deterministic",
        "method": {
            "status": "deterministic",
            "description": "Multi-authority deterministic structural Hebrew Bible engine (WLC/OSHB + MACULA Westminster Syntax + Tyndale TAHOT/TIPNR + UBS SDBH + Open Scriptures BDB/Strongs).",
            "layers": [],
            "display_rules": [],
        },
        "glosses": {},
        "verses": {},
    }


def load_overlay(use_overlay: bool = True) -> dict:
    if not use_overlay or not OVERLAY_PATH.exists():
        return empty_overlay()
    return load_json_file(OVERLAY_PATH)


def extract_lemma_id(raw: str) -> str:
    match = re.search(r"0*(\d+)", raw or "")
    return match.group(1) if match else raw


def clean_text(text: str) -> str:
    return text.replace("\u200f", "").replace("\u200e", "").strip()


def transliterate_hebrew(text: str) -> str:
    chunks = []
    for char in unicodedata.normalize("NFD", text):
        if char == "/":
            chunks.append("-")
            continue
        if "\u0591" <= char <= "\u05af":
            continue
        if char in HEBREW_VOWELS:
            chunks.append(HEBREW_VOWELS[char])
            continue
        if unicodedata.combining(char):
            continue
        if char in TRANSLITERATION:
            chunks.append(TRANSLITERATION[char])
        elif char.isspace():
            chunks.append(" ")
    return re.sub(r"-+", "-", "".join(chunks)).strip("- ")


def primary_gloss(gloss: str) -> str:
    return gloss.split(" / ", 1)[0].strip()


def parse_parts(word_text: str, lemma: str, morph: str, overlay: dict) -> list[Part]:
    """Deterministic Open Scriptures BDB + OSHB morphology parser for Exodus-Malachi."""
    lex = get_lexicon()
    text_parts = [clean_text(p) for p in word_text.split("/") if p != ""]
    lemma_parts = [p.strip() for p in (lemma or "").split("/") if p.strip()]
    morph_parts = [p.strip() for p in (morph or "").split("/") if p.strip()]
    parts: list[Part] = []

    for idx, text in enumerate(text_parts):
        raw_lemma = lemma_parts[idx] if idx < len(lemma_parts) else (lemma_parts[-1] if lemma_parts else "")
        raw_morph = morph_parts[idx] if idx < len(morph_parts) else (morph_parts[-1] if morph_parts else "")
        prev_morph = morph_parts[idx - 1] if idx > 0 and idx - 1 < len(morph_parts) else ""
        m_code = raw_morph[1:] if raw_morph.startswith("H") and len(raw_morph) > 1 else raw_morph
        prev_code = prev_morph[1:] if prev_morph.startswith("H") and len(prev_morph) > 1 else prev_morph
        morph_info = decode_morph_plain(raw_morph)

        is_suffix = m_code.startswith("Sp") or m_code in ("Sd", "Sh", "Sn")
        snum = normalize_strong_num(raw_lemma)
        lex_entry = None if (raw_lemma in PREFIX_GLOSSES or is_suffix) else lex.lookup(raw_lemma, text)

        if m_code.startswith("Sp"):
            disp = SUFFIX_POSS.get(m_code, "their") if (prev_code.startswith("N") or prev_code.startswith("A")) else SUFFIX_OBJ.get(m_code, "them")
            gloss, role, conf = disp, "suffix", 0.94
            senses = [{"label": disp, "fit": morph_info["full"], "source": "OSHB morphology"}]
            note = morph_info["full"]
        elif m_code == "Sd":
            disp = gloss = "toward"
            role, conf = "suffix", 0.94
            senses = [{"label": "toward", "fit": "Directional -ah suffix", "source": "OSHB morphology"}]
            note = morph_info["full"]
        elif m_code in ("Sh", "Sn"):
            disp = gloss = ""
            role, conf, senses, note = "suffix", 0.95, [], morph_info["full"]
        elif raw_lemma in PREFIX_GLOSSES:
            disp = gloss = PREFIX_GLOSSES[raw_lemma]
            role, conf = "prefix", 0.96
            senses = [{"label": disp, "fit": morph_info["full"], "source": "OSHB prefix"}]
            note = morph_info["full"]
        elif snum == "853" and m_code == "To":
            disp, gloss, role, conf = "→", LEXICAL_POLICY["853"]["gloss"], "marker", 0.96
            senses = [{"label": "→", "fit": LEXICAL_POLICY["853"]["reason"], "source": "Line One structural invariant"}]
            note = LEXICAL_POLICY["853"]["reason"]
        elif snum in LEXICAL_POLICY and snum != "853":
            pol = LEXICAL_POLICY[snum]
            disp, gloss, role, conf = pol["display"], pol["gloss"], "word", 0.84
            senses = [{"label": disp, "fit": pol["reason"], "source": "Line One lexical policy"}]
            if lex_entry:
                for bd in lex_entry.bdb_defs[:4]:
                    if bd.lower() != disp.lower():
                        senses.append({"label": bd, "fit": f"BDB {lex_entry.bdb_id}", "source": "BDB 1906"})
            note = pol["reason"]
        else:
            role = "word"
            bdefs = lex_entry.bdb_defs if lex_entry else []
            prim = (lex_entry.primary_def if lex_entry else "") or (bdefs[0] if bdefs else "") or transliterate_hebrew(text)
            disp = primary_gloss(prim)
            gloss = " / ".join(dict.fromkeys([disp] + bdefs[:3])) if bdefs else disp
            senses = [{"label": disp, "fit": f"Open Scriptures BDB ({lex_entry.bdb_id})" if lex_entry and lex_entry.bdb_id else "Open Scriptures Lexicon", "source": "BDB 1906"}]
            for bd in bdefs[:4]:
                if bd.lower() != disp.lower():
                    senses.append({"label": bd, "fit": f"BDB {lex_entry.bdb_id}", "source": "BDB 1906"})
            note = lex_entry.strong_meaning[:160] if lex_entry and lex_entry.strong_meaning else morph_info["full"]
            conf = 0.86 if lex_entry else 0.72

        alternates = [{"label": s["label"], "fit": s["fit"], "source": s["source"], "confidence": round(max(0.65, conf - i * 0.06), 2)} for i, s in enumerate(senses)]
        signals = [{"signal": "Hebrew morphology", "weight": "high", "assessment": f"{morph_info['full']} (OSHB code: {raw_morph})."}]
        if lex_entry and lex_entry.root_hebrew:
            signals.append({"signal": "Hebrew root (BDB)", "weight": "medium", "assessment": f"Derived from root {lex_entry.root_hebrew} (BDB {lex_entry.bdb_id or 'index'})."})

        parts.append(
            Part(
                text=text, lemma=raw_morph if is_suffix else raw_lemma, morph=raw_morph, gloss=gloss,
                display=disp, role=role, confidence=conf, alternates=alternates, note=note,
                senses=senses, selection_signals=signals, morph_full=morph_info["full"],
            )
        )
    return parts


def word_literal(parts: list[Part]) -> str:
    return " ".join(p.display for p in parts if p.display)


def explain_morph(morph: str) -> str:
    return decode_morph_plain(morph)["short"]


def infer_tags(words: list[dict]) -> list[str]:
    tags = []
    lemma_ids = {extract_lemma_id(part["lemma"]) for item in words for part in item["parts"] if part.get("lemma")}
    if "430" in lemma_ids:
        tags.extend(["ELO-PL", "ELO-MIXED"])
    if "3068" in lemma_ids:
        tags.append("DIV-NAME")
    if "853" in lemma_ids:
        tags.append("OBJ-MARKER")
    tags.append("BDB-LEX")
    return list(dict.fromkeys(tags))


def build_lexicon(verses: list[dict]) -> dict:
    entries: dict[str, dict] = {}
    for verse in verses:
        for item in verse["tokens"]:
            for part in item["parts"]:
                lem_id = extract_lemma_id(part.get("lemma", ""))
                if not lem_id:
                    continue
                entry = entries.setdefault(
                    lem_id,
                    {"lemma_id": lem_id, "glosses": set(), "roles": set(), "morphology": set(), "alternates": {}, "occurrences": []},
                )
                entry["glosses"].add(part.get("gloss", ""))
                entry["roles"].add(part.get("role", ""))
                entry["morphology"].add(part.get("morph_hint") or part.get("morph") or "")
                for alt in part.get("alternates", []):
                    label = alt.get("label", "")
                    if label and label not in entry["alternates"]:
                        entry["alternates"][label] = alt
                entry["occurrences"].append(
                    {"verse": verse["id"], "word_id": item.get("id"), "atom_id": part.get("atom_id"), "hebrew": part.get("text"), "display": part.get("display"), "atom_label": part.get("atom_label")}
                )
    return {
        lem_id: {
            **value,
            "glosses": sorted(g for g in value["glosses"] if g),
            "roles": sorted(r for r in value["roles"] if r),
            "morphology": sorted(m for m in value["morphology"] if m),
            "alternates": list(value["alternates"].values()),
        }
        for lem_id, value in sorted(entries.items())
    }


def build_data(
    use_overlay: bool = True,
    book: str = DEFAULT_BOOK,
    chapters: str | None = DEFAULT_CHAPTERS,
    enrich_usage: bool = False,
) -> dict:
    overlay = load_overlay(use_overlay)
    title = BOOK_TITLES.get(book, book)

    if book in TANAKH_BOOKS:
        manifest_info = verify_source_manifest(strict=True)
        max_ch = int(TANAKH_BOOKS[book]["chapters"])
        chapter_list = list(range(1, max_ch + 1))
        selected_chapters = parse_chapters(chapters, chapter_list)
        verses: list[dict] = []
        for ch in sorted(selected_chapters):
            verses.extend(build_book_chapter(book, ch, overlay=overlay if book == "Gen" else None, use_overlay=use_overlay and book == "Gen"))
        scope = f"{title} {format_chapter_scope(selected_chapters)}"
        source_meta = {
            "engine": "Line One Deterministic Scholarly Tanakh Engine v3.0 (All 39 Books)",
            "manifest_verified_files": manifest_info["checked_files"],
            "authorities": list(manifest_info["sources"].keys()),
        }
    else:
        root = load_xml(book)
        ns = _xml_ns(root)
        chapter_list = available_chapters(root, book)
        selected_chapters = parse_chapters(chapters, chapter_list)
        scope = f"{title} {format_chapter_scope(selected_chapters)}"
        verses = []
        v_xpath = ".//osis:verse" if ns else ".//verse"
        w_xpath = "osis:w" if ns else "w"
        for verse in root.findall(v_xpath, ns):
            osis_id = verse.attrib["osisID"]
            if not osis_id.startswith(f"{book}."):
                continue
            osis_parts = osis_id.split(".")
            if len(osis_parts) < 3:
                continue
            chapter = int(osis_parts[1])
            if chapter not in selected_chapters:
                continue
            number = int(osis_parts[-1])
            words_out = []
            literal_parts = []
            for i, w in enumerate(verse.findall(w_xpath, ns), start=1):
                word_text = clean_text("".join(w.itertext()))
                parts = parse_parts(word_text, w.attrib.get("lemma", ""), w.attrib.get("morph", ""), overlay)
                lit = word_literal(parts)
                literal_parts.append(lit)
                words_out.append(
                    {
                        "index": i, "id": w.attrib.get("id") or f"{osis_id}.{i}",
                        "hebrew": word_text, "transliteration": transliterate_hebrew(word_text),
                        "lemma": w.attrib.get("lemma"), "morph": w.attrib.get("morph"), "literal": lit,
                        "parts": [
                            {
                                "atom_id": f"{w.attrib.get('id') or osis_id}.{part_idx}",
                                "text": p.text, "lemma": p.lemma, "morph": p.morph,
                                "morph_hint": explain_morph(p.morph), "morph_full": p.morph_full,
                                "gloss": p.gloss, "display": p.display, "atom_label": p.display,
                                "role": p.role, "confidence": p.confidence, "alternates": p.alternates,
                                "note": p.note, "senses": p.senses or [], "selection_signals": p.selection_signals or [],
                            }
                            for part_idx, p in enumerate(parts, start=1)
                        ],
                    }
                )
            det_root = " ".join(x for x in literal_parts if x)
            tags = infer_tags(words_out)
            atom_units = [
                {
                    "atom_id": part["atom_id"], "token_id": item["id"], "hebrew": part["text"],
                    "transliteration": transliterate_hebrew(part["text"]), "display": part["display"],
                    "gloss": part["gloss"], "role": part["role"], "lemma": part["lemma"],
                    "morph": part["morph"], "morph_full": part.get("morph_full", ""), "confidence": part["confidence"],
                }
                for item in words_out for part in item["parts"]
            ]
            trace = {
                "atom_units": atom_units,
                "rootline_units": [{"token_id": item["id"], "hebrew": item["hebrew"], "transliteration": item["transliteration"], "literal": item["literal"], "atom_ids": [p["atom_id"] for p in item["parts"]]} for item in words_out],
                "rootline_words": [au["display"] for au in atom_units if au["display"]],
                "amarline_words": [au["display"] for au in atom_units if au["display"]],
                "movement": {"links": [], "additions": [], "summary": {"root_words": len(atom_units), "amarline_words": len(atom_units), "matched": len(atom_units), "moved": 0, "not_explicit": 0, "reader_added_or_inflected": 0}},
                "status": "OSHB + Open Scriptures BDB deterministic lexical layer",
            }
            verses.append(
                {
                    "id": osis_id, "book": book, "book_title": title, "chapter": chapter, "verse": number,
                    "tokens": words_out, "rootline": det_root, "amarline": det_root, "readable": det_root,
                    "transliteration": " ".join(t["transliteration"] for t in words_out if t["transliteration"]),
                    "tags": tags, "translation_status": "bdb-lexical", "trace": trace,
                    "curation_points": [], "review_points": [], "line_one": det_root,
                    "line_one_readable": det_root, "hebrew_order_literal": det_root, "reader_order": det_root, "watch": [],
                }
            )
        source_meta = {"morphology": "Open Scriptures Hebrew Bible / morphhb OSIS XML", "lexicon": "Open Scriptures Brown-Driver-Briggs + Strongs"}

    lexicon = build_lexicon(verses)
    return {
        "book": title, "scope": scope, "book_code": book,
        "available_chapters": chapter_list, "selected_chapters": sorted(selected_chapters),
        "edition": "scholarly-deterministic-v2",
        "build_mode": {"overlay_enabled": use_overlay, "book": book, "chapters": chapters or "all"},
        "source": source_meta, "method": overlay["method"], "lexicon": lexicon, "verses": verses,
    }


def sync_web_assets() -> None:
    """Copy canonical frontend assets (including sub-pages) from web/ into site/."""
    SITE.mkdir(parents=True, exist_ok=True)
    if WEB_SRC.exists():
        for src in sorted(WEB_SRC.rglob("*")):
            if src.is_file():
                rel = src.relative_to(WEB_SRC)
                dest = SITE / rel
                dest.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(src, dest)


def write_site(data: dict, export_data: bool = False) -> None:
    sync_web_assets()
    if export_data:
        write_json_file(DATA_OUT, data)


def write_generated_baseline(book: str = DEFAULT_BOOK, chapters: str | None = "1-2") -> None:
    SITE.mkdir(parents=True, exist_ok=True)
    write_json_file(GENERATED_DATA_OUT, build_data(use_overlay=False, book=book, chapters=chapters))
    print(f"Wrote {GENERATED_DATA_OUT}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Build Line One Hebrew Bible data and sync static site assets.")
    parser.add_argument("--book", default=DEFAULT_BOOK, choices=sorted(BOOK_TITLES))
    parser.add_argument("--chapters", default=DEFAULT_CHAPTERS)
    parser.add_argument("--no-overlay", action="store_true")
    parser.add_argument("--write-generated-baseline", action="store_true")
    parser.add_argument("--export-static", action="store_true")
    parser.add_argument("--skip-global-usage", action="store_true")
    args = parser.parse_args()

    if args.write_generated_baseline:
        data_1_2 = build_data(use_overlay=not args.no_overlay, book="Gen", chapters="1-2")
        write_site(data_1_2, export_data=True)
        write_generated_baseline(book="Gen", chapters="1-2")
        return

    sync_web_assets()
    if args.export_static:
        data = build_data(use_overlay=not args.no_overlay, book=args.book, chapters=args.chapters)
        write_site(data, export_data=True)
        print(f"Wrote {DATA_OUT}")
    else:
        print(f"Synced web assets to {SITE}")


if __name__ == "__main__":
    main()
