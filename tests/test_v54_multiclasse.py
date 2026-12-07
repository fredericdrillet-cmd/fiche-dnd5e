"""v54 — Audit du multiclassage (2014 et 2024) : emplacements combinés (demi-incantateurs arrondis selon l'édition,
artificier arrondi au supérieur, Magie des pactes à part), sorts par classe, PV, sauvegardes de la première classe,
maîtrises, Attaque supplémentaire et Défense sans armure non cumulables, Conduit divin."""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from core.data_loader import Database  # noqa: E402
from core.engine import Engine  # noqa: E402

DB = Database(ROOT / "data")


def sheet(classes, ed: int = 2014, scores: dict | None = None) -> Engine:
    ch = Engine.new_character(DB)
    ch.edition_mode = str(ed)
    ch.classes = [{"nom": n, "niveau": lvl, "sous_classe": "", "pv_jets": [], "edition": ed} for n, lvl in classes]
    ch.scores_achat.update(scores or {})
    eng = Engine(DB, ch)
    eng.apply_default_saves()
    eng.normalize()
    return eng


def slots(eng: Engine) -> list[int]:
    return [x for x in eng.spell_slots() if x]


class EmplacementsTests(unittest.TestCase):
    # (classes, édition, emplacements attendus) — table d'incantateur multiclassé du Manuel des Joueurs
    CASES = [
        ([("Magicien", 3), ("Clerc", 2)], 2014, [4, 3, 2]),
        ([("Paladin", 2), ("Rôdeur", 2)], 2014, [3]),          # 1 + 1 → niveau 2
        ([("Paladin", 3), ("Rôdeur", 1)], 2014, [3]),          # rôdeur 1 sans sorts : table du paladin seule
        ([("Paladin", 1), ("Magicien", 1)], 2014, [2]),
        ([("Paladin", 3), ("Magicien", 1)], 2014, [3]),        # moitié arrondie à l'inférieur (2014)
        ([("Artificier", 1), ("Magicien", 1)], 2014, [3]),     # artificier : arrondi au supérieur
        ([("Artificier", 3), ("Paladin", 3)], 2014, [4, 2]),
        ([("Paladin", 1), ("Rôdeur", 1)], 2024, [3]),          # 2024 : moitié arrondie au supérieur
        ([("Paladin", 3), ("Clerc", 1)], 2024, [4, 2]),
    ]

    def test_table_multiclasse(self):
        for classes, ed, expected in self.CASES:
            with self.subTest(classes=classes, edition=ed):
                self.assertEqual(slots(sheet(classes, ed)), expected)

    def test_magie_des_pactes_a_part(self):
        eng = sheet([("Occultiste", 5), ("Magicien", 1)])
        self.assertEqual(slots(eng), [2])
        self.assertEqual(eng.pact(), (2, 3))

    def test_sorts_par_classe(self):
        c = {x["classe"]: x for x in sheet([("Barde", 3), ("Ensorceleur", 2)]).casters()}
        self.assertEqual((c["Barde"]["connus_max"], c["Barde"]["niveau_max"]), (6, 2))
        self.assertEqual((c["Ensorceleur"]["connus_max"], c["Ensorceleur"]["mineurs_max"],
                          c["Ensorceleur"]["niveau_max"]), (3, 4, 1))
        c = {x["classe"]: x for x in sheet([("Magicien", 3), ("Clerc", 2)], 2024).casters()}
        self.assertEqual((c["Magicien"]["prepares_max"], c["Clerc"]["prepares_max"]), (6, 5))

    def test_tours_de_magie_au_niveau_du_personnage(self):
        self.assertEqual(sheet([("Guerrier", 4), ("Magicien", 1)]).cantrip_stats("Trait de feu")["degats"], "2d10")


class CaracteristiquesDeClasseTests(unittest.TestCase):

    def test_pv_et_sauvegardes(self):
        eng = sheet([("Guerrier", 1), ("Magicien", 4)], scores={"Constitution": 14})
        self.assertEqual([(b["de"], b["pv"]) for b in eng.hp_breakdown()], [("d10", 12), ("d6", 24)])
        self.assertEqual([r["carac"] for r in eng.save_rows() if r["maitrise"]], ["Force", "Constitution"])
        eng = sheet([("Magicien", 1), ("Guerrier", 4)])
        self.assertEqual([r["carac"] for r in eng.save_rows() if r["maitrise"]], ["Intelligence", "Sagesse"])

    def test_maitrises_sans_doublon_ni_aucune(self):
        eng = sheet([("Magicien", 1), ("Guerrier", 4)])
        self.assertEqual(eng.armor_proficiencies(), ["Armures légères", "Armures intermédiaires", "Boucliers"])
        self.assertEqual(sheet([("Moine", 1), ("Barbare", 4)], 2024).armor_proficiencies(), ["Boucliers"])
        weapons = sheet([("Guerrier", 1), ("Paladin", 4)]).weapon_proficiencies()
        self.assertEqual(len(weapons), len(set(weapons)))

    def test_attaque_supplementaire_non_cumulable(self):
        for classes, n in (([("Guerrier", 5), ("Paladin", 5)], 2), ([("Paladin", 5), ("Rôdeur", 5)], 2),
                           ([("Guerrier", 11), ("Rôdeur", 5)], 3)):
            for ed in (2014, 2024):
                self.assertEqual(sheet(classes, ed).attacks_per_action(), n, (classes, ed))

    def test_defense_sans_armure_de_la_premiere_classe(self):
        scores = {"Dextérité": 16, "Constitution": 14, "Sagesse": 16}
        self.assertEqual(sheet([("Barbare", 1), ("Moine", 4)], scores=scores).armor_class_detail()["note"],
                         "Défense sans armure (barbare)")
        self.assertEqual(sheet([("Moine", 1), ("Barbare", 4)], 2024, scores).armor_class_detail()["note"],
                         "Défense sans armure (moine)")

    def test_conduit_divin_non_cumulable(self):
        for classes, ed, n in (([("Clerc", 2), ("Paladin", 3)], 2014, 1), ([("Clerc", 6), ("Paladin", 11)], 2014, 2),
                               ([("Clerc", 2), ("Paladin", 3)], 2024, 2), ([("Clerc", 6), ("Paladin", 11)], 2024, 3)):
            tr = {t["key"]: t["total"] for t in sheet(classes, ed).resource_trackers()}
            self.assertEqual(tr["conduit"], n, (classes, ed))


if __name__ == "__main__":
    unittest.main()
