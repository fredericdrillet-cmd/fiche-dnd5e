"""v54 : inspiration bardique reçue (recevoir, utiliser dans les jets, variantes de collège) et écarts AideDD."""
import random
import sys
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))

from core.data_loader import Database  # noqa: E402
from core.engine import Engine  # noqa: E402
from core.character import Character  # noqa: E402

DB = Database(ROOT / "data")


def sheet(cls="Guerrier", lvl=3, sub="", edition="2014"):
    ch = Engine.new_character(DB)
    ch.classes = [{"nom": cls, "niveau": lvl, "sous_classe": sub, "pv_jets": []}]
    eng = Engine(DB, ch)
    eng.normalize()
    if edition == "2024":
        eng.set_edition_mode("2024")
        eng.normalize()
    return eng


class ReceiveTests(unittest.TestCase):
    def test_receive_shows_effect_with_duration(self):
        eng = sheet()
        msg = eng.receive_bardic(8)
        self.assertIn("d8", msg)
        self.assertEqual(eng.bardic_held()["de"], 8)
        self.assertIn("inspiration_bardique", eng.active_effect_keys())
        self.assertEqual(eng.effect_rounds("inspiration_bardique"), 100)       # 10 minutes

    def test_2024_lasts_one_hour(self):
        eng = sheet(edition="2024")
        eng.receive_bardic(6)
        self.assertEqual(eng.effect_rounds("inspiration_bardique"), 600)

    def test_one_die_at_a_time(self):
        eng = sheet()
        eng.receive_bardic(6)
        self.assertIn("remplace", eng.receive_bardic(12))
        self.assertEqual(eng.bardic_held()["de"], 12)

    def test_unknown_die_refused(self):
        eng = sheet()
        eng.receive_bardic(20)
        self.assertIsNone(eng.bardic_held())

    def test_expires_after_duration(self):
        eng = sheet()
        eng.receive_bardic(8)
        self.assertIn("Inspiration bardique", eng.tick_effects(100))
        self.assertIsNone(eng.bardic_held())

    def test_removing_status_icon_drops_die(self):
        eng = sheet()
        eng.receive_bardic(8)
        eng.remove_effect("inspiration_bardique")
        self.assertIsNone(eng.bardic_held())
        self.assertEqual(eng.ch.inspiration_bardique, {})

    def test_saved_and_reloaded(self):
        eng = sheet()
        eng.receive_bardic(10, "vaillance")
        ch = Character.from_dict(eng.ch.to_dict())
        self.assertEqual(ch.inspiration_bardique["college"], "vaillance")
        self.assertEqual(Character.from_dict({}).inspiration_bardique, {})


class UseTests(unittest.TestCase):
    def test_standard_die_added_and_consumed(self):
        eng = sheet()
        eng.receive_bardic(8)
        self.assertTrue(eng.bardic_available_for("attaque"))
        self.assertFalse(eng.bardic_available_for("degats"))
        use = eng.use_bardic("attaque", random.Random(3))
        self.assertTrue(1 <= use["bonus"] <= 8)
        self.assertIsNone(eng.bardic_held())
        self.assertEqual(eng.use_bardic("attaque")["bonus"], 0)              # plus rien à dépenser

    def test_2024_reminder(self):
        eng = sheet(edition="2024")
        eng.receive_bardic(8)
        self.assertIn("échoue", eng.use_bardic("sauvegarde")["note"])

    def test_valor_damage_and_ac(self):
        eng = sheet()
        eng.receive_bardic(8, "vaillance")
        self.assertTrue(eng.bardic_available_for("degats"))
        self.assertIn("dégâts", eng.use_bardic("degats")["note"])
        eng.receive_bardic(8, "vaillance")
        self.assertIn("CA", eng.use_bardic_ac(random.Random(1)))
        self.assertIsNone(eng.bardic_held())
        eng.receive_bardic(8)
        self.assertEqual(eng.use_bardic_ac(), "")                         # sans Vaillance : pas de CA

    def test_eloquence_keeps_die_on_failure(self):
        eng = sheet()
        eng.receive_bardic(10, "eloquence")
        self.assertTrue(eng.use_bardic("test")["eloquence"])
        self.assertIsNone(eng.bardic_held())
        self.assertIn("gardez", eng.keep_bardic_after_fail())
        self.assertEqual(eng.bardic_held()["de"], 10)
        eng.receive_bardic(10)
        eng.use_bardic("test")
        self.assertEqual(eng.keep_bardic_after_fail(), "")                  # sans Éloquence

    def test_creation_variants(self):
        eng = sheet()
        eng.receive_bardic(6, "creation", 3)
        use = eng.use_bardic("competence", random.Random(2))
        self.assertEqual(len(use["rolls"]), 2)
        self.assertEqual(use["bonus"], max(use["rolls"]))
        eng.receive_bardic(6, "creation", 3)
        use = eng.use_bardic("sauvegarde", random.Random(2))
        self.assertEqual(eng.ch.pv_temporaires, use["bonus"] + 3)
        eng.receive_bardic(6, "creation", 3)
        self.assertIn("tonnerre", eng.use_bardic("attaque")["note"])


class UiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import qt_stub
        qt_stub.install()

    def test_dice_dialog_button_only_with_inspiration(self):
        from ui.main_window import MainWindow
        from ui.dice_dialog import DiceRollDialog
        win = MainWindow(DB)
        spec = win.engine.skill_spec("Athlétisme")
        self.assertIsNone(DiceRollDialog(win, spec).bardic_btn)
        win.engine.receive_bardic(8)
        dlg = DiceRollDialog(win, spec)
        self.assertIsNotNone(dlg.bardic_btn)
        before = dlg.result.total
        dlg._bardic()
        self.assertGreater(dlg.result.total, before)
        self.assertIn("Inspiration bardique", dlg.result.adjust)
        self.assertIsNone(win.engine.bardic_held())

    def test_dice_dialog_eloquence_keep_button(self):
        from ui.main_window import MainWindow
        from ui.dice_dialog import DiceRollDialog
        win = MainWindow(DB)
        win.engine.receive_bardic(8, "eloquence")
        dlg = DiceRollDialog(win, win.engine.save_spec("Force"))
        dlg._bardic()
        self.assertIsNotNone(dlg.bardic_keep_btn)
        dlg._bardic_keep()
        self.assertIsNotNone(win.engine.bardic_held())

    def test_damage_dialog_valor(self):
        from ui.main_window import MainWindow
        from ui.dice_dialog import DamageRollDialog
        win = MainWindow(DB)
        spec = win.engine.damage_spec("Épée", "1d8+3", "tranchant")
        self.assertIsNone(DamageRollDialog(win, spec).bardic_btn)
        win.engine.receive_bardic(8, "vaillance")
        dlg = DamageRollDialog(win, spec)
        before = dlg.result.total
        dlg._bardic()
        self.assertGreater(dlg.result.total, before)

    def test_combat_tab_receive_button(self):
        from ui.main_window import MainWindow
        win = MainWindow(DB)
        tab = win.combat_tab
        tab.refresh()
        self.assertIn("Recevoir", tab.bardic_btn.text())
        answers = iter(["d10", "Collège de la Vaillance"])
        with mock.patch("ui.combat_tab.ask_choice", side_effect=lambda *a, **k: next(answers)):
            tab.on_bardic()
        self.assertEqual(win.engine.bardic_held(), {"de": 10, "college": "vaillance", "cha": 0})
        tab.refresh()
        self.assertIn("d10", tab.bardic_btn.text())
        with mock.patch("ui.combat_tab.ask_choice", return_value="🛡 Ajouter le dé à la CA contre une attaque "
                                                                  "(réaction)"):
            self.assertIn("CA", tab.on_bardic())
        self.assertIsNone(win.engine.bardic_held())


class AideddGapsTests(unittest.TestCase):
    def test_skywrite_spell(self):
        sp = DB.spells.get("Écrire dans le ciel")
        self.assertIsNotNone(sp)
        self.assertEqual(sp["niveau"], 2)
        self.assertTrue(sp["rituel"])
        for cls in ("Artificier", "Barde", "Druide", "Magicien"):
            self.assertIn("Écrire dans le ciel", [s["nom"] for s in DB.spells_for_class(cls)])

    def test_eternal_mountain_defense_level_17(self):
        from core.disciplines import LEVELS
        self.assertEqual(LEVELS["Défense de la montagne éternelle"], 17)
        eng = sheet("Moine", 11, "Voie des Quatre Éléments")
        self.assertNotIn("Défense de la montagne éternelle", eng.discipline_option_set()["options"])
        eng = sheet("Moine", 17, "Voie des Quatre Éléments")
        self.assertIn("Défense de la montagne éternelle", eng.discipline_option_set()["options"])


if __name__ == "__main__":
    unittest.main()
