# Line One Hebrew Bible: Deterministic Compilation Architecture, Source Provenance, and Verification

**Edition Scope:** Complete Hebrew Bible / Tanakh (39 books, 929 chapters, 23,213 verses, 475,911 Hebrew and Biblical Aramaic morphemes)  
**Web Interface:** https://lineone.ioeval.com/  
**Methodology Specification:** https://lineone.ioeval.com/methodology/  
**Source Repository:** https://github.com/coeusaa/line-one-engine  
**SHA-256 Source Manifest:** https://lineone.ioeval.com/methodology/source_manifest.json  
**Execution Model:** Deterministic rule-based and statistical pipeline; 946 SHA-256 pinned source files; 0% large language model (LLM) generation

---

## Abstract

Line One is a deterministic translation and morphological-inspection system covering all 39 books of the Hebrew Bible (Genesis through Malachi). All textual, morphological, syntactic, lexical, and textual-critical outputs are compiled programmatically from four peer-reviewed academic datasets: the Westminster Leningrad Codex via the Open Scriptures Hebrew Bible (WLC/OSHB), Clear-Bible MACULA Hebrew (Westminster Hebrew Syntax and the United Bible Societies Semantic Dictionary of Biblical Hebrew), Tyndale House Cambridge STEPBible-Data (TAHOT, TEHMC, TIPNR), and the Open Scriptures Hebrew Lexicon (1906 Brown-Driver-Briggs, Strong’s concordance, and AugIndex). No generative language model is invoked at any stage of translation, syntax ordering, or gloss selection. Across all 23,213 verses (475,911 source morphemes), the build enforces an exact atom-conservation invariant (0 conservation failures, 0 unresolved tokens) and computes contextual sense rankings using a reproducible leave-one-out Pointwise Mutual Information (PMI) model over ±4-word neighborhoods across the Tanakh corpus. This document specifies the system’s source governance, morphosyntactic rules, statistical formulation, explicit lexical policy, scope limitations, and independent verification procedures.

---

## 1. Objectives and Design Principles

Standard English translations of the Hebrew Bible produce a single continuous target-language text. That format necessarily resolves several classes of source-language data prior to presentation:

1. **Morphological number mismatches:** In Genesis 1:1, the morphologically plural noun אֱלֹהִים (*ʾĕlōhîm*) serves as subject to the third-person masculine singular verb בָּרָא (*bārāʾ*). Conventional translations normalize this to singular English.
2. **Lexical polysemy:** Single Hebrew lemmas frequently span distinct English semantic fields (for example, רוּחַ *rûaḥ*: wind, breath, spirit; אֶרֶץ *ʾereṣ*: land, earth, ground; צֵלָע *ṣēlāʿ*: side, flank, rib). Outputting one English term conceals the competing lexical senses documented in standard dictionaries.
3. **Omitted grammatical particles:** The Hebrew definite direct-object marker אֵת (*ʾēt*) has no English lexical equivalent and is customarily omitted.
4. **Root-family correspondence:** Hebrew narrative and poetry employ repeated triliteral roots across adjacent clauses (for example, אָדָם / אֲדָמָה; עָרוּם / עָרוּם; מוֹת תָּמוּת). Varying English glosses obscure these morphological cognates.

Line One separates the source-order representation from the English clause-order representation. The default view (**Parallel**) displays Masoretic Hebrew stacked directly above English; **Rootline** displays each Hebrew or Aramaic morpheme in Masoretic scroll order without inserted English words. The **English** view applies deterministic constituent-tree ordering rules derived from Westminster Hebrew Syntax. The **Trace** view enumerates every transformation rule applied to each morpheme, and the word inspector exposes all underlying lexicon entries, syntactic roles, Septuagint parallels, and textual witness notes.

---

## 2. Source Canon, Provenance, and Data Governance

All data ingested by Line One reside in 946 local files verified by SHA-256 cryptographic hashes in `data/source_manifest.json` (531.7 MB total). Integrity is enforced programmatically by `tests/test_genesis_engine.py :: test_source_manifest_sha256_strict`.

