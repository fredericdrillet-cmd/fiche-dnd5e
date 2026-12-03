"""v54 : fenêtre des dégâts d'un sort à jet de sauvegarde (DD, dégâts sur un échec / une réussite) et réserve de PV
de Sommeil / Couleurs dansantes (ordre croissant des PV expliqué)."""
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))

import qt_stub  # noqa: E402

qt_stub.install()

from core import dice as D  # noqa: E402
from core.data_loader import Database  # noqa: E402
from core.engine import Engine  # noqa: E402

DB = Database(ROOT / "data")


def wizard(lvl=5):
    ch = Engine.new_character(DB)
    ch.classes = [{"nom": "Magicien", "niveau": lvl, "sous_classe": "", "pv_jets": []}]
    eng = Engine(DB, ch)
    eng.normalize()
    return eng


class SaveOutcomeTests(unittest.TestCase):
    def test_moitie_arrondie_inferieur(self):
        save = {"dd": 14, "carac": "Dextérité", "succes": "moitie"}
        self.assertEqual(D.save_banner(save), "DD 14 — jet de sauvegarde de Dextérité")
        out = dict(D.save_outcomes(save, 27))
        self.assertEqual(out["Échec"], "27 dégâts")
        self.assertTrue(out["Réussite"].startswith("13 dégâts"))

    def test_aucun_et_toujours(self):
        self.assertEqual(dict(D.save_outcomes({"dd": 12, "carac": "Sagesse", "succes": "aucun"}, 9))["Réussite"],
                         "aucun dégât")
        self.assertTrue(dict(D.save_outcomes({"dd": 12, "carac": "Force", "succes": "toujours"}, 9))["Réussite"]
                        .startswith("9 dégâts"))
        self.assertEqual(D.save_outcomes({}, 9), [])
        self.assertEqual(D.save_banner({}), "")

    def test_boule_de_feu(self):
        eng = wizard()
        res = eng.spell_resolution("Boule de feu", 3)
        save = res["degats"].save
        self.assertEqual(save["carac"], "Dextérité")
        self.assertEqual(save["succes"], "moitie")
        self.assertEqual(save["dd"], 8 + eng.prof + eng.mod("Intelligence"))

    def test_attaque_sans_js(self):
        res = wizard().spell_resolution("Trait de feu", 0)
        self.assertEqual(res["degats"].save, {})


class PoolTests(unittest.TestCase):
    def test_des_par_niveau(self):
        eng = wizard(9)
        for lvl, f in ((1, "5d8"), (2, "7d8"), (3, "9d8"), (5, "13d8")):
            self.assertEqual(eng.spell_resolution("Sommeil", lvl)["reserve"].formula, f)
        self.assertEqual(eng.spell_resolution("Couleurs dansantes", 1)["reserve"].formula, "6d10")
        self.assertEqual(eng.spell_resolution("Couleurs dansantes", 3)["reserve"].formula, "10d10")
        self.assertIn("morts-vivants", eng.spell_resolution("Sommeil", 1)["reserve"].note)


class DialogTests(unittest.TestCase):
    def test_fenetre_des(self):
        from ui import dice_dialog
        spec = wizard().spell_resolution("Boule de feu", 3)["degats"]
        d = dice_dialog.DamageRollDialog(None, spec)
        self.assertIsNotNone(d.save_label)
        d._show_save()                                    # sans exception
        pool = wizard().spell_resolution("Sommeil", 1)["reserve"]
        self.assertIsNone(dice_dialog.DamageRollDialog(None, pool).save_label)
        self.assertIn("moins", dice_dialog.POOL_HELP)


if __name__ == "__main__":
    unittest.main()
