"""Sorts qui renforcent les attaques (core/attack_boons.py, buff_spells._ATK)."""
import unittest

from core import buff_spells as BS
from core.rules import norm
from tests.test_v77_effets_objets import DB, make


def hero(*fx, edition=2014, level=5, cls="Magicien", weapon="Épée longue", **power):
    e = make()
    e.ch.classes = [{"nom": cls, "niveau": level, "sous_classe": "", "pv_jets": [], "edition": edition}]
    e.ch.edition_mode = str(edition)
    e.ch.methode = "manuel"
    e.ch.scores_manuel.update({"Force": 10, "Dextérité": 14, "Intelligence": 18, "Sagesse": 18 if cls == "Druide" else 10})
    e.ch.combat_etat = {"round": 1}
    e.ch.armes_cac, e.ch.armes_distance = [{"nom": weapon}], [{"nom": "Arc long"}]
    e.ch.equipement = list(e.ch.equipement) + [{"nom": "Flèches", "qte": 40}]
    e.normalize()
    for k in fx:
        e.apply_spell_effect(k, power.get("lvl", 0) or 1)
    return e


SWORD, BOW = (lambda e: e.ch.armes_cac[0]), (lambda e: e.ch.armes_distance[0])


class Renforts(unittest.TestCase):
    def test_chaque_sort_a_son_effet(self):
        e = hero()
        for nom, n in (("Arme sacrée", 1), ("Transformation de Tenser", 1), ("Flèches enflammées", 1), ("Gardien de la nature", 2),
                       ("Voile spirituel", 3), ("Absorption des éléments", 5), ("Frappe du zéphyr", 1), ("Lame d'ombres", 1),
                       ("Invocation d'élémentaires mineurs (2024)", 1), ("Coup au but", 1), ("Gourdin magique", 1),
                       ("Gourdin magique (2024)", 1), ("Foulée d'Ashardalon", 1), ("Escapade cinétique", 1)):
            self.assertEqual(len(e.buff_options(nom)), n, nom)

        self.assertEqual((e.buff_options("Coup au but (2024)"), e.buff_options("Invocation d'élémentaires mineurs")), ([], []))

    def test_des_ajoutes(self):
        f = lambda e, s: e.weapon_damage_spec(s(e)).formula
        self.assertIn("+2d8", f(hero("arme_sacree_sort"), SWORD))
        self.assertIn("+2d12", f(hero("transformation_tenser"), BOW))
        self.assertIn("+1d6", f(hero("fleches_enflammees"), BOW))
        self.assertNotIn("+1d6", f(hero("fleches_enflammees"), SWORD))
        self.assertIn("+1d6", f(hero("gardien_bete"), SWORD))
        self.assertNotIn("+1d6", f(hero("gardien_bete"), BOW))
        e = hero("arme_sacree_sort")
        self.assertNotIn("2d8", e.weapon_damage_spec(e.unarmed_slot()).formula)
        self.assertIn(("2d8", "radiants"), e.weapon_damage_spec(SWORD(e)).parts)

    def test_tenser(self):
        e = hero("transformation_tenser")
        self.assertEqual((e.ch.pv_temporaires, e.attacks_per_action(), e.spell_block_reason()[0]), (50, 2, "tenser"))
        self.assertTrue(e.weapon_attack_spec(SWORD(e)).avantage)
        self.assertTrue(e.weapon_stats(SWORD(e))["maitrise"])
        self.assertTrue(all(r["maitrise"] for r in e.save_rows() if r["carac"] in ("Force", "Constitution")))

    def test_gardien(self):
        b, a = hero("gardien_bete"), hero("gardien_arbre")
        self.assertTrue(b.weapon_attack_spec(SWORD(b)).avantage)
        self.assertFalse(b.weapon_attack_spec(BOW(b)).avantage)
        self.assertTrue(a.weapon_attack_spec(BOW(a)).avantage)
        self.assertFalse(a.weapon_attack_spec(SWORD(a)).avantage)
        self.assertEqual((a.ch.pv_temporaires, b.speed() - a.speed()), (10, 3.0))
        self.assertTrue(a.save_spec("Constitution").avantage)

    def test_douze_fleches(self):
        e = hero("fleches_enflammees", lvl=4)
        e.ch.concentration = "Flèches enflammées"
        for i in range(14):
            self.assertIn("fleches_enflammees", e.ch.effets_actifs, i)
            e.fire_ammo(BOW(e))
        self.assertEqual((e.ch.effets_actifs, e.ch.concentration), ([], ""))

    def test_zephyr_une_seule_fois(self):
        e = hero("frappe_zephyr")
        ask = lambda: [o["source"] for o in e.situational_options(e.weapon_attack_spec(SWORD(e)))]
        self.assertIn("Frappe du zéphyr", ask())
        v = e.speed()
        self.assertTrue(e.before_attack_roll(["Frappe du zéphyr"]))
        self.assertEqual((e.speed() - v, "Frappe du zéphyr" in ask()), (9.0, False))
        opts = e.on_hit_options(SWORD(e))
        o = next(x for x in opts if x["key"] == "zephyr")
        self.assertEqual(e.apply_on_hit(opts, [o["key"]]), [("Frappe du zéphyr (force)", "1d8")])
        self.assertFalse(any(x["key"] == "zephyr" for x in e.on_hit_options(SWORD(e))))
        e.new_round()
        self.assertEqual(e.speed(), v)
        e.apply_spell_effect("frappe_zephyr", 1)           # relancé : de nouveau possible
        self.assertIn("Frappe du zéphyr", ask())
        e.before_attack_roll(["Frappe du zéphyr"])
        e.before_attack_roll([])                          # l'attaque a manqué : perdue à la suivante
        self.assertFalse(any(x["key"] == "zephyr" for x in e.on_hit_options(SWORD(e))))

    def test_absorption(self):
        e = hero("absorption_feu", lvl=2)
        self.assertEqual(e.damage_after_defenses(20, "feu", True)[0], 10)
        self.assertFalse(any(x["key"] == "absorption" for x in e.on_hit_options(SWORD(e))))
        e.new_round()
        self.assertEqual(e.damage_after_defenses(20, "feu", True)[0], 20)
        opts = e.on_hit_options(SWORD(e))
        self.assertEqual(next(x for x in opts if x["key"] == "absorption")["dice"], "2d6")
        self.assertFalse(any(x["key"] == "absorption" for x in e.on_hit_options(BOW(e))))
        e.apply_on_hit(opts, ["absorption"])
        self.assertNotIn("absorption", e.ch.etat_classe)

    def test_esprits(self):
        e = hero("voile_spirituel_froid", "elementaires_mineurs", lvl=5)
        for slot, on in ((SWORD(e), True), (BOW(e), False), (None, False)):
            opts = {o["key"]: o for o in e.on_hit_options(slot)}
            self.assertEqual((opts["voile_spirituel"]["dice"], opts["voile_spirituel"]["coche"]), ("2d8", on))
            self.assertEqual((opts["elementaires:acide"]["dice"], opts["elementaires:acide"]["coche"],
                              opts["elementaires:feu"]["coche"]), ("4d8", on, False))
        opts = e.on_hit_options(SWORD(e))
        self.assertEqual(len(e.apply_on_hit(opts, ["elementaires:acide", "elementaires:feu"])), 1)

    def test_lame_d_ombres(self):
        e = hero("lame_ombres", lvl=3, cls="Roublard")
        t = next(t for t in e.turn_actions() if t["id"] == "arme:lame_ombres")
        self.assertTrue(t["disponible"])
        r = e.use_turn_action("arme:lame_ombres")
        self.assertTrue(r["degats"].formula.startswith("3d8"))
        self.assertEqual((r["degats"].damage_type, e.weapon_stats(r["slot"])["carac"]), ("psychiques", "Dextérité"))
        self.assertIn("sournoise", [o["key"] for o in e.on_hit_options(r["slot"])])
        self.assertIn("Lame d'ombres", [o["source"] for o in e.situational_options(r["attaque"])])
        e.remove_effect("lame_ombres")
        self.assertFalse(any(t["id"] == "arme:lame_ombres" for t in e.turn_actions()))

    def test_lame_d_ombres_lancee(self):
        e = hero("lame_ombres", cls="Roublard")
        tile = lambda k: next((t for t in e.turn_actions() if t["id"] == k), None)
        self.assertIsNone(tile("rappel:lame_ombres"))
        r = e.use_turn_action("arme:lame_ombres:lancer")
        self.assertTrue(r["lancer"])
        self.assertEqual(e.slot_ranges(r["slot"]), (6.0, 18.0))
        self.assertIn("disparaît", e.throw_weapon(r["slot"]))
        self.assertIsNone(tile("arme:lame_ombres:lancer"))
        self.assertFalse(tile("rappel:lame_ombres")["disponible"])          # pas avant la fin du tour
        e.end_turn()
        e.new_round()
        self.assertFalse(tile("arme:lame_ombres")["disponible"])
        self.assertEqual((tile("rappel:lame_ombres")["type"], tile("rappel:lame_ombres")["disponible"]), ("Action bonus", True))
        self.assertTrue(e.use_turn_action("rappel:lame_ombres")["ok"])
        self.assertTrue(e.ch.tour_bonus and not e.ch.tour_action)
        self.assertTrue(tile("arme:lame_ombres:lancer")["disponible"])       # relancée dans le même tour, avec l'action
        self.assertIsNone(tile("rappel:lame_ombres"))

    def test_gourdin(self):
        for ed, lvl, die, ty in ((2014, 20, "1d8", "contondants"), (2024, 5, "1d10", "force"), (2024, 17, "2d6", "force")):
            e = hero("gourdin_magique", edition=ed, level=lvl, cls="Druide", weapon="Bâton de combat")
            st = e.weapon_stats(SWORD(e))
            self.assertTrue(st["degats"].startswith(die), st["degats"])
            self.assertEqual((st["carac"], norm(st["type_degats"])[:5]), ("Sagesse", ty[:5]))
        e = hero("gourdin_magique", cls="Druide")         # une épée n'en profite pas
        self.assertEqual(e.weapon_stats(SWORD(e))["carac"], "Force")

    def test_coup_au_but(self):
        e = hero("coup_au_but")
        e.ch.concentration = "Coup au but"
        r = e.use_turn_action("arme:armes_cac:0")
        self.assertTrue(r["attaque"].avantage)
        self.assertEqual((e.ch.effets_actifs, e.ch.concentration), ([], ""))
        self.assertEqual(e.spell_rounds(DB.find_spell("Coup au but")), 2)
        e = hero(edition=2024)
        e.ch.tour_action = True
        e.ch.etat_classe["sort_impact"] = {"sort": "Coup au but (2024)", "lame": "prete"}
        self.assertTrue(next(t for t in e.turn_actions() if t["id"] == "arme:armes_distance:0")["disponible"])
        st = e.weapon_stats(BOW(e))
        self.assertEqual((st["carac"], st["type_degats"]), ("Intelligence", "radiants"))

    def test_vitesse(self):
        v = hero().speed()
        self.assertEqual(hero("escapade_cinetique").speed() - v, 3.0)
        self.assertEqual(hero("foulee_ashardalon", lvl=5).speed() - v, 9.0)

    def test_dessins_et_forces(self):
        from core import effects as FX
        from core.art_etats import effect_body
        for k in [s[0] for s in BS._ATK] + ["zephyr_elan"]:
            self.assertTrue(effect_body(k, FX.EFFECTS[k]["nom"]), k)


if __name__ == "__main__":
    unittest.main()
