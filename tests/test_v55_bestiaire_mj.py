"""v55 — Bestiaire du MJ (interface web) et bêtes ajoutées au bestiaire des formes sauvages."""
import json
import unittest
from pathlib import Path

from core.data_loader import Database

ROOT = Path(__file__).resolve().parent.parent


class BestiaireMjTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.db = Database(ROOT / "data")

    def test_fichier_ignore_par_le_moteur(self):
        self.assertFalse([w for w in self.db.warnings if "bestiaire_mj" in w])
        data = json.loads((ROOT / "data" / "bestiaire_mj.json").read_text(encoding="utf-8"))["bestiaire_mj"]
        self.assertEqual(data["nombre"], len(data["monstres"]))
        ids = [m["id"] for m in data["monstres"]]
        self.assertEqual(len(ids), len(set(ids)))
        gob = next(m for m in data["monstres"] if m["nom"] == "Gobelin")
        self.assertEqual((gob["ca"], gob["pv"], gob["pv_moy"], gob["taille"]), (15, "2d6", 7, "P"))
        self.assertTrue(any("toucher" in a for a in gob["actions"]))
        self.assertFalse([m for m in data["monstres"] if " - " in m["nom"]])

    def test_dinosaures_et_strige(self):
        for name, fp in (("Tyrannosaure", 8), ("Allosaure", 2), ("Ptéranodon", 0.25), ("Strige", 0.125)):
            beast = self.db.beasts[name]
            self.assertEqual(beast["fp"], fp)
            self.assertTrue(beast["actions"])
        self.assertTrue(self.db.beasts["Ptéranodon"]["vol"])
        self.assertTrue(self.db.beasts["Plésiosaure"]["nage"])


if __name__ == "__main__":
    unittest.main()
