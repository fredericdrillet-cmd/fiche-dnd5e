"""v58 — vérification des règles : espèces et dons (2014 et 2024)."""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from core.data_loader import Database  # noqa: E402
from core.engine import Engine  # noqa: E402

DB = Database("data")


def sheet(race="Humain", feat="", cls="Guerrier", lvl=5, ed=2014, sub="", carac=""):
    ch = Engine.new_character(DB)
    ch.edition_mode = str(ed)
    ch.classes = [{"nom": cls, "niveau": lvl, "sous_classe": sub, "pv_jets": [], "edition": ed}]
    e = Engine(DB, ch)
    e.normalize()
    e.change_race(race)
    if feat:
        ch.ameliorations[e.asi_slots()[0]["id"]] = {"mode": "don", "don": feat, "don_carac": carac}
        e.normalize()
    return e


def pick(e, feat, cid, *names):
    e.ch.options_classe["don:{}:{}".format(e.feat_slug(feat), cid)] = list(names)
    e.normalize()


def tiles(e):
    return {a["id"]: a for a in e.class_actions()}


class Especes(unittest.TestCase):
    def trackers(self, race):
        return {t["label"].split(" (")[0]: t["total"] for t in sheet(race).racial_spell_trackers()}

    def test_nain_2024_pv(self):
        self.assertEqual(sheet("Nain", ed=2024).hp_max() - sheet("Humain (2024)", ed=2024).hp_max(), 5)

    def test_orc_multivers_repos_long(self):
        t = next(c for c in DB.races["Orc"]["capacites"] if c["nom"].startswith("Pouss"))
        self.assertNotIn("repos court", t["description"])
        t = next(c for c in DB.races["Orc (2024)"]["capacites"] if c["nom"].startswith("Pouss"))
        self.assertIn("repos court", t["description"])

    def test_sorts_raciaux(self):
        self.assertEqual(self.trackers("Genasi de terre")["Passage sans trace"], 1)
        e = sheet("Nain (Marque de garde)")
        keys = [t["key"] for t in e.racial_spell_trackers()]
        self.assertEqual(len(keys), len(set(keys)))      # une utilisation par sort
        self.assertEqual(len(keys), 3)

    def test_avantages_permanents(self):
        for race, abil in (("Gnome", ("Intelligence", "Sagesse", "Charisme")), ("Kalashtar", ("Sagesse",)),
                           ("Vedalken", ("Intelligence", "Sagesse", "Charisme")), ("Verdan", ("Sagesse", "Charisme")),
                           ("Giff", ("Force",))):
            e = sheet(race)
            for ab in ("Force", "Dextérité", "Constitution", "Intelligence", "Sagesse", "Charisme"):
                self.assertEqual(bool(e.save_spec(ab).avantage), ab in abil, (race, ab))
        self.assertTrue(sheet("Giff").ability_check_spec("Force").avantage)

    def test_avantages_situation(self):
        for race, ab in (("Gnome des forêts", "Sagesse"), ("Nain", "Constitution"), ("Halfelin", "Sagesse"),
                         ("Elfe (2024)", "Sagesse"), ("Elfe astral", "Sagesse"), ("Kobold", "Sagesse"),
                         ("Goliath (2024)", "Force")):
            e = sheet(race)
            self.assertFalse(e.save_spec(ab).avantage, race)
            self.assertTrue(e.situational_options(e.save_spec(ab)), race)
        e = sheet("Gnome des forêts")
        self.assertFalse(e.situational_options(e.save_spec("Force")))

    def test_mains_guerisseuses(self):
        for race in ("Aasimar", "Aasimar (Multivers)"):
            a = next(x for x in sheet(race, lvl=5).race_actions() if x["nom"] == "Mains guérisseuses")
            self.assertEqual(a["degats"], "3d4")


