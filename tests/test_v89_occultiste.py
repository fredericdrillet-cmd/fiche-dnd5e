"""v89 : audit des patrons de l'occultiste jusqu'au niveau 20 (règles 2014)."""
import unittest

from tests.test_v58_sous_classes import hero


def lock(sub, level=20, ed=2014):
    e = hero("Occultiste", level, sub, ed, Charisme=15)
    e.ch.pv_actuels = e.hp_max()
    e.ch.pv_temporaires = 0
    e.ensure_combat_started()
    return e


def opts(e, slot=None):
    return {o["key"]: o for o in e.on_hit_options(slot)}


class ToucherTests(unittest.TestCase):
    def test_malefice_sur_un_sort(self):
        e = lock("Le Fiélon", 5)
        self.assertNotIn("conc:malefice", opts(e))
        e.ch.concentration = "Maléfice"
        self.assertEqual(opts(e)["conc:malefice"]["dice"], "1d6")
        self.assertFalse(opts(e)["conc:malefice"].get("coche"))          # hors carte : le joueur coche
        self.assertEqual(list(opts(e, {"nom": "Dague"})).count("conc:malefice"), 1)
        e.hit_marks = {"malefice_cible": True}
        self.assertTrue(opts(e)["conc:malefice"]["coche"])
        self.assertTrue(opts(e, {"nom": "Dague"})["conc:malefice"]["coche"])
        e.hit_marks = {"malefice_cible": False}                          # une autre créature que la maudite
        self.assertNotIn("conc:malefice", opts(e))
        self.assertNotIn("conc:malefice", opts(e, {"nom": "Dague"}))
        got = e.apply_on_hit([{"key": "conc:malefice", "label": "Maléfice (nécrotiques)", "dice": "1d6", "action": ""}], ["conc:malefice"])
        self.assertEqual(got, [("Maléfice (nécrotiques)", "1d6")])

    def test_marque_du_chasseur_armes_seulement(self):
        e = lock("Le Fiélon", 5)
        e.ch.concentration = "Marque du chasseur"
        self.assertNotIn("conc:marque du chasseur", opts(e))
        self.assertIn("conc:marque du chasseur", opts(e, {"nom": "Dague"}))

    def test_malediction_de_la_lame(self):
        e = lock("La Lame maudite")
        self.assertEqual(opts(e)["malediction_lame"]["dice"], str(e.prof))
        e.hit_marks = {"malediction_lame": False}
        self.assertNotIn("malediction_lame", opts(e))
        e.hit_marks = {"malediction_lame": True}
        self.assertTrue(opts(e)["malediction_lame"]["coche"])
        self.assertTrue(e.cursed_crit({"malediction_lame": True}))
        self.assertFalse(e.cursed_crit({"malediction_lame": False}))
        self.assertFalse(lock("Le Fiélon").cursed_crit({"malediction_lame": True}))
        e.ch.pv_actuels = 10
        self.assertEqual(e.curse_heal(), 20 + e.mod("Charisme"))

    def test_touche_par_la_tombe(self):
        self.assertNotIn("touche_tombe", opts(lock("Le Mort-vivant", 5)))
        e = lock("Le Mort-vivant")
        o = opts(e)["touche_tombe"]
        self.assertEqual((o["convertit"], o["de_plus"]), ("nécrotique", False))
        e.ch.effets_actifs = ["forme_effroi"]
        self.assertTrue(opts(e)["touche_tombe"]["de_plus"])
        e.apply_on_hit(e.on_hit_options(None), ["touche_tombe"])
        self.assertNotIn("touche_tombe", opts(e))                        # une fois par tour

    def test_traversee_des_enfers(self):
        e = lock("Le Fiélon")
        self.assertEqual(opts(e)["cap:traversee_enfers"]["dice"], "10d10")
        e.hit_marks = {}
        self.assertEqual(opts(e)["cap:traversee_enfers"]["dice"], "")     # sur la carte : au retour


class SortsTests(unittest.TestCase):
    def test_ame_rayonnante(self):
        e = lock("Le Céleste")
        fire, holy = e.db.find_spell("Trait de feu"), e.db.find_spell("Flamme sacrée")
        self.assertEqual([v for _l, v in e.spell_damage_bonus(fire)], [e.mod("Charisme")])
        self.assertTrue(e.spell_damage_bonus(holy))
        self.assertFalse(e.spell_damage_bonus(e.db.find_spell("Décharge occulte")))
        self.assertFalse(lock("Le Céleste", 5).spell_damage_bonus(fire))

    def test_toucher_de_la_faucheuse(self):
        e = lock("Le Moissonneur")
        sp = e.db.find_spell("Contact glacial")
        self.assertFalse(e.reaper(sp))
        r = e.use_turn_action("classe:cap:toucher_faucheuse")
        self.assertTrue(r["ok"], r)
        self.assertTrue(e.reaper(sp))
        self.assertTrue(e.reaper(e.db.find_spell("Glas")))
        self.assertFalse(e.reaper(e.db.find_spell("Décharge occulte")))
        e.new_round()
        self.assertFalse(e.reaper(sp))

    def test_avatar_de_la_mort(self):
        e = lock("Le Moissonneur")
        self.assertNotIn("nécrotique", e.pierces("Glas"))
        e.ch.effets_actifs = ["avatar_mort"]
        self.assertEqual(e.pierces("Glas"), "nécrotique")


class DefensesTests(unittest.TestCase):
    def test_carapace(self):
        e = lock("Le Mort-vivant")
        self.assertEqual(e.damage_after_defenses(20, "nécrotique")[0], 10)
        e.ch.effets_actifs = ["forme_effroi"]
        self.assertEqual(e.damage_after_defenses(20, "nécrotique")[0], 0)

    def test_benediction_du_tenebreux(self):
        e = lock("Le Fiélon")
        self.assertEqual(e.dark_blessing(), 20 + e.mod("Charisme"))
        self.assertEqual(e.ch.pv_temporaires, 20 + e.mod("Charisme"))
        self.assertEqual(lock("L'Archifée").dark_blessing(), 0)

    def test_moisson_d_ames(self):
        e = lock("Le Moissonneur")
        e.ch.pacte_utilises = 2
        self.assertIn("récupéré", e.soul_harvest())
        self.assertEqual(e.ch.pacte_utilises, 1)
        self.assertEqual(e.soul_harvest(), "")                           # une fois par repos long
        e = lock("Le Moissonneur")
        e.soul_harvest()
        self.assertEqual(e.ch.pv_temporaires, 20)


if __name__ == "__main__":
    unittest.main()
