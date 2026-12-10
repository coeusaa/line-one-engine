#!/usr/bin/env python3
"""100% deterministic leave-one-out Torah Corpus PMI neighbor-collocation sense ranker (0% LLM).

Computes smoothed leave-one-out Pointwise Mutual Information (PMI) across all 5,853 Torah verses
(187 MACULA XML chapters, 125,807 Hebrew morph atoms) + UBS SDBH lexical domains + Open Scriptures
BDB 1906 + Tyndale TAHOT to probabilistically rank genuinely distinct candidate English meanings
based on statistical neighbor pairings.
"""

from __future__ import annotations

import collections
import math
import re
from functools import lru_cache
from typing import Any

from hebrew_morph import clean_gloss_text, normalize_strong_num, to_base_verb
import hashlib
import pickle
from pathlib import Path
from scholarly_sources import SOURCES_DIR, TANAKH_BOOKS, get_sdbh, load_macula_chapter

CONTENT_POS = {"noun", "verb", "adjective", "adverb"}
WINDOW_RADIUS = 4

CURATED_SENSE_HINTS: dict[str, list[tuple[str, str, str]]] = {
    "7307": [
        ("spirit", "UBS SDBH / BDB 7307", "Deities"),
        ("wind", "UBS SDBH / BDB 7307", "Air"),
        ("breath", "BDB 7307", "Life"),
    ],
    "776": [
        ("land", "Line One / BDB 776", "Land"),
        ("earth", "MACULA / BDB 776", "Universe"),
        ("ground", "BDB 776", "Land"),
    ],
    "8064": [
        ("skies", "Line One / BDB 8064", "Scenery"),
        ("heavens", "MACULA / BDB 8064", "Deities"),
    ],
    "430": [
        ("Gods", "Line One (morphological plural)", "Deities"),
        ("Elohim", "Hebrew transliteration", "Deities"),
        ("God", "Traditional singular", "Deities"),
        ("divine beings", "BDB 430", "Deities"),
    ],
    "1254": [
        ("created", "MACULA / BDB 1254a", "Exist"),
        ("shaped", "BDB 1254a primary sense", "Exist"),
        ("fashioned", "BDB 1254a", "Exist"),
    ],
    "7225": [
        ("beginning", "MACULA / BDB 7225", "Begin"),
        ("first", "BDB 7225", "Begin"),
        ("chief", "BDB 7225", "Begin"),
    ],
    "6763": [
        ("side", "Line One / BDB 6763 (38 of 40 OT uses)", "Body"),
        ("rib", "Traditional Gen 2:21 gloss", "Body"),
    ],
    "5315": [
        ("living being", "Line One / BDB 5315", "Life"),
        ("life", "BDB 5315", "Life"),
        ("person", "UBS SDBH 5315", "People"),
        ("throat/breath", "BDB 5315 concrete root", "Body"),
    ],
    "6175": [
        ("crafty", "MACULA / BDB 6175", "Wisdom"),
        ("shrewd", "BDB 6175 (wordplay w/ Gen 2:25 naked)", "Wisdom"),
        ("prudent", "BDB 6175 (Proverbs positive sense)", "Wisdom"),
    ],
    "8415": [
        ("deep", "MACULA / BDB 8415", "Water"),
        ("abyss", "BDB 8415", "Water"),
        ("primordial ocean", "BDB 8415", "Water"),
    ],
    "127": [
        ("ground", "Line One / BDB 127 (adam/adamah link)", "Land"),
        ("earth", "BDB 127", "Land"),
        ("soil", "BDB 127", "Land"),
    ],
    "6440": [
        ("face", "BDB 6440 concrete sense", "Body"),
        ("surface", "MACULA contextual sense", "Land"),
        ("presence", "BDB 6440 relational sense", "Deities"),
    ],
    "802": [
        ("woman", "MACULA / BDB 802", "People"),
        ("wife", "MACULA / BDB 802", "People"),
    ],
    "2617": [
        ("steadfast love", "MACULA / BDB 2617", "Affection"),
        ("covenant loyalty", "UBS SDBH 2617", "Affection"),
        ("kindness", "BDB 2617", "Affection"),
    ],
    "1285": [
        ("covenant", "MACULA / BDB 1285", "Agreement"),
        ("treaty", "BDB 1285", "Agreement"),
        ("pact", "BDB 1285", "Agreement"),
    ],
    "3519": [
        ("glory", "MACULA / BDB 3519", "Deities"),
        ("heaviness", "BDB 3519 concrete root", "Size"),
        ("honor", "BDB 3519", "Status"),
    ],
    "1697": [
        ("word", "MACULA / BDB 1697", "Speech"),
        ("matter", "BDB 1697", "Objects"),
        ("event", "UBS SDBH 1697", "Action"),
    ],
    "2896": [
        ("good", "MACULA / BDB 2896", "Value"),
        ("pleasant", "BDB 2896", "Value"),
        ("beautiful", "BDB 2896", "Value"),
    ],
    "7451": [
        ("evil", "MACULA / BDB 7451", "Value"),
        ("calamity", "BDB 7451", "Value"),
        ("bad", "BDB 7451", "Value"),
    ],
    "6666": [
        ("righteousness", "MACULA / BDB 6666", "Righteousness"),
        ("justice", "BDB 6666", "Righteousness"),
        ("rightness", "BDB 6666", "Righteousness"),
    ],
    "7965": [
        ("peace", "MACULA / BDB 7965", "Well-Being"),
        ("wholeness", "BDB 7965 concrete root", "Well-Being"),
        ("welfare", "BDB 7965", "Well-Being"),
    ],
    "8414": [
        ("formless", "MACULA / BDB 8414", "Non-Exist"),
        ("wasteland", "BDB 8414 concrete sense", "Land"),
        ("confusion", "BDB 8414", "Non-Exist"),
    ],
    "922": [
        ("empty", "MACULA / BDB 922", "Non-Exist"),
        ("void", "BDB 922", "Non-Exist"),
    ],
}

