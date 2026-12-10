#!/usr/bin/env python3
"""Deterministic Westminster Hebrew Syntax tree rewriter producing atom-traced English spans + Masoretic cantillation punctuation."""

from __future__ import annotations

import re
from typing import Any
from xml.etree import ElementTree as ET

from hebrew_morph import PAST_TO_BASE, to_base_verb
from scholarly_sources import XML_ID_ATTR, strip_niqqud

DEFINITE_LEADERS = {
    "the", "this", "that", "these", "those", "all", "every", "each",
    "my", "your", "his", "her", "its", "our", "their", "whose",
}
STOP_PUNCT_WORDS = {
    "and", "the", "a", "an", "to", "in", "of", "from", "for", "with", "on", "upon",
    "into", "toward", "by", "at", "as", "that", "which", "who", "when", "if", "not",
    "before", "after", "between", "under", "over", "about", "against", "among",
}
CONJ_AFTER_ATNACH = {"and", "for", "but", "or", "that", "because", "so", "yet", "nor", "then", "until"}
PRONOUN_COPULA = {
    "i": "am", "you": "are", "he": "is", "she": "is", "it": "is", "we": "are", "they": "are",
    "this": "is", "that": "is", "these": "are", "those": "are",
}
ORDINALS = {"first", "second", "third", "fourth", "fifth", "sixth", "seventh", "eighth", "ninth", "tenth"}
PHRASAL_PARTICLES = ("apart as holy", "holy", "out", "away", "up", "down", "forth", "back", "off", "in", "over")
COPULA_ALREADY = {"is", "am", "are", "was", "were", "will", "shall", "be", "being", "been", "has", "have", "had", "did", "do", "does", "may", "might", "must", "can", "could", "would", "should"}
OBJ_PRONOUNS = {"me", "you", "him", "her", "it", "us", "them"}


def collect_descendant_w(el: ET.Element) -> list[ET.Element]:
    if el.tag == "w":
        return [el]
    return list(el.findall(".//w"))


def align_tahot_to_word_groups(word_groups: list[tuple[int, list[ET.Element]]], tahot_list: list[Any]) -> dict[int, Any]:
    """Align TAHOT words to MACULA word groups safely even across Ketiv/Qere word-split verses like Gen 30:11."""
    if not tahot_list:
        return {}
    if len(word_groups) == len(tahot_list):
        return {widx: tw for (widx, _), tw in zip(word_groups, tahot_list)}
    aligned: dict[int, Any] = {}
    ti = 0
    for widx, morph_els in word_groups:
        m_cons = strip_niqqud("".join(w.text or "" for w in morph_els))
        best = None
        for look in range(ti, min(len(tahot_list), ti + 3)):
            t_cons = strip_niqqud(tahot_list[look].hebrew)
            if t_cons == m_cons or (m_cons and m_cons in t_cons):
                best = look
                break
        if best is not None:
            aligned[widx] = tahot_list[best]
            if "//" in tahot_list[best].hebrew and strip_niqqud(tahot_list[best].hebrew) != m_cons:
                ti = best
            else:
                ti = best + 1
    return aligned


def _span_starts_definite(spans: list[dict[str, Any]], atom_by_id: dict[str, dict[str, Any]]) -> bool:
    if not spans:
        return False
    first = spans[0]
    first_word = first["text"].strip().split()[0].lower().rstrip(",.;:!?") if first["text"].strip() else ""
    if first_word in DEFINITE_LEADERS:
        return True
    for aid in first.get("atom_ids", []):
        atom = atom_by_id.get(aid)
        if atom and (atom.get("morph", "").startswith("Np") or atom.get("strong_num") in ("3068", "430")):
            return True
    return False


def apply_masoretic_punctuation(
    spans: list[dict[str, Any]],
    atom_by_id: dict[str, dict[str, Any]],
) -> list[dict[str, Any]]:
    """Attach deterministic punctuation derived from Leningrad Codex cantillation accents (Atnach, Zaqef, Segol, Sof Pasuq)."""
    if not spans:
        return spans

    words_since_break = 0
    has_question_open = False
    for sp in spans[:4]:
        for aid in sp.get("atom_ids", []):
            atom = atom_by_id.get(aid)
            if atom and (atom.get("morph") == "Ti" or atom.get("strong_num") in ("4100", "4310", "4069", "349")):
                has_question_open = True
                break

    for i, sp in enumerate(spans):
        txt = sp["text"].strip()
        if not txt:
            continue
        words_since_break += len(txt.split())
        if txt[-1] in ",.;:!?":
            words_since_break = 0
            continue

        is_last = i == len(spans) - 1
        if is_last:
            sp["punct"] = "?" if has_question_open else "."
            sp["punct_source"] = "Hebrew interrogative + Sof Pasuq" if has_question_open else "Masoretic Sof Pasuq (verse end)"
            continue

        low = txt.split()[-1].lower()
        if sp["status"] in ("supplied", "moved") or low in STOP_PUNCT_WORDS or low in DEFINITE_LEADERS:
            continue

        # Never split a verb from an immediately following object or preposition phrase
        is_verb_span = any(
            (atom_by_id.get(aid) or {}).get("morph", "").startswith("V")
            for aid in sp.get("atom_ids", [])
        )
        heb = sp.get("hebrew", "")
        next_sp = spans[i + 1] if i + 1 < len(spans) else None
        next_txt = next_sp["text"].strip() if next_sp else ""
        next_low = next_txt.split()[0].lower().rstrip(",.;:!?") if next_txt else ""
        next_is_obj_or_prep = (
            next_low in OBJ_PRONOUNS
            or next_low in ("the", "this", "that", "these", "those", "my", "your", "his", "her", "our", "their", "a", "an", "all", "every")
            or (next_sp is not None and next_sp["status"] == "supplied")
        )
        next_is_clause_start = next_low in CONJ_AFTER_ATNACH or next_low in ("then", "now", "behold", "behold,", "thus", "therefore", "surely", "indeed", "if", "when", "who", "which", "what", "why", "where", "lest", "so")
        remaining = len(spans) - 1 - i

        if is_verb_span and not next_is_clause_start and next_is_obj_or_prep:
            continue

        if ("\u0591" in heb or "\u05ab" in heb) and words_since_break >= 2 and remaining >= 2:
            sp["poetic_break"] = "atnach" if "\u0591" in heb else "oleh_yored"
        if "\u0591" in heb and words_since_break >= 4 and remaining >= 2:
            if next_is_clause_start:
                sp["punct"] = ","
                sp["punct_source"] = "Masoretic Atnach (U+0591, primary verse divider)"
                words_since_break = 0
            elif not is_verb_span and next_low not in OBJ_PRONOUNS:
                sp["punct"] = ";"
                sp["punct_source"] = "Masoretic Atnach (U+0591, primary verse divider)"
                words_since_break = 0
        elif ("\u0594" in heb or "\u0595" in heb or "\u0592" in heb) and words_since_break >= 5 and remaining >= 2 and next_is_clause_start:
            sp["punct"] = ","
            sp["punct_source"] = "Masoretic Zaqef/Segol disjunctive accent"
            words_since_break = 0

    return spans


