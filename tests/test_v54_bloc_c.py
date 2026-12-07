"""v54 — Bloc C de la vérification (spécifique 2024) : noms des bottes d'arme (Enchaînement, Écorchure), Coup double
dans l'action Attaquer, attaque d'Enchaînement, équipement de départ 2024 (options A / B / C, objets au choix, or
fixe, boutique), sorts du Cercle de la Lune 2024."""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))

from core import rules as R  # noqa: E402
from core.data_loader import Database  # noqa: E402
from core.engine import Engine  # noqa: E402

DB = Database(ROOT / "data")


def mk(cls="Guerrier", mode="2024", bg="", level=1, sub="", feats=(), **scores) -> Engine:
    ch = Engine.new_character(DB)
    ch.edition_mode = mode
    ch.classes = [{"nom": cls, "niveau": level, "sous_classe": sub, "pv_jets": [], "edition": int(mode)}]
    ch.methode = "manuel"
    ch.scores_manuel = {a: 10 for a in R.ABILITIES}
    ch.scores_manuel.update(scores or {"Force": 16, "Dextérité": 14})
    if bg:
        ch.historique = bg
    eng = Engine(DB, ch)
    eng.normalize()
    for f, slot in zip(feats, eng.asi_slots()):
        ch.ameliorations[slot["id"]] = {"mode": "don", "don": f}
    return eng


def tile(eng: Engine, tid: str):
    return next((t for t in eng.turn_actions() if t["id"] == tid), None)


def weapon(name):
    return {"nom": name, "bonus": 0, "maitrise": None}


class MasteryNamesTests(unittest.TestCase):
    def test_noms_des_bottes_de_la_bibliotheque(self):
        from core.combat_flow import MASTERY_EFFECTS
        names = {w.get("botte") for w in mk().db.weapons.values() if w.get("botte")}
        self.assertEqual(names - set(MASTERY_EFFECTS), {"Écorchure"})      # Écorchure : sur un raté
        self.assertNotIn("Entaille", MASTERY_EFFECTS)

    def test_ecorchure_sur_un_rate(self):
        e = mk()
        graze = next(n for n, w in e.db.weapons.items() if w.get("botte") == "Écorchure")
        e.ch.bottes_choisies = [graze]
        self.assertIn("Écorchure", e.mastery_on_miss(weapon(graze)))


class NickTests(unittest.TestCase):
    def setUp(self):
        self.e = mk()
        self.e.start_combat()  # v54 : hors combat, pas de round
        self.e.ch.bottes_choisies = ["Dague", "Épée courte", "Cimeterre"]
        self.e.ch.armes_cac[0] = weapon("Épée courte")
        self.e.ch.armes_cac[1] = weapon("Dague")

    def test_coup_double_dans_l_action_attaquer(self):
        e = self.e
        e.use_turn_action("arme:armes_cac:0")
        t = tile(e, "arme:main_secondaire")
        self.assertEqual(t["type"], "Gratuit")
        self.assertTrue(t["disponible"])
        res = e.use_turn_action("arme:main_secondaire")
        self.assertIn("Coup double", res["message"])
        self.assertFalse(e.ch.tour_bonus)                  # action bonus intacte
        t = tile(e, "arme:main_secondaire")
        self.assertFalse(t["disponible"])                  # une seule attaque supplémentaire par tour

    def test_combattant_a_deux_armes_apres_coup_double(self):
        e = mk(level=4, feats=["Combattant à deux armes (2024)"])
        if not e.has_dual_wielder():
            self.skipTest("don Combattant à deux armes 2024 absent")
        e.start_combat()                                  # v54 : hors combat, pas de round
        e.ch.bottes_choisies = ["Dague", "Épée courte", "Cimeterre"]
        e.ch.armes_cac[0], e.ch.armes_cac[1] = weapon("Épée courte"), weapon("Dague")
        e.use_turn_action("arme:armes_cac:0")
        e.use_turn_action("arme:main_secondaire")
        t = tile(e, "arme:main_secondaire")
        self.assertEqual((t["type"], t["disponible"]), ("Action bonus", True))
        e.use_turn_action("arme:main_secondaire")
        self.assertTrue(e.ch.tour_bonus)
        self.assertFalse(tile(e, "arme:main_secondaire")["disponible"])

    def test_sans_coup_double_action_bonus(self):
        e = self.e
        e.ch.armes_cac[1] = weapon("Épée courte")
        e.use_turn_action("arme:armes_cac:0")
        self.assertEqual(tile(e, "arme:main_secondaire")["type"], "Action bonus")
        e.use_turn_action("arme:main_secondaire")
        self.assertTrue(e.ch.tour_bonus)
        self.assertFalse(tile(e, "arme:main_secondaire")["disponible"])


class CleaveTests(unittest.TestCase):
    def test_enchainement(self):
        e = mk()
        e.start_combat()                                   # v54 : une fois par tour en combat seulement
        axe = next(n for n, w in e.db.weapons.items() if w.get("botte") == "Enchaînement" and w.get("type") == "cac")
        e.ch.bottes_choisies = [axe]
        slot = weapon(axe)
        self.assertIn("Enchaînement", e.mastery_on_hit(slot))
        self.assertTrue(e.cleave_available(slot))
        att, dmg = e.cleave_attack(slot)
        self.assertTrue(att.title.startswith("Enchaînement"))
        self.assertNotIn("+3", dmg.formula)                # pas le modificateur de Force
        self.assertFalse(e.cleave_available(slot))         # une fois par tour

    def test_pas_sans_la_botte(self):
        e = mk()
        e.ch.bottes_choisies = ["Épée longue"]
        self.assertFalse(e.cleave_available(weapon("Épée longue")))


