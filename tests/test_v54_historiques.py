"""v54 — Audit des historiques (2014 et 2024) : compétences, outils, langues, or, variantes, choix de compétences,
textes officiels, historiques non officiels de la base, don d'origine à liste imposée."""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from core.data_loader import Database  # noqa: E402
from core.engine import Engine  # noqa: E402

DB = Database(ROOT / "data")
BG = DB.backgrounds

# Manuel des Joueurs 2024 : (compétences, caractéristiques, don d'origine, or de l'option A)
PHB24 = {
    "Acolyte (2024)": ({"Perspicacité", "Religion"}, ["Intelligence", "Sagesse", "Charisme"], "Initié à la magie", 8),
    "Artisan (2024)": ({"Investigation", "Persuasion"}, ["Force", "Dextérité", "Intelligence"], "Fabricant", 32),
    "Charlatan (2024)": ({"Tromperie", "Escamotage"}, ["Dextérité", "Constitution", "Charisme"], "Doué", 15),
    "Criminel (2024)": ({"Escamotage", "Discrétion"}, ["Dextérité", "Constitution", "Intelligence"], "Alerte", 16),
    "Artiste (2024)": ({"Acrobaties", "Représentation"}, ["Force", "Dextérité", "Charisme"], "Musicien", 11),
    "Fermier": ({"Dressage", "Nature"}, ["Force", "Constitution", "Sagesse"], "Robuste", 30),
    "Garde (2024)": ({"Athlétisme", "Perception"}, ["Force", "Intelligence", "Sagesse"], "Alerte", 12),
    "Guide (2024)": ({"Discrétion", "Survie"}, ["Dextérité", "Constitution", "Sagesse"], "Initié à la magie", 3),
    "Ermite (2024)": ({"Médecine", "Religion"}, ["Constitution", "Sagesse", "Charisme"], "Guérisseur", 16),
    "Marchand": ({"Dressage", "Persuasion"}, ["Constitution", "Intelligence", "Charisme"], "Chanceux", 22),
    "Noble (2024)": ({"Histoire", "Persuasion"}, ["Force", "Intelligence", "Charisme"], "Doué", 29),
    "Sage (2024)": ({"Arcanes", "Histoire"}, ["Constitution", "Intelligence", "Sagesse"], "Initié à la magie", 8),
    "Marin (2024)": ({"Acrobaties", "Perception"}, ["Force", "Dextérité", "Sagesse"], "Bagarreur de tavernes", 20),
    "Scribe": ({"Investigation", "Perception"}, ["Dextérité", "Intelligence", "Sagesse"], "Doué", 23),
    "Soldat (2024)": ({"Athlétisme", "Intimidation"}, ["Force", "Dextérité", "Constitution"], "Agresseur sauvage", 14),
    "Voyageur (2024)": ({"Perspicacité", "Discrétion"}, ["Dextérité", "Sagesse", "Charisme"], "Chanceux", 16),
}


def eng_for(bg: str, ed: int = 2014) -> Engine:
    ch = Engine.new_character(DB)
    ch.edition_mode = str(ed)
    ch.historique = bg
    eng = Engine(DB, ch)
    eng.apply_background()
    eng.normalize()
    return eng


class Historiques2024Tests(unittest.TestCase):

    def test_table_du_manuel(self):
        for name, (skills, abilities, feat, gold) in PHB24.items():
            with self.subTest(historique=name):
                b = BG[name]
                self.assertEqual({b["competence_1"], b["competence_2"]}, skills)
                self.assertEqual(b["caracteristiques_2024"], abilities)
                self.assertTrue(b["don_origine"].startswith(feat))
                self.assertEqual(b["or"], gold)
                self.assertNotIn("quipement", b["outil_maitrise"])

    def test_don_d_origine_liste_imposee(self):
        for name, liste in (("Acolyte (2024)", "Clerc"), ("Guide (2024)", "Druide"), ("Sage (2024)", "Magicien")):
            eng = eng_for(name, 2024)
            feat = eng.origin_feat()
            self.assertEqual(eng.origin_feat_list(feat), liste)
            labels = [o["label"] for o in eng.feat_option_sets()]
            self.assertFalse([x for x in labels if x.endswith("liste de sorts")], name)
            self.assertTrue([x for x in labels if "({})".format(liste) in x], name)


class Historiques2014Tests(unittest.TestCase):

    def test_variantes_completes(self):
        for name, skills, gold in (("Gladiateur", {"Acrobaties", "Représentation"}, 15),
                                   ("Marchand de guilde", {"Perspicacité", "Persuasion"}, 15),
                                   ("Chevalier", {"Histoire", "Persuasion"}, 25),
                                   ("Espion", {"Tromperie", "Discrétion"}, 15)):
            with self.subTest(historique=name):
                self.assertEqual({BG[name]["competence_1"], BG[name]["competence_2"]}, skills)
                self.assertEqual(BG[name]["or"], gold)

    def test_duperie_est_tromperie(self):
        for name in ("Charlatan", "Joueur", "Grinner"):
            self.assertIn("Tromperie", {BG[name]["competence_1"], BG[name]["competence_2"]}, name)

    def test_textes_et_langues(self):
        self.assertTrue(BG["Acolyte"]["capacite"].startswith("Refuge des fidèles"))
        self.assertEqual(BG["Sauvageon"]["langues"], "Une au choix")
        self.assertEqual(BG["Artiste"]["langues"], "-")

    def test_competences_au_choix(self):
        eng = eng_for("Hanté")
        s = next(x for x in eng.option_sets() if x["key"] == "historique:competences")
        self.assertEqual((s["total"], set(s["options"])), (2, {"Arcanes", "Investigation", "Religion", "Survie"}))
        self.assertTrue(any("Hanté" in m["message"] for m in eng.missing_choices()))
        eng.ch.options_classe["historique:competences"] = ["Religion", "Investigation"]
        eng.normalize()
        prof = {r["nom"] for r in eng.skill_rows() if r["maitrise"]}
        self.assertTrue({"Religion", "Investigation"} <= prof)
        s = next(x for x in eng_for("Agent de faction").option_sets() if x["key"] == "historique:competences")
        self.assertEqual(s["total"], 1)
        self.assertNotIn("Perspicacité", s["options"])                 # déjà accordée
        self.assertNotIn("Athlétisme", s["options"])                   # Int, Sag ou Cha seulement

    def test_ancienne_fiche_hante(self):
        ch = Engine.new_character(DB)
        ch.historique = "Hanté"
        ch.competences_historique = ["Arcanes", "Survie"]
        for s in ch.competences_historique:
            ch.competences[s] = {"maitrise": True, "expertise": False}
        eng = Engine(DB, ch)
        eng.normalize()
        self.assertEqual(ch.options_classe["historique:competences"], ["Arcanes", "Survie"])
        prof = {r["nom"] for r in eng.skill_rows() if r["maitrise"]}
        self.assertTrue({"Arcanes", "Survie"} <= prof)

    def test_non_officiels_gardes_et_signales(self):
        self.assertEqual(sum(1 for b in BG.values() if b.get("non_officiel")), 66)
        eng = eng_for("Acolyte")
        self.assertIn("Bâtard", eng.background_options())
        self.assertIn("Non officiel", eng.edition_tips({"Bâtard": BG["Bâtard"]})["Bâtard"])
        self.assertNotIn("Acolyte", eng.edition_tips({"Acolyte": BG["Acolyte"]}))


if __name__ == "__main__":
    unittest.main()
