#!/usr/bin/env python3
"""Plain-English Hebrew morphology decoder, transparent lexical policy, and gloss utilities."""

from __future__ import annotations

import re
from typing import Any

# Transparent, documented Line One lexical policy (zero silent theological smoothing).
# Every rule here is surfaced explicitly in the Method & Sources inspector.
LEXICAL_POLICY: dict[str, dict[str, Any]] = {
    "3068": {
        "display": "YHWH",
        "gloss": "YHWH (divine name)",
        "reason": "Preserves the Hebrew Tetragrammaton YHWH instead of substituting the traditional title 'the LORD' (LXX kyrios).",
    },
    "430": {
        "display": "Gods",
        "gloss": "God / gods / Elohim",
        "reason": "Elohim is morphologically plural; Line One keeps plural form visible and tags singular-verb vs plural-verb grammar.",
    },
    "853": {
        "display": "→",
        "gloss": "marks definite direct object (et)",
        "reason": "Hebrew particle et (אֵת) flags a definite direct object. English normally deletes it; Line One keeps it inspectable.",
    },
    "8064": {
        "display": "skies",
        "gloss": "skies / heavens",
        "reason": "Hebrew shamayim is plural/dual in form and spans physical sky and cosmic heavens.",
    },
    "776": {
        "display": "land",
        "gloss": "land / earth / ground",
        "reason": "Preserves the single Hebrew lemma erets across both cosmic ('the land') and territorial ('from your land') contexts.",
    },
    "7307": {
        "display": "spirit/wind",
        "gloss": "spirit / wind / breath",
        "reason": "Hebrew ruach carries wind, breath, and divine spirit simultaneously; SDBH marks both domains in Gen 1:2.",
    },
    "127": {
        "display": "ground",
        "gloss": "ground / arable soil (adamah)",
        "reason": "Preserves the Hebrew root wordplay linking adam (human) to adamah (ground).",
    },
    "6763": {
        "display": "side",
        "gloss": "side / rib / flank",
        "reason": "Hebrew tsela normally denotes side/flank/beam across the Hebrew Bible; 'rib' is a narrow traditional reading.",
    },
}

STEM_PLAIN = {
    "qal": "Qal (simple active)",
    "niphal": "Niphal (passive / reflexive)",
    "piel": "Piel (intensive / factitive)",
    "pual": "Pual (intensive passive)",
    "hiphil": "Hiphil (causative)",
    "hophal": "Hophal (causative passive)",
    "hithpael": "Hithpael (reflexive / iterative)",
    "polel": "Polel (intensive active)",
    "polal": "Polal (intensive passive)",
    "hithpolel": "Hithpolel (reflexive intensive)",
    "pilpel": "Pilpel (reduplicated intensive)",
    "hishtaphel": "Hishtaphel (reflexive — bow low)",
    "poel": "Poel (intensive)",
    "peal": "Peal (Aramaic simple)",
}

VERB_TYPE_PLAIN = {
    "qatal": "Perfect / Qatal (completed action)",
    "yiqtol": "Imperfect / Yiqtol (incomplete / future / modal)",
    "wayyiqtol": "Wayyiqtol (narrative sequence)",
    "weqatal": "Weqatal (consecutive perfect)",
    "imperative": "Imperative (command)",
    "jussive": "Jussive (volitional / 'let ...')",
    "cohortative": "Cohortative (1st-person resolve / 'let me/us ...')",
    "participle active": "Active Participle",
    "participle passive": "Passive Participle",
    "infinitive construct": "Infinitive Construct",
    "infinitive absolute": "Infinitive Absolute (verbal intensifier)",
}

MORPH_STEM_CODE = {
    "q": "qal", "N": "niphal", "p": "piel", "P": "pual",
    "h": "hiphil", "H": "hophal", "t": "hithpael", "o": "polel",
    "O": "polal", "r": "hithpolel", "m": "poel", "l": "pilpel", "v": "hishtaphel",
}