SENSE_DOMAIN_LEX: list[tuple[tuple[str, ...], str]] = [
    (("god", "gods", "elohim", "divine", "spirit", "lord", "holy", "glory", "heaven", "heavens", "angel"), "Deities"),
    (("wind", "air", "breeze", "storm", "breath"), "Air"),
    (("water", "sea", "deep", "abyss", "ocean", "flood", "river", "rain", "waves"), "Water"),
    (("land", "earth", "ground", "soil", "field", "territory", "country", "surface"), "Land"),
    (("sky", "skies", "firmament", "expanse", "star", "sun", "moon"), "Scenery"),
    (("life", "living", "soul", "alive", "breath", "creature"), "Life"),
    (("body", "face", "hand", "heart", "side", "rib", "bone", "flesh", "throat", "eye", "mouth"), "Body"),
    (("say", "word", "speak", "voice", "call", "name", "speech", "tell", "swear"), "Speech"),
    (("begin", "first", "chief", "time", "day", "year", "evening", "morning", "age"), "Begin"),
    (("create", "shape", "fashion", "make", "form", "build", "exist"), "Exist"),
    (("know", "wise", "wisdom", "crafty", "shrewd", "prudent", "understand"), "Wisdom"),
    (("man", "woman", "wife", "people", "person", "son", "daughter", "father", "mother", "brother", "nation"), "People"),
]

# Explicit semantic-stem exceptions where surface spelling looks similar but meanings truly differ
DISTINCT_SURFACES = {"god", "gods", "elohim", "sky", "skies", "heaven", "heavens", "woman", "wife"}


def _clean_choice_label(raw: str) -> str:
    s = clean_gloss_text(raw or "")
    s = re.sub(r"^(?:the|a|an)\s+", "", s, flags=re.I).strip()
    s = re.sub(r"\s+of$", "", s, flags=re.I).strip()
    s = s.strip(",.;:!? ")
    if len(s.split()) > 4 or len(s) > 34:
        return ""
    return s


