#!/usr/bin/env python3
"""Pinned, hash-verified multi-authority Hebrew scholarly data loaders."""

from __future__ import annotations

import collections
import hashlib
import json
import re
import unicodedata
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path
from xml.etree import ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = ROOT / "data"
SOURCES_DIR = DATA_DIR / "sources"
MANIFEST_PATH = DATA_DIR / "source_manifest.json"
NS_LEX = {"l": "http://openscriptures.github.com/morphhb/namespace"}
TANAKH_BOOKS: dict[str, dict[str, object]] = {
    "Gen":  {"num": "001", "title": "Genesis",         "macula_prefix": "01-Gen", "macula_ref": "GEN", "tahot_prefix": "Gen", "chapters": 50},
    "Exod": {"num": "002", "title": "Exodus",          "macula_prefix": "02-Exo", "macula_ref": "EXO", "tahot_prefix": "Exo", "chapters": 40},
    "Lev":  {"num": "003", "title": "Leviticus",       "macula_prefix": "03-Lev", "macula_ref": "LEV", "tahot_prefix": "Lev", "chapters": 27},
    "Num":  {"num": "004", "title": "Numbers",         "macula_prefix": "04-Num", "macula_ref": "NUM", "tahot_prefix": "Num", "chapters": 36},
    "Deut": {"num": "005", "title": "Deuteronomy",     "macula_prefix": "05-Deu", "macula_ref": "DEU", "tahot_prefix": "Deu", "chapters": 34},
    "Josh": {"num": "006", "title": "Joshua",          "macula_prefix": "06-Jos", "macula_ref": "JOS", "tahot_prefix": "Jos", "chapters": 24},
    "Judg": {"num": "007", "title": "Judges",          "macula_prefix": "07-Jdg", "macula_ref": "JDG", "tahot_prefix": "Jdg", "chapters": 21},
    "Ruth": {"num": "008", "title": "Ruth",            "macula_prefix": "08-Rut", "macula_ref": "RUT", "tahot_prefix": "Rut", "chapters": 4},
    "1Sam": {"num": "009", "title": "1 Samuel",        "macula_prefix": "09-1Sa", "macula_ref": "1SA", "tahot_prefix": "1Sa", "chapters": 31},
    "2Sam": {"num": "010", "title": "2 Samuel",        "macula_prefix": "10-2Sa", "macula_ref": "2SA", "tahot_prefix": "2Sa", "chapters": 24},
    "1Kgs": {"num": "011", "title": "1 Kings",         "macula_prefix": "11-1Ki", "macula_ref": "1KI", "tahot_prefix": "1Ki", "chapters": 22},
    "2Kgs": {"num": "012", "title": "2 Kings",         "macula_prefix": "12-2Ki", "macula_ref": "2KI", "tahot_prefix": "2Ki", "chapters": 25},
    "1Chr": {"num": "013", "title": "1 Chronicles",    "macula_prefix": "13-1Ch", "macula_ref": "1CH", "tahot_prefix": "1Ch", "chapters": 29},
    "2Chr": {"num": "014", "title": "2 Chronicles",    "macula_prefix": "14-2Ch", "macula_ref": "2CH", "tahot_prefix": "2Ch", "chapters": 36},
    "Ezra": {"num": "015", "title": "Ezra",            "macula_prefix": "15-Ezr", "macula_ref": "EZR", "tahot_prefix": "Ezr", "chapters": 10},
    "Neh":  {"num": "016", "title": "Nehemiah",        "macula_prefix": "16-Neh", "macula_ref": "NEH", "tahot_prefix": "Neh", "chapters": 13},
    "Esth": {"num": "017", "title": "Esther",          "macula_prefix": "17-Est", "macula_ref": "EST", "tahot_prefix": "Est", "chapters": 10},
    "Job":  {"num": "018", "title": "Job",             "macula_prefix": "18-Job", "macula_ref": "JOB", "tahot_prefix": "Job", "chapters": 42},
    "Ps":   {"num": "019", "title": "Psalms",          "macula_prefix": "19-Psa", "macula_ref": "PSA", "tahot_prefix": "Psa", "chapters": 150},
    "Prov": {"num": "020", "title": "Proverbs",        "macula_prefix": "20-Pro", "macula_ref": "PRO", "tahot_prefix": "Pro", "chapters": 31},
    "Eccl": {"num": "021", "title": "Ecclesiastes",    "macula_prefix": "21-Ecc", "macula_ref": "ECC", "tahot_prefix": "Ecc", "chapters": 12},
    "Song": {"num": "022", "title": "Song of Songs",   "macula_prefix": "22-Sng", "macula_ref": "SNG", "tahot_prefix": "Sng", "chapters": 8},
    "Isa":  {"num": "023", "title": "Isaiah",          "macula_prefix": "23-Isa", "macula_ref": "ISA", "tahot_prefix": "Isa", "chapters": 66},
    "Jer":  {"num": "024", "title": "Jeremiah",        "macula_prefix": "24-Jer", "macula_ref": "JER", "tahot_prefix": "Jer", "chapters": 52},
    "Lam":  {"num": "025", "title": "Lamentations",    "macula_prefix": "25-Lam", "macula_ref": "LAM", "tahot_prefix": "Lam", "chapters": 5},
    "Ezek": {"num": "026", "title": "Ezekiel",         "macula_prefix": "26-Ezk", "macula_ref": "EZK", "tahot_prefix": "Ezk", "chapters": 48},
    "Dan":  {"num": "027", "title": "Daniel",          "macula_prefix": "27-Dan", "macula_ref": "DAN", "tahot_prefix": "Dan", "chapters": 12},
    "Hos":  {"num": "028", "title": "Hosea",           "macula_prefix": "28-HOS", "macula_ref": "HOS", "tahot_prefix": "Hos", "chapters": 14},
    "Joel": {"num": "029", "title": "Joel",            "macula_prefix": "29-Jol", "macula_ref": "JOL", "tahot_prefix": "Jol", "chapters": 4},
    "Amos": {"num": "030", "title": "Amos",            "macula_prefix": "30-Amo", "macula_ref": "AMO", "tahot_prefix": "Amo", "chapters": 9},
    "Obad": {"num": "031", "title": "Obadiah",         "macula_prefix": "31-Oba", "macula_ref": "OBA", "tahot_prefix": "Oba", "chapters": 1},
    "Jonah":{"num": "032", "title": "Jonah",           "macula_prefix": "32-Jon", "macula_ref": "JON", "tahot_prefix": "Jon", "chapters": 4},
    "Mic":  {"num": "033", "title": "Micah",           "macula_prefix": "33-Mic", "macula_ref": "MIC", "tahot_prefix": "Mic", "chapters": 7},
    "Nah":  {"num": "034", "title": "Nahum",           "macula_prefix": "34-Nam", "macula_ref": "NAM", "tahot_prefix": "Nam", "chapters": 3},
    "Hab":  {"num": "035", "title": "Habakkuk",        "macula_prefix": "35-Hab", "macula_ref": "HAB", "tahot_prefix": "Hab", "chapters": 3},
    "Zeph": {"num": "036", "title": "Zephaniah",       "macula_prefix": "36-Zep", "macula_ref": "ZEP", "tahot_prefix": "Zep", "chapters": 3},
    "Hag":  {"num": "037", "title": "Haggai",          "macula_prefix": "37-Hag", "macula_ref": "HAG", "tahot_prefix": "Hag", "chapters": 2},
    "Zech": {"num": "038", "title": "Zechariah",       "macula_prefix": "38-Zec", "macula_ref": "ZEC", "tahot_prefix": "Zec", "chapters": 14},
    "Mal":  {"num": "039", "title": "Malachi",         "macula_prefix": "39-Mal", "macula_ref": "MAL", "tahot_prefix": "Mal", "chapters": 3},
}
PENTATEUCH_BOOKS: dict[str, dict[str, object]] = {k: TANAKH_BOOKS[k] for k in ("Gen", "Exod", "Lev", "Num", "Deut")}
TAHOT_TO_OSIS: dict[str, str] = {str(cfg["tahot_prefix"]): code for code, cfg in TANAKH_BOOKS.items()}
SDBH_NUM_TO_OSIS: dict[str, str] = {str(cfg["num"]): code for code, cfg in TANAKH_BOOKS.items()}

