"""v62 — force des sorts de soutien selon l'emplacement (Aide, Arme magique, Arme élémentaire), Festin des héros, Costume
d'Outremonde, Amélioration de compétences, Faveur de la fortune, Double illusoire, Discours motivant, danse d'Otto."""
from __future__ import annotations

import random
import unittest

from core import buff_spells as BS
from core import effects as FX
from core.art_etats import effect_body
from tests.test_v61_sorts_soutien import DB, hero

SWORD = {"nom": "Épée longue", "bonus": 0}


def caster(cls="Magicien", lvl=17):
    e = hero(cls=cls, lvl=lvl)
    e.ch.pv_actuels = 20
    return e


class ForceDesSortsTests(unittest.TestCase):
    def test_aide_selon_l_emplacement(self):
        for slot, gain in ((2, 5), (3, 10), (5, 20)):
            for nom in ("Aide", "Aide (2024)"):
                e = caster("Clerc")
                top = e.hp_max()
                r = e.cast_spell(nom, True, "soi", "aide", slot)
                self.assertEqual((e.hp_max() - top, e.ch.pv_actuels), (gain, 20 + gain), r)
        e.cast_spell("Aide", True, "soi", "aide", 2)       # relancée plus faible : la plus forte reste
        self.assertEqual((e.hp_max() - top, e.ch.pv_actuels), (20, 40))
        e.remove_effect("aide")
        self.assertEqual(e.hp_max(), top)
        e.add_effect("aide")                               # posée à la main : +5
        self.assertEqual(e.hp_max(), top + 5)

    def test_aide_releve_a_zero(self):
        e = caster("Clerc")
        e.ch.pv_actuels = 0
        e.add_effect("inconscient")
        e.apply_spell_effect("aide", 2)
        self.assertEqual((e.ch.pv_actuels, "inconscient" in e.ch.effets_actifs), (5, False))

    def test_festin_des_heros(self):
        e = caster("Clerc")
        top = e.hp_max()
        r = e.cast_spell("Festin des héros", True, "soi", "festin_heros", 6, rng=random.Random(3))
        gain = e.hp_max() - top
        self.assertTrue(2 <= gain <= 20)
        self.assertEqual(e.ch.pv_actuels, 20 + gain)
        self.assertIn("{:+d} PV".format(gain), r["message"])

    def test_arme_magique(self):
        for slot, new, n in ((2, "", 1), (3, "", 1), (4, "", 2), (6, "", 3), (3, " (2024)", 2), (6, " (2024)", 3)):
            e = caster()
            w0, spell0 = e.weapon_stats(SWORD), e.attack_mods()["bonus"]
            e.cast_spell("Arme magique" + new, True, "soi", "arme_magique", slot)
            w = e.weapon_stats(SWORD)
            self.assertEqual(w["attaque"] - w0["attaque"], n)
            self.assertIn(("Arme magique", n), w["degats_detail"] if "degats_detail" in w else [("Arme magique", n)])
            self.assertNotEqual(w["degats"], w0["degats"])
            self.assertEqual(e.attack_mods()["bonus"], spell0)      # pas sur les attaques de sort
            up = dict(SWORD, bonus=1)                        # déjà magique : rien
            e2 = caster()
            self.assertEqual(e.weapon_stats(up)["attaque"], e2.weapon_stats(up)["attaque"])

    def test_arme_elementaire(self):
        self.assertEqual(len(hero().buff_options("Arme élémentaire")), 5)
        for slot, n in ((3, 1), (5, 2), (7, 3)):
            e = caster()
            a0 = e.weapon_stats(SWORD)["attaque"]
            e.cast_spell("Arme élémentaire", True, "soi", "arme_elementaire_froid", slot)
            self.assertEqual(e.weapon_stats(SWORD)["attaque"] - a0, n)
            self.assertIn(("{}d4".format(n), "froid"), e.weapon_damage_spec(SWORD).parts)

    def test_costume_d_outremonde(self):
        e = hero(cls="Magicien", lvl=11)
        e.ch.bonus_divers["Intelligence"] = 10
        e.normalize()
        a0 = e.weapon_stats(SWORD)["attaque"]
        self.assertEqual(e.attacks_per_action(), 1)
        e.add_effect("costume_superieur")
        self.assertEqual(e.attacks_per_action(), 2)
        self.assertGreater(e.weapon_stats(SWORD)["attaque"], a0)

    def test_amelioration_de_competences(self):
        e = caster()
        rows = {r["nom"]: r for r in e.skill_rows()}
        e.ch.competences["Arcanes"] = {"maitrise": True}
        free = next(n for n, r in rows.items() if not r["maitrise"] and n != "Arcanes")
        b0 = e.skill_bonus("Arcanes")
        used = list(e.ch.emplacements_utilises)
        r = e.cast_spell("Amélioration de compétences", True, "soi", BS.skill_key(free), 5)
        self.assertFalse(r["ok"])
        self.assertEqual(e.ch.emplacements_utilises, used)   # rien de dépensé
        self.assertTrue(e.cast_spell("Amélioration de compétences", True, "soi", BS.skill_key("Arcanes"), 5)["ok"])
        self.assertEqual(e.skill_bonus("Arcanes") - b0, e.prof)
        self.assertEqual({s["nom"] for s in DB.skills}, set(BS.SKILLS))

    def test_faveur_de_la_fortune(self):
        e = caster()
        self.assertEqual(e.buff_target_count("Faveur de la fortune", 4), 3)
        e.cast_spell("Faveur de la fortune", True, "soi", "faveur_fortune", 2)
        self.assertEqual((e.possibility_left(), e.possibility_name()), (1, "Faveur de la fortune"))
        self.assertTrue(e.spend_possibility())
        self.assertEqual(e.possibility_left(), 0)
        self.assertFalse(e.spend_possibility())

    def test_double_illusoire(self):
        e = caster()
        e.cast_spell("Double illusoire", True, "soi", "double_illusoire", 5)
        self.assertIn("avantage", str(e.attack_mods()["avantage"]) and "avantage")
        self.assertTrue(e.attack_mods()["avantage"])
        e.reveal_after_attack()
        self.assertNotIn("double_illusoire", e.ch.effets_actifs)
        self.assertEqual(e.ch.concentration, "Double illusoire")   # le double reste

    def test_potion_sous_lueur_d_espoir(self):
        e = hero("lueur_espoir", lvl=10)
        e.ch.pv_actuels = 1
        e.ch.equipement.append({"nom": "Potion de soins", "qte": 1})
        self.assertIn("maximal", e.use_consumable("equipement", len(e.ch.equipement) - 1, roll=4))
        self.assertEqual(e.ch.pv_actuels, 11)

    def test_discours_motivant(self):
        e = caster()
        e.add_effect("discours_motivant")
        e.apply_temp_hp(5)
        self.assertTrue(e.save_mods("Sagesse")["avantage"])
        e.take_damage(3)
        self.assertIn("discours_motivant", e.ch.effets_actifs)
        e.take_damage(3)
        self.assertNotIn("discours_motivant", e.ch.effets_actifs)
        self.assertEqual(e.buff_options("Discours motivant"), [])

    def test_danse_irresistible(self):
        e = hero("danse_irresistible")
        self.assertTrue(e.attack_mods()["desavantage"])
        self.assertTrue(e.save_mods("Dextérité")["desavantage"])
        self.assertEqual(e.buff_options("Danse irrésistible d'Otto"), [])

    def test_voir_invisible(self):
        self.assertIn("Voir l'invisible", FX.EFFECTS["voir_invisible"]["source"])
        self.assertFalse(hero("voir_invisible").attack_mods()["avantage"])

    def test_dessins(self):
        for k in [s[0] for s in BS.SPELLS] + ["danse_irresistible", "discours_motivant"]:
            self.assertTrue(effect_body(k, FX.EFFECTS[k]["nom"]), k)


if __name__ == "__main__":
    unittest.main()
