"""v54 — Anciennes sauvegardes (v9, v51, v52, v53) rechargées avec le moteur actuel.

Les fichiers de tests/anciennes_sauvegardes/ ont été produits par les moteurs de ces versions (code tiré de
l'historique git) : chaque entrée garde la sauvegarde et les valeurs calculées à l'époque (PV, CA, emplacements,
maîtrise, modificateurs).
"""
from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from core.character import Character  # noqa: E402
from core.data_loader import Database  # noqa: E402
from core.engine import Engine  # noqa: E402

DB = Database(ROOT / "data")
DIR = Path(__file__).resolve().parent / "anciennes_sauvegardes"
VERSIONS = ("v9", "v51", "v52", "v53")
# Écarts voulus depuis : armure naturelle des espèces (v53), Protection intégrée du Forgelier ; le +1 de Peau
# de bête du Féral ne compte qu'en métamorphose (v54).
CA_NATURELLE = {"Autognome", "Homme lézard", "Locathah", "Loxodon", "Thri-kreen", "Tortle", "Forgelier"}


def records(version: str) -> list[dict]:
    return json.loads((DIR / (version + ".json")).read_text(encoding="utf-8"))


class AnciennesSauvegardesTests(unittest.TestCase):

    def test_chargement_et_valeurs(self):
        for v in VERSIONS:
            for rec in records(v):
                with self.subTest(version=v, fiche=rec["id"]):
                    ch = Character.from_dict(json.loads(json.dumps(rec["save"])))
                    eng = Engine(DB, ch)
                    eng.normalize()
                    old = rec["derive"]
                    with eng.batch():
                        self.assertEqual(eng.hp_max(), old["hp"])
                        self.assertEqual(eng.prof, old["prof"])
                        self.assertEqual(list(eng.spell_slots())[:9], old["slots"][:9])
                        self.assertEqual({a: eng.mod(a) for a in old["mods"]}, old["mods"])
                        ca = eng.armor_class()[0]
                        if ch.race in CA_NATURELLE:
                            self.assertGreaterEqual(ca, old["ca"])
                        else:
                            self.assertEqual(ca, old["ca"])
                        eng.resource_trackers()
                        eng.option_sets()
                        eng.turn_actions()
                        eng.creature_rows()
                        eng.missing_choices()

    def test_rien_n_est_perdu(self):
        for v in VERSIONS:
            for rec in records(v):
                with self.subTest(version=v, fiche=rec["id"]):
                    old = rec["save"]
                    ch = Character.from_dict(json.loads(json.dumps(old)))
                    eng = Engine(DB, ch)
                    eng.normalize()
                    self.assertIn(ch.race, eng.db.races)
                    self.assertEqual([c["nom"] for c in ch.classes], [c["nom"] for c in old["classes"]])
                    for c in ch.classes:
                        if c.get("sous_classe"):
                            self.assertTrue(eng.active_subclass(c))
                    self.assertEqual({k: [s["nom"] for s in x] for k, x in (ch.sorts or {}).items()},
                                     {k: [s["nom"] for s in x] for k, x in (old.get("sorts") or {}).items()})
                    self.assertEqual([i["nom"] for i in ch.equipement], [i["nom"] for i in old["equipement"]])
                    self.assertEqual(ch.options_classe or {}, old.get("options_classe") or {})
                    again = Character.from_dict(json.loads(json.dumps(ch.to_dict())))     # aller-retour
                    self.assertEqual(again.to_dict(), ch.to_dict())


