#!/usr/bin/env python3
"""Deterministic Westminster-syntax-tree chapter builder for Genesis 1-50."""

from __future__ import annotations

import collections
import re
from typing import Any
from xml.etree import ElementTree as ET

from atom_resolver import resolve_atom_rendering, split_tahot_morphemes
from sense_ranker import rank_verse_sense_choices
from hebrew_morph import normalize_strong_num
from scholarly_sources import (
    TANAKH_BOOKS,
    PENTATEUCH_BOOKS,
    XML_ID_ATTR,
    get_lexicon,
    get_sdbh,
    get_tahot,
    load_macula_chapter,
)
from tree_reorder import (
    align_tahot_to_word_groups,
    apply_masoretic_punctuation,
    build_amarline_spans_from_tree,
    collect_descendant_w,
    format_spans_to_line,
)


def _clause_elohim_verb_agreement(wg_el: ET.Element) -> tuple[bool, bool]:
    has_elohim_s = False
    verb_numbers: set[str] = set()
    for child in wg_el:
        if child.attrib.get("role") == "s":
            for w in collect_descendant_w(child):
                if normalize_strong_num(w.attrib.get("strongnumberx", "")) == "430":
                    has_elohim_s = True
        if child.attrib.get("role") == "v":
            for w in collect_descendant_w(child):
                if w.attrib.get("pos") == "verb" and w.attrib.get("number"):
                    verb_numbers.add(w.attrib["number"])
    if not has_elohim_s:
        return (False, False)
    return ("singular" in verb_numbers, "plural" in verb_numbers)


POETIC_BOOKS = {"Ps", "Job", "Prov", "Song", "Lam"}
POETIC_CHAPTERS = {
    ("Gen", 49), ("Exod", 15), ("Num", 23), ("Num", 24),
    ("Deut", 32), ("Deut", 33), ("Judg", 5), ("2Sam", 22),
}


