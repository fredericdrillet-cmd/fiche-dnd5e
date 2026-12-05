"""v54 — retours de test : maîtrises d'outils au choix (historique, espèce) limitées et indiquées, ajout libre
réservé au Mode libre, pas de d20 d'outil dans l'assistant ; fenêtre des dés (hauteur ajustée) qui plantait au
premier affichage (test d'outil, initiative)."""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))

from core.data_loader import Database  # noqa: E402
from core.engine import Engine  # noqa: E402
from core.tools import parse_tool_text  # noqa: E402

DB = Database(ROOT / "data")


def mk(bg="Criminel", race="Nain des collines", cls="Moine", mode="2014") -> Engine:
    ch = Engine.new_character(DB)
    ch.edition_mode = mode
    ch.historique, ch.race = bg, race
    ch.classes = [{"nom": cls, "niveau": 1, "sous_classe": "", "pv_jets": [], "edition": int(mode)}]
    eng = Engine(DB, ch)
    eng.normalize()
    return eng


class ParseToolTextTests(unittest.TestCase):
    def test_fixes_et_choix(self):
        self.assertEqual(parse_tool_text("Véhicules (terrestres), un type de jeu au choix"),
                         [("fixe", "Véhicules terrestres"), ("choix", 1, ["jeu"], [], "un type de jeu au choix")])
        self.assertEqual(parse_tool_text("Intrument de navigation, véhicules(marin)")[1],
                         ("fixe", "Véhicules aquatiques"))

    def test_deux_au_choix_parmi(self):
        items = parse_tool_text("Deux au choix parmi matériel d'herboriste, d'empoisonneur et d'alchimiste")
        self.assertEqual(len(items), 1)
        _k, total, cats, named, _l = items[0]
        self.assertEqual(total, 2)
        self.assertEqual(named, ["matériel d'herboriste", "matériel d'empoisonneur", "matériel d'alchimiste"])
        _k, total, cats, named, _l = parse_tool_text(
            "Choisissez-en deux parmi un type de jeu, un instrument de musique et des outils de voleur")[0]
        self.assertEqual((total, cats, named), (2, ["instrument", "jeu"], ["outils de voleur"]))

    def test_textes_generiques_jamais_maitrises_tels_quels(self):
        for text in ("Choisissez un type d'outils d'artisan (voir chapitre 6)", "Instrument de musique",
                     "Au choix, un jeu ou un instrument de musique", "Outil d'artisan"):
            items = parse_tool_text(text)
            self.assertTrue(items and all(i[0] == "choix" for i in items), text)
        self.assertEqual(len(parse_tool_text(
            "Un instrument de musique ou un jeu de votre choix, probablement quelque chose d'originaire")), 1)

    def test_aucun_historique_ne_donne_un_outil_generique(self):
        for name in DB.backgrounds:
            for item in parse_tool_text(DB.backgrounds[name].get("outil_maitrise", "")):
                if item[0] == "fixe":
                    self.assertNotRegex(item[1].lower(), r"au choix|un type|choisissez|^instrument de musique$",
                                        name)


