"""v58 — Chevalier runique, Armurier, attaque puissante (−5 / +10) et réactions défensives de sous-classe."""
import copy
import random
import unittest

from core.engine import Engine
from tests.test_v58_sous_classes import DB, acts, hero

RUNES6 = ["Rune du feu", "Rune du nuage", "Rune du givre", "Rune de la pierre", "Rune de la colline", "Rune de la tempête"]
GREAT = {"nom": "Épée à deux mains", "bonus": 0, "maitrise": None}


def rune_knight(level, *runes):
    e = hero("Guerrier", level, "Chevalier runique")
    e.ch.options_classe["runes"] = list(runes)
    e.normalize()
    return e


class RuneKnightTest(unittest.TestCase):
    def test_passives(self):
        e = rune_knight(15, *RUNES6[:4], "Rune de la tempête")
        adv = {r["nom"]: r["avantage"] for r in e.skill_rows() if r["avantage"]}
        self.assertEqual(set(adv), {"Escamotage", "Tromperie", "Dressage", "Intimidation", "Perspicacité", "Arcanes"})
        self.assertEqual(e.darkvision()["portee"], 36.0)
        self.assertTrue(e.tool_check_detail("Outils de forgeron")["expertise"])
        hill = rune_knight(7, "Rune de la colline")
        self.assertIn(("poison", "Rune de la colline"), hill.defenses()["resistances"])
        self.assertTrue(hill.situational_options(hill.save_spec("Constitution")))
        self.assertFalse(rune_knight(7).tool_check_detail("Outils de forgeron")["expertise"])

    def test_active_effects(self):
        e = rune_knight(7, "Rune du givre", "Rune de la colline")
        before = {r["carac"]: r["total"] for r in e.save_rows()} if "total" in e.save_rows()[0] else None
        self.assertTrue(e.use_class_action("rune:rune-du-givre")["ok"])
        self.assertIn(("Rune du givre", "+2"), [tuple(x) for x in e.save_mods("Constitution")["detail"]] or
                      e.check_mods("Force")["detail"])
        self.assertEqual((e.save_mods("Force")["bonus"], e.check_mods("Constitution")["bonus"],
                          e.save_mods("Sagesse")["bonus"]), (2, 2, 0), before)
        e.use_class_action("rune:rune-de-la-colline")
        self.assertIn("tranchants", [t for t, _ in e.defenses()["resistances"]])

    def test_giant_might_and_fire(self):
        for level, die in ((3, "1d6"), (10, "1d8"), (18, "1d10")):
            e = rune_knight(level, "Rune du feu")
            self.assertNotIn("puissance_geants", [o["key"] for o in e.on_hit_options(GREAT)])
            self.assertTrue(e.use_class_action("puissance_geants")["ok"])
            opt = {o["key"]: o for o in e.on_hit_options(GREAT)}
            self.assertEqual(opt["puissance_geants"]["dice"], die)
            self.assertTrue(next(r for r in e.save_rows() if r["carac"] == "Force")["avantage"])
            out = e.apply_on_hit(list(opt.values()), ["rune:rune-du-feu"])
            self.assertEqual(out, [("Rune du feu", "2d6")])
            self.assertEqual(e.last_on_hit_saves[0]["carac"], "Force")
            self.assertEqual(e.resource_used("rune:rune-du-feu"), 1)

    def test_replace_a_rune_each_level(self):
        e = rune_knight(4, "Rune du feu", "Rune du nuage")
        sim = Engine(DB, copy.deepcopy(e.ch))
        sim.ch.classes[0]["niveau"] = 5
        sim.normalize()
        self.assertTrue(e.level_replace_option(sim, "runes", "Rune du feu", "Rune du givre"))
        self.assertEqual(sim.chosen_options("runes"), ["Rune du givre", "Rune du nuage"])


class DefenseTest(unittest.TestCase):
    def test_reactions(self):
        e = rune_knight(7, "Rune du nuage")
        opts = {o["key"]: o for o in e.defense_options("attaque")}
        self.assertTrue(e.use_defense(opts["bouclier_runique"])["relance"])
        self.assertEqual(e.defense_options("attaque"), [])                      # une réaction par round
        e = rune_knight(7, "Rune du nuage")
        self.assertTrue(e.use_defense({o["key"]: o for o in e.defense_options("attaque")}["rune:rune-du-nuage"])["rate"])
        psi = hero("Guerrier", 5, "Soldat psi")
        r = psi.use_defense(next(o for o in psi.defense_options("degats") if o["key"] == "psi_champ"), random.Random(1))
        self.assertGreater(r["reduction"], 0)
        cav = hero("Guerrier", 7, "Cavalier")
        r = cav.use_defense(next(o for o in cav.defense_options("attaque") if o["key"] == "cap:manoeuvre_protectrice"))
        self.assertTrue(1 <= r["ca"] <= 8 and r["moitie"])
        self.assertTrue(rune_knight(7).use_turn_action("classe:bouclier_runique")["ok"])   # aussi pour un allié


class ArmorerTest(unittest.TestCase):
    def test_field_needs_armor(self):
        e = hero("Artificier", 15, "Armurier")
        e.ch.armure["nom"] = "Harnois"
        e.set_armor_model("Gardien")
        self.assertIn("champ_defensif", acts(e))
        self.assertIn("5 fois par repos long", e.armor_model_text("Gardien").split("parachevée")[1])
        e.ch.armure["nom"] = "Aucune armure"
        self.assertNotIn("champ_defensif", acts(Engine(DB, e.ch)))


class PowerAttackTest(unittest.TestCase):
    def test_needs_proficiency(self):
        e = hero("Magicien", 4, "")
        e.ch.ameliorations[e.asi_slots()[0]["id"]] = {"mode": "don", "don": "Tireur d'élite"}
        e.ch.attaque_puissante = True
        e = Engine(DB, e.ch)
        self.assertFalse(e.weapon_stats({"nom": "Arc long", "bonus": 0, "maitrise": None})["puissance"])
        self.assertTrue(e.weapon_stats({"nom": "Arbalète légère", "bonus": 0, "maitrise": None})["puissance"])
