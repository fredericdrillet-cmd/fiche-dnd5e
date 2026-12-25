"""Sorts de protection et effets de tour (buff_spells.SPELLS, attack_boons)."""
import unittest
from unittest import mock

from tests.test_v78_renforts import hero


class Protections(unittest.TestCase):
    def test_sorts_et_editions(self):
        e = hero()
        for nom, keys in (("Protection contre les armes", ["protection_armes"]), ("Protection contre les armes (2024)", ["protection_armes_24"]),
                          ("Esprit impénétrable (2024)", ["esprit_impenetrable"]), ("Invulnérabilité", ["invulnerabilite_sort"]),
                          ("Protection primordiale", ["protection_primordiale"]), ("Bouclier de platine de Fizban", ["bouclier_platine"]),
                          ("Dissipation du mal et du bien", ["dissipation_mal"]), ("Don d'alacrité", ["don_alacrite"]),
                          ("Régénération", ["regeneration_sort"]), ("Clignotement (2024)", ["clignotement"]), ("Mort simulée", ["mort_simulee"]),
                          ("Modification d'apparence", ["armes_naturelles", "adaptation_aquatique"])):
            self.assertEqual(e.buff_options(nom), keys, nom)

    def test_defenses(self):
        left = lambda k, t, magic=False: hero(k).damage_after_defenses(20, t, magic)[0]
        self.assertEqual([left("invulnerabilite_sort", "force"), left("protection_armes", "tranchant", True), left("protection_armes", "feu"),
                          left("esprit_impenetrable", "psychique"), left("protection_primordiale", "tonnerre"),
                          left("mort_simulee", "force"), left("mort_simulee", "psychique")], [0, 10, 20, 0, 10, 10, 20])
        self.assertIn("charme", hero("esprit_impenetrable").condition_immunities())

    def test_bouclier_de_platine_et_evasion(self):
        a, b = hero(), hero("bouclier_platine")
        self.assertEqual(b.armor_class()[0] - a.armor_class()[0], 2)
        self.assertEqual(b.save_spec("Dextérité").flat - a.save_spec("Dextérité").flat, 2)
        self.assertEqual((a.evades(), b.evades(), hero(cls="Moine", level=7).evades(), hero(cls="Moine", level=6).evades(),
                          hero(cls="Roublard", level=7).evades()), (False, True, True, False, True))
        self.assertFalse(hero("paralyse", cls="Roublard", level=7, edition=2024).evades())

    def test_tour(self):
        e = hero("clignotement", "regeneration_sort")
        e.ch.pv_actuels = 3
        with mock.patch("random.randint", lambda a, b: 10):
            self.assertIn("restez", e.blink_end()[0])
        with mock.patch("random.randint", lambda a, b: 11):
            self.assertTrue(any("Éthéré" in x for x in e.end_turn()))
        self.assertIn("clignotement_ether", e.ch.effets_actifs)
        e.new_round()
        self.assertNotIn("clignotement_ether", e.ch.effets_actifs)
        self.assertEqual(e.ch.pv_actuels, 4)

    def test_initiative_et_mains_nues(self):
        self.assertIn(("Don d'alacrité", "+1d8"), hero("don_alacrite").initiative_detail()["des"])
        a, b, c = (e.weapon_stats(e.unarmed_slot()) for e in (hero(), hero("armes_naturelles"), hero("armes_naturelles", edition=2024)))
        self.assertEqual(b["attaque"] - a["attaque"], 1)
        self.assertTrue("1d6" in str(b["degats"]) and "1d6" in str(c["degats"]))
        self.assertEqual(c["carac"], "Intelligence")


if __name__ == "__main__":
    unittest.main()
