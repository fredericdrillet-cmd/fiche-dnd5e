"""v54 — passe d'affichage en 1366 × 768 (thème Porte de Baldur) : tuiles de « En partie » réparties selon la
largeur, réglages d'armes de l'Inventaire sur plusieurs lignes, colonnes Race et Historique défilantes (portrait
qui ne recouvre plus le texte, langues jamais écrasées), encarts du résumé de classe défilants, badge ⭐ / ✦ de
l'onglet Carac sur toute la largeur, cases du bas du mannequin sans intitulé, portrait RP réduit."""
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


def make():
    eng = Engine(DB, Engine.new_character(DB))
    eng.ch.classes = [{"nom": "Guerrier", "niveau": 3, "sous_classe": "Champion", "pv_jets": []}]
    eng.ch.armes_cac[0]["nom"] = "Épée à deux mains"
    eng.normalize()
    return eng


def window(eng):
    import ui.main_window as mw
    mw.save_settings = lambda data: None
    win = mw.MainWindow(DB)
    win.engine = eng
    win.refresh_all()
    return win


class DisplayTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import qt_stub
        qt_stub.install()

    def test_tuiles_selon_la_largeur(self):
        win = window(make())
        tab = win.combat_tab
        tab.width = lambda: 1340                         # fenêtre 1366 : 9 tuiles par rangée, pas 14
        self.assertLess(tab._turn_cols(), tab.ICON_COLS)
        self.assertGreaterEqual(tab._turn_cols(), 6)
        tab.width = lambda: 2500
        self.assertEqual(tab._turn_cols(), tab.ICON_COLS)

    def test_deplacement_court_infobulle_complete(self):
        win = window(make())
        tab = win.combat_tab
        tips = []
        tab.turn_move_left.setToolTip = tips.append      # faux Qt : on regarde la dernière infobulle posée
        tab._turn_key = None
        tab.refresh()
        self.assertTrue(tab.turn_move_left.text().startswith("Reste "))
        self.assertIn("vitesse", tips[-1])

    def test_case_du_bas_du_mannequin(self):
        win = window(make())
        panel = win.inventory_tab.paperdoll
        panel.refresh()
        text = panel.slot_btns["main_principale"].text()
        self.assertIn("Épée à deux mains", text)
        self.assertNotIn("Main principale", text)           # l'intitulé passe à l'infobulle
        self.assertIn("Tête", panel.slot_btns["tete"].text())

    def test_colonnes_defilantes(self):
        from ui.race_tab import RaceTab
        win = window(make())
        tab = RaceTab(win)
        self.assertTrue(hasattr(tab, "race_lay"))           # contenu de la colonne Race, dans une zone défilante
        src = (ROOT / "ui" / "creation_wizard.py").read_text(encoding="utf-8")
        self.assertIn("race_panel.race_lay.insertWidget(1, self.race_choices)", src)
        self.assertIn("self._scroll(right_w)", src)          # page Historique : langues jamais écrasées
        cls_src = (ROOT / "ui" / "classes_tab.py").read_text(encoding="utf-8")
        self.assertEqual(cls_src.count("scrolled(self."), 4)  # PV, ressources, incantation, maîtrises

    def test_portrait_rp_tient_en_1366(self):
        from ui.rp_tab import PORTRAIT_SIZE
        self.assertLessEqual(PORTRAIT_SIZE[1], 340)
        self.assertEqual(PORTRAIT_SIZE[0] * 4, PORTRAIT_SIZE[1] * 3)   # toujours 3:4

    def test_boutons_et_filtres_de_l_inventaire(self):
        win = window(make())
        inv = win.inventory_tab
        self.assertEqual([inv.catalog_btn.text(), inv.magic_btn.text(), inv.infuse_btn.text()],
                         ["🛒 Catalogue", "✦ Magiques", "✨ Infusions"])
        inv._weapons_key = None
        inv._refresh_weapons()                              # réglages d'arme : construits sans erreur
        self.assertEqual(inv._chip_width(object(), "abc"), 9 * 3 + 30)   # estimation hors Qt


if __name__ == "__main__":
    unittest.main()
