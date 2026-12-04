"""v54 — Rituels (2014 / 2024), sorts longs et non préparés, état « En combat » visible, repos qui terminent le
combat, bilan et déroulé du combat."""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))

from core.data_loader import Database  # noqa: E402
from core.engine import Engine  # noqa: E402

DB = Database(ROOT / "data")
DETECT, IDENT, SHIELD = "Détection de la magie", "Identification", "Bouclier"


def sheet(cls: str, ed: int, lvl: int = 5, sub: str = "", spells=None) -> Engine:
    ch = Engine.new_character(DB)
    ch.edition_mode = str(ed)
    ch.scores_achat.update({a: 14 for a in ("Intelligence", "Sagesse", "Charisme")})
    ch.classes = [{"nom": cls, "niveau": lvl, "sous_classe": sub, "pv_jets": [], "edition": ed}]
    eng = Engine(DB, ch)
    eng.normalize()
    if spells is not None:
        ch.sorts[cls] = [{"nom": n, "prepare": p} for n, p in spells]
    return eng


class RitualRulesTests(unittest.TestCase):
    def test_qui_peut(self):
        cases = [("Magicien", 2014, False, True, True), ("Magicien", 2024, False, True, True),
                 ("Clerc", 2014, True, True, False), ("Clerc", 2014, False, False, False),
                 ("Druide", 2014, True, True, False), ("Barde", 2014, False, True, False),
                 ("Ensorceleur", 2014, True, False, False), ("Occultiste", 2014, True, False, False),
                 ("Paladin", 2014, True, False, False), ("Ensorceleur", 2024, True, True, False),
                 ("Rôdeur", 2024, True, True, False), ("Paladin", 2024, False, False, False)]
        for cls, ed, prep, possible, alone in cases:
            with self.subTest(cls=cls, ed=ed, prep=prep):
                e = sheet(cls, ed, spells=[(DETECT, prep)])
                ab = e.ritual_ability(DETECT)
                self.assertEqual(ab["possible"], possible)
                self.assertEqual(ab["seul"], alone)

    def test_pas_rituel(self):
        e = sheet("Magicien", 2014, spells=[(SHIELD, True)])
        self.assertFalse(e.ritual_ability(SHIELD)["possible"])

    def test_modes_hors_combat(self):
        e = sheet("Clerc", 2014, spells=[(DETECT, True)])
        m = e.cast_modes(DETECT)
        self.assertTrue(m["rituel"] and m["emplacement"])
        e = sheet("Magicien", 2014, spells=[(DETECT, False)])
        m = e.cast_modes(DETECT)
        self.assertTrue(m["rituel"])
        self.assertFalse(m["emplacement"])                # grimoire non préparé : rituel seulement

    def test_modes_en_combat(self):
        e = sheet("Clerc", 2014, spells=[(DETECT, True), (IDENT, True)])
        e.start_combat()
        m = e.cast_modes(DETECT)
        self.assertFalse(m["rituel"])
        self.assertTrue(m["emplacement"])
        self.assertIn("emplacement", m["note"])
        m = e.cast_modes(IDENT)                           # 1 minute : impossible en combat
        self.assertFalse(m["emplacement"] or m["rituel"])
        self.assertIn("1 minute", m["raison"])
        w = sheet("Magicien", 2014, spells=[(DETECT, False)])
        w.start_combat()
        self.assertIn("rituel uniquement", w.cast_modes(DETECT)["raison"])

    def test_sort_long_non_rituel(self):
        e = sheet("Clerc", 2014, spells=[("Animation des morts", True)])
        e.start_combat()
        self.assertIn("impossible en combat", e.cast_modes("Animation des morts")["raison"])

    def test_non_prepare(self):
        e = sheet("Clerc", 2014, spells=[(SHIELD, False), ("Bénédiction", False)])
        self.assertIn("pas préparé", e.cast_modes("Bénédiction")["raison"])
        e = sheet("Ensorceleur", 2014, spells=[("Bouclier", False)])      # lanceur « connu » : toujours prêt
        self.assertEqual(e.cast_modes(SHIELD)["raison"], "")

    def test_lancer_en_rituel(self):
        e = sheet("Clerc", 2014, spells=[(DETECT, True)])
        before = list(e.ch.emplacements_utilises)
        res = e.cast_spell(DETECT, ritual="rituel")
        self.assertTrue(res["ok"])
        self.assertIsNone(res["emplacement"])
        self.assertEqual(res["niveau"], 1)
        self.assertEqual(e.ch.emplacements_utilises, before)
        self.assertIn("rituel", res["message"])
        self.assertEqual(e.ch.concentration, DETECT)
        self.assertTrue(any(x["texte"] == "Sort lancé : {} (rituel)".format(DETECT) for x in e.ch.journal))
        e.start_combat()
        self.assertFalse(e.cast_spell(DETECT, ritual="rituel")["ok"])

    def test_journal_niveau_emplacement(self):
        e = sheet("Clerc", 2014, spells=[(DETECT, True)])
        e.cast_spell(DETECT)
        self.assertEqual(e.ch.journal[0]["texte"], "Sort lancé : {} (emplacement de niveau 1)".format(DETECT))

    def test_grimoire_eveille(self):
        e = sheet("Magicien", 2014, 3, "Ordre des scribes", spells=[(DETECT, False)])
        self.assertEqual(e.quick_ritual_left(), 1)
        e.start_combat()
        m = e.cast_modes(DETECT)
        self.assertTrue(m["rituel_rapide"])
        self.assertEqual(m["raison"], "")
        self.assertTrue(e.cast_spell(DETECT, ritual="rituel_rapide")["ok"])
        self.assertEqual(e.quick_ritual_left(), 0)
        self.assertIn("rituel uniquement", e.cast_modes(DETECT)["raison"])


