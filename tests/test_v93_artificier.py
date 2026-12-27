"""v93 — audit des sept spécialités de l'artificier (règles 2014)."""
import unittest
from unittest import mock

from core.artificier import DESTINY, JOLT, JOLT_HEAL
from core.rules import norm
from tests.test_v58_sous_classes import hero

SWORD = {"nom": "Épée longue", "qualite": "", "bonus": 0, "mains": 1}


def art(sub, lvl=20, **options):
    e = hero("Artificier", lvl, sub, 2014, Intelligence=20)
    e.ch.options_classe.update(options)
    e.ch.armes_cac = [dict(SWORD)]
    e.ch.combat_etat = dict(e.ch.combat_etat or {}, en_combat=True, rounds=1)
    e.start_turn()
    return e


def tiles(e):
    return {t["id"]: t for t in e.turn_actions()}


def use(e, key):
    return e.use_class_action("cap:" + key)


class Alchimiste(unittest.TestCase):
    def test_erudit_alchimique(self):
        e = art("Alchimiste")
        self.assertEqual(e.spell_resolution("Soins", 1, "")["soins"].formula, "1d8+10")
        self.assertIn("+5", e.spell_resolution("Rayon empoisonné", 1, "")["degats"].formula)
        self.assertIn("+5", e.spell_resolution("Trait de feu", 0, "")["degats"].formula)
        self.assertNotIn("+5", str(getattr(e.spell_resolution("Rayon de givre", 0, "")["degats"], "formula", "")))
        self.assertEqual(art("Alchimiste", 4).spell_resolution("Soins", 1, "")["soins"].formula, "1d8+5")

    def test_maitrise_chimique(self):
        e = art("Alchimiste")
        self.assertIn("empoisonne", e.condition_immunities())
        t = tiles(e)
        for k in ("restauration_chimique", "guerison_chimique"):
            self.assertTrue(t["classe:cap:" + k]["disponible"])
        self.assertEqual(e._free_spells("cap:guerison_chimique"), ["Guérison"])
        self.assertNotIn("classe:cap:guerison_chimique", tiles(art("Alchimiste", 14)))

    def test_outils(self):
        for sub, tool in (("Alchimiste", "alchimiste"), ("Artilleur", "menuisier"), ("Armurier", "forgeron"), ("Forgeur d'armes", "forgeron"),
                          ("Cartomancien", "cartes")):
            self.assertTrue(any(tool in norm(x) for x in art(sub, 3).tool_proficiencies()), sub)


class Forgeur(unittest.TestCase):
    def test_intelligence_avec_une_arme_magique(self):
        e = art("Forgeur d'armes")
        self.assertEqual(e.weapon_stats(e.ch.armes_cac[0])["carac"], "Force")
        self.assertEqual(e.weapon_stats(dict(SWORD, bonus=1))["carac"], "Intelligence")
        e = art("Artilleur")
        self.assertEqual(e.weapon_stats(dict(SWORD, bonus=1))["carac"], "Force")

    def test_decharge(self):
        e = art("Forgeur d'armes")
        self.assertNotIn(JOLT, {o["key"] for o in e.on_hit_options(e.ch.armes_cac[0])})
        magic = dict(SWORD, bonus=1)
        o = e.on_hit_options(magic)
        self.assertEqual({x["key"] for x in o} & {JOLT, JOLT_HEAL}, {JOLT, JOLT_HEAL})
        self.assertIn("4d6", [d for _l, d in e.apply_on_hit(o, [JOLT])])
        self.assertEqual(e.resource_used(JOLT), 1)
        self.assertNotIn(JOLT, {x["key"] for x in e.on_hit_options(magic)})   # une fois par tour
        e.new_round()
        self.assertEqual(e.apply_on_hit(e.on_hit_options(magic), [JOLT_HEAL]), [])
        self.assertEqual(e.resource_used(JOLT), 2)
        self.assertEqual(e.last_on_hit_fx[-1]["soin_allie"], "4d6")

    def test_defenseur_ameliore(self):
        for lvl, ca in ((14, 15), (15, 17)):
            e = (art("Forgeur d'armes", lvl))
            inst = e.menagerie_add("defenseur_acier") if not e._my("defenseur_acier") else e._my("defenseur_acier")[0]
            self.assertEqual(e.entity_sheet(inst)["ca"], ca)


