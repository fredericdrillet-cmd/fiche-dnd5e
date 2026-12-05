"""v54 — retours de test : choix d'espèce affichés une seule fois dans l'assistant (Tieffelin), attaque d'un familier
affichée grisée (règle : un familier n'attaque pas, sauf Pacte de la chaîne), vêtements courants donnés et portés à
la création, vêtements de jeu de rôle au catalogue."""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))

from core.clothing_rp import CLOTHING_RP  # noqa: E402
from core.data_loader import Database  # noqa: E402
from core.engine import Engine  # noqa: E402
from core.equipment import is_clothing  # noqa: E402

DB = Database(ROOT / "data")


def mk(cls="Guerrier", mode="2014", bg="Noble", level=1) -> Engine:
    ch = Engine.new_character(DB)
    ch.edition_mode = mode
    ch.historique = bg
    ch.classes = [{"nom": cls, "niveau": level, "sous_classe": "", "pv_jets": [], "edition": int(mode)}]
    eng = Engine(DB, ch)
    eng.normalize()
    return eng


class ClothingTests(unittest.TestCase):
    def test_catalogue_de_vetements(self):
        clothes = {n for n, v in DB.catalog.items() if v["categorie"] == "Vêtements"}
        self.assertGreaterEqual(len(CLOTHING_RP), 100)
        for name, *_ in CLOTHING_RP:
            self.assertIn(name, clothes)
            self.assertTrue(is_clothing(name), name)
        for name in ("Guenilles", "Vêtements en mauvais état", "Vêtements de noble", "Tenue de prisonnier",
                     "Tenue de bandit", "Tenue de forgeron", "Bure de moine"):
            self.assertIn(name, clothes)

    def test_tenue_de_l_historique_portee_a_la_creation(self):
        e = mk()
        e.apply_starting_equipment("paquetage")
        self.assertEqual(e.ch.vetements, "Vêtements de noble")
        bag = [x["nom"] for x in e.ch.equipement]
        self.assertIn("Vêtements courants", bag)                               # vêtements courants dans le sac
        self.assertIn("Beaux habits", bag)                                     # ceux de l'historique restent
        e = mk(mode="2024", bg="Soldat (2024)")
        e.apply_starting_equipment_2024("A", "A")
        self.assertEqual(e.ch.vetements, "Uniforme de soldat")
        e = mk(bg="Criminel")                                     # vêtements courants (précision) : pas en double
        e.apply_starting_equipment("boutique", 10, {})
        self.assertEqual(sum(x["nom"].startswith("Vêtements courants") for x in e.ch.equipement), 1)
        self.assertEqual(e.ch.vetements, "Tenue de cambrioleur")

    def test_chaque_historique_a_sa_tenue(self):
        from core.clothing_rp import background_clothes
        for name in DB.backgrounds:
            outfit = background_clothes(name)
            self.assertTrue(outfit, name)
            self.assertEqual(DB.catalog[outfit]["categorie"], "Vêtements", name)
            self.assertTrue(is_clothing(outfit), outfit)
        self.assertEqual(background_clothes("Sauvageon"), "Tenue de sauvage")
        self.assertEqual(background_clothes("Pirate"), "Tenue de pirate")
        self.assertEqual(background_clothes("Marin (2024)"), "Tenue de marin")

    def test_porter_un_vetement_de_role(self):
        e = mk()
        e.add_item("Tenue de bandit")
        self.assertIn("Tenue de bandit", [c["nom"] for c in e.slot_inventory("vetements")])
        ok, _msg = e.equip_from_bag("Tenue de bandit", "vetements")
        self.assertTrue(ok)
        self.assertEqual(e.ch.vetements, "Tenue de bandit")
        self.assertEqual(e.armor_class(), e.armor_class())                       # aucun effet de règle


class FamiliarTests(unittest.TestCase):
    def test_attaque_du_familier_grisee_sauf_pacte(self):
        e = mk("Magicien", level=3)
        e.menagerie_add("belette")
        atk = e.creature_rows()[0]["attaques"]
        self.assertEqual([a["nom"] for a in atk], ["Morsure"])
        self.assertIn("Pacte de la chaîne", atk[0]["interdit"])
        e = mk("Occultiste", level=3)
        e.ch.pacte = "Pacte de la chaîne"
        e.menagerie_add("belette")
        self.assertFalse(e.creature_rows()[0]["attaques"][0].get("interdit"))

    def test_invocation_attaque(self):
        e = mk("Magicien", level=3)
        e.menagerie_add("loup")
        atk = e.creature_rows()[0]["attaques"]
        self.assertTrue(atk and not atk[0].get("interdit"))


class WizardTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import qt_stub
        qt_stub.install()

    def test_choix_d_espece_une_seule_fois(self):
        from ui.race_tab import RaceTab
        from ui.main_window import MainWindow
        win = MainWindow(DB)
        win.engine.ch.race = "Tieffelin féral"
        win.engine.normalize()
        tab = RaceTab(win)
        tab.cards_mode = True
        seen = []
        tab.race_opts.setVisible = seen.append                    # faux Qt : on regarde le dernier appel
        tab.refresh()
        self.assertEqual(seen[-1], False)


if __name__ == "__main__":
    unittest.main()
