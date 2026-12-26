"""v81 : audit des douze sous-classes du Guerrier jusqu'au niveau 20 (règles 2014)."""
import unittest

from tests.test_v58_sous_classes import DB, acts, hero  # noqa: F401


def tile(e, tid):
    return next((t for t in e.turn_actions() if t["id"] == tid), None)


def fighter(sub, level=20, **k):
    e = hero("Guerrier", level, sub, **k)
    e.ch.edition = 2014
    e.ch.pv_actuels = e.hp_max()
    e.ensure_combat_started()
    return e


class ReprieveTests(unittest.TestCase):
    def drop(self, e):
        e.take_damage(e.hp_max())
        self.assertEqual(e.ch.pv_actuels, 0)
        self.assertIn("inconscient", e.ch.effets_actifs)

    def test_samurai_extra_turn(self):
        e, tid = fighter("Samouraï"), "classe:cap:force_avant_mort"
        self.assertFalse(tile(e, tid)["disponible"])          # rien à retarder tant qu'on est debout
        self.drop(e)
        self.assertFalse(tile(e, "commune:esquiver")["disponible"] if tile(e, "commune:esquiver") else False)
        e.ch.tour_action = True
        self.assertTrue(tile(e, tid)["disponible"])
        self.assertTrue(e.use_turn_action(tid)["ok"])
        self.assertNotIn("inconscient", e.ch.effets_actifs)
        self.assertFalse(e.ch.tour_action)
        self.assertTrue(tile(e, "classe:sursaut")["disponible"])
        e.take_damage(5)
        self.assertEqual(e.ch.mort_echecs, 1)
        self.assertNotIn("inconscient", e.ch.effets_actifs)
        end = tile(e, tid)
        self.assertEqual((end["type"], end["disponible"]), ("Gratuit", True))
        e.use_turn_action(tid)
        self.assertIn("inconscient", e.ch.effets_actifs)
        self.assertFalse(e.ch.stabilise)
        self.assertFalse(tile(e, tid)["disponible"])          # une fois par repos long

    def test_samurai_forgotten_turn_ends(self):
        e = fighter("Samouraï")
        self.drop(e)
        e.use_turn_action("classe:cap:force_avant_mort")
        e.start_turn()
        self.assertIn("inconscient", e.ch.effets_actifs)

    def test_martyr_until_next_turn_end(self):
        e = fighter("Chevalier de Sang")
        self.drop(e)
        self.assertTrue(e.use_turn_action("classe:cap:inexorable_martyr")["ok"])
        e.end_turn()                                          # tombé pendant son propre tour : pas encore fini
        self.assertTrue(e.fights_at_zero())
        blade = acts(e)["lame_sang"]
        self.assertFalse(blade.get("des_de_vie"))
        self.assertFalse(blade["cout"])
        e.start_turn()
        self.assertTrue(e.fights_at_zero())
        e.end_turn()
        self.assertIn("inconscient", e.ch.effets_actifs)
        self.assertTrue(e.ch.stabilise)


class FighterTilesTests(unittest.TestCase):
    def test_blood_smite(self):
        for level, dice in ((10, "1d8"), (18, "2d8")):
            a = acts(fighter("Chevalier de Sang", level))["chatiment_sang"]
            self.assertEqual((a["degats"], a["type"], a["attaque_arme"]), (dice, "Réaction", True))
        names = [t["nom"] for t in fighter("Chevalier de Sang").turn_actions()]
        self.assertEqual(names.count("Châtiment de sang"), 1)

    def test_war_magic_needs_a_spell(self):
        e = fighter("Chevalier Occulte", 7)
        tid = "classe:cap:magie_guerre"
        self.assertFalse(tile(e, tid)["disponible"])
        e.mark_per_turn("sort_action")
        self.assertFalse(tile(e, tid)["disponible"])          # niveau 7 : un sort mineur seulement
        e.cast_spell("Trait de feu", False)
        self.assertTrue(tile(e, tid)["disponible"])
        e = fighter("Chevalier Occulte", 18)
        e.cast_spell("Boule de feu", False)
        self.assertTrue(tile(e, tid)["disponible"])

    def test_arcane_charge(self):
        self.assertIsNone(tile(fighter("Chevalier Occulte", 14), "classe:cap:charge_arcanique"))
        e = fighter("Chevalier Occulte", 15)
        self.assertFalse(tile(e, "classe:cap:charge_arcanique")["disponible"])
        e.use_turn_action("classe:sursaut")
        self.assertTrue(tile(e, "classe:cap:charge_arcanique")["disponible"])
        self.assertTrue(e.use_turn_action("classe:cap:charge_arcanique")["ok"])
        self.assertFalse(tile(e, "classe:cap:charge_arcanique")["disponible"])

    def test_vigilant_defender(self):
        e = fighter("Cavalier")
        self.assertTrue(e.use_turn_action("reaction:opportunite")["ok"])
        self.assertFalse(e.ch.reaction_utilisee)
        e.ch.reaction_utilisee = "autre"
        self.assertTrue(tile(e, "reaction:opportunite")["disponible"])
        names = [t["nom"] for t in e.turn_actions()]
        self.assertNotIn("Défenseur vigilant", names)
        self.assertEqual(sum("interposition" in n or "protectrice" in n for n in names), 1)
        e = fighter("Cavalier", 17)
        e.use_turn_action("reaction:opportunite")
        self.assertFalse(tile(e, "reaction:opportunite")["disponible"])

    def test_guarded_mind(self):
        e = fighter("Soldat Psi")
        self.assertFalse(tile(e, "classe:psi_esprit")["disponible"])
        e.add_effect("effraye")
        self.assertTrue(e.use_turn_action("classe:psi_esprit")["ok"])
        self.assertNotIn("effraye", e.ch.effets_actifs)
        self.assertNotIn("Pouvoirs psioniques", [t["nom"] for t in e.turn_actions()])


if __name__ == "__main__":
    unittest.main()
