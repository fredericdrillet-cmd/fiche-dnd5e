"""v54 — Armes lancées : deux tuiles (corps à corps / « 🎯 Lancer »), l'arme quitte la main (exemplaire suivant
dégainé depuis le sac), « ✋ Ramasser », ramassage automatique en fin de combat, armes qui reviennent."""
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


def fighter(qte: int = 1, weapon: str = "Dague", mode: str = "2014") -> Engine:
    ch = Engine.new_character(DB)
    ch.edition_mode = mode
    ch.classes = [{"nom": "Guerrier", "niveau": 5, "sous_classe": "", "pv_jets": [], "edition": int(mode)}]
    ch.methode = "manuel"
    ch.scores_manuel = {a: 10 for a in R.ABILITIES}
    ch.scores_manuel.update(Force=16, Dextérité=14)
    eng = Engine(DB, ch)
    eng.normalize()
    ch.equipement = [{"nom": weapon, "qte": qte}]
    ch.armes_cac[0] = {"nom": weapon, "bonus": 0, "maitrise": None}
    return eng


def tile(eng: Engine, tid: str):
    return next((t for t in eng.turn_actions() if t["id"] == tid), None)


def qte(eng: Engine, name: str = "Dague") -> int:
    return next((int(e["qte"]) for e in eng.ch.equipement if e["nom"] == name), 0)


class TilesTests(unittest.TestCase):
    def test_deux_tuiles(self):
        e = fighter(3)
        melee, throw = tile(e, "arme:armes_cac:0"), tile(e, "arme:armes_cac:0:lancer")
        self.assertIsNotNone(melee)
        self.assertIsNotNone(throw)
        self.assertIn("×3", throw["nom"])
        self.assertTrue(throw["ref"].get("lancer"))
        self.assertIsNone(tile(fighter(1, "Épée longue"), "arme:armes_cac:0:lancer"))

    def test_lancer_degats_et_note(self):
        e = fighter(2, "Hachette")
        for slot in e.fighting_style_slots():
            e.ch.styles_combat[slot["id"]] = "Arme de lancer"
        res = e.use_turn_action("arme:armes_cac:0:lancer")
        self.assertTrue(res["ok"])
        self.assertTrue(res["lancer"])
        self.assertEqual(res["degats"].formula, "1d6+5")
        self.assertIn("lancée", res["attaque"].note)
        res = e.use_turn_action("arme:armes_cac:0")       # 2e attaque (Attaque supplémentaire) : corps à corps
        self.assertFalse(res.get("lancer"))
        self.assertEqual(res["degats"].formula, "1d6+3")


class ThrowTests(unittest.TestCase):
    def test_degaine_la_suivante(self):
        e = fighter(3)
        msg = e.throw_weapon(e.ch.armes_cac[0])
        self.assertIn("dégainez", msg)
        self.assertEqual(qte(e), 2)
        self.assertFalse(e.ch.armes_cac[0].get("lancee"))
        self.assertIn("×2", tile(e, "arme:armes_cac:0:lancer")["nom"])

    def test_derniere_quitte_la_main(self):
        e = fighter(1)
        e.throw_weapon(e.ch.armes_cac[0])
        self.assertEqual(qte(e), 0)
        self.assertTrue(e.ch.armes_cac[0]["lancee"])
        self.assertIsNone(e.main_hand_slot())
        t = tile(e, "arme:armes_cac:0")
        self.assertFalse(t["disponible"])
        self.assertIn("ramasser", t["raison"])
        self.assertIsNotNone(tile(e, "arme:mains_nues"))   # main vide : mains nues

    def test_deux_dagues_en_main(self):
        e = fighter(2)
        e.ch.armes_cac[1] = {"nom": "Dague", "bonus": 0, "maitrise": None}
        e.throw_weapon(e.ch.armes_cac[0])
        self.assertTrue(e.ch.armes_cac[0]["lancee"])       # l'autre est déjà en main secondaire
        self.assertFalse(e.ch.armes_cac[1].get("lancee"))

    def test_prise_recalculee(self):
        e = fighter(1, "Lance")
        e.ch.armes_cac[1] = {"nom": "Dague", "bonus": 0, "maitrise": None}
        e.ch.equipement.append({"nom": "Dague", "qte": 1})
        self.assertNotIn("deux mains", e.weapon_stats(e.ch.armes_cac[0]).get("prise", ""))
        e.throw_weapon(e.ch.armes_cac[1])
        self.assertIn("deux mains", e.weapon_stats(e.ch.armes_cac[0]).get("prise", ""))

    def test_ramasser(self):
        e = fighter(1)
        e.start_combat()
        e.throw_weapon(e.ch.armes_cac[0])
        t = tile(e, "ramasser:0")
        self.assertIsNotNone(t)
        self.assertEqual(t["type"], "Gratuit")
        res = e.use_turn_action("ramasser:0")
        self.assertTrue(res["ok"])
        self.assertEqual(qte(e), 1)
        self.assertFalse(e.ch.armes_cac[0].get("lancee"))
        self.assertEqual(e.ch.armes_lancees, [])
        self.assertIsNone(tile(e, "ramasser:0"))

    def test_fin_de_combat(self):
        e = fighter(3)
        e.start_combat()
        for _ in range(3):
            e.throw_weapon(e.ch.armes_cac[0])
        self.assertTrue(e.ch.armes_cac[0]["lancee"])
        lines = e.end_combat()
        self.assertIn("Dague ×3 ramassées", lines)
        self.assertEqual(qte(e), 3)
        self.assertFalse(e.ch.armes_cac[0].get("lancee"))

    def test_repos(self):
        e = fighter(1)
        e.throw_weapon(e.ch.armes_cac[0])
        e.do_short_rest()
        self.assertEqual(qte(e), 1)
        self.assertEqual(e.ch.armes_lancees, [])

    def test_flechette_toujours_lancee(self):
        e = fighter(5, "Fléchette")
        e.ch.armes_cac[0] = {"nom": "", "bonus": 0, "maitrise": None}
        e.ch.armes_distance[0] = {"nom": "Fléchette", "bonus": 0, "maitrise": None}
        t = tile(e, "arme:armes_distance:0")
        self.assertIn("×5", t["nom"])
        self.assertTrue(t["ref"].get("lancer"))

    def test_sauvegarde(self):
        e = fighter(1)
        e.throw_weapon(e.ch.armes_cac[0])
        from core.character import Character
        ch = Character.from_dict(e.ch.to_dict())
        self.assertEqual(len(ch.armes_lancees), 1)
        self.assertTrue(ch.armes_cac[0]["lancee"])


