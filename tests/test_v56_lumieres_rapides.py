"""v56 — Torche, bougie et lanterne dans les emplacements rapides ; poser une source allumée au sol et la ramasser
(carte tactique de l'application web)."""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from core.character import Character  # noqa: E402
from core.data_loader import Database  # noqa: E402
from core.engine import Engine  # noqa: E402
from core.light import light_key_for_item  # noqa: E402

DB = Database(ROOT / "data")


def engine() -> Engine:
    ch = Character()
    eng = Engine(DB, ch)
    ch.pv_actuels = ch.pv_max = 10
    ch.equipement = [{"nom": "Torche", "qte": 2}, {"nom": "Lanterne à capote", "qte": 1}]
    return eng


class LumieresRapidesTests(unittest.TestCase):
    def test_objets_de_lumiere(self):
        self.assertEqual(light_key_for_item("Torche"), "lumiere_torche")
        self.assertEqual(light_key_for_item("Lanterne sourde"), "lumiere_sourde")
        self.assertEqual(light_key_for_item("Épée longue"), "")

    def test_allumer_puis_eteindre_depuis_l_emplacement(self):
        eng = engine()
        self.assertTrue(eng.set_quick_slot(0, "Torche")[0])
        tile = next(t for t in eng.turn_actions() if t["id"] == "rapide:0")
        self.assertEqual(tile["type"], "Gratuit")
        self.assertTrue(tile["disponible"])
        res = eng.use_turn_action("rapide:0")
        self.assertTrue(res["ok"])
        self.assertNotIn("rapide", res)                   # rien à faire dans l'interface
        self.assertEqual(eng.active_light(), ["lumiere_torche"])
        self.assertEqual(eng.ch.equipement[0]["qte"], 1)
        self.assertFalse(eng.ch.tour_action)               # interaction gratuite
        tile = next(t for t in eng.turn_actions() if t["id"] == "rapide:0")
        self.assertIn("éteindre", tile["nom"])
        self.assertTrue(eng.use_turn_action("rapide:0")["ok"])
        self.assertEqual(eng.active_light(), [])

    def test_lanterne_sans_huile_grisee(self):
        eng = engine()
        eng.set_quick_slot(1, "Lanterne à capote")
        tile = next(t for t in eng.turn_actions() if t["id"] == "rapide:1")
        self.assertFalse(tile["disponible"])
        self.assertIn("huile", tile["raison"])

    def test_poser_et_ramasser(self):
        eng = engine()
        eng.light_source("lumiere_torche")
        eng.ch.effets_rounds["lumiere_torche"] = 250
        posee = eng.drop_light("lumiere_torche")
        self.assertEqual((posee["key"], posee["rounds"], posee["vive"]), ("lumiere_torche", 250, "6 m"))
        self.assertEqual(eng.active_light(), [])
        self.assertIsNone(eng.drop_light("lumiere_torche"))
        other = engine()
        self.assertIn("ramassée", other.pick_up_light("lumiere_torche", 250))
        self.assertEqual(other.active_light(), ["lumiere_torche"])
        self.assertEqual(other.ch.effets_rounds["lumiere_torche"], 250)


if __name__ == "__main__":
    unittest.main()
