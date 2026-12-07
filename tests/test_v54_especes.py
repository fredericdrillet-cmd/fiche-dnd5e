"""v54 : espèces relues avec Monstres du Multivers / Theros (corrections au chargement, core/race_fixes.py)."""
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from core.data_loader import Database  # noqa: E402
from core.engine import Engine  # noqa: E402

DB = Database(ROOT / "data")


def sheet(race, lvl=1):
    ch = Engine.new_character(DB)
    ch.race = race
    ch.classes[0]["niveau"] = lvl
    eng = Engine(DB, ch)
    eng.normalize()
    return eng


def cap(race, name):
    return next(c["description"] for c in DB.races[race]["capacites"] if c["nom"] == name)


class RaceFixTests(unittest.TestCase):
    def test_motm_aasimar_for_2014(self):
        eng = sheet("Aasimar (Multivers)", 3)
        self.assertIn("Aasimar (Multivers)", eng.race_options())
        self.assertEqual(DB.races["Aasimar (Multivers)"]["edition"], 2014)
        names = [t["nom"] for t in eng.turn_actions()]
        for n in ("Lumière", "Mains guérisseuses", "Révélation céleste"):
            self.assertIn(n, names)
        self.assertEqual(eng.darkvision()["portee"], 18.0)

    def test_text_fixes(self):
        self.assertNotIn("une seule fois par combat", cap("Gobelours", "Attaque surprise").lower())
        self.assertNotIn("soulever", cap("Centaure", "Morphologie équine"))
        self.assertNotIn("Élémentaire", cap("Elfe des mers", "Ami de la mer"))
        self.assertEqual(DB.race_languages("Elfe des mers"), ["Commun", "Au choix"])
        self.assertEqual(sheet("Elfe des mers").race_rule()["alternative"], [1, 1, 1])

    def test_earth_genasi_pass_without_trace_at_5(self):
        unlocked = {lvl: {s["nom"]: s["debloque"] for s in sheet("Genasi de terre", lvl).racial_spells()}
                    for lvl in (3, 5)}
        self.assertFalse(unlocked[3]["Passage sans trace"])
        self.assertTrue(unlocked[5]["Passage sans trace"])
        self.assertIn("plancher", cap("Genasi de terre", "Marche sur la terre"))


class TransformationsTests(unittest.TestCase):
    """v54 — la tuile d'une transformation d'espèce active son effet ; un second clic y met fin."""

    def race_eng(self, race, lvl=5):
        ch = Engine.new_character(DB)
        ch.race = race
        ch.classes = [{"nom": "Guerrier", "niveau": lvl, "sous_classe": "", "pv_jets": []}]
        eng = Engine(DB, ch)
        eng.normalize()
        return eng

    def act(self, eng, name):
        return next(a for a in eng.race_actions() if a["nom"] == name)

    def test_effet_par_espece(self):
        for race, trait, effect in (("Goliath (2024)", "Forme de géant", "forme_de_geant"),
                                    ("Kitsune", "Forme hybride", "forme_hybride"),
                                    ("Drakéide chromatique", "Protection chromatique", "protection_chromatique"),
                                    ("Nain", "Connaissance de la pierre", "connaissance_pierre"),
                                    ("Aasimar protecteur", "Âme radieuse", "ame_radieuse_2014"),
                                    ("Aasimar fléau", "Consomption radiante", "consomption_radiante_2014"),
                                    ("Aasimar déchu", "Voile nécrotique", "voile_necrotique_2014")):
            with self.subTest(race=race):
                eng = self.race_eng(race)
                a = self.act(eng, trait)
                self.assertTrue(eng.use_class_action(a["id"])["ok"])
                self.assertEqual(eng.ch.effets_actifs, [effect])
                self.assertTrue(eng.use_class_action(a["id"])["ok"])          # fin, sans coût
                self.assertEqual(eng.ch.effets_actifs, [])

    def test_forme_de_geant_et_ailes(self):
        eng = self.race_eng("Goliath (2024)")
        speed = eng.speed()
        eng.use_class_action(self.act(eng, "Forme de géant")["id"])
        self.assertEqual(eng.speed(), speed + 3)
        eng = self.race_eng("Aasimar protecteur")
        eng.use_class_action(self.act(eng, "Âme radieuse")["id"])
        self.assertEqual(eng.other_speeds().get("vol"), 9)

    def test_revelation_celeste_2024_choisie_a_chaque_fois(self):
        eng = self.race_eng("Aasimar")
        a = self.act(eng, "Révélation céleste")
        self.assertEqual(a["choix"], "forme")
        self.assertEqual([o["nom"] for o in a["options_effet"]],
                         ["Ailes célestes", "Rayonnement intérieur", "Linceul nécrotique"])
        eng.use_class_action(a["id"], choice="Ailes célestes")
        self.assertEqual(eng.ch.effets_actifs, ["revelation_ailes"])
        self.assertEqual(eng.other_speeds().get("vol"), eng.speed())        # vol = vitesse de marche
        eng.use_class_action(a["id"])
        self.assertEqual(eng.ch.effets_actifs, [])

    def test_revelation_celeste_multivers_definitive(self):
        eng = self.race_eng("Aasimar (Multivers)")
        self.assertIn("espece:revelation", [s["key"] for s in eng.race_option_sets()])
        eng.ch.options_classe["espece:revelation"] = ["Linceul nécrotique"]
        eng.normalize()
        a = self.act(eng, "Révélation céleste")
        self.assertNotIn("choix", a)
        eng.use_class_action(a["id"])
        self.assertEqual(eng.ch.effets_actifs, ["revelation_linceul"])


if __name__ == "__main__":
    unittest.main()
