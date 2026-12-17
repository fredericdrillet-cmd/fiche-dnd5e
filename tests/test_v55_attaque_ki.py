"""v55 : Attaque alimentée par le ki (option de Tasha) grisée tant qu'aucun ki n'a été dépensé pendant l'action."""
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from core.data_loader import Database  # noqa: E402
from core.engine import Engine  # noqa: E402

DB = Database(ROOT / "data")


def monk():
    ch = Engine.new_character(DB)
    ch.classes = [{"nom": "Moine", "niveau": 5, "sous_classe": "", "pv_jets": []}]
    ch.regles_optionnelles = dict(ch.regles_optionnelles or {}, options_tasha=True)
    e = Engine(DB, ch)
    e.normalize()
    return e, ch


def tile(e, tid):
    return next(t for t in e.turn_actions() if t["id"] == tid)


class AttaqueKiTests(unittest.TestCase):
    def test_grisee_puis_ouverte_apres_ki_dans_l_action(self):
        e, ch = monk()
        e.start_combat()
        self.assertTrue(e.in_combat())
        t = tile(e, "classe:cap:attaque_ki")
        self.assertFalse(t["disponible"])
        self.assertIn("point de ki pendant votre action", t["raison"])
        res = e.use_turn_action("classe:cap:guerison_acceleree")         # 2 ki, action
        self.assertTrue(res.get("ok", True))
        self.assertTrue(tile(e, "classe:cap:attaque_ki")["disponible"])
        e.new_round()
        self.assertFalse(tile(e, "classe:cap:attaque_ki")["disponible"])

    def test_action_bonus_ne_compte_pas(self):
        e, ch = monk()
        e.start_combat()
        self.assertTrue(e.in_combat())
        e.use_turn_action("classe:defense_patiente")                    # ki en action bonus
        self.assertFalse(tile(e, "classe:cap:attaque_ki")["disponible"])

    def test_libre_hors_combat(self):
        e, _ch = monk()
        self.assertTrue(tile(e, "classe:cap:attaque_ki")["disponible"])


if __name__ == "__main__":
    unittest.main()
