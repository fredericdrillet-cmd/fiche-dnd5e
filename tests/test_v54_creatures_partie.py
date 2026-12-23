"""v54 — Bloc « Créatures » de l'onglet En partie : rangées groupées, PV, attaques, sauvegardes, tests."""
from __future__ import annotations

import random
import sys
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))

from core.data_loader import Database  # noqa: E402
from core.engine import Engine  # noqa: E402

DB = Database(ROOT / "data")


def ranger(lvl=5):
    ch = Engine.new_character(DB)
    ch.edition_mode = "2014"
    ch.classes = [{"nom": "Rôdeur", "niveau": lvl, "sous_classe": "Maître des bêtes", "pv_jets": []}]
    eng = Engine(DB, ch)
    eng.normalize()
    eng.set_class_option("compagnon_rodeur", 0, "Loup (FP 1/4)")
    eng.normalize()
    return eng


class MoteurTests(unittest.TestCase):
    def test_rien_sans_creature(self):
        ch = Engine.new_character(DB)
        self.assertEqual(Engine(DB, ch).creature_rows(), [])

    def test_rangees_groupees(self):
        eng = ranger()
        eng.summon_cast("Invocation d'animaux", 3, "loup", 8)
        rows = eng.creature_rows()
        self.assertEqual([(r["nom"], r["nombre"]) for r in rows], [("Loup", 1), ("Loup", 8)])
        comp, pack = rows
        self.assertTrue(comp["ordre"] and comp["attaques"][0]["tuile"].startswith("compagnon:"))
        self.assertIn("votre action", comp["tour"])
        self.assertEqual(comp["ca"], 16)
        self.assertEqual(pack["tour"], "Sa propre initiative")
        self.assertEqual((pack["ca"], pack["attaques"][0]["bonus"], pack["attaques"][0]["tuile"]), (13, 4, ""))
        pack_inst = eng.menagerie_get(pack["uid"])
        pack_inst["statut"] = "Congédié"
        self.assertEqual(len(eng.creature_rows()[1]["membres"]), 7)      # créature congédiée : masquée

    def test_esprit_tasha_apres_vous(self):
        ch = Engine.new_character(DB)
        ch.classes = [{"nom": "Magicien", "niveau": 9, "sous_classe": "", "pv_jets": []}]
        eng = Engine(DB, ch)
        eng.normalize()
        eng.summon_cast("Convocation de bête", 2, "esprit_bestial_terre")
        self.assertEqual(eng.creature_rows()[0]["tour"], "Agit juste après vous")

    def test_pv_et_disparition(self):
        eng = ranger()
        inst = eng.summon_cast("Invocation d'animaux", 3, "loup", 2)[0]
        inst["pv_temp"] = 3
        eng.creature_damage(inst["uid"], 5)
        self.assertEqual((inst["pv_temp"], inst["pv"]), (0, 9))
        msg = eng.creature_damage(inst["uid"], 50)
        self.assertIn("disparaît", msg)
        self.assertIsNone(eng.menagerie_get(inst["uid"]))
        comp = eng.creature_rows()[0]["membres"][0]
        self.assertEqual(eng.creature_set_hp(comp["uid"], 0), "Loup : 0 PV.")   # le compagnon reste
        self.assertEqual(eng.menagerie_get(comp["uid"])["statut"], "À 0 PV")
        self.assertEqual(eng.creature_rows()[0]["membres"][0]["statut"], "À 0 PV")   # toujours visible
        eng.creature_set_hp(comp["uid"], 5)
        self.assertEqual(eng.menagerie_get(comp["uid"])["statut"], "Actif")

    def test_groupe_attaque_et_sauvegarde(self):
        eng = ranger()
        uids = [i["uid"] for i in eng.summon_cast("Invocation d'animaux", 3, "loup", 4)]
        res = eng.creature_group_attack(uids, 0, 13, random.Random(3))
        self.assertEqual(len(res["lignes"]), 4)
        self.assertLessEqual(res["touches"], 4)
        none = eng.creature_group_attack(uids, 0, 99, random.Random(1))
        self.assertTrue(all("raté" in l or "critique" in l for l in none["lignes"]))
        saves = eng.creature_group_saves(uids, "Dextérité", random.Random(2))
        self.assertTrue(all(t == d + 2 for _n, d, t in saves))              # loup : Dex 15 -> +2
        save = eng.creature_action_save(eng.entity("loup")["actions"][0])
        self.assertEqual((save["dd"], save["carac"]), (11, "Force"))


