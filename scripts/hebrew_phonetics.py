#!/usr/bin/env python3
"""Deterministic Masoretic WLC Hebrew normalizer, readable pronunciation guide & IPA generator (0% LLM)."""

from __future__ import annotations

import re
import unicodedata
from typing import Any

CANTILLATION_RE = re.compile(r"[\u0591-\u05AF\u05BD\u05BF\u05C0\u05C3-\u05C6\u200D]")
NIQQUD_RE = re.compile(r"[\u05B0-\u05BC\u05C1\u05C2\u05C7]")
PUNCT_SPLIT_RE = re.compile(r"[\u05BE/]+")

CONSONANT_MAP = {
    "\u05D0": ("ʔ", "ʔ", "’", "’"),
    "\u05D1": ("v", "b", "v", "b"),
    "\u05D2": ("ɡ", "ɡ", "g", "g"),
    "\u05D3": ("d", "d", "d", "d"),
    "\u05D4": ("h", "h", "h", "h"),
    "\u05D5": ("v", "v", "v", "v"),
    "\u05D6": ("z", "z", "z", "z"),
    "\u05D7": ("χ", "χ", "ch", "ch"),
    "\u05D8": ("t", "t", "t", "t"),
    "\u05D9": ("j", "j", "y", "y"),
    "\u05DA": ("χ", "k", "kh", "k"),
    "\u05DB": ("χ", "k", "kh", "k"),
    "\u05DC": ("l", "l", "l", "l"),
    "\u05DD": ("m", "m", "m", "m"),
    "\u05DE": ("m", "m", "m", "m"),
    "\u05DF": ("n", "n", "n", "n"),
    "\u05E0": ("n", "n", "n", "n"),
    "\u05E1": ("s", "s", "s", "s"),
    "\u05E2": ("ʕ", "ʕ", "‘", "‘"),
    "\u05E3": ("f", "p", "f", "p"),
    "\u05E4": ("f", "p", "f", "p"),
    "\u05E5": ("ts", "ts", "ts", "ts"),
    "\u05E6": ("ts", "ts", "ts", "ts"),
    "\u05E7": ("k", "k", "q", "q"),
    "\u05E8": ("ʁ", "ʁ", "r", "r"),
    "\u05E9": ("ʃ", "ʃ", "sh", "sh"),
    "\u05EA": ("t", "t", "t", "t"),
}

VOWEL_MAP = {
    "\u05B0": ("ə", "e"),
    "\u05B1": ("e", "e"),
    "\u05B2": ("a", "a"),
    "\u05B3": ("o", "o"),
    "\u05B4": ("i", "i"),
    "\u05B5": ("e", "e"),
    "\u05B6": ("e", "e"),
    "\u05B7": ("a", "a"),
    "\u05B8": ("a", "a"),
    "\u05B9": ("o", "o"),
    "\u05BA": ("o", "o"),
    "\u05BB": ("u", "u"),
    "\u05C7": ("o", "o"),
}

SHIN_DOT = "\u05C1"
SIN_DOT = "\u05C2"
DAGESH = "\u05BC"
ATNACH = "\u0591"
YHWH_BARE = "יהוה"


def strip_cantillation(hebrew: str, *, keep_pauses: bool = True) -> str:
    """Strip Masoretic cantillation accents while keeping niqqud, dagesh, shin/sin dots, and word-end atnach pauses."""
    text = unicodedata.normalize("NFD", hebrew or "")
    text = PUNCT_SPLIT_RE.sub(" ", text)
    words = text.split()
    out: list[str] = []
    for w in words:
        has_atnach = keep_pauses and (ATNACH in w)
        clean_w = CANTILLATION_RE.sub("", w)
        if clean_w:
            out.append(clean_w + ("," if has_atnach else ""))
    return " ".join(out)


def apply_qere_rules(pointed_hebrew: str, *, divine_name: str = "adonai") -> str:
    """Apply explicit Qere reading rule for the Tetragrammaton."""
    words = pointed_hebrew.split()
    out: list[str] = []
    for w in words:
        bare = NIQQUD_RE.sub("", w).strip(",.;:")
        trail = w[len(w.rstrip(",.;:")):]
        if bare == YHWH_BARE:
            repl = "אֲדֹנָי" if divine_name == "adonai" else "יַהְוֶה"
            out.append(repl + trail)
        elif bare.endswith(YHWH_BARE) and len(bare) == 5:
            pref = bare[0]
            if divine_name == "adonai":
                pref_map = {"ו": "וַאדֹנָי", "ל": "לַאדֹנָי", "ב": "בַּאדֹנָי", "כ": "כַּאדֹנָי", "מ": "מֵאֲדֹנָי"}
                out.append(pref_map.get(pref, "אֲדֹנָי") + trail)
            else:
                pref_map = {"ו": "וְיַהְוֶה", "ל": "לְיַהְוֶה", "ב": "בְּיַהְוֶה", "כ": "כְּיַהְוֶה", "מ": "מִיַּהְוֶה"}
                out.append(pref_map.get(pref, "יַהְוֶה") + trail)
        else:
            out.append(w)
    return " ".join(out)


