"""v54 — Bloc « Créatures » de l'onglet En partie : rangées groupées, PV, attaques, sauvegardes, tests."""
from __future__ import annotations

import random
import sys
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))

from core.data_loader import Database  # noqa: E402
from core.engine import Engine  # noqa: E402

DB = Database(ROOT / "data")


def ranger(lvl=5):
    ch = Engine.new_character(DB)
    ch.edition_mode = "2014"
    ch.classes = [{"nom": "Rôdeur", "niveau": lvl, "sous_classe": "Maître des bêtes", "pv_jets": []}]
    eng = Engine(DB, ch)
    eng.normalize()
    eng.set_class_option("compagnon_rodeur", 0, "Loup (FP 1/4)")
    eng.normalize()
    return eng


class MoteurTests(unittest.TestCase):
    def test_rien_sans_creature(self):
        ch = Engine.new_character(DB)
        self.assertEqual(Engine(DB, ch).creature_rows(), [])

    def test_rangees_groupees(self):
        eng = ranger()
        eng.summon_cast("Invocation d'animaux", 3, "loup", 8)
        rows = eng.creature_rows()
        self.assertEqual([(r["nom"], r["nombre"]) for r in rows], [("Loup", 1), ("Loup", 8)])
        comp, pack = rows
        self.assertTrue(comp["ordre"] and comp["attaques"][0]["tuile"].startswith("compagnon:"))
        self.assertIn("votre action", comp["tour"])
        self.assertEqual(comp["ca"], 16)
        self.assertEqual(pack["tour"], "Sa propre initiative")
        self.assertEqual((pack["ca"], pack["attaques"][0]["bonus"], pack["attaques"][0]["tuile"]), (13, 4, ""))
        pack_inst = eng.menagerie_get(pack["uid"])
        pack_inst["statut"] = "Congédié"
        self.assertEqual(len(eng.creature_rows()[1]["membres"]), 7)      # créature congédiée : masquée

    def test_esprit_tasha_apres_vous(self):
        ch = Engine.new_character(DB)
        ch.classes = [{"nom": "Magicien", "niveau": 9, "sous_classe": "", "pv_jets": []}]
        eng = Engine(DB, ch)
        eng.normalize()
        eng.summon_cast("Convocation de bête", 2, "esprit_bestial_terre")
        self.assertEqual(eng.creature_rows()[0]["tour"], "Agit juste après vous")

    def test_pv_et_disparition(self):
        eng = ranger()
        inst = eng.summon_cast("Invocation d'animaux", 3, "loup", 2)[0]
        inst["pv_temp"] = 3
        eng.creature_damage(inst["uid"], 5)
        self.assertEqual((inst["pv_temp"], inst["pv"]), (0, 9))
        msg = eng.creature_damage(inst["uid"], 50)
        self.assertIn("disparaît", msg)
        self.assertIsNone(eng.menagerie_get(inst["uid"]))
        comp = eng.creature_rows()[0]["membres"][0]
        self.assertEqual(eng.creature_set_hp(comp["uid"], 0), "Loup : 0 PV.")   # le compagnon reste
        self.assertEqual(eng.menagerie_get(comp["uid"])["statut"], "À 0 PV")
        self.assertEqual(eng.creature_rows()[0]["membres"][0]["statut"], "À 0 PV")   # toujours visible
        eng.creature_set_hp(comp["uid"], 5)
        self.assertEqual(eng.menagerie_get(comp["uid"])["statut"], "Actif")

    def test_groupe_attaque_et_sauvegarde(self):
        eng = ranger()
        uids = [i["uid"] for i in eng.summon_cast("Invocation d'animaux", 3, "loup", 4)]
        res = eng.creature_group_attack(uids, 0, 13, random.Random(3))
        self.assertEqual(len(res["lignes"]), 4)
        self.assertLessEqual(res["touches"], 4)
        none = eng.creature_group_attack(uids, 0, 99, random.Random(1))
        self.assertTrue(all("raté" in l or "critique" in l for l in none["lignes"]))
        saves = eng.creature_group_saves(uids, "Dextérité", random.Random(2))
        self.assertTrue(all(t == d + 2 for _n, d, t in saves))              # loup : Dex 15 -> +2
        save = eng.creature_action_save(eng.entity("loup")["actions"][0])
        self.assertEqual((save["dd"], save["carac"]), (11, "Force"))


class UiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import qt_stub
        qt_stub.install()

    def _win(self, eng):
        from ui.main_window import MainWindow
        win = MainWindow(DB)
        win.engine.ch = eng.ch
        win.engine.normalize()
        return win

    def test_bloc_masque_sans_creature(self):
        from ui.main_window import MainWindow
        win = MainWindow(DB)
        win.combat_tab.refresh()
        self.assertFalse(win.combat_tab.creature_panel.shown)

    def test_bloc_et_actions(self):
        eng = ranger()
        eng.summon_cast("Invocation d'animaux", 3, "loup", 3)
        win = self._win(eng)
        tab = win.combat_tab
        tab.refresh()
        panel = tab.creature_panel
        self.assertTrue(panel.shown)
        self.assertEqual(len(panel._key), 2)
        self.assertFalse([k for k in tab.turn_tiles if str(k).startswith("compagnon:")])   # pas en double
        rows = win.engine.creature_rows()
        import ui.creature_bar as CB
        with mock.patch.object(CB, "ask_choice", return_value="Force (+1)"), \
                mock.patch.object(CB, "ask_yes_no", return_value=True) as yes:
            panel._on_save(rows[1])                                     # groupe : un jet par loup
        self.assertEqual(yes.call_args[0][2].count("d20"), 3)
        with mock.patch.object(CB, "ask_choice", side_effect=lambda *a: a[3][1]), \
                mock.patch.object(CB, "ask_int", return_value=13), \
                mock.patch.object(CB, "ask_yes_no", return_value=True) as yes:
            panel._on_attack(rows[1], rows[1]["attaques"][0])            # toutes ensemble
        self.assertIn("touche(s)", yes.call_args[0][2])
        with mock.patch.object(CB, "roll_dice", return_value=None) as rd:
            panel._on_tests(rows[1])
            with mock.patch.object(CB, "ask_choice", return_value="Dextérité (+2)"):
                panel._on_save(rows[0])
        rd.assert_called_once()
        with mock.patch.object(tab, "_on_turn_tile") as tile:
            panel._on_attack(rows[0], rows[0]["attaques"][0])            # compagnon : tuile (coût dépensé)
        tile.assert_called_once_with(rows[0]["attaques"][0]["tuile"])
        with mock.patch.object(CB, "ask_choice", side_effect=lambda *a: a[3][0]), \
                mock.patch.object(CB, "ask_int", return_value=99):
            panel._on_damage(rows[1])
        self.assertEqual(len(win.engine.creature_rows()[1]["membres"]), 2)


if __name__ == "__main__":
    unittest.main()
