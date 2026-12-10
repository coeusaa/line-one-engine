#!/usr/bin/env python3
"""Deterministic per-atom gloss, morphology, domain, and multi-authority evidence resolver."""

from __future__ import annotations

import re
from typing import Any
from xml.etree import ElementTree as ET

from hebrew_morph import (
    CLAUSE_ROLE_PLAIN,
    LEXICAL_POLICY,
    PREFIX_PLAIN,
    SUFFIX_OBJ,
    SUFFIX_POSS,
    SUFFIX_SUBJ,
    clean_gloss_text,
    decode_morph_plain,
    make_gerund,
    to_base_verb,
    normalize_strong_num,
    parse_frame_links,
    strip_leading_subject_pronoun,
)
from scholarly_sources import (
    XML_ID_ATTR,
    OpenScripturesLexicon,
    SdbhDomains,
    TahotWord,
    clean_space,
    get_tahot,
    strip_niqqud,
)


def split_tahot_morphemes(tw: TahotWord | None) -> list[str]:
    if not tw:
        return []
    return [p.strip() for p in re.split(r"/{1,2}", tw.translation)]


def resolve_atom_rendering(
    w_el: ET.Element,
    tahot_part_gloss: str,
    tahot_word: TahotWord | None,
    lex: OpenScripturesLexicon,
    sdbh: SdbhDomains,
    verse_id: str,
    prev_w: ET.Element | None,
    next_w: ET.Element | None,
    next_next_w: ET.Element | None = None,
    prev_prev_w: ET.Element | None = None,
    clause_has_explicit_subject: bool = False,
) -> dict[str, Any]:
    """Deterministically resolve primary gloss, alternates, morphology, and evidence for one Hebrew morph."""
    a = w_el.attrib
    hebrew = clean_space(w_el.text or "")
    morph = a.get("morph", "")
    pos = a.get("pos", "")
    wtype = a.get("type", "")
    stem = a.get("stem", "")
    person = a.get("person", "")
    number = a.get("number", "")
    state = a.get("state", "")
    strong_x = a.get("strongnumberx", "")
    snum = normalize_strong_num(strong_x)
    lemma_heb = a.get("lemma", "")
    mac_eng = clean_gloss_text(a.get("english", ""))
    mac_gl = clean_gloss_text(a.get("gloss", ""))
    tahot_gl = clean_gloss_text(tahot_part_gloss)
    xlit = (a.get("transliteration") or "").strip()
    role = a.get("role", "")

    lex_entry = lex.lookup(strong_x or snum, lemma_heb)
    bdb_defs = lex_entry.bdb_defs if lex_entry else []
    primary_bdb = lex_entry.primary_def if lex_entry else ""
    morph_info = decode_morph_plain(morph, a)

    lex_domains = sdbh.decode_lexdomain(a.get("lexdomain", ""))
    core_domains = sdbh.decode_coredomain(a.get("coredomain", ""))
    sdbh_senses = sdbh.senses_by_verse_lemma.get((verse_id, strip_niqqud(lemma_heb)), [])

    if pos == "particle" and (wtype == "direct object marker" or morph == "To"):
        atom_role = "marker"
    elif pos == "suffix" or morph.startswith("S"):
        atom_role = "suffix"
    elif pos in ("conjunction", "preposition") or (pos == "particle" and wtype == "definite article"):
        atom_role = "prefix" if (not a.get("after") and len(strip_niqqud(hebrew)) <= 2) else "word"
    else:
        atom_role = "word"

    prev_pos = prev_w.attrib.get("pos", "") if prev_w is not None else ""
    prev_type = prev_w.attrib.get("type", "") if prev_w is not None else ""
    prev_lemma = prev_w.attrib.get("lemma", "") if prev_w is not None else ""
    prev_snum = normalize_strong_num(prev_w.attrib.get("strongnumberx", "")) if prev_w is not None else ""
    prev_prev_lemma = prev_prev_w.attrib.get("lemma", "") if prev_prev_w is not None else ""
    next_pos = next_w.attrib.get("pos", "") if next_w is not None else ""
    next_type = next_w.attrib.get("type", "") if next_w is not None else ""
    next_snum = normalize_strong_num(next_w.attrib.get("strongnumberx", "")) if next_w is not None else ""
    next_morph = next_w.attrib.get("morph", "") if next_w is not None else ""
    next_next_snum = normalize_strong_num(next_next_w.attrib.get("strongnumberx", "")) if next_next_w is not None else ""

    source_authority = ""
    policy_note = ""
    display = ""
    amar_display = ""
    is_inf_abs_pair = False

    # 1. Direct object marker אֵת
    if atom_role == "marker":
        display = "→"
        amar_display = "→"
        source_authority = "Line One structural invariant (WLC/OSHB To)"
        policy_note = LEXICAL_POLICY["853"]["reason"]

    # 2. Paragogic / directional suffixes
    elif morph == "Sh" or wtype == "paragogic he":
        display = ""
        amar_display = ""
        source_authority = "OSHB/MACULA morphology (paragogic -ah)"
        policy_note = "Hebrew paragogic -ah adds volitional/poetic emphasis without a separate English word."
    elif morph == "Sn" or wtype == "paragogic nun":
        display = ""
        amar_display = ""
        source_authority = "OSHB/MACULA morphology (paragogic -n)"
        policy_note = "Archaic/emphatic verbal ending -n; carried inside the verb."
    elif (morph == "Ti" or wtype == "interrogative") and (mac_eng.strip() in ("?", "") or tahot_gl.strip() in ("?", "") or mac_gl.strip() == "?"):
        display = "?"
        amar_display = ""
        source_authority = "OSHB/MACULA (Hebrew interrogative prefix ha- marks verse as question)"
        policy_note = "Hebrew interrogative prefix ha- turns the clause into a question (marked with ? at clause end)."
    elif morph == "Sd" or wtype == "directional he":
        display = "toward"
        amar_display = "toward"
        source_authority = "OSHB/MACULA morphology (directional -ah)"
        policy_note = "Hebrew directional suffix -ah expresses motion toward a place."

    # 3. Pronominal suffixes — full Hebrew grammatical distinction (possessive vs object vs subject vs numeral)
    elif morph.startswith("Sp") or (pos == "suffix" and wtype == "pronominal"):
        if prev_pos == "preposition" and prev_lemma == "לְ" and mac_gl.lower().endswith("self"):
            display = mac_gl
            amar_display = mac_gl
            source_authority = "MACULA + Tyndale TAHOT (ethical dative)"
        elif prev_type == "cardinal number":
            # e.g. שְׁנֵיהֶם -> "both of them"
            display = SUFFIX_OBJ.get(morph, "them")
            amar_display = display
            source_authority = "OSHB/MACULA morphology (numeral + pronominal suffix)"
        elif prev_type == "infinitive construct":
            if prev_prev_lemma == "לְ" or a.get("role") == "o":
                if tahot_gl.lower() == "it" or mac_gl.lower() == "it":
                    display = "it"
                else:
                    display = SUFFIX_OBJ.get(morph, "it")
                source_authority = "Westminster Syntax + OSHB (infinitive direct-object suffix)"
            elif prev_snum == "1961":
                display = SUFFIX_SUBJ.get(morph, "they")
                source_authority = "Westminster Syntax + OSHB (infinitive subject suffix)"
            else:
                display = SUFFIX_POSS.get(morph, SUFFIX_SUBJ.get(morph, "you"))
                source_authority = "Westminster Syntax + OSHB (infinitive subject suffix)"
            amar_display = display
        elif prev_pos == "verb" and prev_type in ("participle active", "participle passive"):
            prev_eng_low = ((prev_w.attrib.get("english") or "") + " " + (prev_w.attrib.get("gloss") or "")).lower() if prev_w is not None else ""
            if "those who" in prev_eng_low or "one who" in prev_eng_low or a.get("role") == "o":
                display = SUFFIX_OBJ.get(morph, "them")
                source_authority = "OSHB/MACULA morphology (object suffix on relative participle)"
            else:
                display = SUFFIX_POSS.get(morph, mac_eng or "his")
                source_authority = "OSHB/MACULA morphology (possessive suffix on substantive participle)"
            amar_display = display
        elif prev_pos in ("noun", "adjective"):
            if prev_snum == "905" and prev_prev_lemma == "לְ":
                display = SUFFIX_POSS.get(morph, "his")
                amar_display = ""
                source_authority = "OSHB/BDB 905 (suffix carried in alone)"
            else:
                display = SUFFIX_POSS.get(morph, mac_eng or "their")
                amar_display = display
            source_authority = "OSHB/MACULA morphology (possessive suffix on noun)"
        elif prev_pos == "adverb" or (prev_pos == "particle" and prev_type != "direct object marker"):
            # e.g. עוֹדֶנּוּ ("still he"), אֵינֶנּוּ ("not he"), הִנְנִי ("behold I / here I am")
            display = SUFFIX_SUBJ.get(morph, "he")
            amar_display = display
            source_authority = "OSHB/MACULA morphology (subject suffix on particle/adverb)"
        else:
            # Verb direct object, preposition object, or אֵת + suffix
            valid_objs = {"me", "us", "you", "yourself", "yourselves", "him", "himself", "her", "herself", "it", "itself", "them", "themselves"}
            if tahot_gl.lower() == "it" or mac_gl.lower() == "it":
                display = "it"
            elif mac_eng.lower() in valid_objs:
                display = mac_eng.lower()
            elif tahot_gl.lower() in valid_objs:
                display = tahot_gl.lower()
            else:
                display = SUFFIX_OBJ.get(morph, "them")
            amar_display = display
            source_authority = "MACULA + Tyndale TAHOT (object pronominal suffix)"

    # 4. Transparent Line One lexical invariants
    elif snum in LEXICAL_POLICY:
        pol = LEXICAL_POLICY[snum]
        display = pol["display"]
        amar_display = display
        source_authority = "Line One structural lexical policy (BDB/SDBH-anchored)"
        policy_note = pol["reason"]
    elif snum == "120" and wtype != "proper":
        display = "human"
        amar_display = "human"
        source_authority = "Line One structural lexical policy (adam / adamah continuity)"
        policy_note = "Generic ha-adam ('the human / humankind') kept distinct from the later proper name Adam (Gen 4:25, 5:1)."
    elif snum == "5315":
        # נֶפֶשׁ: avoid 'living living being' when modified by חַיָּה (H2416 'living')!
        if next_snum == "2416" or (next_morph == "Td" and next_next_snum == "2416"):
            display = "being"
        elif next_morph.startswith("Sp"):
            display = "life/self"
        else:
            display = "living being"
        amar_display = display
        source_authority = "Line One structural lexical policy (BDB/SDBH nephesh)"
        policy_note = "Hebrew nephesh denotes throat, breath, living creature, life, or person—not Platonic disembodied 'soul'."

    # 5. Infinitive Absolute + finite verb of same lemma -> stem-aware English gerund ('blessing,', 'multiplying,', 'dying,')
    elif (wtype == "infinitive absolute" or (morph.endswith("a") and morph.startswith("V"))) and next_w is not None and normalize_strong_num(next_w.attrib.get("strongnumberx", "")) == snum:
        is_inf_abs_pair = True
        next_eng = clean_gloss_text(next_w.attrib.get("english", ""))
        next_gl = clean_gloss_text(next_w.attrib.get("gloss", ""))
        base_cand = next_eng or mac_eng or next_gl or primary_bdb
        ing = make_gerund(base_cand)
        display = ing
        amar_display = ing + ","
        source_authority = "OSHB/MACULA morphology (Infinitive Absolute intensification)"
        policy_note = "Hebrew doubles the verb (infinitive absolute + finite verb) for emphasis; traditional Bibles smooth this into 'surely'."

    # 6. Verbs
    elif pos == "verb":
        cand_tahot = tahot_gl
        cand_mac_eng = mac_eng
        cand_mac_gl = mac_gl
        if wtype == "infinitive construct" or (len(morph) == 3 and morph.endswith("c") and morph.startswith("V")):
            if snum == "559" and prev_lemma == "לְ":
                chosen = "saying:"
                source_authority = "OSHB/BDB 559 (Hebrew lemor direct-speech introducer)"
            elif prev_lemma == "לְ":
                raw_inf = cand_mac_eng or cand_mac_gl or primary_bdb or cand_tahot
                raw_inf = re.sub(r"^to\s+", "", raw_inf.strip(), flags=re.I)
                if raw_inf.isalpha():
                    raw_inf = to_base_verb(raw_inf)
                chosen = raw_inf or cand_mac_eng or primary_bdb
                source_authority = "MACULA + BDB (purpose infinitive construct after le-)"
            elif snum == "1961" and next_morph.startswith("Sp"):
                chosen = "were" if next_morph.endswith("p") else "was"
                source_authority = "MACULA + Tyndale TAHOT (infinitive construct)"
            elif next_morph.startswith("Sp"):
                if stem == "niphal" and cand_mac_eng and cand_mac_eng.lower().endswith("ed"):
                    chosen = "being " + cand_mac_eng.lower()
                else:
                    chosen = make_gerund(cand_mac_eng or primary_bdb or cand_tahot or cand_mac_gl)
                source_authority = "MACULA + Tyndale TAHOT (infinitive construct)"
            else:
                raw_inf = cand_mac_eng or cand_tahot or primary_bdb
                if raw_inf.isalpha():
                    raw_inf = to_base_verb(raw_inf)
                chosen = raw_inf
                source_authority = "MACULA + Tyndale TAHOT (infinitive construct)"
        else:
            if cand_tahot and len(cand_tahot.split()) <= 5 and not cand_tahot.startswith("["):
                chosen = cand_tahot
                source_authority = "Tyndale TAHOT + MACULA (morphological verb rendering)"
            elif cand_mac_gl and len(cand_mac_gl.split()) <= 4 and not (next_morph.startswith("Sp") and cand_mac_gl.lower() in ("i", "he", "she", "you", "we", "they")):
                chosen = cand_mac_gl
                source_authority = "MACULA Hebrew (gloss)"
            else:
                chosen = cand_mac_eng or primary_bdb
                source_authority = "MACULA Hebrew + BDB"
        chosen = re.sub(r"\[[^\]]*\]", "", chosen).strip()
        chosen = re.sub(r"\s+", " ", chosen).strip()
        if not chosen:
            chosen = cand_mac_eng or primary_bdb or cand_mac_gl
        if wtype in ("participle active", "participle passive") and next_morph.startswith("Sp"):
            chosen = re.sub(r"^(?:is|are|was|were)\s+", "", chosen, flags=re.I).strip() or chosen
        if clause_has_explicit_subject:
            stripped = strip_leading_subject_pronoun(chosen, person, number)
            display = stripped or chosen
            amar_display = display
        else:
            display = chosen
            amar_display = chosen

    # 7. Definite article — handle הַ before participle ('that creeps' -> 'that' or 'the')
    elif pos == "particle" and wtype == "definite article":
        if next_pos == "verb" and next_type in ("participle active", "participle passive"):
            display = "the-one"
            amar_display = "that"
            source_authority = "OSHB/MACULA (relative definite article before participle)"
            policy_note = "In Hebrew, the definite article before a participle functions as a relative ('the one who / that ...')."
        else:
            display = "the"
            amar_display = "the"
            source_authority = "OSHB/MACULA (definite article)"

    # 8. Conjunctions
    elif pos == "conjunction":
        if lemma_heb == "וְ" or snum == "2050":
            display = "and"
            amar_display = "and"
            source_authority = "OSHB/MACULA (Hebrew waw conjunction preserved)"
        else:
            display = mac_eng or tahot_gl or mac_gl or "that"
            amar_display = display
            source_authority = "MACULA + Tyndale TAHOT"

    # 9. Prepositions — keep literal Hebrew prepositions, avoid compound duplication ('before before', 'as as', 'for this -fore')
    elif pos == "preposition":
        if snum == "996":
            display = "between"
            amar_display = "between"
            source_authority = "OSHB/BDB 996 (Hebrew bein = between)"
        elif lemma_heb == "אֵת" or snum == "854":
            display = "with"
            amar_display = "with"
            source_authority = "OSHB/BDB 854 (preposition 'with', distinct from object marker 853)"
        elif lemma_heb == "אֶל" or snum == "413":
            display = "to"
            amar_display = "to"
            source_authority = "OSHB/BDB 413 (literal preposition 'to / toward')"
        elif lemma_heb == "לְ" and next_snum == "905":
            display = "to"
            amar_display = ""
            source_authority = "OSHB/BDB 905 (levaddo = alone / by oneself)"
            policy_note = "Hebrew levaddo literally means by separation of him, i.e., alone."
        elif lemma_heb == "כְּ" and next_snum == "5048":
            display = "as"
            amar_display = ""
            source_authority = "OSHB/BDB 5048 (kenegdo = corresponding to him)"
            policy_note = "Hebrew kenegdo literally means as opposite / corresponding to him."
        elif snum == "5048":
            display = "corresponding to" if prev_lemma == "כְּ" else "before"
            amar_display = display
            source_authority = "OSHB/BDB 5048 (neged = opposite / corresponding to)"
        elif snum == "8478":
            display = "in place of" if next_morph.startswith("Sp") else (mac_eng or "under")
            amar_display = display
            source_authority = "OSHB/BDB 8478 (tachat = underneath / in place of)"
        elif lemma_heb == "כְּ" and next_snum == "834":
            display = "as"
            amar_display = "just as"
            source_authority = "OSHB/BDB (compound conjunction ka-asher)"
        elif lemma_heb == "לְ" and next_snum == "559" and next_type == "infinitive construct":
            display = "to"
            amar_display = ""
            source_authority = "OSHB/BDB (Hebrew lemor speech-introducer 'to say' -> 'saying:')"
            policy_note = "Hebrew lemor ('to say') introduces direct speech; Rootline shows 'to saying:', Amarline renders 'saying:'."
        elif lemma_heb == "לְ" and next_snum == "6440":
            # לִפְנֵי = to + face [of] -> avoids "before before"
            display = "to"
            amar_display = "before"
            source_authority = "OSHB/BDB (compound preposition lifnei = 'to face of / before')"
        elif lemma_heb == "בְּ" and next_snum == "8432":
            # בְּתוֹךְ = in + midst [of] -> avoids "in among"
            display = "in"
            amar_display = "in"
            source_authority = "OSHB/BDB (compound preposition be-tokh = 'in the midst of')"
        elif lemma_heb == "עַל" and next_snum == "3651":
            # עַל־כֵּן = upon + thus ('therefore') -> avoids "for this -fore"
            display = "upon"
            amar_display = "upon"
            source_authority = "OSHB/BDB (al-ken = 'upon this / therefore')"
        elif lemma_heb == "מִן" or snum == "4480":
            display = "from" if mac_eng.lower() not in ("more than", "than") else mac_eng.lower()
            amar_display = display
            source_authority = "MACULA + BDB 4480"
        else:
            cand = mac_eng or tahot_gl or mac_gl or PREFIX_PLAIN.get(lemma_heb, "") or primary_bdb
            cand = re.sub(r"\[[^\]]*\]", "", cand).strip()
            if cand.startswith("-"):
                cand = PREFIX_PLAIN.get(lemma_heb, "") or primary_bdb or "for"
            display = cand or "to"
            amar_display = display
            source_authority = "MACULA + Tyndale TAHOT"

    # 10. Specific clean Hebrew idiom/noun fixes that avoid doubled/garbled glosses
    elif snum == "6440" and prev_lemma == "לְ":
        # פְּנֵי inside לִפְנֵי ("to face [of]" in Rootline; "face [of]" absorbed cleanly into "before" in Amarline!)
        display = "face"
        amar_display = ""
        source_authority = "OSHB/BDB 6440 (lifnei = literally 'to the face of', i.e. 'before')"
        policy_note = "Hebrew lifnei is literally 'to the face of'; Rootline shows 'to face', Amarline renders 'before'."
    elif snum == "8432":
        display = "midst"
        amar_display = "midst"
        source_authority = "BDB 8432 (tokh = 'midst / middle')"
    elif snum == "3651" and prev_snum == "5921":
        # כֵּן after עַל -> "this" ("upon this" = therefore; avoids "-fore")
        display = "this"
        amar_display = "this"
        source_authority = "OSHB/BDB 3651 (al-ken = 'upon this / therefore')"
    elif snum == "834" and prev_lemma == "כְּ":
        display = "which"
        amar_display = ""
        source_authority = "OSHB/BDB 834 (ka-asher relative absorbed in English)"
        policy_note = "Hebrew ka-asher renders cleanly as just as without doubling."
    elif snum in ("3808", "408") and (next_pos == "verb" or pos == "adverb"):
        display = "not"
        amar_display = "not"
        source_authority = "OSHB/BDB 3808/408 (Hebrew verbal negation)"
    elif snum == "905" and prev_lemma == "לְ":
        display = "alone"
        amar_display = "alone"
        source_authority = "OSHB/BDB 905 (levaddo = alone)"
    elif snum == "8147" and next_morph.startswith("Sp"):
        display = "both"
        amar_display = "both"
        source_authority = "OSHB/BDB 8147 (shnei + suffix = both of them)"
    elif snum == "8033":
        display = "there"
        amar_display = "there"
        source_authority = "BDB 8033 (sham = 'there / thither')"
    elif snum == "2009":
        display = "behold"
        amar_display = "behold,"
        source_authority = "BDB 2009 (hinneh = 'behold / look')"
    elif snum == "5750":
        # עוֹד -> "still / again" (avoids "remained his standing" in Gen 18:22!)
        display = "still" if next_morph.startswith("Sp") else (mac_eng if mac_eng.lower() in ("still", "again", "yet", "more", "longer") else "still")
        amar_display = display
        source_authority = "BDB 5750 (od = 'still / yet / again')"
    elif snum == "3605":
        # כֹּל: before definite article הַ -> "all" ("all the land", never "every the land"!); otherwise "every / all"
        if next_type == "definite article" or next_morph == "Td":
            display = "all"
            amar_display = "all"
        elif mac_eng.lower() in ("all", "every", "any", "whole"):
            display = mac_eng.lower()
            amar_display = display
        else:
            display = "all"
            amar_display = "all"
        source_authority = "Hebrew grammar (kol + definite = 'all the', kol + indefinite = 'every')"

    # 11. Proper nouns, common nouns, adjectives, pronouns, adverbs, particles
    else:
        if wtype == "proper" or morph.startswith("Np"):
            prev_gl = clean_gloss_text(prev_w.attrib.get("gloss", "")) if prev_w is not None else ""
            same_sdbh = prev_w is not None and prev_w.attrib.get("type") == "proper" and prev_w.attrib.get("sdbh") == a.get("sdbh") and bool(prev_gl)
            display = mac_eng or tahot_gl or mac_gl or (prev_gl if same_sdbh else "") or xlit or strip_niqqud(hebrew)
            amar_display = display
            source_authority = "MACULA + Tyndale TIPNR (proper name)"
        else:
            t_clean = re.sub(r"\[[^\]]*\]", "", tahot_gl).strip()
            t_clean = re.sub(r"\s+of$", "", t_clean, flags=re.IGNORECASE).strip()
            m_clean = mac_eng
            if m_clean.startswith("-"):
                m_clean = ""
            if m_clean.endswith("’s") or m_clean.endswith("'s"):
                m_clean = m_clean[:-2].strip()
            g_clean = re.sub(r"^(?:the|a|an|of)\s+", "", mac_gl, flags=re.IGNORECASE).strip()
            display = m_clean or t_clean or g_clean or primary_bdb or (bdb_defs[0] if bdb_defs else "")
            if not display:
                display = xlit or f"[H{snum}]"
            amar_display = display
            source_authority = "MACULA + Tyndale TAHOT + BDB"

    if pos == "noun" and (next_morph.startswith("Sp") or state == "construct"):
        if display.lower().endswith(" of") and len(display) > 3:
            display = display[:-3].strip()
        if amar_display.lower().endswith(" of") and len(amar_display) > 3:
            amar_display = amar_display[:-3].strip()
    intentionally_absorbed = (
        (snum == "6440" and prev_lemma == "לְ")
        or (lemma_heb == "לְ" and next_snum in ("559", "905"))
        or (lemma_heb == "כְּ" and next_snum == "5048")
        or (prev_snum == "905" and prev_prev_lemma == "לְ")
        or (snum == "834" and prev_lemma == "כְּ")
        or (morph == "Ti" or wtype == "interrogative")
    )
    if not display and morph not in ("Sh", "Sn"):
        display = mac_gl or mac_eng or tahot_gl or primary_bdb or xlit or strip_niqqud(hebrew) or f"[H{snum}]"
        if not amar_display and not intentionally_absorbed:
            amar_display = display

    senses: list[dict[str, str]] = []
    seen_labels: set[str] = set()

    def add_sense(label: str, fit: str, src: str) -> None:
        lbl = clean_space(label)
        if not lbl or lbl.lower() in seen_labels or len(lbl) > 85 or lbl.startswith("-"):
            return
        seen_labels.add(lbl.lower())
        senses.append({"label": lbl, "fit": fit, "source": src})

    if display:
        add_sense(display, f"Primary Line One rendering ({source_authority})", source_authority)
    if mac_eng and mac_eng.lower() != display.lower():
        add_sense(mac_eng, "MACULA contextual English gloss", "MACULA Hebrew")
    t_alt = re.sub(r"\[[^\]]*\]", "", tahot_gl).strip()
    if t_alt and t_alt.lower() != display.lower():
        add_sense(t_alt, "Tyndale House TAHOT morpheme translation", "Tyndale TAHOT")
    for bd in bdb_defs[:5]:
        if bd.lower() != display.lower():
            add_sense(bd, f"Brown-Driver-Briggs lexical sense (BDB {lex_entry.bdb_id})" if lex_entry and lex_entry.bdb_id else "Brown-Driver-Briggs lexicon", "BDB 1906")

    signals: list[dict[str, str]] = []
    if policy_note:
        signals.append({"signal": "Line One structural rule", "weight": "explicit", "assessment": policy_note})
    signals.append({"signal": "Hebrew morphology", "weight": "high", "assessment": f"{morph_info['full']} (OSHB/MACULA code: {morph})."})
    if role and role in CLAUSE_ROLE_PLAIN:
        signals.append({"signal": "Westminster syntax role", "weight": "high", "assessment": f"Functions as {CLAUSE_ROLE_PLAIN[role]} in its clause."})
    if lex_domains or core_domains or sdbh_senses:
        dom_parts = []
        if sdbh_senses:
            dom_parts.append("SDBH sense(s): " + " / ".join(sdbh_senses))
        if lex_domains:
            dom_parts.append("Lexical domain: " + ", ".join(lex_domains))
        if core_domains:
            dom_parts.append("Core domain: " + ", ".join(core_domains))
        weight = "high" if len(sdbh_senses) > 1 else "medium"
        prefix = "Scholarly multi-sense ambiguity flagged by UBS SDBH — " if len(sdbh_senses) > 1 else ""
        signals.append({"signal": "SDBH semantic domain", "weight": weight, "assessment": prefix + "; ".join(dom_parts) + "."})
    if a.get("greek"):
        g_str = a["greek"]
        g_num = f" (G{a['greekstrong']})" if a.get("greekstrong") else ""
        signals.append({"signal": "Septuagint (LXX) witness", "weight": "medium", "assessment": f"Ancient Greek Septuagint renders this word as {g_str}{g_num}."})
    if lex_entry and lex_entry.root_hebrew:
        signals.append({"signal": "Hebrew root (BDB)", "weight": "medium", "assessment": f"Derived from root {lex_entry.root_hebrew} (BDB {lex_entry.bdb_id or 'index'})."})

    pn_info = None
    if wtype == "proper" or morph.startswith("Np"):
        pn_info = get_tahot().lookup_proper_name(strong_x or snum)
        if pn_info and pn_info.get("description"):
            signals.append({"signal": "Proper name identity (TIPNR)", "weight": "medium", "assessment": f"{pn_info['name']} ({pn_info['span']}): {pn_info['description']}"})

    if atom_role in ("marker", "prefix", "suffix") or wtype == "proper":
        confidence = 0.96
    elif len(sdbh_senses) > 1 or snum in LEXICAL_POLICY:
        confidence = 0.80
    elif mac_eng and t_alt and mac_eng.lower() == t_alt.lower():
        confidence = 0.94
    else:
        confidence = 0.86

    alternates = [{"label": s["label"], "fit": s["fit"], "source": s["source"], "confidence": round(max(0.65, confidence - idx * 0.06), 2)} for idx, s in enumerate(senses)]
    gloss_summary = " / ".join(s["label"] for s in senses[:3]) if len(senses) > 1 else display
    note_parts = []
    if policy_note:
        note_parts.append(policy_note)
    if lex_entry and lex_entry.strong_meaning and atom_role == "word" and wtype != "proper":
        note_parts.append(f"Strong H{snum}: {lex_entry.strong_meaning[:160]}")

    return {
        "xml_id": a.get(XML_ID_ATTR, ""),
        "text": hebrew,
        "transliteration": xlit,
        "lemma": strong_x or snum or lemma_heb,
        "lemma_hebrew": lemma_heb,
        "strong_num": snum,
        "bdb_id": lex_entry.bdb_id if lex_entry else "",
        "root_id": lex_entry.root_id if lex_entry else "",
        "root_hebrew": lex_entry.root_hebrew if lex_entry else "",
        "morph": morph,
        "morph_hint": morph_info["short"],
        "morph_full": morph_info["full"],
        "stem": stem,
        "verb_type": morph_info["verb_type"],
        "state": state,
        "number": number,
        "clause_role": role,
        "clause_role_plain": CLAUSE_ROLE_PLAIN.get(role, ""),
        "frame_links": parse_frame_links(a.get("frame", "")),
        "subjref": a.get("subjref", ""),
        "lxx_greek": a.get("greek", ""),
        "lxx_strong": a.get("greekstrong", ""),
        "sdbh_id": a.get("sdbh", ""),
        "sdbh_senses": sdbh_senses,
        "lex_domains": lex_domains,
        "core_domains": core_domains,
        "macula_english": mac_eng,
        "macula_gloss": mac_gl,
        "tahot_gloss": tahot_gl,
        "proper_name": pn_info,
        "display": display,
        "amar_display": amar_display,
        "gloss": gloss_summary,
        "atom_label": " / ".join(s["label"] for s in senses[:2]) if (len(senses) >= 2 and (len(sdbh_senses) > 1 or snum in LEXICAL_POLICY)) else display,
        "role": atom_role,
        "confidence": confidence,
        "alternates": alternates,
        "senses": senses,
        "selection_signals": signals,
        "note": " ".join(note_parts),
        "is_inf_abs_pair": is_inf_abs_pair,
        "source_authority": source_authority,
    }
