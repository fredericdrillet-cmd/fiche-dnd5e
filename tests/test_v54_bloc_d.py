"""v54 — Bloc D de la vérification (création, suite) : langues au choix (historiques « Commun, +1 », origine 2024),
bourse de l'historique, reconnaissance des objets, maîtrises en double (compétence ou outil de remplacement),
équipement de départ 2014 ligne par ligne."""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))

from core.data_loader import Database  # noqa: E402
from core.engine import Engine  # noqa: E402

DB = Database(ROOT / "data")


def mk(race="Humain", bg="Acolyte", cls="Guerrier", mode="2014") -> Engine:
    ch = Engine.new_character(DB)
    ch.edition_mode = mode
    ch.classes = [{"nom": cls, "niveau": 1, "sous_classe": "", "pv_jets": [], "edition": int(mode)}]
    eng = Engine(DB, ch)
    eng.normalize()
    eng.change_race(race)
    ch.historique = bg
    eng.apply_background()
    eng.normalize()
    return eng


class LanguagesTests(unittest.TestCase):
    def test_historique_plus_un(self):
        from core.missing import background_language_picks
        self.assertEqual(background_language_picks("Commun,+1"), 1)
        self.assertEqual(background_language_picks("Commun, +2"), 2)
        self.assertEqual(background_language_picks("Deux de votre choix"), 2)
        self.assertEqual(background_language_picks("Deux langues, dont une exotique"), 2)
        self.assertEqual(background_language_picks("Commun, celle de la tribu de captivité"), 1)
        self.assertEqual(background_language_picks("Commun"), 0)

    def test_origine_2024(self):
        e = mk("Humain (2024)", "Acolyte (2024)", mode="2024")
        self.assertEqual(e.language_picks(), 2)              # Commun + deux langues
        self.assertEqual(e.languages_allowed(), 3)


class BackgroundGearTests(unittest.TestCase):
    def test_bourse(self):
        e = mk(bg="Joueur") if "Joueur" in DB.backgrounds else None
        if e is None:
            self.skipTest("historique Joueur absent")
        names = [n for _q, n in e.background_items()]
        self.assertIn("Bourse", names)
        self.assertFalse(any("contenant" in n for n in names))
        self.assertEqual(e.background_gold(), 15)

    def test_or_lu_dans_la_bourse(self):
        if "Bâtard" not in DB.backgrounds:
            self.skipTest("historique Bâtard absent")
        self.assertEqual(mk(bg="Bâtard").background_gold(), 20)

    def test_reconnaissance(self):
        self.assertEqual(DB.match_item("Une plume d'écriture")[1:], ("Plume d'écriture", True))
        self.assertTrue(DB.match_item("Un ensemble de vêtements de voyageur")[2])
        self.assertTrue(DB.match_item("et une couverture")[2])


class DuplicateTests(unittest.TestCase):
    def test_competence_en_double(self):
        e = mk("Demi-orque", "Soldat")
        self.assertEqual(e.duplicate_skills(), ["Intimidation"])
        st = next(s for s in e.option_sets() if s["key"] == "doublon:competences")
        self.assertEqual(st["total"], 1)
        self.assertNotIn("Intimidation", st["options"])
        self.assertTrue(any("remplacement" in m["message"] for m in e.missing_choices()))
        e.set_class_option("doublon:competences", 0, "Discrétion")
        row = next(r for r in e.skill_rows() if r["nom"] == "Discrétion")
        self.assertEqual(row["bonus"], e.mod("Dextérité") + e.prof)
        self.assertFalse(any("remplacement" in m["message"] for m in e.missing_choices()))

    def test_outil_en_double(self):
        e = mk("Humain", "Criminel", "Roublard")
        self.assertEqual(e.duplicate_tools(), ["Outils de voleur"])
        e.set_class_option("doublon:outils", 0, "Luth")
        self.assertIn("Luth", e.tool_proficiencies())

    def test_2024(self):
        e = mk("Humain (2024)", "Criminel (2024)", "Roublard", "2024")
        self.assertIn("doublon:outils", [s["key"] for s in e.option_sets()])

    def test_sans_doublon(self):
        e = mk("Humain", "Acolyte")
        self.assertFalse([s for s in e.option_sets() if s["key"].startswith("doublon:")])


class Kit2014Tests(unittest.TestCase):
    def test_option_par_defaut(self):
        kit = dict((n, q) for q, n in mk().class_kit())
        self.assertIn("Cotte de mailles", kit)
        self.assertIn("Épée longue", kit)

    def test_choix(self):
        e = mk()
        kit = e.class_kit(options={0: 1, 1: 1}, picks={"1:1:0": "Rapière", "1:1:1": "Hache d’armes"})
        names = [n for _q, n in kit]
        self.assertIn("Arc long", names)
        self.assertNotIn("Cotte de mailles", names)
        self.assertIn("Rapière", names)
        self.assertNotIn("Bouclier", names)
        self.assertIn("Épée longue", e.kit_generic_options("guerre"))
        self.assertNotIn("Arc long", e.kit_generic_options("guerre_cac"))

    def test_toutes_les_classes(self):
        from core.creation import KIT_CHOICES_2014
        e = mk()
        for cls in KIT_CHOICES_2014:
            kit = e.class_kit(cls)
            self.assertTrue(kit, cls)
            for line in e.kit_lines(cls):
                for gens in line["generiques"]:
                    for _key, kind, _lab in gens:
                        self.assertTrue(e.kit_generic_options(kind), (cls, kind))

    def test_application(self):
        e = mk()
        e.apply_starting_equipment("paquetage", 0, None, {2: 1}, {})
        names = [i["nom"] for i in e.ch.equipement]
        self.assertIn("Hachette", names)
        self.assertNotIn("Arbalète légère", names)


