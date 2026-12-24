"""v77 — effets exacts des objets magiques (core/item_effects.py) : la table contre les textes officiels, dépenses,
« une fois par aube », options « Touché ! », réactions défensives."""
from __future__ import annotations

import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from core import effects as FX, item_effects as IE  # noqa: E402
from core.rules import norm  # noqa: E402
from tests.test_v54_audit_objets import DB, gear, make, wear  # noqa: E402


def put(eng, name):
    """Objet équipé, arme et armure comprises, à son état le plus fort."""
    if eng.magic_gear_kind(name):
        gear(eng, name)
    else:
        wear(eng, name)
    e = eng.ch.objets_magiques[-1]
    e["equipe"] = True
    states = eng.evolution_states(e)
    if states:
        e["etat_evolution"] = states[-1]
    return e


def power(eng, cle):
    return next(p for p in eng.magic_item_powers() if p.get("cle") == cle)


def flat(value):
    return list(value) if isinstance(value, tuple) else [value]


class TableTests(unittest.TestCase):
    def test_noms_du_catalogue(self):
        for name in list(IE.EFFETS) + list(IE.AU_TOUCHER) + list(IE.AU_TOUCHER_2) + list(IE.RETIRE):
            self.assertIn(name, DB.magic_items)

    def test_nombres_du_texte_officiel(self):
        bad = []
        for name, rows in IE.EFFETS.items():
            text = re.sub(r"\s+", " ", DB.magic_items[name]["description"])
            low = norm(text)
            for p in rows:
                for dc in flat(p["js"][1]) if p.get("js") else []:
                    if isinstance(dc, int) and not re.search(r"\b{}\b".format(dc), text):
                        bad.append((name, p["cle"], "DD", dc))
                if p.get("js") and norm(p["js"][0]) not in low:
                    bad.append((name, p["cle"], p["js"][0]))
                for dice in flat(p["degats"][0]) if p.get("degats") else []:
                    for one in dice.split(" + "):
                        if one not in text.replace(" d", "d"):
                            bad.append((name, p["cle"], one))
                for m in (p.get("vise") or ())[1:2]:
                    if not re.search(r"\b{}(?:,?0+)? ?m".format(str(m).replace(".", "[,.]")), text):
                        bad.append((name, p["cle"], "portée", m))
        for d in (IE.AU_TOUCHER, IE.AU_TOUCHER_2):
            for name, o in d.items():
                text = DB.magic_items[name]["description"]
                if o.get("des") and o["des"] not in text or o.get("js") and str(o["js"][1]) not in text:
                    bad.append((name, "touché", o))
        self.assertEqual(bad, [])

    def test_etats_connus_et_tuiles(self):
        for name, rows in IE.EFFETS.items():
            eng = make("Magicien", 12)
            put(eng, name)
            got = {p.get("cle"): p for p in eng.magic_item_powers()}
            self.assertEqual({p["cle"] for p in rows} - set(got), set(), name)
            self.assertFalse(any(k.endswith(":effet") for k in (p["id"] for p in got.values())), name)
            for p in rows:
                for fx in (p.get("effet"), p.get("exige")):
                    self.assertTrue(not fx or fx in FX.EFFECTS, (name, fx))
            for t in eng.turn_actions():
                self.assertTrue(t["description"])

    def test_charges_de_l_objet_suffisantes(self):
        for name, rows in IE.EFFETS.items():
            total = IE.item_total(DB.magic_items[name])
            for p in rows:
                if p["cout"]:
                    self.assertGreaterEqual(total, p.get("max") or p["cout"], (name, p["cle"], total))