MORPH_CONJ_CODE = {
    "p": "Perfect (Qatal)", "q": "Sequential Perfect (Weqatal)",
    "i": "Imperfect (Yiqtol)", "w": "Narrative Sequence (Wayyiqtol)",
    "h": "Cohortative", "j": "Jussive", "v": "Imperative",
    "r": "Active Participle", "s": "Passive Participle",
    "a": "Infinitive Absolute", "c": "Infinitive Construct",
}

PERSON_PLAIN = {"1": "1st person", "2": "2nd person", "3": "3rd person", "first": "1st person", "second": "2nd person", "third": "3rd person"}
GENDER_PLAIN = {"m": "masculine", "f": "feminine", "c": "common", "b": "both", "masculine": "masculine", "feminine": "feminine", "common": "common", "both": "both"}
NUMBER_PLAIN = {"s": "singular", "p": "plural", "d": "dual", "singular": "singular", "plural": "plural", "dual": "dual"}
STATE_PLAIN = {"a": "absolute", "c": "construct ('... of')", "d": "determined", "absolute": "absolute", "construct": "construct ('... of')"}

SUFFIX_POSS = {
    "Sp1cs": "my", "Sp1cp": "our",
    "Sp2ms": "your", "Sp2fs": "your", "Sp2mp": "your", "Sp2fp": "your",
    "Sp3ms": "his", "Sp3fs": "her", "Sp3mp": "their", "Sp3fp": "their",
}

SUFFIX_OBJ = {
    "Sp1cs": "me", "Sp1cp": "us",
    "Sp2ms": "you", "Sp2fs": "you", "Sp2mp": "you", "Sp2fp": "you",
    "Sp3ms": "him", "Sp3fs": "her", "Sp3mp": "them", "Sp3fp": "them",
}

SUFFIX_SUBJ = {
    "Sp1cs": "I", "Sp1cp": "we",
    "Sp2ms": "you", "Sp2fs": "you", "Sp2mp": "you", "Sp2fp": "you",
    "Sp3ms": "he", "Sp3fs": "she", "Sp3mp": "they", "Sp3fp": "they",
}

CLAUSE_ROLE_PLAIN = {
    "v": "Verb (clause predicate)",
    "s": "Subject",
    "o": "Direct Object",
    "o2": "Secondary Object",
    "io": "Indirect Object",
    "pp": "Prepositional Phrase",
    "p": "Nominal Predicate",
    "adv": "Adverbial Modifier",
    "c": "Clause Complement",
}

PREFIX_PLAIN = {
    "וְ": "and", "בְּ": "in", "לְ": "to", "מִ": "from",
    "מֵ": "from", "כְּ": "as", "הַ": "the", "הָ": "the", "הֶ": "the", "שֶׁ": "that",
}

IRREGULAR_GERUNDS = {
    "be": "being", "die": "dying", "lie": "lying", "tie": "tying",
    "see": "seeing", "flee": "fleeing", "free": "freeing",
    "eat": "eating", "go": "going", "do": "doing", "say": "saying",
    "give": "giving", "take": "taking", "make": "making", "have": "having",
    "come": "coming", "become": "becoming", "know": "knowing",
    "live": "living", "leave": "leaving", "bless": "blessing",
    "multiply": "multiplying", "increase": "increasing",
    "return": "returning", "visit": "visiting", "remember": "remembering",
    "steal": "stealing", "tear": "tearing", "buy": "buying",
    "sell": "selling", "rule": "ruling", "reign": "reigning",
    "keep": "keeping", "weep": "weeping", "hear": "hearing", "listen": "listening",
}


