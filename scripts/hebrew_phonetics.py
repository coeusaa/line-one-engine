#!/usr/bin/env python3
"""Deterministic Masoretic WLC Hebrew normalizer, stress extractor, readable guide & IPA generator."""

from __future__ import annotations

import re
import unicodedata
from typing import Any

# Cantillation accents (ta'amim) + meteg/siluq + sof pasuq + punctuation
CANTILLATION_RE = re.compile(r"[\u0591-\u05AF\u05BD\u05BF\u05C0\u05C3-\u05C6\u200D]")
# Accents that mark the primary stressed syllable directly on the consonant
STRESS_ACCENT_CHARS = set(chr(c) for c in range(0x0591, 0x05B0)) | {"\u05BD"}
# Prepositive / postpositive accents that sit on word edge rather than stressed syllable
EDGE_ONLY_ACCENTS = {"\u059A", "\u05AD", "\u05A0", "\u0592", "\u0598", "\u0599", "\u05A9"}
NIQQUD_RE = re.compile(r"[\u05B0-\u05BC\u05C1\u05C2\u05C7]")
PUNCT_SPLIT_RE = re.compile(r"[\u05BE/]+")

# consonant -> (plain_ipa, dagesh_ipa, plain_read, dagesh_read)
CONSONANT_MAP = {
    "\u05D0": ("ʔ", "ʔ", "", ""),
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
    "\u05E2": ("ʕ", "ʕ", "", ""),
    "\u05E3": ("f", "p", "f", "p"),
    "\u05E4": ("f", "p", "f", "p"),
    "\u05E5": ("ts", "ts", "ts", "ts"),
    "\u05E6": ("ts", "ts", "ts", "ts"),
    "\u05E7": ("k", "k", "k", "k"),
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
    "\u05BB": ("u", "oo"),
    "\u05C7": ("o", "o"),
}

LONG_VOWELS = {"\u05B5", "\u05B8", "\u05B9", "\u05BA"}
SHIN_DOT = "\u05C1"
SIN_DOT = "\u05C2"
DAGESH = "\u05BC"
ATNACH = "\u0591"
SHEVA = "\u05B0"
QAMETS = "\u05B8"
PATAH = "\u05B7"
HOLAM = "\u05B9"
HATAF_QAMETS = "\u05B3"
YHWH_BARE = "יהוה"
# High-frequency closed-unstressed qamets qatan construct words (e.g. kol- "all")
QAMETS_QATAN_WORDS = {"כָּל", "כׇּל", "וְכָל", "בְּכָל", "לְכָל", "מִכָּל"}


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
        bare = NIQQUD_RE.sub("", CANTILLATION_RE.sub("", w)).strip(",.;:")
        trail = w[len(w.rstrip(",.;:")):]
        if bare == YHWH_BARE:
            repl = "אֲדֹנָ֣י" if divine_name == "adonai" else "יַהְוֶ֣ה"
            out.append(repl + trail)
        elif bare.endswith(YHWH_BARE) and len(bare) == 5:
            pref = bare[0]
            if divine_name == "adonai":
                pref_map = {"ו": "וַאדֹנָ֣י", "ל": "לַאדֹנָ֣י", "ב": "בַּאדֹנָ֣י", "כ": "כַּאדֹנָ֣י", "מ": "מֵאֲדֹנָ֣י"}
                out.append(pref_map.get(pref, "אֲדֹנָ֣י") + trail)
            else:
                pref_map = {"ו": "וְיַהְוֶ֣ה", "ל": "לְיַהְוֶ֣ה", "ב": "בְּיַהְוֶ֣ה", "כ": "כְּיַהְוֶ֣ה", "מ": "מִיַּהְוֶ֣ה"}
                out.append(pref_map.get(pref, "יַהְוֶ֣ה") + trail)
        else:
            out.append(w)
    return " ".join(out)


