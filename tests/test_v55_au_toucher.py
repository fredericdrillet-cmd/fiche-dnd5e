"""v55 : capacités conditionnelles cochées dans « L'attaque touche-t-elle ? » (Fureur des petits du gobelin…) :
proposées seulement quand elles s'appliquent, comptées quand on les coche, une fois par tour."""
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from core.data_loader import Database  # noqa: E402
from core.engine import Engine  # noqa: E402

DB = Database(ROOT / "data")
SWORD = {"nom": "Épée longue"}
BOW = {"nom": "Arc long"}


def sheet(cls="Guerrier", level=1, race="", sub="", ed="2014"):
    ch = Engine.new_character(DB)
    ch.classes = [{"nom": cls, "niveau": level, "sous_classe": "", "pv_jets": []}]
    eng = Engine(DB, ch)
    eng.normalize()
    if ed == "2024":
        eng.set_edition_mode("2024")
        eng.normalize()
    if race:
        ch.race, ch.sous_race = race, ""
    ch.classes[0]["sous_classe"] = sub
    eng.normalize()
    eng.start_combat()
    return eng


def keys(eng, slot):
    return {o["key"]: o for o in eng.on_hit_options(slot)}


class AuToucherTests(unittest.TestCase):
    def test_fureur_des_petits_comptee_une_fois_par_tour(self):
        eng = sheet(race="Gobelin")
        key = next((k for k in keys(eng, SWORD) if "fureur" in k), None)
        self.assertIsNotNone(key, keys(eng, SWORD))
        opt = keys(eng, SWORD)[key]
        before = eng.resource_used(key)
        eng.apply_on_hit(eng.on_hit_options(SWORD), [key])
        self.assertNotIn(key, keys(eng, SWORD))               # une fois par tour
        self.assertEqual(before + 1, eng.resource_used(key))  # l'utilisation est comptée
        eng.end_turn()
        eng.start_turn()
        self.assertIn(key, keys(eng, SWORD))                  # tour suivant : de nouveau proposée
        eng.apply_on_hit(eng.on_hit_options(SWORD), [key])
        eng.end_turn()
        eng.start_turn()
        self.assertNotIn(key, keys(eng, SWORD))               # 2 utilisations au niveau 1 : épuisée

    def test_frappe_etourdissante_une_seule_case(self):
        for ed in ("2014", "2024"):
            eng = sheet("Moine", 5, ed=ed)
            labels = [o["label"] for o in eng.on_hit_options({"nom": "Mains nues"})]
            self.assertEqual(1, len([x for x in labels if "tourdi" in x.split(" — ")[0]]), labels)

    def test_sans_des_seulement_au_corps_a_corps_et_compte(self):
        eng = sheet(race="Minotaure")
        key = "race:minotaure:cornes-martelantes"
        self.assertIn(key, keys(eng, SWORD))
        self.assertNotIn(key, keys(eng, BOW))
        self.assertTrue(keys(eng, SWORD)[key].get("sans_des"))

    def test_main_de_souffrance_a_mains_nues_seulement(self):
        eng = sheet("Moine", 6, sub="Voie de la Miséricorde")
        self.assertIn("cap:main_souffrance", keys(eng, {"nom": "Mains nues"}))
        self.assertNotIn("cap:main_souffrance", keys(eng, SWORD))

    def test_activations_avant_l_attaque_restent_des_tuiles(self):
        for ed in ("2014", "2024"):
            for cls, sub in (("Rôdeur", ""), ("Barbare", "")):
                eng = sheet(cls, 20, sub=sub, ed=ed)
                self.assertFalse([o for o in eng.on_hit_options(SWORD) if "designez" in o.get("label", "").lower()])


class OpportuniteTests(unittest.TestCase):
    def test_attaque_d_opportunite_lance_une_attaque_au_corps_a_corps(self):
        eng = sheet()
        eng.ch.armes_cac[:] = [{"nom": "Épée longue"}]
        eng.ch.armes_distance[:] = [{"nom": "Arc long"}]
        res = eng.use_turn_action("reaction:opportunite")
        self.assertTrue(res["ok"])
        self.assertEqual("Épée longue", res["slot"]["nom"])
        self.assertIn("opportunité", res["attaque"].title)
        self.assertIsNotNone(res["degats"])
        self.assertEqual("opportunite", eng.ch.reaction_utilisee)

    def test_sans_arme_de_corps_a_corps_mains_nues(self):
        eng = sheet()
        eng.ch.armes_cac[:] = []
        res = eng.use_turn_action("reaction:opportunite")
        self.assertEqual(eng.unarmed_slot()["nom"], res["slot"]["nom"])
        self.assertIsNotNone(res["attaque"])


class TuileAuToucherTests(unittest.TestCase):
    def test_la_tuile_explique_sans_rien_depenser(self):
        eng = sheet(race="Gobelin")
        key = "race:gobelin:fureur-des-petits"
        act = next(a for a in eng.class_actions() if a["id"] == key)
        self.assertTrue(eng.on_hit_rider(act))
        res = eng.use_turn_action("classe:" + key)
        self.assertFalse(res["ok"])
        self.assertTrue(res.get("au_toucher"))
        self.assertIn("touche-t-elle", res["message"])
        self.assertEqual(0, eng.resource_used(key))       # rien n'est décompté au clic
        self.assertIn(key, keys(eng, SWORD))              # la case reste proposée

    def test_capacites_ordinaires_non_concernees(self):
        eng = sheet("Moine", 5)
        acts = {a["id"]: a for a in eng.class_actions()}
        for aid in ("defense_patiente", "coup_etourdissant", "deluge_coups"):
            if aid in acts:
                self.assertFalse(eng.on_hit_rider(acts[aid]), aid)

    def test_frappes_autoguidees_et_decharge_arcanique(self):
        eng = sheet("Roublard", 20, sub="Lame psychique")
        act = next((a for a in eng.class_actions() if a["id"] == "frappes_autoguidees"), None)
        if act:
            self.assertFalse(eng.on_hit_rider(act))       # sur une attaque ratée, pas au toucher
        eng = sheet("Artificier", 20, sub="Forgeur d'armes")
        act = next((a for a in eng.class_actions() if a["id"] == "cap:decharge_arcanique"), None)
        if act:
            self.assertTrue(eng.on_hit_rider(act))
            self.assertFalse(eng.rider_tile_explains(act))   # le défenseur d'acier peut aussi la déclencher