class ReturningTests(unittest.TestCase):
    def _magic(self, e: Engine, name: str, base: str) -> dict:
        e.ch.objets_magiques.append({"nom": name, "base": base, "uid": "u1", "equipe": True, "harmonise": True})
        slot = {"nom": base, "bonus": 3, "maitrise": None, "objet": "u1"}
        e.ch.armes_cac[0] = slot
        return slot

    def test_marteau_de_lancer_nain(self):
        e = fighter(0, "Marteau de guerre")
        slot = self._magic(e, "Marteau de lancer nain", "Marteau de guerre")
        self.assertTrue(e.returns_to_hand(slot))
        msg = e.throw_weapon(slot)
        self.assertIn("revient", msg)
        self.assertFalse(slot.get("lancee"))
        self.assertEqual(e.ch.armes_lancees, [])

    def test_arme_magique_ordinaire(self):
        e = fighter(0, "Dague")
        slot = self._magic(e, "Arme +1", "Dague")
        self.assertEqual(e.returns_to_hand(slot), "")
        e.throw_weapon(slot)
        self.assertTrue(slot["lancee"])
        e.pick_up_thrown("Dague", "u1")
        self.assertFalse(slot.get("lancee"))

    def test_infusion_arme_de_retour(self):
        e = fighter(0, "Hachette")
        slot = self._magic(e, "Arme +1", "Hachette")
        e.ch.objets_magiques[-1]["infusion"] = {"nom": "Arme de retour"}
        self.assertIn("Arme de retour", e.returns_to_hand(slot))


class UiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import qt_stub
        qt_stub.install()

    def test_lancer_depuis_la_tuile(self):
        import ui.combat_tab as CT
        from ui.main_window import MainWindow
        win = MainWindow(DB)
        e = fighter(1)
        win.engine.ch = e.ch
        win.engine.normalize()
        e.ch.equipement = [{"nom": "Dague", "qte": 1}]
        tab = win.combat_tab
        asked = []
        olds = CT.ask_choice, CT.ask_int, CT.roll_dice, CT.ask_yes_no
        CT.ask_choice = lambda *a, **k: asked.append(a) or None
        CT.ask_int = lambda *a, **k: 3

        class Roll:
            critical, natural, total = "", 12, 17
        CT.roll_dice = lambda *a, **k: Roll()
        CT.ask_yes_no = lambda *a, **k: False
        try:
            tab._on_turn_tile("arme:armes_cac:0:lancer")
        finally:
            CT.ask_choice, CT.ask_int, CT.roll_dice, CT.ask_yes_no = olds
        self.assertEqual(asked, [])                       # plus de question « corps à corps ou lancer ? »
        self.assertTrue(win.engine.ch.armes_cac[0].get("lancee"))


if __name__ == "__main__":
    unittest.main()