PAST_TO_BASE = {
    "went": "go", "gone": "go", "came": "come", "made": "make", "done": "do", "did": "do",
    "said": "say", "gave": "give", "given": "give", "took": "take", "taken": "take",
    "saw": "see", "seen": "see", "knew": "know", "known": "know", "found": "find",
    "heard": "hear", "told": "tell", "ate": "eat", "eaten": "eat", "spoke": "speak",
    "spoken": "speak", "stood": "stand", "sat": "sit", "fell": "fall", "fallen": "fall",
    "sent": "send", "built": "build", "kept": "keep", "left": "leave", "slept": "sleep",
    "wrote": "write", "written": "write", "brought": "bring", "held": "hold", "bore": "bear",
    "born": "bear", "began": "begin", "fled": "flee", "struck": "strike", "swore": "swear",
    "rose": "rise", "risen": "rise", "dwelt": "dwell", "met": "meet", "laid": "lay", "put": "put",
    "set": "set", "cut": "cut", "cast": "cast", "led": "lead", "drank": "drink",
    "ran": "run", "wept": "weep", "bought": "buy", "sold": "sell", "stole": "steal",
    "tore": "tear", "sought": "seek", "fought": "fight", "taught": "teach", "caught": "catch",
    "thought": "think", "drew": "draw", "grew": "grow", "threw": "throw", "blew": "blow",
    "chose": "choose", "chosen": "choose", "broke": "break", "broken": "break",
    "forgave": "forgive", "forgot": "forget", "hid": "hide", "hidden": "hide",
    "smote": "strike", "slew": "slay", "slain": "slay", "woke": "wake", "awoke": "awake",
    "died": "die", "departed": "depart", "created": "create", "returned": "return", "touched": "touch",
    "finished": "finish", "completed": "complete", "commanded": "command", "blessed": "bless",
    "cursed": "curse", "called": "call", "lived": "live", "loved": "love", "hated": "hate",
    "walked": "walk", "worked": "work", "served": "serve", "opened": "open", "closed": "close",
    "lifted": "lift", "entered": "enter", "passed": "pass", "turned": "turn", "answered": "answer",
    "remembered": "remember", "feared": "fear", "obeyed": "obey", "listened": "listen",
    "looked": "look", "asked": "ask", "offered": "offer", "killed": "kill", "saved": "save",
    "delivered": "deliver", "possessed": "possess", "inherited": "inherit", "planted": "plant",
    "formed": "form", "shaped": "shape", "named": "name", "moved": "move", "rested": "rest",
}

SILENT_E_STEMS = {
    "creat", "liv", "lov", "mov", "nam", "sav", "serv", "us", "divid", "caus",
    "receiv", "believ", "continu", "complet", "declar", "prepar", "escap", "hat",
    "judg", "rul", "chang", "plac", "leav", "giv", "tak", "mak", "com", "se",
}


def to_base_verb(word: str) -> str:
    w = (word or "").strip().lower()
    if w in PAST_TO_BASE:
        return PAST_TO_BASE[w]
    if w.endswith("ied") and len(w) > 4:
        return w[:-3] + "y"
    if w.endswith("ed") and len(w) > 4:
        stem = w[:-2]
        if stem in SILENT_E_STEMS:
            return stem + "e"
        if len(stem) >= 2 and stem[-1] == stem[-2] and stem[-1] in "bdgmnprt":
            return stem[:-1]
        return stem
    return w


def make_gerund(verb_phrase: str) -> str:
    """Turn an English base verb phrase (e.g. 'bless', 'increase', 'die') into a clean -ing gerund."""
    s = re.sub(r"^(?:to|will|shall|may|might|must|can|should|would|did|does|do|has|have|had)\s+", "", (verb_phrase or "").strip().lower())
    s = re.sub(r"^(?:i|you|he|she|it|we|they)\s+", "", s)
    s = re.sub(r"^(?:will|shall|may|might|must|can|should|would|did|does|do|has|have|had)\s+", "", s)
    s = re.sub(r"^(?:be|been)\s+", "", s)
    parts = s.split()
    if len(parts) >= 2 and parts[0] in ("is", "are", "was", "were", "am"):
        return "being " + parts[1]
    if parts and parts[0] in ("is", "are", "was", "were", "am", "be"):
        return "being"
    first = parts[0] if parts else ""
    if not first or not first.isalpha() or first in ("i", "you", "he", "she", "it", "we", "they"):
        return "acting"
    first = to_base_verb(first)
    if first in IRREGULAR_GERUNDS:
        return IRREGULAR_GERUNDS[first]
    # Handle past tense common endings gently if a finite gloss slipped in
    if first.endswith("ing") and len(first) > 4:
        return first
    if first.endswith("ie"):
        return first[:-2] + "ying"
    if first.endswith("e") and not first.endswith("ee"):
        return first[:-1] + "ing"
    if re.search(r"[^aeiou][aeiou][bdgmnprt]$", first) and len(first) <= 4:
        return first + first[-1] + "ing"
    return first + "ing"


