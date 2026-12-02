"""v54 : limites connues levées (magie sauvage 58/64/95/96, Déluge, Baguette des merveilles, portée des armes lancées
et des sorts, fabrication payée, outil + compétence 2024, arme de pacte à la mort)."""
import json
import random
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from core.data_loader import Database  # noqa: E402
from core.engine import Engine  # noqa: E402

DB = Database(ROOT / "data")


def sheet(cls="Guerrier", lvl=5, sub="", edition="2014"):
    ch = Engine.new_character(DB)
    ch.classes = [{"nom": cls, "niveau": lvl, "sous_classe": sub, "pv_jets": []}]
    eng = Engine(DB, ch)
    eng.normalize()
    if edition == "2024":
        eng.set_edition_mode("2024")
        eng.normalize()
    return eng


class WildSurgeTests(unittest.TestCase):
    def test_58_slow_on_low_roll(self):
        rows = json.loads((ROOT / "data/tables/magie_sauvage_maison.json").read_text(encoding="utf-8"))
        rows = rows.get("lignes", rows) if isinstance(rows, dict) else rows
        text = json.dumps(rows, ensure_ascii=False)
        self.assertIn('["lenteur", "hate"]', text)

    def test_64_free_metamagic(self):
        eng = sheet("Ensorceleur", 6)
        eng.surge_metamagic_answer(True, "Sort prudent")
        self.assertEqual(eng.surge_metamagic_cost("Sort prudent", 1)[0], 0)
        self.assertEqual(eng.surge_metamagic_cost("Sort accéléré", 2)[0], 2)

    def test_95_one_metamagic_usable_and_cheaper(self):
        eng = sheet("Ensorceleur", 6)
        eng.ch.effets_actifs.append("pic_metamagie_un")
        eng.surge_metamagic_one("Sort accéléré")
        self.assertIn("Sort accéléré", eng.surge_metamagic_names([]))
        self.assertEqual(eng.surge_metamagic_cost("Sort accéléré", 2)[0], 1)

    def test_96_all_cheaper_twin_variable(self):
        eng = sheet("Ensorceleur", 6)
        eng.ch.effets_actifs.append("pic_metamagie_toutes")
        self.assertEqual(eng.surge_metamagic_cost("Sort prudent", 1)[0], 0)
        cost, note = eng.surge_metamagic_cost("Sort jumeau", 1)
        self.assertEqual(cost, 1)
        self.assertIn("niveau du sort", note)

    def test_long_rest_clears_surge_effects(self):
        eng = sheet("Ensorceleur", 6)
        eng.ch.effets_actifs.append("pic_metamagie_toutes")
        eng.surge_metamagic_answer(True, "Sort prudent")
        eng.long_rest()
        self.assertNotIn("pic_metamagie_toutes", eng.ch.effets_actifs)
        self.assertNotIn("pic_metamagie_gratuite", eng.etat)


class MagicItemTests(unittest.TestCase):
    def _equip(self, name):
        eng = sheet()
        eng.add_magic_gear(name, eng.magic_base_options(name)[0], 1)
        eng.equip_magic_gear(len(eng.ch.objets_magiques) - 1)
        return eng

    def test_deluge_riders(self):
        eng = self._equip("Déluge")
        slot = next(s for s in eng.ch.armes_cac + eng.ch.armes_distance if s.get("objet"))
        always, cond = eng.item_damage_riders(slot)
        texts = json.dumps([always, cond], ensure_ascii=False)
        self.assertIn("géant", texts)
        self.assertIn("2d8", texts)

    def test_wand_of_wonder_table(self):
        eng = sheet("Magicien", 5)
        eng.add_magic_item("Baguette des merveilles")
        eng.ch.objets_magiques[-1].update(equipe=True, harmonise=True)
        tiles = [p for p in eng.magic_item_powers() if "merveilles" in p["nom"]]
        self.assertEqual(len(tiles), 1)                                     # une seule tuile « — d100 »
        self.assertTrue(tiles[0]["table"])
        desc = eng.magic_item("Baguette des merveilles")["description"]
        self.assertEqual(eng.item_table_roll(desc, roll=3)["sort"], "Lenteur")
        self.assertEqual(eng.item_table_roll(desc, roll=72)["sort"], "Boule de feu")
        res = eng.use_item_power(tiles[0]["id"], rng=random.Random(1))
        self.assertTrue(res["ok"])
        self.assertIn("d100", res["message"])
        if res.get("sort"):
            self.assertEqual(res["stats"], {"dd": 15})


class RangeTests(unittest.TestCase):
    def test_thrown_weapon(self):
        eng = sheet()
        self.assertTrue(eng.is_thrown_weapon({"nom": "Javeline"}))
        self.assertFalse(eng.is_thrown_weapon({"nom": "Épée longue"}))
        self.assertFalse(eng.is_thrown_weapon({"nom": "Arc long"}))

    def test_spell_attack_range(self):
        eng = sheet("Magicien", 5)
        bolt = DB.find_spell("Trait de feu")
        self.assertEqual(eng.ranged_spell_reach(bolt), 36)
        self.assertFalse(eng.range_check_spell(bolt, 30)["ok"])            # 45 m
        self.assertTrue(eng.range_check_spell(bolt, 20)["ok"])
        self.assertTrue(eng.range_check_spell(bolt, 1)["desavantage"])     # au contact
        self.assertEqual(eng.ranged_spell_reach(DB.find_spell("Poigne électrique")), 0)   # contact


