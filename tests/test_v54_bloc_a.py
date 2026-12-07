"""v54 — Bloc A de la vérification : CA (Résistance draconique 2024), attaques (arts martiaux sur les armes de moine,
armes de guerre légères du moine 2024, style Arme de lancer, rage d'une arme lancée), surclassement des sorts
(sorts 2014 sans règle, Lame de feu et Main de Bigby 2024)."""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from core import rules as R  # noqa: E402
from core.data_loader import Database  # noqa: E402
from core.engine import Engine  # noqa: E402

DB = Database(ROOT / "data")


def mk(classes, mode="2014", **scores) -> Engine:
    ch = Engine.new_character(DB)
    ch.edition_mode = mode
    ch.classes = [{"nom": n, "niveau": lv, "sous_classe": s, "pv_jets": [], "edition": int(mode)}
                  for n, lv, s in classes]
    ch.methode = "manuel"
    ch.scores_manuel = {a: 10 for a in R.ABILITIES}
    ch.scores_manuel.update(scores)
    eng = Engine(DB, ch)
    eng.normalize()
    return eng


def style(eng: Engine, name: str) -> None:
    for slot in eng.fighting_style_slots():
        eng.ch.styles_combat[slot["id"]] = name


class ArmorClassTests(unittest.TestCase):
    def test_resistance_draconique_2024(self):
        e = mk([("Ensorceleur", 3, "Sorcellerie draconique")], "2024", Dextérité=14, Charisme=16)
        d = e.armor_class_detail()
        self.assertEqual(d["valeur"], 10 + 2 + 3)
        self.assertIn("Cha", d["formule"])
        self.assertIn("Charisme", e.ac_breakdown_text())

    def test_resilience_draconique_2014(self):
        e = mk([("Ensorceleur", 1, "Lignée draconique")], Dextérité=14, Charisme=16)
        self.assertEqual(e.armor_class_detail()["valeur"], 13 + 2)


class AttackTests(unittest.TestCase):
    def test_arts_martiaux_sur_arme_de_moine(self):
        e = mk([("Moine", 5, "")], Force=16)
        st = e.weapon_stats({"nom": "Dague"})
        self.assertEqual(st["degats"], "1d6+3")
        self.assertTrue(any("Arts martiaux" in n for n in st["styles"]))
        self.assertEqual(e.weapon_stats({"nom": "Épée longue"})["degats"].split("+")[0] in ("1d8", "1d10"), True)

    def test_moine_2024_arme_de_guerre_legere(self):
        e = mk([("Moine", 5, "")], "2024", Force=16)
        self.assertEqual(e.weapon_stats({"nom": "Cimeterre"})["degats"], "1d8+3")
        e = mk([("Moine", 5, "")], "2014", Force=16)
        self.assertEqual(e.weapon_stats({"nom": "Cimeterre"})["degats"], "1d6+3")   # pas une arme de moine 2014

    def test_style_arme_de_lancer(self):
        e = mk([("Guerrier", 1, "")], Force=16)
        style(e, "Arme de lancer")
        spec = e.weapon_damage_spec({"nom": "Hachette"})
        self.assertEqual(spec.formula, "1d6+3")          # au corps à corps : pas de bonus
        e.apply_thrown(spec, {"nom": "Hachette"})
        self.assertEqual(spec.formula, "1d6+5")
        self.assertEqual(spec.parts[0][0], "1d6+5")

    def test_rage_arme_lancee(self):
        e = mk([("Barbare", 3, "")], Force=16)
        e.add_effect("rage")
        spec = e.weapon_damage_spec({"nom": "Javeline"})
        self.assertEqual(spec.formula, "1d6+5")
        e.apply_thrown(spec, {"nom": "Javeline"})
        self.assertEqual(spec.formula, "1d6+3")          # 2014 : rage au corps à corps seulement
        e = mk([("Barbare", 3, "")], "2024", Force=16)
        e.add_effect("rage")
        spec = e.weapon_damage_spec({"nom": "Javeline"})
        e.apply_thrown(spec, {"nom": "Javeline"})
        self.assertEqual(spec.formula, "1d6+5")          # 2024 : toute attaque utilisant la Force


class UpcastTests(unittest.TestCase):
    def test_sorts_2014_deduits(self):
        e = mk([("Rôdeur", 9, ""), ], Sagesse=14)
        self.assertEqual(e.spell_values("Grêle d'épines", 2)["degats"], "2d10")
        for name, lvl, expected in (("Gravité amplifiée", 2, "3d8"), ("Glace entravante de Rime", 3, "4d8"),
                                    ("Gouffre gravitationnel", 5, "6d10")):
            self.assertEqual(e.spell_values(name, lvl)["degats"], expected, name)

    def test_degats_secondaires_inchanges(self):
        e = mk([("Magicien", 5, "")], Intelligence=16)
        self.assertEqual(e.spell_values("Couteau de glace", 3)["degats"], "1d10")
        self.assertIn("+1d6", e.db.find_spell("Couteau de glace")["sup_texte"])

    def test_lame_de_feu_2024(self):
        e = mk([("Druide", 5, "")], "2024", Sagesse=16)
        self.assertEqual(e.spell_values("Lame de feu (2024)", 2)["degats"], "3d6+3")
        self.assertEqual(e.spell_values("Lame de feu (2024)", 3)["degats"], "4d6+3")
        e = mk([("Druide", 5, "")], Sagesse=16)
        self.assertEqual(e.spell_values("Lame de feu", 3)["degats"], "3d6")   # 2014 : tous les deux niveaux
        self.assertEqual(e.spell_values("Lame de feu", 4)["degats"], "4d6")

    def test_main_de_bigby_2024(self):
        e = mk([("Magicien", 11, "")], "2024", Intelligence=16)
        self.assertEqual(e.spell_values("Main de Bigby (2024)", 6)["degats"], "7d8")


if __name__ == "__main__":
    unittest.main()