class Infiltre(unittest.TestCase):
    def test_lance_foudre_a_distance(self):
        e = art("Armurier")
        slot = {"nom": "Lance-foudre", "bonus": 0, "maitrise": True}
        self.assertTrue(e.is_ranged_attack(slot))
        self.assertEqual(e.slot_ranges(slot), (27.0, 90.0))


class Artilleur(unittest.TestCase):
    def test_canon(self):
        e = (art("Artilleur"))
        self.assertFalse(tiles(e)["classe:cap:exploser_canon"]["disponible"])
        self.assertTrue(use(e, "canon_occulte")["ok"])
        e.cannon_create("Baliste de force")
        e.ch.tour_action = False
        t = tiles(e)
        self.assertTrue(t["classe:cap:exploser_canon"]["disponible"])
        self.assertTrue(t["classe:cap:canon_occulte"]["disponible"])   # payé d'un emplacement
        used = sum(e.ch.emplacements_utilises)
        self.assertTrue(use(e, "canon_occulte")["ok"])
        self.assertEqual(sum(e.ch.emplacements_utilises), used + 1)


class Cartomancien(unittest.TestCase):
    def test_cartes(self):
        e = art("Cartomancien")
        st = e.weapon_stats(e.card_slot())
        self.assertEqual((st["attaque"], st["carac"]), (11, "Intelligence"))
        self.assertEqual(e.slot_ranges(e.card_slot()), (18.0, 54.0))
        self.assertEqual(e.attacks_per_action(), 2)
        self.assertEqual(art("Cartomancien", 4).attacks_per_action(), 1)
        res = e.use_turn_action("arme:carte")
        self.assertTrue(res["ok"])
        self.assertEqual(res["degats"].type_choices, ["force", "tranchant"])
        self.assertNotIn("arme:carte", tiles(art("Horloger")))

    def test_un_d6_de_plus_une_fois_par_tour(self):
        e = art("Cartomancien")
        o = e.on_hit_options(e.card_slot())
        self.assertEqual(e.apply_on_hit(o, ["cartes_royales"])[0][1], "1d6")
        self.assertNotIn("cartes_royales", {x["key"] for x in e.on_hit_options(e.card_slot())})
        self.assertNotIn("cartes_royales", {x["key"] for x in art("Cartomancien", 14).on_hit_options(e.card_slot())})

    def test_tirage(self):
        e = art("Cartomancien")
        ca = e.armor_class()[0] if isinstance(e.armor_class(), tuple) else e.armor_class()
        e.destiny_roll = 1
        self.assertTrue(use(e, "tirage_destin")["ok"])
        now = e.armor_class()[0] if isinstance(e.armor_class(), tuple) else e.armor_class()
        self.assertEqual(now, ca + 1)
        e.destiny_roll = 4
        e.ch.tour_bonus = False
        use(e, "tirage_destin")
        self.assertEqual([k for k in e.ch.effets_actifs if k in DESTINY], ["destin_trefle"])
        self.assertTrue(any("1d4" in (t.dice or "") for t in e.save_spec("Force").terms))
        e.destiny_roll = 3
        e.ch.tour_bonus = False
        use(e, "tirage_destin")
        o = e.on_hit_options(e.card_slot())
        got = e.apply_on_hit(o, ["pique:feu", "pique:froid"])
        self.assertEqual([d for _l, d in got], ["1d4"])
        self.assertFalse([x for x in e.on_hit_options(e.ch.armes_cac[0]) if x["key"].startswith("pique")])
        e.destiny_roll = 2
        e.ch.tour_bonus = False
        use(e, "tirage_destin")
        self.assertGreater(e.ch.pv_temporaires, e.mod("Intelligence"))