def _segment_word(word: str) -> list[tuple[str, set[str], list[str]]]:
    clean = strip_cantillation(word, keep_pauses=False)
    clusters: list[tuple[str, set[str], list[str]]] = []
    for ch in clean:
        if ch in CONSONANT_MAP:
            clusters.append((ch, set(), []))
        elif ch in (DAGESH, SHIN_DOT, SIN_DOT) and clusters:
            clusters[-1][1].add(ch)
        elif ch in VOWEL_MAP and clusters:
            clusters[-1][2].append(ch)
    return clusters


def hebrew_word_to_phonetics(word: str, *, divine_name: str = "adonai") -> dict[str, str]:
    """Deterministic WLC niqqud -> Academic/Sephardic IPA and plain-English pronunciation guide."""
    pointed = apply_qere_rules(strip_cantillation(word, keep_pauses=False), divine_name=divine_name)
    clusters = _segment_word(pointed)
    ipa_parts: list[str] = []
    read_parts: list[str] = []

    for i, (base, flags, vowels) in enumerate(clusters):
        has_dagesh = DAGESH in flags
        is_last = (i == len(clusters) - 1)
        prev_has_vowel = i > 0 and bool(clusters[i - 1][2])

        # Shuruq (including word-initial conjunction u- as in וּבֵין)
        if base == "\u05D5" and has_dagesh and not vowels:
            ipa_parts.append("u")
            read_parts.append("oo")
            continue
        if base == "\u05D5" and vowels == ["\u05B9"] and i > 0:
            ipa_parts.append("o")
            read_parts.append("o")
            continue
        if base == "\u05D4" and is_last and not vowels and not has_dagesh:
            continue
        if base == "\u05D9" and not vowels and prev_has_vowel and any(v in ("\u05B4", "\u05B5", "\u05B6") for v in clusters[i - 1][2]):
            continue
        if base == "\u05D0" and not vowels and (is_last or prev_has_vowel):
            continue

        if base == "\u05E9":
            c_ipa, c_read = ("s", "s") if SIN_DOT in flags else ("ʃ", "sh")
        else:
            p_ipa, d_ipa, p_read, d_read = CONSONANT_MAP[base]
            c_ipa = d_ipa if has_dagesh else p_ipa
            c_read = d_read if has_dagesh else p_read

        if is_last and base in ("\u05D7", "\u05E2", "\u05D4") and vowels == ["\u05B7"]:
            ipa_parts.append("a" + c_ipa)
            read_parts.append("a" + c_read)
            continue

        ipa_parts.append(c_ipa)
        read_parts.append(c_read)

        for v in vowels:
            if v == "\u05B0":
                if is_last:
                    continue
                if i == 0 or (i > 0 and clusters[i - 1][2] == ["\u05B0"]):
                    ipa_parts.append("ə")
                    read_parts.append("e")
                continue
            v_ipa, v_read = VOWEL_MAP[v]
            ipa_parts.append(v_ipa)
            read_parts.append(v_read)

    return {
        "pointed": pointed,
        "ipa": "".join(ipa_parts),
        "guide": "".join(read_parts),
    }


def prepare_verse_hebrew(verse: dict[str, Any], *, divine_name: str = "adonai") -> dict[str, Any]:
    raw_words = [t.get("hebrew", "") for t in (verse.get("tokens") or []) if t.get("hebrew")]
    raw_joined = " ".join(raw_words)
    pointed = apply_qere_rules(strip_cantillation(raw_joined, keep_pauses=True), divine_name=divine_name)
    word_guides = [hebrew_word_to_phonetics(w, divine_name=divine_name) for w in raw_words]
    return {
        "verse_id": verse["id"],
        "pointed": pointed,
        "ipa": " ".join(w["ipa"] for w in word_guides),
        "guide": " ".join(w["guide"] for w in word_guides),
        "words": word_guides,
    }


if __name__ == "__main__":
    import json, urllib.request
    data = json.loads(urllib.request.urlopen("http://127.0.0.1:8783/api/chapters/Gen/1").read())
    for v in data["verses"][:5]:
        res = prepare_verse_hebrew(v)
        print(f"=== {res['verse_id']} ===")
        print("  Pointed:", res["pointed"])
        print("  IPA:    ", res["ipa"])
        print("  Guide:  ", res["guide"])
