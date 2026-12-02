"""v54 : objets qui évoluent (sélecteur d'état), Dents de Dahlver-Nar retirées, disciplines élémentaires remplaçables
à la montée de niveau."""
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))

from core.data_loader import Database  # noqa: E402
from core.engine import Engine  # noqa: E402
from core.character import Character  # noqa: E402

DB = Database(ROOT / "data")


def sheet(cls="Guerrier", lvl=10, sub=""):
    ch = Engine.new_character(DB)
    ch.classes = [{"nom": cls, "niveau": lvl, "sous_classe": sub, "pv_jets": []}]
    eng = Engine(DB, ch)
    eng.normalize()
    return eng


def worn(eng, name):
    eng.add_magic_gear(name, eng.magic_base_options(name)[0])
    i = len(eng.ch.objets_magiques) - 1
    eng.ch.objets_magiques[i]["harmonise"] = True
    eng.equip_magic_gear(i)
    return i


def slot_of(eng, i):
    uid = eng.ch.objets_magiques[i]["uid"]
    return next(s for s in eng.ch.armes_cac + eng.ch.armes_distance if s.get("objet") == uid)


class CatalogTests(unittest.TestCase):
    def test_evolving_items_detected(self):
        evolving = {n for n, i in DB.magic_items.items() if i.get("evolution")}
        self.assertEqual(len(evolving), 19)
        self.assertEqual([s["etat"] for s in DB.magic_items["Grovelthrash"]["evolution"]["etats"]],
                         ["Dormant", "Éveillé", "Exalté"])
        self.assertEqual(len(DB.magic_items["Arme de courroux du dragon"]["evolution"]["etats"]), 4)

    def test_base_weapon_from_subtype(self):
        eng = sheet()
        self.assertEqual(eng.magic_base_options("Grovelthrash"), ["Marteau de guerre"])
        self.assertEqual(eng.magic_base_options("Volonté de la Serre"), ["Pic de guerre"])

    def test_dahlver_nar_removed(self):
        self.assertNotIn("Dents de Dahlver-Nar", DB.magic_items)
        ch = Engine.new_character(DB)
        ch.objets_magiques = [{"nom": "Dents de Dahlver-Nar", "equipe": True}]
        eng = Engine(DB, ch)
        eng.normalize()                                  # ancienne sauvegarde : l'objet disparaît sans erreur
        self.assertEqual(eng.ch.objets_magiques, [])


class StateTests(unittest.TestCase):
    def test_weapon_bonus_and_tiles_follow_state(self):
        eng = sheet()
        i = worn(eng, "Grovelthrash")
        entry = eng.ch.objets_magiques[i]
        self.assertEqual(eng.evolution_state(entry), "Dormant")
        self.assertEqual(slot_of(eng, i)["bonus"], 1)
        self.assertNotIn("Tremblement de terre", [p["sort"] for p in eng.magic_item_powers()])
        self.assertIn("éveillé", eng.set_evolution_state(i, "Éveillé"))
        self.assertEqual(slot_of(eng, i)["bonus"], 2)
        eng.set_evolution_state(i, "Exalté")
        self.assertEqual(slot_of(eng, i)["bonus"], 3)
        self.assertIn("Tremblement de terre", [p["sort"] for p in eng.magic_item_powers()])
        self.assertIn("Exalté", eng.magic_display_name(entry))

    def test_fizban_weapon(self):
        eng = sheet()
        i = worn(eng, "Arme de courroux du dragon")
        bonuses = []
        for st in eng.evolution_states(eng.ch.objets_magiques[i]):
            eng.set_evolution_state(i, st)
            bonuses.append(slot_of(eng, i)["bonus"])
        self.assertEqual(bonuses, [0, 1, 2, 3])
        self.assertEqual(eng.entry_item(eng.ch.objets_magiques[i])["rarete"], "légendaire")

    def test_armor_ac_follows_state(self):
        eng = sheet("Druide")
        i = worn(eng, "Peau du gardien sauvage")
        acs = []
        for st in ("Dormante", "Éveillée", "Exaltée"):
            eng.set_evolution_state(i, st)
            acs.append(eng.armor_class()[0])
        self.assertEqual(acs[1] - acs[0], 1)
        self.assertEqual(acs[2] - acs[0], 2)

    def test_unknown_state_refused_and_saved(self):
        eng = sheet()
        i = worn(eng, "Grovelthrash")
        self.assertEqual(eng.set_evolution_state(i, "Divin"), "")
        eng.set_evolution_state(i, "Éveillé")
        ch = Character.from_dict(eng.ch.to_dict())
        self.assertEqual(ch.objets_magiques[i]["etat_evolution"], "Éveillé")

    def test_plain_item_unchanged(self):
        eng = sheet()
        self.assertIs(eng.entry_item({"nom": "Épée vorpale"}), DB.magic_items["Épée vorpale"])
        self.assertEqual(eng.evolution_states({"nom": "Épée vorpale"}), [])


class UiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import qt_stub
        qt_stub.install()

    def test_inventory_state_change(self):
        from unittest import mock
        from ui.main_window import MainWindow
        win = MainWindow(DB)
        eng = win.engine
        worn(eng, "Grovelthrash")
        tab = win.inventory_tab
        tab.refresh()
        tab.table.setCurrentCell(len(eng.ch.equipement) + len(eng.ch.objets_magiques) - 1, 0)
        with mock.patch("ui.dialogs.ask_choice", return_value="Exalté"):
            self.assertIn("exalté", tab._on_evolution())
        self.assertEqual(eng.ch.objets_magiques[-1]["etat_evolution"], "Exalté")


class DisciplineReplaceTests(unittest.TestCase):
    def test_replace_one_when_learning_new(self):
        eng = sheet("Moine", 5, "Voie des Quatre Éléments")
        eng.ch.options_classe["disciplines"] = ["Poing des quatre tonnerres"]
        sim = eng.simulate_level_up("Moine")
        self.assertIn("disciplines", eng.level_option_keys(sim))
        self.assertTrue(eng.level_replace_allowed(sim, "disciplines", "Moine"))
        self.assertTrue(eng.level_replace_option(sim, "disciplines", "Poing des quatre tonnerres", "Poing de l'air"))
        self.assertIn("Poing de l'air", sim.known_disciplines())


if __name__ == "__main__":
    unittest.main()