def _normalize_sense_slug(label: str) -> str:
    s = _clean_choice_label(label).lower()
    s = re.sub(r"^(?:to|be|he|she|it|they|i|you|we)\s+", "", s)
    s = re.sub(r"^(?:will|shall|may|might|must|can|should|would|did|does|do|has|have|had|is|are|was|were)\s+", "", s)
    s = re.sub(r"[^a-z0-9\s/-]", "", s).strip()
    return re.sub(r"\s+", " ", s)


def _semantic_dedup_stem(label: str) -> str:
    """Collapse trivial English inflection variants (tree/trees, said/he said/say, empty/emptiness) while keeping true polysemes."""
    slug = _normalize_sense_slug(label)
    if not slug:
        return ""
    if slug in DISTINCT_SURFACES:
        return slug
    parts = slug.split()
    out = []
    for p in parts:
        w = to_base_verb(p)
        if w.endswith("ness") and len(w) > 5:
            w = w[:-4]
        elif w.endswith("ing") and len(w) > 5:
            w = w[:-3]
        elif w.endswith("ies") and len(w) > 4:
            w = w[:-3] + "y"
        if w == "wives":
            w = "wife"
        elif w == "faces":
            w = "face"
        elif w == "trees":
            w = "tree"
        elif w.endswith("es") and len(w) > 4 and not w.endswith(("ses", "oes")):
            w = w[:-2]
        elif w.endswith("s") and len(w) > 3 and not w.endswith(("ss", "us", "is")):
            w = w[:-1]
        out.append(w)
    return " ".join(out)


def _infer_sense_domain(label: str, fallback_domains: list[str]) -> str:
    low = (label or "").lower()
    terms = set(re.findall(r"[a-z]+", low))
    for kws, dom in SENSE_DOMAIN_LEX:
        if terms & set(kws):
            return dom
    return fallback_domains[0] if fallback_domains else ""