def decode_morph_plain(morph: str, attrib: dict[str, str] | None = None) -> dict[str, str]:
    """Decode OSHB/MACULA morphology into plain English."""
    a = attrib or {}
    code = (morph or "").strip()
    if code.startswith("H") and len(code) > 1:
        code = code[1:]

    pos = a.get("pos", "")
    wtype = a.get("type", "")
    stem = a.get("stem", "")
    person = a.get("person", "")
    gender = a.get("gender", "")
    number = a.get("number", "")
    state = a.get("state", "")

    pieces: list[str] = []
    short = ""
    if pos == "verb" or code.startswith("V"):
        short = "verb"
        pieces.append("Verb")
        st = stem or MORPH_STEM_CODE.get(code[1:2], "")
        if st:
            pieces.append(STEM_PLAIN.get(st, st))
        vt = VERB_TYPE_PLAIN.get(wtype) or MORPH_CONJ_CODE.get(code[2:3], "")
        if vt:
            pieces.append(vt)
        p_txt = PERSON_PLAIN.get(person) or (PERSON_PLAIN.get(code[3:4], "") if len(code) > 3 and code[2:3] not in ("r", "s", "a", "c") else "")
        g_txt = GENDER_PLAIN.get(gender) or ""
        n_txt = NUMBER_PLAIN.get(number) or ""
        pgn = " ".join(x for x in (p_txt, g_txt, n_txt) if x)
        if pgn:
            pieces.append(pgn)
        if state == "construct" or (code.endswith("c") and code[2:3] in ("r", "s")):
            pieces.append("construct")
    elif pos == "noun" or code.startswith("N"):
        short = "proper noun" if (wtype == "proper" or code.startswith("Np")) else "noun"
        pieces.append("Proper noun" if short == "proper noun" else "Common noun")
        if gender:
            pieces.append(GENDER_PLAIN.get(gender, gender))
        if number:
            pieces.append(NUMBER_PLAIN.get(number, number))
        if state:
            pieces.append(STATE_PLAIN.get(state, state))
    elif pos == "adjective" or code.startswith("A"):
        short = "adjective"
        pieces.append("Adjective" if wtype != "cardinal number" else "Number")
        if gender:
            pieces.append(GENDER_PLAIN.get(gender, gender))
        if number:
            pieces.append(NUMBER_PLAIN.get(number, number))
        if state:
            pieces.append(STATE_PLAIN.get(state, state))
    elif pos == "suffix" or code.startswith("S"):
        if wtype == "pronominal" or code.startswith("Sp"):
            short = "pronominal suffix"
            pieces.append("Pronominal suffix")
            p_txt = PERSON_PLAIN.get(person) or PERSON_PLAIN.get(code[2:3], "")
            g_txt = GENDER_PLAIN.get(gender) or GENDER_PLAIN.get(code[3:4], "")
            n_txt = NUMBER_PLAIN.get(number) or NUMBER_PLAIN.get(code[4:5], "")
            pgn = " ".join(x for x in (p_txt, g_txt, n_txt) if x)
            if pgn:
                pieces.append(pgn)
        elif wtype == "directional he" or code == "Sd":
            short = "directional suffix"
            pieces.append("Directional suffix (-ah: 'toward ...')")
        elif wtype == "paragogic he" or code == "Sh":
            short = "paragogic suffix"
            pieces.append("Paragogic -ah suffix (volitional / poetic emphasis)")
        elif wtype == "paragogic nun" or code == "Sn":
            short = "paragogic nun"
            pieces.append("Paragogic -n suffix (archaic / emphatic verb ending)")
        else:
            short = "suffix"
            pieces.append(f"Suffix ({wtype or code})")
    elif pos == "pronoun" or code.startswith("P"):
        short = "pronoun"
        pieces.append(f"{wtype.title()} pronoun" if wtype else "Pronoun")
        pgn = " ".join(x for x in (PERSON_PLAIN.get(person, ""), GENDER_PLAIN.get(gender, ""), NUMBER_PLAIN.get(number, "")) if x)
        if pgn:
            pieces.append(pgn)
    elif pos == "preposition" or code.startswith("R"):
        short = "preposition"
        pieces.append("Preposition")
    elif pos == "conjunction" or code.startswith("C"):
        short = "conjunction"
        pieces.append("Conjunction")
    elif pos == "particle" or code.startswith("T"):
        if wtype == "direct object marker" or code == "To":
            short = "object marker"
            pieces.append("Definite direct object marker (אֵת)")
        elif wtype == "definite article" or code == "Td":
            short = "definite article"
            pieces.append("Definite article ('the')")
        elif wtype == "negative" or code == "Tn":
            short = "negative particle"
            pieces.append("Negative particle")
        elif wtype == "relative" or code == "Tr":
            short = "relative particle"
            pieces.append("Relative particle ('who / which / that')")
        elif wtype == "interrogative" or code == "Ti":
            short = "interrogative"
            pieces.append("Interrogative marker ('?')")
        elif wtype == "demonstrative" or code == "Tm":
            short = "demonstrative"
            pieces.append("Demonstrative particle")
        else:
            short = "particle"
            pieces.append(f"Particle ({wtype})" if wtype else "Particle")
    elif pos == "adverb" or code.startswith("D"):
        short = "adverb"
        pieces.append("Adverb")
    else:
        short = pos or code or "word"
        pieces.append(short.title())

    return {
        "short": short,
        "full": " · ".join(pieces),
        "stem": stem,
        "verb_type": wtype if short == "verb" else "",
        "state": state,
        "number": number,
    }


