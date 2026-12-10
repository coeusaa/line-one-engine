"""Deterministic verification suite for Line One Torah (Genesis-Deuteronomy) engine & scholarly sources."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import genesis_engine  # noqa: E402
import scholarly_sources  # noqa: E402


class ScholarlySourceIntegrityTests(unittest.TestCase):
    def test_source_manifest_sha256_strict(self) -> None:
        report = scholarly_sources.verify_source_manifest(strict=True)
        self.assertTrue(report["ok"])
        self.assertEqual(report["checked_files"], 946)
        self.assertEqual(report["failures"], [])

    def test_bdb_homograph_disambiguation(self) -> None:
        lex = scholarly_sources.get_lexicon()
        e_create = lex.lookup("1254 a")
        self.assertIsNotNone(e_create)
        gloss_create = " ".join(e_create.bdb_defs).lower()
        self.assertTrue("shape" in gloss_create or "create" in gloss_create, gloss_create)
        self.assertNotIn("fat", (e_create.bdb_defs[0] if e_create.bdb_defs else "").lower())

        e_fat = lex.lookup("1254 b")
        self.assertIsNotNone(e_fat)
        self.assertNotEqual(e_create.bdb_id, e_fat.bdb_id)

        e_house = lex.lookup("1004 b")
        self.assertIsNotNone(e_house)
        self.assertIn("house", " ".join(e_house.bdb_defs).lower())

        e_obj = lex.lookup("853")
        e_with = lex.lookup("854")
        self.assertIsNotNone(e_obj)
        self.assertIsNotNone(e_with)
        self.assertNotEqual(e_obj.bdb_id, e_with.bdb_id)


class TorahEngineInvariantsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.verses = []
        cls.conservation_failures = 0
        cls.unresolved_words = 0
        for book, cfg in scholarly_sources.PENTATEUCH_BOOKS.items():
            for ch in range(1, int(cfg["chapters"]) + 1):
                vs = genesis_engine.build_pentateuch_chapter(book, ch, overlay=None, use_overlay=False)
                for v in vs:
                    cls.verses.append(v)
                    atom_ids = {p["atom_id"] for t in v["tokens"] for p in t["parts"]}
                    covered = set()
                    for sp in v["trace"]["amar_spans"]:
                        if sp["status"] != "supplied":
                            covered.update(sp["atom_ids"])
                    for ab in v["trace"]["absorbed_atoms"]:
                        covered.add(ab["atom_id"])
                    if atom_ids != covered:
                        cls.conservation_failures += 1
                    for t in v["tokens"]:
                        for p in t["parts"]:
                            if p["display"].startswith("[H"):
                                cls.unresolved_words += 1
        cls.by_id = {v["id"]: v for v in cls.verses}

    def test_full_torah_count_and_zero_conservation_failures(self) -> None:
        self.assertEqual(len(self.verses), 5853)
        self.assertEqual(self.conservation_failures, 0)
        self.assertEqual(self.unresolved_words, 0)

    def test_genesis_1_1_and_1_2_signals(self) -> None:
        v1 = self.by_id["Gen.1.1"]
        self.assertIn("ELO-MIXED", v1["tags"])
        det1 = v1["deterministic_amarline"]
        self.assertNotIn("Gods;", det1)
        for expected in ("beginning", "gods", "created", "skies", "land"):
            self.assertIn(expected, det1.lower())
        absorbed_markers = [a for a in v1["trace"]["absorbed_atoms"] if a["display"] == "→"]
        self.assertEqual(len(absorbed_markers), 2)

        v2 = self.by_id["Gen.1.2"]
        self.assertIn("SDBH-AMBIG", v2["tags"])

    def test_infinitive_absolute_and_construct_bridge_gen_2_17(self) -> None:
        v = self.by_id["Gen.2.17"]
        self.assertIn("INF-ABS", v["tags"])
        det = v["deterministic_amarline"].lower()
        self.assertIn("dying, you will die", det)
        self.assertIn("not eat", det)
        self.assertIn("day of your eating", det)

    def test_manuscript_variants_gen_4_8_and_18_22(self) -> None:
        v4 = self.by_id["Gen.4.8"]
        self.assertIn("VARIANT", v4["tags"])
        self.assertGreaterEqual(len(v4["variants"]), 1)

        v18 = self.by_id["Gen.18.22"]
        self.assertIn("VARIANT", v18["tags"])
        self.assertGreaterEqual(len(v18["variants"]), 1)

    def test_gen_12_1_and_20_13_syntax(self) -> None:
        v12 = self.by_id["Gen.12.1"]
        self.assertIn("YHWH said to Abram", v12["deterministic_amarline"])
        self.assertIn("go for yourself", v12["deterministic_amarline"].lower())

        v20 = self.by_id["Gen.20.13"]
        self.assertIn("ELO-PL-VERB", v20["tags"])
        self.assertIn("caused me to wander", v20["deterministic_amarline"].lower())
        self.assertIn("he is my brother", v20["deterministic_amarline"].lower())
        self.assertNotIn("toward there", v20["deterministic_amarline"].lower())

    def test_gen_22_17_30_11_32_1_50_20(self) -> None:
        v22 = self.by_id["Gen.22.17"]["deterministic_amarline"].lower()
        self.assertNotIn("enemiesing", v22)
        self.assertNotIn("as as", v22)

        v30 = self.by_id["Gen.30.11"]["deterministic_amarline"].lower()
        self.assertIn("good fortune", v30)
        self.assertIn("gad", v30)

        v32 = self.by_id["Gen.32.1"]
        self.assertIn("VERS-DIFF", v32["tags"])
        self.assertEqual(v32["english_ref"], "Gen.31.55")

        v50 = self.by_id["Gen.50.20"]["deterministic_amarline"].lower()
        self.assertNotIn("the the", v50)
        self.assertIn("this day", v50)

    def test_exodus_leviticus_numbers_deuteronomy_flagships(self) -> None:
        ex3 = self.by_id["Exod.3.14"]["deterministic_amarline"]
        self.assertIn("I am who I am", ex3)

        ex15 = self.by_id["Exod.15.1"]["deterministic_amarline"].lower()
        self.assertNotIn("ising", ex15)
        self.assertNotIn("the the", ex15)

        ex20 = self.by_id["Exod.20.3"]["deterministic_amarline"].lower()
        self.assertIn("will not", ex20)
        self.assertIn("has not arisen", self.by_id["Deut.34.10"]["deterministic_amarline"].lower())
        self.assertNotIn("face of", ex20)

        lev19 = self.by_id["Lev.19.18"]["deterministic_amarline"].lower()
        self.assertIn("neighbor", lev19)

        num6 = self.by_id["Num.6.24"]["deterministic_amarline"]
        self.assertIn("YHWH", num6)
        self.assertIn("bless you", num6.lower())

        self.assertIn("very good", self.by_id["Gen.1.31"]["deterministic_amarline"].lower())
        self.assertIn("the sixth day", self.by_id["Gen.1.31"]["deterministic_amarline"].lower())
        self.assertIn("set it apart as holy", self.by_id["Gen.2.3"]["deterministic_amarline"].lower())
        self.assertIn("to work it and to keep it", self.by_id["Gen.2.15"]["deterministic_amarline"].lower())
        self.assertIn("both of them", self.by_id["Gen.2.25"]["deterministic_amarline"].lower())
        self.assertIn("those who bless you", self.by_id["Gen.12.3"]["deterministic_amarline"].lower())
        self.assertIn("departing", self.by_id["Gen.12.4"]["deterministic_amarline"].lower())
        self.assertIn("offer him up", self.by_id["Gen.22.2"]["deterministic_amarline"].lower())
        self.assertIn("on the third day", self.by_id["Gen.22.4"]["deterministic_amarline"].lower())
        self.assertIn("i am yhwh", self.by_id["Exod.20.2"]["deterministic_amarline"].lower())
        self.assertIn("brought you out", self.by_id["Exod.20.2"]["deterministic_amarline"].lower())
        self.assertIn("those who hate me", self.by_id["Exod.20.5"]["deterministic_amarline"].lower())
        self.assertIn("those who love me", self.by_id["Exod.20.6"]["deterministic_amarline"].lower())
        self.assertIn("keep it holy", self.by_id["Exod.20.8"]["deterministic_amarline"].lower())
        self.assertIn("the seventh day", self.by_id["Exod.20.11"]["deterministic_amarline"].lower())

        deut6 = self.by_id["Deut.6.4"]["deterministic_amarline"]
        self.assertIn("Hear", deut6)
        self.assertIn("YHWH", deut6)


    def test_neighbor_collocation_pmi_sense_ranking(self) -> None:
        # Exact same Hebrew word ruach (H7307) shifts probabilistic ranking purely from 23,213-verse Tanakh neighbor PMI!
        v_gen1 = self.by_id["Gen.1.2"]
        r1 = next(p for t in v_gen1["tokens"] for p in t["parts"] if p.get("strong_num") == "7307")
        self.assertTrue(r1.get("has_choices"))
        self.assertEqual(sum(c["prob"] for c in r1["sense_choices"]), 100)
        top2 = {c["label"].lower() for c in r1["sense_choices"][:2]}
        self.assertEqual(top2, {"wind", "spirit"})
        self.assertGreaterEqual(r1["sense_choices"][1]["prob"], 30)

        # Gen 41:38 (Joseph: spirit of Gods) -> decisively 'spirit' #1
        v_gen41 = self.by_id["Gen.41.38"]
        r41 = next(p for t in v_gen41["tokens"] for p in t["parts"] if p.get("strong_num") == "7307")
        self.assertEqual(r41["sense_choices"][0]["label"].lower(), "spirit")

        # Exod 10:13 (east wind + locusts) -> decisively 'wind' #1
        v_exo = self.by_id["Exod.10.13"]
        rex = next(p for t in v_exo["tokens"] for p in t["parts"] if p.get("strong_num") == "7307")
        self.assertEqual(sum(c["prob"] for c in rex["sense_choices"]), 100)
        self.assertEqual(rex["sense_choices"][0]["label"].lower(), "wind")

        # 1Sam 16:13 (spirit of YHWH rushed on David) -> decisively 'spirit' #1
        sam16 = {v["id"]: v for v in genesis_engine.build_book_chapter("1Sam", 16, use_overlay=False)}
        rsam = next(p for t in sam16["1Sam.16.13"]["tokens"] for p in t["parts"] if p.get("strong_num") == "7307")
        self.assertEqual(rsam["sense_choices"][0]["label"].lower(), "spirit")


    def test_full_tanakh_poetic_and_prophetic_flagships(self) -> None:
        ps23 = {v["id"]: v for v in genesis_engine.build_book_chapter("Ps", 23, use_overlay=False)}
        self.assertTrue(ps23["Ps.23.1"]["is_poetic"])
        self.assertIn("yhwh", ps23["Ps.23.1"]["deterministic_amarline"].lower())
        self.assertNotIn("mizemwor", ps23["Ps.23.1"]["deterministic_amarline"].lower())

        isa40 = {v["id"]: v for v in genesis_engine.build_book_chapter("Isa", 40, use_overlay=False)}
        self.assertIn("comfort", isa40["Isa.40.1"]["deterministic_amarline"].lower())

        dan2 = {v["id"]: v for v in genesis_engine.build_book_chapter("Dan", 2, use_overlay=False)}
        self.assertIn("king", dan2["Dan.2.4"]["deterministic_amarline"].lower())


if __name__ == "__main__":
    unittest.main()