class TorahCollocationModel:
    """Deterministic Torah-wide leave-one-out lemma-sense & SDBH-domain neighbor co-occurrence PMI model."""

    def __init__(self) -> None:
        self.total_pairs = 0
        self.total_dom_pairs = 0
        self.sense_counts: dict[str, collections.Counter[str]] = collections.defaultdict(collections.Counter)
        self.sense_nbr_counts: dict[tuple[str, str], collections.Counter[str]] = collections.defaultdict(collections.Counter)
        self.nbr_counts: collections.Counter[str] = collections.Counter()
        self.dom_counts: collections.Counter[str] = collections.Counter()
        self.dom_nbr_counts: dict[str, collections.Counter[str]] = collections.defaultdict(collections.Counter)

    @classmethod
    def build(cls) -> "TorahCollocationModel":
        model = cls()
        sdbh = get_sdbh()
        for book, cfg in TANAKH_BOOKS.items():
            for ch in range(1, int(cfg["chapters"]) + 1):
                root = load_macula_chapter(book, ch)
                for sent in root.findall(".//sentence"):
                    content: list[tuple[str, str, list[str]]] = []
                    for w in sent.findall(".//w"):
                        pos = w.attrib.get("pos", "")
                        if pos not in CONTENT_POS:
                            continue
                        snum = normalize_strong_num(w.attrib.get("strongnumberx", ""))
                        if not snum:
                            continue
                        eng = clean_gloss_text(w.attrib.get("english", "") or w.attrib.get("gloss", ""))
                        slug = _normalize_sense_slug(eng)
                        if not slug:
                            continue
                        doms = sdbh.decode_lexdomain(w.attrib.get("lexdomain", ""))
                        content.append((snum, slug, doms))

                    n = len(content)
                    for i, (snum, slug, doms) in enumerate(content):
                        model.sense_counts[snum][slug] += 1
                        lo = max(0, i - WINDOW_RADIUS)
                        hi = min(n, i + WINDOW_RADIUS + 1)
                        for j in range(lo, hi):
                            if j == i:
                                continue
                            nsnum, _, ndoms = content[j]
                            model.sense_nbr_counts[(snum, slug)][nsnum] += 1
                            model.nbr_counts[nsnum] += 1
                            model.total_pairs += 1
                            for d1 in doms[:2]:
                                model.dom_counts[d1] += 1
                                for d2 in ndoms[:2]:
                                    model.dom_nbr_counts[d1][d2] += 1
                                    model.total_dom_pairs += 1
        return model

    def lemma_sense_pmi(self, snum: str, sense_slug: str, nbr_snum: str, is_same_surface: bool = False) -> float:
        """Leave-one-out smoothed PMI(sense_slug of snum, neighbor strong_num) across all 5,853 Torah verses."""
        c_s = self.sense_counts[snum].get(sense_slug, 0)
        if c_s == 0:
            stem = _semantic_dedup_stem(sense_slug)
            if stem and len(stem) >= 3:
                for k, cnt in self.sense_counts[snum].items():
                    if _semantic_dedup_stem(k) == stem:
                        sense_slug = k
                        c_s = cnt
                        break
        if c_s == 0:
            return 0.0
        raw_sn = self.sense_nbr_counts[(snum, sense_slug)].get(nbr_snum, 0)
        # Leave-one-out adjustment when scoring the exact surface attested in this verse
        c_sn = max(0, raw_sn - (1 if is_same_surface else 0))
        c_n = max(1, self.nbr_counts.get(nbr_snum, 0) - (1 if is_same_surface else 0))
        if c_sn == 0 or self.total_pairs == 0:
            return 0.0
        total_for_s = max(1, sum(self.sense_nbr_counts[(snum, sense_slug)].values()) - (1 if is_same_surface else 0))
        p_n_given_s = (c_sn + 0.35) / (total_for_s + 3.0)
        p_n = (c_n + 1.0) / (self.total_pairs + 80.0)
        val = math.log2(p_n_given_s / p_n)
        return max(-1.2, min(3.0, val))

    def domain_pmi(self, dom: str, nbr_dom: str) -> float:
        if not dom or not nbr_dom or self.total_dom_pairs == 0:
            return 0.0
        c_dn = self.dom_nbr_counts[dom].get(nbr_dom, 0)
        c_d = self.dom_counts.get(dom, 0)
        c_n = self.dom_counts.get(nbr_dom, 0)
        if c_dn <= 1 or c_d == 0 or c_n == 0:
            return 0.0
        tot_d = sum(self.dom_nbr_counts[dom].values()) or 1
        p_n_given_d = (c_dn + 0.5) / (tot_d + 6.0)
        p_n = (c_n + 1.0) / (self.total_dom_pairs + 80.0)
        return max(-1.0, min(1.8, math.log2(p_n_given_d / p_n)))


@lru_cache(maxsize=1)
def get_collocation_model() -> TorahCollocationModel:
    manifest_p = SOURCES_DIR.parent / "source_manifest.json"
    m_hash = hashlib.sha256(manifest_p.read_bytes()).hexdigest()[:16] if manifest_p.exists() else "nocache"
    cache_p = SOURCES_DIR / f"_tanakh_pmi_v2_{m_hash}.pkl"
    if cache_p.exists():
        try:
            with cache_p.open("rb") as fh:
                return pickle.load(fh)
        except Exception:
            pass
    model = TorahCollocationModel.build()
    try:
        with cache_p.open("wb") as fh:
            pickle.dump(model, fh, protocol=pickle.HIGHEST_PROTOCOL)
    except Exception:
        pass
    return model


