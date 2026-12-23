"""v59 — Vérification des règles : sorts à deux types de dégâts (les deux sont lancés, en 2014 comme en 2024) et repos
court de l'ensorceleur de niveau 20 (2014 : 4 points ; 2024 : seulement Restauration d'ensorceleur)."""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from core import dice as D  # noqa: E402
from core import rules as R  # noqa: E402
from core.data_loader import Database  # noqa: E402
from core.engine import Engine  # noqa: E402

DB = Database(ROOT / "data")


def caster(cls: str, ed: int, lvl: int) -> Engine:
    ch = Engine.new_character(DB)
    ch.edition_mode = str(ed)
    ch.classes = [{"nom": cls, "niveau": lvl, "sous_classe": "", "pv_jets": [], "edition": ed}]
    eng = Engine(DB, ch)
    eng.normalize()
    return eng


class DeuxTypesTests(unittest.TestCase):
    def test_formules(self):
        eng = caster("Magicien", 2014, 20)
        for name, lvl, formula, dtype in (
                ("Colonne de flamme", 5, "4d6+4d6", "feu et radiant"),
                ("Colonne de flamme", 7, "6d6+4d6", "feu et radiant"),               # 2014 : un seul type augmente
                ("Colonne de flamme (2024)", 5, "5d6+5d6", "feu et radiant"),
                ("Colonne de flamme (2024)", 7, "7d6+7d6", "feu et radiant"),        # 2024 : les deux
                ("Tempête de grêle", 5, "3d8+4d6", "contondant et froid"),
                ("Tempête de grêle (2024)", 5, "3d10+4d6", "contondant et froid"),
                ("Vague destructrice", 5, "5d6+5d6", "tonnerre et radiant ou nécrotique"),
                ("Vague destructrice (2024)", 5, "5d6+5d6", "tonnerre et radiant ou nécrotique"),
                ("Tempête radieuse de Jallarzi", 6, "3d10+3d10", "radiant et tonnerre"),
                ("Nuée de météores", 9, "20d6+20d6", "feu et contondant"),
                ("Nuée de météores (2024)", 9, "20d6+20d6", "feu et contondant")):
            vals = eng.spell_values(name, lvl)
            self.assertEqual((vals["degats"], vals["type_degats"]), (formula, dtype), name)
            spec = eng.spell_resolution(name, lvl)["degats"]
            res = D.roll_damage(spec)
            self.assertEqual(sum(v for _k, v in D.typed_totals(spec.parts, res)), res.total, name)

    def test_autres_sorts_inchanges(self):
        self.assertEqual(R.second_damage(DB.find_spell("Voracité de Hadar"), 3), ("", "", ""))   # autre moment, autre JS
        vals = caster("Magicien", 2014, 9).spell_values("Boule de feu", 4)
        self.assertEqual((vals["degats"], vals["type_degats"], vals["parts"]), ("9d6", "feu", []))

    def test_ensorceleur_20(self):
        for ed, left in ((2014, 16), (2024, 10)):
            eng = caster("Ensorceleur", ed, 20)
            eng.ch.ressources_utilisees["sorcellerie"] = 20
            eng.short_rest()
            self.assertEqual(eng.ch.ressources_utilisees.get("sorcellerie", 0), left, ed)


if __name__ == "__main__":
    unittest.main()