class UsageTests(unittest.TestCase):
    def test_une_fois_par_aube(self):
        eng = make()
        put(eng, "Fléau de Tiamat")
        p = power(eng, "souffle")
        self.assertEqual(eng.item_type_choices(p["id"]), list(IE.ELEMENTS))
        eng.tile_choice = "froid"
        r = eng.use_turn_action(p["id"])
        self.assertTrue(r["ok"], r)
        rule = r["objet"]["regle"]
        self.assertEqual((rule["degats"], rule["type_degats"], rule["js"]["dd"], rule["js"]["succes"]), ("14d6", "froid", 18, "moitie"))
        eng.new_turn()
        eng.ch.tour_action = False
        t = next(x for x in eng.turn_actions() if x["id"] == p["id"])
        self.assertFalse(t["disponible"])
        self.assertIn("repos long", t["raison"])
        self.assertFalse(eng.use_item_power(p["id"])["ok"])
        eng.recharge_magic_items()
        self.assertTrue(eng.use_item_power(p["id"])["ok"])

    def test_charges_multipliees(self):
        eng = make()
        put(eng, "Anneau du bélier")
        p = power(eng, "belier")
        self.assertEqual(eng.item_count_choice(p["id"])["max"], 3)
        self.assertEqual(eng.use_item_power(p["id"], 2)["regle"]["degats"], "4d10")
        self.assertEqual(eng.item_count_choice(p["id"])["max"], 1)

    def test_consomme(self):
        eng = make()
        put(eng, "Perle de force")
        r = eng.use_item_power(power(eng, "lancer")["id"])
        self.assertEqual(r["regle"]["js"]["carac"], "Dextérité")
        self.assertEqual(eng.ch.objets_magiques, [])

    def test_etat_de_l_objet(self):
        eng = make()
        e = put(eng, "Volonté de la Serre")
        self.assertEqual(power(eng, "souffle_feu")["regle"]["js"]["dd"], 17)
        self.assertEqual(power(eng, "souffle_feu")["regle"]["degats"], "5d6")
        e["etat_evolution"] = eng.evolution_states(e)[0]
        self.assertEqual(power(eng, "souffle_feu")["regle"]["js"]["dd"], 13)

    def test_a_activer_d_abord(self):
        eng = make()
        put(eng, "Bouclier du cuirassé ardent")
        self.assertFalse(eng.use_item_power(power(eng, "coup")["id"])["ok"])
        eng.use_item_power(power(eng, "lave")["id"])
        self.assertIn("objet_ardent", eng.ch.effets_actifs)
        r = eng.use_item_power(power(eng, "coup")["id"])
        self.assertEqual(r["regle"]["js"]["dd"], 8 + eng.prof + eng.mod("Force"))

    def test_sort_mal_lu(self):
        for name in IE.RETIRE:
            eng = make()
            put(eng, name)
            self.assertFalse([p for p in eng.magic_item_powers() if p["sort"]], name)

    def test_sorts_gardes(self):
        eng = make()
        put(eng, "Baguette de peur")
        self.assertEqual({p["sort"] or p["cle"] for p in eng.magic_item_powers()}, {"Injonction", "cone"})


class ToucheTests(unittest.TestCase):
    def staff(self, name):
        eng = make()
        put(eng, name)
        eng.ch.armes_cac[0].update(nom="Bâton de combat")
        return eng, eng.ch.armes_cac[0]

    def test_baton_percussif(self):
        eng, slot = self.staff("Bâton percussif")
        opts = [o for o in eng.on_hit_options(slot) if o["key"].startswith("objet:")]
        self.assertEqual([o["dice"] for o in opts], ["1d6", "2d6", "3d6"])
        out = eng.apply_on_hit(opts, [opts[2]["key"], opts[0]["key"]])
        self.assertEqual([d for _l, d in out], ["1d6"])   # une seule case du groupe
        self.assertEqual(eng.ch.objets_magiques[0]["charges_utilisees"], 1)

    def test_baton_de_fletrissement(self):
        eng, slot = self.staff("Bâton de flétrissement")
        o = next(o for o in eng.on_hit_options(slot) if o["key"].startswith("objet:"))
        self.assertEqual(eng.apply_on_hit([o], [o["key"]])[0][1], "2d10")
        self.assertEqual(eng.last_on_hit_saves[0]["dd"], 15)

    def test_tonnerre_une_fois_par_aube(self):
        eng, slot = self.staff("Bâton de tonnerre et de foudre")
        opts = [o for o in eng.on_hit_options(slot) if o["key"].startswith("objet:")]
        self.assertEqual(len(opts), 2)
        eng.apply_on_hit(opts, [o["key"] for o in opts])
        self.assertFalse([o for o in eng.on_hit_options(slot) if o["key"].startswith("objet:")])

    def test_arme_tenue_seulement(self):
        eng = make()
        slot = gear(eng, "Tueuse de géants")
        self.assertTrue([o for o in eng.on_hit_options(slot) if o["key"].startswith("objet:")])
        self.assertFalse([o for o in eng.on_hit_options({"nom": "Dague", "bonus": 0}) if o["key"].startswith("objet:")])


class DefenseTests(unittest.TestCase):
    def test_embleme_gardien(self):
        eng = make()
        put(eng, "Emblème gardien")
        o = next(o for o in eng.defense_options("attaque") if o.get("objet"))
        self.assertTrue(eng.use_defense(o)["normal"])
        self.assertEqual(eng.ch.objets_magiques[0]["charges_utilisees"], 1)

    def test_gants(self):
        eng = make()
        put(eng, "Gants piégeurs de projectiles")
        self.assertFalse([o for o in eng.defense_options("degats", melee=True) if o.get("objet")])
        o = next(o for o in eng.defense_options("degats", melee=False) if o.get("objet"))
        self.assertGreaterEqual(eng.use_defense(o)["reduction"], 0)


if __name__ == "__main__":
    unittest.main()
