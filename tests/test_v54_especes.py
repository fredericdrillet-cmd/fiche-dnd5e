"""v54 : espèces relues avec Monstres du Multivers / Theros (corrections au chargement, core/race_fixes.py)."""
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from core.data_loader import Database  # noqa: E402
from core.engine import Engine  # noqa: E402

DB = Database(ROOT / "data")


def sheet(race, lvl=1):
    ch = Engine.new_character(DB)
    ch.race = race
    ch.classes[0]["niveau"] = lvl
    eng = Engine(DB, ch)
    eng.normalize()
    return eng


def cap(race, name):
    return next(c["description"] for c in DB.races[race]["capacites"] if c["nom"] == name)


class RaceFixTests(unittest.TestCase):
    def test_motm_aasimar_for_2014(self):
        eng = sheet("Aasimar (Multivers)", 3)
        self.assertIn("Aasimar (Multivers)", eng.race_options())
        self.assertEqual(DB.races["Aasimar (Multivers)"]["edition"], 2014)
        names = [t["nom"] for t in eng.turn_actions()]
        for n in ("Lumière", "Mains guérisseuses", "Révélation céleste"):
            self.assertIn(n, names)
        self.assertEqual(eng.darkvision()["portee"], 18.0)

    def test_text_fixes(self):
        self.assertNotIn("une seule fois par combat", cap("Gobelours", "Attaque surprise").lower())
        self.assertNotIn("soulever", cap("Centaure", "Morphologie équine"))
        self.assertNotIn("Élémentaire", cap("Elfe des mers", "Ami de la mer"))
        self.assertEqual(DB.race_languages("Elfe des mers"), ["Commun", "Au choix"])
        self.assertEqual(sheet("Elfe des mers").race_rule()["alternative"], [1, 1, 1])

    def test_earth_genasi_pass_without_trace_at_5(self):
        unlocked = {lvl: {s["nom"]: s["debloque"] for s in sheet("Genasi de terre", lvl).racial_spells()}
                    for lvl in (3, 5)}
        self.assertFalse(unlocked[3]["Passage sans trace"])
        self.assertTrue(unlocked[5]["Passage sans trace"])
        self.assertIn("plancher", cap("Genasi de terre", "Marche sur la terre"))


if __name__ == "__main__":
    unittest.main()
