"""v54 — Montée 1 → 20 de toutes les classes et sous-classes (2014 et 2024) : filet de sécurité.

Tables de référence écrites ici à la main (Manuel des Joueurs 2014 et 2024), indépendantes de core/rules.py.
"""
from __future__ import annotations

import math
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from core.data_loader import Database  # noqa: E402
from core.engine import Engine  # noqa: E402

DB = Database(ROOT / "data")

FULL = [[2], [3], [4, 2], [4, 3], [4, 3, 2], [4, 3, 3], [4, 3, 3, 1], [4, 3, 3, 2], [4, 3, 3, 3, 1],
        [4, 3, 3, 3, 2], [4, 3, 3, 3, 2, 1], [4, 3, 3, 3, 2, 1], [4, 3, 3, 3, 2, 1, 1], [4, 3, 3, 3, 2, 1, 1],
        [4, 3, 3, 3, 2, 1, 1, 1], [4, 3, 3, 3, 2, 1, 1, 1], [4, 3, 3, 3, 2, 1, 1, 1, 1],
        [4, 3, 3, 3, 3, 1, 1, 1, 1], [4, 3, 3, 3, 3, 2, 1, 1, 1], [4, 3, 3, 3, 3, 2, 2, 1, 1]]
FULL_CASTERS = {"Barde", "Clerc", "Druide", "Ensorceleur", "Magicien"}
PREPARED_2024 = {
    "Barde": [4, 5, 6, 7, 9, 10, 11, 12, 14, 15, 16, 16, 17, 17, 18, 18, 19, 20, 21, 22],
    "Clerc": [4, 5, 6, 7, 9, 10, 11, 12, 14, 15, 16, 16, 17, 17, 18, 18, 19, 20, 21, 22],
    "Druide": [4, 5, 6, 7, 9, 10, 11, 12, 14, 15, 16, 16, 17, 17, 18, 18, 19, 20, 21, 22],
    "Ensorceleur": [2, 4, 6, 7, 9, 10, 11, 12, 14, 15, 16, 16, 17, 17, 18, 18, 19, 20, 21, 22],
    "Magicien": [4, 5, 6, 7, 9, 10, 11, 12, 14, 15, 16, 16, 17, 18, 19, 21, 22, 23, 24, 25],
    "Occultiste": [2, 3, 4, 5, 6, 7, 8, 9, 10, 10, 11, 11, 12, 12, 13, 13, 14, 14, 15, 15],
    "Paladin": [2, 3, 4, 5, 6, 6, 7, 7, 9, 9, 10, 10, 11, 11, 12, 12, 14, 14, 15, 15],
    "Rôdeur": [2, 3, 4, 5, 6, 6, 7, 7, 9, 9, 10, 10, 11, 11, 12, 12, 14, 14, 15, 15],
}
KNOWN_2014 = {
    "Barde": [4, 5, 6, 7, 8, 9, 10, 11, 12, 14, 15, 15, 16, 18, 19, 19, 20, 22, 22, 22],
    "Ensorceleur": [2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 12, 13, 13, 14, 14, 15, 15, 15, 15],
    "Occultiste": [2, 3, 4, 5, 6, 7, 8, 9, 10, 10, 11, 11, 12, 12, 13, 13, 14, 14, 15, 15],
}


def expected_slots(cls: str, lvl: int, ed: int, third: bool) -> list[int]:
    if cls in FULL_CASTERS:
        i = lvl
    elif cls in ("Paladin", "Rôdeur"):
        i = math.ceil(lvl / 2) if ed == 2024 or lvl >= 2 else 0
    elif cls == "Artificier":
        i = math.ceil(lvl / 2)
    elif third:
        i = math.ceil(lvl / 3) if lvl >= 3 else 0
    else:
        i = 0
    s = list(FULL[i - 1]) if i else []
    return s + [0] * (9 - len(s))


def sheet(ed: int, cls: str, lvl: int, sub: str = "") -> Engine:
    ch = Engine.new_character(DB)
    ch.edition_mode = str(ed)
    ch.classes = [{"nom": cls, "niveau": lvl, "sous_classe": sub, "pv_jets": []}]
    eng = Engine(DB, ch)
    eng.normalize()
    return eng


