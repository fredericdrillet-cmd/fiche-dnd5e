"""v54 — audit des objets (catalogue complet, objets sur mesure) et de l'économie d'action hors combat :
bonus +N lus dans le nom (« Reszur (dague +1) »), manuels et traités (+2), Anneau de feuille morte / Jeton plume,
Armure d'adamantium, Perceur, Lame sanguinaire, Anneau de renvoi des sorts ; limites « une fois par tour » libres
hors combat."""
from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from core.character import Character  # noqa: E402
from core.data_loader import Database  # noqa: E402
from core.engine import Engine  # noqa: E402

DB = Database(ROOT / "data")


def make(cls="Guerrier", lvl=5, ed=2014):
    ch = Engine.new_character(DB)
    ch.edition_mode = str(ed)
    ch.classes = [{"nom": cls, "niveau": lvl, "sous_classe": "", "pv_jets": [], "edition": ed}]
    eng = Engine(DB, ch)
    eng.apply_default_saves()
    eng.normalize()
    eng.ch.armes_cac = [{"nom": "", "bonus": 0} for _ in range(4)]
    return eng


def gear(eng, name, base=""):
    base = base or eng.magic_base_options(name)[0]
    eng.add_magic_gear(name, base)
    i = len(eng.ch.objets_magiques) - 1
    if eng.magic_item(name).get("lien"):
        eng.ch.objets_magiques[i]["harmonise"] = True
    eng.equip_magic_gear(i)
    return next((s for s in eng.ch.armes_cac + eng.ch.armes_distance if s.get("nom") == base), None)


def wear(eng, name):
    eng.add_magic_item(name)
    i = len(eng.ch.objets_magiques) - 1
    if eng.magic_item(name)["lien"]:
        eng.set_attuned(i, True)
    else:
        eng.ch.objets_magiques[i]["equipe"] = True


class CatalogueTests(unittest.TestCase):
    def test_bonus_lu_dans_le_nom(self):
        for name, tier in (("Reszur (dague +1)", 1), ("Bouclier +1 à pignon", 1),
                           ("Épée longue +1 (poignée en main squelettique)", 1)):
            self.assertEqual(make().magic_gear_tier(DB.magic_items[name]), tier, name)
        self.assertEqual(make().magic_gear_tier(DB.magic_items["Arme +3"]), 3)

    def test_arme_nommee_plus_1_au_toucher(self):
        ref = make()
        ref.equip_slot("main_principale", {"nom": "Dague", "kind": "objet"})
        r = next(s for s in ref.ch.armes_cac if s.get("nom") == "Dague")
        eng = make()
        s = gear(eng, "Reszur (dague +1)", "Dague")
        self.assertEqual(eng.weapon_stats(s)["attaque"], ref.weapon_stats(r)["attaque"] + 1)

    def test_manuels_et_traites(self):
        for name, ab in (("Manuel d'exercices physiques", "Force"), ("Manuel de vitalité", "Constitution"),
                         ("Manuel de vivacité", "Dextérité"), ("Traité d'autorité et d'influence", "Charisme"),
                         ("Traité de compréhension", "Sagesse"), ("Traité de perspicacité", "Intelligence")):
            eng = make()
            before = eng.score(ab)
            eng.add_magic_item(name)
            eng.use_consumable("objet", len(eng.ch.objets_magiques) - 1)
            self.assertEqual(eng.score(ab), before + 2, name)
        eng = make()
        eng.ch.scores_achat["Force"] = 20
        eng.add_magic_item("Manuel d'exercices physiques")
        eng.use_consumable("objet", len(eng.ch.objets_magiques) - 1)
        self.assertGreaterEqual(eng.score("Force"), 22)            # maximum relevé de 2

    def test_feuille_morte(self):
        eng = make()
        self.assertEqual(eng.feather_fall_item(), "")
        wear(eng, "Anneau de feuille morte")
        self.assertEqual(eng.feather_fall_item(), "Anneau de feuille morte")
        eng = make()
        eng.add_magic_item("Jeton plume")                         # transporté suffit
        self.assertEqual(eng.feather_fall_item(), "Jeton plume")

    def test_armure_d_adamantium(self):
        eng = make()
        gear(eng, "Armure d'adamantium")
        self.assertEqual(eng.crit_immunity_item(), "Armure d'adamantium")

    def test_perceur_des_de_vie_au_maximum(self):
        eng = make()
        gear(eng, "Perceur")
        eng.ch.pv_actuels = 1
        res = eng.spend_hit_die(eng.hit_dice_pool()[0]["de"], roll=1)
        self.assertEqual(res["jet"], 10)                         # d10 du guerrier au maximum

    def test_lame_sanguinaire_mod_con_min_1(self):
        eng = make()
        s = gear(eng, "Lame sanguinaire")
        labels = dict(eng.weapon_damage_spec(s).flat_labels)
        self.assertEqual(labels.get("Lame sanguinaire (Con)"), max(1, eng.mod("Constitution")))

    def test_renvoi_des_sorts_avantage_au_jet(self):
        from core.situational import parse_situational
        opts = parse_situational(DB.magic_items["Anneau de renvoi des sorts"]["description"], "Anneau")
        self.assertEqual([o["cible"] for o in opts], ["sauvegarde"])
        self.assertIn("sorts", opts[0]["condition"])
        self.assertEqual(opts[0]["condition"].count("("), opts[0]["condition"].count(")"))

    def test_aucun_objet_ne_plante(self):
        for name in list(DB.magic_items)[::7]:                   # échantillon (le balayage complet est un audit)
            eng = make()
            if eng.magic_gear_kind(name):
                gear(eng, name)
            else:
                eng.add_magic_item(name)
            with eng.batch():
                eng.armor_class(), eng.save_rows(), eng.skill_rows(), eng.turn_actions()
            eng.item_automation(name)