class StartingEquipment2024Tests(unittest.TestCase):
    def test_options_guerrier(self):
        e = mk(bg="Acolyte (2024)")
        opts = e.starting_options_2024("classe")
        self.assertEqual(list(opts), ["A", "B", "C"])
        self.assertEqual([o["or"] for o in opts.values()], [4, 11, 155])
        names = [i["nom"] for i in opts["A"]["objets"]]
        self.assertIn("Cotte de mailles", names)
        self.assertIn("Sac d'explorateur de donjon", names)
        bg = e.starting_options_2024("historique")
        self.assertEqual(bg["B"], {"objets": [], "or": 50})
        acolyte = {i["nom"]: i["qte"] for i in bg["A"]["objets"]}
        self.assertEqual(acolyte.get("Parchemin"), 10)
        self.assertIn("Livre (prières)", acolyte)

    def test_application(self):
        e = mk(bg="Acolyte (2024)")
        res = e.apply_starting_equipment_2024("A", "B")
        names = [i["nom"] for i in e.ch.equipement]
        self.assertIn("Cotte de mailles", names)
        self.assertFalse(any("Choisissez" in n or "po" in n.split() for n in names))
        self.assertEqual(e.ch.pieces["po"], 54)
        self.assertIn("Cotte de mailles", res["equipes"])

    def test_boutique_avec_l_or_des_options(self):
        e = mk(bg="Acolyte (2024)")
        self.assertEqual(e.starting_gold_2024("C", "B"), 205)
        e.apply_starting_equipment_2024("C", "B", {"Dague": 2})
        self.assertEqual(e.ch.pieces["po"], 201)
        with self.assertRaises(ValueError):
            e.apply_starting_equipment_2024("A", "A", {"Cotte de mailles": 1})

    def test_objet_au_choix(self):
        e = mk("Barde", bg="Artiste (2024)", Charisme=16)
        slots = e.starting_choice_slots("A", "A")
        self.assertEqual(len(slots), 2)
        self.assertTrue(all(s["options"] for s in slots))
        e.apply_starting_equipment_2024("A", "A", picks={slots[0]["cle"]: "Luth"})
        self.assertIn("Luth", [i["nom"] for i in e.ch.equipement])

    def test_poids_avec_precision(self):
        e = mk(bg="Acolyte (2024)")
        e.ch.equipement = [{"nom": "Livre (prières)", "qte": 1}]
        e.ch.pieces = {"po": 0, "pa": 0, "pc": 0}
        self.assertGreater(e.carried_weight(), 0)

    def test_2014_inchange(self):
        e = mk(mode="2014")
        self.assertFalse(e.uses_2024_equipment())
        self.assertEqual(e.starting_options_2024("classe"), {})

    def test_bouton_historique_2024(self):
        e = mk(bg="Acolyte (2024)")
        e.ch.pieces = {"po": 0, "pa": 0, "pc": 0}
        e.add_background_equipment_2024("B")
        self.assertEqual(e.ch.pieces["po"], 50)
        self.assertEqual(e.ch.equipement, [])


class SubclassSpellsTests(unittest.TestCase):
    def test_cercle_de_la_lune(self):
        e = mk("Druide", level=3, sub="Cercle de la lune", Sagesse=16)
        self.assertIn("Poussière d'étoile", e.domain_spells(e.ch.classes[0]))


class UiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import qt_stub
        qt_stub.install()

    def test_assistant_2024(self):
        from ui.creation_wizard import CreationWizard
        from ui.main_window import MainWindow
        win = MainWindow(DB)
        wiz = CreationWizard(win, edition="2024")
        eng = wiz.engine
        eng.change_class(0, "Guerrier") if eng.ch.classes else None
        eng.ch.historique = "Acolyte (2024)"
        self.assertTrue(eng.uses_2024_equipment())
        wiz.step = 6
        wiz.refresh()
        wiz.set_option("classe", "C")
        wiz.set_option("historique", "B")
        self.assertEqual(wiz.budget(), 205)
        self.assertTrue(wiz.buy("Dague"))
        res = wiz.finalize()
        self.assertEqual(res["depense"], 2)
        self.assertEqual(eng.ch.pieces["po"], 203)

    def test_bouton_historique(self):
        import ui.dialogs as DL
        from ui.main_window import MainWindow
        win = MainWindow(DB)
        win.engine.ch = mk(bg="Acolyte (2024)").ch
        win.engine.normalize()
        win.engine.ch.pieces = {"po": 0, "pa": 0, "pc": 0}
        old = DL.ask_choice
        DL.ask_choice = lambda w, t, m, opts: opts[-1]
        try:
            self.assertTrue(DL.add_background_gear_dialog(win, win.engine))
        finally:
            DL.ask_choice = old
        self.assertEqual(win.engine.ch.pieces["po"], 50)


if __name__ == "__main__":
    unittest.main()