XML_ID_ATTR = "{http://www.w3.org/XML/1998/namespace}id"


def strip_niqqud(text: str) -> str:
    if not text:
        return ""
    return "".join(ch for ch in unicodedata.normalize("NFD", text) if "\u05d0" <= ch <= "\u05ea")


def clean_space(text: str) -> str:
    return re.sub(r"\s+", " ", (text or "").replace("\u200f", "").replace("\u200e", "")).strip()


def verify_source_manifest(strict: bool = True) -> dict:
    if not MANIFEST_PATH.exists():
        raise FileNotFoundError(f"Missing pinned source manifest: {MANIFEST_PATH}")
    manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    failures = []
    checked = 0
    for entry in manifest.get("files", []):
        rel = entry["path"]
        target = ROOT / rel
        if not target.exists():
            failures.append(f"missing: {rel}")
            continue
        actual = hashlib.sha256(target.read_bytes()).hexdigest()
        if actual != entry["sha256"]:
            failures.append(f"hash mismatch: {rel}")
            continue
        checked += 1
    if strict and failures:
        raise RuntimeError(f"Source manifest verification failed ({len(failures)} issues): {failures[:5]}")
    return {
        "ok": not failures,
        "checked_files": checked,
        "failures": failures,
        "sources": manifest.get("sources", {}),
        "generated_at": manifest.get("generated_at"),
    }