class FeralTests(unittest.TestCase):
    def test_peau_de_bete_pas_permanente(self):
        for race, bonus in (("Féral", 0), ("Forgelier", 1)):
            ch = Engine.new_character(DB)
            ch.race = race
            eng = Engine(DB, ch)
            eng.normalize()
            self.assertEqual(eng.armor_class()[0], 10 + eng.mod("Dextérité") + bonus, race)

    def test_metamorphose_applique_la_forme(self):
        ch = Engine.new_character(DB)
        ch.race = "Féral"
        eng = Engine(DB, ch)
        eng.normalize()
        self.assertIn("espece:forme_ferale", [s["key"] for s in eng.race_option_sets()])
        ch.options_classe["espece:forme_ferale"] = ["Peau de bête"]
        eng.normalize()
        names = [c["nom"] for c in eng._race_trait_list()]
        self.assertIn("Forme de métamorphose : Peau de bête", names)
        self.assertNotIn("Formes de métamorphose", names)
        ca = eng.armor_class()[0]
        act = next(a for a in eng.race_actions() if a["nom"] == "Métamorphose")
        self.assertTrue(eng.use_class_action(act["id"])["ok"])
        self.assertEqual(eng.armor_class()[0], ca + 1)               # +1 seulement en métamorphose
        eng.use_class_action(act["id"])                               # fin de la métamorphose
        self.assertEqual(eng.armor_class()[0], ca)
        ch.options_classe["espece:forme_ferale"] = ["Pas rapides"]
        eng.normalize()
        speed = eng.speed()
        eng.use_class_action(act["id"])
        self.assertEqual(eng.speed(), speed + 3)

    def test_peau_de_bete_et_longues_dents(self):
        ch = Engine.new_character(DB)
        ch.race = "Féral"
        eng = Engine(DB, ch)
        eng.normalize()
        ch.options_classe["espece:forme_ferale"] = ["Peau de bête"]
        eng.normalize()
        act = next(a for a in eng.race_actions() if a["nom"] == "Métamorphose")
        eng.use_class_action(act["id"])
        self.assertTrue(2 * eng.prof + 1 <= ch.pv_temporaires <= 2 * eng.prof + 6)   # 2 × maîtrise + 1d6
        eng.use_class_action(act["id"])
        ch.options_classe["espece:forme_ferale"] = ["Longues dents"]
        eng.normalize()
        bite = next(a for a in eng.race_actions() if a["nom"].endswith("Longues dents"))
        self.assertFalse(eng.use_class_action(bite["id"])["ok"])        # hors métamorphose : verrouillée
        eng.use_class_action(act["id"])
        ch.armes_cac[0]["nom"] = "Épée longue"                         # une arme peut rester équipée
        res = eng.use_class_action(bite["id"])
        self.assertTrue(res["ok"])
        # v55 (demande utilisateur) : jet d'attaque à mains nues (celui de la fiche), puis 1d6 + For perforants
        unarmed = eng.weapon_attack_spec(eng.unarmed_slot())
        self.assertEqual([(t.label, t.value) for t in res["attaque"].terms], [(t.label, t.value) for t in unarmed.terms])
        self.assertEqual(res["slot"]["nom"], "Mains nues")
        self.assertEqual(res["degats"].formula, "1d6{:+d}".format(eng.mod("Force")).replace("+0", ""))
        self.assertEqual(ch.armes_cac[0]["nom"], "Épée longue")


    def test_machoires_affamees_attaque_avec_la_morsure(self):
        """v55 (demande utilisateur) : Mâchoires affamées (Homme-lézard) lance l'attaque à mains nues de la fiche, puis
        les dégâts de la Morsure ; les PV temporaires (bonus de maîtrise) sont gagnés si elle touche."""
        for race in ("Homme lézard", "Homme-lézard"):
            ch = Engine.new_character(DB)
            ch.race = race
            eng = Engine(DB, ch)
            eng.normalize()
            jaws = next((a for a in eng.race_actions() if a["nom"].startswith("Mâchoires affamées")), None)
            if jaws is None:
                continue
            self.assertEqual(jaws["jet"], "attaque_mains_nues")
            res = eng.use_class_action(jaws["id"])
            self.assertTrue(res["ok"], res)
            self.assertIsNotNone(res["attaque"])
            self.assertEqual(res["slot"]["nom"], "Mains nues")
            self.assertTrue(res["degats"].formula.startswith("1d6"))
            self.assertEqual(res["pv_temp_si_touche"], eng.prof)
            return
        self.fail("Homme-lézard introuvable")

    def test_attaque_temeraire_lance_l_attaque(self):
        """v55 (demande utilisateur) : Attaque téméraire lance l'attaque au corps à corps avec l'arme équipée, avec
        l'avantage ; sans attaque possible, seul l'état est appliqué."""
        for mode in ("2014", "2024"):
            ch = Engine.new_character(DB)
            ch.classes[0]["nom"], ch.classes[0]["niveau"] = "Barbare", 2
            eng = Engine(DB, ch)
            eng.normalize()
            if mode == "2024":
                eng.set_edition_mode("2024")
                eng.normalize()
            ch.armes_cac[0]["nom"] = "Hache à deux mains"
            eng.start_combat() if hasattr(eng, "start_combat") else None
            res = eng.use_turn_action("classe:attaque_temeraire")
            self.assertTrue(res["ok"], res["message"])
            self.assertIn("attaque_temeraire", ch.effets_actifs)
            self.assertEqual(res["attaque"].title, "Attaque téméraire — Hache à deux mains")
            self.assertEqual(res["attaque"].mode, "avantage")
            self.assertEqual(res["slot"]["nom"], "Hache à deux mains")
            # avantage au corps à corps avec la Force seulement : ni arc, ni arme lancée, ni sort
            self.assertEqual(eng.weapon_attack_spec(ch.armes_cac[0]).mode, "avantage")
            self.assertEqual(eng.weapon_attack_spec({"nom": "Arc court", "bonus": 0, "maitrise": None}).mode, "")
            self.assertEqual(eng.attack_mods()["avantage"], [])
            ch.armes_cac[0]["nom"] = "Hachette"
            thrown = {"attaque": eng.weapon_attack_spec(ch.armes_cac[0]), "degats": None}
            self.assertEqual(thrown["attaque"].mode, "avantage")              # au contact
            eng._mark_thrown_res(thrown, ch.armes_cac[0])
            self.assertEqual(thrown["attaque"].mode, "")                      # lancée : attaque à distance
            # l'état prend fin au début du tour suivant
            eng.end_turn()
            self.assertIn("Fin de : Attaque téméraire", eng.start_turn()["appliques"])
            self.assertNotIn("attaque_temeraire", ch.effets_actifs)
            self.assertEqual(eng.weapon_attack_spec(ch.armes_cac[0]).mode, "")