class CraftTests(unittest.TestCase):
    def test_pay_and_spend_time(self):
        eng = sheet("Druide", 1)
        eng.ch.pieces = {"po": 30, "pa": 0, "pc": 0}
        t0 = eng.ch.temps_minutes
        msg = eng.craft_item("Matériel d’herboriste", "potion de guérison", pay=True, spend_time=True)
        self.assertIn("payées", msg)
        self.assertEqual(eng.purse_copper(), 500)
        self.assertEqual(eng.ch.temps_minutes - t0, 8 * 60)

    def test_not_enough_money(self):
        eng = sheet("Druide", 1)
        eng.ch.pieces = {"po": 1}
        n = len(eng.ch.equipement)
        self.assertIn("Pas assez", eng.craft_item("Matériel d’herboriste", "potion de guérison", pay=True))
        self.assertEqual(len(eng.ch.equipement), n)


class ToolSkillTests(unittest.TestCase):
    def test_2024_only_on_tool_checks(self):
        spec = SimpleNamespace(kind="test", tool="Outils de voleur", avantage=[])
        self.assertEqual(sheet("Roublard", 3)._tool_skill_options(spec), [])
        eng = sheet("Roublard", 3, edition="2024")
        self.assertTrue(eng._tool_skill_options(spec))
        self.assertEqual(eng._tool_skill_options(SimpleNamespace(kind="competence", tool="", avantage=[])), [])


class PactDeathTests(unittest.TestCase):
    def test_no_weapon_no_message(self):
        self.assertEqual(sheet("Occultiste", 3).pact_on_death(), "")


def multi(classes, edition="2014"):
    ch = Engine.new_character(DB)
    ch.classes = [{"nom": n, "niveau": lv, "sous_classe": "", "pv_jets": []} for n, lv in classes]
    eng = Engine(DB, ch)
    eng.normalize()
    if edition == "2024":
        eng.set_edition_mode("2024")
        eng.normalize()
    return eng


class Multiclass2024Tests(unittest.TestCase):
    """Table 2024 vérifiée sur « En tant que personnage multiclassé » de chaque classe (data/editions)."""

    def _gained(self, eng, cls):
        src = next(s for s in eng.proficiency_sources() if s["source"] == "{} (multiclassage)".format(cls))
        return src["armures"], src["armes"]

    def test_proficiency_sources_follow_edition(self):
        self.assertIn("Armures intermédiaires", self._gained(multi([("Magicien", 3), ("Druide", 1)]), "Druide")[0])
        self.assertNotIn("Armures intermédiaires",
                         self._gained(multi([("Magicien", 3), ("Druide", 1)], "2024"), "Druide")[0])
        self.assertEqual(self._gained(multi([("Magicien", 3), ("Occultiste", 1)], "2024"), "Occultiste"),
                         (["Armures légères"], []))
        self.assertEqual(self._gained(multi([("Magicien", 3), ("Guerrier", 1)], "2024"), "Guerrier")[1],
                         ["Armes de guerre"])

    def test_half_casters_round_up_in_2024(self):
        self.assertEqual(multi([("Paladin", 3), ("Rôdeur", 3)]).spell_slots()[:2], [3, 0])
        self.assertEqual(multi([("Paladin", 3), ("Rôdeur", 3)], "2024").spell_slots()[:2], [4, 3])

    def test_channel_divinity_uses_do_not_stack(self):
        for ed, want in (("2014", 2), ("2024", 3)):
            eng = multi([("Clerc", 6), ("Paladin", 3)], ed)
            cd = [t for t in eng.resource_trackers() if t.get("key") == "conduit"]
            self.assertEqual([t["total"] for t in cd], [want], ed)

    def test_extra_attack_does_not_stack(self):
        self.assertEqual(multi([("Guerrier", 5), ("Paladin", 5)], "2024").attacks_per_action(), 2)


class HeavyRangedTests(unittest.TestCase):
    def test_small_creature_uses_dex_for_heavy_ranged(self):
        eng = sheet()
        eng.creature_size = lambda: "Petite"
        eng.ch.methode = "manuel"
        eng.ch.scores_manuel.update({"Force": 8, "Dextérité": 14})
        self.assertEqual(eng.heavy_weapon_penalty(DB.weapons["Arc long"]), "")
        self.assertIn("Force", eng.heavy_weapon_penalty(DB.weapons["Hallebarde"]))
        eng.ch.scores_manuel.update({"Force": 14, "Dextérité": 10})
        self.assertIn("Dextérité", eng.heavy_weapon_penalty(DB.weapons["Arc long"]))


if __name__ == "__main__":
    unittest.main()
