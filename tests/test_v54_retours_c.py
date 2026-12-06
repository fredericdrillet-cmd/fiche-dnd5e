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


class RetoursDTests(unittest.TestCase):
    """Frappe du pommeau (1d4 + mod.), Entrée dans Dégâts / Soins, parchemins qui posent l'état du sort."""

    @classmethod
    def setUpClass(cls):
        import qt_stub
        qt_stub.install()

    def _row(self, eng, slot, key):
        return next(r for r in eng.weapon_actions(slot) if r.get("cle") == key)

    def test_frappe_du_pommeau_1d4_plus_mod_contondant(self):
        eng = make()
        slot = eng.ch.armes_cac[0] = {"nom": "Épée longue", "bonus": 0}
        dmg = eng.weapon_action_damage_spec(slot, self._row(eng, slot, "frappe_pommeau"))
        self.assertTrue(dmg.formula.startswith("1d4"), dmg.formula)
        self.assertNotIn("d10", dmg.formula)
        self.assertEqual(dmg.damage_type, "contondant")
        normal = eng.weapon_action_damage_spec(slot, self._row(eng, slot, "laceration"))
        self.assertIn("d10", normal.formula)              # autre action : dégâts de l'arme (polyvalente, 2 mains)

    def test_actions_a_de_supplementaire(self):
        eng = make()
        slot = eng.ch.armes_cac[0] = {"nom": "Masse d'armes", "bonus": 0}
        rows = {r.get("cle") for r in eng.weapon_actions(slot)}
        for key, die in (("tenacite", "1d4"), ("arret_coeur", "1d6")):
            if key in rows:
                self.assertIn(die, eng.weapon_action_damage_spec(slot, self._row(eng, slot, key)).formula, key)

    def test_entree_valide_degats_et_soins(self):
        src = (ROOT / "ui" / "hp_dialogs.py").read_text(encoding="utf-8")
        self.assertEqual(src.count("setDefault(True)"), 2)
        self.assertEqual(src.count("cancel.setAutoDefault(False)"), 2)

    def test_parchemin_d_invisibilite_pose_l_etat(self):
        eng = make()
        name = eng.create_spell_scroll("Invisibilité")
        win = window(eng)
        idx = next(i for i, it in enumerate(eng.ch.equipement) if it["nom"] == name)
        import ui.magic_tab as MT
        old = MT.ask_choice
        MT.ask_choice = lambda *a, **k: "Sur soi"
        try:
            win.combat_tab._use_quick({"nom": name, "source": "equipement", "index": idx, "genre": "parchemin",
                                       "type": "Action", "qte": 1}, "")
        finally:
            MT.ask_choice = old
        self.assertIn("invisibilite_sort", eng.ch.effets_actifs)
        self.assertEqual(eng.ch.concentration, "Invisibilité")
        self.assertFalse(any(it["nom"] == name for it in eng.ch.equipement))     # parchemin consommé
        self.assertEqual(eng.ch.emplacements_utilises, [0] * len(eng.ch.emplacements_utilises))

    def test_parchemin_annule_rendu(self):
        eng = make()
        name = eng.create_spell_scroll("Invisibilité")
        win = window(eng)
        idx = next(i for i, it in enumerate(eng.ch.equipement) if it["nom"] == name)
        import ui.magic_tab as MT
        old = MT.ask_choice
        MT.ask_choice = lambda *a, **k: ""                # cible annulée
        try:
            win.combat_tab._use_quick({"nom": name, "source": "equipement", "index": idx, "genre": "parchemin",
                                       "type": "Action", "qte": 1}, "")
        finally:
            MT.ask_choice = old
        self.assertTrue(any(it["nom"] == name for it in eng.ch.equipement))      # pas consommé
        self.assertNotIn("invisibilite_sort", eng.ch.effets_actifs)

    def test_potions_posent_leur_etat(self):
        for potion, key in (("Potion d'invisibilité", "invisibilite_sort"), ("Potion de vol", "vol"),
                            ("Potion de vitesse", "potion_vitesse"), ("Potion d'agrandissement", "agrandissement")):
            eng = make()
            eng.add_magic_item(potion)
            eng.use_consumable("objet", len(eng.ch.objets_magiques) - 1)
            self.assertIn(key, eng.ch.effets_actifs, potion)


if __name__ == "__main__":
    unittest.main()