if __name__ == "__main__":
    unittest.main()


class HobgobelinTests(unittest.TestCase):
    """v55 (demande utilisateur) : Chance du nombre après un jet raté, Don féerique = l'action Aider."""

    def _hob(self, level=1):
        ch = Engine.new_character(DB)
        eng = Engine(DB, ch)
        ch.race = "Hobgobelin"
        ch.classes[0]["niveau"] = level
        eng.normalize()
        return eng

    def test_chance_du_nombre(self):
        eng = self._hob()
        res = eng.use_turn_action("classe:race:hobgobelin:chance-du-nombre")   # la tuile explique seulement
        self.assertFalse(res["ok"])
        self.assertTrue(res.get("apres_jet"))
        luck = eng.numbers_luck("sauvegarde")
        self.assertEqual((luck["max"], luck["reste"]), (3, 2))
        self.assertIsNone(eng.numbers_luck("degats"))
        self.assertEqual(eng.use_numbers_luck(0)["bonus"], 0)            # sans allié : rien de dépensé
        self.assertEqual(eng.numbers_luck()["reste"], 2)
        use = eng.use_numbers_luck(5, "attaque")
        self.assertEqual((use["bonus"], use["text"]), (3, "Chance du nombre +3 (5 alliés à 9 m ou moins)"))
        self.assertEqual(eng.use_numbers_luck(1, "test")["bonus"], 1)
        self.assertIsNone(eng.numbers_luck("test"))                      # 2 utilisations (bonus de maîtrise)

    def test_don_feerique(self):
        eng = self._hob()
        a = next(x for x in eng.race_actions() if x["nom"] == "Don féerique")
        self.assertEqual((a["niveau"], a["jet"], a["degats"], a["options_aide"]), (1, "aucun", "", []))
        self.assertTrue(a["aide_feerique"])
        eng = self._hob(3)
        opts = eng.fey_gift_options()
        self.assertEqual([o["cle"] for o in opts], ["hospitalite", "passage", "rancune"])
        self.assertEqual(opts[0]["pv_temp"], "1d6+2")
        res = eng.use_turn_action("classe:race:hobgobelin:don-feerique")
        self.assertTrue(res["ok"])
        self.assertIsNone(res.get("degats"))