def artificer(lvl, sub):
    ch = Engine.new_character(DB)
    ch.classes = [{"nom": "Artificier", "niveau": lvl, "sous_classe": sub, "pv_jets": []}]
    eng = Engine(DB, ch)
    eng.normalize()
    return eng


class ArtificierTests(unittest.TestCase):
    def test_defenseur_acier_d_office(self):
        eng = artificer(5, "Forgeur d'armes")
        row = eng.creature_rows()[0]
        self.assertEqual((row["nom"], row["cout"]), ("Défenseur d'acier", "Action bonus"))
        self.assertEqual([(a["nom"], a["degats"]) for a in row["attaques"]],
                         [("Déchirure de force", "1d8+3"), ("Réparation", "2d8+3")])     # + bonus de maîtrise
        eng.ch.classes[0]["sous_classe"] = "Artilleur"
        eng.normalize()
        self.assertEqual(eng.ch.menagerie, [])                           # sous-classe quittée : retiré

    def test_serviteur_homoncule(self):
        self.assertEqual(DB.entities["serviteur_homoncule"]["entity_type"], "class_companion")
        eng = artificer(4, "")
        inst = eng.menagerie_add("serviteur_homoncule")
        row = eng.creature_rows()[0]
        self.assertEqual(row["cout"], "Action bonus")
        self.assertEqual(row["membres"][0]["pv_max"], eng.entity_sheet(inst)["pv_max"])

    def test_canon_occulte(self):
        eng = artificer(5, "Artilleur")
        self.assertEqual(eng.cannon_max(), 1)
        inst, msg = eng.cannon_create("Lance-flammes")
        row = eng.creature_rows()[0]
        self.assertEqual((row["nom"], row["ca"], row["membres"][0]["pv_max"]),
                         ("Canon occulte — Lance-flammes", 18, 25))
        self.assertEqual([(a["nom"], a["degats"], a["save"]["ability"]) for a in row["attaques"]],
                         [("Lance-flammes", "2d8", "DEX")])
        self.assertEqual(row["cout"], "Action bonus")
        self.assertEqual(eng.ch.menagerie[0]["sort_nom"], "Canon occulte (1 heure)")
        _i, msg = eng.cannon_create("Baliste de force")                  # un seul canon : l'ancien disparaît
        self.assertIn("disparaît", msg)
        self.assertEqual([m.get("canon_type") for m in eng.ch.menagerie], ["Baliste de force"])
        eng.ch.classes[0]["niveau"] = 15
        eng.normalize()
        eng.cannon_create("Protecteur")
        rows = eng.creature_rows()
        self.assertEqual([r["attaques"][0]["degats"] for r in rows], ["3d8", "1d8+1"])   # Canon explosif ; Int 10 -> minimum +1
        self.assertIn("disparaît", eng.creature_damage(rows[0]["uid"], 999))
        self.assertEqual(artificer(5, "Forgeur d'armes").cannon_create("Protecteur"), (None, ""))


def sheet(cls, lvl, sub, ed="2014"):
    ch = Engine.new_character(DB)
    ch.edition_mode = ed
    ch.classes = [{"nom": cls, "niveau": lvl, "sous_classe": sub, "pv_jets": []}]
    eng = Engine(DB, ch)
    eng.normalize()
    return eng


