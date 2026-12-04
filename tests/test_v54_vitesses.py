"""v54 — Audit des vitesses spéciales des espèces (vol, nage, escalade) : valeurs, vol interdit en armure,
variante du Tieffelin de la Côte des Épées, vols temporaires (Vol draconique, Vol gemme), vitesse de marche du
Drakéide diamantin."""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from core.data_loader import Database  # noqa: E402
from core.engine import Engine  # noqa: E402

DB = Database(ROOT / "data")


def sheet(race: str, opts: dict | None = None, armor: str = "", ed: int = 2014, lvl: int = 5) -> Engine:
    ch = Engine.new_character(DB)
    ch.edition_mode = str(ed)
    ch.race = race
    ch.classes = [{"nom": "Guerrier", "niveau": lvl, "sous_classe": "", "pv_jets": [], "edition": ed}]
    ch.options_classe = dict(opts or {})
    if armor:
        ch.armure["nom"] = armor
    eng = Engine(DB, ch)
    eng.normalize()
    return eng


class VitessesDesEspecesTests(unittest.TestCase):
    REF = {"Aarakocra": {"vol": 9}, "Owlin": {"vol": 9}, "Fadette": {"vol": 9}, "Dhampir": {"escalade": 10.5},
           "Tabaxi": {"escalade": 9}, "Hadozi": {"escalade": 9}, "Grung": {"escalade": 7.5}, "Triton": {"nage": 9},
           "Elfe des mers": {"nage": 9}, "Genasi d'eau": {"nage": 9}, "Homme lézard": {"nage": 9},
           "Locathah": {"nage": 9}, "Giff": {"nage": 9}, "Humain": {}, "Kenku": {}, "Tortle": {}}

    def test_table(self):
        for race, speeds in self.REF.items():
            with self.subTest(espece=race):
                self.assertEqual(sheet(race).other_speeds(), speeds)

    def test_marche_du_drakeide_diamantin(self):
        self.assertEqual(sheet("Drakéide diamantin").speed(), 9)          # et non 1 m (« 1 minute »)

    def test_vol_interdit_en_armure(self):
        for race in ("Aarakocra", "Owlin", "Fadette"):
            with self.subTest(espece=race):
                self.assertEqual(sheet(race, armor="Cuir").other_speeds(), {"vol": 9})
                self.assertEqual(sheet(race, armor="Demi-plate").other_speeds(), {})
                self.assertEqual(sheet(race, armor="Cotte de mailles").other_speeds(), {})

    def test_hybride_simic(self):
        self.assertEqual(sheet("Hybride Simic", {"espece:simic": ["Grimpeur agile"]}).other_speeds(), {"escalade": 9})
        self.assertEqual(sheet("Hybride Simic", {"espece:simic": ["Adaptation aquatique"]}).other_speeds(), {"nage": 9})


class TieffelinDeLaCoteTests(unittest.TestCase):

    def spells(self, eng: Engine) -> list[str]:
        return [s["nom"] for s in eng.racial_spells()]

    def test_heritage_infernal_par_defaut(self):
        eng = sheet("Tieffelin féral")
        self.assertEqual(self.spells(eng), ["Thaumaturgie", "Représailles infernales", "Ténèbres"])
        self.assertEqual(eng.other_speeds(), {})

    def test_variantes(self):
        key = "espece:variante_tieffelin"
        self.assertEqual(self.spells(sheet("Tieffelin féral", {key: ["Feu infernal"]})),
                         ["Thaumaturgie", "Mains brûlantes", "Ténèbres"])
        self.assertEqual(self.spells(sheet("Tieffelin féral", {key: ["Langue du diable"]})),
                         ["Moquerie cruelle", "Charme-personne", "Discours captivant"])
        eng = sheet("Tieffelin féral", {key: ["Ailé"]})
        self.assertEqual((self.spells(eng), eng.other_speeds()), ([], {"vol": 9}))
        self.assertEqual(sheet("Tieffelin féral", {key: ["Ailé"]}, armor="Demi-plate").other_speeds(), {"vol": 9})
        self.assertEqual(sheet("Tieffelin féral", {key: ["Ailé"]}, armor="Harnois").other_speeds(), {})


class VolsTemporairesTests(unittest.TestCase):

    def test_vol_draconique_et_vol_gemme(self):
        for race, ed, fx in (("Drakéide (2024)", 2024, "vol_draconique"), ("Drakéide diamantin", 2014, "vol_gemme")):
            with self.subTest(espece=race):
                self.assertFalse([a for a in sheet(race, ed=ed, lvl=4).race_actions() if a.get("effet") == fx])
                eng = sheet(race, ed=ed)
                act = next(a for a in eng.race_actions() if a.get("effet") == fx)
                eng.use_class_action(act["id"])
                self.assertEqual(eng.other_speeds(), {"vol": eng.speed()})

    def test_vol_draconique_dissipe_si_neutralise(self):
        eng = sheet("Drakéide (2024)", ed=2024)
        eng.add_effect("vol_draconique")
        eng.add_effect("etourdi")
        self.assertNotIn("vol_draconique", eng.ch.effets_actifs)


if __name__ == "__main__":
    unittest.main()