@dataclass
class LexiconEntry:
    aug_key: str
    strong_num: str
    lex_id: str
    hebrew: str
    xlit: str
    primary_def: str
    bdb_id: str
    bdb_defs: list[str] = field(default_factory=list)
    root_id: str = ""
    root_hebrew: str = ""
    strong_meaning: str = ""
    strong_usage: str = ""


@dataclass
class OpenScripturesLexicon:
    """Homograph-safe BDB + Strongs + root-family lexicon loaded from Open Scriptures XML."""

    aug_to_id: dict[str, str] = field(default_factory=dict)
    id_to_raw: dict[str, dict] = field(default_factory=dict)
    strong_to_ids: dict[str, list[str]] = field(default_factory=lambda: collections.defaultdict(list))
    bdb_defs: dict[str, list[str]] = field(default_factory=dict)
    strong_entries: dict[str, dict] = field(default_factory=dict)
    _cache: dict[str, LexiconEntry | None] = field(default_factory=dict)

    @classmethod
    def load(cls) -> "OpenScripturesLexicon":
        inst = cls()
        lex_dir = SOURCES_DIR / "oshb_lexicon"
        if not (lex_dir / "AugIndex.xml").exists():
            return inst

        aug_root = ET.parse(lex_dir / "AugIndex.xml").getroot()
        for w in aug_root.findall("l:w", NS_LEX):
            aug_key = (w.attrib.get("aug") or "").strip().lower()
            eid = (w.text or "").strip()
            if aug_key and eid:
                inst.aug_to_id[aug_key] = eid

        bdb_root = ET.parse(lex_dir / "BrownDriverBriggs.xml").getroot()
        for entry in bdb_root.findall(".//l:entry", NS_LEX):
            bid = entry.attrib.get("id", "")
            if not bid:
                continue
            defs: list[str] = []
            seen: set[str] = set()
            for d in entry.findall(".//l:def", NS_LEX):
                val = clean_space("".join(d.itertext())).strip(" ,;.")
                if val and val.lower() not in seen and len(val) <= 90:
                    seen.add(val.lower())
                    defs.append(val)
                if len(defs) >= 8:
                    break
            inst.bdb_defs[bid] = defs

        strong_root = ET.parse(lex_dir / "HebrewStrong.xml").getroot()
        for entry in strong_root.findall(".//l:entry", NS_LEX):
            sid = entry.attrib.get("id", "").lstrip("Hh0")
            m_el = entry.find("l:meaning", NS_LEX)
            u_el = entry.find("l:usage", NS_LEX)
            inst.strong_entries[sid] = {
                "meaning": clean_space("".join(m_el.itertext())) if m_el is not None else "",
                "usage": clean_space("".join(u_el.itertext())) if u_el is not None else "",
            }

        li_root = ET.parse(lex_dir / "LexicalIndex.xml").getroot()
        for part in li_root.findall("l:part", NS_LEX):
            lang = part.attrib.get("{http://www.w3.org/XML/1998/namespace}lang", "heb")
            if lang != "heb":
                continue
            for entry in part.findall("l:entry", NS_LEX):
                eid = entry.attrib.get("id", "")
                if not eid:
                    continue
                w_el = entry.find("l:w", NS_LEX)
                def_el = entry.find("l:def", NS_LEX)
                xref = entry.find("l:xref", NS_LEX)
                etym = entry.find("l:etym", NS_LEX)
                strong = (xref.attrib.get("strong", "") if xref is not None else "").lstrip("0")
                etym_type = etym.attrib.get("type", "") if etym is not None else ""
                etym_root = etym.attrib.get("root", "") if etym is not None else ""
                etym_text = clean_space(etym.text or "") if etym is not None else ""
                rec = {
                    "id": eid,
                    "hebrew": clean_space(w_el.text or "") if w_el is not None else "",
                    "xlit": (w_el.attrib.get("xlit", "") if w_el is not None else "").strip(),
                    "def": clean_space("".join(def_el.itertext())) if def_el is not None else "",
                    "bdb": (xref.attrib.get("bdb", "") if xref is not None else "").strip(),
                    "strong": strong,
                    "etym_type": etym_type,
                    "etym_root": etym_root,
                    "etym_text": etym_text,
                }
                inst.id_to_raw[eid] = rec
                if strong:
                    inst.strong_to_ids[strong].append(eid)
        return inst

    def _normalize_aug(self, raw_lemma: str) -> tuple[str, str]:
        s = (raw_lemma or "").strip()
        m = re.search(r"0*(\d+)\s*([a-zA-Z])?", s)
        if not m:
            return ("", "")
        num = m.group(1)
        suf = (m.group(2) or "").lower()
        return (f"{num}{suf}", num)

    def lookup(self, raw_lemma: str, hebrew_lemma: str = "") -> LexiconEntry | None:
        aug_key, num = self._normalize_aug(raw_lemma)
        if not num:
            return None
        cache_key = f"{aug_key}|{strip_niqqud(hebrew_lemma)}"
        if cache_key in self._cache:
            return self._cache[cache_key]

        eid = self.aug_to_id.get(aug_key)
        if not eid:
            candidates = []
            for k in (f"{num}a", num):
                if k in self.aug_to_id:
                    candidates.append(self.aug_to_id[k])
            for cid in self.strong_to_ids.get(num, []):
                if cid not in candidates:
                    candidates.append(cid)
            if hebrew_lemma and len(candidates) > 1:
                target_cons = strip_niqqud(hebrew_lemma)
                for cid in candidates:
                    rec = self.id_to_raw.get(cid)
                    if rec and strip_niqqud(rec["hebrew"]) == target_cons:
                        eid = cid
                        break
            if not eid and candidates:
                eid = candidates[0]

        rec = self.id_to_raw.get(eid) if eid else None
        st = self.strong_entries.get(num, {})
        if not rec and not st:
            self._cache[cache_key] = None
            return None

        root_id = ""
        root_heb = ""
        if rec:
            if rec["etym_type"] == "main":
                root_id = rec["id"]
                root_heb = rec["etym_root"] or rec["hebrew"]
            elif rec["etym_text"]:
                first_ref = rec["etym_text"].split(",")[0].strip().split()[0]
                parent = self.id_to_raw.get(first_ref)
                if parent:
                    root_id = parent["id"]
                    root_heb = parent["etym_root"] or parent["hebrew"]
                else:
                    root_id = first_ref

        bdb_id = rec["bdb"] if rec else ""
        bdefs = list(self.bdb_defs.get(bdb_id, []))
        primary = (rec["def"] if rec else "") or (bdefs[0] if bdefs else "")
        if not primary and st.get("meaning"):
            primary = st["meaning"].split(";")[0].split(",")[0].strip()

        result = LexiconEntry(
            aug_key=aug_key,
            strong_num=num,
            lex_id=eid or "",
            hebrew=rec["hebrew"] if rec else "",
            xlit=rec["xlit"] if rec else "",
            primary_def=primary,
            bdb_id=bdb_id,
            bdb_defs=bdefs,
            root_id=root_id,
            root_hebrew=root_heb,
            strong_meaning=st.get("meaning", ""),
            strong_usage=st.get("usage", ""),
        )
        self._cache[cache_key] = result
        return result