def clean_gloss_text(text: str) -> str:
    if not text:
        return ""
    s = text.strip()
    s = re.sub(r"<[^>]*>", "", s)
    s = re.sub(r"\b(\w+)\s*~\s*\1\b", r"\1", s, flags=re.IGNORECASE)
    s = s.replace("~", " ").replace(".", " ").replace("(", "").replace(")", "").replace("[", "").replace("]", "")
    return re.sub(r"\s+", " ", s).strip()


def strip_leading_subject_pronoun(text: str, person: str, number: str) -> str:
    """Drop verb-encoded subject pronouns when an explicit Hebrew Subject noun is present in the clause."""
    if not text:
        return text
    s = text.strip()
    if person == "third":
        pron = r"(?:he|she|it)" if number == "singular" else r"(?:they)"
    elif person == "first":
        pron = r"(?:I)" if number == "singular" else r"(?:we)"
    elif person == "second":
        pron = r"(?:you)"
    else:
        return s

    # Case 1: leading pronoun ("he said", "they went", "he had made")
    s2 = re.sub(rf"^{pron}\s+", "", s, flags=re.IGNORECASE)
    if s2 != s and s2:
        return s2
    # Case 2: auxiliary + pronoun ("did he say", "will he go", "may they rule")
    s3 = re.sub(rf"^(did|does|do|will|shall|may|might|must|can|could|would|should|has|have|had|was|were|is|are)\s+{pron}\s+", r"\1 ", s, flags=re.IGNORECASE)
    if s3 != s and s3:
        return s3
    return s


def normalize_strong_num(raw: str) -> str:
    m = re.search(r"0*(\d+)", raw or "")
    return m.group(1) if m else ""


def parse_frame_links(frame_str: str) -> list[dict[str, str]]:
    if not frame_str:
        return []
    role_names = {
        "AA": "Causer",
        "A0": "Agent / Subject",
        "A1": "Patient / Object",
        "A2": "Recipient / Goal",
        "A3": "Instrument / Source",
    }
    out = []
    for chunk in frame_str.split(";"):
        chunk = chunk.strip()
        if ":" not in chunk:
            continue
        rkey, target = chunk.split(":", 1)
        rkey = rkey.strip()
        target = target.strip()
        if not target:
            continue
        out.append({"role": role_names.get(rkey, rkey), "target_id": f"o{target}" if not target.startswith("o") else target})
    return out
