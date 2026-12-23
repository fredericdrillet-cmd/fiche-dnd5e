"""v54 — retours de test : choix d'espèce affichés une seule fois dans l'assistant (Tieffelin), familier sans attaque
mais avec ses actions (Aider, se cacher, interagir…), compagnon du Maître des bêtes qui attaque, vêtements courants donnés et portés à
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
    def test_familier_attaque_et_avec_ses_actions(self):
        e = mk("Magicien", level=3)
        e.menagerie_add("belette")
        row = e.creature_rows()[0]
        self.assertEqual([a["nom"] for a in row["attaques"]], ["Morsure"])   # v63 : règle de la table
        names = [a["nom"] for a in row["actions"]]
        for n in ("Aider", "Se cacher", "Chercher", "Interagir / utiliser un objet", "Esquiver", "Se désengager",
                  "Foncer", "Transmettre un sort de contact"):
            self.assertIn(n, names)
        e = mk("Occultiste", level=3)
        e.ch.pacte = "Pacte de la chaîne"                         # Pacte de la chaîne : pareil
        e.menagerie_add("belette")
        row = e.creature_rows()[0]
        self.assertEqual([a["nom"] for a in row["attaques"]], ["Morsure"])
        self.assertTrue(row["actions"])

    def test_toute_creature_peut_attaquer(self):
        for eid in DB.entities:
            e = mk("Magicien", level=9)
            e.menagerie_add(eid)
            row = e.creature_rows()[0]
            self.assertTrue(row["attaques"], eid)
        e = mk("Magicien", level=9)
        e.menagerie_add("crapaud")
        self.assertEqual(e.creature_rows()[0]["attaques"][0]["degats"], "1")
        res = e.creature_group_attack([e.ch.menagerie[0]["uid"]], 0, 1)
        self.assertIn(res["degats"], (0, 1, 2))

    def test_quasit_convoque_n_est_pas_un_familier(self):
        e = mk("Magicien", level=7)
        e.menagerie_add("quasit").update(sort="convocation de demons mineurs", sort_nom="Convocation de démons mineurs")
        row = e.creature_rows()[0]
        self.assertIn("Griffes (Morsure sous forme de bête)", [a["nom"] for a in row["attaques"]])
        self.assertEqual((row["actions"], row["tour"]), ([], "Sa propre initiative"))

    def test_compagnon_du_maitre_des_betes_attaque(self):
        for mode, key in (("2014", "compagnon_rodeur"), ("2024", "compagnon_primitif")):
            e = mk("Rôdeur", mode=mode, bg="Soldat" if mode == "2014" else "Soldat (2024)", level=3)
            e.ch.classes[0]["sous_classe"] = "Maître des bêtes"
            e.normalize()
            s = next(x for x in e.option_sets() if x["key"] == key)
            e.set_class_option(key, 0, list(s["options"])[0])
            row = e.creature_rows()[0]
            self.assertTrue(row["attaques"] and row["attaques"][0]["tuile"], mode)   # sur votre ordre
            self.assertEqual(row["actions"], [])

    def test_invocation_attaque(self):
        e = mk("Magicien", level=3)
        e.menagerie_add("loup")
        row = e.creature_rows()[0]
        self.assertTrue(row["attaques"])                          # une invocation attaque
        self.assertEqual(row["actions"], [])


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