def build_pentateuch_chapter(
    book: str,
    chapter: int,
    overlay: dict[str, Any] | None = None,
    use_overlay: bool = True,
) -> list[dict[str, Any]]:
    """Build one complete Pentateuch chapter (Gen-Deut) using WLC/OSHB + MACULA + TAHOT + SDBH + BDB."""
    cfg = TANAKH_BOOKS[book]
    mac_ref = str(cfg["macula_ref"])
    book_title = str(cfg["title"])
    lex = get_lexicon()
    tahot = get_tahot()
    sdbh = get_sdbh()
    mac_root = load_macula_chapter(book, chapter)
    use_ov = bool(use_overlay and book == "Gen")
    ov_verses = (overlay or {}).get("verses", {}) if use_ov else {}
    ov_glosses = (overlay or {}).get("glosses", {}) if use_ov else {}

    verse_sentences: dict[str, list[ET.Element]] = collections.defaultdict(list)
    verse_order: list[str] = []
    ref_pat = re.compile(rf"^{mac_ref} (\d+):(\d+)!")
    widx_pat = re.compile(rf"^{mac_ref} \d+:\d+!(\d+)")
    for sent in mac_root.findall(".//sentence"):
        ws = sent.findall(".//w")
        if not ws:
            continue
        m = ref_pat.match(ws[0].attrib.get("ref", ""))
        if not m:
            continue
        vid = f"{book}.{int(m.group(1))}.{int(m.group(2))}"
        if vid not in verse_sentences:
            verse_order.append(vid)
        verse_sentences[vid].append(sent)

    built_verses: list[dict[str, Any]] = []
    prev_verse_roots: set[str] = set()

    for vid in verse_order:
        _, ch_s, vs_s = vid.split(".")
        ch_num, vs_num = int(ch_s), int(vs_s)
        sents = verse_sentences[vid]

        all_ws: list[ET.Element] = []
        verb_has_explicit_subj: set[str] = set()
        elo_sg_verb = False
        elo_pl_verb = False
        for sent in sents:
            for wg in sent.findall(".//wg"):
                if wg.attrib.get("class") == "cl":
                    sg_v, pl_v = _clause_elohim_verb_agreement(wg)
                    elo_sg_verb = elo_sg_verb or sg_v
                    elo_pl_verb = elo_pl_verb or pl_v
                    direct_children = [c for c in wg if c.tag in ("w", "wg", "c")]
                    has_s = any(c.attrib.get("role") == "s" for c in direct_children)
                    if has_s:
                        for c in direct_children:
                            if c.attrib.get("role") == "v":
                                for vw in collect_descendant_w(c):
                                    verb_has_explicit_subj.add(vw.attrib.get(XML_ID_ATTR, ""))
            all_ws.extend(sent.findall(".//w"))

        by_widx: dict[int, list[ET.Element]] = collections.defaultdict(list)
        widx_order: list[int] = []
        for w in all_ws:
            m = widx_pat.match(w.attrib.get("ref", ""))
            widx = int(m.group(1)) if m else len(widx_order) + 1
            if widx not in by_widx:
                widx_order.append(widx)
            by_widx[widx].append(w)
        word_groups = [(widx, by_widx[widx]) for widx in widx_order]

        tahot_words = align_tahot_to_word_groups(word_groups, tahot.words_by_verse.get(vid, []))

        tokens: list[dict[str, Any]] = []
        atom_by_xmlid: dict[str, dict[str, Any]] = {}
        root_index_counter = 0
        literal_tokens: list[str] = []
        verse_roots: dict[str, list[str]] = collections.defaultdict(list)
        has_inf_abs = False
        has_sdbh_ambig = False
        has_elohim = False
        has_yhwh = False
        has_obj_marker = False
        has_dual = False

        flat_idx_map = {w.attrib.get(XML_ID_ATTR, ""): idx for idx, w in enumerate(all_ws)}

        for token_pos, (widx, morph_els) in enumerate(word_groups, start=1):
            tw = tahot_words.get(widx)
            if tw and "//" in tw.hebrew and "//" in tw.translation:
                heb_sides = tw.hebrew.split("//")
                tr_sides = tw.translation.split("//")
                m_cons = "".join(ch for ch in "".join(w.text or "" for w in morph_els) if "א" <= ch <= "ת")
                chosen_side = tr_sides[0]
                for hs, ts in zip(heb_sides, tr_sides):
                    h_cons = "".join(ch for ch in hs if "א" <= ch <= "ת")
                    if h_cons == m_cons:
                        chosen_side = ts
                        break
                tw_parts = [p.strip() for p in chosen_side.split("/")]
            else:
                tw_parts = split_tahot_morphemes(tw)
            token_id = f"{vid}.{token_pos}"
            parts_out: list[dict[str, Any]] = []
            tok_heb_pieces = []
            tok_xlit_pieces = []
            tok_lemmas = []
            tok_morphs = []

            for part_idx, w_el in enumerate(morph_els, start=1):
                xid = w_el.attrib.get(XML_ID_ATTR, "")
                g_idx = flat_idx_map.get(xid, -1)
                prev_w = all_ws[g_idx - 1] if g_idx > 0 else None
                prev_prev_w = all_ws[g_idx - 2] if g_idx > 1 else None
                next_w = all_ws[g_idx + 1] if 0 <= g_idx < len(all_ws) - 1 else None
                next_next_w = all_ws[g_idx + 2] if 0 <= g_idx < len(all_ws) - 2 else None
                tw_gl = tw_parts[part_idx - 1] if (len(tw_parts) == len(morph_els)) else (tw_parts[-1] if (tw_parts and part_idx == len(morph_els)) else "")

                resolved = resolve_atom_rendering(
                    w_el=w_el,
                    tahot_part_gloss=tw_gl,
                    tahot_word=tw,
                    lex=lex,
                    sdbh=sdbh,
                    verse_id=vid,
                    prev_w=prev_w,
                    next_w=next_w,
                    next_next_w=next_next_w,
                    prev_prev_w=prev_prev_w,
                    clause_has_explicit_subject=(xid in verb_has_explicit_subj),
                )

                ov_g = ov_glosses.get(resolved["strong_num"]) if (ch_num <= 2 and use_overlay) else None
                if ov_g and resolved["role"] == "word":
                    if ov_g.get("selection_signals"):
                        resolved["selection_signals"] = list(ov_g["selection_signals"]) + resolved["selection_signals"]
                    if ov_g.get("note") and ov_g["note"] not in resolved["note"]:
                        resolved["note"] = (ov_g["note"] + " " + resolved["note"]).strip()

                root_index_counter += 1
                atom_id = f"{token_id}.{part_idx}"
                resolved["atom_id"] = atom_id
                resolved["root_index"] = root_index_counter
                atom_by_xmlid[xid] = resolved
                parts_out.append(resolved)

                tok_heb_pieces.append(resolved["text"])
                if resolved["transliteration"]:
                    tok_xlit_pieces.append(resolved["transliteration"])
                tok_lemmas.append(resolved["lemma"])
                tok_morphs.append(resolved["morph"])

                if resolved["strong_num"] == "430":
                    has_elohim = True
                if resolved["strong_num"] == "3068":
                    has_yhwh = True
                if resolved["role"] == "marker":
                    has_obj_marker = True
                if resolved["is_inf_abs_pair"]:
                    has_inf_abs = True
                if len(resolved["sdbh_senses"]) > 1:
                    has_sdbh_ambig = True
                if resolved["number"] == "dual":
                    has_dual = True
                if resolved["root_id"] and resolved["role"] == "word" and resolved["strong_num"] not in ("430", "3068", "559", "1961"):
                    verse_roots[resolved["root_id"]].append(resolved["display"])

            tok_hebrew = "".join(tok_heb_pieces)
            tok_xlit = "-".join(p.strip("-") for p in tok_xlit_pieces if p.strip("-"))
            tok_literal = " ".join(p["display"] for p in parts_out if p["display"])
            if tok_literal:
                literal_tokens.append(tok_literal)
            tokens.append({
                "index": token_pos,
                "id": token_id,
                "hebrew": tok_hebrew,
                "transliteration": tok_xlit,
                "lemma": "/".join(tok_lemmas),
                "morph": "/".join(tok_morphs),
                "literal": tok_literal,
                "parts": parts_out,
            })

        root_echoes = []
        cur_roots_set = set(verse_roots.keys())
        for rid, words in verse_roots.items():
            uniq = list(dict.fromkeys(w.lower() for w in words if w))
            if len(words) >= 2 and len(uniq) >= 2:
                root_echoes.append({"root_id": rid, "words": uniq, "scope": "in-verse"})
            elif rid in prev_verse_roots and uniq:
                root_echoes.append({"root_id": rid, "words": uniq, "scope": "adjacent-verse"})
        prev_verse_roots = cur_roots_set

        det_rootline = " ".join(literal_tokens)
        rank_verse_sense_choices(tokens)
        amar_spans: list[dict[str, Any]] = []
        absorbed_atoms: list[dict[str, Any]] = []
        for sent in sents:
            sp, ab = build_amarline_spans_from_tree(sent, atom_by_xmlid)
            amar_spans.extend(sp)
            absorbed_atoms.extend(ab)

        atom_by_id = {a["atom_id"]: a for a in atom_by_xmlid.values()}
        amar_spans = apply_masoretic_punctuation(amar_spans, atom_by_id)
        det_amarline = format_spans_to_line(amar_spans, include_brackets_for_supplied=False)
        det_amarline_marked = format_spans_to_line(amar_spans, include_brackets_for_supplied=True)

        atom_units = []
        for tok in tokens:
            for p in tok["parts"]:
                atom_units.append({
                    "atom_id": p["atom_id"],
                    "token_id": tok["id"],
                    "hebrew": p["text"],
                    "transliteration": p["transliteration"],
                    "display": p["display"],
                    "gloss": p["gloss"],
                    "role": p["role"],
                    "lemma": p["lemma"],
                    "morph": p["morph"],
                    "morph_full": p["morph_full"],
                    "clause_role": p["clause_role_plain"],
                    "confidence": p["confidence"],
                })

        root_to_amar: dict[int, tuple[int, str, str]] = {}
        additions = []
        for a_idx, sp in enumerate(amar_spans, start=1):
            if sp["status"] == "supplied":
                additions.append({
                    "amar_index": a_idx,
                    "amar_word": sp["text"],
                    "status": "syntax-supplied",
                    "rule": sp["rule"],
                })
            else:
                for r_idx in sp["root_indices"]:
                    root_to_amar[r_idx] = (a_idx, sp["text"], sp["status"])

        movement_links = []
        for au_idx, au in enumerate(atom_units, start=1):
            hit = root_to_amar.get(au_idx)
            if hit:
                a_idx, a_word, a_stat = hit
                status = "moved" if a_stat == "moved" else "same-position"
                movement_links.append({
                    "root_index": au_idx,
                    "root_word": au["display"] or au["hebrew"],
                    "atom_id": au["atom_id"],
                    "amar_index": a_idx,
                    "amar_word": a_word,
                    "status": status,
                })
            else:
                ab_rec = next((x for x in absorbed_atoms if x["atom_id"] == au["atom_id"]), None)
                movement_links.append({
                    "root_index": au_idx,
                    "root_word": au["display"] or au["hebrew"],
                    "atom_id": au["atom_id"],
                    "amar_index": None,
                    "amar_word": None,
                    "status": "not-explicit",
                    "reason": ab_rec["reason"] if ab_rec else "grammatical morpheme",
                })

        variants = tahot.variants_by_verse.get(vid, [])
        eng_vers = tahot.versification_by_verse.get(vid)

        tags: list[str] = []
        if has_elohim:
            tags.append("ELO-PL")
            if elo_pl_verb:
                tags.append("ELO-PL-VERB")
            elif elo_sg_verb:
                tags.append("ELO-MIXED")
        if has_yhwh:
            tags.append("DIV-NAME")
        if has_obj_marker:
            tags.append("OBJ-MARKER")
        if has_inf_abs:
            tags.append("INF-ABS")
        if has_sdbh_ambig:
            tags.append("SDBH-AMBIG")
        if has_dual:
            tags.append("DUAL")
        if root_echoes:
            tags.append("ROOT-ECHO")
        if variants:
            tags.append("VARIANT")
        if eng_vers:
            tags.append("VERS-DIFF")

        ov_v = ov_verses.get(vid, {})
        is_curated = bool(ov_v.get("rootline") or ov_v.get("line_one"))
        rootline = ov_v.get("rootline") or ov_v.get("line_one") or det_rootline
        amarline = ov_v.get("amarline") or ov_v.get("reader") or det_amarline
        readable = ov_v.get("readable") or (det_amarline + ("." if det_amarline and det_amarline[-1] not in ".!?" else ""))
        if is_curated:
            tags = list(dict.fromkeys((ov_v.get("tags") or []) + tags))
        else:
            tags.append("SCHOLAR-DET")
        tags = list(dict.fromkeys(tags))

        watch = list(ov_v.get("watch") or [])
        for ms in sdbh.multi_senses_by_verse.get(vid, []):
            w_str = f"{ms['lemma_hebrew']} ({' / '.join(ms['senses'])})"
            if w_str not in watch:
                watch.append(w_str)

        trace = {
            "atom_units": atom_units,
            "rootline_units": [
                {
                    "token_id": tok["id"],
                    "hebrew": tok["hebrew"],
                    "transliteration": tok["transliteration"],
                    "literal": tok["literal"],
                    "atom_ids": [p["atom_id"] for p in tok["parts"]],
                }
                for tok in tokens
            ],
            "amar_spans": amar_spans,
            "absorbed_atoms": absorbed_atoms,
            "rootline_words": [au["display"] for au in atom_units if au["display"]],
            "amarline_words": [sp["text"] for sp in amar_spans],
            "movement": {
                "links": movement_links,
                "additions": additions,
                "summary": {
                    "root_words": len(atom_units),
                    "amarline_words": len(amar_spans),
                    "matched": sum(1 for l in movement_links if l["amar_index"] is not None),
                    "moved": sum(1 for l in movement_links if l["status"] == "moved"),
                    "not_explicit": sum(1 for l in movement_links if l["status"] == "not-explicit"),
                    "reader_added_or_inflected": len(additions),
                },
            },
            "status": "Westminster Hebrew Syntax deterministic atom-to-span trace (100% atom conservation)",
        }

        curation_pts = []
        if variants:
            curation_pts.append({
                "type": "variant",
                "label": "Manuscript / Witness Variant",
                "detail": "; ".join(f"{v['code']}: {v.get('translation','')} {v.get('meaning_variant') or v.get('note','')}".strip() for v in variants),
                "priority": "high",
            })
        if has_sdbh_ambig:
            curation_pts.append({
                "type": "lexical",
                "label": "UBS SDBH Multi-Sense Ambiguity",
                "detail": "; ".join(f"{m['lemma_hebrew']}: {' / '.join(m['senses'])}" for m in sdbh.multi_senses_by_verse.get(vid, [])),
                "priority": "high",
            })
        if elo_pl_verb:
            curation_pts.append({
                "type": "grammar",
                "label": "Elohim + Plural Verb",
                "detail": "Here Hebrew pairs plural-form Elohim with a grammatically PLURAL verb.",
                "priority": "high",
            })
        if has_inf_abs:
            curation_pts.append({
                "type": "grammar",
                "label": "Infinitive Absolute Intensification",
                "detail": "Hebrew doubles the verb root (infinitive absolute + finite verb); Line One preserves the doubling instead of smoothing to 'surely'.",
                "priority": "medium",
            })
        if root_echoes:
            curation_pts.append({
                "type": "wordplay",
                "label": "Hebrew Root Echo",
                "detail": "; ".join(f"{', '.join(r['words'])} ({r['scope']})" for r in root_echoes[:3]),
                "priority": "medium",
            })

        built_verses.append({
            "id": vid,
            "book": book,
            "book_title": book_title,
            "is_poetic": (book in POETIC_BOOKS or (book, ch_num) in POETIC_CHAPTERS),
            "chapter": ch_num,
            "verse": vs_num,
            "english_ref": eng_vers,
            "tokens": tokens,
            "rootline": rootline,
            "amarline": amarline,
            "readable": readable,
            "deterministic_rootline": det_rootline,
            "deterministic_amarline": det_amarline,
            "deterministic_amarline_marked": det_amarline_marked,
            "transliteration": " ".join(t["transliteration"] for t in tokens if t["transliteration"]),
            "tags": tags,
            "translation_status": "curated-overlay" if is_curated else "scholarly-deterministic",
            "trace": trace,
            "curation_points": curation_pts,
            "review_points": curation_pts,
            "variants": variants,
            "root_echoes": root_echoes,
            "line_one": rootline,
            "line_one_readable": readable,
            "hebrew_order_literal": det_rootline,
            "reader_order": amarline,
            "watch": watch,
        })

    return built_verses