def classes(ed: int) -> dict:
    return (DB.view_2024() if ed == 2024 else DB).classes


class TablesDeClasseTests(unittest.TestCase):
    """Chaque classe de base, niveaux 1 à 20 : maîtrise, emplacements, sorts connus / préparés, ressources."""

    def test_maitrise_emplacements_et_sorts(self):
        for ed in (2014, 2024):
            for cls in classes(ed):
                for lvl in range(1, 21):
                    with self.subTest(ed=ed, cls=cls, lvl=lvl):
                        eng = sheet(ed, cls, lvl)
                        self.assertEqual(eng.prof, 2 + (lvl - 1) // 4)
                        self.assertEqual(list(eng.spell_slots())[:9], expected_slots(cls, lvl, ed, False))
                        c = eng.caster(cls)
                        if ed == 2024 and cls in PREPARED_2024:
                            self.assertEqual(c["prepares_max"], PREPARED_2024[cls][lvl - 1])
                        if ed == 2014 and cls in KNOWN_2014:
                            self.assertEqual(c["connus_max"], KNOWN_2014[cls][lvl - 1])

    def test_ressources(self):
        def total(eng, key):
            return next((t["total"] for t in eng.resource_trackers() if t["key"] == key), "absent")
        rage14 = [2, 2, 3, 3, 3, 4, 4, 4, 4, 4, 4, 5, 5, 5, 5, 5, 6, 6, 6, None]
        rage24 = rage14[:19] + [6]
        for lvl in range(1, 21):
            self.assertEqual(total(sheet(2014, "Barbare", lvl), "rage"), rage14[lvl - 1])
            self.assertEqual(total(sheet(2024, "Barbare", lvl), "rage"), rage24[lvl - 1])
            self.assertEqual(total(sheet(2014, "Moine", lvl), "ki"), lvl if lvl >= 2 else "absent")
            self.assertEqual(total(sheet(2024, "Ensorceleur", lvl), "sorcellerie"), lvl if lvl >= 2 else "absent")
        for lvl, n in ((2, 2), (6, 3), (17, 4)):
            self.assertEqual(total(sheet(2024, "Druide", lvl), "forme"), n)
        for lvl, n in ((1, 2), (4, 3), (10, 4)):
            self.assertEqual(total(sheet(2024, "Guerrier", lvl), "second_souffle"), n)
        for lvl, n in ((2, 1), (6, 2), (18, 3)):
            self.assertEqual(total(sheet(2014, "Clerc", lvl), "conduit"), n)
        for lvl, n in ((2, 2), (6, 3), (18, 4)):
            self.assertEqual(total(sheet(2024, "Clerc", lvl), "conduit"), n)

    def test_ameliorations_et_pv(self):
        for ed in (2014, 2024):
            for cls in classes(ed):
                eng = sheet(ed, cls, 20)
                asi = [s["niveau"] for s in eng.asi_slots() if s["classe"] == cls]
                expect = {"Guerrier": [4, 6, 8, 12, 14, 16, 19], "Roublard": [4, 8, 10, 12, 16, 19]}
                self.assertEqual(asi, expect.get(cls, [4, 8, 12, 16, 19]), (ed, cls))
                die = int(str(classes(ed)[cls]["de_vie"]).lstrip("d"))
                e1, e2 = sheet(ed, cls, 1), sheet(ed, cls, 2)
                con = e1.mod("Constitution")
                self.assertEqual(e1.hp_max(), die + con, (ed, cls))
                self.assertEqual(e2.hp_max() - e1.hp_max(), die // 2 + 1 + con, (ed, cls))


class SousClassesTests(unittest.TestCase):
    """Chaque sous-classe aux niveaux clés : aucun plantage dans les calculs ni dans les tuiles."""

    def test_aucun_plantage(self):
        for ed in (2014, 2024):
            for cls, data in classes(ed).items():
                for sub in [s["nom"] for s in data.get("sous_classes") or []]:
                    for lvl in (3, 11, 20):          # balayage complet 1 → 20 : fait une fois (RAPPORT_v54 §11)
                        with self.subTest(ed=ed, cls=cls, sub=sub, lvl=lvl):
                            eng = sheet(ed, cls, lvl, sub)
                            with eng.batch():
                                eng.hp_max()
                                eng.resource_trackers()
                                eng.option_sets()
                                eng.turn_actions()
                                eng.creature_rows()
                                third = bool(eng.casters()) and cls in ("Guerrier", "Roublard")
                                self.assertEqual(list(eng.spell_slots())[:9], expected_slots(cls, lvl, ed, third))

    def test_montee_par_l_assistant(self):
        for ed in (2014, 2024):
            for cls, data in classes(ed).items():
                sub = (data.get("sous_classes") or [{}])[0].get("nom", "")
                eng = sheet(ed, cls, 1)
                for lvl in range(1, 20):
                    with self.subTest(ed=ed, cls=cls, lvl=lvl + 1):
                        if lvl + 1 >= eng.subclass_level(cls) and not eng.ch.classes[0]["sous_classe"]:
                            eng.ch.classes[0]["sous_classe"] = sub
                            eng.normalize()
                        sim = eng.simulate_level_up(cls)
                        eng.level_up_report(sim, cls)
                        eng.level_option_keys(sim)
                    eng = sim


class TuilesParEditionTests(unittest.TestCase):
    """Les tuiles de base d'une édition ne doivent pas apparaître sur une fiche de l'autre."""

    def names(self, ed, cls, lvl=20):
        return {a["nom"] for a in sheet(ed, cls, lvl).class_tile_actions()}

    def test_aptitudes_2014_absentes_en_2024(self):
        self.assertFalse({"Sérénité", "Corps vide", "Âme diamantée : relance"} & self.names(2024, "Moine"))
        self.assertFalse({"Camouflage", "Disparition", "Conscience primitive"} & self.names(2024, "Rôdeur"))
        self.assertNotIn("Restauration de sorcellerie", self.names(2024, "Ensorceleur"))
        self.assertFalse({"Contact purifiant", "Toucher purifiant"} & self.names(2024, "Paladin"))
        self.assertIn("Contact restaurateur", self.names(2024, "Paladin"))
        self.assertIn("Survivant discipliné : relance", self.names(2024, "Moine"))

    def test_aptitudes_2014_presentes_en_2014(self):
        self.assertTrue({"Sérénité", "Corps vide", "Âme diamantée : relance"} <= self.names(2014, "Moine"))
        self.assertTrue({"Camouflage", "Disparition"} <= self.names(2014, "Rôdeur"))
        pal = self.names(2014, "Paladin")
        self.assertIn("Contact purifiant", pal)
        self.assertNotIn("Toucher purifiant", pal)                    # doublon retiré

    def test_un_seul_compteur_marque_du_chasseur(self):
        labels = [t["label"] for t in sheet(2024, "Rôdeur", 5).resource_trackers()]
        self.assertEqual(sum("Marque du chasseur" in x for x in labels), 1)

    def test_option_tasha_remplace_la_tuile(self):
        eng = sheet(2014, "Rôdeur", 10)
        self.assertIn("Camouflage", {a["nom"] for a in eng.class_tile_actions()})
        eng.set_tasha_replacement("voile de la nature", True)
        eng.normalize()
        names = {a["nom"] for a in eng.class_tile_actions()}
        self.assertNotIn("Camouflage", names)                       # remplacée par Voile de la nature
        self.assertIn("Voile de la nature", names)

    def test_second_style_du_champion_dans_l_assistant(self):
        eng = sheet(2014, "Guerrier", 9, "Champion")
        sim = eng.simulate_level_up("Guerrier")
        rep = eng.level_up_report(sim, "Guerrier")
        self.assertIn("style", [m["kind"] for m in rep["dans_assistant"]])


if __name__ == "__main__":
    unittest.main()