class CombatStateTests(unittest.TestCase):
    def test_initiative_demarre(self):
        e = sheet("Guerrier", 2014)
        self.assertFalse(e.in_combat())
        e.record_initiative(14)
        self.assertTrue(e.in_combat())
        e.count_round()
        self.assertEqual(e.combat_round(), 1)

    def test_repos_termine(self):
        for rest in ("do_short_rest", "do_long_rest"):
            e = sheet("Guerrier", 2014)
            e.start_combat()
            getattr(e, rest)()
            self.assertFalse(e.in_combat(), rest)

    def test_bilan_chronologique(self):
        e = sheet("Guerrier", 2014)
        e.log("avant")
        e.record_initiative(15)
        e.count_round()
        e.record_roll("Attaque Épée longue", "attaque", 18, "d20 = 20 (critique)")
        e.record_roll("Dégâts Épée longue", "degats", 12, "2d8+3")
        e.log("Dégâts : −7 PV (40 → 33)")
        rep = e.combat_report()
        self.assertEqual(rep["rounds"], 1)
        self.assertNotIn("avant", rep["deroule"])
        self.assertEqual(rep["deroule"][0], "Initiative : 15")
        self.assertTrue(rep["deroule"][2].startswith("🎲 Attaque Épée longue"))
        self.assertTrue(rep["deroule"][3].startswith("🎲 Dégâts Épée longue"))
        self.assertIn("Dégâts reçus : 7 PV", rep["resume"])
        self.assertIn("Jets d'attaque : 1 (dont 1 critique)", rep["resume"])
        self.assertIn("Dégâts lancés : 12", rep["resume"])

    def test_tuile_sans_emplacement_hors_combat(self):
        e = sheet("Clerc", 2014, 1, spells=[(DETECT, True)])
        e.ch.emplacements_utilises = [9] * 9
        tile = next(t for t in e.turn_actions() if t["id"] == "sort:" + DETECT)
        self.assertTrue(tile["disponible"])               # rituel possible
        e.start_combat()
        tile = next(t for t in e.turn_actions() if t["id"] == "sort:" + DETECT)
        self.assertFalse(tile["disponible"])


class UiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import qt_stub
        qt_stub.install()

    def _win(self, eng):
        from ui.main_window import MainWindow
        win = MainWindow(DB)
        win.engine.ch = eng.ch
        win.engine.normalize()
        return win

    def test_choix_rituel(self):
        import ui.spell_flow as SF
        eng = sheet("Clerc", 2014, spells=[(DETECT, True)])
        win = self._win(eng)
        asked = []
        old = SF.ask_choice
        SF.ask_choice = lambda w, t, m, opts: asked.append(opts) or opts[0]
        try:
            self.assertEqual(SF.ask_cast_mode(win, win.engine, DETECT), "rituel")
            win.engine.start_combat()
            self.assertEqual(SF.ask_cast_mode(win, win.engine, DETECT), "")   # combat : emplacement d'office
        finally:
            SF.ask_choice = old
        self.assertEqual(len(asked), 1)

    def test_bascule_et_badge(self):
        eng = sheet("Guerrier", 2014)
        win = self._win(eng)
        tab = win.combat_tab
        tab.update_combat_state()
        self.assertIn("Hors combat", tab.combat_btn.text())
        win.engine.record_initiative(10)
        tab.update_combat_state()
        self.assertIn("En combat", tab.combat_btn.text())
        self.assertIn("En combat", win.combat_badge.text())

    def test_repos_en_combat(self):
        import ui.dialogs as DL
        import ui.combat_report as CR
        from ui.rest_dialog import run_rest
        eng = sheet("Guerrier", 2014)
        win = self._win(eng)
        win.engine.start_combat()
        old = DL.ask_yes_no
        DL.ask_yes_no = lambda *a, **k: False
        try:
            self.assertFalse(run_rest(win, "court"))
        finally:
            DL.ask_yes_no = old
        self.assertTrue(win.engine.in_combat())
        shown = []
        old_y, old_r = DL.ask_yes_no, CR.show_combat_report
        DL.ask_yes_no = lambda *a, **k: True
        CR.show_combat_report = lambda w, rep, lines: shown.append(rep)
        try:
            run_rest(win, "court")
        finally:
            DL.ask_yes_no, CR.show_combat_report = old_y, old_r
        self.assertEqual(len(shown), 1)
        self.assertFalse(win.engine.in_combat())

    def test_grimoire_filtre_prepares(self):
        from ui.main_window import MainWindow
        win = MainWindow(DB)
        win.ch.classes = [{"nom": "Magicien", "niveau": 3, "sous_classe": "", "pv_jets": []}]
        win.ch.sorts["Magicien"] = [{"nom": DETECT, "prepare": False}, {"nom": SHIELD, "prepare": False}]
        win.changed()
        tab = win.magic_tab
        tab.select_class("Magicien")
        tab.prepared_only.setChecked(True)
        tab.refresh()
        names = [r["nom"] for r in tab._chosen_rows if not r.get("separator")]
        self.assertIn(DETECT, names)                      # rituel du grimoire : toujours visible
        self.assertNotIn(SHIELD, names)

    def test_texte_bilan(self):
        from ui.combat_report import report_text
        text = report_text({"rounds": 2, "resume": ["PV : 10 au début → 5 à la fin (max 10)"],
                            "deroule": ["Initiative : 12", "🎲 Attaque : 15"]}, ["Combat terminé."])
        self.assertIn("2 rounds", text)
        self.assertIn("Déroulé", text)
        self.assertNotIn("• Combat terminé.", text)


if __name__ == "__main__":
    unittest.main()
