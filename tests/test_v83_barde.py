"""v83 : audit des dix collèges bardiques jusqu'au niveau 20 (règles 2014)."""
import random
import unittest

from core import dice as D
from tests.test_v58_sous_classes import DB, hero


def bard(sub, level=20, fight=True, **k):
    e = hero("Barde", level, sub, **dict({"Charisme": 18, "Dextérité": 16, "Constitution": 14}, **k))
    e.ch.armes_cac = [{"nom": "Rapière"}]
    if fight:
        e.ensure_combat_started()
    return e


def act(e, aid):
    return next((a for a in e.class_actions() if a["id"] == "cap:" + aid), None)


class CollegeTests(unittest.TestCase):
    def test_faconde(self):
        e = bard("Collège de l'Éloquence", 3)
        self.assertEqual([e.skill_spec(n).d20_min for n in ("Persuasion", "Tromperie", "Intimidation")], [10, 10, 1])
        self.assertEqual(bard("Collège du Savoir", 3).skill_spec("Persuasion").d20_min, 1)

    def test_savoir_sans_doublon(self):
        e = bard("Collège du Savoir", 3)
        e.ch.competences["Arcanes"] = {"maitrise": True}
        opts = next(s for s in e.subclass_option_sets() if s["key"] == "savoir_competences")["options"]
        self.assertNotIn("Arcanes", opts)
        self.assertIn("Nature", opts)
        e.ch.options_classe["savoir_competences"] = ["Arcanes"]
        opts = next(s for s in e.subclass_option_sets() if s["key"] == "savoir_competences")["options"]
        self.assertIn("Arcanes", opts)

    def test_secrets_sans_doublon(self):
        e = bard("Collège du Savoir", 10)
        e.ch.sorts["Barde"] = [{"nom": "Confusion"}]
        opts = next(s for s in e.build_option_sets() if s["key"] == "secrets_magiques")["options"]
        self.assertNotIn("Confusion", opts)
        self.assertIn("Boule de feu", opts)

    def test_moulinet(self):
        e = bard("Collège des Épées", 3)
        base = e.speed()
        e.ch.tour_attaques = 1
        self.assertEqual(e.speed(), base + 3)
        self.assertFalse([o for o in e.on_hit_options(e.ch.armes_cac[0]) if o["key"].endswith(":d6")])

    def test_moulinet_de_maitre(self):
        e = bard("Collège des Épées", 14)
        e.set_resource_used("inspiration", 9)             # toute l'inspiration dépensée
        spent = e.resource_used("inspiration")
        opts = e.on_hit_options(e.ch.armes_cac[0])
        free = [o for o in opts if o["key"].endswith(":d6")]
        self.assertEqual([o["dice"] for o in free], ["1d6"] * 3)
        got = e.apply_on_hit(opts, ["cap:fioriture_defensive:d6"])
        self.assertEqual([d for _l, d in got], ["1d6"])
        self.assertTrue(e.last_on_hit_fx[0]["ca"])
        self.assertEqual(e.resource_used("inspiration"), spent)
        self.assertFalse([o for o in e.on_hit_options(e.ch.armes_cac[0]) if o.get("groupe") == "fioriture"])

    def test_magie_guerriere(self):
        e = bard("Collège de la Vaillance", 14)
        a = act(e, "magie_guerriere")
        self.assertFalse(a["disponible"])
        e.mark_per_turn("mineur_action")
        self.assertTrue(act(e, "magie_guerriere")["disponible"])
        self.assertIsNone(act(e, "inspiration_combat"))

    def test_hymne_et_contre_charme(self):
        e = bard("Collège du Savoir", 6)
        e.receive_bardic(8, "commandants")
        self.assertIn("Hymne de ralliement", e.advantages_against(e.save_spec("Sagesse"), ["charme"]))
        self.assertNotIn("Hymne de ralliement", e.advantages_against(e.save_spec("Sagesse"), ["paralyse"]))
        e.add_effect("contre_charme")
        self.assertIn("Contre-charme", e.advantages_against(e.save_spec("Sagesse"), ["effraye"]))

    def test_discorde(self):
        e = bard("Collège de la Discorde", 10)
        self.assertEqual(e.damage_die_min("Dégâts — Murmures dissonants", "psychique"), 2)
        self.assertEqual(e.damage_die_min("Dégâts — Murmures dissonants", "feu"), 1)
        self.assertEqual(e.damage_die_min("Dégâts — Rapière", "tonnerre"), 1)
        self.assertEqual((e.pierces("Fracassement"), bard("Collège de la Discorde", 9).pierces("Fracassement")), ("tonnerre", ""))
        spec = D.DamageSpec("x", "40d6", de_min=2)
        self.assertEqual(min(v for _f, v, _s in D.roll_damage(spec, random.Random(1)).dice), 2)
        self.assertEqual(e.action_save(act(e, "onde_choc_acoustique"))["carac"], "Force")

    def test_emplacement_minimal(self):
        for sub, aid, low in (("Collège de la Discorde", "crescendo_destructeur", 5), ("Collège de la Création", "representation_animee", 3),
                              ("Collège de la Création", "representation_creation", 2), ("Collège de l'Éloquence", "discours_universel", 1)):
            e = bard(sub, 14)
            self.assertTrue(e.use_class_action("cap:" + aid)["ok"])
            e.start_turn()
            self.assertTrue(e.use_class_action("cap:" + aid)["ok"], aid)
            self.assertEqual([i + 1 for i, n in enumerate(e.ch.emplacements_utilises) if n], [low], aid)
        e = bard("Collège de la Discorde", 14)
        e.use_class_action("cap:crescendo_destructeur")
        e.ch.emplacements_utilises = [0, 0, 0, 0] + [9] * (len(e.ch.emplacements_utilises) - 4)
        self.assertFalse(act(e, "crescendo_destructeur")["disponible"])

    def test_esprits(self):
        e = bard("Collège des Esprits", 6)
        self.assertIn("Assistance", [g["nom"] for g in e.granted_spells()])
        self.assertEqual(e.spell_values("Murmures dissonants")["degats"], "4d6")
        self.assertIn("d6", e.spell_values("Soins")["soins"])
        self.assertEqual(bard("Collège des Esprits", 5).spell_values("Murmures dissonants")["degats"], "3d6")
        opts = next(s for s in e.build_option_sets() if s["key"] == "seance_spirituelle")["options"]
        self.assertIn("Clairvoyance", opts)
        self.assertNotIn("Boule de feu", opts)
        self.assertFalse([n for n in opts if DB.find_spell(n)["niveau"] > 3])
        e.ch.options_classe["seance_spirituelle"] = ["Clairvoyance"]
        self.assertIn("Clairvoyance", [g["nom"] for g in e.granted_spells()])

    def test_seduction(self):
        e = bard("Collège de la Séduction", 14)
        self.assertFalse(act(e, "manteau_injonction")["disponible"])
        self.assertTrue(e.use_class_action("cap:manteau_majeste")["ok"])
        self.assertIn("manteau_majeste", e.ch.effets_actifs)
        e.start_turn()
        self.assertTrue(act(e, "manteau_injonction")["disponible"])
        self.assertTrue(e.use_class_action("cap:majeste_inebranlable")["ok"])
        self.assertEqual(e.effect_rounds("majeste_inebranlable"), 10)


if __name__ == "__main__":
    unittest.main()