def _segment_with_accents(raw_word: str) -> list[dict[str, Any]]:
    text = unicodedata.normalize("NFD", raw_word or "")
    text = PUNCT_SPLIT_RE.sub(" ", text).strip()
    clusters: list[dict[str, Any]] = []
    for ch in text:
        if ch in CONSONANT_MAP:
            clusters.append({"base": ch, "flags": set(), "vowels": [], "accents": set()})
        elif ch in (DAGESH, SHIN_DOT, SIN_DOT) and clusters:
            clusters[-1]["flags"].add(ch)
        elif ch in VOWEL_MAP and clusters:
            clusters[-1]["vowels"].append(ch)
        elif ch in STRESS_ACCENT_CHARS and clusters:
            clusters[-1]["accents"].add(ch)
    return clusters


def _is_vocal_sheva(clusters: list[dict[str, Any]], idx: int) -> bool:
    c = clusters[idx]
    if idx == len(clusters) - 1:
        return False
    # Word-initial consonant with sheva is always vocal
    if idx == 0:
        return True
    prev = clusters[idx - 1]
    # Second of two consecutive shevas is vocal
    if prev["vowels"] == [SHEVA]:
        return True
    # Sheva under a geminated consonant (dagesh preceded by a vowel, excluding begadkefat after silent sheva)
    if DAGESH in c["flags"] and prev["vowels"] and prev["vowels"] != [SHEVA]:
        return True
    # After a long vowel ONLY when marked with meteg (ga-ya) or not a closed qamets-qatan syllable
    if c["base"] != "\u05D9" and any(v in LONG_VOWELS for v in prev["vowels"]):
        if prev["vowels"] == [QAMETS] and "\u05BD" not in prev["accents"]:
            return False
        if not (c["base"] == "\u05D5" and DAGESH in c["flags"]):
            return True
    return False


def _is_qamets_qatan(clusters: list[dict[str, Any]], idx: int, stress_idx: int, pointed_norm: str) -> bool:
    if pointed_norm in QAMETS_QATAN_WORDS and idx == len(clusters) - 2:
        return True
    if idx == stress_idx:
        return False
    # Qamets followed by hataf-qamets on next consonant (e.g. po-olo)
    if idx + 1 < len(clusters) and HATAF_QAMETS in clusters[idx + 1]["vowels"]:
        return True
    # Qamets in a closed, unstressed syllable: next consonant has sheva (and no meteg/ga-ya on this consonant)
    if idx + 1 < len(clusters) and clusters[idx + 1]["vowels"] == [SHEVA] and "\u05BD" not in clusters[idx]["accents"]:
        if clusters[idx + 1]["base"] != "\u05D9" and DAGESH not in clusters[idx + 1]["flags"]:
            return True
    return False


def _find_stress_cluster(clusters: list[dict[str, Any]]) -> int:
    """Find the consonant cluster index carrying primary Masoretic word stress."""
    if not clusters:
        return -1
    # Prefer true syllable-anchored cantillation accents (excluding meteg/siluq unless it is the only accent)
    true_accents = [
        i for i, c in enumerate(clusters)
        if any(a not in EDGE_ONLY_ACCENTS and a != "\u05BD" for a in c["accents"])
    ]
    if true_accents:
        # If multiple accents (e.g. pashta repeated or secondary), pick the primary rightmost non-edge one
        return true_accents[-1]
    # Next check siluq/meteg (U+05BD) on the last 2 vowel-bearing clusters (verse-final words like ha-A-rets, ha-MA-yim, e-CHAD)
    vowel_indices = [i for i, c in enumerate(clusters) if c["vowels"] or (c["base"] == "\u05D5" and DAGESH in c["flags"])]
    siluq_hits = [i for i in vowel_indices if "\u05BD" in clusters[i]["accents"]]
    if siluq_hits:
        return siluq_hits[-1]
    # Default to ultimate vowel-bearing syllable (milra)
    return vowel_indices[-1] if vowel_indices else 0