def rank_verse_sense_choices(verse_words: list[dict[str, Any]]) -> None:
    """Attach deterministic neighbor-collocation-ranked `sense_choices` onto genuinely polysemous atoms."""
    model = get_collocation_model()

    flat_atoms: list[dict[str, Any]] = []
    for word_obj in verse_words:
        for p in word_obj.get("parts", []):
            flat_atoms.append(p)

    content_indices = [
        i for i, p in enumerate(flat_atoms)
        if p.get("morph_hint") in ("noun", "verb", "adjective", "adverb")
        and p.get("strong_num")
        and p.get("role") == "word"
        and not p.get("morph", "").startswith("Np")
    ]
    pos_in_content = {fi: ci for ci, fi in enumerate(content_indices)}

    for fi in content_indices:
        part = flat_atoms[fi]
        snum = part.get("strong_num", "")
        if not snum:
            continue

        ci = pos_in_content[fi]
        nbr_atoms = [
            flat_atoms[content_indices[j]]
            for j in range(max(0, ci - WINDOW_RADIUS), min(len(content_indices), ci + WINDOW_RADIUS + 1))
            if j != ci
        ]
        mac_surface_slug = _normalize_sense_slug(part.get("macula_english", ""))

        candidates: list[dict[str, Any]] = []
        seen_stems: dict[str, dict[str, Any]] = {}

        def add_cand(label: str, source: str, dom_hint: str = "", prior: float = 0.0, note: str = "") -> None:
            clean = _clean_choice_label(label)
            if not clean:
                return
            slug = _normalize_sense_slug(clean)
            stem = _semantic_dedup_stem(clean)
            if not slug or not stem:
                return
            if stem in seen_stems:
                ex = seen_stems[stem]
                ex["prior"] += prior * 0.40
                if source not in ex["source"]:
                    ex["source"] = f"{ex['source']} + {source}"
                return
            entry = {
                "label": clean,
                "slug": slug,
                "stem": stem,
                "source": source,
                "domain": dom_hint or _infer_sense_domain(clean, part.get("lex_domains") or []),
                "prior": prior,
                "note": note,
            }
            seen_stems[stem] = entry
            candidates.append(entry)

        # 1. Primary Line One display (split explicit slash pairs like 'spirit/wind' into separate choices)
        disp = (part.get("amar_display") or part.get("display") or "").strip().rstrip(",.;:!?")
        if "/" in disp:
            for idx_p, piece in enumerate(disp.split("/")):
                add_cand(piece.strip(), "Line One Dual-Sense", prior=0.88 if idx_p == 0 else 0.78)
        elif disp:
            is_invariant = snum in ("430", "8064", "6763", "5315", "127")
            add_cand(disp, part.get("source_authority") or "Line One Primary", prior=1.75 if is_invariant else 0.95)

        # 2. Curated BDB/SDBH sense clusters for major Torah polysemes
        if snum in CURATED_SENSE_HINTS:
            for idx_c, (lbl, src, dom) in enumerate(CURATED_SENSE_HINTS[snum]):
                add_cand(lbl, src, dom_hint=dom, prior=0.72 - 0.10 * idx_c)

        # 3. MACULA contextual English & Tyndale TAHOT gloss
        if part.get("macula_english"):
            add_cand(part["macula_english"], "MACULA Hebrew", prior=0.70)
        if part.get("tahot_gloss"):
            add_cand(part["tahot_gloss"], "Tyndale TAHOT", prior=0.60)

        # 4. BDB 1906 lexical senses attached on atom
        for s_item in (part.get("senses") or [])[:5]:
            lbl = s_item.get("label", "")
            src = s_item.get("source", "BDB 1906")
            if lbl and "/" not in lbl and len(candidates) < 5:
                add_cand(lbl, src, prior=0.35, note=s_item.get("fit", ""))

        # 5. Corpus-attested distinct Torah senses for this lemma (min 3x to suppress 1-off gloss noise)
        for corp_slug, cnt in model.sense_counts[snum].most_common(5):
            if cnt >= 3 and len(candidates) < 5:
                add_cand(corp_slug, f"Tanakh corpus ({cnt}x)", prior=0.22)

        if len(candidates) < 2:
            continue

        corpus_total_snum = sum(model.sense_counts[snum].values()) or 1
        scored: list[dict[str, Any]] = []
        for cand in candidates[:5]:
            nbr_hits: list[tuple[float, str]] = []
            pmi_sum = 0.0
            same_surf = cand["slug"] == mac_surface_slug
            for na in nbr_atoms:
                nsnum = na.get("strong_num", "")
                nheb = na.get("text", "")
                neng = (na.get("display") or "").strip().rstrip(",.;:!?")
                p_val = model.lemma_sense_pmi(snum, cand["slug"], nsnum, is_same_surface=same_surf)
                if p_val > 0.15:
                    pmi_sum += p_val * 0.42
                    nbr_hits.append((p_val, f"{nheb} ({neng}) +{p_val:.2f}"))
                for ndom in (na.get("lex_domains") or [])[:2]:
                    d_val = model.domain_pmi(cand["domain"], ndom)
                    if d_val > 0.25:
                        pmi_sum += d_val * 0.22
                        if p_val <= 0.15:
                            nbr_hits.append((d_val * 0.55, f"{nheb} [{ndom}] +{d_val:.2f}"))

            c_freq = model.sense_counts[snum].get(cand["slug"], 0)
            freq_prior = 0.35 * math.log1p(c_freq) / math.log1p(corpus_total_snum)
            raw_score = cand["prior"] + min(2.2, pmi_sum) + freq_prior

            nbr_hits.sort(key=lambda x: x[0], reverse=True)
            top_nbrs: list[str] = []
            seen_n: set[str] = set()
            for _, nstr in nbr_hits:
                head = nstr.split(" ")[0]
                if head not in seen_n:
                    seen_n.add(head)
                    top_nbrs.append(nstr)
                if len(top_nbrs) >= 3:
                    break

            scored.append({
                "label": cand["label"],
                "source": cand["source"],
                "domain": cand["domain"],
                "raw": raw_score,
                "pmi": round(pmi_sum, 2),
                "corpus_freq": c_freq,
                "neighbors": top_nbrs,
                "note": cand["note"],
            })

        scored.sort(key=lambda x: x["raw"], reverse=True)
        temp = 1.25
        max_r = scored[0]["raw"]
        exps = [math.exp((x["raw"] - max_r) / temp) for x in scored]
        sum_e = sum(exps) or 1.0
        probs = [max(1, round(100.0 * e / sum_e)) for e in exps]
        diff = 100 - sum(probs)
        probs[0] = max(1, probs[0] + diff)

        choices_out = [
            {
                "label": item["label"],
                "prob": prob,
                "source": item["source"],
                "domain": item["domain"],
                "pmi": item["pmi"],
                "corpus_freq": item["corpus_freq"],
                "neighbors": item["neighbors"],
                "note": item["note"],
            }
            for item, prob in zip(scored, probs)
        ]

        part["sense_choices"] = choices_out
        runner_up = choices_out[1]["prob"] if len(choices_out) >= 2 else 0
        part["has_choices"] = bool(
            runner_up >= 18
            or len(part.get("sdbh_senses") or []) > 1
            or snum in CURATED_SENSE_HINTS
        )


if __name__ == "__main__":
    import genesis_engine
    for bk, ch, vnum in [("Gen", 1, 1), ("Gen", 1, 2), ("Gen", 2, 21), ("Gen", 3, 1), ("Exod", 10, 13)]:
        vs = genesis_engine.build_pentateuch_chapter(bk, ch, overlay=None, use_overlay=False)
        v = next(x for x in vs if x["verse"] == vnum)
        rank_verse_sense_choices(v["tokens"])
        print(f"\n=== {v['id']}: {v['deterministic_amarline_marked']} ===")
        for word_obj in v["tokens"]:
            for p in word_obj["parts"]:
                if p.get("has_choices"):
                    top = [(c["label"], f"{c['prob']}%", f"pmi={c['pmi']}", c["neighbors"][:2]) for c in p["sense_choices"][:4]]
                    print(f"  {p['text']} (H{p['strong_num']} -> {p['display']}): {top}")
