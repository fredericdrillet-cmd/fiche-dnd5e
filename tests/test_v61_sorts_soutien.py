"""v61 — sorts de soutien qui n'appliquaient rien, un seul type pour Protection contre une énergie et Bouclier de feu,
Protection contre la mort, immunités d'Héroïsme."""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from core import effects as FX  # noqa: E402
from core.data_loader import Database  # noqa: E402
from core.engine import Engine  # noqa: E402

DB = Database(ROOT / "data")


def hero(*fx: str, cls: str = "Guerrier", lvl: int = 10) -> Engine:
    ch = Engine.new_character(DB)
    ch.classes = [{"nom": cls, "niveau": lvl, "sous_classe": "", "pv_jets": [], "edition": 2014}]
    eng = Engine(DB, ch)
    eng.normalize()
    for k in fx:
        eng.add_effect(k)
    return eng


class SoutienTests(unittest.TestCase):
    def test_chaque_sort_propose_son_effet(self):
        e = hero()
        for nom, keys, cibles in (
                ("Forteresse d'intellect", ["forteresse_intellect"], 1), ("Lueur d'espoir", ["lueur_espoir"], 12),
                ("Lueur d'espoir (2024)", ["lueur_espoir"], 12), ("Aura sacrée", ["aura_sacree"], 12),
                ("Aura sacrée (2024)", ["aura_sacree"], 12), ("Aura de pureté", ["aura_purete"], 12),
                ("Prémonition", ["premonition"], 1), ("Fontaine de lune", ["fontaine_lune"], 1),
                ("Costume d'Outremonde de Tasha", ["costume_inferieur", "costume_superieur"], 1),
                ("Festin des héros", ["festin_heros"], 12), ("Festin des héros (2024)", ["festin_heros"], 12),
                ("Bagou", ["bagou"], 1), ("Marche sur le vent", ["marche_vent"], 11),
                ("Forme gazeuse", ["forme_gazeuse_sort"], 1),
                ("Bouclier de feu", ["bouclier_feu_chaud", "bouclier_feu_froid"], 1)):
            self.assertEqual((e.buff_options(nom), e.buff_target_count(nom)), (keys, cibles), nom)
        self.assertEqual(e.buff_target_count("Forteresse d'intellect", 5), 3)
        self.assertEqual(len(e.buff_options("Protection contre une énergie")), 5)
        self.assertTrue(e.spell_is_personal("Bagou"))
        self.assertFalse(e.spell_is_personal("Aura sacrée"))

    def test_jets(self):
        for fx, sag, force, mort in (("forteresse_intellect", 1, 0, 0), ("lueur_espoir", 1, 0, 1), ("aura_sacree", 1, 1, 1),
                                     ("premonition", 1, 1, 1), ("festin_heros", 1, 0, 0), ("forme_gazeuse_sort", 0, 1, 0)):
            e = hero(fx)
            self.assertEqual([bool(s.avantage) for s in (e.save_spec("Sagesse"), e.save_spec("Force"), e.death_save_spec())],
                             [bool(sag), bool(force), bool(mort)], fx)
        self.assertTrue(hero("premonition").ability_check_spec("Force").avantage)
        self.assertEqual(hero("bagou").ability_check_spec("Charisme").d20_min, 15)
        self.assertEqual(hero("bagou").ability_check_spec("Force").d20_min, 1)
        self.assertEqual(hero("bagou").save_spec("Charisme").d20_min, 1)

    def test_degats_recus(self):
        after = lambda fx, ty, mag=False: hero(fx).damage_after_defenses(20, ty, mag)[0]
        self.assertEqual([after("protection_energie_feu", t) for t in ("feu", "froid", "acide")], [10, 20, 20])
        self.assertEqual([after("bouclier_feu_chaud", t) for t in ("feu", "froid")], [20, 10])
        self.assertEqual([after("bouclier_feu_froid", t) for t in ("feu", "froid")], [10, 20])
        for fx in ("forme_gazeuse_sort", "potion_forme_gazeuse", "marche_vent"):
            self.assertEqual((after(fx, "tranchant"), after(fx, "tranchant", True), after(fx, "feu")), (10, 20, 20), fx)
        self.assertEqual([after("costume_inferieur", t) for t in ("feu", "poison", "radiant")], [0, 0, 20])
        self.assertEqual(after("costume_superieur", "radiant"), 0)
        self.assertEqual((after("fontaine_lune", "radiant"), after("forteresse_intellect", "psychique")), (10, 10))
        self.assertEqual(hero("costume_superieur").other_speeds()["vol"], 12)
        self.assertEqual(hero("costume_superieur").armor_class()[0], hero().armor_class()[0] + 2)

    def test_degats_infliges_au_corps_a_corps_seulement(self):
        for fx, dice in (("fontaine_lune", "2d6"), ("maillet_occulte", "1d6")):
            e = hero(fx)
            self.assertIn(dice, e.weapon_damage_spec({"nom": "Dague"}).formula, fx)
            self.assertNotIn("+" + dice, e.weapon_damage_spec({"nom": "Arc long"}).formula, fx)

    def test_protection_contre_la_mort(self):
        e = hero("protection_mort")
        e.ch.pv_actuels = 5
        self.assertIn("Protection contre la mort", e.take_damage(500))
        self.assertEqual((e.ch.pv_actuels, e.ch.mort_echecs, "inconscient" in e.ch.effets_actifs), (1, 0, False))
        e.take_damage(5)                                  # une seule fois
        self.assertEqual(e.ch.pv_actuels, 0)

    def test_immunites(self):
        for fx, state in (("heroisme", "effraye"), ("festin_heros", "empoisonne"), ("costume_superieur", "charme")):
            e = hero(state)
            self.assertIn(state, e.ch.effets_actifs)
            e.add_effect(fx)
            self.assertNotIn(state, e.ch.effets_actifs, fx)
            self.assertFalse(e.add_effect(state), fx)

    def test_image_miroir_et_ripostes(self):
        e = hero("image_miroir")
        self.assertEqual([e.mirror_images()] + [e.mirror_destroy() for _ in range(3)], [3, 2, 1, 0])
        self.assertNotIn("image_miroir", e.ch.effets_actifs)
        e.add_effect("bouclier_feu_chaud")
        self.assertEqual(e.melee_retaliation(), [("Bouclier de feu", "2d8", "feu")])
        o = hero(cls="Occultiste", lvl=5)
        o.cast_spell("Armure d'Agathys", effect="armure_agathys", target="soi")
        o.apply_temp_hp(15)
        self.assertEqual(o.melee_retaliation(), [("Armure d'Agathys", "15", "froid")])
        o.add_effect("ombre_egarement")
        self.assertEqual(o.melee_retaliation()[-1], ("Ombre d'égarement", "2d8", "nécrotiques"))
        o.take_damage(15)
        self.assertNotIn("armure_agathys", o.ch.effets_actifs)

    def test_invisibilite_et_sanctuaire_rompus(self):
        e = hero(cls="Magicien")
        e.cast_spell("Invisibilité", effect="invisibilite_sort", target="soi")
        self.assertIn("invisibilite_sort", e.ch.effets_actifs)
        e.reveal_after_attack()
        self.assertEqual((e.ch.concentration, "invisibilite_sort" in e.ch.effets_actifs), ("", False))
        e.cast_spell("Invisibilité", effect="invisibilite_sort", target="soi")
        self.assertIn("prend fin", e.cast_spell("Bouclier")["message"])
        self.assertFalse(e.ch.concentration)
        s = hero("sanctuaire", "invisibilite_sup", cls="Clerc")
        s.cast_spell("Soins")
        self.assertIn("sanctuaire", s.ch.effets_actifs)    # 2014 : un soin ne le rompt pas
        s.cast_spell("Flamme sacrée")
        self.assertEqual(("sanctuaire" in s.ch.effets_actifs, "invisibilite_sup" in s.ch.effets_actifs), (False, True))

    def test_avantages_sous_condition_connus(self):
        def adv(race, sub, ab, states=(), magic=False, fx=()):
            e = hero(*fx)
            e.ch.race, e.ch.sous_race = race, sub
            e.normalize()
            return bool(e.advantages_against(e.save_spec(ab), states, magic))
        self.assertTrue(adv("Halfelin", "Pied-léger", "Sagesse", ["effraye"]))
        self.assertFalse(adv("Halfelin", "Pied-léger", "Sagesse", ["charme"]))
        self.assertTrue(adv("Gnome des roches", "", "Intelligence", magic=True))
        self.assertFalse(adv("Gnome des roches", "", "Force", magic=True))
        self.assertFalse(adv("Gnome des roches", "", "Intelligence"))
        self.assertTrue(adv("Nain des collines", "", "Constitution", ["empoisonne"]))
        self.assertTrue(adv("Humain", "", "Sagesse", ["charme"], fx=["aura_purete"]))
        self.assertTrue(adv("Humain", "", "Dextérité", magic=True, fx=["cercle_pouvoir"]))

    def test_anciennes_sauvegardes(self):
        for k in ("protection_energie", "bouclier_feu"):
            self.assertIn(k, FX.EFFECTS)


if __name__ == "__main__":
    unittest.main()