@dataclass
class TahotWord:
    verse_id: str
    english_verse_id: str
    word_num: int
    ref_type: str
    hebrew: str
    transliteration: str
    translation: str
    dstrongs: str
    grammar: str
    meaning_variants: str
    spelling_variants: str
    root_dstrong: str
    alt_strongs: str
    expanded_tags: str


@dataclass
class StepBibleTahot:
    """Tyndale House Cambridge TAHOT + TIPNR loader for Genesis (CC BY 4.0)."""

    words_by_verse: dict[str, list[TahotWord]] = field(default_factory=lambda: collections.defaultdict(list))
    extra_witness_by_verse: dict[str, list[TahotWord]] = field(default_factory=lambda: collections.defaultdict(list))
    variants_by_verse: dict[str, list[dict]] = field(default_factory=lambda: collections.defaultdict(list))
    versification_by_verse: dict[str, str] = field(default_factory=dict)
    proper_names: dict[str, dict] = field(default_factory=dict)

    @classmethod
    def load(cls) -> "StepBibleTahot":
        inst = cls()
        tahot_pat = re.compile(r"^([1-3]?[A-Za-z]+)\.(\d+)\.(\d+)(?:\((\d+)\.(\d+)\))?#(\d+)=(.+)$")
        for path in sorted((SOURCES_DIR / "stepbible").glob("TAHOT_*.txt")):
            for line in path.read_text(encoding="utf-8").splitlines():
                if "." not in line[:6] or "#" not in line[:30]:
                    continue
                cols = line.split("\t")
                if len(cols) < 6:
                    continue
                m = tahot_pat.match(cols[0].strip())
                if not m or m.group(1) not in TAHOT_TO_OSIS:
                    continue
                tbk, ech, ev, hch, hv, wnum_s, rtype = m.groups()
                osis_bk = TAHOT_TO_OSIS[tbk]
                eng_vid = f"{osis_bk}.{int(ech)}.{int(ev)}"
                heb_vid = f"{osis_bk}.{int(hch)}.{int(hv)}" if hch and hv else eng_vid
                if heb_vid != eng_vid:
                    inst.versification_by_verse[heb_vid] = eng_vid
                tw = TahotWord(
                    verse_id=heb_vid,
                    english_verse_id=eng_vid,
                    word_num=int(wnum_s),
                    ref_type=rtype.strip(),
                    hebrew=cols[1].strip(),
                    transliteration=cols[2].strip(),
                    translation=cols[3].strip(),
                    dstrongs=cols[4].strip(),
                    grammar=cols[5].strip(),
                    meaning_variants=cols[6].strip() if len(cols) > 6 else "",
                    spelling_variants=cols[7].strip() if len(cols) > 7 else "",
                    root_dstrong=cols[8].strip() if len(cols) > 8 else "",
                    alt_strongs=cols[9].strip() if len(cols) > 9 else "",
                    expanded_tags=cols[11].strip() if len(cols) > 11 else "",
                )
                if tw.ref_type == "X":
                    inst.extra_witness_by_verse[heb_vid].append(tw)
                    inst.variants_by_verse[heb_vid].append({
                        "kind": "ancient_version_addition",
                        "code": "X",
                        "word_num": tw.word_num,
                        "hebrew": tw.hebrew,
                        "translation": tw.translation,
                        "note": "Absent from Leningrad Codex (MT); attested in ancient witnesses (Samaritan Pentateuch / LXX / Syriac / Vulgate) and recorded in BHS/Tyndale TAHOT.",
                    })
                else:
                    inst.words_by_verse[heb_vid].append(tw)
                    if tw.meaning_variants or tw.ref_type.startswith("Q") or "(S)" in tw.ref_type:
                        kind = "ketiv_qere" if tw.ref_type.startswith("Q") else ("tiqqun_soferim_or_sebirin" if "(S)" in tw.ref_type else "manuscript_variant")
                        inst.variants_by_verse[heb_vid].append({
                            "kind": kind,
                            "code": tw.ref_type,
                            "word_num": tw.word_num,
                            "hebrew": tw.hebrew,
                            "translation": tw.translation,
                            "meaning_variant": tw.meaning_variants,
                            "spelling_variant": tw.spelling_variants,
                        })

        tipnr_path = SOURCES_DIR / "stepbible" / "TIPNR.txt"
        if tipnr_path.exists():
            for line in tipnr_path.read_text(encoding="utf-8").splitlines():
                if not line or line.startswith("#") or line.startswith("\t") or line.startswith("–"):
                    continue
                cols = line.split("\t")
                if len(cols) < 2 or "=H" not in cols[0]:
                    continue
                m = re.match(r"^([^@]+)@([^=]+)=H0*(\d+[A-Za-z]?)$", cols[0].strip())
                if not m:
                    continue
                name, span, snum = m.groups()
                desc = clean_space(cols[1]) if len(cols) > 1 else ""
                key = snum.lstrip("0").lower()
                if key not in inst.proper_names or "Gen." in span:
                    inst.proper_names[key] = {"name": name, "span": span, "description": desc}
        return inst

    def lookup_proper_name(self, strong_num: str) -> dict | None:
        k = re.sub(r"^H0*", "", (strong_num or "").strip()).lower()
        return self.proper_names.get(k) or self.proper_names.get(re.sub(r"[a-z]+$", "", k))