class ManoeuvreUniqueTests(unittest.TestCase):
    """v55 (demande utilisateur) : « L'attaque touche-t-elle ? » — une seule manœuvre cochée à la fois."""

    def test_cocher_une_manoeuvre_remplace_la_precedente(self):
        sys.path.insert(0, str(ROOT / "tests"))
        import qt_stub
        qt_stub.install()
        from ui.on_hit_dialog import OnHitDialog
        opts = [{"key": k, "label": "Manœuvre : " + k, "dice": "1d8", "cout": "1 dé de supériorité",
                 "groupe": "manoeuvre"} for k in ("man:Riposte", "man:Feinte")] + [
            {"key": "rider:0", "label": "Faveur", "dice": "1d4", "cout": "", "groupe": ""}]
        dlg = OnHitDialog(None, "Attaque", opts)
        dlg.checks["rider:0"].setChecked(True)
        dlg.checks["man:Riposte"].setChecked(True)
        dlg._exclusive("man:Riposte")
        dlg.checks["man:Feinte"].setChecked(True)
        dlg._exclusive("man:Feinte")                     # signal toggled du vrai Qt
        self.assertEqual(sorted(dlg.chosen()), ["man:Feinte", "rider:0"])


class SursautActiviteTests(unittest.TestCase):
    """v55 (demande utilisateur) : Sursaut d'activité rend l'action en combat (nouvelle action Attaquer)."""

    def _fighter(self, mode, level):
        ch = Engine.new_character(DB)
        eng = Engine(DB, ch)
        eng.set_edition_mode(mode)
        ch.classes[0]["niveau"] = level
        eng.normalize()
        eng.start_combat()
        eng.start_turn()
        return eng

    def test_apres_l_action_attaquer(self):
        for mode in ("2014", "2024"):
            eng = self._fighter(mode, 5)
            att = next(t["id"] for t in eng.turn_actions() if t["id"].startswith("arme:"))
            self.assertTrue(eng.use_turn_action(att)["ok"])
            res = eng.use_turn_action("classe:sursaut")          # au milieu de l'action Attaquer : en attente
            self.assertNotIn("action supplémentaire disponible", res["message"])
            res = eng.use_turn_action(att)                       # 2e attaque : l'action est rendue
            self.assertIn("Sursaut d'activité : action supplémentaire disponible.", res["message"])
            self.assertTrue(eng.use_turn_action(att)["ok"])
            self.assertTrue(eng.use_turn_action(att)["ok"])
            self.assertFalse(eng.use_turn_action(att)["ok"])     # pas de 3e action

    def test_avant_d_agir(self):
        eng = self._fighter("2014", 2)
        self.assertTrue(eng.use_turn_action("classe:sursaut")["ok"])
        self.assertTrue(eng.use_turn_action("commune:foncer")["ok"])
        self.assertTrue(eng.use_turn_action("commune:foncer")["ok"])
        self.assertFalse(eng.use_turn_action("commune:foncer")["ok"])
        eng.end_turn()
        eng.start_turn()                                         # rien ne reste en attente au tour suivant
        self.assertNotIn(eng.SURGE_PENDING, eng.ch.tour_utilises)


