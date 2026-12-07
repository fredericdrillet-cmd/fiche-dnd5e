"""v54 — Retours : à la montée de niveau, les sorts de niveau 1+ (connus, grimoire ET sorts à préparer) bloquent la
confirmation comme les tours de magie ; à la création, une compétence déjà accordée ailleurs (don Doué, historique,
choix d'espèce) n'est ni reproposée par un don ni comptée comme choix de classe."""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from core.data_loader import Database  # noqa: E402
from core.engine import Engine  # noqa: E402

DB = Database(ROOT / "data")


def caster(cls: str, ed: int, lvl: int = 1) -> Engine:
    ch = Engine.new_character(DB)
    ch.edition_mode = str(ed)
    ch.scores_achat.update({a: 14 for a in ("Intelligence", "Sagesse", "Charisme")})
    ch.classes = [{"nom": cls, "niveau": lvl, "sous_classe": "", "pv_jets": [], "edition": ed}]
    eng = Engine(DB, ch)
    eng.apply_default_saves()
    eng.normalize()
    return eng


def fill(eng: Engine, sim: Engine, cls: str, leveled: bool = True) -> None:
    """Choisit les sorts dans l'assistant (tours de magie, puis, si demandé, les sorts de niveau 1+)."""
    for _ in range(40):
        todo = eng.level_spells_missing(sim, cls)
        kind = "mineurs" if todo["mineurs"] else "sorts" if todo["sorts"] and leveled else ""
        if not kind:
            return
        opts = [o for o in eng.level_spell_options(sim, cls) if (o["niveau"] == 0) == (kind == "mineurs")]
        if not any(eng.level_learn_spell(sim, cls, o["nom"]) for o in opts[:5]):
            for s in sim.ch.sorts.get(cls, []):
                if (sim.db.find_spell(s["nom"]) or {}).get("niveau") and not s.get("prepare"):
                    if eng.level_set_prepared(sim, cls, s["nom"], True):
                        break


class SortsDeNiveauTests(unittest.TestCase):

    def test_sorts_de_niveau_1_bloquants(self):
        for cls, ed in (("Clerc", 2014), ("Paladin", 2014), ("Barde", 2014), ("Magicien", 2014),
                        ("Clerc", 2024), ("Barde", 2024), ("Ensorceleur", 2024), ("Magicien", 2024)):
            with self.subTest(classe=cls, edition=ed):
                eng = caster(cls, ed)
                if eng.caster(cls):
                    fill(eng, eng, cls)                  # fiche actuelle complète
                sim = eng.simulate_level_up(cls)
                fill(eng, sim, cls, leveled=False)        # seulement les tours de magie
                todo = eng.level_spells_missing(sim, cls)
                self.assertFalse(todo["mineurs"])
                self.assertTrue(todo["sorts"])           # il reste des sorts de niveau 1+ (ou à préparer)
                rep = eng.level_up_report(sim, cls)
                self.assertTrue([m for m in rep["dans_assistant"] if m["kind"] == "sorts"])
                fill(eng, sim, cls)
                self.assertFalse([m for m in eng.level_up_report(sim, cls)["dans_assistant"] if m["kind"] == "sorts"])

    def test_bandeau_de_l_assistant(self):
        from tests import qt_stub
        qt_stub.install()
        import ui.main_window as mw
        from ui.levelup_dialog import LevelUpDialog
        mw.save_settings = lambda data: None
        eng = caster("Clerc", 2024)
        fill(eng, eng, "Clerc")
        win = mw.MainWindow(DB)
        win.engine = eng
        win.refresh_all()
        d = LevelUpDialog(win)
        w = d.spell_widgets["Clerc"]
        self.assertIn("Sorts de niveau 1+ : ", w["reste"].text())
        self.assertTrue(w["tabs"].tabText(1).startswith("⚠"))
        self.assertTrue([m for m in d.pending() if m["kind"] == "sorts"])          # confirmation bloquée


class CompetencesALaCreationTests(unittest.TestCase):

    def sheet(self) -> Engine:
        ch = Engine.new_character(DB)
        ch.edition_mode = "2024"
        ch.race = "Humain (2024)"
        ch.historique = "Charlatan (2024)"                # Tromperie, Escamotage ; don d'origine Doué
        ch.classes = [{"nom": "Guerrier", "niveau": 1, "sous_classe": "", "pv_jets": [], "edition": 2024}]
        eng = Engine(DB, ch)
        eng.apply_default_saves()
        eng.apply_background()
        eng.normalize()
        return eng

    def test_doue_ne_propose_pas_une_competence_maitrisee(self):
        eng = self.sheet()
        s = next(x for x in eng.option_sets() if x["key"] == "don:doue_2024:maitrises")
        self.assertNotIn("Escamotage", s["options"])
        self.assertIn("Athlétisme", s["options"])

    def test_choix_de_classe_sur_une_competence_deja_accordee(self):
        eng = self.sheet()
        key = "don:doue_2024:maitrises"
        eng.ch.options_classe[key] = ["Athlétisme", "Perception", "Arcanes"]
        eng.normalize()
        self.assertIn("Athlétisme", eng.other_skill_grants())
        before = eng.skills_missing()
        # la même compétence cochée aussi comme choix de classe : jamais deux fois la même maîtrise comptée —
        # le don la perd et redemande un choix (l'onglet Compétences refuse d'ailleurs ce clic)
        eng.ch.competences["Athlétisme"] = {"maitrise": True, "expertise": False}
        eng.normalize()
        self.assertEqual(eng.skills_missing(), before - 1)
        s = next(x for x in eng.option_sets() if x["key"] == key)
        self.assertEqual(s["total"] - len(s["chosen"]), 1)
        self.assertTrue(any("Doué" in m["message"] for m in eng.missing_choices()))

if __name__ == "__main__":
    unittest.main()
