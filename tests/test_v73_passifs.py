"""v73 — Passifs de sous-classe qui manquaient : vision dans le noir, vitesses, résistances."""
import unittest

from tests.test_v58_sous_classes import hero


class PassifsTests(unittest.TestCase):
    def test_vision_dans_le_noir(self):
        for args in (("Moine", 3, "Credo de l'Ombre", 2024), ("Roublard", 3, "Lame d'ombre", 2014)):
            self.assertEqual(hero(*args).darkvision()["portee"], 18.0, args)
        self.assertEqual(hero("Moine", 3, "Voie de l'Ombre", 2014).darkvision()["portee"], 0.0)
        for args, total in ((("Moine", 3, "Credo de l'Ombre", 2024), 36.0), (("Roublard", 3, "Lame d'ombre", 2014), 27.0)):
            e = hero(*args)
            e.race_capacities = lambda: [{"nom": "Vision dans le noir", "description": "18 m"}]
            self.assertEqual(e.darkvision()["portee"], total)

    def test_vitesses(self):
        e = hero("Clerc", 17, "Domaine de la Tempête", 2014)
        self.assertEqual(e.other_speeds(), {"vol": e.speed()})
        for pick, kind in (("Panthère", "escalade"), ("Saumon", "nage")):
            e = hero("Barbare", 6, "Voie du Cœur sauvage", 2024)
            e.ch.options_classe = {"coeur_sauvage_aspect": [pick]}
            self.assertEqual(e.other_speeds(), {kind: e.speed()})
        e = hero("Guerrier", 1, "", 2014)
        for fx, want in (("vol", {"vol": 18.0}), ("potion_forme_gazeuse", {"vol": 3.0}), ("potion_forme_aqueuse", {"nage": 9.0})):
            e.ch.effets_actifs = [fx]
            self.assertEqual(e.other_speeds(), want)

    def test_esprit_tactique_du_guerrier_hors_initiative(self):
        terms = lambda e: [n for n, _v in e.initiative_detail()["termes"]]
        self.assertFalse(any("Esprit tactique" in n for n in terms(hero("Guerrier", 5, "Champion", 2024))))
        self.assertTrue(any("Esprit tactique" in n for n in terms(hero("Magicien", 5, "Magie de guerre", 2014))))

    def test_bonus_aux_tests(self):
        for name, edition in (("Vagabond féérique", 2014), ("Vagabond féerique", 2024)):
            e = hero("Rôdeur", 3, name, edition)
            want = max(1, e.mod("Sagesse"))
            for spec in (e.skill_spec("Persuasion"), e.ability_check_spec("Charisme")):
                self.assertIn(("Charme de l'autre monde", want), [(t.label, t.value) for t in spec.terms])
            self.assertNotIn("Charme", str(e.skill_spec("Survie").terms))
        self.assertTrue(hero("Guerrier", 3, "Champion", 2024).skill_spec("Athlétisme").avantage)
        self.assertFalse(hero("Guerrier", 3, "Champion", 2014).skill_spec("Athlétisme").avantage)
        self.assertTrue(next(r for r in hero("Clerc", 1, "Domaine de l'Arcane (Communauté)", 2014).skill_rows()
                             if r["nom"] == "Arcanes")["maitrise"])

    def test_incarnation_de_l_element(self):
        e = hero("Magicien", 14, "Liaison élémentaire", 2014)
        key = next(o for o in e.option_sets() if o["key"] == "element_liaison")
        for pick in key["options"]:
            e.ch.options_classe = {"element_liaison": [pick]}
            e.ch.effets_actifs = []
            self.assertEqual(e.defenses()["immunites"], [])
            e.ch.effets_actifs = ["incarnation_element"]
            self.assertEqual(len(e.defenses()["immunites"]), 1, pick)
            self.assertEqual(len(e.defenses()["resistances"]), 3)

    def test_emissaire_de_la_redemption(self):
        e = hero("Paladin", 20, "Serment de Rédemption", 2014)
        pv = e.ch.pv_actuels
        e.take_damage(20, "feu", False)
        self.assertEqual(pv - e.ch.pv_actuels, 10)
        self.assertTrue(e.reflects_harm())
        self.assertTrue(e.use_class_action("cap:paix_rompue")["ok"])
        self.assertFalse(e.reflects_harm())
        self.assertEqual(e.defenses()["resistances"], [])
        e.do_long_rest()
        self.assertTrue(e.reflects_harm())
        self.assertFalse(hero("Paladin", 19, "Serment de Rédemption", 2014).reflects_harm())


if __name__ == "__main__":
    unittest.main()