class CapacitesLot1Tests(unittest.TestCase):
    """v55 (audit des capacités) : Imposition des mains soigne depuis la tuile, capacités « après le jet » dans la
    fenêtre de dés, Frappe éclair / Prise de fer / Mains lestes / Maître tacticien agissent sur le tour."""

    def _eng(self, cls, level, sub="", mode="2014"):
        ch = Engine.new_character(DB)
        eng = Engine(DB, ch)
        eng.set_edition_mode(mode)
        ch.classes = [{"nom": cls, "niveau": level, "sous_classe": sub, "pv_jets": [], "edition": int(mode)}]
        eng.normalize()
        eng.start_combat()
        eng.start_turn()
        return eng

    def test_imposition_des_mains(self):
        for mode, kind in (("2014", "Action"), ("2024", "Action bonus")):
            eng = self._eng("Paladin", 3, mode=mode)
            t = next(x for x in eng.turn_actions() if x["id"] == "classe:imposition")
            self.assertEqual(t["type"], kind)
            res = eng.use_turn_action("classe:imposition")
            self.assertFalse(res["ok"])
            self.assertTrue(res["imposition"])
            self.assertEqual(eng.lay_on_hands_left(), 15)            # la tuile seule ne dépense rien
            eng.ch.pv_actuels = 5
            out = eng.lay_on_hands_turn(4, "soi")
            self.assertTrue(out["ok"])
            self.assertEqual((eng.ch.pv_actuels, eng.lay_on_hands_left()), (9, 11))
            self.assertTrue(eng.ch.tour_action if kind == "Action" else eng.ch.tour_bonus)
            self.assertFalse(eng.lay_on_hands_turn(2, "allie")["ok"])  # économie déjà dépensée

    def test_apres_le_jet(self):
        eng = self._eng("Guerrier", 9)
        self.assertEqual([a["id"] for a in eng.after_roll_actions("sauvegarde", "")], ["cap:inflexible"])
        self.assertEqual(eng.after_roll_actions("attaque", ""), [])
        res = eng.use_turn_action("classe:cap:inflexible")
        self.assertTrue(res.get("apres_jet"))
        out = eng.use_after_roll("cap:inflexible", "sauvegarde", "")
        self.assertTrue(out["ok"])
        self.assertEqual(eng.after_roll_actions("sauvegarde", ""), [])      # 1 utilisation au niveau 9
        rogue = self._eng("Roublard", 20)
        self.assertEqual([a["effet"] for a in rogue.after_roll_actions("attaque", "")], ["vingt"])

    def test_economie(self):
        eng = self._eng("Guerrier", 15, "Samouraï")
        self.assertFalse(eng.use_turn_action("classe:cap:frappe_eclair_samourai")["ok"])   # hors action Attaquer
        att = next(t["id"] for t in eng.turn_actions() if t["id"].startswith("arme:") and t["disponible"])
        for _ in range(3):
            self.assertTrue(eng.use_turn_action(att)["ok"])
        self.assertFalse(eng.use_turn_action(att)["ok"])
        self.assertTrue(eng.use_turn_action("classe:cap:frappe_eclair_samourai")["ok"])
        self.assertTrue(eng.use_turn_action(att)["ok"])                # attaque supplémentaire
        self.assertFalse(eng.use_turn_action(att)["ok"])
        for cls, sub, tile, test in (("Roublard", "Voleur", "classe:cap:mains_lestes", ["Escamotage"]),
                                     ("Guerrier", "Pancratiaste", "classe:cap:prise_fer", ["Athlétisme"]),
                                     ("Roublard", "Conspirateur", "classe:cap:maitre_tactique", None)):
            eng = self._eng(cls, 3, sub)
            res = eng.use_turn_action(tile)
            self.assertTrue(res["ok"], res["message"])
            self.assertEqual(res.get("tests"), test)
            self.assertTrue(eng.ch.tour_bonus)


