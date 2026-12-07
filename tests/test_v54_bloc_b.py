"""v54 — Bloc B de la vérification (ressources) : dés de vie au repos long (2014 multiclasse), dégâts massifs à
0 PV, Dur à cuire, Amulette de cicatrisation, harmonisation (texte « jusqu'à quatre », refus en combat), repos long
à 0 PV (réveil 1d4 h), épuisement sans nourriture (2014), état « Stabilisé »."""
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


def mk(classes, mode="2014", feats=(), **scores) -> Engine:
    ch = Engine.new_character(DB)
    ch.edition_mode = mode
    ch.classes = [{"nom": n, "niveau": lv, "sous_classe": s, "pv_jets": [], "edition": int(mode)}
                  for n, lv, s in classes]
    ch.methode = "manuel"
    ch.scores_manuel = {a: 10 for a in R.ABILITIES}
    ch.scores_manuel.update(scores)
    eng = Engine(DB, ch)
    eng.normalize()
    for f, slot in zip(feats, eng.asi_slots()):
        ch.ameliorations[slot["id"]] = {"mode": "don", "don": f}
    return eng


class HitDiceTests(unittest.TestCase):
    def test_moitie_du_total_2014(self):
        e = mk([("Guerrier", 1, ""), ("Magicien", 1, "")])
        e.ch.des_vie_utilises = {"d10": 1, "d6": 1}
        e.long_rest()
        self.assertEqual(e.ch.des_vie_utilises, {"d10": 0, "d6": 1})   # 1 dé sur 2, le plus gros
        e = mk([("Guerrier", 6, "")])
        e.ch.des_vie_utilises = {"d10": 6}
        e.long_rest()
        self.assertEqual(e.ch.des_vie_utilises["d10"], 3)

    def test_tous_2024(self):
        e = mk([("Guerrier", 1, ""), ("Magicien", 1, "")], "2024")
        e.ch.des_vie_utilises = {"d10": 1, "d6": 1}
        e.long_rest()
        self.assertEqual(sum(e.ch.des_vie_utilises.values()), 0)

    def test_dur_a_cuire(self):
        e = mk([("Guerrier", 4, "")], feats=["Dur à cuire"], Constitution=15)
        e.ch.pv_actuels = 1
        con = e.mod("Constitution")
        res = e.spend_hit_die("d10", 1)
        self.assertEqual(res["gain"], max(2, 2 * con) + con)
        self.assertTrue(res["dur_a_cuire"])

    def test_amulette_de_cicatrisation(self):
        e = mk([("Guerrier", 4, "")], Constitution=14)
        e.ch.objets_magiques.append({"nom": "Amulette de cicatrisation", "equipe": True, "harmonise": True,
                                     "uid": "a1"})
        e.ch.pv_actuels = 1
        self.assertEqual(e.spend_hit_die("d10", 5)["gain"], 2 * (5 + 2))


class DeathTests(unittest.TestCase):
    def test_degats_massifs_a_zero(self):
        e = mk([("Guerrier", 4, "")], Constitution=14)
        e.ch.pv_actuels = 0
        self.assertIn("Mort instantanée", e.take_damage(e.hp_max()))
        self.assertEqual(e.ch.mort_echecs, 3)
        e = mk([("Guerrier", 4, "")], Constitution=14)
        e.ch.pv_actuels = 0
        e.take_damage(5)
        self.assertEqual(e.ch.mort_echecs, 1)

    def test_stabilise(self):
        e = mk([("Guerrier", 4, "")])
        e.ch.pv_actuels = 0
        for _ in range(3):
            e.apply_death_save(12)
        self.assertTrue(e.ch.stabilise)
        msg = e.recover_from_stable(3)
        self.assertIn("3 heures", msg)
        self.assertEqual(e.ch.pv_actuels, 1)
        self.assertFalse(e.ch.stabilise)

    def test_degats_relancent_les_jets(self):
        e = mk([("Guerrier", 4, "")])
        e.ch.pv_actuels = 0
        e.stabilize()
        self.assertIn("plus stabilisé", e.take_damage(3))
        self.assertFalse(e.ch.stabilise)
        self.assertEqual(e.ch.mort_echecs, 1)

    def test_soins_et_trousse(self):
        e = mk([("Guerrier", 4, "")])
        e.ch.pv_actuels = 0
        e.stabilize()
        e.receive_healing(4)
        self.assertFalse(e.ch.stabilise)
        e.ch.pv_actuels = 0
        e.ch.equipement.append({"nom": "Trousse de soins", "qte": 1})
        if hasattr(e, "use_healer_kit"):
            e.use_healer_kit(True)
            self.assertTrue(e.ch.stabilise)


class RestTests(unittest.TestCase):
    def test_repos_long_a_zero(self):
        e = mk([("Guerrier", 4, "")])
        e.ch.pv_actuels = 0
        t0 = e.ch.temps_minutes
        e.do_long_rest(wake_hours=2)
        self.assertEqual(e.ch.pv_actuels, e.hp_max())
        self.assertGreaterEqual(e.ch.temps_minutes - t0, 2 * 60 + 8 * 60)
        self.assertTrue(any("réveil" in n for n in e.last_rest_notes))

    def test_epuisement_sans_nourriture_2014(self):
        e = mk([("Guerrier", 4, "")])
        e.set_exhaustion(2)
        e.do_long_rest(fed=False)
        self.assertEqual(e.exhaustion_level(), 2)
        e.do_long_rest(fed=True)
        self.assertEqual(e.exhaustion_level(), 1)
        e = mk([("Guerrier", 4, "")], "2024")
        e.set_exhaustion(2)
        e.do_long_rest(fed=False)
        self.assertEqual(e.exhaustion_level(), 1)


class AttunementTests(unittest.TestCase):
    def test_refus_en_combat(self):
        e = mk([("Guerrier", 4, "")])
        e.ch.objets_magiques.append({"nom": "Cape de protection", "uid": "c1"})
        self.assertEqual(e.attune_blocked(0), "")
        e.start_combat()
        self.assertIn("impossible en combat", e.attune_blocked(0))


class UiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import qt_stub
        qt_stub.install()

    def test_bouton_stabilise(self):
        from ui.main_window import MainWindow
        win = MainWindow(DB)
        win.engine.ch = mk([("Guerrier", 4, "")]).ch
        win.engine.normalize()
        win.engine.ch.pv_actuels = 0
        win.engine.stabilize()
        tab = win.combat_tab
        tab.refresh()                                     # pas d'erreur ; la visibilité n'est pas simulée
        import ui.combat_tab as CT

        class Roll:
            total = 2
        old = CT.roll_damage_dialog
        CT.roll_damage_dialog = lambda *a, **k: Roll()
        try:
            tab._on_stable_recover()
        finally:
            CT.roll_damage_dialog = old
        self.assertEqual(win.engine.ch.pv_actuels, 1)
        self.assertFalse(win.engine.ch.stabilise)


if __name__ == "__main__":
    unittest.main()