class SurMesureTests(unittest.TestCase):
    def test_arme_armure_bouclier(self):
        ref = make()
        ref.equip_slot("main_principale", {"nom": "Épée longue", "kind": "objet"})
        r = next(s for s in ref.ch.armes_cac if s.get("nom") == "Épée longue")
        eng = make()
        eng.add_custom_magic_item("Lame du test", "Arme", "rare", True, "", 1.5, 0, "Épée longue", 2,
                                  [{"des": "1d6", "type": "feu", "condition": "toujours"}])
        i = len(eng.ch.objets_magiques) - 1
        self.assertTrue(eng.set_attuned(i, True))
        s = next(x for x in eng.ch.armes_cac if x.get("nom") == "Épée longue")
        self.assertEqual(eng.weapon_stats(s)["attaque"], ref.weapon_stats(r)["attaque"] + 2)
        self.assertIn("1d6", eng.weapon_damage_spec(s).formula)
        eng.set_attuned(i, False)                                 # déharmonisée : rangée, plus de bonus
        self.assertFalse(any(x.get("nom") == "Épée longue" for x in eng.ch.armes_cac))
        for base, bonus in (("Cotte de mailles", 1), ("Bouclier", 2)):
            ref = make()
            ref.equip_slot("armure" if base != "Bouclier" else "main_secondaire", {"nom": base, "kind": "objet"})
            eng = make()
            eng.add_custom_magic_item("Test " + base, "Armure", "rare", False, "", 0, 0, base, bonus)
            eng.equip_magic_gear(len(eng.ch.objets_magiques) - 1)
            self.assertEqual(eng.armor_class()[0], ref.armor_class()[0] + bonus, base)

    def test_objet_merveilleux_complet_et_rechargement(self):
        eng = make("Magicien")
        ca0 = eng.armor_class()[0]
        js0 = {r["carac"]: r["bonus"] for r in eng.save_rows()}
        name = eng.add_custom_magic_item("Broche du test", "Objet merveilleux", "rare", True, "", 0.1, 1, "", 0, None,
                                         ["feu"], ["poison"], ["charme"], 1, "Projectile magique", 3,
                                         ["comp:Discrétion", "js:Sagesse"], ["comp:Persuasion"])
        self.assertTrue(eng.set_attuned(len(eng.ch.objets_magiques) - 1, True))
        self.assertEqual(eng.armor_class()[0], ca0 + 1)
        self.assertTrue(all(r["bonus"] == js0[r["carac"]] + 1 for r in eng.save_rows()))
        self.assertEqual(eng.damage_after_defenses(10, "feu")[0], 5)
        self.assertEqual(eng.damage_after_defenses(10, "poison")[0], 0)
        self.assertTrue(eng.check_mods("Dextérité", "Discrétion")["avantage"])
        self.assertTrue(eng.check_mods("Charisme", "Persuasion")["desavantage"])
        self.assertTrue(eng.save_mods("Sagesse")["avantage"])
        tile = next(t for t in eng.turn_actions() if "Projectile magique" in t.get("nom", ""))
        self.assertEqual([eng.use_turn_action(tile["id"]).get("ok") for _ in range(4)], [True, True, True, False])
        again = Engine(DB, Character.from_dict(json.loads(json.dumps(eng.ch.to_dict()))))
        again.normalize()
        self.assertIn(name, again.ch.objets_perso)
        self.assertEqual(again.armor_class()[0], eng.armor_class()[0])


class HorsCombatParTourTests(unittest.TestCase):
    def test_une_fois_par_tour_libre_hors_combat(self):
        eng = make("Paladin", 10, 2024)
        for _ in range(2):
            self.assertTrue(eng.use_turn_action("classe:chatiment").get("ok"))
            tile = next(t for t in eng.turn_actions() if t["id"] == "classe:chatiment")
            self.assertNotIn("ce tour", tile.get("raison", ""))
        eng.start_combat()
        eng.use_turn_action("classe:chatiment")
        tile = next(t for t in eng.turn_actions() if t["id"] == "classe:chatiment")
        self.assertFalse(tile["disponible"])
        self.assertIn("une fois par tour", tile["raison"])


if __name__ == "__main__":
    unittest.main()