class EtatsCapacitesTests(unittest.TestCase):
    """v55 (audit des capacités, lot 2) : les capacités « bonus sur soi » posent leur état, avec ses effets."""

    def _eng(self, cls, level, sub="", mode="2014"):
        return CapacitesLot1Tests._eng(self, cls, level, sub, mode)

    def test_etats_poses(self):
        for cls, lvl, sub, tile, fx in (
                ("Ensorceleur", 14, "Lignée draconique", "classe:cap:ailes_dragon", "ailes_dragon"),
                ("Guerrier", 15, "Soldat psi", "classe:psi_bond", "bond_psi"),
                ("Paladin", 20, "Serment de gloire", "classe:cap:legende_vivante", "legende_vivante"),
                ("Barde", 6, "Collège du Savoir", "classe:cap:contre_charme", "contre_charme"),
                ("Rôdeur", 7, "Traqueur d'horizon", "classe:cap:pas_ethere", "pas_ethere"),
                ("Artificier", 3, "Horloger", "classe:cap:rouages_efficacite", "rouages_efficacite")):
            eng = self._eng(cls, lvl, sub)
            self.assertTrue(eng.use_turn_action(tile)["ok"], tile)
            self.assertIn(fx, eng.ch.effets_actifs, tile)
        eng = self._eng("Guerrier", 15, "Soldat psi")
        eng.use_turn_action("classe:psi_bond")
        self.assertEqual(eng.other_speeds()["vol"], 2 * eng.speed())
        eng.new_round()                                          # « jusqu'à la fin du tour »
        self.assertNotIn("bond_psi", eng.ch.effets_actifs)

    def test_cibles_et_options(self):
        eng = self._eng("Barbare", 10, "Voie du Zélote")
        self.assertEqual(eng.state_targets("classe:cap:presence_zelee")["cible"], "allies")
        eng.use_turn_action("classe:cap:presence_zelee")
        self.assertNotIn("presence_zelee", eng.ch.effets_actifs)  # posé sur les alliés (site), pas sur soi
        eng = self._eng("Guerrier", 15, "Soldat psi")
        eng.state_on_self = False
        eng.use_turn_action("classe:psi_rempart")
        self.assertNotIn("abri_partiel", eng.ch.effets_actifs)
        eng = self._eng("Druide", 2, "Cercle du berger")
        self.assertEqual([o["nom"] for o in eng.tile_options("classe:cap:totem_esprit")], ["Ours", "Faucon", "Licorne"])
        eng.tile_choice = "Ours"
        eng.use_turn_action("classe:cap:totem_esprit")
        self.assertIn("esprit_ours", eng.ch.effets_actifs)
        self.assertEqual(eng.ch.pv_temporaires, 7)

    def test_mecaniques(self):
        eng = self._eng("Paladin", 20, "Serment de conquête")
        eng.use_turn_action("classe:cap:conquerant_invincible")
        self.assertEqual((eng.attacks_per_action(), eng.crit_min()), (3, 19))
        eng = self._eng("Paladin", 20, "Serment des anciens")
        eng.use_turn_action("classe:cap:champion_antique")
        eng.ch.pv_actuels = 10
        eng.new_round()
        self.assertEqual(eng.ch.pv_actuels, 20)
        eng = self._eng("Clerc", 1, "Domaine du crépuscule")
        eng.use_turn_action("classe:cap:benediction_vigilance")
        self.assertIn("Bénédiction de vigilance", eng.initiative_detail()["avantage"])
        eng.record_initiative(12)
        self.assertNotIn("benediction_vigilance", eng.ch.effets_actifs)
        eng = self._eng("Roublard", 3)
        eng.use_turn_action("classe:cap:visee_stable")
        att = next(t["id"] for t in eng.turn_actions() if t["id"].startswith("arme:") and t["disponible"])
        self.assertEqual(eng.use_turn_action(att)["attaque"].mode, "avantage")
        self.assertNotIn("avantage_prochaine_attaque", eng.ch.effets_actifs)   # une seule attaque