@dataclass
class SdbhDomains:
    """UBS Semantic Dictionary of Biblical Hebrew (SDBH) domains + multi-sense ambiguity loader."""

    lex_domains: dict[str, str] = field(default_factory=dict)
    core_domains: dict[str, str] = field(default_factory=dict)
    multi_senses_by_verse: dict[str, list[dict]] = field(default_factory=lambda: collections.defaultdict(list))
    senses_by_verse_lemma: dict[tuple[str, str], list[str]] = field(default_factory=lambda: collections.defaultdict(list))

    @classmethod
    def load(cls) -> "SdbhDomains":
        inst = cls()
        sdbh_dir = SOURCES_DIR / "macula" / "sdbh"
        p1 = sdbh_dir / "domain-label-mapping-1.json"
        p2 = sdbh_dir / "domain-label-mapping-2.json"
        if p1.exists():
            inst.lex_domains = json.loads(p1.read_text(encoding="utf-8"))
        if p2.exists():
            inst.core_domains = json.loads(p2.read_text(encoding="utf-8"))

        ps = sdbh_dir / "sdbh-senses.xml"
        if ps.exists():
            root = ET.parse(ps).getroot()
            for w in root.findall("word"):
                wid = w.attrib.get("id", "")
                if len(wid) < 9 or wid[:3] not in SDBH_NUM_TO_OSIS:
                    continue
                ch = int(wid[3:6])
                vs = int(wid[6:9])
                if ch == 0 or vs == 0:
                    continue
                vid = f"{SDBH_NUM_TO_OSIS[wid[:3]]}.{ch}.{vs}"
                senses = [clean_space(s.text or "") for s in w.findall("sense") if (s.text or "").strip()]
                if not senses:
                    continue
                parts0 = senses[0].split(":", 3)
                if len(parts0) >= 4:
                    cons_lem = strip_niqqud(parts0[1])
                    labels = []
                    for s in senses:
                        sp = s.split(":", 3)
                        if len(sp) >= 4 and sp[3].strip() not in labels:
                            labels.append(sp[3].strip())
                    if labels:
                        inst.senses_by_verse_lemma[(vid, cons_lem)] = labels
                    if len(labels) > 1:
                        inst.multi_senses_by_verse[vid].append({
                            "lemma_hebrew": parts0[1],
                            "lemma_cons": cons_lem,
                            "senses": labels,
                        })
        return inst

    def decode_lexdomain(self, code_str: str) -> list[str]:
        labels = []
        for code in (code_str or "").split():
            lbl = self.lex_domains.get(code)
            if not lbl:
                for cut in (9, 6, 3):
                    if len(code) >= cut and code[:cut] in self.lex_domains:
                        lbl = self.lex_domains[code[:cut]]
                        break
            if lbl and lbl not in labels:
                labels.append(lbl)
        return labels

    def decode_coredomain(self, code_str: str) -> list[str]:
        # Note: Clear-Bible domain-label-mapping-2.json is alphabetically sorted and does not match numeric coredomain IDs;
        # use verified lexdomain (domain-label-mapping-1.json) + sdbh-senses.xml rather than emitting misindexed labels.
        return []