| Dataset | Institutional Origin | Pinned Revision / Digest | License | Function in Pipeline |
| :--- | :--- | :--- | :--- | :--- |
| **WLC / OSHB (`morphhb`)** | Leningrad Codex (1008 CE); Open Scriptures Hebrew Bible | `morphhb-master.zip`; commit `3d15126fb1ef`; SHA-256 `91b48ce9a37b…` | WLC: Public Domain; OSHB: CC BY 4.0 | Authoritative Masoretic consonantal text, *niqqud* vowel pointing, cantillation accents, and baseline morphology. The Leningrad Codex is the same base manuscript underlying BHS, ESV, NIV, NASB, NRSV, and JPS. |
| **MACULA Hebrew + UBS SDBH** | Clear-Bible; Westminster Hebrew Institute; United Bible Societies | `Clear-Bible/macula-hebrew`; commit `47db250bd55d` (929 chapter XMLs + `sdbh-senses.xml`) | CC BY 4.0 | Westminster Hebrew Syntax constituent trees for all 39 books, verb argument frames, Septuagint (LXX) Greek alignments, and UBS Semantic Dictionary of Biblical Hebrew domains. |
| **STEPBible-Data** | Tyndale House, Cambridge | `STEPBible/STEPBible-Data`; commit `5de0a47f35f0` (`TAHOT Gen–Mal`, `TEHMC`, `TIPNR`) | CC BY 4.0 | Disambiguated Extended Strong’s identifiers, literal morpheme glosses, ETCBC morphology expansions, disambiguated proper names, and textual variant apparatus (MT, DSS, SP, LXX). |
| **Open Scriptures Hebrew Lexicon** | Oxford Brown-Driver-Briggs (1906); Open Scriptures | `openscriptures/HebrewLexicon`; commit `21c9add13bc7` (`BrownDriverBriggs.xml`, `AugIndex.xml`) | 1906 BDB / Strong’s: Public Domain; XML: CC BY 4.0 | Complete Brown-Driver-Briggs lexical entries, triliteral root indexing, and homograph-safe Strong’s-to-BDB crosswalks. |

### 2.1 Upstream Audits and Exclusions

Three source-level governance controls are enforced in `scripts/scholarly_sources.py`:

1. **Exclusion of `TBESH`:** The STEPBible `TBESH` lexicon file contains an upstream Online Bible licensing restriction incompatible with clean redistribution. `TBESH` is excluded from ingestion and manifest pinning; Brown-Driver-Briggs entries are parsed directly from the public-domain 1906 Open Scriptures XML.
2. **Homograph disambiguation (`AugIndex.xml`):** Unaugmented Strong’s numbers occasionally merge distinct Hebrew homographs. Extended Strong’s identifiers from Tyndale TAHOT (for example, `H0127G`, `H0776G`) are resolved through Open Scriptures `AugIndex.xml` to prevent cross-contamination between unrelated roots (verified by `test_bdb_homograph_disambiguation`).
3. **SDBH domain-label verification:** The Clear-Bible repository distributes two domain-mapping files; `domain-label-mapping-2.json` contains an alphabetical index offset relative to numeric domain codes. Domain decoding (`decode_coredomain`) is pinned exclusively to `domain-label-mapping-1.json` after verification against `sdbh-senses.xml`.

---

## 3. Deterministic Morphosyntactic Engine

The compilation pipeline (`scripts/atom_resolver.py`, `scripts/hebrew_morph.py`, `scripts/tree_reorder.py`, `scripts/genesis_engine.py`) is strictly deterministic. Given the pinned input manifest, repeated executions produce identical database records.

### 3.1 Morpheme Decomposition and Conservation Invariant

Orthographic words in Biblical Hebrew and Biblical Aramaic frequently combine prefixes (conjunctions, prepositions, definite articles), root stems, and pronominal suffixes (for example, וְהָאָרֶץ *wə-hā-ʾāreṣ* = `and` + `the` + `land`). All 23,213 verses—including Biblical Aramaic sections in Daniel 2:4–7:28, Ezra 4:8–6:18, 7:12–26, Jeremiah 10:11, and Genesis 31:47—are segmented into **475,911 atomic morphemes**.

Every verse is checked against an automated conservation invariant (`scripts/audit_tanakh.py`):

$$\forall v \in \text{Tanakh}:\quad \text{Atoms}_{\text{emitted}}(v) \cup \text{Atoms}_{\text{explicitly-absorbed}}(v) = \text{Atoms}_{\text{source}}(v)$$

Across all 929 chapters and 23,213 verses, the canonical build records **0 conservation failures** and **0 unresolved words**.

### 3.2 Constituent-Tree Syntax Rules (`scripts/tree_reorder.py`)

In the **English** view, Westminster Hebrew Syntax trees are linearized through explicit, logged transformation rules:

- **Finite clause VSO → SVO ordering:** Promotes syntactic subjects (`S`) ahead of finite verbs (`V`) where English word order requires it, tagging moved elements (`status: "moved"`).
- **Construct chains (*smichut*):** Resolves bound nominal chains (for example, פְּנֵי תְהוֹם → *surface of deep*; פְּנֵי הַמָּיִם → *the surface of the waters*), logging each bridge in the **Trace** layer as `Construct bridge`.
- **Negated infinitive absolute:** Detects emphatic negation (for example, Gen 3:4 לֹא־מוֹת תְּמוּתוּן → *you will surely not die*).
- **Existential and jussive הָיָה (*hāyāh*):** Distinguishes jussive commands (יְהִי אוֹר → *let there be light*) and existential clauses (*there was evening*) from copular constructions.
- **Biblical Aramaic postpositive determination (`-ā`):** Identifies determined Aramaic nouns and adjectives in Daniel and Ezra carrying the suffixed article `-ā` and fronts `"the"` before the noun phrase.
- **Additional structural rules:** Purpose infinitives (`לְ-` + infinitive construct), relative participles, phrasal-verb pronoun ordering, post-nominal cardinals and ordinals (preserving cardinal יוֹם אֶחָד → *day one* in Gen 1:5), verbless clauses, Masoretic cantillation punctuation (`sof pasuq`, `atnach`, `zaqef`), and Masoretic poetic stichometry splitting poetic verses by Leningrad cantillation accents.

---

## 4. Corpus-Grounded Statistical Disambiguation (`scripts/sense_ranker.py`)

Where scholarly lexicons record multiple candidate senses for a content-word lemma (noun, verb, adjective, or adverb), Line One ranks those candidates using a deterministic **leave-one-out Neighbor Pointwise Mutual Information (PMI)** model computed exclusively over the 23,213-verse Tanakh corpus (111,617 multi-choice atoms indexed). No neural weights or external language-model calls are used.

### 4.1 Mathematical Specification

For a target content atom $w$ with lemma $L$ and candidate sense set $S = \{s_1, \dots, s_k\}$, let $W(w)$ be the set of content lemmas within a symmetric window of radius $\pm 4$ words (`WINDOW_RADIUS = 4`) in the same verse. Counts belonging to the target verse $v$ are subtracted prior to evaluation (leave-one-out) to prevent self-leakage:

$$\mathrm{PMI}_{\text{lex}}(s, n) = \log_2 \frac{P_{-v}(n \mid L, s)}{P_{-v}(n)}$$

When lexical co-occurrence counts between sense $s$ and neighbor $n$ are sparse, the scorer backs off deterministically to UBS SDBH semantic-domain co-occurrence $\mathrm{PMI}_{\text{dom}}(d(s), d(n)) \in [-1.0, 1.8]$.

Each candidate sense $s$ receives a bounded linear score combining lexical prior, capped neighborhood PMI sum, and corpus log-frequency prior:

$$\text{score}(s) = \text{prior}(s) + \min\!\left(2.2,\; \sum_{n \in W(w)} \mathrm{PMI}(s, n)\right) + 0.35 \cdot \frac{\ln(1 + f_s)}{\ln(1 + F_L)}$$

Normalized probabilities are computed via temperature-scaled softmax:

$$P(s_i \mid W(w)) = \frac{\exp\!\left((\text{score}(s_i) - M)/T\right)}{\sum_{j=1}^{k} \exp\!\left((\text{score}(s_j) - M)/T\right)}, \qquad M = \max_j \text{score}(s_j)$$

Each contributing neighbor word and its numerical PMI weight are retained in the verse record and displayed in the word inspector.

### 4.2 Empirical Behavior on רוּחַ (*rûaḥ*, H7307)

Without verse-specific rules, the corpus model alters the posterior distribution of `H7307` strictly from neighboring Hebrew lemmas:

| Reference | Neighboring Lemmas | Top Sense | Runner-Up | Surface Display Rule |
| :--- | :--- | :--- | :--- | :--- |
| **Genesis 1:2** | `מְרַחֶפֶת` (hovering), `מָּיִם` (waters), `אֱלֹהִים` (Gods) | wind (52%) | spirit (39%) | Close call ($\le 68\%$ top, $\ge 28\%$ runner-up): displays `wind` / `or spirit · 39%`. |
| **Genesis 41:38** | Pharaoh speaking of Joseph | spirit (63%) | wind | Single default displayed; full distribution inspectable on hover/tap. |
| **Exodus 10:13** | `קָדִים` (east), `נִהַג` (drove), `אַרְבֶּה` (locusts) | wind (60%) | spirit | Single default displayed; full distribution inspectable on hover/tap. |
| **1 Samuel 16:13** | `יְהוָה` (YHWH), `תִּצְלַח` (rushed), `דָּוִד` (David) | spirit (52%) | breath / wind | Single default displayed; full distribution inspectable on hover/tap. |

### 4.3 Dual-Sense Display Thresholds (`web/choices.js`)