class ToolChoiceTests(unittest.TestCase):
    def test_choix_limites_et_comptes(self):
        e = mk()
        sets = {s["key"]: s for s in e.option_sets() if s["key"].startswith("outil:")}
        self.assertEqual(set(sets), {"outil:classe", "outil:jeu", "outil:espece"})
        self.assertEqual(set(sets["outil:espece"]["options"]),
                         {"Outils de forgeron", "Matériel de brasseur", "Outils de maçon"})
        self.assertEqual(e.tool_choices_missing(), 3)
        msgs = [m for m in e.missing_choices() if m["onglet"] == "caracteristiques" and "Outils" in str(m)]
        self.assertEqual(len(msgs), 3)
        e.set_class_option("outil:espece", 0, "Outils de maçon")
        e.set_class_option("outil:jeu", 0, "Jeu de dés")
        self.assertEqual(e.tool_choices_missing(), 1)
        src = {r["nom"]: r["source"] for r in e.tool_rows()}
        self.assertEqual(src["Outils de maçon"], "Espèce")
        self.assertEqual(src["Jeu de dés"], "Historique")

    def test_deux_outils_au_choix(self):
        e = mk(bg="Artisan de guilde", race="Autognome")
        sets = {s["key"]: s for s in e.option_sets() if s["key"].startswith("outil:")}
        self.assertEqual(sets["outil:espece"]["total"], 2)
        self.assertEqual(sets["outil:historique:0"]["total"], 1)
        self.assertNotIn("Un type d'outil d'artisan", [r["nom"] for r in e.tool_rows()])

    def test_sans_classe(self):
        e = mk()
        e.ch.classes = []
        self.assertTrue(any(s["key"] == "outil:jeu" for s in e.class_tool_option_sets()))


class UiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import qt_stub
        qt_stub.install()

    def test_ajout_libre_seulement_en_mode_libre(self):
        from ui.main_window import MainWindow
        win = MainWindow(DB)
        win.engine.ch = mk().ch
        win.engine.normalize()
        tab = next(t for t in vars(win).values() if type(t).__name__ == "SkillsTab") \
            if any(type(t).__name__ == "SkillsTab" for t in vars(win).values()) else None
        if tab is None:
            from ui.skills_tab import SkillsTab
            tab = SkillsTab(win, compact=True)
        win.settings["mode_libre"] = False
        tab.refresh()
        self.assertFalse(tab._free_tools())
        n = len(win.engine.ch.outils)
        tab._on_tool_add()
        self.assertEqual(len(win.engine.ch.outils), n)
        self.assertIn("Mode libre", tab.tool_free_note.text())
        win.settings["mode_libre"] = True
        self.assertTrue(tab._free_tools())

    def test_seule_l_initiative_lance_le_combat(self):
        """Attaquer, lancer un sort, utiliser un outil ou une action hors combat ne démarre pas le combat ; le
        bouton « Hors combat » lance l'initiative et démarre le combat."""
        import ui.combat_tab as CT
        import ui.dice_dialog as DD
        from ui.main_window import MainWindow
        win = MainWindow(DB)
        e = mk(bg="Criminel", cls="Magicien")
        e.ch.sorts["Magicien"] = [{"nom": "Projectile magique", "prepare": True}]
        e.ch.outils.append("Matériel de contrefaçon")
        win.engine.ch = e.ch
        win.engine.normalize()

        class Roll:
            critical, natural, total, dice = "", 12, 15, []
        olds = CT.roll_dice, CT.roll_damage_dialog, CT.ask_choice, DD.roll_dice
        CT.roll_dice = DD.roll_dice = lambda *a, **k: Roll()
        CT.roll_damage_dialog = lambda *a, **k: None
        CT.ask_choice = lambda w, t, m, opts, *a, **k: opts[0] if opts else None
        try:
            for tid in [t["id"] for t in win.engine.turn_actions()]:
                try:
                    win.combat_tab._on_turn_tile(tid)
                except Exception:                         # noqa: BLE001 — faux Qt : seul l'état de combat compte
                    pass
                self.assertFalse(win.engine.in_combat(), tid)
            win.combat_tab._on_combat_toggle()
            self.assertTrue(win.engine.in_combat())
            self.assertEqual(win.engine.ch.initiative_jet, 15)
        finally:
            CT.roll_dice, CT.roll_damage_dialog, CT.ask_choice, DD.roll_dice = olds

    def test_fenetre_des_ajuste_sa_hauteur(self):
        from ui import dice_dialog as DD
        self.assertTrue(callable(getattr(DD.DiceRollDialog, "_fit_height", None)))
        self.assertTrue(callable(DD.fit_dialog_height))


if __name__ == "__main__":
    unittest.main()