class ClothingTests(unittest.TestCase):
    """Case « Vêtements » : vêtements ordinaires et vêtements magiques (Q44 à Q49)."""

    def test_catalogue_et_alias(self):
        self.assertEqual(DB.match_item("Habits courants")[1], "Vêtements courants")
        self.assertEqual(DB.match_item("Un uniforme scolaire")[1], "Vêtements courants (uniforme scolaire)")
        self.assertEqual(DB.match_item("habit de cérémonie")[1], "Habits de cérémonie")
        self.assertEqual(DB.catalog["Vêtements courants"].get("categorie"), "Vêtements")

    def test_robe_magique_dans_la_case_vetements(self):
        e = mk("Humain", "Acolyte", "Moine")
        e.ch.methode = "manuel"
        e.ch.scores_manuel = {a: 10 for a in ("Force", "Dextérité", "Constitution", "Intelligence", "Charisme")}
        e.ch.scores_manuel["Sagesse"] = 16
        self.assertEqual(e.magic_slot_kind("Robe de l'archimage"), "vetements")
        e.ch.equipement.append({"nom": "Vêtements courants", "qte": 1})
        e.ch.vetements = "Vêtements courants"
        self.assertEqual(e.paperdoll()["vetements"]["nom"], "Vêtements courants")
        e.ch.objets_magiques.append({"nom": "Robe de camelot", "equipe": False})
        e.equip_magic_item(0)
        self.assertEqual(e.ch.objets_magiques[0]["emplacement"], "vetements")
        self.assertEqual(e.paperdoll()["vetements"]["nom"], "Robe de camelot")
        self.assertIn("Défense sans armure (moine)", e.armor_class()[1])   # un vêtement n'est pas une armure

    def test_robe_de_l_archimage(self):
        e = mk("Humain", "Acolyte", "Magicien")
        e.ch.objets_magiques.append({"nom": "Robe de l'archimage", "equipe": False})
        e.equip_magic_item(0)
        self.assertEqual(e.armor_class()[0], 15 + e.mod("Dextérité"))
        e.ch.armure["nom"] = "Armure de cuir"
        self.assertEqual(e.armor_class()[0], 11 + e.mod("Dextérité"))

    def test_objet_sur_mesure_case(self):
        e = mk()
        name = e.add_custom_magic_item("Tunique d'azur", case="vetements")
        self.assertEqual(e.magic_slot_kind(name), "vetements")
        name = e.add_custom_magic_item("Cape sans case", case="aucune")
        self.assertEqual(e.magic_slot_kind(name), "")
        self.assertEqual(e.magic_slot_kind(e.add_custom_magic_item("Cape de brume")), "cape")


class UiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import qt_stub
        qt_stub.install()

    def test_assistant_lignes(self):
        from ui.creation_wizard import CreationWizard
        from ui.main_window import MainWindow
        win = MainWindow(DB)
        wiz = CreationWizard(win, edition="2014")
        if wiz.engine.ch.classes and wiz.engine.ch.classes[0]["nom"] != "Guerrier":
            wiz._on_class("Guerrier")
        wiz.step = 6
        wiz.refresh()
        wiz.set_kit_option(0, 1)
        wiz.set_kit_pick("1:0:0", "Rapière")
        wiz.finalize()
        names = [i["nom"] for i in wiz.engine.ch.equipement]
        self.assertIn("Arc long", names)
        self.assertIn("Rapière", names)

    def test_panneau_doublons(self):
        from ui.main_window import MainWindow
        win = MainWindow(DB)
        win.engine.ch = mk("Demi-orque", "Soldat").ch
        win.engine.normalize()
        tab = win.skills_tab if hasattr(win, "skills_tab") else None
        if tab is None:
            self.skipTest("onglet Compétences introuvable")
        tab.refresh()
        self.assertTrue(tab.dup_panel.sets())

    def test_mannequin_rangee_du_bas(self):
        from ui import paperdoll as PD
        self.assertEqual(PD.LAYOUT["vetements"], (0, 2))
        self.assertEqual(PD.BOTTOM, ("main_principale", "main_secondaire", "distance", "instrument"))

    def test_formulaire_sur_mesure(self):
        import ui.magic_items_panel as MP
        self.assertIn("vetements", [k for k, _ in MP.CUSTOM_CASES])


if __name__ == "__main__":
    unittest.main()
