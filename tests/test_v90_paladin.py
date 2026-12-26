"""v90 : audit des onze serments du paladin jusqu'au niveau 20 (règles 2014)."""
import unittest

from tests.test_v58_sous_classes import hero


def pal(sub, level=20, ed=2014):
    e = hero("Paladin", level, sub, ed, Charisme=15)
    e.ch.pv_actuels = e.hp_max()
    e.ch.pv_temporaires = 0
    e.ch.armes_cac = [{"nom": "Épée longue", "qualite": "", "magique": 0, "mains": 1}]
    e.ensure_combat_started()
    return e


def tiles(e):
    return {t["id"]: t for t in e.turn_actions()}


class SermentsTests(unittest.TestCase):
    def test_purete_de_l_esprit(self):
        self.assertTrue(pal("Serment de Dévotion", 15).pure_mind())
        self.assertFalse(pal("Serment de Dévotion", 14).pure_mind())
        self.assertFalse(pal("Serment des Anciens").pure_mind())

    def test_nimbe_seulement_en_cours(self):
        e = pal("Serment de Dévotion")
        src = lambda: [o["source"] for o in e.situational_options(e.save_spec("Sagesse"))]
        self.assertNotIn("Nimbe sacré", src())
        self.assertTrue(e.use_class_action("cap:nimbe_sacre")["ok"])
        self.assertIn("Nimbe sacré", src())

    def test_ange_vengeur_vole(self):
        e = pal("Serment de Vengeance")
        e.use_class_action("cap:ange_vengeur")
        self.assertIn("ange_vengeur", e.active_effect_keys())

    def test_reprimande_meprisante(self):
        e = pal("Serment de Conquête", 15)
        self.assertEqual(e.scornful_rebuke(), e.mod("Charisme"))
        e.ch.effets_actifs = ["etourdi"]
        self.assertEqual(e.scornful_rebuke(), 0)
        self.assertEqual(pal("Serment de Conquête", 14).scornful_rebuke(), 0)

    def test_champion_antique_action_bonus(self):
        e = pal("Serment des Anciens")
        heal, bolt = e.db.find_spell("Soins"), e.db.find_spell("Trait de feu")
        self.assertFalse(e.quick_spell(heal))
        e.ch.effets_actifs = ["champion_antique"]
        self.assertTrue(e.quick_spell(heal))
        self.assertFalse(e.quick_spell(bolt))                            # pas un sort de paladin

    def test_esprit_protecteur(self):
        e = pal("Serment de Rédemption", 15)
        self.assertEqual(e.protective_spirit(), "")                      # plus de la moitié de ses PV
        e.ch.pv_actuels = half = e.hp_max() // 2
        self.assertTrue(e.end_turn()[0].startswith("Esprit protecteur"))
        self.assertIn(e.ch.pv_actuels - half, range(8, 14))
        e.ch.pv_actuels = 0
        self.assertEqual(e.protective_spirit(), "")

    def test_redemption_sans_tuile_en_double(self):
        self.assertFalse([t for t in tiles(pal("Serment de Rédemption")) if "Conduit divin" in t])

    def test_chatiment_de_vampirisme(self):
        e = pal("Serment du Sang", 15)
        o = e.on_hit_options(e.ch.armes_cac[0])
        self.assertIn("chatiment_vampire", [x["key"] for x in o])
        self.assertEqual(e.apply_on_hit(o, ["chatiment:1", "chatiment_vampire"]), [("Châtiment divin (nécrotiques)", "2d8")])
        self.assertEqual([f["nom"] for f in e.last_on_hit_fx if f.get("vampire")], ["Châtiment divin"])
        self.assertEqual(e.apply_on_hit(o, ["chatiment_vampire"]), [])   # sans châtiment : rien
        self.assertFalse(e.last_on_hit_fx)
        self.assertNotIn("chatiment_vampire", [x["key"] for x in pal("Serment du Sang", 14).on_hit_options(e.ch.armes_cac[0])])

    def test_defense_glorieuse_et_riposte(self):
        e = pal("Serment de la Gloire")
        key = "classe:cap:riposte_glorieuse"
        self.assertFalse(tiles(e)[key]["disponible"])
        self.assertTrue(e.use_class_action("cap:defense_glorieuse")["ok"])
        self.assertTrue(tiles(e)[key]["disponible"])
        e.new_round()
        self.assertFalse(tiles(e)[key]["disponible"])

    def test_legende_vivante(self):
        e = pal("Serment de la Gloire")
        ids = lambda kind: [a["id"] for a in e.after_roll_actions(kind)]
        self.assertNotIn("cap:legende_touche", ids("attaque"))
        e.ch.effets_actifs = ["legende_vivante"]
        self.assertIn("cap:legende_touche", ids("attaque"))
        self.assertIn("cap:legende_sauvegarde", ids("sauvegarde"))
        self.assertEqual(e.use_after_roll("cap:legende_touche", "attaque")["effet"], "vingt")
        self.assertNotIn("cap:legende_touche", ids("attaque"))           # une fois par tour
        self.assertTrue(e.use_after_roll("cap:legende_sauvegarde", "sauvegarde")["ok"])
        self.assertTrue(e.ch.reaction_utilisee)
        self.assertNotIn("cap:legende_sauvegarde", ids("sauvegarde"))

    def test_couronne(self):
        e = pal("Serment de la Couronne")
        a = e.ally_auras()
        self.assertEqual((a["garde"], a["garde_cases"], a["garde_nom"]), (1, 1, "Allégeance divine"))
        self.assertNotIn("exalte", a)
        self.assertIn("Esprit inflexible", e.advantages_against(e.save_spec("Constitution"), ["paralyse"]))
        e.ch.effets_actifs = ["champion_exalte"]
        self.assertEqual(e.ally_auras()["exalte"], 6)
        self.assertEqual(e.save_spec("Sagesse").avantage, ["Champion exalté"])
        ally = pal("Serment des Anciens", 3)
        ally.aura_allies = {"exalte": "Tharn"}
        self.assertEqual(ally.save_spec("Sagesse").mode, "avantage")
        self.assertEqual(ally.save_spec("Force").avantage, [])
        self.assertEqual(ally.death_save_spec().avantage, ["Champion exalté (Tharn)"])

    def test_aura_de_haine(self):
        e = pal("Parjure", 7)
        self.assertEqual(e.ally_auras()["haine"], e.mod("Charisme"))
        self.assertNotIn("haine", pal("Parjure", 6).ally_auras())


if __name__ == "__main__":
    unittest.main()
