"""v55 : une tuile de sous-classe 2014 ne s'affiche sur une fiche 2024 que si la sous-classe 2024 a l'aptitude
correspondante (nom 2024 via TILE_FEATURE_2024) ; sinon elle est masquée (TILES_HIDDEN_2024)."""
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from core.data_loader import Database  # noqa: E402
from core.engine import Engine  # noqa: E402
from core.class_tiles import TILES  # noqa: E402

DB = Database(ROOT / "data")
CLASSES = ["Barbare", "Barde", "Clerc", "Druide", "Ensorceleur", "Guerrier", "Magicien", "Moine", "Occultiste",
           "Paladin", "Rôdeur", "Roublard"]


def sheet(cls, sub):
    ch = Engine.new_character(DB)
    ch.classes = [{"nom": cls, "niveau": 20, "sous_classe": "", "pv_jets": []}]
    eng = Engine(DB, ch)
    eng.normalize()
    eng.set_edition_mode("2024")
    ch.classes[0]["sous_classe"] = sub
    eng.normalize()
    return eng


class Tuiles2024Tests(unittest.TestCase):
    def test_aucune_tuile_2014_sans_aptitude_2024(self):
        by_id = {t["id"]: t for t in TILES}
        orphans = []
        for cls in CLASSES:
            base = sheet(cls, "")
            subs = [s["nom"] for s in base.db.subclasses(cls) if str(s.get("edition", "")) == "2024"]
            for sub in subs:
                eng = sheet(cls, sub)
                for a in eng.class_actions():
                    t = by_id.get(a["id"])
                    if t and t.get("sc") and not t.get("ed") and not eng.tile_feature_2024(t):
                        orphans.append("{} / {} : {}".format(cls, sub, a["nom"]))
        self.assertEqual(orphans, [])

    def test_exemples(self):
        eng = sheet("Ensorceleur", "Sorcellerie draconique")
        ids = {a["id"] for a in eng.class_actions()}
        self.assertNotIn("cap:presence_draconique", ids)
        eng = sheet("Clerc", "Domaine de la lumière")
        a = next(a for a in eng.class_actions() if a["id"] == "cap:couronne_lumiere")
        self.assertEqual(a["nom"], "Halo de lumière")


if __name__ == "__main__":
    unittest.main()
