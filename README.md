# Line One Engine

Deterministic compilation engine, Westminster Hebrew syntax linearizer, leave-one-out ±4-word corpus PMI sense ranker, web reader, and 946-file SHA-256 source manifest for **Line One — The Original Hebrew Bible (Old Testament)**.

- **Live Reader:** https://lineone.ioeval.com/
- **Methodology & Provenance:** https://lineone.ioeval.com/methodology/
- **Technical Exposition:** [docs/LINE_ONE_TECHNICAL_EXPOSITION.md](docs/LINE_ONE_TECHNICAL_EXPOSITION.md)

## Scope and Guarantees

- **Corpus:** Complete 39-book Tanakh (929 chapters, 23,213 verses, 475,911 Hebrew and Biblical Aramaic morphemes).
- **LLM Usage in Translation:** 0%. All lexical, morphological, syntactic, and statistical outputs are deterministic.
- **Atom Conservation:** 0 conservation failures and 0 unresolved tokens across all 23,213 verses.
- **Pinned Sources (`data/source_manifest.json`):** 946 SHA-256 verified files from WLC/OSHB (`morphhb`), Clear-Bible MACULA (Westminster Hebrew Syntax + UBS SDBH), Tyndale House Cambridge (`STEPBible-Data`), and Open Scriptures (`HebrewLexicon` 1906 Brown-Driver-Briggs + `AugIndex.xml`).

## Verification

```bash
python3 -m unittest tests/test_genesis_engine.py -v
python3 scripts/audit_tanakh.py
python3 scripts/rule_diff.py
```
