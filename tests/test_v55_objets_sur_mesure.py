"""v55 : objets sur mesure tenus en main ou portés en armure, sorts accordés par le MJ (retours de l'interface web)."""
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from core.data_loader import Database  # noqa: E402
from core.engine import Engine  # noqa: E402

DB = Database(ROOT / "data")


def fresh():
    ch = Engine.new_character(DB)
    ch.classes = [{"nom": "Guerrier", "niveau": 3, "sous_classe": "", "pv_jets": []}]
    e = Engine(DB, ch)
    e.normalize()
    return e, ch


def doll(e):
    return {k: v["nom"] for k, v in e.paperdoll().items()}


class ObjetSurMesureTenuTests(unittest.TestCase):
    def test_baton_tenu_en_main_et_attaque_comme_baton_de_combat(self):
        e, ch = fresh()
        name = e.add_custom_magic_item("armure de terreur", "Bâton", "rare")   # le nom ne décide plus de la case
        i = len(ch.objets_magiques) - 1
        self.assertEqual(ch.objets_magiques[i]["base"], "Bâton de combat")
        ok, _msg = e.equip_from_bag(e.bag_key(i))
        self.assertTrue(ok)
        self.assertEqual(doll(e)["main_principale"], name + " (Bâton de combat)")
        self.assertEqual(ch.armes_cac[0]["nom"], "Bâton de combat")
        self.assertTrue(e.weapon_stats(ch.armes_cac[0]))

    def test_baguette_en_main_libre_puis_remplacee(self):
        e, ch = fresh()
        e.add_custom_magic_item("Bâton d'ordre", "Bâton", "rare")
        e.equip_from_bag(e.bag_key(0))
        e.add_custom_magic_item("Baguette d'ordre", "Baguette", "rare", case="mains")
        ok, _msg = e.equip_from_bag(e.bag_key(1))
        self.assertTrue(ok)
        self.assertEqual(doll(e)["main_secondaire"], "Baguette d'ordre")      # la main libre d'abord
        ok, msg = e.equip_from_bag(e.bag_key(1), "main_principale")
        self.assertIn("remplace", msg)
        self.assertEqual(doll(e)["main_principale"], "Baguette d'ordre")
        self.assertFalse(ch.objets_magiques[0]["equipe"])
        e.equip_from_bag(e.bag_key(0), "main_principale")                     # le bâton revient : la baguette part
        self.assertFalse(ch.objets_magiques[1]["equipe"])

    def test_case_armure_libere_l_armure(self):
        e, ch = fresh()
        ch.equipement.append({"nom": "Cotte de mailles", "qte": 1})
        e.equip_from_bag("Cotte de mailles", "armure")
        e.add_custom_magic_item("Plastron d'ombre", "Armure", "rare", case="armure")
        e.equip_from_bag(e.bag_key(len(ch.objets_magiques) - 1))
        self.assertEqual(doll(e)["armure"], "Plastron d'ombre")
        self.assertEqual(ch.armure["nom"], "Aucune armure")
        e.equip_from_bag("Cotte de mailles", "armure")
        self.assertFalse(ch.objets_magiques[-1]["equipe"])

    def test_aucune_case(self):
        e, ch = fresh()
        e.add_custom_magic_item("Pierre porte-bonheur", "Objet merveilleux", case="aucune")
        e.equip_from_bag(e.bag_key(0))
        self.assertTrue(ch.objets_magiques[0]["equipe"])
        self.assertEqual(ch.objets_magiques[0].get("emplacement", ""), "")


class SortsDuMJTests(unittest.TestCase):
    def test_quatre_modes(self):
        from core.engine_extras import GM_USAGES
        self.assertEqual(GM_USAGES, ["À volonté", "Avec vos emplacements de sort", "1 fois par repos long",
                                     "1 fois par repos court"])

    def test_compteur_et_tuile(self):
        e, ch = fresh()
        e.add_gm_spell("Appel de destrier supérieur", "1 fois par repos long")
        e.add_gm_spell("Boule de feu", "1 fois par repos court")
        tiles = {t["id"]: t for t in e.turn_actions()}
        steed = tiles["sort:Appel de destrier supérieur"]          # 10 minutes d'incantation : tuile quand même
        self.assertEqual(steed["type"], "Gratuit")
        self.assertFalse(steed["ref"]["emplacement"])
        key = e.gm_spell_key("Boule de feu")
        self.assertEqual(tiles["sort:Boule de feu"]["ref"]["limite"], key)
        e.spend_granted_limit(key)
        tile = next(t for t in e.turn_actions() if t["id"] == "sort:Boule de feu")
        self.assertFalse(tile["disponible"])
        self.assertIn("repos court", tile["raison"])
        e.short_rest()
        self.assertEqual(e.granted_limit_left(key), 1)
        steed_key = e.gm_spell_key("Appel de destrier supérieur")
        e.spend_granted_limit(steed_key)
        e.short_rest()
        self.assertEqual(e.granted_limit_left(steed_key), 0)
        e.long_rest()
        self.assertEqual(e.granted_limit_left(steed_key), 1)


if __name__ == "__main__":
    unittest.main()
