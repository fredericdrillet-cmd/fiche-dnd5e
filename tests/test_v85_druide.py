"""v85 : audit des neuf cercles druidiques jusqu'au niveau 20 (règles 2014)."""
import unittest

from tests.test_v58_sous_classes import hero


def druid(sub, level=20, **k):
    e = hero("Druide", level, "Cercle " + sub, **dict({"Sagesse": 18, "Constitution": 14}, **k))
    e.ch.pv_actuels = e.hp_max()
    e.ensure_combat_started()
    return e


def act(e, aid):
    return next((a for a in e.class_actions() if a["id"] == "cap:" + aid), None)


def use(e, aid, choice="", n=None):
    e.variable_n = n
    return e.use_class_action("cap:" + aid, 0, choice)


class CerclesTests(unittest.TestCase):
    def test_pv_mis_de_cote_pendant_la_forme(self):
        """La Constitution de la bête (aigle : 10) ne réduit pas les PV du druide, retrouvés tels quels ensuite."""
        e = druid("de la Lune", 8)
        top = e.hp_max()
        e.ch.pv_actuels = top - 1
        self.assertTrue(e.assume_form("Aigle"))
        self.assertLess(e.score("Constitution"), e.score_parts("Constitution", True)["total"])
        e.normalize()
        self.assertEqual((e.hp_max(), e.ch.pv_actuels), (top, top - 1))
        e.end_form()
        self.assertEqual((e.hp_max(), e.ch.pv_actuels), (top, top - 1))

    def test_lune_elementaire(self):
        self.assertIsNone(act(druid("de la Lune", 9), "forme_elementaire"))
        e = druid("de la Lune", 10)
        a = act(e, "forme_elementaire")
        self.assertEqual((a["type"], len(a["options_effet"])), ("Action bonus", 4))
        self.assertFalse(use(e, "forme_elementaire")["ok"])           # rien de choisi : rien de dépensé
        self.assertEqual(e.resource_used("forme"), 0)
        r = use(e, "forme_elementaire", "Élémentaire du feu")
        self.assertTrue(r["ok"], r["message"])
        self.assertEqual((e.resource_used("forme"), e.ch.forme_active, e.ch.forme_pv), (2, "Élémentaire du feu", 102))
        self.assertEqual([(x["nom"], x["attaque"], x["degats"], x["type"]) for x in e.beast_attacks()], [("Contact", 6, "2d6+3", "feu")])
        self.assertEqual(e.beast_multiattack(), 2)
        self.assertEqual(e.damage_after_defenses(20, "feu")[0], 0)
        self.assertEqual((e.damage_after_defenses(20, "tranchant")[0], e.damage_after_defenses(20, "tranchant", True)[0]), (10, 20))
        self.assertIn("paralyse", e.condition_immunities())
        self.assertFalse(act(e, "forme_elementaire")["disponible"])
        e.take_damage(110, "force")
        self.assertEqual((e.ch.forme_active, e.ch.pv_actuels), ("", e.hp_max() - 8))
        self.assertNotIn("paralyse", e.condition_immunities())

    def test_allure_de_la_forme(self):
        """Élémentaire de l'air : 0 m à pied, mais il se déplace en volant."""
        e = druid("de la Lune", 10)
        self.assertEqual((e.pace(), e.turn_state()["vitesse"]), (9.0, 9.0))
        use(e, "forme_elementaire", "Élémentaire de l'air")
        self.assertEqual((e.speed(), e.turn_state()["vitesse"]), (0.0, 27.0))
        e.end_form()
        use(druid("de la Lune"), "forme_elementaire", "Élémentaire de l'eau")
        self.assertEqual(e.turn_state()["vitesse"], 9.0)

    def test_archidruide(self):
        e = druid("de la Lune")
        for _ in range(3):                                            # utilisations illimitées
            self.assertTrue(use(e, "forme_elementaire", "Élémentaire de l'air")["ok"])
            e.end_form()

    def test_reves(self):
        e = druid("des Rêves", 10)
        self.assertEqual(act(e, "baume_cour")["variable"]["max"], 5)
        r = use(e, "baume_cour", n=4)
        self.assertEqual((r["degats"].formula, r["degats"].kind, r["pv_temp_cible"]), ("4d6", "soins", 4))
        self.assertEqual(e.resource_used("cap:baume_cour"), 4)
        use(e, "baume_cour", n=5)
        self.assertFalse(use(e, "baume_cour", n=2)["ok"])             # il ne reste qu'un dé

    def test_berger(self):
        e = druid("du Berger", 14)
        self.assertTrue(use(e, "invocation_loyale")["ok"])
        opts = e.summon_options("Invocation d'animaux", 1)
        self.assertTrue(opts and all(o["nombre"] == 4 for o in opts))
        got = e.summon_cast("Invocation d'animaux", 1, opts[0]["id"], 4)
        self.assertEqual((len(got), any(m["concentration"] for m in got)), (4, False))
        self.assertFalse(use(e, "invocation_loyale")["ok"])
        e = druid("du Berger", 14)
        e.take_damage(e.hp_max(), "force")
        self.assertTrue(e.saves_at_zero("cap:invocation_loyale"))

    def test_astres(self):
        e = druid("des Astres", 6)
        self.assertTrue(act(e, "presage_cosmique_sort")["disponible"])
        e.long_rest()
        omen = e.etat["presage"]
        ok = [act(e, "presage_cosmique_fortune")["disponible"], act(e, "presage_cosmique_sort")["disponible"]]
        self.assertEqual(ok, [omen == "pair", omen == "impair"])

    def test_spores(self):
        e = druid("des Spores", 6)
        use(e, "entite_symbiotique")
        self.assertEqual(act(e, "halo_spores")["formule"], "2d6")
        self.assertTrue(e.assume_form("Loup"))
        self.assertNotIn("entite_symbiotique", e.ch.effets_actifs)

    def test_fournaises(self):
        e = druid("des Fournaises", 14)
        self.assertNotIn("1d8", e.spell_resolution("Boule de feu", 3)["degats"].formula)
        self.assertFalse(act(e, "renaissance_flamboyante")["disponible"])
        e.menagerie_add("esprit_feu_sauvage")
        self.assertIn("1d8", e.spell_resolution("Boule de feu", 3)["degats"].formula)
        self.assertIn("2d8", e.spell_resolution("Soins", 1)["soins"].formula.replace("1d8+1d8", "2d8"))
        self.assertEqual(e.spell_resolution("Rayon ardent", 2)["rayon_premier"].formula, "2d6+1d8")
        self.assertNotIn("1d8+", e.spell_resolution("Rayon de lune", 2)["degats"].formula)
        e.take_damage(e.hp_max(), "force")
        self.assertTrue(use(e, "renaissance_flamboyante")["ok"])
        self.assertEqual((e.ch.pv_actuels, e.fire_spirit()), (e.hp_max() // 2, None))

    def test_mutation(self):
        e = druid("de la Mutation", 14)
        self.assertEqual(e.damage_after_defenses(20, "poison")[0], 10)
        a = act(e, "forme_monstrueuse")
        self.assertIn("Minotaure", [o["nom"] for o in a["options_effet"]])
        self.assertNotIn("Bulette", [o["nom"] for o in a["options_effet"]])   # FP 5 > 14 / 3
        self.assertTrue(use(e, "forme_monstrueuse", "Minotaure")["ok"])
        self.assertEqual((e.ch.forme_active, e.resource_used("forme")), ("Minotaure", 2))
        self.assertEqual(act(e, "generation_alchimique")["formule"], "1d10+14")

    def test_sangsue(self):
        e = druid("de la Sangsue", 14)
        full = e.hp_max()
        r = use(e, "lien_fluide_vital", n=3)
        self.assertEqual((r["degats"].formula, r["degats"].damage_type, e.ch.pv_actuels), ("3d8", "nécrotique", full - 9))
        self.assertEqual(e.resource_used("cap:lien_fluide_vital"), 1)
        self.assertEqual(use(e, "lien_fluide_vital_soin", n=5)["degats"].kind, "soins")
        self.assertEqual((e.resource_used("cap:lien_fluide_vital"), e.ch.pv_actuels), (2, full - 24))
        e.assume_form("Loup")
        o = [o for o in e.on_hit_options(None) if o["key"] == "parasitaire"]
        self.assertEqual(o[0]["dice"], "1d8")
        e.apply_on_hit(o, ["parasitaire"])
        self.assertFalse([o for o in e.on_hit_options(None) if o["key"] == "parasitaire"])
        e.end_form()
        self.assertEqual(e.resource_used("forme"), 1)
        self.assertTrue(use(e, "sanguisuga_forme")["ok"])
        self.assertEqual((e.resource_used("forme"), e.ch.pv_temporaires), (0, 14))
        e.ch.reaction_utilisee = ""
        self.assertFalse(use(e, "sanguisuga_emplacement")["ok"])      # une fois par repos court
        e.set_resource_used("cap:sanguisuga_forme", 0)
        e.ch.emplacements_utilises[1] = 1
        self.assertTrue(use(e, "sanguisuga_emplacement")["ok"])
        self.assertEqual(e.ch.emplacements_utilises[1], 0)

    def test_cout_variable_compte_une_fois(self):
        m = hero("Moine", 17, "Voie de la Longue Mort")
        m.ensure_combat_started()
        m.variable_n = 3
        self.assertEqual(m.use_class_action("cap:toucher_longue_mort")["degats"].formula, "6d10")

    def test_pas_de_tuile_en_double(self):
        for sub, aid in (("de la Sangsue", "sanguisuga"), ("de la Mutation", "generation"), ("du Berger", "loyale"), ("de la Lune", "elementaire")):
            names = [a["nom"] for a in druid(sub).class_actions() if aid in a["id"]]
            self.assertEqual(len(names), len(set(names)))
            self.assertLessEqual(len(names), 2, names)


if __name__ == "__main__":
    unittest.main()