class Divers(unittest.TestCase):
    def test_tuiles_de_reaction(self):
        for sub, key, name in (("Horloger", "retrogradation", "Cadran d'arcanes"), ("Cartomancien", "quinte_flush", "Quinte flush")):
            t = tiles(art(sub))
            self.assertIn("classe:cap:" + key, t)
            self.assertFalse([k for k in t if k.startswith("reaction:apt:") and name in k])

    def test_exploser_canon_le_retire(self):
        e = art("Artilleur")
        self.assertTrue(use(e, "canon_occulte")["ok"])
        e.cannon_create("Baliste de force")
        uid = e._my("canon_occulte")[0]["uid"]
        e.canon_vise = uid
        e.ch.tour_action = e.ch.tour_bonus = False
        self.assertTrue(use(e, "exploser_canon")["ok"])
        self.assertNotIn(uid, [m["uid"] for m in e._my("canon_occulte")])

    def test_surcharge_temporelle_au_choix(self):
        e = art("Horloger")
        self.assertIn("Niveau 3", [o["nom"] for o in e.tile_options("classe:cap:surcharge_temporelle")])
        e.tile_choice = "Niveau 3"
        self.assertTrue(e.use_turn_action("classe:cap:surcharge_temporelle")["ok"])
        self.assertEqual(e.ch.emplacements_utilises[:3], [0, 0, 1])

    def test_coeur_donne_a_un_allie(self):
        e = art("Cartomancien")
        e.ch.pv_temporaires = 3
        e.destiny_roll = 2
        use(e, "tirage_destin")
        got = e.ch.pv_temporaires
        self.assertGreater(got, 3)
        self.assertEqual(e.heart_over(True), got)
        self.assertEqual(e.ch.pv_temporaires, 3)
        self.assertEqual(e.heart_over(True), 0)

    def test_emplacement_de_secours(self):
        for sub, key in (("Horloger", "grande_horloge"), ("Cartomancien", "quinte_flush")):
            e = art(sub)
            self.assertTrue(use(e, key)["ok"])
            e.ch.tour_action, e.ch.reaction_utilisee = False, ""
            self.assertTrue(tiles(e)["classe:cap:" + key]["disponible"])
            used = e.ch.emplacements_utilises[4]
            if e.ch.effets_actifs or e.ch.concentration:
                e.break_concentration()
            self.assertTrue(use(e, key)["ok"])
            self.assertEqual(e.ch.emplacements_utilises[4], used + 1)


class LethargieTests(unittest.TestCase):
    """Fin de Hâte : ni action ni action bonus pendant tout le tour suivant, puis plus rien."""

    def test_un_tour_entier(self):
        e = art("Cartomancien")
        e.add_effect("hate")
        e.ch.concentration, e.ch.concentration_effet = "Hâte", "hate"
        e.break_concentration()
        self.assertIn("lethargie", e.ch.effets_actifs)
        e.new_round()
        self.assertIn("lethargie", e.ch.effets_actifs)
        rows = [t for t in e.turn_actions() if t["type"] in ("Action", "Action bonus")]
        self.assertTrue(rows)
        self.assertFalse([t["nom"] for t in rows if t["disponible"]])
        e.new_round()
        self.assertNotIn("lethargie", e.ch.effets_actifs)
        self.assertTrue([t for t in e.turn_actions() if t["type"] == "Action" and t["disponible"]])


class DeuxSortsTests(unittest.TestCase):
    """2014 : sort en action bonus -> seulement un sort mineur avec l'action, et l'inverse."""

    def why(self, e, kind, level):
        return bool(e.second_spell_block(kind, level))

    def test_dans_les_deux_sens(self):
        e = art("Cartomancien")
        self.assertFalse(self.why(e, "Action", 1))
        e.ensure_combat_started()
        e.new_round()
        e.mark_per_turn(e.BONUS_SPELL)
        self.assertEqual([self.why(e, "Action", 1), self.why(e, "Action", 0), self.why(e, "Réaction", 1)], [True, False, False])
        e.new_round()
        self.assertFalse(self.why(e, "Action", 1))
        e.mark_per_turn(e.ACTION_SPELL)
        self.assertTrue(self.why(e, "Action bonus", 1))
        with mock.patch.object(type(e), "_ed24", True):
            self.assertFalse(self.why(e, "Action bonus", 1))


if __name__ == "__main__":
    unittest.main()
