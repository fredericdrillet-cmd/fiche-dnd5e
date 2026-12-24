"""Tests v65 : Métamorphose reçue d'un autre lanceur, et version 2024 du sort."""
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "tests")]
import qt_stub  # noqa: E402

qt_stub.install()

from test_v12_wildshape import moon  # noqa: E402


class PolymorphTests(unittest.TestCase):
    def test_received(self):
        eng = moon()
        eng.ch.concentration = "Métamorphose"             # il en maintient une lui-même, sur quelqu'un d'autre
        pv = eng.ch.pv_actuels
        self.assertIn("Loup", eng.receive_polymorph("Loup", "x|Lia"))
        self.assertEqual((eng.ch.forme_active, eng.ch.forme_type), ("Loup", "metamorphose"))
        self.assertRaises(ValueError, eng.receive_polymorph, "Ours brun", "x|Lia")
        eng.end_form()
        self.assertEqual((eng.ch.forme_active, eng.ch.concentration, eng.ch.pv_actuels), ("", "Métamorphose", pv))
        self.assertRaises(ValueError, eng.receive_polymorph, "Tarasque", "x|Lia")

    def test_own_concentration_leaves_received_form(self):
        eng = moon()
        eng.ch.concentration = "Métamorphose"
        eng.receive_polymorph("Loup", "x|Lia")
        eng.break_concentration()
        self.assertEqual(eng.ch.forme_active, "Loup")

    def test_own_2024(self):
        eng = moon()
        eng.ch.concentration, eng.ch.forme_active, eng.ch.forme_type = "Métamorphose (2024)", "Loup", "metamorphose"
        eng.break_concentration()
        self.assertEqual(eng.ch.forme_active, "")
        self.assertFalse(eng.is_polymorph("Métamorphose de groupe"))


if __name__ == "__main__":
    unittest.main()
