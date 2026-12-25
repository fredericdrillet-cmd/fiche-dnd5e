"""v73 — Limites par repos long posées en plus d'une ressource, et ce qu'un repos court rend tout seul."""
import unittest

from tests.test_v58_sous_classes import hero


class LimitesDeReposTests(unittest.TestCase):
    def test_pouvoir_divin_limite_par_repos_long(self):
        for args, tile, total in ((("Clerc", 5, "Domaine de la Vie", 2014), "cap:canalisation_divine", 1),
                                  (("Clerc", 6, "Domaine de la Vie", 2014), "cap:canalisation_divine", 2),
                                  (("Paladin", 7, "Serment de Dévotion", 2014), "cap:exploitation_divine", 2),
                                  (("Paladin", 15, "Serment de Dévotion", 2014), "cap:exploitation_divine", 3)):
            e = hero(*args)
            self.assertFalse(e.use_class_action(tile)["ok"], "aucun emplacement dépensé")
            self.assertEqual(e.resource_used("conduit"), 0)
            for n in range(total):
                e.ch.emplacements_utilises[0] = 2
                self.assertTrue(e.use_class_action(tile)["ok"], (args, n))
                self.assertEqual(e.ch.emplacements_utilises[0], 1)
                e.do_short_rest()
            r = e.use_class_action(tile)
            self.assertFalse(r["ok"])
            self.assertIn("repos long", r["message"])
            e.do_long_rest()
            e.ch.emplacements_utilises[0] = 1
            self.assertTrue(e.use_class_action(tile)["ok"])

    def test_infatigable_retire_un_epuisement_au_repos_court(self):
        for edition in (2014, 2024):
            e = hero("Rôdeur", 10, "Chasseur", edition)
            if edition == 2014:                          # option de Tasha, choisie par le joueur
                e.set_tasha_replacement("explorateur expert", True)
            e.set_exhaustion(2)
            e.do_short_rest()
            self.assertEqual(e.exhaustion_level(), 1, edition)
        e = hero("Rôdeur", 9, "Chasseur", 2024)
        e.set_exhaustion(2)
        e.do_short_rest()
        self.assertEqual(e.exhaustion_level(), 2)

    def test_ressources_rendues_a_l_initiative(self):
        for args, key in ((("Guerrier", 15, "Maître de guerre", 2014), "superiorite"), (("Guerrier", 15, "Archer arcanique", 2014), "tir_arcanique"),
                          (("Guerrier", 10, "Samouraï", 2014), "cap:esprit_combatif"), (("Druide", 20, "Cercle de la terre", 2024), "forme")):
            e = hero(*args)
            total = next(t["total"] for t in e.resource_trackers() if t["key"] == key)
            e.set_resource_used(key, total)
            e.roll_initiative(10)
            self.assertEqual(e.resource_used(key), total - 1, args)
            e.set_resource_used(key, total - 1)
            e.roll_initiative(10)
            self.assertEqual(e.resource_used(key), total - 1, args)

    def test_metabolisme_garde_pour_quand_il_sert(self):
        e = hero("Moine", 10, "", 2024)
        e.set_resource_used("ki", 1)
        e.roll_initiative(10)
        self.assertEqual((e.resource_used("ki"), e.resource_used("metabolisme")), (1, 0))
        e.set_resource_used("ki", 5)
        e.roll_initiative(10)
        self.assertEqual((e.resource_used("ki"), e.resource_used("metabolisme")), (0, 1))

    def test_de_psi_2024_au_repos_court(self):
        for args, key in ((("Guerrier", 9, "Soldat psi", 2024), "psi_guerrier"), (("Roublard", 9, "Âme acérée", 2024), "psionique")):
            e = hero(*args)
            self.assertFalse({"psi_recup_g", "recup_psi"} & {a["id"] for a in e.class_actions()})
            e.set_resource_used(key, 3)
            e.do_short_rest()
            self.assertEqual(e.resource_used(key), 2, args)
        e = hero("Guerrier", 9, "Soldat psi", 2014)
        e.set_resource_used("psi_guerrier", 3)
        e.do_short_rest()
        self.assertEqual(e.resource_used("psi_guerrier"), 3)
        self.assertTrue(e.use_class_action("psi_recup_g")["ok"])
        self.assertEqual(e.resource_used("psi_guerrier"), 2)

    def test_perseverance_celeste(self):
        for sub, edition in (("Le Céleste", 2014), ("Protecteur Céleste", 2024)):
            for rest in ("do_short_rest", "do_long_rest"):
                e = hero("Occultiste", 10, sub, edition)
                getattr(e, rest)()
                self.assertEqual(e.ch.pv_temporaires, 10 + e.mod("Charisme"), (sub, rest))
                self.assertIn("cinq créatures", " ".join(e.last_rest_notes))
        e.ch.pv_temporaires, e.ch.pacte_utilises = 0, 2
        self.assertTrue(e.use_class_action("cap:ruse_magique")["ok"])
        self.assertEqual(e.ch.pv_temporaires, 10 + e.mod("Charisme"))

    def test_implacable_2024_rend_le_de_d_une_manoeuvre(self):
        e = hero("Guerrier", 15, "Maître de guerre", 2024)
        self.assertFalse(e.use_class_action("cap:implacable")["ok"])
        e.start_combat()
        e.set_resource_used("superiorite", 2)
        self.assertTrue(e.use_class_action("cap:implacable")["ok"])
        self.assertEqual(e.resource_used("superiorite"), 1)
        self.assertFalse(e.use_class_action("cap:implacable")["ok"])


if __name__ == "__main__":
    unittest.main()
