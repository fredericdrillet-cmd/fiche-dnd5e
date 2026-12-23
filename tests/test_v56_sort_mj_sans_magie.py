"""Sort accordé par le MJ à un personnage sans magie : maîtrise seule à l'attaque, DD 8 + maîtrise (erreur avant)."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from core.data_loader import Database  # noqa: E402
from core.engine import Engine  # noqa: E402


class SortMjSansMagieTests(unittest.TestCase):
    def test_tous_les_sorts_ont_une_resolution(self):
        db = Database(Path(__file__).resolve().parents[1] / "data")
        ch = Engine.new_character(db)
        ch.classes = [{"nom": "Guerrier", "niveau": 5, "sous_classe": "", "pv_jets": []}]
        eng = Engine(db, ch)
        eng.normalize()
        self.assertEqual(eng.casters(), [])
        for sp in db.spells.values():
            res = eng.spell_resolution(sp["nom"])
            self.assertEqual(res["dd"], 8 + eng.prof, sp["nom"])
            if sp.get("test") in ("A", "AC"):
                self.assertEqual(res["attaque"].flat, eng.prof, sp["nom"])


if __name__ == "__main__":
    unittest.main()