class Dons(unittest.TestCase):
    def test_sorts(self):
        e = sheet(feat="Affamé de magie", carac="Sagesse")
        pick(e, "Affamé de magie", "sort", "Charme-personne")
        self.assertEqual({s["nom"] for s in e.feat_spells()}, {"Foulée brumeuse", "Charme-personne"})
        self.assertEqual({s["carac"] for s in e.feat_spells()}, {"Sagesse"})
        e = sheet(feat="Marque aberrante", carac="Constitution")
        opts = {s["key"].rsplit(":", 1)[1]: s for s in e.feat_option_sets()}
        self.assertIn("Trait de feu", opts["mineur"]["options"])
        pick(e, "Marque aberrante", "sort1", "Bouclier")
        s = e.feat_spells()[0]
        self.assertEqual((s["carac"], s["recover"]), ("Constitution", "repos court"))
        e = sheet(feat="Façonneur de runes")
        opts = {s["key"].rsplit(":", 1)[1]: s for s in e.feat_option_sets()}
        self.assertEqual((opts["runes"]["total"], len(opts["runes"]["options"])), (1, 13))

    def test_listes(self):
        e = sheet(feat="Percheur")
        pick(e, "Percheur", "liste", "Occultiste")
        opts = {s["key"].rsplit(":", 1)[1]: s["options"] for s in e.feat_option_sets()}
        self.assertIn("Décharge occulte", opts["mineur"])
        self.assertTrue(all(DB.find_spell(n)["test"] == "A" for n in opts["mineur"]))
        pick(e, "Percheur", "mineur", "Décharge occulte")
        self.assertEqual(e.feat_spells()[0]["carac"], "Charisme")
        self.assertEqual(e.ranged_spell_reach(DB.find_spell("Décharge occulte")), 72)
        e = sheet(feat="Ritualiste")
        pick(e, "Ritualiste", "liste", "Magicien")
        opts = {s["key"].rsplit(":", 1)[1]: s["options"] for s in e.feat_option_sets()}
        self.assertTrue(opts["rituels"] and all(DB.find_spell(n)["rituel"] for n in opts["rituels"]))

    def test_maitrises(self):
        e = sheet(feat="Maître d'armes", cls="Magicien", lvl=4, carac="Force")
        pick(e, "Maître d'armes", "armes", "Épée longue", "Hallebarde")
        self.assertTrue(e.weapon_stats({"nom": "Épée longue", "bonus": 0, "maitrise": None})["maitrise"])
        self.assertFalse(e.weapon_stats({"nom": "Hache à deux mains", "bonus": 0, "maitrise": None})["maitrise"])
        e = sheet(feat="Prodigieusement doué", carac="Force")
        pick(e, "Prodigieusement doué", "expertise", "Perspicacité")
        self.assertIn("Perspicacité", e.feat_skill_grants()[1])
        self.assertIn("Matériel d’empoisonneur", sheet(feat="Maître des poisons").granted_tools())

    def test_combat(self):
        e = sheet("Drakéide", feat="Cuir de dragon", carac="Force")
        self.assertEqual(e.armor_class()[0], 13 + e.mod("Dextérité"))
        e.ch.ascendance_raciale = "Rouge"
        e = sheet("Drakéide", feat="Peur du dragon", carac="Force")
        e.ch.ascendance_raciale = "Rouge"
        t = tiles(e)["don_peur_dragon"]
        self.assertEqual(e.action_save(t)["dd"], 8 + e.prof + e.mod("Charisme"))
        self.assertIn("don_vigueur_naine", tiles(sheet("Nain des collines", feat="Vigueur naine")))

    def test_style(self):
        e = sheet(cls="Barbare", lvl=4, feat="Initié au combat")
        self.assertIn("Défense", e.style_options("Guerrier|don"))
        e.ch.styles_combat["Guerrier|don"] = "Archerie"
        e.normalize()
        self.assertTrue(e.style_active("Archerie"))

    def test_manoeuvres_et_metamagie(self):
        def sup(x):
            return next(t for t in x.resource_trackers() if t["key"] == "superiorite")
        e = sheet(cls="Barbare", lvl=4, feat="Adepte martial")
        self.assertEqual((sup(e)["total"], e.maneuver_option_set()["total"]), (1, 2))
        e.set_class_option("manoeuvres", 0, "Riposte")
        a = next(x for x in e.class_actions() if x["id"] == "manoeuvre:riposte")
        self.assertEqual(a["formule"], "1d6")
        e = sheet(lvl=5, sub="Maître de guerre", feat="Adepte martial")
        self.assertEqual((sup(e)["total"], e.maneuver_option_set()["total"]), (5, 5))
        self.assertEqual(e.class_action_formula({"degats": "{SUPERIORITE}"}), "1d8")
        e = sheet(cls="Magicien", lvl=4, feat="Adepte de métamagie")
        self.assertEqual(e.metamagic_option_set()["total"], 2)
        e = sheet(cls="Ensorceleur", lvl=4, feat="Adepte de métamagie")
        self.assertEqual(e.metamagic_option_set()["total"], 4)
        self.assertIsNone(sheet().metamagic_option_set())
        self.assertIsNone(sheet().maneuver_option_set())

    def test_soigneur(self):
        e = sheet(feat="Soigneur")
        self.assertFalse(tiles(e)["don_soigneur"]["disponible"])
        e.ch.equipement.append({"nom": "Trousse de soins", "qte": 1})
        self.assertEqual(tiles(e)["don_soigneur"]["formule"], "1d6+9")
        e.use_class_action("don_soigneur")
        self.assertEqual(e.healer_kit_left(), 9)

    def test_arbaletrier_2024(self):
        e = sheet(ed=2024, feat="Maître-arbalétrier")
        self.assertEqual(e.range_check({"nom": "Arbalète légère"}, 1)["desavantage"], [])


if __name__ == "__main__":
    unittest.main()