class SortsCapacitesTests(unittest.TestCase):
    """v55 (audit des capacités, lot 3) : les capacités qui lancent un sort le lancent, le Conduit divin demande son
    option, les capacités résolues par un test le lancent."""

    def _eng(self, cls, level, sub="", mode="2014"):
        return CapacitesLot1Tests._eng(self, cls, level, sub, mode)

    def test_sort_lance(self):
        eng = self._eng("Rôdeur", 20, "Vagabond féerique", "2024")
        res = eng.use_turn_action("classe:cap:vagabond_brumes")
        self.assertTrue(res["ok"])
        self.assertEqual((res["sort_classe"], res["sort_niveau"], res["sort_emplacement"]), ("Foulée brumeuse", 2, False))
        eng = self._eng("Moine", 20, "Voie de l'Ombre")
        tile = "classe:cap:artiste_ombres"
        self.assertIn("Silence", [o["nom"] for o in eng.tile_options(tile)])
        self.assertFalse(eng.use_turn_action(tile)["ok"])                  # sort à choisir : rien n'est dépensé
        eng.tile_choice = "Silence"
        self.assertEqual(eng.use_turn_action(tile)["sort_classe"], "Silence")

    def test_conduit_divin_option(self):
        eng = self._eng("Clerc", 20, "Domaine de la Guerre")
        names = [o["nom"] for o in eng.tile_options("classe:conduit_clerc")]
        self.assertIn("Bénédiction du dieu de la guerre", names)
        eng.tile_choice = "Bénédiction du dieu de la guerre"
        self.assertIn("Bénédiction du dieu de la guerre", eng.use_turn_action("classe:conduit_clerc")["message"])

    def test_halo_unique_et_tests(self):
        eng = self._eng("Clerc", 20, "Domaine de la Lumière", "2024")
        ids = [t["id"] for t in eng.turn_actions()]
        self.assertNotIn("classe:cap:halo_lumiere", ids)
        self.assertIn("classe:cap:couronne_lumiere", ids)
        eng = self._eng("Roublard", 20, "Bretteur")
        self.assertEqual(eng.use_turn_action("classe:cap:panache")["tests"], ["Persuasion"])


class ReactionsDefensivesTests(unittest.TestCase):
    """v55 (audit des capacités, lot 4) : les réactions défensives sont proposées dans « On m'attaque ! », leur tuile
    l'explique seulement ; les réactions qui protègent un allié demandent les dégâts."""

    def _eng(self, cls, level, sub="", mode="2014"):
        return CapacitesLot1Tests._eng(self, cls, level, sub, mode)

    def _use(self, eng, stage, key):
        opt = next(o for o in eng.defense_options(stage) if o["key"] == key)
        return eng.use_defense(opt)

    def test_on_m_attaque(self):
        self.assertTrue(self._use(self._eng("Magicien", 20, "Illusionniste", "2024"), "attaque", "cap:moi_illusoire")["rate"])
        self.assertEqual(self._use(self._eng("Magicien", 20, "Magie de guerre"), "attaque", "cap:deviation_arcanique")["ca"], 2)
        self.assertTrue(self._use(self._eng("Occultiste", 20, "Le Grand Ancien"), "attaque", "cap:garde_entropique")["desavantage"])
        self.assertTrue(self._use(self._eng("Clerc", 20, "Domaine de la Tombe"), "attaque", "cap:sentinelle_mort")["normal"])
        self.assertTrue(self._use(self._eng("Rôdeur", 20, "Chasseur"), "degats", "cap:esquive_instinctive_chasseur")["moitie"])
        eng = self._eng("Occultiste", 20, "L'Archifée")
        res = eng.use_turn_action("classe:cap:fuite_brumeuse")          # la tuile explique seulement
        self.assertFalse(res["ok"])
        self.assertTrue(res.get("defense"))
        self._use(eng, "degats", "cap:fuite_brumeuse")
        self.assertIn("invisible", eng.ch.effets_actifs)
        self.assertEqual(eng.defense_options("degats"), [])               # réaction prise

    def test_proteger_un_allie(self):
        eng = self._eng("Paladin", 20, "Serment de Rédemption")
        tile = "classe:cap:aura_gardien"
        self.assertTrue(eng.ally_damage(tile))
        self.assertFalse(eng.use_turn_action(tile)["ok"])                  # dégâts à indiquer
        eng.ch.pv_actuels = 50
        eng.tile_damage = 7
        self.assertTrue(eng.use_turn_action(tile)["ok"])
        self.assertEqual(eng.ch.pv_actuels, 43)