class CapacitesTests(unittest.TestCase):
    """Chaque capacité de classe qui fait apparaître une créature la met dans le bloc Créatures."""

    def test_chaque_tuile_existe(self):
        from core.companions import FEATURE_CREATURES
        from core.class_tiles import TILES
        ids = {t["id"] if t["id"].startswith("cap:") else "cap:" + t["id"] for t in TILES}
        self.assertEqual(set(FEATURE_CREATURES) - ids, set())
        for spec in FEATURE_CREATURES.values():
            self.assertIn(spec["entite"], DB.entities)

    def test_drake(self):
        eng = sheet("Rôdeur", 7, "Gardien de drake")
        eng.feature_creature_create("cap:invoquer_drake", "Feu")
        row = eng.creature_rows()[0]
        self.assertEqual((row["nom"], row["ca"], row["membres"][0]["pv_max"], row["cout"]),
                         ("Drake (Feu)", 17, 40, "Action bonus"))
        self.assertEqual(row["attaques"][0]["degats"], "1d6+3+1d6")      # essence au niveau 7
        self.assertIn("et feu", row["attaques"][0]["type"])

    def test_spectre_maudit_jusqu_au_repos_long(self):
        eng = sheet("Occultiste", 6, "La Lame maudite")
        eng.feature_creature_create("cap:spectre_maudit")
        row = eng.creature_rows()[0]
        self.assertEqual((row["cout"], row["membres"][0]["pv_temp"]), ("", 3))
        self.assertFalse([t for t in eng.turn_actions() if t["id"].startswith("compagnon:")])
        eng.long_rest()
        self.assertEqual(eng.ch.menagerie, [])

    def test_chien_objet_zombi(self):
        eng = sheet("Ensorceleur", 6, "Magie des ombres")
        eng.feature_creature_create("cap:chien_presage")
        self.assertEqual(eng.creature_rows()[0]["membres"][0]["pv_temp"], 3)
        eng = sheet("Barde", 6, "Collège de la Création")
        eng.feature_creature_create("cap:representation_animee")
        row = eng.creature_rows()[0]
        self.assertEqual((row["nom"], row["membres"][0]["pv_max"], row["cout"]), ("Objet dansant", 40, "Action bonus"))
        eng = sheet("Druide", 6, "Cercle des Spores")
        eng.feature_creature_create("cap:animation_fongique")
        eng.feature_creature_create("cap:animation_fongique")
        rows = eng.creature_rows()
        self.assertEqual([(r["nom"], r["nombre"], r["membres"][1]["pv_max"]) for r in rows],
                         [("Zombi fongique", 2, 1)])
        self.assertIn("disparaît", eng.creature_damage(rows[0]["uid"], 1))

    def test_drone_et_berger(self):
        self.assertEqual([r["nom"] for r in sheet("Artificier", 3, "Automaturge").creature_rows()], ["Drone"])
        eng = sheet("Druide", 6, "Cercle du Berger")
        inst = eng.summon_cast("Invocation d'animaux", 3, "loup", 1)[0]
        self.assertEqual(eng.entity_sheet(inst)["pv_max"], 15)            # 11 + 2 × 2 dés de vie

    def test_creatures_fantasmagoriques(self):
        eng = sheet("Magicien", 6, "Illusionniste", "2024")
        inst = eng.summon_cast("Convocation de bête (2024)", 2, "esprit_bestial_terre")[0]
        full = eng.entity_sheet(inst)["pv_max"]
        inst["moitie_pv"] = True
        self.assertEqual(eng.entity_sheet(inst)["pv_max"], full // 2)


class DureesEtMontureTests(unittest.TestCase):
    def test_repos_long(self):
        eng = sheet("Magicien", 9, "École de la Nécromancie")
        eng.summon_cast("Appel de familier", 1, "chat")
        eng.summon_cast("Animation des morts", 3, "zombi", 1)
        eng.summon_cast("Invocation d'animaux", 3, "loup", 2)
        self.assertEqual(len(eng.temporary_creatures()), 2)
        eng.long_rest()
        self.assertEqual(eng.last_rest_creatures["desinvoquees"], ["Loup 1", "Loup 2"])
        self.assertEqual(eng.last_rest_creatures["morts_vivants"], ["Zombi"])   # rappel : contrôle de 24 h
        self.assertEqual(sorted(m["id"] for m in eng.ch.menagerie), ["chat", "zombi"])

    def test_capacites_temporaires(self):
        eng = sheet("Rôdeur", 7, "Gardien de drake")
        eng.feature_creature_create("cap:invoquer_drake", "Feu")
        self.assertEqual(eng.temporary_creatures(), [])                   # drake : jusqu'à 0 PV
        eng = sheet("Barde", 6, "Collège de la Création")
        inst = eng.feature_creature_create("cap:representation_animee")[0]
        self.assertEqual(eng.dismiss_creatures([inst["uid"]]), ["Objet dansant"])

    def test_pacte_de_la_chaine(self):
        eng = sheet("Occultiste", 3, "")
        eng.summon_cast("Appel de familier", 1, "chat")
        row = eng.creature_rows()[0]                                       # un familier n'attaque pas : pas
        self.assertEqual(row["attaques"], [])                              # d'attaque, mais ses actions (v54)
        self.assertIn("Aider", [a["nom"] for a in row["actions"]])
        eng.ch.pacte = "Pacte de la chaîne"
        row = eng.creature_rows()[0]
        self.assertIn("à la place d'une de vos attaques", row["tour"])

    def test_deuxieme_drone(self):
        self.assertEqual(len(sheet("Artificier", 8, "Automaturge").creature_rows()), 1)
        self.assertEqual([r["nom"] for r in sheet("Artificier", 9, "Automaturge").creature_rows()],
                         ["Drone", "Drone 2"])

    def test_en_selle(self):
        eng = sheet("Paladin", 5, "")
        eng.start_combat()  # v54 : hors combat, pas de round (déplacement décompté)
        horse = eng.summon_cast("Appel de destrier", 2, "cheval_guerre")[0]
        self.assertEqual(eng.turn_state()["vitesse"], 9.0)
        self.assertIn("En selle", eng.mount_toggle(horse["uid"]))
        st = eng.turn_state()
        self.assertEqual((st["vitesse"], st["deplacement"]), (18.0, 4.5))       # vitesse du cheval, coût 4,5 m
        row = eng.creature_rows()[0]
        self.assertEqual((row["monture"], row["attaques"]), ("Contrôlée", []))
        self.assertTrue([t for t in eng.turn_actions() if t["id"] == "monture:descendre"])
        other = eng.menagerie_add("poney")
        eng.mount_toggle(other["uid"], "Indépendante")                     # une seule monture à la fois
        self.assertEqual([m.get("monte") for m in eng.ch.menagerie], [None, "Indépendante"])
        self.assertTrue(eng.creature_rows()[1]["attaques"])                # indépendante : garde ses attaques
        eng.use_turn_action("monture:descendre")
        self.assertIsNone(eng.mounted())
        wolf = eng.summon_cast("Invocation d'animaux", 3, "loup", 1)[0]
        self.assertFalse(eng.is_rideable(wolf))

    def test_drake_chevauchable_et_cavalier(self):
        eng = sheet("Rôdeur", 3, "Gardien de drake")
        drake = eng.feature_creature_create("cap:invoquer_drake", "Feu")[0]
        self.assertFalse(eng.is_rideable(drake))
        eng.ch.classes[0]["niveau"] = 7
        self.assertTrue(eng.is_rideable(drake))
        cav = sheet("Guerrier", 3, "Cavalier")
        self.assertEqual(cav.mount_cost(), 1.5)
        self.assertIn("Né en selle", cav.mount_reminders()[0])


class UiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import qt_stub
        qt_stub.install()

    def _win(self, eng):
        from ui.main_window import MainWindow
        win = MainWindow(DB)
        win.engine.ch = eng.ch
        win.engine.normalize()
        return win

    def test_bloc_masque_sans_creature(self):
        from ui.main_window import MainWindow
        win = MainWindow(DB)
        win.combat_tab.refresh()
        self.assertFalse(win.combat_tab.creature_panel.shown)

    def test_bloc_et_actions(self):
        eng = ranger()
        eng.summon_cast("Invocation d'animaux", 3, "loup", 3)
        win = self._win(eng)
        tab = win.combat_tab
        tab.refresh()
        panel = tab.creature_panel
        self.assertTrue(panel.shown)
        self.assertEqual(len(panel._key), 2)
        self.assertFalse([k for k in tab.turn_tiles if str(k).startswith("compagnon:")])   # pas en double
        rows = win.engine.creature_rows()
        import ui.creature_bar as CB
        with mock.patch.object(CB, "ask_choice", return_value="Force (+1)"), \
                mock.patch.object(CB, "ask_int", return_value=0), \
                mock.patch.object(CB, "ask_yes_no", return_value=True) as yes:
            panel._on_save(rows[1])                                     # groupe : un jet par loup
        self.assertEqual(yes.call_args[0][2].count("d20"), 3)
        with mock.patch.object(CB, "ask_choice", return_value="Force (+1)"), \
                mock.patch.object(CB, "ask_int", return_value=12), \
                mock.patch.object(CB, "ask_yes_no", return_value=True) as yes:
            panel._on_save(rows[1])                                     # DD : réussite / échec marqués
        self.assertIn("contre DD 12", yes.call_args[0][2])
        with mock.patch.object(CB, "ask_choice", side_effect=lambda *a: a[3][1]), \
                mock.patch.object(CB, "ask_int", return_value=13), \
                mock.patch.object(CB, "ask_yes_no", return_value=True) as yes:
            panel._on_attack(rows[1], rows[1]["attaques"][0])            # toutes ensemble
        self.assertIn("touche(s)", yes.call_args[0][2])
        with mock.patch.object(CB, "roll_dice", return_value=None) as rd:
            panel._on_tests(rows[1])
            with mock.patch.object(CB, "ask_choice", return_value="Dextérité (+2)"):
                panel._on_save(rows[0])
        rd.assert_called_once()
        with mock.patch.object(tab, "_on_turn_tile") as tile:
            panel._on_attack(rows[0], rows[0]["attaques"][0])            # compagnon : tuile (coût dépensé)
        tile.assert_called_once_with(rows[0]["attaques"][0]["tuile"])
        with mock.patch.object(CB, "ask_choice", side_effect=lambda *a: a[3][0]), \
                mock.patch.object(CB, "ask_int", return_value=99):
            panel._on_damage(rows[1])
        self.assertEqual(len(win.engine.creature_rows()[1]["membres"]), 2)

    def test_tuile_drake_et_fantasmagorie(self):
        win = self._win(sheet("Rôdeur", 3, "Gardien de drake"))
        tab = win.combat_tab
        import ui.combat_tab as CT
        with mock.patch.object(CT, "ask_choice", return_value="Froid"):
            self.assertTrue(tab._feature_summon("cap:invoquer_drake", "Invoquer le drake"))
        self.assertEqual(win.engine.creature_rows()[0]["nom"], "Drake (Froid)")
        win = self._win(sheet("Druide", 2, "Cercle des Fournaises"))
        self.assertFalse(win.combat_tab._feature_summon("cap:esprit_feu", "Esprit"))   # flammes lancées ensuite
        win = self._win(sheet("Magicien", 6, "Illusionniste", "2024"))
        import ui.summon_flow as SF
        with mock.patch.object(CT, "ask_choice", return_value="Convocation de bête (niveau 2)"), \
                mock.patch.object(SF, "ask_choice", side_effect=lambda *a: a[3][0]), \
                mock.patch.object(SF, "ask_int", return_value=1):
            self.assertTrue(win.combat_tab._feature_summon("cap:creatures_fantasmagoriques", "x"))
        inst = win.engine.ch.menagerie[0]
        self.assertTrue(inst["moitie_pv"])
        self.assertEqual(inst["pv"], win.engine.entity_sheet(inst)["pv_max"])

    def test_en_selle_et_retrait(self):
        win = self._win(sheet("Paladin", 5, ""))
        eng = win.engine
        eng.summon_cast("Appel de destrier", 2, "cheval_guerre")
        import ui.creature_bar as CB
        panel = win.combat_tab.creature_panel
        with mock.patch.object(CB, "ask_choice", side_effect=lambda *a: a[3][0]):
            panel._on_ride(eng.creature_rows()[0])
        self.assertEqual(eng.mounted()["monte"], "Contrôlée")
        win.combat_tab.refresh()
        panel._on_ride(eng.creature_rows()[0])
        self.assertIsNone(eng.mounted())
        eng.summon_cast("Invocation d'animaux", 3, "loup", 2)
        eng.long_rest()
        with mock.patch.object(CB, "ask_yes_no", return_value=True) as yes:
            CB.show_long_rest_creatures(win)
        self.assertIn("Loup 1", yes.call_args[0][2])
        eng.summon_cast("Invocation d'animaux", 3, "loup", 2)
        self.assertEqual(CB.offer_dismiss(win, "x"), [])                  # fenêtre fermée : rien retiré
        win.combat_tab._on_end_combat()

    def test_tuile_canon(self):
        win = self._win(artificer(5, "Artilleur"))
        win.engine.start_combat()  # v54 : hors combat, pas de round
        tab = win.combat_tab
        import ui.combat_tab as CT
        with mock.patch.object(CT, "ask_choice", return_value="Baliste de force"):
            self.assertTrue(tab._feature_summon("cap:canon_occulte", "Canon occulte"))
        rows = win.engine.creature_rows()
        self.assertEqual(rows[0]["nom"], "Canon occulte — Baliste de force")
        self.assertFalse(tab._feature_summon("cap:autre", "x"))
        import ui.creature_bar as CB
        win.engine.ch.tour_bonus = False
        lance = win.engine.cannon_create("Lance-flammes")[0]
        row = win.engine.creature_rows()[0]
        with mock.patch.object(CB, "roll_damage_dialog") as dmg:
            tab.creature_panel._on_attack(row, row["attaques"][0])        # ordre sans tuile : action bonus
        self.assertTrue(win.engine.ch.tour_bonus)
        self.assertEqual(dmg.call_args[0][1].save["carac"], "Dextérité")
        self.assertEqual(lance["canon_type"], "Lance-flammes")


if __name__ == "__main__":
    unittest.main()
