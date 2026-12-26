"""v84 : audit des quinze domaines divins jusqu'au niveau 20 (règles 2014)."""
import unittest

from core import dice as D
from tests.test_v58_sous_classes import DB, hero


def cleric(sub, level=20, fight=True, **k):
    e = hero("Clerc", level, "Domaine " + sub, **dict({"Sagesse": 18, "Force": 16, "Constitution": 14}, **k))
    e.ch.armes_cac = [{"nom": "Masse d’armes"}]
    if fight:
        e.ensure_combat_started()
    return e


def act(e, aid):
    return next((a for a in e.class_actions() if a["id"] == aid), None)


class DomaineTests(unittest.TestCase):
    def test_sorts_offerts(self):
        self.assertIn("Lumière", [g["nom"] for g in cleric("de la Lumière", 1).granted_spells()])
        self.assertNotIn("Lumière", [g["nom"] for g in cleric("de la Vie", 1).granted_spells()])
        e = cleric("de la Tombe", 1)
        t = next(t for t in e.turn_actions() if t["nom"] == "Stabilisation")
        self.assertEqual(t["type"], "Action bonus")

    def test_vie(self):
        e = cleric("de la Vie", 17)
        r = e.spell_resolution("Soins", 2)["soins"]
        self.assertTrue(r.maximise)
        self.assertEqual(D.roll_damage(r).total, 16 + 4 + 4)          # 2d8 au maximum, Sagesse, Disciple de la vie
        self.assertEqual(e.blessed_heal(DB.find_spell("Soins"), 3), 5)
        self.assertEqual(cleric("de la Vie", 5).blessed_heal(DB.find_spell("Soins"), 3), 0)
        self.assertFalse(cleric("de la Vie", 16).spell_resolution("Soins", 1)["soins"].maximise)

    def test_nature(self):
        e = cleric("de la Nature", 14)
        opts = [o for o in e.on_hit_options(e.ch.armes_cac[0]) if o["key"].startswith("frappe_divine")]
        self.assertEqual([o["type"] for o in opts], ["froid", "feu", "foudre"])
        self.assertEqual(e.apply_on_hit(opts, [o["key"] for o in opts]), [("Frappe divine (froid)", "2d8")])
        self.assertFalse([o for o in e.on_hit_options(e.ch.armes_cac[0]) if o["key"].startswith("frappe_divine")])
        got = [o for o in e.defense_options("degats") if o["key"] == "cap:attenuation_elements"]
        self.assertEqual(got[0]["effet"], "moitie")
        self.assertTrue(e.use_defense(got[0])["moitie"])
        self.assertTrue(e.ch.reaction_utilisee)
        self.assertIsNone(act(cleric("de la Nature", 5), "cap:attenuation_elements"))

    def test_tempete(self):
        e = cleric("de la Tempête", 6)
        self.assertEqual(e.lightning_push(), 3.0)
        self.assertEqual(cleric("de la Tempête", 5).lightning_push(), 0)
        r = e.use_class_action("cap:courroux_tempete", 0, "Tonnerre")
        self.assertEqual((r["degats"].damage_type, r["save"]["carac"]), ("tonnerre", "Dextérité"))
        e.ch.reaction_utilisee = ""
        self.assertEqual(e.use_class_action("cap:courroux_tempete")["degats"].damage_type, "foudre")

    def test_mort(self):
        e = cleric("de la Mort", 6)
        self.assertEqual((e.pierces("Flétrissement"), e.pierces_tile("conduit:toucher-de-la-mort")), ("nécrotique",) * 2)
        self.assertEqual(cleric("de la Mort", 5).pierces("Flétrissement"), "")
        glas, wither = DB.find_spell("Glas"), DB.find_spell("Flétrissement")
        self.assertTrue(e.reaper(glas))
        self.assertFalse(e.reaper(wither))
        self.assertTrue(cleric("de la Mort", 17).reaper(wither))
        self.assertFalse(cleric("de la Mort", 17).reaper(DB.find_spell("Soins")))

    def test_ordre(self):
        e = cleric("de l'Ordre", 17)
        o = [o for o in e.on_hit_options(e.ch.armes_cac[0]) if o["key"] == "frappe_divine"]
        e.apply_on_hit(o, ["frappe_divine"])
        self.assertEqual(e.last_on_hit_fx[0]["marque"], ("courroux_ordre", "d"))
        o = [o for o in cleric("de l'Ordre", 16).on_hit_options(e.ch.armes_cac[0]) if o["key"] == "frappe_divine"]
        self.assertNotIn("marque", o[0])

    def test_paix(self):
        e = cleric("de la Paix", 5)
        self.assertEqual(e.state_targets("classe:cap:lien_enhardissant")["max"], 3)
        self.assertTrue(e.use_class_action("cap:lien_enhardissant")["ok"])
        spec = e.weapon_attack_spec(e.ch.armes_cac[0])
        self.assertIn("1d4", "".join(t.dice for t in spec.terms))
        self.assertTrue(e.tides_advantage(spec))
        self.assertNotIn("1d4", "".join(t.dice for t in e.save_spec("Sagesse").terms))   # une fois par tour
        e.new_round()
        self.assertIn("1d4", "".join(t.dice for t in e.save_spec("Sagesse").terms))

    def test_savoir(self):
        e = cleric("du Savoir", 17)
        a = act(e, "conduit:savoir-des-ages")
        self.assertIn("Médecine", [o["nom"] for o in a["options_effet"]])
        e.use_class_action("conduit:savoir-des-ages", 0, "Médecine")
        with_it = e.skill_bonus("Médecine")
        e.remove_effect("savoir_ages")
        self.assertEqual(e.skill_bonus("Médecine"), with_it - e.prof)
        self.assertIsNotNone(act(e, "cap:vision_passe"))

    def test_crepuscule(self):
        e = cleric("du Crépuscule", 6)
        self.assertEqual(e.state_targets("classe:cap:yeux_nuit")["max"], 4)
        e.use_class_action("cap:yeux_nuit")
        self.assertTrue(act(e, "cap:yeux_nuit")["disponible"])        # ensuite : un emplacement
        self.assertNotIn("yeux_nuit", e.ch.effets_actifs)              # partagée : d'autres créatures seulement
        ally = hero("Guerrier", 3, "Champion")
        ally.add_effect("yeux_nuit")
        self.assertEqual(ally.darkvision()["portee"], 90)


if __name__ == "__main__":
    unittest.main()
