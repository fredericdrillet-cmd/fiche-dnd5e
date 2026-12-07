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


class CoverageTests(unittest.TestCase):
    def test_tous_les_sorts_a_js_avec_des(self):
        """Chaque sort à JS qui a des dés de dégâts ouvre la fenêtre des dés avec le DD et la règle de réussite."""
        from core.data_loader import SAVE_TESTS
        eng = wizard(20)
        missing = []
        for sp in DB.spells.values():
            if sp.get("test") not in SAVE_TESTS or not D.has_dice(str(sp.get("degats", ""))):
                continue
            res = eng.spell_resolution(sp["nom"], sp["niveau"])
            spec = res and (res.get("degats") or res.get("reserve"))
            if spec is None or (res["mode"] == "sauvegarde" and not spec.save.get("carac")):
                missing.append(sp["nom"])
        self.assertEqual(missing, [])

    def test_regles_de_reussite_corrigees(self):
        for name, rule in (("Force fantasmagorique", "aucun"), ("Malédiction", "aucun"),
                           ("Châtiment du ban (2024)", "toujours")):
            self.assertEqual(DB.spells[name]["js_succes"], rule, name)
        self.assertIn("ne dépendent pas du jet", DB.spells["Vide vorace"]["js_succes"])

    def test_couteau_de_glace(self):
        eng = wizard()
        for name in ("Couteau de glace", "Couteau de glace (2024)"):
            res = eng.spell_resolution(name, 3)
            self.assertEqual(res["mode"], "attaque")
            self.assertEqual(res["degats"].formula, "1d10", name)          # le surclassement ne touche que l'explosion
            self.assertEqual(res["explosion"].formula, "4d6", name)
            self.assertEqual(res["explosion"].save["carac"], "Dextérité")
            self.assertEqual(res["explosion"].save["succes"], "aucun")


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
