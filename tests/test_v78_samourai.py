"""v78 : Esprit combatif (samouraï) donne vraiment l'avantage et ses PV temporaires ; effets « jusqu'à la fin du tour »."""
import unittest

from tests.test_v78_auras import hero


def samurai(level):
    e = hero()
    e.ch.classes = [dict(e.ch.classes[0], nom="Guerrier", niveau=level, sous_classe="Samouraï")]
    e.ch.armes_cac = [{"nom": "Épée longue"}]
    e.start_combat() if hasattr(e, "start_combat") else None
    return e


class Samourai(unittest.TestCase):
    def test_esprit_combatif(self):
        for level, pv in ((3, 5), (10, 10), (15, 15)):
            e = samurai(level)
            e.use_class_action("cap:esprit_combatif")
            self.assertEqual(e.ch.pv_temporaires, pv)
            self.assertIn("Esprit combatif", str(e.attack_mods()["avantage"]))
            e.end_turn()
            self.assertEqual(e.attack_mods()["avantage"], [])
            self.assertEqual(e.ch.pv_temporaires, pv)

    def test_fin_du_tour(self):
        e = samurai(5)
        base = e.speed()
        for k in ("zephyr_elan", "celerite_alliee"):
            e.add_effect(k)
            self.assertGreater(e.speed(), base)
            e.end_turn()
            self.assertEqual(e.speed(), base)


if __name__ == "__main__":
    unittest.main()
