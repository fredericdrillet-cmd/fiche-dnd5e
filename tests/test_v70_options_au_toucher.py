"""v70 : options de sous-classe choisies au moment où l'attaque touche, et dés ajoutés après le d20."""
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from core.data_loader import Database  # noqa: E402
from core.engine import Engine  # noqa: E402

DB = Database(ROOT / "data")


def mk(cls, level, sub, opts=None, fx=()):
    ch = Engine.new_character(DB)
    ch.classes = [{"nom": cls, "niveau": level, "sous_classe": "", "pv_jets": []}]
    e = Engine(DB, ch)
    e.normalize()
    ch.classes[0]["sous_classe"] = sub
    ch.options_classe.update(opts or {})
    e.normalize()
    e.start_combat()
    ch.effets_actifs += list(fx)
    return e


def hit(e, weapon, *keys, psy=False):
    return e.apply_on_hit(e.on_hit_options({"nom": weapon} if weapon else None, [], False, psy), list(keys))


def keys(e, weapon, psy=False):
    return [o["key"] for o in e.on_hit_options({"nom": weapon} if weapon else None, [], False, psy)]


class HitRidersTests(unittest.TestCase):
    def test_tir_arcanique_seulement_a_l_arc_une_fois_par_tour(self):
        e = mk("Guerrier", 7, "Archer arcanique", {"tirs": ["Flèche explosive", "Flèche bannissante"]})
        self.assertNotIn("tir:fleche-explosive", keys(e, "Épée longue"))
        self.assertEqual(1, keys(e, "Arc long").count("tir:fleche-explosive"))
        self.assertEqual([("Flèche explosive (force)", "2d6")], hit(e, "Arc long", "tir:fleche-explosive", "tir:fleche-bannissante"))
        self.assertEqual(0, e.last_on_hit_fx[0]["seconde"]["n"])
        self.assertEqual(1, e.resource_used("tir_arcanique"))
        self.assertNotIn("tir:fleche-bannissante", keys(e, "Arc long"))

    def test_fiorituras_une_par_tour(self):
        e = mk("Barde", 7, "Collège des Épées")
        got = hit(e, "Rapière", "cap:fioriture_defensive", "cap:fioriture_mobile")
        self.assertEqual(1, len(got))
        self.assertNotIn("cap:fioriture_mobile", keys(e, "Rapière"))
        ca = e.armor_class()[0]
        e.set_flourish(5)
        self.assertEqual(ca + 5, e.armor_class()[0])
        e.end_turn()
        e.start_turn()
        self.assertEqual(ca, e.armor_class()[0])

    def test_la_tuile_d_une_fioriture_ne_depense_rien(self):
        e = mk("Barde", 7, "Collège des Épées")
        e.ch.armes_cac = [{"nom": "Rapière"}]
        t = next(t for t in e.turn_actions() if t["id"] == "classe:cap:fioriture_mobile")
        self.assertEqual(t["type"], "Gratuit")
        r = e.use_turn_action(t["id"])
        self.assertFalse(r["ok"])
        self.assertIn("quand une attaque touche", r["message"])
        self.assertEqual(e.resource_used("inspiration"), 0)

    def test_lames_psychiques_attaque_sournoise(self):
        e = mk("Roublard", 17, "Lame psychique")
        self.assertIn("sournoise", keys(e, None, psy=True))
        hit(e, None, "rupture", psy=True)                 # sans l'Attaque sournoise : rien
        self.assertEqual([], e.last_on_hit_saves)
        self.assertEqual([("Attaque sournoise", "9d6")], hit(e, None, "sournoise", "rupture", psy=True))
        self.assertEqual("Sagesse", e.last_on_hit_saves[0]["carac"])

    def test_tir_cible_coute_un_de(self):
        e = mk("Roublard", 7, "Pistoléro")
        self.assertEqual([("Attaque sournoise", "3d6")], hit(e, "Pistolet", "sournoise", "tir_cible:tete"))

    def test_manoeuvres(self):
        e = mk("Guerrier", 7, "Maître de guerre", {"manoeuvres": ["Riposte", "Attaque avec feinte", "Attaque balayage"]})
        self.assertNotIn("man:Riposte", keys(e, "Épée longue"))
        self.assertNotIn("man:Attaque avec feinte", keys(e, "Épée longue"))
        self.assertTrue(e.use_turn_action("classe:manoeuvre:attaque-avec-feinte")["ok"])
        used = e.resource_used("superiorite")
        self.assertEqual([("Manœuvre : Attaque avec feinte", "1d8")], hit(e, "Épée longue", "man:Attaque avec feinte"))
        self.assertEqual(used, e.resource_used("superiorite"))      # le dé est déjà dépensé
        self.assertNotIn("man:Attaque avec feinte", keys(e, "Épée longue"))
        self.assertEqual([], hit(e, "Épée longue", "man:Attaque balayage"))
        self.assertTrue(e.last_on_hit_fx[0]["seconde"]["seule"])

    def test_de_ajoute_apres_le_d20(self):
        e = mk("Guerrier", 7, "Maître de guerre", {"manoeuvres": ["Attaque précise", "Embuscade", "Riposte"]})
        self.assertIn("manoeuvre:attaque-precise", [a["id"] for a in e.after_roll_actions("attaque", "", "Attaque")])
        use = e.use_after_roll("manoeuvre:attaque-precise", "attaque")
        self.assertTrue(1 <= use["bonus"] <= 8)
        self.assertEqual(1, e.resource_used("superiorite"))
        self.assertTrue(e.after_roll_actions("competence", "", "Discrétion"))
        self.assertFalse(e.after_roll_actions("competence", "", "Arcanes"))


if __name__ == "__main__":
    unittest.main()
