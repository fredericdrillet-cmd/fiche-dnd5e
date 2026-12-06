"""v54 — Armes improvisées : deux tuiles (corps à corps / lancer), 1d4 au type choisi, maîtrise par Bagarreur de
tavernes, lutte en action bonus (2014), frappe à mains nues d4 (Bagarreur 2014), dessin de chaise."""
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
BRAWLER = {"2014": "Bagarreur de tavernes", "2024": "Bagarreur de tavernes (2024)"}


def pc(mode: str = "2014", feat: bool = False, **scores) -> Engine:
    ch = Engine.new_character(DB)
    ch.edition_mode = mode
    ch.classes = [{"nom": "Guerrier", "niveau": 4, "sous_classe": "", "pv_jets": [], "edition": int(mode)}]
    ch.methode = "manuel"
    ch.scores_manuel = {a: 10 for a in R.ABILITIES}
    ch.scores_manuel.update(scores or {"Force": 16})
    eng = Engine(DB, ch)
    eng.normalize()
    if feat:
        ch.ameliorations[eng.asi_slots()[0]["id"]] = {"mode": "don", "don": BRAWLER[mode], "carac": "Constitution"}
    return eng


def tile(eng: Engine, tid: str):
    return next((t for t in eng.turn_actions() if t["id"] == tid), None)


class TilesTests(unittest.TestCase):
    def test_deux_tuiles(self):
        e = pc()
        melee, throw = tile(e, "arme:improvisee"), tile(e, "arme:improvisee:lancer")
        self.assertIsNotNone(melee)
        self.assertIsNotNone(throw)
        self.assertTrue(melee["nom"].startswith("⚠"))      # non maîtrisée sans le don
        self.assertIn("6 / 18", throw["origine"])
        self.assertEqual(melee["groupe"], "attaques")

    def test_degats_et_maitrise(self):
        e = pc()
        st = e.weapon_stats(e.improvised_slot())
        self.assertEqual((st["degats"], st["attaque"], st["maitrise"]), ("1d4+3", 3, False))
        e = pc(feat=True)
        st = e.weapon_stats(e.improvised_slot())
        self.assertEqual((st["attaque"], st["maitrise"]), (e.mod("Force") + e.prof, True))
        self.assertFalse(tile(e, "arme:improvisee")["nom"].startswith("⚠"))
        self.assertTrue(pc("2024", True).weapon_stats(pc("2024", True).improvised_slot())["maitrise"])

    def test_attaque_de_l_action(self):
        e = pc()
        res = e.use_turn_action("arme:improvisee")
        self.assertTrue(res["ok"])
        self.assertEqual(e.ch.tour_attaques, 1)
        self.assertEqual(res["degats"].type_choices, ["contondant", "perforant", "tranchant"])

    def test_lancer_rien_a_ramasser(self):
        e = pc()
        for slot in e.fighting_style_slots():
            e.ch.styles_combat[slot["id"]] = "Arme de lancer"
        res = e.use_turn_action("arme:improvisee:lancer")
        self.assertTrue(res["lancer"])
        self.assertEqual(res["degats"].formula, "1d4+3")    # pas le style Arme de lancer (pas la propriété)
        self.assertEqual(e.slot_ranges(res["slot"]), (6.0, 18.0))
        self.assertEqual(e.throw_weapon(res["slot"]), "")
        self.assertEqual(e.ch.armes_lancees, [])

    def test_forme_animale(self):
        e = pc()
        e.ch.forme_active = "Loup"
        self.assertIsNone(tile(e, "arme:improvisee"))


class BrawlerTests(unittest.TestCase):
    def test_mains_nues_d4_2014(self):
        self.assertEqual(pc().weapon_stats(pc().unarmed_slot())["degats"], "4")
        e = pc(feat=True)
        self.assertEqual(e.weapon_stats(e.unarmed_slot())["degats"], "1d4+{}".format(e.mod("Force")))

    def test_lutte_2014(self):
        e = pc(feat=True)
        res = e.use_turn_action("arme:improvisee")
        self.assertTrue(res.get("lutte_bagarreur"))
        grab = e.tavern_grapple()
        self.assertTrue(grab["ok"])
        self.assertEqual(grab["tests"], ["Athlétisme"])
        self.assertTrue(e.ch.tour_bonus)
        self.assertFalse(e.tavern_grapple_available())    # action bonus dépensée

    def test_pas_de_lutte_2024_ni_sans_don(self):
        self.assertFalse(pc("2024", True).use_turn_action("arme:improvisee").get("lutte_bagarreur"))
        self.assertFalse(pc().use_turn_action("arme:improvisee").get("lutte_bagarreur"))


class IconTests(unittest.TestCase):
    def test_chaise(self):
        from core.action_icons import weapon_body
        from core import icon_art as A
        self.assertEqual(weapon_body("Arme improvisée"), A.chair())
        self.assertEqual(weapon_body("Objet improvisé"), A.chair_thrown())


class UiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import qt_stub
        qt_stub.install()

    def test_type_et_lutte(self):
        import ui.combat_tab as CT
        from ui.main_window import MainWindow
        win = MainWindow(DB)
        win.engine.ch = pc(feat=True).ch
        win.engine.normalize()
        win.engine.start_combat()  # v54 : hors combat, pas de round
        tab = win.combat_tab
        seen, rolled, tests = [], [], []

        class Roll:
            critical, natural, total = "", 15, 20
        olds = CT.ask_choice, CT.roll_dice, CT.ask_yes_no, CT.roll_damage_dialog, tab._common_test
        CT.ask_choice = lambda w, t, m, opts: seen.append(opts) or opts[2]
        CT.roll_dice = lambda *a, **k: Roll()
        CT.ask_yes_no = lambda *a, **k: True
        CT.roll_damage_dialog = lambda w, spec, *a, **k: rolled.append(spec) or None
        tab._common_test = lambda res: tests.append(res)
        try:
            tab._on_turn_tile("arme:improvisee")
        finally:
            CT.ask_choice, CT.roll_dice, CT.ask_yes_no, CT.roll_damage_dialog, tab._common_test = olds
        self.assertIn(["Contondant", "Perforant", "Tranchant"], seen)
        self.assertEqual(rolled[0].damage_type, "tranchant")
        self.assertEqual(len(tests), 1)
        self.assertTrue(win.engine.ch.tour_bonus)


if __name__ == "__main__":
    unittest.main()