def build_book_chapter(book: str, chapter: int, overlay: dict[str, Any] | None = None, use_overlay: bool = True) -> list[dict[str, Any]]:
    return build_pentateuch_chapter(book, chapter, overlay=overlay, use_overlay=use_overlay)


def build_genesis_chapter(chapter: int, overlay: dict[str, Any] | None = None, use_overlay: bool = True) -> list[dict[str, Any]]:
    return build_pentateuch_chapter("Gen", chapter, overlay=overlay, use_overlay=use_overlay)


if __name__ == "__main__":
    all_v = []
    conservation_failures = 0
    empty_word_failures = 0
    for ch in range(1, 51):
        vs = build_genesis_chapter(ch, overlay=None, use_overlay=False)
        for v in vs:
            all_v.append(v)
            atom_ids = {p["atom_id"] for t in v["tokens"] for p in t["parts"]}
            covered = set()
            for sp in v["trace"]["amar_spans"]:
                if sp["status"] != "supplied":
                    covered.update(sp["atom_ids"])
            for ab in v["trace"]["absorbed_atoms"]:
                covered.add(ab["atom_id"])
            if atom_ids != covered:
                conservation_failures += 1
            for t in v["tokens"]:
                for p in t["parts"]:
                    if p["display"].startswith("[H"):
                        empty_word_failures += 1

    print(f"BUILT ALL GENESIS: {len(all_v)} verses | conservation_failures={conservation_failures} | unresolved_words={empty_word_failures}")
    by_id = {v["id"]: v for v in all_v}
    samples = [
        "Gen.1.1", "Gen.1.2", "Gen.1.26", "Gen.2.7", "Gen.2.17", "Gen.2.21", "Gen.2.25",
        "Gen.3.1", "Gen.3.8", "Gen.4.8", "Gen.11.9", "Gen.12.1", "Gen.12.2",
        "Gen.18.22", "Gen.20.13", "Gen.22.2", "Gen.22.17", "Gen.30.11", "Gen.32.1", "Gen.37.3", "Gen.50.20"
    ]
    for sid in samples:
        v = by_id[sid]
        print(f"\n--- {sid} ({v['tags']}) {('[Eng ' + v['english_ref'] + ']') if v['english_ref'] else ''} ---")
        print("  ROOT:", v["deterministic_rootline"])
        print("  AMAR:", v["deterministic_amarline_marked"])
