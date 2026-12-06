"""v54 — retours de test (série c) : hors combat, pas de round (actions à volonté, ressources toujours décomptées),
icônes du sac (« balle en cuir » n'est pas une armure), onglet Caractéristiques sans défilement (passifs sous les
compétences), bandeau « En partie » aligné, créatures sur une ligne."""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))

from core.data_loader import Database  # noqa: E402
from core.engine import Engine  # noqa: E402

DB = Database(ROOT / "data")


def make(classes=None):
    eng = Engine(DB, Engine.new_character(DB))
    eng.ch.classes = classes or [{"nom": "Guerrier", "niveau": 3, "sous_classe": "Champion", "pv_jets": []}]
    eng.normalize()
    return eng


def window(eng):
    import ui.main_window as mw
    mw.save_settings = lambda data: None
    win = mw.MainWindow(DB)
    win.engine = eng
    win.refresh_all()
    return win


def tile(eng, tid):
    return next(t for t in eng.turn_actions() if t["id"] == tid)


class EconomieHorsCombatTests(unittest.TestCase):
    def test_actions_a_volonte_hors_combat(self):
        eng = make()
        self.assertFalse(eng.in_combat())
        for _ in range(3):                                # Foncer trois fois : jamais « déjà utilisée »
            self.assertTrue(eng.use_turn_action("commune:foncer")["ok"])
            self.assertTrue(tile(eng, "commune:foncer")["disponible"])
        self.assertFalse(any(eng.turn_state()[k] for k in ("Action", "Action bonus", "Réaction")))

    def test_ressources_toujours_decomptees(self):
        eng = make()
        self.assertTrue(eng.use_turn_action("classe:second_souffle")["ok"])
        t = tile(eng, "classe:second_souffle")
        self.assertFalse(t["disponible"])                 # 1 / repos court : épuisé, même hors combat
        self.assertNotIn("ce tour", t["raison"])

    def test_en_combat_une_action_par_round(self):
        eng = make()
        eng.start_combat()
        self.assertTrue(eng.use_turn_action("commune:foncer")["ok"])
        t = tile(eng, "commune:foncer")
        self.assertFalse(t["disponible"])
        self.assertIn("déjà utilisée", t["raison"])
        eng.new_round()
        self.assertTrue(tile(eng, "commune:foncer")["disponible"])


class InterfaceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import qt_stub
        qt_stub.install()

    def test_icones_balle_en_cuir_et_armures(self):
        from ui.inventory_grid import item_icon_name
        for name in ("Un disque de bronze ou une balle en cuir", "Balle en cuir", "Disque de bronze"):
            self.assertNotIn(item_icon_name(name), ("objet_armure", "objet_vetements"), name)
        for name in ("Cuir clouté", "Armure de cuir", "Cotte de mailles", "Demi-plate", "Harnois"):
            self.assertEqual(item_icon_name(name), "objet_armure", name)

    def test_passifs_sur_une_ligne(self):
        win = window(make())
        sk = win.stats_tab.skills
        sk.refresh()
        self.assertNotIn("\n", sk.passive.text())
        self.assertIn("Perspicacité", sk.passive.text())

    def test_bandeau_epuisement_intitule(self):
        win = window(make())
        tab = win.combat_tab
        self.assertTrue(hasattr(tab, "_exh_cap") and hasattr(tab, "_exh_inline"))
        self.assertGreater(tab.HEADER_ROW_H, 0)
        tab.refresh()                                     # marge des chiffres : sans plantage sous le faux Qt

    def test_creatures_sur_une_ligne(self):
        from ui.creature_bar import CreaturePanel
        eng = make()
        eng.menagerie_add("araignee")
        win = window(eng)
        panel = win.combat_tab.creature_panel
        self.assertIsInstance(panel, CreaturePanel)
        self.assertEqual(panel._wrap([1, 2, 3]), [[1, 2, 3]])      # faux Qt : une seule ligne
        self.assertEqual(panel.SHORT["Transmettre un sort de contact"], "Sort de contact")
        panel.relayout_if_needed()


class DesSurvolesTests(unittest.TestCase):
    def test_d20_survole_rouge_en_bg3_et_propre_a_chaque_theme(self):
        import colorsys
        from ui import theme as T
        h, _l, s = colorsys.rgb_to_hls(*T._rgb(T.THEMES["bg3"].dice_hot))
        self.assertTrue((h < 0.04 or h > 0.96) and s > 0.4, T.THEMES["bg3"].dice_hot)    # rouge du thème
        for key, t in T.THEMES.items():
            self.assertNotEqual(t.dice_hot.upper(), t.ornament.upper(), key)
            self.assertGreaterEqual(min(T.contrast_ratio(t.dice_hot, b) for b in (t.panel, t.panel2, t.bg)), 2.95,
                                    key)

    def test_d20_redessines_au_changement_de_theme(self):
        src = (ROOT / "ui" / "main_window.py").read_text(encoding="utf-8")
        self.assertIn("refresh_d20_icons(self)", src)
        dd = (ROOT / "ui" / "dice_dialog.py").read_text(encoding="utf-8")
        self.assertIn("t.dice_hot", dd)


if __name__ == "__main__":
    unittest.main()
