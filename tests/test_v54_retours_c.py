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
        slot = eng.ch.armes_cac[0] = {"nom": "Masse d’armes", "bonus": 0}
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



class ConsommablesAutomatisesTests(unittest.TestCase):
    """Les sept consommables autrefois « narratifs » ont un effet calculé."""

    def drink(self, eng, potion, choice=""):
        eng.add_magic_item(potion)
        return eng.use_consumable("objet", len(eng.ch.objets_magiques) - 1, choice=choice)

    def test_plus_aucun_narratif(self):
        from core import mechanics as M
        for name in ("Huile éthérée", "Huile d'affûtage", "Élixir de jouvence", "Potion de forme aqueuse",
                     "Potion de majesté des dragons", "Potion de puissance maximale", "Potion de possibilités"):
            self.assertNotEqual(M.potion_action(name)[0], "narratif", name)
            self.assertIn(name, DB.magic_items, name)

    def test_forme_aqueuse_avantage_js_et_resistance(self):
        eng = make()
        self.drink(eng, "Potion de forme aqueuse")
        self.assertIn("potion_forme_aqueuse", eng.ch.effets_actifs)
        self.assertTrue(eng.save_mods("Constitution")["avantage"])
        self.assertFalse(eng.save_mods("Sagesse")["avantage"])

    def test_huile_etheree(self):
        eng = make()
        self.drink(eng, "Huile éthérée")
        self.assertIn("huile_etheree", eng.ch.effets_actifs)

    def test_huile_d_affutage_plus_3_sur_l_arme_enduite(self):
        eng = make()
        eng.ch.armes_cac[0] = {"nom": "Épée longue", "bonus": 0}
        eng.ch.armes_cac[1] = {"nom": "Masse d’armes", "bonus": 0}
        before = eng.weapon_stats(eng.ch.armes_cac[0])["attaque"]
        mace = eng.weapon_stats(eng.ch.armes_cac[1])["attaque"]
        self.assertEqual(eng.sharpenable_weapons(), ["Épée longue"])     # masse : contondante
        self.drink(eng, "Huile d'affûtage")
        self.assertEqual(eng.weapon_stats(eng.ch.armes_cac[0])["attaque"], before + 3)
        self.assertEqual(eng.weapon_stats(eng.ch.armes_cac[1])["attaque"], mace)
        self.assertIn("Huile d'affûtage", str(eng.weapon_damage_spec(eng.ch.armes_cac[0]).flat_labels))

    def test_huile_d_affutage_sans_arme_conservee(self):
        eng = make()
        eng.ch.armes_cac = [{"nom": "", "bonus": 0} for _ in range(4)]
        eng.ch.armes_distance = [{"nom": "", "bonus": 0} for _ in range(4)]
        eng.add_magic_item("Huile d'affûtage")
        n = len(eng.ch.objets_magiques)
        msg = eng.use_consumable("objet", n - 1)
        self.assertIn("aucune arme", msg)
        self.assertEqual(len(eng.ch.objets_magiques), n)                 # pas consommée

    def test_majeste_des_dragons(self):
        eng = make()
        self.drink(eng, "Potion de majesté des dragons", "Rouge")
        self.assertIn("potion_majeste_dragons", eng.ch.effets_actifs)
        self.assertIn("immun_feu", eng.ch.effets_actifs)

    def test_majeste_des_dragons_profil_complet_du_dragon_rouge(self):
        eng = make()
        self.drink(eng, "Potion de majesté des dragons", "Rouge")
        self.assertEqual(eng.ch.forme_active, "Dragon rouge adulte")
        self.assertEqual(eng.ch.forme_pv, 256)
        self.assertEqual(eng.armor_class()[0], 19)
        self.assertEqual([eng.score(a) for a in ("Force", "Dextérité", "Constitution", "Intelligence", "Sagesse",
                                                 "Charisme")], [27, 10, 25, 16, 13, 21])
        saves = {r["carac"]: r["bonus"] for r in eng.save_rows()}
        self.assertEqual((saves["Dextérité"], saves["Constitution"], saves["Sagesse"], saves["Charisme"],
                          saves["Force"]), (6, 13, 7, 11, 8))
        skills = {r["nom"]: r["bonus"] for r in eng.skill_rows()}
        self.assertEqual((skills["Perception"], skills["Discrétion"]), (13, 6))
        attacks = {a["nom"]: a for a in eng.beast_attacks()}
        self.assertEqual({k: v["attaque"] for k, v in attacks.items()}, {"Morsure": 14, "Griffes": 14, "Queue": 14})
        self.assertEqual(attacks["Griffes"]["degats"], "2d6+8")
        eng.start_combat()
        bite = eng.use_turn_action("bete:0")
        self.assertEqual(bite["degats"].formula, "2d10+8+2d6")          # + 2d6 de feu
        self.assertIn(("2d6", "feu"), bite["degats"].parts)
        self.assertTrue(eng.use_turn_action("bete:1")["ok"])
        self.assertTrue(eng.use_turn_action("bete:1")["ok"])           # trois attaques par action
        self.assertIn("Majesté des dragons", eng.form_status()["libelle"])

    def test_majeste_des_dragons_fin_de_forme(self):
        eng = make()
        self.drink(eng, "Potion de majesté des dragons", "Rouge")
        eng.take_damage(260, "tranchant")                               # 0 PV : la forme prend fin
        self.assertEqual(eng.ch.forme_active, "")
        self.assertNotIn("potion_majeste_dragons", eng.ch.effets_actifs)
        self.assertNotIn("immun_feu", eng.ch.effets_actifs)
        eng = make()
        self.drink(eng, "Potion de majesté des dragons", "Bleu")
        eng.purge_after_rest(False)                                     # 1 heure : fin au repos court
        self.assertEqual(eng.ch.forme_active, "")

    def test_dix_dragons_adultes_du_srd(self):
        from core import dragons as DR, mechanics as M
        self.assertEqual(len(DR.DRAGONS), 10)
        for colour, name in DR.BY_COLOUR.items():
            d = DR.DRAGONS[name]
            self.assertEqual(d["immunites"], [M.DRAGON_KINDS[colour]], name)
            self.assertEqual(len(d["actions"]), 4, name)
            eng = make()
            self.drink(eng, "Potion de majesté des dragons", colour)
            self.assertEqual(len(eng.beast_attacks()), 3, name)

    def test_puissance_maximale_des_au_maximum_puis_consommee(self):
        from core import dice as D
        eng = make([{"nom": "Magicien", "niveau": 5, "sous_classe": "", "pv_jets": []}])
        self.drink(eng, "Potion de puissance maximale")
        res = eng.spell_resolution("Boule de feu", 3)
        self.assertEqual(eng.apply_max_damage(res), "Puissance maximale")
        self.assertEqual(D.roll_damage(res["degats"]).total, 48)       # 8d6 au maximum
        self.assertNotIn("potion_puissance_max", eng.ch.effets_actifs)
        self.assertEqual(eng.apply_max_damage(eng.spell_resolution("Boule de feu", 3)), "")
        eng.add_effect("potion_puissance_max")                          # niveau 5 : trop haut
        self.assertEqual(eng.apply_max_damage(eng.spell_resolution("Boule de feu", 5)), "")

    def test_fragments_de_possibilite(self):
        from core import dice as D
        eng = make()
        self.drink(eng, "Potion de possibilités")
        self.assertEqual(eng.possibility_left(), 2)
        self.assertNotIn("fragments_possibilite", eng.ch.effets_potions)   # 8 heures : survit au repos court
        self.assertTrue(any(o.get("fragment") for o in eng.defense_options("attaque")))
        self.assertTrue(eng.spend_possibility())
        self.assertTrue(eng.use_defense(next(o for o in eng.defense_options("attaque") if o.get("fragment")))
                        ["desavantage"])
        self.assertEqual(eng.possibility_left(), 0)
        self.assertNotIn("fragments_possibilite", eng.ch.effets_actifs)
        spec = D.RollSpec("Test", [], mode="", luck_dice=[3], luck_label="Fragment de possibilité")
        r = D.roll_d20(spec)
        self.assertEqual(r.natural, max(r.d20s))

    def test_elixir_de_jouvence(self):
        import random
        eng = make()
        msg = self.drink(eng, "Élixir de jouvence")
        self.assertIn("rajeunissement", msg)
        self.assertEqual(eng.ch.etat_classe["elixirs_jouvence"], 1)
        self.assertLessEqual(eng.ch.etat_classe["jouvence_ans"], -7)
        self.assertIn("Élixir de jouvence", eng.ch.notes)
        eng.add_magic_item("Élixir de jouvence")
        rng = random.Random()
        rng.randint = lambda a, b: a                       # 1 au d100 : la malchance de 10 % tombe
        msg = eng.use_consumable("objet", len(eng.ch.objets_magiques) - 1, rng=rng)
        self.assertIn("vieillissement", msg)

    def test_jouvence_n_efface_rien_des_notes(self):
        for old in ("Quête du dragon\n  PNJ : Bran  \n\n", "Une ligne sans retour", ""):
            eng = make()
            eng.ch.notes = old
            self.drink(eng, "Élixir de jouvence")
            self.assertTrue(eng.ch.notes.startswith(old), repr(eng.ch.notes))   # texte d'origine au caractère près
            self.assertIn("Élixir de jouvence", eng.ch.notes[len(old):])
            self.drink(eng, "Élixir de jouvence")
            self.assertTrue(eng.ch.notes.startswith(old))
            self.assertEqual(eng.ch.notes.count("Élixir de jouvence"), 2)

    def test_bouton_fragment_dans_la_fenetre_des_des(self):
        src = (ROOT / "ui" / "dice_dialog.py").read_text(encoding="utf-8")
        self.assertIn("possibility_left", src)
        self.assertIn("luck_label=dialog.fragment_name", src)   # v62 : ou Faveur de la fortune


if __name__ == "__main__":
    unittest.main()
