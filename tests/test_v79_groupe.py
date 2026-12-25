"""v79 — les cinq personnages de la table (2014) : artilleur, quatre éléments, vengeance, Grand Ancien, draconique."""
import unittest

from core.class_tiles_mains import tiles
from core.engine import Engine
from tests.test_v58_sous_classes import DB, acts, hero


def sub(cls, word):
    return next(n for n in (x if isinstance(x, str) else x["nom"] for x in DB.classes[cls]["sous_classes"]) if word in n.lower())


class ArtilleurTests(unittest.TestCase):
    def of(self, lvl):
        return hero("Artificier", lvl, sub("Artificier", "artilleur"), Intelligence=18)

    def test_arme_a_feu_arcanique(self):
        e4, e5 = self.of(4), self.of(5)
        self.assertEqual(e4.spell_values("Fracassement")["degats"], "3d8")
        self.assertEqual(e5.spell_values("Fracassement")["degats"], "4d8")     # +1d8, une seule fois
        self.assertEqual(e5.cantrip_stats("Trait de feu")["degats"].count("1d8"), 1)
        self.assertEqual(e5.spell_values("Projectile magique")["des_bonus"], [])   # pas un sort d'artificier

    def test_un_seul_rayon(self):
        f = self.of(5).spell_resolution("Rayon ardent")
        self.assertEqual((f["rayons"], f["rayon_degats"].formula), (3, "2d6"))
        self.assertIn("1d8", f["rayon_premier"].formula)

    def test_stockage(self):
        e = self.of(11)
        names = acts(e)["stockage_sort"]["sorts_libres"]
        self.assertIn("Toile d'araignée", names)           # jamais préparé
        self.assertIn("Fracassement", names)               # sort d'artilleur
        self.assertNotIn("Boule de feu", names)
        self.assertNotIn("Bouclier", names)                # une réaction
        e.tile_choice = "Toile d'araignée"
        self.assertTrue(e.use_turn_action("classe:cap:stockage_sort")["ok"])
        self.assertEqual(acts(Engine(DB, e.ch))["stockage_sort"]["sorts_libres"], ["Toile d'araignée"])
        e.long_rest()
        self.assertGreater(len(acts(Engine(DB, e.ch))["stockage_sort"]["sorts_libres"]), 20)


class AutresTests(unittest.TestCase):
    def test_fouet_de_l_onde_est_une_action(self):
        self.assertEqual(next(t for t in tiles() if t["id"].endswith("fouet_onde"))["type"], "Action")

    def test_ame_vengeresse(self):
        s = sub("Paladin", "vengeance")
        self.assertFalse(hero("Paladin", 14, s).vengeful_soul())
        e = hero("Paladin", 15, s)
        self.assertTrue(e.vengeful_soul())
        self.assertIn("Âme vengeresse", e.reactions()[0]["effet"])

    def test_bouclier_mental(self):
        s = sub("Occultiste", "ancien")
        self.assertFalse(hero("Occultiste", 9, s).reflects_psychic())
        self.assertTrue(hero("Occultiste", 10, s).reflects_psychic())

    def test_sorts_du_protecteur(self):
        """2014 : la liste étendue s'ajoute aux sorts à apprendre, selon le niveau, sans être offerte."""
        e = hero("Occultiste", 1, "Le Grand Ancien")
        self.assertTrue(e.can_learn("Occultiste", "Murmures dissonants"))
        self.assertFalse(e.can_learn("Occultiste", "Force fantasmagorique"))
        self.assertNotIn("Murmures dissonants", e.known_spell_names())
        e = hero("Occultiste", 9, "Le Grand Ancien")
        self.assertTrue(all(e.can_learn("Occultiste", n) for n in e.patron_spells("Occultiste")))
        self.assertFalse(hero("Occultiste", 9, "Le Fiélon").can_learn("Occultiste", "Murmures dissonants"))
        self.assertTrue(hero("Occultiste", 9, "Le Fiélon").can_learn("Occultiste", "Boule de feu"))
        for s in DB.classes["Occultiste"]["sous_classes"]:   # chaque nom existe
            self.assertEqual([n for n in s.get("sorts_domaine") or [] if not DB.find_spell(n)], [], s["nom"])

    def test_affinite_elementaire(self):
        e = hero("Ensorceleur", 6, sub("Ensorceleur", "dracon"))
        e.ch.ascendance_ensorceleur = "Rouge"
        e = Engine(DB, e.ch)
        self.assertEqual(e.elemental_affinity_type(), "feu")
        self.assertTrue(e.use_class_action("cap:affinite_elementaire")["ok"])
        self.assertIn("resist_feu", e.ch.effets_actifs)

    def test_canon_explosif(self):
        for lvl, dice in ((8, "2d8"), (9, "3d8")):
            e = hero("Artificier", lvl, sub("Artificier", "artilleur"))
            row = e.entity_sheet(e.cannon_create("Baliste de force")[0])["actions"][0]
            self.assertEqual(row["damage_dice"], dice)
            self.assertIn(dice, row["description"])

    def test_2024(self):
        a = acts(hero("Ensorceleur", 7, "Sorcellerie draconique", 2024))
        self.assertEqual(sum(1 for x in a.values() if x["nom"].startswith("Sorcellerie innée (2")), 1)
        self.assertNotIn("maitre_occulte", acts(hero("Occultiste", 20, "Protecteur Grand Ancien", 2024)))
        self.assertIn("maitre_occulte", acts(hero("Occultiste", 20, sub("Occultiste", "ancien"))))
        m = acts(hero("Moine", 5, "Credo des Éléments", 2024))
        self.assertEqual((m["defense_patiente_libre"]["effet"], m["pas_du_vent_libre"]["effet"]), ("desengagement", "foncer"))


if __name__ == "__main__":
    unittest.main()
