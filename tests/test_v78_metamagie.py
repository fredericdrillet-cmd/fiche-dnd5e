"""v78 : métamagie armée, nombre de cibles des sorts, durées des sorts de 2024."""
import unittest

from core.durations import parse_rounds
from core.metamagic import spell_targets
from tests.test_v77_effets_objets import DB, make


def sorcerer(*options, level=9, edition=2014):
    e = make()
    e.ch.classes = [{"nom": "Ensorceleur", "niveau": level, "sous_classe": "", "edition": edition}]
    e.ch.options_classe = {"metamagie": list(options)}
    return e


class MetamagicTest(unittest.TestCase):
    def cast(self, e, spell, level=0, zone=False):
        return e.begin_metamagic(DB.find_spell(spell), level, zone)

    def test_armed_then_spent_by_the_spell(self):
        e = sorcerer("Sort distant")
        e.arm_metamagic("distant")
        self.assertEqual(e.sorcery_points()[0], 9)
        self.cast(e, "Trait de feu")
        self.assertEqual(e.sorcery_points()[0], 8)
        self.assertEqual(e.metamagic_running("Trait de feu"), {"distant": 1})
        self.assertEqual(e.metamagic_armed(), {})
        self.cast(e, "Rayon de givre")
        self.assertEqual(e.metamagic_running("Trait de feu"), {})

    def test_second_click_puts_it_away(self):
        e = sorcerer("Sort distant")
        e.arm_metamagic("distant")
        self.assertIn("rangé", e.arm_metamagic("distant"))
        self.assertEqual((e.metamagic_armed(), e.sorcery_points()[0]), ({}, 9))

    def test_unfit_option_waits(self):
        e = sorcerer("Sort jumeau")
        e.arm_metamagic("jumeau")
        self.assertIn("gardé", self.cast(e, "Boule de feu", 3, True)[0])
        self.assertEqual((e.metamagic_armed(), e.sorcery_points()[0]), ({"jumeau": 1}, 9))

    def test_twin_costs_the_spell_level(self):
        for spell, level, left in (("Immobilisation de personne", 2, 7), ("Rayon de givre", 0, 8), ("Hâte", 3, 6)):
            e = sorcerer("Sort jumeau")
            e.arm_metamagic("jumeau")
            self.cast(e, spell, level)
            self.assertEqual(e.sorcery_points()[0], left, spell)

    def test_one_option_except_empowered(self):
        e = sorcerer("Sort distant", "Sort étendu", "Sort amplifié")
        for k in ("distant", "renforce", "etendu"):
            e.arm_metamagic(k)
        self.assertEqual(set(e.metamagic_armed()), {"renforce", "etendu"})

    def test_too_few_points(self):
        e = sorcerer("Sort intensifié")
        e.set_resource_used("sorcellerie", 7)
        with self.assertRaises(ValueError):
            e.arm_metamagic("intensifie")

    def test_extended_doubles(self):
        e = sorcerer("Sort étendu")
        e.arm_metamagic("etendu")
        self.cast(e, "Hâte", 3)
        self.assertEqual(e.spell_rounds(DB.find_spell("Hâte")), 20)


class SpellDataTest(unittest.TestCase):
    def test_targets(self):
        for name, level, n in (("Fléau", 1, 3), ("Fléau", 3, 5), ("Charme-personne", 3, 3), ("Bannissement", 6, 3),
                               ("Boule de feu", 5, 1), ("Création de nourriture et d'eau", 3, 1)):
            self.assertEqual(spell_targets(DB.find_spell(name), level), n, name)

    def test_every_2024_concentration_spell_has_a_duration(self):
        none = [n for n, s in DB.spells.items() if s.get("concentration") and n.endswith("(2024)") and not parse_rounds(s["duree"])]
        self.assertEqual(none, [])
        self.assertEqual(parse_rounds(DB.find_spell("Immobilisation de personne (2024)")["duree"]), 10)
        self.assertEqual(parse_rounds(DB.find_spell("Invocation d'animaux (2024)")["duree"]), 100)


class NombreDeCibles(unittest.TestCase):
    def test_autant_de_creatures_que_le_texte_le_dit(self):
        from core.metamagic import ANY_NUMBER, spell_targets
        for nom, n in (("Parole divine", ANY_NUMBER), ("Parole divine (2024)", ANY_NUMBER), ("Compulsion", ANY_NUMBER),
                       ("Mot de radiance", ANY_NUMBER), ("Coup de tonnerre", ANY_NUMBER), ("Hurlement psychique", 10),
                       ("Dispersion", 5), ("Lien d'essence", 2), ("Aspersion d'acide", 2), ("Marche sur l'eau", 10),
                       ("Marche sur le vent", 11), ("Chaîne d'éclairs", 4), ("Chaîne d'éclairs (2024)", 4),
                       ("Animation des morts", 1), ("Bouclier de la foi", 1), ("Fou rire de Tasha", 1), ("Mot de guérison", 1),
                       ("Ennemis à foison", 1), ("Immobilisation de personne", 1)):
            sp = DB.find_spell(nom)
            self.assertIsNotNone(sp, nom)
            self.assertEqual(spell_targets(sp, int(sp["niveau"])), n, nom)
        self.assertEqual(spell_targets(DB.find_spell("Chaîne d'éclairs"), 8), 6)


class LamePortee(unittest.TestCase):
    def test_l_attaque_du_sort(self):
        """Lame retentissante : l'attaque reste possible une fois l'action dépensée, sans ouvrir l'Attaque supplémentaire."""
        e = make()
        e.ch.combat_etat = {"round": 1}
        e.ch.armes_cac = [{"nom": "Épée longue"}]
        e.ch.tour_action, e.ch.tour_attaques = True, 0
        ok = lambda: next(t for t in e.turn_actions() if t["id"] == "arme:armes_cac:0")["disponible"]
        self.assertFalse(ok())
        e.ch.etat_classe["sort_impact"] = {"sort": "Lame retentissante", "lame": "prete"}
        self.assertTrue(ok())
        self.assertTrue(e.use_turn_action("arme:armes_cac:0")["ok"])
        self.assertEqual((e.ch.tour_attaques, ok()), (0, False))
        e.new_round()
        self.assertNotIn("sort_impact", e.ch.etat_classe)

if __name__ == "__main__":
    unittest.main()