class RappelStyleCombatTests(unittest.TestCase):
    """v55 (demande utilisateur) : « Début de mon tour » ne cite que le style de combat choisi, pas toute la liste."""

    def test_seul_le_style_choisi(self):
        eng = CapacitesLot1Tests._eng(self, "Guerrier", 5, "Champion", "2014")
        sid = eng.fighting_style_slots()[0]["id"]
        eng.ch.styles_combat[sid] = "Défense"
        self.assertFalse([r for r in eng.start_turn()["rappels"] if "Style de combat" in r])
        eng.ch.styles_combat[sid] = "Combat à mains nues"
        rappels = [r for r in eng.start_turn()["rappels"] if "Style de combat" in r]
        self.assertEqual(len(rappels), 1)
        self.assertIn("Combat à mains nues", rappels[0])
        self.assertNotIn("Interception", rappels[0])


class RageArmureLourdeTests(unittest.TestCase):
    """v55 (demande utilisateur) : rage en armure lourde — refusée en 2024, permise avec un avertissement en 2014."""

    def _eng(self, mode, armor):
        eng = CapacitesLot1Tests._eng(self, "Guerrier", 5, "Champion", mode)
        eng.ch.classes.append({"nom": "Barbare", "niveau": 2, "sous_classe": "", "pv_jets": [], "edition": int(mode)})
        eng.normalize()
        eng.ch.armure["nom"] = armor
        return eng

    def test_2024_refusee(self):
        eng = self._eng("2024", "Cotte de mailles")
        tile = next(t for t in eng.turn_actions() if t["id"] == "classe:rage")
        self.assertFalse(tile["disponible"])
        self.assertFalse(eng.use_turn_action("classe:rage")["ok"])
        self.assertEqual(eng.resource_used("rage"), 0)

    def test_2014_avertie(self):
        res = self._eng("2014", "Cotte de mailles").use_turn_action("classe:rage")
        self.assertTrue(res["ok"])
        self.assertIn("Armure lourde", res["message"])
        res = self._eng("2014", "Armure de cuir").use_turn_action("classe:rage")
        self.assertNotIn("Armure lourde", res["message"])


class ZeroPVToutGriseTests(unittest.TestCase):
    """v55 (demande utilisateur) : à 0 PV, toutes les tuiles sont grisées — Sursaut d'activité (gratuit) compris."""

    def test_tout_grise(self):
        eng = CapacitesLot1Tests._eng(self, "Guerrier", 5, "Champion", "2014")
        tiles = {t["id"]: t for t in eng.turn_actions()}
        self.assertTrue(tiles["classe:sursaut"]["disponible"])
        eng.ch.pv_actuels = 0
        tiles = eng.turn_actions()
        self.assertEqual([t["id"] for t in tiles if t["disponible"] and not t["id"].startswith("inspiration:")], [])
        self.assertFalse(eng.use_turn_action("classe:sursaut")["ok"])
        self.assertFalse(any(eng.weapon_action_state(r)[0] for r in ({"action": "Action"}, {"action": "Gratuit"})))
        eng.ch.pv_actuels = 5
        self.assertTrue(next(t for t in eng.turn_actions() if t["id"] == "classe:sursaut")["disponible"])