def build_amarline_spans_from_tree(
    sentence_el: ET.Element,
    atom_by_xmlid: dict[str, dict[str, Any]],
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Deterministically transform a Westminster Hebrew Syntax tree into atom-traced English spans."""
    absorbed: list[dict[str, Any]] = []
    atom_by_id = {a["atom_id"]: a for a in atom_by_xmlid.values()}

    def absorb_atom(atom: dict[str, Any], reason: str) -> None:
        absorbed.append({
            "atom_id": atom["atom_id"],
            "xml_id": atom["xml_id"],
            "hebrew": atom["text"],
            "root_index": atom["root_index"],
            "display": atom["display"],
            "reason": reason,
        })

    def make_atom_span(xml_id: str, status: str = "same", rule: str = "", text_override: str | None = None) -> list[dict[str, Any]]:
        atom = atom_by_xmlid.get(xml_id)
        if not atom:
            return []
        morph = atom["morph"]
        if morph in ("Sh", "Sn") or (atom["role"] == "marker"):
            reason = (
                "Hebrew definite direct object marker (אֵת) — no English equivalent; toggleable inline."
                if atom["role"] == "marker"
                else f"Hebrew suffix ({atom['morph_full']}) has no separate English word."
            )
            absorb_atom(atom, reason)
            return []
        txt = text_override if text_override is not None else atom["amar_display"]
        if not txt:
            reason = atom["note"] or "Grammatical morpheme absorbed into compound English equivalent."
            absorb_atom(atom, reason)
            return []
        return [{
            "text": txt,
            "atom_ids": [atom["atom_id"]],
            "root_indices": [atom["root_index"]],
            "hebrew": atom["text"],
            "strong_num": atom["strong_num"],
            "root_id": atom.get("root_id", ""),
            "root_hebrew": atom.get("root_hebrew", ""),
            "status": status,
            "rule": rule,
        }]

    def make_supplied(text: str, reason: str, anchor_atom_id: str = "") -> dict[str, Any]:
        return {
            "text": text,
            "atom_ids": [anchor_atom_id] if anchor_atom_id else [],
            "root_indices": [],
            "hebrew": "",
            "strong_num": "",
            "status": "supplied",
            "rule": reason,
        }

    def mark_moved(spans: list[dict[str, Any]], rule: str) -> list[dict[str, Any]]:
        out = []
        for sp in spans:
            if sp["status"] == "same":
                sp = {**sp, "status": "moved", "rule": rule}
            elif sp["status"] == "moved" and rule not in sp.get("rule", ""):
                sp = {**sp, "rule": f"{sp['rule']}; {rule}"}
            out.append(sp)
        return out

    def is_poss_suffix_node(el: ET.Element) -> bool:
        return el.tag == "w" and el.attrib.get("morph", "").startswith("Sp") and el.attrib.get("role", "") != "o"

    def is_det_article_node(el: ET.Element) -> bool:
        return el.tag == "w" and (el.attrib.get("type") == "definite article" or el.attrib.get("morph") == "Td")

    def is_dir_he_node(el: ET.Element) -> bool:
        return el.tag == "w" and (el.attrib.get("morph") == "Sd" or el.attrib.get("type") == "directional he")

    def is_demonstrative_node(el: ET.Element) -> bool:
        ws = collect_descendant_w(el)
        return any(w.attrib.get("type") == "demonstrative" or w.attrib.get("morph", "").startswith("Pd") for w in ws)

    def apply_english_negation(neg_span: dict[str, Any], verb_spans: list[dict[str, Any]]) -> list[dict[str, Any]]:
        if not verb_spans:
            return [neg_span]
        v0 = verb_spans[0]
        vtxt = v0["text"].strip()
        m = re.match(r"^(I|you|he|she|it|we|they)\s+(will|shall|may|can|must|would|should|could|did|do|does|has|have|had|were|was|are|is|am)\s+(.+)$", vtxt, re.I)
        if m:
            subj, aux, rest = m.groups()
            merged = {
                **v0,
                "text": f"{subj} {aux} not {rest}",
                "atom_ids": neg_span["atom_ids"] + v0["atom_ids"],
                "root_indices": neg_span["root_indices"] + v0["root_indices"],
                "hebrew": (neg_span["hebrew"] + " " + v0["hebrew"]).strip(),
                "status": "moved",
                "rule": "English auxiliary negation order (Hebrew lo/al + verb)",
            }
            return [merged] + verb_spans[1:]
        m2 = re.match(r"^(will|shall|may|can|must|would|should|could|did|do|does|has|have|had|were|was|are|is|am)\s+(.+)$", vtxt, re.I)
        if m2:
            aux, rest = m2.groups()
            merged = {
                **v0,
                "text": f"{aux} not {rest}",
                "atom_ids": neg_span["atom_ids"] + v0["atom_ids"],
                "root_indices": neg_span["root_indices"] + v0["root_indices"],
                "hebrew": (neg_span["hebrew"] + " " + v0["hebrew"]).strip(),
                "status": "moved",
                "rule": "English auxiliary negation order (Hebrew lo/al + verb)",
            }
            return [merged] + verb_spans[1:]
        m3 = re.match(r"^(I|you|he|she|it|we|they)\s+([a-z]+)(.*)$", vtxt, re.I)
        if m3:
            subj, verb_w, tail = m3.groups()
            vlow = verb_w.lower()
            if vlow in PAST_TO_BASE or (vlow.endswith("ed") and len(vlow) > 4):
                base = to_base_verb(vlow)
                merged = {
                    **v0,
                    "text": f"{subj} did not {base}{tail}",
                    "atom_ids": neg_span["atom_ids"] + v0["atom_ids"],
                    "root_indices": neg_span["root_indices"] + v0["root_indices"],
                    "hebrew": (neg_span["hebrew"] + " " + v0["hebrew"]).strip(),
                    "status": "moved",
                    "rule": "English do/did-support negation order (Hebrew lo/al + verb)",
                }
                return [merged] + verb_spans[1:]
            if subj.lower() in ("he", "she", "it") and vlow.endswith("s") and len(vlow) > 3 and not vlow.endswith(("is", "was", "has", "does", "ss")):
                base3 = vlow[:-2] if vlow.endswith(("ches", "shes", "xes", "zes", "oes")) else (vlow[:-3] + "y" if vlow.endswith("ies") else vlow[:-1])
                merged = {
                    **v0,
                    "text": f"{subj} does not {base3}{tail}",
                    "atom_ids": neg_span["atom_ids"] + v0["atom_ids"],
                    "root_indices": neg_span["root_indices"] + v0["root_indices"],
                    "hebrew": (neg_span["hebrew"] + " " + v0["hebrew"]).strip(),
                    "status": "moved",
                    "rule": "English does-support negation order (Hebrew lo + present verb)",
                }
                return [merged] + verb_spans[1:]
            if subj.lower() == "you" and vlow == "be":
                merged = {
                    **v0,
                    "text": f"do not be{tail}",
                    "atom_ids": neg_span["atom_ids"] + v0["atom_ids"],
                    "root_indices": neg_span["root_indices"] + v0["root_indices"],
                    "hebrew": (neg_span["hebrew"] + " " + v0["hebrew"]).strip(),
                    "status": "moved",
                    "rule": "English imperative/jussive negation order (Hebrew al + verb)",
                }
                return [merged] + verb_spans[1:]
            if vlow.isalpha() and vlow not in ("is", "am", "are", "was", "were", "will", "shall", "may", "might", "must", "can", "could", "should", "would", "has", "have", "had", "did", "do", "does"):
                if subj.lower() == "you":
                    neg_phrase = f"do not {vlow}{tail}"
                else:
                    aux = "does" if subj.lower() in ("he", "she", "it") else "do"
                    neg_phrase = f"{subj} {aux} not {vlow}{tail}"
                merged = {
                    **v0,
                    "text": neg_phrase,
                    "atom_ids": neg_span["atom_ids"] + v0["atom_ids"],
                    "root_indices": neg_span["root_indices"] + v0["root_indices"],
                    "hebrew": (neg_span["hebrew"] + " " + v0["hebrew"]).strip(),
                    "status": "moved",
                    "rule": "English do-support negation order (Hebrew lo/al + verb)",
                }
                return [merged] + verb_spans[1:]
            if False:
                aux = "does" if subj.lower() in ("he", "she", "it") else "do"
                merged = {
                    **v0,
                    "text": f"{subj} {aux} not {vlow}{tail}",
                    "atom_ids": neg_span["atom_ids"] + v0["atom_ids"],
                    "root_indices": neg_span["root_indices"] + v0["root_indices"],
                    "hebrew": (neg_span["hebrew"] + " " + v0["hebrew"]).strip(),
                    "status": "moved",
                    "rule": "English do-support negation order (Hebrew lo/al + verb)",
                }
                return [merged] + verb_spans[1:]
        m4 = re.match(r"^([a-z]+)(.*)$", vtxt, re.I)
        if m4:
            verb_w, tail = m4.groups()
            vlow = verb_w.lower()
            if vlow in PAST_TO_BASE and vlow not in ("was", "were", "did", "had"):
                base = to_base_verb(vlow)
                merged = {
                    **v0,
                    "text": f"did not {base}{tail}",
                    "atom_ids": neg_span["atom_ids"] + v0["atom_ids"],
                    "root_indices": neg_span["root_indices"] + v0["root_indices"],
                    "hebrew": (neg_span["hebrew"] + " " + v0["hebrew"]).strip(),
                    "status": "moved",
                    "rule": "English did-support negation order (Hebrew lo + perfect verb)",
                }
                return [merged] + verb_spans[1:]
        return [neg_span] + verb_spans

    def walk(el: ET.Element, suppress_leading_det: bool = False) -> list[dict[str, Any]]:
        if el.tag == "w":
            xid = el.attrib.get(XML_ID_ATTR, "")
            if suppress_leading_det and is_det_article_node(el):
                atom = atom_by_xmlid.get(xid)
                if atom:
                    absorb_atom(atom, "Hebrew repeats the definite article ('the') on attributive adjectives/demonstratives; English states it once.")
                return []
            return make_atom_span(xid)

        if el.tag == "c":
            ws = [c for c in el if c.tag in ("w", "wg", "c")]
            raw_spans: list[dict[str, Any]] = []
            for c in ws:
                raw_spans.extend(walk(c))
            if len(raw_spans) >= 2:
                texts = [s["text"].strip() for s in raw_spans]
                if len(set(t.lower() for t in texts)) == 1:
                    return [{
                        "text": raw_spans[0]["text"],
                        "atom_ids": [aid for s in raw_spans for aid in s["atom_ids"]],
                        "root_indices": [ri for s in raw_spans for ri in s["root_indices"]],
                        "hebrew": " ".join(s["hebrew"] for s in raw_spans if s["hebrew"]),
                        "strong_num": raw_spans[0].get("strong_num", ""),
                        "status": "same",
                        "rule": "Compound Hebrew proper name",
                    }]
            return raw_spans

        if el.tag != "wg":
            return []

        cls = el.attrib.get("class", "")
        rule = el.attrib.get("rule", "")
        children = [c for c in el if c.tag in ("w", "wg", "c")]
        if not children:
            return []

        # Directional -ah (Sd): absorb redundant 'toward' on שָׁמָּה (8033 'there')
        if len(children) == 2 and is_det_article_node(children[1]):
            return mark_moved(walk(children[1]), "Biblical Aramaic emphatic-state suffix → English pre-nominal article") + walk(children[0])

        if len(children) == 2 and is_dir_he_node(children[1]):
            base_ws = collect_descendant_w(children[0])
            if len(base_ws) == 1 and base_ws[0].attrib.get("strongnumberx", "").lstrip("0") == "8033":
                xid = children[1].attrib.get(XML_ID_ATTR, "")
                atom = atom_by_xmlid.get(xid)
                if atom:
                    absorb_atom(atom, "Directional -ah on Hebrew sham ('there') implies motion to that place without needing 'toward there'.")
                return walk(children[0])
            dir_spans = mark_moved(walk(children[1]), "Hebrew directional -ah suffix → pre-nominal English 'toward'")
            return dir_spans + walk(children[0])

        # Construct NPofNP (also handles definite construct [the] + [of])
        if cls == "np" and rule == "NPofNP" and len(children) == 2:
            left, right = children[0], children[1]
            if is_poss_suffix_node(right):
                left_ws = collect_descendant_w(left)
                if len(left_ws) == 1 and left_ws[0].attrib.get("type") == "cardinal number":
                    l_spans = walk(left)
                    r_spans = walk(right)
                    anchor = l_spans[-1]["atom_ids"][0] if l_spans and l_spans[-1]["atom_ids"] else ""
                    return l_spans + [make_supplied("of", "Hebrew numeral + pronominal suffix ('two-of-them')", anchor)] + r_spans
                l_spans = walk(left)
                r_spans = walk(right)
                l_low = l_spans[0]["text"].strip().lower() if l_spans else ""
                if l_low == "corresponding to":
                    return l_spans + r_spans
                if l_low.startswith(("those who ", "one who ", "the one who ", "all who ")):
                    poss_to_obj = {"my": "me", "your": "you", "his": "him", "her": "her", "its": "it", "our": "us", "their": "them"}
                    r_fixed = [
                        {**sp, "text": poss_to_obj.get(sp["text"].strip().lower(), sp["text"])}
                        for sp in r_spans
                    ]
                    return l_spans + r_fixed
                return mark_moved(r_spans, "Hebrew suffixed possessive → pre-nominal English possessive") + l_spans
            l_spans = walk(left)
            r_spans = walk(right)
            anchor = l_spans[-1]["atom_ids"][0] if l_spans and l_spans[-1]["atom_ids"] else ""
            needs_of = bool(l_spans and r_spans)
            if l_spans and l_spans[-1]["text"].lower().endswith("of"):
                needs_of = False
            if r_spans and r_spans[0]["text"].lower() == "of":
                needs_of = False

            prefix_the: list[dict[str, Any]] = []
            left_ws = collect_descendant_w(left)
            left_is_construct = bool(left_ws and left_ws[-1].attrib.get("state") == "construct" and left_ws[-1].attrib.get("pos") == "noun")
            if needs_of and left_is_construct and not _span_starts_definite(l_spans, atom_by_id) and _span_starts_definite(r_spans, atom_by_id):
                first_anchor = l_spans[0]["atom_ids"][0] if l_spans[0].get("atom_ids") else anchor
                prefix_the = [make_supplied("the", "Hebrew construct noun inherits definiteness from its definite possessor", first_anchor)]

            if needs_of:
                return prefix_the + l_spans + [make_supplied("of", "Hebrew construct state (semikhut) encodes 'of' via noun form", anchor)] + r_spans
            return prefix_the + l_spans + r_spans

        # Construct noun followed directly by infinitive construct clause (e.g. בְּיוֹם אֲכָלְךָ -> in [the] day [of] your eating)
        if cls == "np" and len(children) == 2:
            left_ws = collect_descendant_w(children[0])
            right_ws = collect_descendant_w(children[1])
            if (
                left_ws and left_ws[-1].attrib.get("state") == "construct" and left_ws[-1].attrib.get("pos") == "noun"
                and right_ws and right_ws[0].attrib.get("type") == "infinitive construct"
            ):
                l_spans = walk(children[0])
                r_spans = walk(children[1])
                anchor = l_spans[-1]["atom_ids"][0] if l_spans and l_spans[-1]["atom_ids"] else ""
                prefix_the = []
                if l_spans and not _span_starts_definite(l_spans, atom_by_id) and _span_starts_definite(r_spans, atom_by_id):
                    prefix_the = [make_supplied("the", "Hebrew construct noun inherits definiteness from following definite infinitive clause", anchor)]
                if l_spans and r_spans:
                    return prefix_the + l_spans + [make_supplied("of", "Hebrew construct noun + infinitive construct ('day of your eating')", anchor)] + r_spans

        if cls == "np" and rule == "NumpNP" and len(children) == 2:
            left_ws = collect_descendant_w(children[0])
            right_has_det = children[1].tag == "wg" and children[1].attrib.get("rule") == "DetNP"
            if right_has_det and left_ws and (left_ws[-1].attrib.get("state") == "construct" or (left_ws[-1].attrib.get("english") or "").lower() == "one"):
                l_spans = walk(children[0])
                r_spans = walk(children[1])
                anchor = l_spans[-1]["atom_ids"][0] if l_spans and l_spans[-1]["atom_ids"] else ""
                if l_spans and r_spans:
                    return l_spans + [make_supplied("of", "Hebrew partitive construct numeral ('one of the ...')", anchor)] + r_spans
                return l_spans + r_spans

        if cls == "np" and rule == "NpAdjp" and len(children) == 2:
            noun_node, adj_node = children[0], children[1]
            adj_ws = collect_descendant_w(adj_node)
            if len(adj_ws) <= 3 and not any(w.attrib.get("pos") in ("verb", "preposition") for w in adj_ws):
                is_dem = is_demonstrative_node(adj_node)
                noun_has_det = noun_node.tag == "wg" and noun_node.attrib.get("rule") == "DetNP"
                if noun_has_det and len(list(noun_node)) == 2 and is_det_article_node(list(noun_node)[0]):
                    if is_dem:
                        walk(list(noun_node)[0], suppress_leading_det=True)
                        adj_spans = mark_moved(walk(adj_node, suppress_leading_det=True), "Hebrew post-nominal demonstrative → English pre-nominal demonstrative")
                        return adj_spans + walk(list(noun_node)[1])
                    det_spans = walk(list(noun_node)[0])
                    adj_spans = mark_moved(walk(adj_node, suppress_leading_det=True), "Hebrew post-nominal adjective → English pre-nominal adjective")
                    return det_spans + adj_spans + walk(list(noun_node)[1])
                if is_dem:
                    return mark_moved(walk(adj_node, suppress_leading_det=True), "Hebrew post-nominal demonstrative → English pre-nominal demonstrative") + walk(noun_node)
                return mark_moved(walk(adj_node, suppress_leading_det=True), "Hebrew post-nominal adjective → English pre-nominal adjective") + walk(noun_node)

        if cls == "np" and rule == "DetNP" and len(children) == 2 and is_det_article_node(children[0]):
            if suppress_leading_det:
                walk(children[0], suppress_leading_det=True)
                return walk(children[1], suppress_leading_det=True)
            rest_spans = walk(children[1])
            if rest_spans and rest_spans[0]["text"].lower() in ("this", "that", "these", "those"):
                walk(children[0], suppress_leading_det=True)
                return rest_spans
            if rest_spans and rest_spans[0]["text"].lower() == "toward":
                return [rest_spans[0]] + walk(children[0]) + rest_spans[1:]
            return walk(children[0]) + rest_spans

        if len(children) == 2 and children[0].tag == "w" and children[0].attrib.get("type") in ("participle active", "participle passive") and is_poss_suffix_node(children[1]):
            p_spans = walk(children[0])
            s_spans = walk(children[1])
            p_low = p_spans[0]["text"].strip().lower() if p_spans else ""
            if p_low.startswith(("those who ", "one who ", "the one who ", "all who ")):
                return p_spans + s_spans
            return mark_moved(s_spans, "Hebrew suffixed possessive on participle → pre-nominal possessive") + p_spans

        if cls == "cl" and len(children) == 2 and children[0].tag == "w" and children[0].attrib.get("type") == "infinitive construct" and children[1].attrib.get("role") == "s":
            return mark_moved(walk(children[1]), "Hebrew infinitive subject suffix → English pre-verbal subject") + walk(children[0])

        if len(children) == 2 and children[0].tag == "w" and children[0].attrib.get("pos") == "adverb" and children[1].tag == "w" and children[1].attrib.get("morph", "").startswith("Sp"):
            return mark_moved(walk(children[1]), "Hebrew pronominal suffix on adverb → English subject pronoun") + walk(children[0])

        if cls == "cl":
            v_idx = next((i for i, c in enumerate(children) if c.attrib.get("role") == "v"), None)
            s_idx = next((i for i, c in enumerate(children) if c.attrib.get("role") == "s"), None)
            p_idx = next((i for i, c in enumerate(children) if c.attrib.get("role") == "p"), None)

            is_existential_hayah = False
            if v_idx is not None and s_idx is not None and v_idx < s_idx:
                v_ws_check = collect_descendant_w(children[v_idx])
                if len(v_ws_check) == 1 and v_ws_check[0].attrib.get("strongnumberx", "").lstrip("0") == "1961":
                    v_atom_chk = atom_by_xmlid.get(v_ws_check[0].attrib.get(XML_ID_ATTR, ""))
                    v_low_chk = (v_atom_chk.get("amar_display", "").lower() if v_atom_chk else "")
                    if v_low_chk in ("let it be", "let there be", "there was", "there were", "there will be", "let them be"):
                        is_existential_hayah = True
            if v_idx is not None and s_idx is not None and v_idx < s_idx and is_existential_hayah:
                out = []
                for c in children[:v_idx]:
                    out.extend(walk(c))
                v_sp = walk(children[v_idx])
                if v_sp and v_sp[0]["text"].strip().lower() in ("let it be", "let them be"):
                    v_sp[0] = {**v_sp[0], "text": "let there be"}
                out.extend(v_sp)
                for c in children[v_idx + 1:]:
                    out.extend(walk(c))
                return out

            if v_idx is not None and s_idx is not None and v_idx < s_idx:
                v_start = v_idx
                while v_start > 0 and children[v_start - 1].tag == "w" and (
                    children[v_start - 1].attrib.get("type") in ("negative", "infinitive absolute")
                    or children[v_start - 1].attrib.get("morph") == "Tn"
                ):
                    v_start -= 1
                prefix_children = children[:v_start]
                verb_group = children[v_start:s_idx]
                subj_child = children[s_idx]
                suffix_children = children[s_idx + 1:]

                out: list[dict[str, Any]] = []
                for c in prefix_children:
                    out.extend(walk(c))
                out.extend(mark_moved(walk(subj_child), f"Westminster clause {rule or 'V-S'} → English Subject-Verb order"))
                for c in verb_group:
                    out.extend(walk(c))
                for c in suffix_children:
                    out.extend(walk(c))
                return out

            # Verbless nominal clause P-S with final pronoun ('my brother he' -> 'he [is] my brother')
            if v_idx is None and p_idx is not None and s_idx is not None and p_idx < s_idx:
                subj_ws = collect_descendant_w(children[s_idx])
                if len(subj_ws) == 1 and subj_ws[0].attrib.get("pos") == "pronoun" and subj_ws[0].attrib.get("type") == "personal":
                    out = []
                    for c in children[:p_idx]:
                        out.extend(walk(c))
                    s_spans = mark_moved(walk(children[s_idx]), "Westminster verbless clause P-S → English S [is] P order")
                    p_spans = []
                    for c in children[p_idx:s_idx]:
                        p_spans.extend(walk(c))
                    pron_low = s_spans[0]["text"].strip().lower() if s_spans else ""
                    p_first = p_spans[0]["text"].strip().split()[0].lower() if p_spans and p_spans[0]["text"].strip() else ""
                    cop = PRONOUN_COPULA.get(pron_low, "is")
                    anchor = s_spans[0]["atom_ids"][0] if s_spans and s_spans[0].get("atom_ids") else ""
                    out.extend(s_spans)
                    if p_first not in COPULA_ALREADY:
                        out.append(make_supplied(cop, "Hebrew verbless nominal clause implies copula (is/are)", anchor))
                    out.extend(p_spans)
                    for c in children[s_idx + 1:]:
                        out.extend(walk(c))
                    return out

            # Verbless nominal clause S-P when subject is personal/demonstrative pronoun ('I [am] YHWH', 'These [are] [the] generations')
            if v_idx is None and s_idx is not None and p_idx is not None and s_idx < p_idx:
                subj_ws = collect_descendant_w(children[s_idx])
                if len(subj_ws) == 1 and subj_ws[0].attrib.get("pos") == "pronoun" and subj_ws[0].attrib.get("type") in ("personal", "demonstrative"):
                    out = []
                    for c in children[:s_idx]:
                        out.extend(walk(c))
                    s_spans = walk(children[s_idx])
                    mid_spans = []
                    for c in children[s_idx + 1:p_idx]:
                        mid_spans.extend(walk(c))
                    p_spans = walk(children[p_idx])
                    pron_low = s_spans[0]["text"].strip().lower() if s_spans else ""
                    next_first = (mid_spans + p_spans)[0]["text"].strip().split()[0].lower() if (mid_spans + p_spans) and (mid_spans + p_spans)[0]["text"].strip() else ""
                    cop = PRONOUN_COPULA.get(pron_low)
                    out.extend(s_spans)
                    if cop and next_first not in COPULA_ALREADY:
                        anchor = s_spans[0]["atom_ids"][0] if s_spans and s_spans[0].get("atom_ids") else ""
                        out.append(make_supplied(cop, "Hebrew verbless nominal clause implies copula (am/is/are)", anchor))
                    out.extend(mid_spans)
                    out.extend(p_spans)
                    for c in children[p_idx + 1:]:
                        out.extend(walk(c))
                    return out

            if v_idx is not None and v_idx > 0 and children[v_idx - 1].tag == "w" and (
                children[v_idx - 1].attrib.get("type") == "negative" or children[v_idx - 1].attrib.get("morph") == "Tn"
            ):
                out = []
                for c in children[:v_idx - 1]:
                    out.extend(walk(c))
                neg_spans = walk(children[v_idx - 1])
                v_spans = walk(children[v_idx])
                if len(neg_spans) == 1 and neg_spans[0]["text"].lower() == "not":
                    out.extend(apply_english_negation(neg_spans[0], v_spans))
                else:
                    out.extend(neg_spans)
                    out.extend(v_spans)
                for c in children[v_idx + 1:]:
                    out.extend(walk(c))
                return out

        out = []
        for c in children:
            out.extend(walk(c))
        return out

    rendered: list[dict[str, Any]] = []
    for child in sentence_el:
        if child.tag in ("wg", "w", "c"):
            rendered.extend(walk(child))

    # Post-pass 1: causative/Hiphil verb + direct object pronoun ('caused to wander me' -> 'caused me to wander')
    fixed_hiphil: list[dict[str, Any]] = []
    idx = 0
    while idx < len(rendered):
        sp = rendered[idx]
        if idx + 1 < len(rendered):
            nxt = rendered[idx + 1]
            m_caus = re.match(
                r"^((?:(?:I|you|he|she|it|we|they)\s+)?(?:(?:will|shall|have|has|had|should|would|may|might|can|could|did|do|does)\s+)*(?:caused|cause|causes|made|make|makes))\s+to\s+(.+)$",
                sp["text"].strip(),
                re.I,
            )
            if m_caus and nxt["text"].strip().lower() in OBJ_PRONOUNS and nxt["status"] != "supplied":
                prefix_v, inf_v = m_caus.groups()
                fixed_hiphil.append({
                    **sp,
                    "text": f"{prefix_v} {nxt['text'].strip()} to {inf_v}",
                    "atom_ids": sp["atom_ids"] + nxt["atom_ids"],
                    "root_indices": sp["root_indices"] + nxt["root_indices"],
                    "hebrew": (sp["hebrew"] + " " + nxt["hebrew"]).strip(),
                    "status": "moved",
                    "rule": "English causative verb + object pronoun order (Hiphil)",
                })
                idx += 2
                continue
        fixed_hiphil.append(sp)
        idx += 1

    # Post-pass 1b: universal English auxiliary negation after V-S reordering ('not will belong' -> 'will not belong')
    fixed_inf_neg: list[dict[str, Any]] = []
    idx = 0
    while idx < len(fixed_hiphil):
        sp = fixed_hiphil[idx]
        if (
            idx + 2 < len(fixed_hiphil)
            and sp["status"] != "supplied"
            and sp["text"].strip().lower() == "not"
            and fixed_hiphil[idx + 1]["text"].strip().endswith("ing,")
        ):
            ger_sp = fixed_hiphil[idx + 1]
            fin_sp = fixed_hiphil[idx + 2]
            res_neg = apply_english_negation(sp, [fin_sp])
            if len(res_neg) == 1:
                fixed_inf_neg.append(ger_sp)
                fixed_inf_neg.append(res_neg[0])
                idx += 3
                continue
        fixed_inf_neg.append(sp)
        idx += 1
    fixed_hiphil = fixed_inf_neg

    fixed_neg: list[dict[str, Any]] = []
    idx = 0
    while idx < len(fixed_hiphil):
        sp = fixed_hiphil[idx]
        if idx + 1 < len(fixed_hiphil) and sp["status"] != "supplied" and sp["text"].strip().lower() == "not":
            nxt = fixed_hiphil[idx + 1]
            if nxt["status"] != "supplied":
                res = apply_english_negation(sp, [nxt])
                if len(res) == 1:
                    fixed_neg.append(res[0])
                    idx += 2
                    continue
        fixed_neg.append(sp)
        idx += 1
    fixed_hiphil = fixed_neg

    # Post-pass 2: collapse repeated articles/prepositions/demonstrative-articles (preserving 100% of atom_ids)
    deduped: list[dict[str, Any]] = []
    for sp in fixed_hiphil:
        cur_low = sp["text"].strip().lower()
        if deduped:
            prev = deduped[-1]
            prev_low = prev["text"].strip().lower()
            # Drop redundant supplied [of] or [the] when adjacent to explicit 'of' or 'the'
            if sp["status"] == "supplied" and cur_low in ("of", "the") and (prev_low == cur_low or prev_low.endswith(" " + cur_low)):
                continue
            if prev["status"] == "supplied" and prev_low in ("of", "the") and (cur_low == prev_low or cur_low.startswith(prev_low + " ")):
                deduped[-1] = sp
                continue
            # Collapse adjacent duplicate articles/prepositions ('the the', 'as as', 'of of', 'in in', 'to to')
            if sp["status"] != "supplied" and prev["status"] != "supplied" and cur_low == prev_low and cur_low in ("the", "as", "in", "to", "from", "before", "of"):
                deduped[-1] = {
                    **prev,
                    "atom_ids": prev["atom_ids"] + sp["atom_ids"],
                    "root_indices": prev["root_indices"] + sp["root_indices"],
                    "hebrew": (prev["hebrew"] + " " + sp["hebrew"]).strip(),
                }
                continue
            # Absorb Hebrew definite article before demonstrative ('the this' -> 'this', 'the those' -> 'those')
            if prev["status"] != "supplied" and sp["status"] != "supplied" and prev_low == "the" and cur_low in ("this", "that", "these", "those"):
                deduped[-1] = {
                    **sp,
                    "atom_ids": prev["atom_ids"] + sp["atom_ids"],
                    "root_indices": prev["root_indices"] + sp["root_indices"],
                    "hebrew": (prev["hebrew"] + " " + sp["hebrew"]).strip(),
                }
                continue
            # 'every' + 'the' -> 'all' + 'the' (Hebrew kol + definite NPAdjp)
            if prev_low == "every" and cur_low == "the":
                deduped[-1] = {**prev, "text": "all"}
            # 'just as' + 'as' -> 'just as'
            if (prev_low == "just as" or prev_low.endswith(" as")) and cur_low == "as" and sp["status"] != "supplied":
                deduped[-1] = {
                    **prev,
                    "atom_ids": prev["atom_ids"] + sp["atom_ids"],
                    "root_indices": prev["root_indices"] + sp["root_indices"],
                    "hebrew": (prev["hebrew"] + " " + sp["hebrew"]).strip(),
                }
                continue
        deduped.append(sp)
    # Post-pass 3: phrasal verb + short object pronoun ('brought out you' -> 'brought you out', 'set apart as holy it' -> 'set it apart as holy')
    phrasal_fixed: list[dict[str, Any]] = []
    idx = 0
    while idx < len(deduped):
        sp = deduped[idx]
        if idx + 1 < len(deduped) and sp["status"] != "supplied":
            nxt = deduped[idx + 1]
            nlow = nxt["text"].strip().lower()
            if nxt["status"] != "supplied" and nlow in OBJ_PRONOUNS:
                stxt = sp["text"].strip()
                matched_part = None
                for part_s in PHRASAL_PARTICLES:
                    if stxt.lower().endswith(" " + part_s) and len(stxt) > len(part_s) + 2:
                        matched_part = part_s
                        break
                if matched_part:
                    stem_txt = stxt[: -(len(matched_part) + 1)]
                    # Avoid awkward 'went out him' when verb is intransitive
                    stem_last = stem_txt.split()[-1].lower()
                    if stem_last not in ("went", "go", "goes", "came", "come", "comes", "rose", "rise", "stood", "stand", "sat", "sit", "ran", "run", "fell", "fall"):
                        phrasal_fixed.append({
                            **sp,
                            "text": f"{stem_txt} {nxt['text'].strip()} {matched_part}",
                            "atom_ids": sp["atom_ids"] + nxt["atom_ids"],
                            "root_indices": sp["root_indices"] + nxt["root_indices"],
                            "hebrew": (sp["hebrew"] + " " + nxt["hebrew"]).strip(),
                            "status": "moved",
                            "rule": "English phrasal verb + object pronoun order",
                        })
                        idx += 2
                        continue
        phrasal_fixed.append(sp)
        idx += 1

    # Post-pass 4: post-nominal ordinals ('day the seventh' / 'the day the seventh' -> 'the seventh day', 'day second' -> 'second day', 'place one' -> 'one place')
    #              + post-adjectival 'very' (3966: 'good very' -> 'very good')
    #              + cognate multi-word verb gloss ending in next noun ('which bears seed' + 'seed' -> 'which bears' + 'seed')
    #              + collapse 'and and' -> 'and', 'for because' -> 'because'
    polished: list[dict[str, Any]] = []
    idx = 0
    while idx < len(phrasal_fixed):
        sp = phrasal_fixed[idx]
        low = sp["text"].strip().lower()

        # Collapse 'and' + 'and' or 'for' + 'because'
        if polished and sp["status"] != "supplied" and polished[-1]["status"] != "supplied":
            pl = polished[-1]["text"].strip().lower()
            if pl == "and" and low == "and":
                polished[-1] = {
                    **polished[-1],
                    "atom_ids": polished[-1]["atom_ids"] + sp["atom_ids"],
                    "root_indices": polished[-1]["root_indices"] + sp["root_indices"],
                    "hebrew": (polished[-1]["hebrew"] + " " + sp["hebrew"]).strip(),
                }
                idx += 1
                continue
            if pl == "for" and low == "because":
                polished[-1] = {
                    **sp,
                    "atom_ids": polished[-1]["atom_ids"] + sp["atom_ids"],
                    "root_indices": polished[-1]["root_indices"] + sp["root_indices"],
                    "hebrew": (polished[-1]["hebrew"] + " " + sp["hebrew"]).strip(),
                }
                idx += 1
                continue

        # '<noun> the <ordinal>' -> 'the <ordinal> <noun>' (absorbing duplicate leading 'the' if present)
        if (
            idx + 2 < len(phrasal_fixed)
            and sp["status"] != "supplied"
            and phrasal_fixed[idx + 1]["text"].strip().lower() == "the"
            and phrasal_fixed[idx + 2]["text"].strip().lower() in ORDINALS
        ):
            det_sp = phrasal_fixed[idx + 1]
            ord_sp = phrasal_fixed[idx + 2]
            if polished and polished[-1]["text"].strip().lower() == "the" and polished[-1]["status"] != "supplied":
                prev_det = polished.pop()
                det_sp = {
                    **prev_det,
                    "atom_ids": prev_det["atom_ids"] + det_sp["atom_ids"],
                    "root_indices": prev_det["root_indices"] + det_sp["root_indices"],
                    "hebrew": (prev_det["hebrew"] + " " + det_sp["hebrew"]).strip(),
                }
            polished.append(det_sp)
            polished.append({**ord_sp, "status": "moved", "rule": "Hebrew post-nominal ordinal → English pre-nominal ordinal"})
            polished.append(sp)
            idx += 3
            continue

        # '<noun> <ordinal/one>' (e.g. 'day first', 'day second', 'place one', 'flesh one')
        if (
            idx + 1 < len(phrasal_fixed)
            and sp["status"] != "supplied"
            and low in ("day", "year", "month", "place", "flesh", "language", "lip", "speech", "son", "river", "time", "man", "woman", "night", "hour", "word", "law", "statute")
            and phrasal_fixed[idx + 1]["text"].strip().lower() in (ORDINALS | (set() if low == "day" else {"one"}))
            and phrasal_fixed[idx + 1]["status"] != "supplied"
        ):
            ord_sp = phrasal_fixed[idx + 1]
            polished.append({**ord_sp, "status": "moved", "rule": "Hebrew post-nominal ordinal/numeral → English pre-nominal order"})
            polished.append(sp)
            idx += 2
            continue

        # '<adj> very' (3966) -> 'very <adj>' ('good very' -> 'very good')
        if (
            idx + 1 < len(phrasal_fixed)
            and sp.get("strong_num") == "8147"
            and low == "both"
            and phrasal_fixed[idx + 1]["text"].strip().lower() in ("them", "us", "you")
        ):
            anchor = sp["atom_ids"][0] if sp.get("atom_ids") else ""
            polished.append(sp)
            polished.append(make_supplied("of", "Hebrew dual numeral + suffix (both of them)", anchor))
            polished.append(phrasal_fixed[idx + 1])
            idx += 2
            continue

        if (
            idx + 1 < len(phrasal_fixed)
            and sp["status"] != "supplied"
            and phrasal_fixed[idx + 1].get("strong_num") == "3966"
            and phrasal_fixed[idx + 1]["text"].strip().lower() == "very"
            and low in ("good", "great", "heavy", "rich", "many", "much", "high", "strong", "mighty", "bitter", "angry", "grieved", "afraid", "old", "beautiful", "numerous", "large", "small", "near", "far", "deep", "wicked", "evil", "sweet", "clean", "precious", "low", "weak")
        ):
            very_sp = phrasal_fixed[idx + 1]
            polished.append({**very_sp, "status": "moved", "rule": "Hebrew post-adjectival intensifier meod → English pre-adjectival very"})
            polished.append(sp)
            idx += 2
            continue

        # Cognate multi-word verb gloss ending with the exact next noun ('which bears seed' + 'seed' -> 'which bears' + 'seed')
        if idx + 1 < len(phrasal_fixed) and sp["status"] != "supplied":
            nxt = phrasal_fixed[idx + 1]
            nlow = nxt["text"].strip().lower()
            words_sp = sp["text"].strip().split()
            if len(words_sp) >= 2 and nlow and words_sp[-1].lower() == nlow and nxt["status"] != "supplied":
                sp = {**sp, "text": " ".join(words_sp[:-1])}

        polished.append(sp)
        idx += 1

    for k in range(len(polished) - 1):
        if polished[k]["text"].strip().lower() == "who" and polished[k + 1]["status"] != "supplied":
            nxt_t = polished[k + 1]["text"].strip()
            m_rel = re.match(r"^(?:he|she|it|they|I)\s+(.+)$", nxt_t)
            if m_rel and nxt_t.lower().startswith(("i am", "i was", "i will be")):
                m_rel = None
            if m_rel and m_rel.group(1).strip():
                polished[k + 1] = {**polished[k + 1], "text": m_rel.group(1).strip()}

    return polished, absorbed


def format_spans_to_line(spans: list[dict[str, Any]], include_brackets_for_supplied: bool = False) -> str:
    parts = []
    for sp in spans:
        txt = sp["text"].strip()
        if not txt:
            continue
        punct = sp.get("punct", "")
        if include_brackets_for_supplied and sp["status"] == "supplied":
            parts.append(f"[{txt}]{punct}")
        else:
            parts.append(f"{txt}{punct}")
    line = " ".join(parts)
    line = re.sub(r"\s+([,.;:!?])", r"\1", line)
    line = re.sub(r"([,.;:!?]){2,}", r"\1", line)
    line = re.sub(r"\s+", " ", line).strip()
    if line:
        line = line[0].upper() + line[1:]
    return line
