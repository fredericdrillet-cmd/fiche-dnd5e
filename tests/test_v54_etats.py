"""v54 — Audit des états (2014 et 2024) : avantage / désavantage / échec automatique, vitesse, initiative 2024,
concentration rompue, épuisement, états entraînés (Inconscient → À terre, Pétrifié → immunité à Empoisonné) et
neutralisé sans action, action bonus ni réaction."""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from core.data_loader import Database  # noqa: E402
from core.engine import Engine  # noqa: E402

DB = Database(ROOT / "data")
ABS = ("Force", "Dextérité", "Constitution", "Intelligence", "Sagesse", "Charisme")


def sheet(ed: int, *keys: str) -> Engine:
    ch = Engine.new_character(DB)
    ch.edition_mode = str(ed)
    ch.classes = [{"nom": "Magicien", "niveau": 5, "sous_classe": "", "pv_jets": [], "edition": ed}]
    eng = Engine(DB, ch)
    eng.apply_default_saves()
    eng.normalize()
    ch.concentration = "Flou"
    for k in keys:
        eng.add_effect(k)
    return eng


def mode(d: dict) -> str:
    return "e" if d.get("echec") else "a" if d.get("avantage") else "d" if d.get("desavantage") else "-"


class MecaniqueDesEtatsTests(unittest.TestCase):
    # état : (attaque, JS For/Dex/Con/Int/Sag/Cha, tests, vitesse nulle, concentration rompue)
    REF = {"a_terre": ("d", "------", "-", False, False), "agrippe": ("-", "------", "-", True, False),
           "aveugle": ("d", "------", "-", False, False), "effraye": ("d", "------", "d", False, False),
           "empoisonne": ("d", "------", "d", False, False), "entrave": ("d", "-d----", "-", True, False),
           "neutralise": ("-", "------", "-", False, True), "invisible": ("a", "------", "-", False, False),
           "paralyse": ("-", "ee----", "-", True, True), "inconscient": ("d", "ee----", "-", True, True),   # À terre entraîné
           "petrifie": ("-", "ee----", "-", True, True)}

    def test_table_des_etats(self):
        for ed in (2014, 2024):
            for key, (att, js, test, still, broken) in self.REF.items():
                with self.subTest(etat=key, edition=ed):
                    eng = sheet(ed, key)
                    self.assertEqual(mode(eng.attack_mods()), att)
                    self.assertEqual("".join(mode(eng.save_mods(a)) for a in ABS), js)
                    self.assertEqual(mode(eng.check_mods("Force")), test)
                    self.assertEqual(eng.speed() == 0, still)
                    self.assertEqual(not eng.ch.concentration, broken)

    def test_etourdi_selon_l_edition(self):
        self.assertEqual(sheet(2014, "etourdi").speed(), 0)
        eng = sheet(2024, "etourdi")
        self.assertGreater(eng.speed(), 0)                              # 2024 : on peut encore se déplacer
        self.assertEqual(eng.condition_initiative(), ([], ["Étourdi"]))    # neutralisé : désavantage

    def test_initiative_2024(self):
        self.assertEqual(sheet(2024, "invisible").condition_initiative()[0], ["Invisible"])
        self.assertEqual(sheet(2014, "invisible").condition_initiative(), ([], []))

    def test_epuisement(self):
        e14, e24 = sheet(2014, "epuisement_4"), sheet(2024, "epuisement_2")
        self.assertEqual(e14.hp_max(), sheet(2014).hp_max() // 2)
        self.assertEqual(mode(e14.save_mods("Sagesse")), "d")
        self.assertEqual((e24.check_mods("Force")["bonus"], e24.save_mods("Sagesse")["bonus"]), (-4, -4))
        self.assertEqual(e24.speed(), sheet(2024).speed() - 3)
        for ed in (2014, 2024):
            eng = sheet(ed, "epuisement_3")
            eng.do_long_rest()
            self.assertEqual(eng.exhaustion_level(), 2)


class EtatsEntrainesTests(unittest.TestCase):

    def test_inconscient_a_terre(self):
        self.assertIn("a_terre", sheet(2014, "inconscient").ch.effets_actifs)

    def test_petrifie_immunise_contre_empoisonne(self):
        eng = sheet(2014, "empoisonne", "petrifie")
        self.assertNotIn("empoisonne", eng.ch.effets_actifs)
        self.assertFalse(eng.add_effect("empoisonne"))
        self.assertIn(("poison", "Pétrifié"), eng.defenses()["immunites"])

    def test_neutralise_sans_action_ni_reaction(self):
        for key in ("neutralise", "etourdi", "paralyse"):
            eng = sheet(2024, key)
            tiles = eng.turn_actions()
            self.assertFalse([t for t in tiles if t["type"] in ("Action", "Action bonus", "Réaction")
                              and t["disponible"]], key)
            self.assertTrue(all("ni réaction" in t["raison"] for t in tiles if t["type"] == "Action"))
            self.assertEqual(eng.defense_options("attaque", 15), eng.luck_defense_option())
        self.assertTrue(any(t["disponible"] for t in sheet(2024).turn_actions() if t["type"] == "Action"))


if __name__ == "__main__":
    unittest.main()
