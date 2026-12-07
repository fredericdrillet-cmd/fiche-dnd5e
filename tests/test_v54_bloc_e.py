"""v54 — Bloc E de la vérification : encombrement (surcharge, règle de table « Encombrement détaillé »), poids des
objets magiques, Convocation de dragon (2024), annulation de la montée de niveau (retour exact à l'état d'avant),
variante Ailé du Tieffelin féral, compagnons permanents dans le PDF."""
from __future__ import annotations

import json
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


def mk(cls="Guerrier", level=1, mode="2014", sub="", **scores) -> Engine:
    ch = Engine.new_character(DB)
    ch.edition_mode = mode
    ch.classes = [{"nom": cls, "niveau": level, "sous_classe": sub, "pv_jets": [], "edition": int(mode)}]
    ch.methode = "manuel"
    ch.scores_manuel = {a: 10 for a in R.ABILITIES}
    ch.scores_manuel.update(scores)
    eng = Engine(DB, ch)
    eng.normalize()
    return eng


class EncumbranceTests(unittest.TestCase):
    def setUp(self):
        self.e = mk()
        self.e.ch.equipement = []
        self.force = self.e.score("Force")

    def load(self, kg):
        self.e.ch.pieces = {"po": int(kg * 100), "pa": 0, "pc": 0}     # 10 g la pièce

    def test_sans_la_variante(self):
        self.load(self.force * 3)
        self.assertEqual(self.e.encumbrance()["etat"], "ok")
        self.assertEqual(self.e.speed(), 9)

    def test_variante(self):
        self.e.ch.regles_optionnelles = {"encombrement_variante": True}
        self.load(self.force * 3)
        self.assertEqual(self.e.speed(), 6)
        self.load(self.force * 6)
        self.assertEqual(self.e.speed(), 3)
        self.assertTrue(any(lab == "Lourdement encombré" for lab, _m in self.e.modifier_sources()))

    def test_surcharge_toujours(self):
        self.load(self.force * 8)
        self.assertEqual(self.e.speed(), 1.5)
        self.load(self.force * 16)
        self.assertEqual(self.e.speed(), 0)


class MagicWeightTests(unittest.TestCase):
    def test_poids(self):
        e = mk()
        e.ch.equipement, e.ch.pieces = [], {}
        e.add_magic_gear("Arme +1", "Épée longue", 1)
        self.assertEqual(e.carried_weight(), DB.catalog["Épée longue"]["poids"])
        self.assertEqual(e.magic_item_weight({"nom": "Sac sans fond"}), 7.5)
        self.assertEqual(e.magic_item_weight({"nom": "Baguette de projectiles magiques"}), 0.5)
        self.assertEqual(e.magic_item_weight({"nom": "Anneau de protection"}), 0)


class DragonTests(unittest.TestCase):
    def test_convocation_de_dragon(self):
        e = mk("Magicien", 11, "2024", Intelligence=18)
        opts = e.summon_options("Convocation de dragon", 6)
        self.assertEqual([o["id"] for o in opts], ["esprit_draconique_2024"])
        sheet = e.entity_sheet(e.summon_cast("Convocation de dragon", 6, opts[0]["id"])[0])
        self.assertEqual((sheet["ca"], sheet["pv_max"], sheet["attaques_multiples"]), (20, 60, 3))
        self.assertIn("Déchirure", [a["name"] for a in sheet["actions"]])
        self.assertEqual(len(e.summon_options("Convocation d'esprit draconique", 6)), 3)


def _fill(sim):
    for _ in range(3):
        for s in sim.option_sets():
            if s["key"].startswith("doublon:"):
                continue
            opts = list(s["options"])
            for i in range(len(s["chosen"]), s["total"]):
                free = [o for o in opts if o not in s["chosen"]]
                if free:
                    sim.set_class_option(s["key"], i, free[i % len(free)])
        for slot in sim.asi_slots():
            sim.ch.ameliorations.setdefault(slot["id"], {"mode": "asi", "asi": {"Force": 1, "Constitution": 1}})
        sim.normalize()


def _diff(a: dict, b: dict) -> list:
    dump = lambda v: json.dumps(v, sort_keys=True, default=str)  # noqa: E731
    return [k for k in a if k not in ("montees_niveau", "_version") and dump(a[k]) != dump(b.get(k))]