A secondary sense (`or [label] · XX%`) is rendered directly on a word card under two deterministic conditions, excluding morphological stem duplicates (such as *sky/skies* or *empty/emptiness*):
1. **Close posterior probability:** $P(s_1) \le 68\%$ and $P(s_2) \ge 28\%$.
2. **Disagreement with static policy:** The highest-ranked corpus sense ($P(s_1) \ge 28\%$) differs from the explicit static base gloss (for example, Gen 1:1 `land` / `or earth · 60%` and `skies` / `or heavens · 44%`).

---

## 5. Explicit Lexical Policy, Textual Variants, and Scope Limitations

### 5.1 Explicit Lexical Policy

Eight high-frequency Strong’s lemmas use fixed structural base displays defined in `scripts/scholarly_sources.py` and exposed at `/api/provenance`:

| Strong’s | Hebrew | Default Display | Documented Basis |
| :--- | :--- | :--- | :--- |
| **H3068** | יְהוָה | `YHWH` | Retains the Hebrew Tetragrammaton rather than substituting the Septuagint-derived title "the LORD." |
| **H430** | אֱלֹהִים | `Gods` *(switchable: Gods / Elohim / God)* | Retains morphological plurality and flags singular-verb (`ELO-MIXED`) vs. plural-verb (`ELO-PL-VERB`) agreement. |
| **H853** | אֵת | `→` | Retains the definite direct-object marker as an inspectable symbol rather than deleting it. |
| **H8064** | שָׁמַיִם | `skies` *(dual: `heavens`)* | Reflects the plural/dual morphology spanning physical sky and cosmic heavens. |
| **H776** | אֶרֶץ | `land` *(dual: `earth`)* | Maintains lexical consistency across territorial and cosmic occurrences while surfacing `earth` via corpus PMI. |
| **H7307** | רוּחַ | `wind / spirit` | Preserves concurrent physical (wind/breath) and non-physical (spirit) lexical domains. |
| **H127** | אֲדָמָה | `ground` | Preserves visible root correspondence with אָדָם (*human*). |
| **H6763** | צֵלָע | `side` | Reflects general Tanakh usage (*side, flank, beam*) rather than narrowing Gen 2:21–22 to "rib." |

### 5.2 Textual-Critical Witness Apparatus

Divergences between the Leningrad Codex (Masoretic Text) and ancient witnesses—Dead Sea Scrolls (DSS), Samaritan Pentateuch (SP), Septuagint (LXX), Syriac Peshitta, and traditional *Ketiv/Qere* readings—are extracted from Tyndale House `TEHMC` and displayed beneath affected verses (for example, Gen 4:8; Gen 18:22).

### 5.3 Scope Limitations and Separation of Optional Audio Companions

A deterministic morphosyntactic engine is bounded by design. It does not perform figurative idiom paraphrasing, cross-book discourse pragmatics, historical-critical commentary, or theological exegesis. The canonical biblical text layer is permanently restricted to 0% LLM generation. Any optional narrated study audio is maintained as a strictly separate companion layer constrained to these deterministic records.

---

## 6. Independent Verification and Reproducibility

All engine source code, test suites, and the 946-file SHA-256 source manifest are publicly accessible at **https://github.com/coeusaa/line-one-engine** (and mirrored directly at `https://lineone.ioeval.com/methodology/source_manifest.json`).

```bash
git clone https://github.com/coeusaa/line-one-engine.git
cd line-one-engine

# Verify all 946 SHA-256 scholarly file digests, homograph mappings, and PMI invariants
python3 -m unittest tests/test_genesis_engine.py -v

# Audit full 39-book atom conservation across all 23,213 verses
python3 scripts/audit_tanakh.py

# Run deterministic regression diff against Genesis 1-50 baseline
python3 scripts/rule_diff.py
```

### Benchmark Verses for Manual Cross-Reference

Independent comparison against standard critical editions (*Biblia Hebraica Stuttgartensia*, STEPBible, Sefaria, or Brown-Driver-Briggs) can be conducted on three representative passages:

1. **Genesis 1:2** (`/#Gen.1.2`): Verify the 20 segmented Leningrad morphemes, `H7307` (*ruach*) sense distribution, and construct chains פְּנֵי תְהוֹם and פְּנֵי הַמָּיִם.
2. **Genesis 4:8** (`/#Gen.4.8`): Verify the `TEHMC` textual-witness divergence between the Masoretic Text and the Samaritan Pentateuch, Septuagint, and Syriac witnesses.
3. **Exodus 3:14** (`/#Exod.3.14`): Verify Strong’s `H1961`, Brown-Driver-Briggs lexical entries, and Westminster verbal parsing for אֶהְיֶה אֲשֶׁר אֶהְיֶה.
