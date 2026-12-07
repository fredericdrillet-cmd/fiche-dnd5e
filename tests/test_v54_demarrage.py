"""v54 : premier lancement — la fenêtre de choix d'édition (comparatif 2014 / 2024) s'ouvre seule, avant la
fenêtre principale ; elle présente espèces, classes et nombre de sous-classes, historiques, dons et sorts."""
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))

import qt_stub  # noqa: E402

qt_stub.install()

from core import editions as E  # noqa: E402
from core.data_loader import Database  # noqa: E402
from core.edition_overview import edition_overview  # noqa: E402

DB = Database(ROOT / "data")


class OverviewTests(unittest.TestCase):
    def test_2014(self):
        info = edition_overview(DB, E.MODE_2014)
        classes = dict(info["classes"])
        self.assertIn("Artificier", classes)
        self.assertGreaterEqual(len(classes), 13)
        self.assertGreater(classes["Magicien"], 4)        # suppléments : bien plus que 4 traditions
        self.assertGreater(info["especes"], 50)
        self.assertTrue(info["points"])

    def test_2024(self):
        info = edition_overview(DB, E.MODE_2024)
        classes = dict(info["classes"])
        self.assertNotIn("Artificier", classes)
        self.assertEqual(len(classes), 12)
        self.assertTrue(all(n == 4 for n in classes.values()), classes)
        self.assertEqual(info["especes"], 10)
        self.assertEqual(info["historiques"], 16)
        self.assertLess(info["sorts"], edition_overview(DB, E.MODE_2014)["sorts"])


class Win:
    def __init__(self, visible=True):
        self.db, self.settings, self.visible = DB, {"edition_defaut": "2024"}, visible

    def isVisible(self):
        return self.visible


class DialogTests(unittest.TestCase):
    def test_cartes_et_choix(self):
        from ui.rules_dialog import EditionChoiceDialog
        d = EditionChoiceDialog(None, DB, E.MODE_2024)
        self.assertEqual(set(d.buttons), {E.MODE_2014, E.MODE_2024})
        self.assertIsNone(d.choice)
        d._pick(E.MODE_2014)
        self.assertEqual(d.choice, E.MODE_2014)

    def test_ask_edition_parent(self):
        from ui import rules_dialog
        seen = []
        orig = rules_dialog.EditionChoiceDialog

        class Fake(orig):
            def __init__(self, parent, db, default):
                seen.append((parent, default))
                super().__init__(parent, db, default)

            def exec(self):
                self._pick(E.MODE_2024)
                return 1
        rules_dialog.EditionChoiceDialog = Fake
        try:
            win = Win()
            self.assertEqual(rules_dialog.ask_edition(win, None), E.MODE_2024)
            self.assertEqual(rules_dialog.ask_edition(win), E.MODE_2024)
        finally:
            rules_dialog.EditionChoiceDialog = orig
        self.assertEqual(seen, [(None, "2024"), (win, "2024")])


class StartupTests(unittest.TestCase):
    def _run(self, visible):
        from ui import creation_wizard as cw, rules_dialog
        calls = {}

        def fake_ask(win, *parent):
            calls["parent"] = parent
            return None                                   # annulé : rien d'autre ne s'ouvre
        orig_ask, orig_blur = rules_dialog.ask_edition, cw.BlurBackdrop
        rules_dialog.ask_edition = fake_ask
        cw.BlurBackdrop = lambda w: calls.setdefault("blur", True)
        try:
            self.assertFalse(cw.run_creation(Win(visible)))
        finally:
            rules_dialog.ask_edition, cw.BlurBackdrop = orig_ask, orig_blur
        return calls

    def test_fenetre_cachee_sans_parent(self):
        self.assertEqual(self._run(False)["parent"], (None,))

    def test_fenetre_visible_parent_principal(self):
        self.assertEqual(self._run(True)["parent"], ())

    def test_creation_avant_affichage(self):
        src = (ROOT / "ui" / "main_window.py").read_text(encoding="utf-8")
        self.assertLess(src.index("run_creation(win)"), src.index("    win.show()"))


if __name__ == "__main__":
    unittest.main()
