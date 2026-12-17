"""v55 : dés lancés au lancement d'un sort en plus de l'attaque et des dégâts (retours de l'interface web)."""
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from core.data_loader import Database  # noqa: E402
from core.engine import Engine  # noqa: E402

DB = Database(ROOT / "data")


def engine(edition, classe="Magicien", niveau=20):
    ch = Engine.new_character(DB)
    ch.edition_mode = edition
    ch.classes = [{"nom": classe, "niveau": niveau, "sous_classe": "", "pv_jets": [], "edition": int(edition)}]
    e = Engine(DB, ch)
    e.normalize()
    return e


class JetsAnnexesTests(unittest.TestCase):
    def _jets(self, edition, nom, level=None):
        e = engine(edition)
        sp = e.db.find_spell(nom)
        self.assertIsNotNone(sp, nom)
        return [(s.title, s.formula) for s in e.cast_extra_rolls(sp, level or sp["niveau"], 15)]

    def test_arret_du_temps_les_deux_editions(self):
        for ed in ("2014", "2024"):
            self.assertEqual(self._jets(ed, "Arrêt du temps"), [("Arrêt du temps — tours consécutifs", "1d4+1")])

    def test_reincarnation_selon_l_edition(self):
        self.assertIn("1d100", self._jets("2014", "Réincarnation")[0][1])
        self.assertIn("1d10", self._jets("2024", "Réincarnation (2024)")[0][1])

    def test_eclaboussure_surclassee(self):
        jets = self._jets("2014", "Flèche de foudre", 5)
        self.assertEqual(jets[0][1], "4d8")

    def test_sorts_2024_corriges(self):
        v = DB.view_2024()
        er = v.find_spell("Éruption ensorcelée (2024)") or v.find_spell("Éruption ensorcelée")
        self.assertEqual((er.get("degats"), er.get("test")), ("1d8", "A"))
        fee = v.find_spell("Invocation de fée (2024)") or v.find_spell("Invocation de fée")
        self.assertEqual(fee.get("degats"), "3d12")


if __name__ == "__main__":
    unittest.main()
