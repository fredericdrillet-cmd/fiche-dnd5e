"""Tests v64 : attaques multiples des bêtes (Forme sauvage, Métamorphose) et profils réels des petites bêtes."""
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "tests")]
import qt_stub  # noqa: E402

qt_stub.install()

from test_v12_wildshape import moon  # noqa: E402
from test_v5_features import DB  # noqa: E402


class BeastTests(unittest.TestCase):
    def test_multiattack(self):
        eng = moon()
        self.assertEqual(eng.attacks_per_action(), 1)
        for name, n in (("Ours brun", 2), ("Loup", 1), ("Scorpion géant", 3)):
            eng.ch.forme_active = name
            self.assertEqual(eng.attacks_per_action(), n, name)
        eng.ch.forme_active = ""
        self.assertEqual(eng.attacks_per_action(), 1)

    def test_second_attack_still_open(self):
        eng = moon()
        eng.ensure_combat_started()
        eng.assume_form("Ours brun")
        self.assertTrue(eng.use_turn_action("bete:0")["ok"])
        tile = next(t for t in eng.turn_actions() if t["id"] == "bete:1")
        self.assertTrue(tile["disponible"], tile["raison"])
        self.assertTrue(eng.use_turn_action("bete:1")["ok"])
        self.assertFalse(next(t for t in eng.turn_actions() if t["id"] == "bete:0")["disponible"])

    def test_opportunity_uses_the_beast(self):
        eng = moon()
        eng.assume_form("Ours brun")
        res = eng.use_turn_action("reaction:opportunite")
        self.assertEqual((res["bete"], res["degats"].formula), (0, "2d6+4"))
        self.assertIn("Attaque d'opportunité — Ours brun — Griffes", res["attaque"].title)

    def test_no_guessed_profile_left(self):
        eng = moon()
        for name in DB.beasts:
            eng.ch.forme_active = name
            self.assertFalse([a for a in eng.beast_attacks() if a["estime"]], name)

    def test_poison_added(self):
        eng = moon()
        for name, want in (("Crapaud géant", "1d10+2+1d10"), ("Serpent volant", "1+3d4")):
            eng.ch.forme_active = name
            eng.ch.tour_action, eng.ch.tour_attaques = False, 0
            res = eng.use_turn_action("bete:0")
            self.assertEqual((res["degats"].formula, res["degats"].parts[1][1]), (want, "poison"))


if __name__ == "__main__":
    unittest.main()
