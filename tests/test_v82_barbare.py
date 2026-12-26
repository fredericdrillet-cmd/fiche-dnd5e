"""v82 : audit des quinze sous-classes du Barbare jusqu'au niveau 20 (règles 2014)."""
import unittest

from tests.test_v58_sous_classes import DB, hero  # noqa: F401


def barb(sub, level=20, rage=True, **k):
    k = dict({"Force": 18, "Constitution": 16, "Dextérité": 14, "Sagesse": 12}, **k)
    e = hero("Barbare", level, sub, **k)
    e.ch.edition = 2014
    e.ch.pv_actuels = e.hp_max()
    e.ch.armes_cac = [{"nom": "Hache d’armes"}]
    e.ensure_combat_started()
    if rage:
        assert e.use_class_action("rage")["ok"]
    return e


def act(e, aid):
    return next((a for a in e.class_actions() if a["id"] == aid), None)


def end_rage(e):
    return e.use_class_action("rage")["message"]


class TotemTests(unittest.TestCase):
    def test_bear(self):
        e = barb("Voie totémique - Ours", 6, rage=False)
        self.assertEqual(e.carry_capacity(), 2 * barb("Voie totémique - Ours", 5, rage=False).carry_capacity())
        types = lambda: {t.rstrip("s") for t, _ in e.defenses()["resistances"]}
        self.assertNotIn("feu", types())
        e.use_class_action("rage")
        self.assertTrue({"feu", "force", "radiant", "nécrotique", "poison", "contondant"} <= types())
        self.assertNotIn("psychique", types())
        hp = e.ch.pv_actuels
        e.take_damage(20, "nécrotiques")
        self.assertEqual(hp - e.ch.pv_actuels, 10)

    def test_rituals(self):
        for lvl, names in ((3, {"Sens animal", "Communication avec les animaux"}),
                           (10, {"Sens animal", "Communication avec les animaux", "Communion avec la nature"})):
            got = [g for g in barb("Voie totémique - Loup", lvl, rage=False).granted_spells()]
            self.assertEqual({g["nom"] for g in got}, names)
            self.assertTrue(all(g["rituel_seul"] for g in got))
        self.assertEqual(barb("Voie du Berserker", 10).granted_spells(), [])

    def test_one_dash_tile(self):
        e = barb("Voie totémique - Aigle", 3)
        self.assertEqual([a["id"] for a in e.class_actions() if a.get("effet") == "foncer"], ["cap:totem_aigle_foncer"])


class RageEndTests(unittest.TestCase):
    def test_frenzy_exhausts(self):
        e = barb("Voie du Berserker", 3)
        e.use_class_action("cap:frenesie")
        self.assertIn("frenesie", e.ch.effets_actifs)
        self.assertIn("puisement", end_rage(e))
        self.assertEqual(e.exhaustion_level(), 1)
        e.start_turn()
        e.use_class_action("rage")
        self.assertIn("rage", e.ch.effets_actifs)
        end_rage(e)                                       # sans attaque de frénésie : rien
        self.assertEqual(e.exhaustion_level(), 1)

    def test_frenzy_once_at_combat_end(self):
        e = barb("Voie du Berserker", 3)
        e.use_class_action("cap:frenesie")
        lines = e.end_combat()
        self.assertEqual(e.exhaustion_level(), 1)
        self.assertTrue(any("puisement" in x for x in lines), lines)

    def test_persistent_rage_reminder(self):
        for lvl, shown in ((14, True), (15, False)):
            tips = barb("Voie du Berserker", lvl).start_turn()["rappels"]
            self.assertEqual(any(t.startswith("Rage :") for t in tips), shown)

    def test_fanatic_once_per_rage(self):
        e = barb("Voie du Zélote", 6)
        self.assertTrue(e.use_class_action("cap:obstination_fanatique")["ok"])
        e.start_turn()
        self.assertFalse(act(e, "cap:obstination_fanatique")["disponible"])
        end_rage(e)
        e.use_class_action("rage")
        self.assertTrue(act(e, "cap:obstination_fanatique")["disponible"])


class FrostTests(unittest.TestCase):
    def test_armor_and_retort(self):
        e = barb("Voie du Colosse des Glaces", 5)
        self.assertEqual(e.ch.pv_temporaires, 5)
        self.assertIn(("Riposte de givre", "1d4", "froid"), e.melee_retaliation())
        e.take_damage(20, "psychiques")
        self.assertEqual(e.melee_retaliation(), [])
        e.end_combat()
        e.ensure_combat_started()
        e.use_class_action("rage")
        end_rage(e)
        self.assertEqual(e.ch.pv_temporaires, 0)          # l'armure fond avec la rage

    def test_other_temp_hp_stay(self):
        e = barb("Voie du Colosse des Glaces", 5)
        e.apply_temp_hp(12)
        self.assertEqual(e.melee_retaliation(), [])
        end_rage(e)
        self.assertEqual(e.ch.pv_temporaires, 12)