@lru_cache(maxsize=1)
def get_lexicon() -> OpenScripturesLexicon:
    return OpenScripturesLexicon.load()


@lru_cache(maxsize=1)
def get_tahot() -> StepBibleTahot:
    return StepBibleTahot.load()


@lru_cache(maxsize=1)
def get_sdbh() -> SdbhDomains:
    return SdbhDomains.load()


@lru_cache(maxsize=1000)
def load_macula_chapter(book: str, chapter: int) -> ET.Element:
    cfg = TANAKH_BOOKS.get(book)
    if not cfg:
        raise ValueError(f"MACULA syntax XMLs not configured for book: {book}")
    prefix = cfg["macula_prefix"]
    path = SOURCES_DIR / "macula" / "lowfat" / f"{prefix}-{chapter:03d}-lowfat.xml"
    if not path.exists():
        raise FileNotFoundError(f"Missing MACULA chapter XML for {book} {chapter}: {path}")
    return ET.parse(path).getroot()


def load_macula_genesis_chapter(chapter: int) -> ET.Element:
    return load_macula_chapter("Gen", chapter)


if __name__ == "__main__":
    res = verify_source_manifest(strict=True)
    print("Manifest OK:", res["checked_files"], "files")
    lex = get_lexicon()
    tahot = get_tahot()
    sdbh = get_sdbh()
    print("Lexicon loaded:", len(lex.id_to_raw), "entries; BDB:", len(lex.bdb_defs))
    print("TAHOT Genesis verses:", len(tahot.words_by_verse), "variant verses:", len(tahot.variants_by_verse), "versification diffs:", len(tahot.versification_by_verse))
    print("SDBH Genesis multi-sense verses:", len(sdbh.multi_senses_by_verse))
    for k in ["1254 a", "1254 b", "1004 b", "430", "7225", "7307", "853", "854"]:
        e = lex.lookup(k)
        print(f"  {k} -> {e.hebrew} ({e.xlit}): {e.primary_def} | BDB: {e.bdb_defs[:4]} | root: {e.root_hebrew}")
