"""Auras de paladin (class_auto.ally_auras, aura_term), Insaisissable."""
import unittest

from tests.test_v78_renforts import hero


def pal(level, sub="", edition=2014, **k):
    e = hero(cls="Paladin", level=level, edition=edition, **k)
    if sub:
        e.ch.classes[0]["sous_classe"] = sub
    e.ch.pv_actuels = max(1, e.ch.pv_actuels)
    return e


class Auras(unittest.TestCase):
    def test_contenu(self):
        self.assertEqual(pal(5).ally_auras(), {})
        a = pal(6).ally_auras()
        self.assertEqual((a["cases"], a["js"] >= 1, a["immun"]), (2, True, {}))
        self.assertEqual(pal(18).ally_auras()["cases"], 6)
        self.assertIn("effraye", pal(10).ally_auras()["immun"])

    def test_serments(self):
        for sub, ed, key, want in (("Serment de Dévotion", 2014, "immun", {"charme": "Aura de dévotion"}),
                                   ("Serment des Anciens", 2014, "resist", {"sorts": "Aura de garde"}),
                                   ("Serment des anciens", 2024, "resist", dict.fromkeys(("nécrotique", "psychique", "radiant"), "Aura de garde")),
                                   ("Serment des Cendres", 2014, "resist", {"feu": "Aura du Phénix"})):
            self.assertEqual(pal(7, sub, ed).ally_auras()[key], want, (sub, ed))
        w = pal(7, "Serment des Guetteurs")
        self.assertEqual((w.ally_auras()["init"], w.initiative_spec().flat - pal(7).initiative_spec().flat), (w.prof, w.prof))
        self.assertEqual([pal(l, "Serment de la Gloire").ally_auras().get("vitesse") for l in (6, 7, 18)], [None, 1, 2])
        self.assertEqual(pal(7, "Serment de Gloire", 2024).ally_auras()["vitesse"], 2)
        self.assertEqual(pal(9, "Serment de Conquête").ally_auras()["conquete"], 4)
        g = pal(7, "Serment de Rédemption")
        self.assertIn("garde", g.ally_auras())
        g.ch.reaction_utilisee = True
        self.assertNotIn("garde", g.ally_auras())
        self.assertEqual(pal(7, "Serment des Cendres").damage_after_defenses(20, "feu")[0], 10)

    def test_a_terre(self):
        e = pal(10)
        full = e.save_spec("Force").flat
        e.ch.pv_actuels = 0
        self.assertEqual((e.ally_auras(), full - e.save_spec("Force").flat), ({}, max(1, e.mod("Charisme"))))

    def test_bonus_dun_allie(self):
        e = hero()
        a, i = e.save_spec("Force").flat, e.initiative_spec().flat
        e.aura_allies = {"js": (4, "Alba"), "init": (3, "Alba"), "resist": {"tous les dégâts": "Aura de garde"}}
        self.assertEqual((e.save_spec("Force").flat - a, e.initiative_spec().flat - i, e.death_save_spec().flat), (4, 3, 4))
        self.assertEqual(e.concentration_save_spec(10).flat - e.save_spec("Constitution").flat, 0)
        self.assertEqual(e.damage_after_defenses(20, "feu", True)[0], 10)
        p = pal(6)
        own, base = p.own_save_aura(), p.save_spec("Force").flat
        p.aura_allies = {"js": (own + 2, "Alba")}            # la meilleure des deux, pas la somme
        self.assertEqual(p.save_spec("Force").flat - base, 2)

    def test_effroi_suspendu(self):
        e = hero("effraye")
        self.assertTrue(e.ability_check_spec("Force").desavantage)
        e.aura_allies = {"immun": {"effraye": "Aura de courage"}}
        self.assertFalse(e.ability_check_spec("Force").desavantage)
        self.assertIn("effraye", e.ch.effets_actifs)

    def test_insaisissable(self):
        r = hero(cls="Roublard", level=18)
        self.assertTrue(r.elusive())
        self.assertFalse(hero("etourdi", cls="Roublard", level=18).elusive() or hero(cls="Roublard", level=17).elusive())


if __name__ == "__main__":
    unittest.main()