class BattleragerTests(unittest.TestCase):
    def test_spiked_armor(self):
        e = barb("Voie du Fou de guerre", 14)
        self.assertFalse(act(e, "cap:pointes_armure")["disponible"])
        self.assertEqual(e.melee_retaliation(), [])
        e.ch.armure = {"nom": "Armure à pointes"}
        self.assertEqual(e.armor_class()[0], 16)
        self.assertTrue(act(e, "cap:pointes_armure")["disponible"])
        self.assertEqual(e.melee_retaliation()[0][1], "3")

    def test_reckless_abandon(self):
        e = barb("Voie du Fou de guerre", 6)
        self.assertIn("Abandon imprudent", e.use_class_action("attaque_temeraire")["message"])
        self.assertEqual(e.ch.pv_temporaires, 3)
        end_rage(e)
        self.assertEqual(e.ch.pv_temporaires, 0)


class BeastTests(unittest.TestCase):
    def test_one_form_per_rage(self):
        e = barb("Voie de la Bête", 5)
        self.assertTrue(e.use_turn_action("classe:cap:griffes_bete")["ok"])
        self.assertFalse(act(e, "cap:morsure_bete")["disponible"])
        self.assertEqual(e.attacks_per_action(), 3)       # deux attaques, et une griffe en plus
        self.assertTrue(e.use_turn_action("classe:cap:griffes_bete")["ok"])
        self.assertTrue(e.use_turn_action("classe:cap:griffes_bete")["ok"])
        self.assertFalse(e.use_turn_action("classe:cap:griffes_bete")["ok"])
        end_rage(e)
        e.start_turn()
        e.use_class_action("rage")
        self.assertTrue(act(e, "cap:morsure_bete")["disponible"])

    def test_tail_parry(self):
        e = barb("Voie de la Bête", 3)
        opt = next(o for o in e.defense_options("attaque") if o["key"] == "cap:queue_parade")
        r = e.use_defense(opt)
        self.assertTrue(1 <= r["ca"] <= 8 and not r["moitie"])
        self.assertEqual(e.defense_options("attaque"), [])
        self.assertFalse(act(e, "cap:griffes_bete")["disponible"])

    def test_reckless_and_bite(self):
        e = barb("Voie de la Bête", 5)
        e.use_class_action("attaque_temeraire")
        r = e.use_class_action("cap:morsure_bete")
        self.assertIn("Attaque téméraire", r["attaque"].avantage)
        self.assertEqual(e.bite_heal(), 0)
        e.ch.pv_actuels = 5
        self.assertEqual(e.bite_heal(), e.prof)


class StormTests(unittest.TestCase):
    def test_free_aura_on_rage(self):
        e = barb("Voie des tempêtes - Désert", 3)
        t = "classe:cap:aura_desert"
        kind = lambda: next(x for x in e.turn_actions() if x["id"] == t)
        self.assertEqual(kind()["type"], "Gratuit")
        self.assertTrue(e.use_turn_action(t)["ok"])
        self.assertFalse(kind()["disponible"])            # une activation par tour
        e.start_turn()
        self.assertEqual((kind()["type"], kind()["disponible"]), ("Action bonus", True))


class GiantTests(unittest.TestCase):
    def test_cleaver_and_throw(self):
        e = barb("Voie du Géant", 6)
        slot = e.ch.armes_cac[0]
        self.assertEqual(e.rage_giant(), 15)
        self.assertFalse(e.throwable(slot))
        e.tile_choice = "Froid"
        self.assertTrue(e.use_turn_action("classe:cap:fendoir_elementaire")["ok"])
        d = e.weapon_damage_spec(slot)
        self.assertEqual(d.damage_type, "froid")
        self.assertIn("1d6", d.formula)
        self.assertEqual(e.slot_ranges(slot), (6.0, 18.0))
        self.assertIn("revient", e.throw_weapon(slot))
        end_rage(e)
        self.assertFalse(e.throwable(slot))
        self.assertNotIn("fendoir_elementaire", e.ch.effets_actifs)
        self.assertEqual(e.rage_giant(), 0)
        self.assertEqual(barb("Voie du Géant", 14).rage_giant(), 30)

    def test_crushing_throw(self):
        for sub, lost in (("Voie du Géant", False), ("Voie du Berserker", True)):
            e = barb(sub, 3)
            e.ch.armes_cac = [{"nom": "Hachette"}]
            self.assertEqual(any(t[0].startswith("Rage") for t in e.thrown_damage_terms(e.ch.armes_cac[0])), lost)

    def test_cantrip_choice(self):
        e = barb("Voie du Géant", 3, rage=False)
        s = next(x for x in e.build_option_sets() if x["key"] == "geant_mineur")
        self.assertEqual(set(s["options"]), {"Druidisme", "Thaumaturgie"})
        e.ch.options_classe["geant_mineur"] = ["Druidisme"]
        self.assertEqual(e.granted_spells()[0]["nom"], "Druidisme")


class GuardianTests(unittest.TestCase):
    def test_spirit_shield_is_for_others(self):
        for lvl, dice in ((6, "2d6"), (10, "3d6"), (14, "4d6")):
            e = barb("Voie du Gardien ancestral", lvl)
            self.assertNotIn("cap:bouclier_esprit", [o["key"] for o in e.defense_options("degats")])
            self.assertEqual(next(a for a in e.class_actions() if a["id"] == "cap:bouclier_esprit")["degats"], dice)

    def test_consult(self):
        e = barb("Voie du Gardien ancestral", 10, rage=False)
        self.assertEqual(act(e, "cap:consulter_esprits")["sorts_libres"], ["Augure", "Clairvoyance"])


if __name__ == "__main__":
    unittest.main()