class UndoLevelUpTests(unittest.TestCase):
    def level_up(self, e, cls):
        before = e.ch.to_dict()
        sim = e.simulate_level_up(cls)
        _fill(sim)
        sim.remember_level_up(before, cls)
        return before, sim

    def test_retour_exact_toutes_classes(self):
        for mode, classes in (("2014", DB.class_names()), ("2024", ["Guerrier", "Magicien", "Rôdeur", "Clerc"])):
            for cls in classes:
                e = mk(cls, 1, mode, Constitution=14)
                _fill(e)
                for _lvl in range(2, 6):
                    before, sim = self.level_up(e, cls)
                    undo = sim.clone()
                    undo.ch.montees_niveau = list(sim.ch.montees_niveau)
                    self.assertTrue(undo.undo_level_up(), (mode, cls))
                    self.assertEqual(_diff(before, undo.ch.to_dict()), [], (mode, cls, _lvl))
                    e = sim

    def test_multiclasse_et_pile(self):
        e = mk("Guerrier", 3, sub="Champion", Force=14, Intelligence=14)
        _fill(e)
        b1, e2 = self.level_up(e, "Magicien")
        b2, e3 = self.level_up(e2, "Magicien")
        self.assertEqual(e3.last_level_up(), {"classe": "Magicien", "niveau": 5})
        e3.undo_level_up()
        self.assertEqual(_diff(b2, e3.ch.to_dict()), [])
        e3.undo_level_up()
        self.assertEqual(_diff(b1, e3.ch.to_dict()), [])
        self.assertIsNone(e3.last_level_up())
        self.assertEqual(e3.undo_level_up(), "")

    def test_etat_de_jeu_conserve(self):
        e = mk("Guerrier", 4, Constitution=14)
        before, sim = self.level_up(e, "Guerrier")
        sim.ch.pieces["po"] = 777
        sim.ch.equipement.append({"nom": "Corde de chanvre (15 m)", "qte": 1})
        sim.ch.pv_actuels = sim.hp_max()
        sim.ch.pv_actuels -= 3                          # blessé après la montée
        sim.undo_level_up()
        self.assertEqual(sim.ch.pieces["po"], 777)
        self.assertIn("Corde de chanvre (15 m)", [i["nom"] for i in sim.ch.equipement])
        self.assertLessEqual(sim.ch.pv_actuels, sim.hp_max())
        self.assertEqual(sim.ch.niveau_total, 4)

    def test_mode_libre_niveau_change_a_la_main(self):
        e = mk("Guerrier", 2)
        _before, sim = self.level_up(e, "Guerrier")
        sim.set_class_level(0, 5)
        self.assertIsNone(sim.last_level_up())


class TieflingTests(unittest.TestCase):
    def test_aile(self):
        e = mk("Occultiste", 5)
        e.change_race("Tieffelin féral")
        e.normalize()
        self.assertEqual(e.other_speeds(), {})
        e.set_class_option("espece:variante_tieffelin", 0, "Ailé")
        self.assertEqual(e.other_speeds(), {"vol": 9.0})
        e.ch.armure["nom"] = "Harnois"
        self.assertEqual(e.other_speeds(), {})


class PdfCompanionsTests(unittest.TestCase):
    def test_compagnons_permanents(self):
        from core.sheet_export import sheet_html
        e = mk("Rôdeur", 5, sub="Maître des bêtes", Dextérité=16, Sagesse=16)
        e.set_class_option("compagnon_rodeur", 0, "Loup (FP 1/4)")
        e.menagerie_sync()
        opt = e.summon_options("Convocation de bête", 2)[0]
        e.summon_cast("Convocation de bête", 2, opt["id"])
        e.add_magic_gear("Arme +1", "Épée longue", 1)
        html = sheet_html(e)
        self.assertIn("Compagnons", html)
        self.assertIn("Loup", html)
        self.assertNotIn(opt["nom"], html)
        self.assertIn("Épée longue +1", html)


class UiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import qt_stub
        qt_stub.install()

    def test_bouton_annuler(self):
        import ui.dialogs as DL
        from ui.levelup_dialog import apply_level_up
        from ui.main_window import MainWindow
        win = MainWindow(DB)
        win.engine.ch = mk("Guerrier", 2).ch
        win.engine.normalize()
        sim = win.engine.simulate_level_up("Guerrier")
        apply_level_up(win, sim, "Guerrier")
        self.assertEqual(win.engine.ch.niveau_total, 3)
        old = DL.ask_yes_no
        DL.ask_yes_no = lambda *a, **k: True
        try:
            self.assertTrue(win.action_undo_level_up())
        finally:
            DL.ask_yes_no = old
        self.assertEqual(win.engine.ch.niveau_total, 2)


if __name__ == "__main__":
    unittest.main()