def hebrew_word_to_phonetics(word: str, *, divine_name: str = "adonai") -> dict[str, str]:
    """Deterministic WLC niqqud + cantillation stress -> Academic/Sephardic IPA and plain-English guide."""
    # Preserve cantillation until after Qere and stress extraction
    qere_raw = apply_qere_rules(word, divine_name=divine_name)
    pointed = strip_cantillation(qere_raw, keep_pauses=False)
    pointed_nfc = unicodedata.normalize("NFC", pointed)
    # Split maqaf-joined words so each sub-word gets proper stress & hyphens
    sub_raws = [p for p in PUNCT_SPLIT_RE.split(qere_raw) if p.strip()]
    if len(sub_raws) > 1:
        sub_res = [hebrew_word_to_phonetics(sw, divine_name=divine_name) for sw in sub_raws]
        return {
            "pointed": pointed,
            "ipa": " ".join(r["ipa"] for r in sub_res),
            "guide": " ".join(r["guide"] for r in sub_res),
        }

    clusters = _segment_with_accents(qere_raw)
    stress_idx = _find_stress_cluster(clusters)

    syllables_ipa: list[str] = []
    syllables_read: list[str] = []
    cur_ipa: list[str] = []
    cur_read: list[str] = []
    cur_has_vowel = False
    stressed_syl_idx = -1

    def flush_syl(is_stressed: bool = False) -> None:
        nonlocal cur_ipa, cur_read, cur_has_vowel, stressed_syl_idx
        if not cur_ipa and not cur_read:
            return
        if is_stressed:
            stressed_syl_idx = len(syllables_ipa)
        syllables_ipa.append("".join(cur_ipa))
        syllables_read.append("".join(cur_read))
        cur_ipa, cur_read, cur_has_vowel = [], [], False

    n = len(clusters)
    for i, c in enumerate(clusters):
        base = c["base"]
        flags = c["flags"]
        vowels = c["vowels"]
        has_dagesh = DAGESH in flags
        is_last = (i == n - 1)
        prev_has_vowel = i > 0 and bool(clusters[i - 1]["vowels"])
        next_c = clusters[i + 1] if i + 1 < n else None
        is_stress_here = (i == stress_idx)

        # Shuruq (including word-initial conjunction u- as in וּבֵין)
        if base == "\u05D5" and has_dagesh and not vowels:
            if cur_has_vowel:
                flush_syl(stressed_syl_idx == -1 and i - 1 == stress_idx)
            cur_ipa.append("u")
            cur_read.append("oo")
            cur_has_vowel = True
            if is_stress_here:
                stressed_syl_idx = len(syllables_ipa)
            continue

        # Holam male (mater lectionis vav with holam after a consonant, e.g. אוֹר, תְהוֹם)
        if base == "\u05D5" and vowels == [HOLAM] and i > 0:
            cur_ipa.append("o")
            cur_read.append("o")
            cur_has_vowel = True
            if is_stress_here:
                stressed_syl_idx = len(syllables_ipa)
            continue

        # Silent final he (mater lectionis)
        if base == "\u05D4" and is_last and not vowels and not has_dagesh:
            continue

        # Mater lectionis yod after hiriq / tsere / segol
        if base == "\u05D9" and not vowels and prev_has_vowel and any(v in ("\u05B4", "\u05B5", "\u05B6") for v in clusters[i - 1]["vowels"]):
            if "\u05B5" in clusters[i - 1]["vowels"] and is_last:
                # Construct plural / final -ei (e.g., penei -> pe-NEI)
                cur_ipa.append("i")
                cur_read.append("i")
            continue

        # Silent aleph ONLY when it is NOT the onset before holam-vav or shuruq (fixes ha-OR, la-OR!)
        next_is_mater_vav = bool(
            next_c and next_c["base"] == "\u05D5" and (
                (next_c["vowels"] == [HOLAM]) or (DAGESH in next_c["flags"] and not next_c["vowels"])
            )
        )
        if base == "\u05D0" and not vowels and not next_is_mater_vav and (is_last or prev_has_vowel):
            continue

        # Resolve consonant sound
        if base == "\u05E9":
            c_ipa, c_read = ("s", "s") if SIN_DOT in flags else ("ʃ", "sh")
        else:
            p_ipa, d_ipa, p_read, d_read = CONSONANT_MAP[base]
            c_ipa = d_ipa if has_dagesh else p_ipa
            c_read = d_read if has_dagesh else p_read

        # Furtive patah on final guttural (e.g. רוּחַ -> ROO-ach)
        if is_last and base in ("\u05D7", "\u05E2", "\u05D4") and vowels == [PATAH]:
            cur_ipa.append("a" + c_ipa)
            cur_read.append("-a" + c_read if cur_read else "a" + c_read)
            continue

        # Does this consonant start a new syllable?
        has_own_vowel = bool(vowels) or next_is_mater_vav
        if vowels == [SHEVA] and not _is_vocal_sheva(clusters, i):
            has_own_vowel = False

        if cur_has_vowel and has_own_vowel:
            flush_syl()

        cur_ipa.append(c_ipa)
        cur_read.append(c_read)

        if is_stress_here:
            stressed_syl_idx = len(syllables_ipa)

        for v in vowels:
            if v == SHEVA:
                if _is_vocal_sheva(clusters, i):
                    cur_ipa.append("ə")
                    cur_read.append("e")
                    cur_has_vowel = True
                continue
            if v == QAMETS and _is_qamets_qatan(clusters, i, stress_idx, pointed_nfc):
                cur_ipa.append("o")
                cur_read.append("o")
                cur_has_vowel = True
                continue
            v_ipa, v_read = VOWEL_MAP[v]
            cur_ipa.append(v_ipa)
            cur_read.append(v_read)
            cur_has_vowel = True

    flush_syl()

    if not syllables_ipa:
        return {"pointed": pointed, "ipa": "", "guide": ""}

    if stressed_syl_idx < 0 or stressed_syl_idx >= len(syllables_ipa):
        stressed_syl_idx = len(syllables_ipa) - 1

    # Mark primary stress with IPA ˈ and ALL-CAPS in hyphenated plain guide (only when >1 syllable)
    ipa_out_parts = list(syllables_ipa)
    read_out_parts = list(syllables_read)
    if len(ipa_out_parts) > 1:
        ipa_out_parts[stressed_syl_idx] = "ˈ" + ipa_out_parts[stressed_syl_idx]
        syl = read_out_parts[stressed_syl_idx]
        if "-a" in syl:
            head, tail = syl.split("-a", 1)
            read_out_parts[stressed_syl_idx] = head.upper() + "-a" + tail
        else:
            read_out_parts[stressed_syl_idx] = syl.upper()

    return {
        "pointed": pointed,
        "ipa": "".join(ipa_out_parts),
        "guide": "-".join(p for p in read_out_parts if p),
    }


def prepare_verse_hebrew(verse: dict[str, Any], *, divine_name: str = "adonai") -> dict[str, Any]:
    raw_words = [t.get("hebrew", "") for t in (verse.get("tokens") or []) if t.get("hebrew")]
    raw_joined = " ".join(raw_words)
    pointed = strip_cantillation(apply_qere_rules(raw_joined, divine_name=divine_name), keep_pauses=True)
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
    # Check qamets qatan on kol (Gen 1:21 / 1:31) and YHWH (Gen 2:4)
    print("=== QAMETS QATAN & QERE SPOT CHECKS ===")
    for w in ("כָּל־נֶ֣פֶשׁ", "חָכְמָ֣ה", "יְהוָ֥ה", "וַיהוָ֣ה"):
        print(" ", w, "->", hebrew_word_to_phonetics(w))
