"""v60 — attaques à plusieurs types de dégâts : chaque bonus au toucher garde son type, créatures alliées (second type,
poison selon le JS), sorts 2024 au type variable, Morsure du vampire."""
from __future__ import annotations

import json
import random
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from core import dice as D  # noqa: E402
from core.data_loader import Database  # noqa: E402
from core.engine import Engine  # noqa: E402

DB = Database(ROOT / "data")
SWORD = {"nom": "Épée longue"}


def hero(cls: str, ed: int, lvl: int, sub: str = "") -> Engine:
    ch = Engine.new_character(DB)
    ch.edition_mode = str(ed)
    ch.classes = [{"nom": cls, "niveau": lvl, "sous_classe": sub, "pv_jets": [], "edition": ed}]
    eng = Engine(DB, ch)
    eng.normalize()
    return eng


class BonusTests(unittest.TestCase):
    def test_type_lu_dans_un_texte(self):
        self.assertEqual(D.damage_type_in("radiants ou nécrotiques"), "radiants")       # le premier cité
        self.assertEqual(D.dealt_type("lui infliger 1d8 dégâts supplémentaires de tonnerre."), "tonnerre")
        self.assertEqual(D.dealt_type("1d8 dégâts supplémentaires du même type que l'arme"), "")

    def test_frappe_divine_selon_le_domaine(self):
        for sub, kind in (("Domaine de la Tempête", "tonnerre"), ("Domaine de la Vie", "radiants"),
                          ("Domaine de la Guerre", "")):
            eng = hero("Clerc", 2014, 8, sub)
            self.assertEqual(eng.divine_strike_type(), kind, sub)
            opts = eng.on_hit_options(SWORD)
            self.assertEqual(eng.apply_on_hit(opts, ["frappe_divine"]),
                             [("Frappe divine" + (" ({})".format(kind) if kind else ""), "1d8")])

    def test_bonus_propose_une_seule_fois(self):
        eng = hero("Clerc", 2014, 8, "Domaine de la Vie")

        def strikes():
            opts = eng.on_hit_options(SWORD, eng.weapon_damage_spec(SWORD).options)
            return [o["key"] for o in opts if o["label"].startswith("Frappe divine")]
        self.assertEqual(strikes(), ["frappe_divine"])
        eng.ch.combat_etat = {"debut": 1}                 # en combat : une fois par tour
        eng.apply_on_hit(eng.on_hit_options(SWORD), ["frappe_divine"])
        self.assertEqual(strikes(), [])                   # une fois par tour

    def test_lames_magiques(self):
        for lvl, dice in ((1, None), (5, "1d8"), (11, "2d8")):
            eng = hero("Magicien", 2014, lvl)
            eng.known_spell_names = lambda: ["Lame retentissante"]
            opts = eng.on_hit_options(SWORD)
            self.assertEqual(eng.apply_on_hit(opts, ["lame_retentissante"]),
                             [("Lame retentissante (tonnerre)", dice)] if dice else [])

    def test_malefice_et_faveur_divine(self):
        eng = hero("Occultiste", 2014, 5)
        eng.ch.concentration = "Maléfice"
        out = eng.apply_on_hit(eng.on_hit_options(SWORD), ["conc:malefice"])
        self.assertEqual(out, [("Maléfice (nécrotiques)", "1d6")])
        eng = hero("Paladin", 2014, 5)
        eng.ch.effets_actifs = ["faveur_divine"]
        spec = eng.weapon_damage_spec(SWORD)
        self.assertEqual(spec.parts[-1], ("1d4", "radiants"))
        eng.ch.effets_actifs = ["arme_elementaire"]       # type au choix : pas « acide » d'office
        self.assertNotEqual(eng.weapon_damage_spec(SWORD).parts[-1][1], "acide")


class CreatureTests(unittest.TestCase):
    def setUp(self):
        self.eng = hero("Magicien", 2014, 9)

    def attack(self, eid):
        a = next(a for a in DB.entities[eid]["actions"] if a.get("damage_dice") and a.get("attack_type") != "none")
        return {"id": eid, "uid": "x", "nom": DB.entities[eid]["name"]}, a

    def test_second_type_lance_avec_l_attaque(self):
        inst, a = self.attack("momie")
        spec = self.eng.creature_damage_spec(inst, a)
        self.assertEqual((spec.formula, spec.parts), ("2d6+3+3d6", [("2d6+3", "contondant"), ("3d6", "nécrotique")]))
        crit = self.eng.creature_damage_spec(inst, a, True)
        self.assertEqual(crit.parts, [("4d6+3", "contondant"), ("6d6", "nécrotique")])
        res = D.roll_damage(crit, random.Random(1))
        self.assertEqual(sum(v for _k, v in D.typed_totals(crit.parts, res)), res.total)

    def test_poison_selon_le_js(self):
        inst, a = self.attack("serpent_venimeux")
        self.assertEqual(self.eng.creature_damage_spec(inst, a).parts, [])
        self.assertEqual(self.eng.creature_extra(a), {"degats": "2d4", "type": "poison", "moitie": True,
                                                      "js": "JS de Constitution DD 10"})

    def test_second_type_lu_dans_le_texte(self):
        for eid, dice, kind, js in (("srd_crapaud_geant", "1d10", "poison", False), ("srd_azer", "1d6", "feu", False),
                                    ("srd_guepe_geante", "3d6", "poison", True)):
            extra = self.eng.creature_extra(self.attack(eid)[1])
            self.assertEqual((extra["degats"], extra["type"], bool(extra["js"])), (dice, kind, js), eid)
        for eid in ("srd_magmatique", "diable_barbu"):    # brûlure ou blessure des tours suivants : pas au toucher
            if eid in DB.entities:
                self.assertEqual(self.eng.creature_extra(self.attack(eid)[1]), {}, eid)


class DonneesTests(unittest.TestCase):
    def test_sorts_2024_au_type_variable(self):
        for name, kind in (("Rayons prismatiques (2024)", "selon la couleur"),
                           ("Esprits gardiens (2024)", "radiant ou nécrotique"),
                           ("Bouclier de feu (2024)", "feu ou froid")):
            self.assertEqual(DB.spells[name]["type_degats"], kind)

    def test_morsure_du_vampire(self):
        rows = json.loads((ROOT / "data" / "bestiaire_mj.json").read_text("utf-8"))["bestiaire_mj"]["monstres"]
        acts = {a["nom"].split(" (")[0]: a for a in next(m for m in rows if m["id"] == "vampire")["actions"]}
        self.assertEqual((acts["Morsure"]["toucher"], acts["Morsure"]["degats"]), (9, "1d6+4"))
        self.assertIn("10 (3d6) dégâts nécrotiques", acts["Morsure"]["texte"])
        self.assertNotIn("Morsure", acts["Mains nues"]["texte"])


if __name__ == "__main__":
    unittest.main()
