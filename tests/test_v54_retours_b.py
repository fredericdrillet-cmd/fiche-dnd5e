"""v54 — retours de test (série b) : désavantage ajouté après coup (deux d20), arc jamais « ramassé », Tir mobile
(action, 1 / repos court), entités HTML dans les textes, potion de résistance (type choisi à l'ajout), parchemin de
sort du catalogue, compétence du multiclassage (Rôdeur), jets d'une créature sans les bonus du héros, mort,
« Début de mon tour » hors combat, icônes de vêtements, passifs côte à côte, tuiles jusqu'au bord, d20 survolé."""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))

from core import dice as D  # noqa: E402
from core.data_loader import Database  # noqa: E402
from core.engine import Engine  # noqa: E402

DB = Database(ROOT / "data")


def make(classes=None, mode="2014"):
    eng = Engine(DB, Engine.new_character(DB))
    eng.ch.edition_mode = mode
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


class RulesTests(unittest.TestCase):
    def test_desavantage_ajoute_apres_coup_deux_d20(self):
        spec = D.spec_from_detail("Arc court", "attaque", [("Mod", "+3")])
        spec.desavantage.append("Cible au contact")
        self.assertEqual(D.sync_mode(spec).mode, "désavantage")
        spec.avantage.append("Cible à terre")
        self.assertEqual(D.sync_mode(spec).mode, "")             # ils s'annulent

    def test_arme_a_distance_jamais_lancee(self):
        eng = make()
        for name in ("Arc court", "Arbalète légère", "Arc long"):
            self.assertFalse(eng.throwable({"nom": name}), name)
        self.assertTrue(eng.throwable({"nom": "Javeline"}))

    def test_tir_mobile_coute_une_action(self):
        from core.weapon_actions import ACTIONS
        row = ACTIONS["tir_mobile"]
        self.assertEqual(row["action"], "Action")
        self.assertEqual(row["recharge"], "Repos court")

    def test_potion_de_resistance_type_choisi_a_l_ajout(self):
        eng = make()
        eng.add_magic_item("Potion de résistance")
        entry = eng.ch.objets_magiques[-1]
        entry["resistance_choisie"] = "nécrotique"
        self.assertEqual(eng.item_passive_mech(entry, eng.entry_item(entry)), {})   # pas de résistance permanente
        import qt_stub
        qt_stub.install()
        import ui.game_widgets as GW
        asked = []
        GW_dialogs = sys.modules["ui.dialogs"]
        old = GW_dialogs.ask_choice
        GW_dialogs.ask_choice = lambda *a, **k: asked.append(a) or ""
        try:
            win = window(eng)
            msg = GW.use_consumable(win, "objet", len(eng.ch.objets_magiques) - 1)
        finally:
            GW_dialogs.ask_choice = old
        self.assertFalse(asked)                                   # le type n'est plus redemandé
        self.assertIn("nécrotiques", msg)

    def test_multiclasse_rodeur_competence_en_plus(self):
        eng = make([{"nom": "Roublard", "niveau": 3, "pv_jets": []}, {"nom": "Rôdeur", "niveau": 1, "pv_jets": []}])
        st = eng.class_skill_status()
        picks = list(st["options"][:st["nombre"]])
        extra = next(o for o in eng.multiclass_skill_picks()[0][2] if o not in picks
                     and o not in eng.ch.competences_historique)
        for sk in picks + [extra]:
            eng.ch.competences.setdefault(sk, {})["maitrise"] = True
        self.assertFalse([w for w in eng.warnings() if w.startswith("Compétences de classe")])
        self.assertEqual(eng.skill_choice_errors(), [])

    def test_paladin_et_rodeur_2024_sorts_des_le_niveau_1(self):
        for classes in ([{"nom": "Paladin", "niveau": 1, "pv_jets": []}],
                        [{"nom": "Barbare", "niveau": 3, "pv_jets": []}, {"nom": "Rôdeur", "niveau": 1, "pv_jets": []}]):
            eng = make(classes, "2024")
            cls = classes[-1]["nom"]
            self.assertEqual(eng.caster(cls)["niveau_max"], 1, cls)
            sim = eng.simulate_level_up("Barbare") if cls == "Rôdeur" else eng.simulate_level_up(cls)
            self.assertTrue(eng.level_spell_options(sim, cls), cls)        # sorts proposés dans l'assistant
        self.assertIsNone(make([{"nom": "Paladin", "niveau": 1, "pv_jets": []}]).caster("Paladin"))   # 2014

    def test_sort_de_domaine_d_une_autre_classe_autorise(self):
        eng = make([{"nom": "Paladin", "niveau": 3, "sous_classe": "Serment de dévotion", "pv_jets": []},
                    {"nom": "Clerc", "niveau": 1, "sous_classe": "Domaine de la Vie", "pv_jets": []}])
        dom = eng.domain_spells(eng.ch.classes[1])
        self.assertTrue(dom)
        eng.ch.sorts.setdefault("Paladin", []).append({"nom": dom[0], "prepare": True})
        self.assertFalse([d for d in eng.spell_duplicates() if d[0] == "Paladin"])

    def test_jet_de_creature_sans_les_bonus_du_heros(self):
        eng = make()
        inst = eng.menagerie_add("loup")
        self.assertIsNotNone(inst)
        self.assertTrue(eng.entity_check_spec(inst, "Force", True).entity)
        self.assertTrue(eng.entity_skill_spec(inst, "Perception").entity)
        self.assertFalse(eng.death_save_spec().entity)

    def test_mort_instantanee_et_trois_echecs(self):
        eng = make()
        eng.ch.pv_actuels = 5
        eng.take_damage(5 + eng.hp_max() * 2)
        self.assertTrue(eng.is_dead())
        eng = make()
        eng.ch.pv_actuels = 0
        for _ in range(3):
            eng.apply_death_save(5)
        self.assertTrue(eng.is_dead())


class InterfaceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import qt_stub
        qt_stub.install()

    def test_entites_html_dans_les_libelles(self):
        from ui.common import ENTITY_RE
        self.assertTrue(ENTITY_RE.search("Action d&#x27;arme"))
        self.assertFalse(ENTITY_RE.search("Action d'arme"))

    def test_parchemin_du_catalogue_demande_le_sort(self):
        import ui.magic_items_panel as MP
        self.assertEqual(MP.scroll_level("Parchemin de sort (niveau 3)"), 3)
        self.assertEqual(MP.scroll_level("Parchemin de sort (sort mineur)"), 0)
        self.assertIsNone(MP.scroll_level("Parchemin de protection"))
        eng = make()
        win = window(eng)
        import ui.dialogs as DL
        old = DL.ask_choice
        DL.ask_choice = lambda win, title, msg, options: "Boule de feu" if "Boule de feu" in options else options[0]
        try:
            name = MP.add_catalog_item(win, eng, DB.magic_items["Parchemin de sort (niveau 3)"])
        finally:
            DL.ask_choice = old
        self.assertIn("Boule de feu", name)
        self.assertTrue(any("Boule de feu" in it["nom"] for it in eng.ch.equipement))

    def test_pop_up_de_mort(self):
        eng = make()
        win = window(eng)
        import ui.main_window as mw
        shown = []
        old = mw.ask_yes_no
        mw.ask_yes_no = lambda *a, **k: shown.append(a[1]) or True
        try:
            win.changed()                                    # vivant : rien
            eng.ch.pv_actuels, eng.ch.mort_echecs = 0, 3
            win.changed()
            win.changed()                                    # une seule fois
        finally:
            mw.ask_yes_no = old
        self.assertEqual(shown, ["Personnage mort"])

    def test_debut_de_tour_hors_combat_lance_l_initiative(self):
        eng = make()
        win = window(eng)
        import ui.dice_dialog as DD
        rolled = []
        old = DD.roll_initiative
        DD.roll_initiative = lambda w: rolled.append(1) or None   # annulé : pas de tour
        try:
            win.combat_tab._on_new_round()
        finally:
            DD.roll_initiative = old
        self.assertEqual(rolled, [1])

    def test_icones_de_vetements(self):
        from core.clothing_rp import CLOTHING_RP
        from ui.inventory_grid import item_icon_name
        for name, *_ in CLOTHING_RP:
            self.assertEqual(item_icon_name(name), "objet_vetements", name)
        self.assertEqual(item_icon_name("Arc court"), "arme_arc")
        from core.art_objets import OBJECTS
        self.assertIn("objet_vetements", OBJECTS)

    def test_passifs_cote_a_cote(self):
        eng = make()
        win = window(eng)
        tab = win.combat_tab
        tab.refresh()
        self.assertEqual(tab.passive_inv.text(), str(eng.passive_skill("Investigation")))
        self.assertEqual(tab.passive_ins.text(), str(eng.passive_skill("Perspicacité")))
        self.assertEqual(tab.stat_labels["perc"].text(), str(eng.passive_perception()))

    def test_tuiles_jusqu_au_bord_en_1920(self):
        win = window(make())
        tab = win.combat_tab
        tab.width = lambda: 1898
        self.assertGreaterEqual(tab._turn_cols(80), 16)
        tab.width = lambda: 1344
        self.assertLessEqual(tab._turn_cols(80), 10)

    def test_d20_survole(self):
        from ui import skills_tab
        self.assertTrue(hasattr(skills_tab, "hover_d20_column"))
        src = (ROOT / "ui" / "skills_tab.py").read_text(encoding="utf-8")
        self.assertIn("self.tools_table.setCursor(Qt.CursorShape.PointingHandCursor)", src)


if __name__ == "__main__":
    unittest.main()
