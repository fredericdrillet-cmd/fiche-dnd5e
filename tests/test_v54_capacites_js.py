"""v54 : capacités de classe et de sous-classe qui imposent un jet de sauvegarde — DD calculé sur la bonne
caractéristique du personnage, effet d'un échec et d'une réussite (fenêtre des dés ou fenêtre d'information)."""
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))

import qt_stub  # noqa: E402

qt_stub.install()

from core import dice as D  # noqa: E402
from core import save_effects as S  # noqa: E402
from core.class_tiles import TILES  # noqa: E402
from core.data_loader import Database  # noqa: E402
from core.engine import Engine  # noqa: E402
from core.rules import norm  # noqa: E402

DB = Database(ROOT / "data")


def make(cls, lvl, sub="", ed="2014", opts=None):
    ch = Engine.new_character(DB)
    ch.edition_mode = ed
    ch.classes = [{"nom": cls, "niveau": lvl, "sous_classe": sub, "pv_jets": []}]
    if opts:
        ch.options_classe = opts
    eng = Engine(DB, ch)
    eng.normalize()
    return eng


class RegistryTests(unittest.TestCase):
    def test_chaque_tuile_a_js_a_ses_effets(self):
        missing = [t["id"] for t in TILES if t["js"] and t["id"] not in S.TILES]
        self.assertEqual(missing, [])

    def test_effets_sans_tuile_orpheline(self):
        ids = {t["id"] for t in TILES}
        self.assertEqual([k for k in S.TILES if k.split("@")[0] not in ids], [])

    def test_tuiles_sans_js_declare(self):
        ids = {t["id"]: t for t in TILES}
        for tid in S.TILE_JS:
            self.assertIn(tid, ids)
            self.assertFalse(ids[tid]["js"], tid)

    def test_regles_connues(self):
        rules = {"moitie", "aucun", "toujours", "reussite", "double", ""}
        for table in (S.TILES, S.ACTIONS, S.CHOICES, S.ON_HIT):
            for k, v in table.items():
                self.assertIn(v["succes"], rules, k)
                self.assertTrue(v["echec"], k)

    def test_tempete_dechainee(self):
        ids = {t["id"]: t for t in TILES}
        for k in ("cap:tempete_desert", "cap:tempete_mer", "cap:tempete_toundra"):
            self.assertEqual(ids[k]["js"], "CON")


class DcTests(unittest.TestCase):
    def test_manoeuvres_dd_force_ou_dex(self):
        eng = make("Guerrier", 5, "Maître de guerre",
                   opts={"manoeuvres": ["Croc-en-jambe", "Attaque menaçante", "Riposte"]})
        acts = {a["id"]: a for a in eng.class_actions()}
        sv = eng.action_save(acts["manoeuvre:croc-en-jambe"])
        self.assertEqual(sv["dd"], eng.maneuver_dc())
        self.assertEqual(sv["carac"], "Force")
        self.assertIn("à terre", sv["echec"])
        self.assertEqual(eng.action_save(acts["manoeuvre:attaque-menacante"])["carac"], "Sagesse")
        self.assertIsNone(eng.action_save(acts["manoeuvre:riposte"]))

    def test_presence_intimidante_2014_charisme_2024_force(self):
        e14 = make("Barbare", 14, "Berserker")
        e24 = make("Barbare", 14, "Berserker", ed="2024")
        a14 = next(a for a in e14.class_actions() if a["id"] == "cap:presence_intimidante")
        a24 = next(a for a in e24.class_actions() if a["id"] == "cap:presence_intimidante")
        s14, s24 = e14.action_save(a14), e24.action_save(a24)
        self.assertEqual(s14["dd"], 8 + e14.prof + e14.mod("Charisme"))
        self.assertIn("Charisme", s14["calcul"])
        self.assertEqual(s24["dd"], 8 + e24.prof + e24.mod("Force"))
        self.assertIn("Force", s24["calcul"])
        self.assertIn("24 heures", s14["reussite"])
        self.assertIn("1 minute", s24["echec"])

    def test_conduit_divin_dd_des_sorts(self):
        eng = make("Clerc", 6, "Domaine de la Lumière")
        a = next(a for a in eng.class_actions() if a["id"] == "conduit:radiance-de-l-aube")
        sv = eng.action_save(a)
        self.assertEqual(sv["dd"], eng.caster("Clerc")["dc"])
        self.assertEqual((sv["carac"], sv["succes"]), ("Constitution", "moitie"))
        res = eng.use_class_action("conduit_clerc", 0, "Radiance de l'aube")
        self.assertTrue(res["ok"])
        self.assertEqual(res["degats"].formula, "2d10+6")
        self.assertEqual(res["degats"].save["dd"], sv["dd"])

    def test_renvoi_sans_des_fenetre_d_information(self):
        eng = make("Clerc", 2)
        res = eng.use_class_action("renvoi")
        self.assertTrue(res["ok"])
        self.assertIsNone(res["degats"])
        self.assertEqual(res["save"]["carac"], "Sagesse")
        text = D.save_info_text(res["save"])
        self.assertIn("DD {}".format(res["save"]["dd"]), text)
        self.assertIn("Échec : renvoyée", text)

    def test_runes_et_tirs(self):
        eng = make("Guerrier", 7, "Chevalier runique", opts={"runes": ["Rune du feu", "Rune de la pierre"]})
        for a in eng.class_actions():
            if a["id"] in ("rune:rune-du-feu", "rune:rune-de-la-pierre"):
                sv = eng.action_save(a)
                self.assertEqual(sv["dd"], 8 + eng.prof + eng.mod("Constitution"), a["id"])


class ChannelSplitTests(unittest.TestCase):
    def test_parjure_et_couronne_separes(self):
        for sub, names in (("Parjure", ["Contrôle des morts-vivants", "Aspect terrifiant"]),
                           ("Serment de la Couronne", ["Défi du champion", "Renverser le cours du combat"])):
            eng = make("Paladin", 5, sub)
            self.assertEqual([o["nom"] for o in eng.channel_options("Paladin")], names)
            acts = {a["nom"]: a for a in eng.class_actions() if a["id"].startswith("conduit:")}
            self.assertEqual(sorted(acts), sorted(names))
            self.assertEqual(eng.action_save(acts[names[0]])["carac"], "Sagesse")
            if "Renverser le cours du combat" in acts:
                self.assertIsNone(eng.action_save(acts["Renverser le cours du combat"]))

    def test_options_de_conduit_couvertes(self):
        """Chaque option de Conduit divin dont le texte impose un JS à une cible a ses effets."""
        missing = []
        for cls in ("Clerc", "Paladin"):
            for ed in ("2014", "2024"):
                base = make(cls, 20, "", ed)
                c = base.db.classes[cls] if isinstance(base.db.classes, dict) else \
                    next(x for x in base.db.classes if x["nom"] == cls)
                for sub in c.get("sous_classes", []):
                    eng = make(cls, 20, sub["nom"], ed)
                    for o in eng.channel_options(cls):
                        d = norm(o["description"])
                        if "jet de sauvegarde" in d and S.choice_key(o["nom"]) not in S.CHOICES and \
                                not any(w in d for w in ("vos jets de sauvegarde", "vos allies", "votre jet")):
                            missing.append((ed, sub["nom"], o["nom"]))
        self.assertEqual(missing, [])


class Edition2024Tests(unittest.TestCase):
    def test_etincelle_divine(self):
        eng = make("Clerc", 7, ed="2024")
        acts = {a["id"]: a for a in eng.class_actions()}
        self.assertIn("etincelle_divine", acts)
        self.assertTrue(acts["etincelle_divine"]["formule"].startswith("2d8"))
        res = eng.use_class_action("etincelle_divine")
        self.assertEqual(res["degats"].save["carac"], "Constitution")
        self.assertEqual(res["degats"].save["succes"], "moitie")
        soin = eng.use_class_action("etincelle_divine_soin")
        self.assertIsNone(soin["save"])

    def test_brulure_des_morts_vivants(self):
        eng = make("Clerc", 5, ed="2024")
        res = eng.use_class_action("renvoi")
        self.assertEqual(res["degats"].damage_type, "radiants")
        out = dict(D.save_outcomes(res["degats"].save, 6))
        self.assertTrue(out["Échec"].startswith("6 dégâts — effrayée"))
        self.assertEqual(out["Réussite"], "aucun dégât")

    def test_variantes_2024_archifee(self):
        eng = make("Occultiste", 6, "Archifée", ed="2024")
        acts = {a["id"]: a for a in eng.class_actions()}
        sv = eng.action_save(acts["cap:fuite_brumeuse"])
        self.assertEqual((sv["carac"], sv["succes"]), ("Sagesse", "aucun"))
        self.assertEqual(sv["dd"], 8 + eng.prof + eng.mod("Charisme"))
        e14 = make("Occultiste", 6, "Archifée")
        a14 = next(a for a in e14.class_actions() if a["id"] == "cap:fuite_brumeuse")
        self.assertIsNone(e14.action_save(a14))


class OnHitTests(unittest.TestCase):
    def test_frappe_etourdissante_2014_et_2024(self):
        for ed, word in (("2014", "fin de votre prochain tour"), ("2024", "début de votre prochain tour")):
            eng = make("Moine", 6, ed=ed)
            eng.start_combat()                             # v54 : une fois par tour en combat seulement
            opts = eng.on_hit_options({"nom": "Mains nues"})
            o = next(x for x in opts if x["key"] == "frappe_etourdissante")
            self.assertEqual(o["save"]["dd"], 8 + eng.prof + eng.mod("Sagesse"))
            self.assertIn(word, o["save"]["echec"])
            eng.apply_on_hit(opts, ["frappe_etourdissante"])
            self.assertEqual(len(eng.last_on_hit_saves), 1)
        self.assertIn("vitesse réduite", o["save"]["reussite"])
        self.assertFalse(any(x["key"] == "frappe_etourdissante" for x in eng.on_hit_options({"nom": "Mains nues"})))

    def test_technique_de_la_paume_une_seule(self):
        eng = make("Moine", 3, "Voie de la paume ouverte")
        self.assertFalse([x for x in eng.on_hit_options({"nom": "Mains nues"}) if x.get("groupe") == "paume"])   # 2014 : Déluge seulement
        opts = eng.on_hit_options({"nom": "Mains nues", "deluge": True})
        keys = [x["key"] for x in opts if x.get("groupe") == "paume"]
        self.assertEqual(keys, ["paume_renverser", "paume_repousser", "paume_reactions"])
        eng.apply_on_hit(opts, keys)
        self.assertEqual([s["carac"] for s in eng.last_on_hit_saves], ["Dextérité"])

    def test_manoeuvre_au_toucher(self):
        eng = make("Guerrier", 5, "Maître de guerre", opts={"manoeuvres": ["Croc-en-jambe", "Riposte", "Parade"]})
        slot = {"nom": "Épée longue"}
        opts = eng.on_hit_options(slot)
        eng.apply_on_hit(opts, ["man:Croc-en-jambe"])
        self.assertEqual(eng.last_on_hit_saves[0]["carac"], "Force")
        self.assertIn("Croc-en-jambe", eng.last_on_hit_saves[0]["source"])


class OutcomeTests(unittest.TestCase):
    def test_effets_ajoutes_aux_degats(self):
        sv = {"dd": 13, "carac": "Dextérité", "succes": "moitie", "echec": "dégâts de tonnerre et repoussée de 3 m",
              "reussite": "moitié des dégâts, pas repoussée"}
        out = dict(D.save_outcomes(sv, 9))
        self.assertEqual(out["Échec"], "9 dégâts — dégâts de tonnerre et repoussée de 3 m")
        self.assertTrue(out["Réussite"].startswith("4 dégâts"))

    def test_redondance_masquee(self):
        sv = {"dd": 13, "carac": "Dextérité", "succes": "moitie", "echec": "dégâts de feu complets",
              "reussite": "moitié des dégâts"}
        self.assertEqual(dict(D.save_outcomes(sv, 9))["Échec"], "9 dégâts")

    def test_paume_vibratoire(self):
        sv = {"dd": 15, "carac": "Constitution", "succes": "reussite", "echec": "elle tombe à 0 point de vie",
              "reussite": "dégâts nécrotiques"}
        out = dict(D.save_outcomes(sv, 55))
        self.assertEqual(out["Échec"], "elle tombe à 0 point de vie")
        self.assertEqual(out["Réussite"], "55 dégâts")

    def test_sans_des(self):
        sv = {"dd": 13, "carac": "Sagesse", "succes": "", "echec": "effrayée", "reussite": "aucun effet",
              "calcul": "8 + maîtrise + mod. de Charisme", "source": "Présence"}
        self.assertEqual(D.save_outcomes(sv, 9), [("Échec", "effrayée"), ("Réussite", "aucun effet")])
        self.assertEqual(D.save_banner(sv), "Présence : DD 13 — jet de sauvegarde de Sagesse "
                                            "(DD : 8 + maîtrise + mod. de Charisme)")


class UiTests(unittest.TestCase):
    def test_fenetre_des_avec_effets(self):
        from ui import dice_dialog
        eng = make("Guerrier", 5, "Maître de guerre", opts={"manoeuvres": ["Croc-en-jambe"]})
        res = eng.use_class_action("manoeuvre:croc-en-jambe")
        self.assertTrue(res["ok"])
        self.assertIsNotNone(res["attaque"])              # attaque d'arme : dégâts (arme + dé) si elle touche
        spec = res["degats"]
        self.assertEqual(spec.save["carac"], "Force")
        out = dict(D.save_outcomes(spec.save, 8))
        self.assertEqual(out["Échec"], "8 dégâts — à terre (taille Grande ou moins)")
        self.assertTrue(out["Réussite"].startswith("8 dégâts (dégâts complets"))
        d = dice_dialog.DamageRollDialog(None, spec)
        self.assertIsNotNone(d.save_label)
        d._show_save()

    def test_fenetre_d_information(self):
        from ui import dice_dialog
        eng = make("Barbare", 14, "Berserker")
        a = next(a for a in eng.class_actions() if a["id"] == "cap:presence_intimidante")
        dice_dialog.show_save_info(None, eng.action_save(a))      # sans exception (Qt simulé)
        dice_dialog.show_save_info(None, None)

    def test_combat_tab_handler(self):
        from ui import combat_tab
        self.assertTrue(hasattr(combat_tab.CombatTab, "_save_info_after"))


class AllClassesSmokeTests(unittest.TestCase):
    def test_toutes_les_actions(self):
        """Toutes les classes et sous-classes, niveau 20, 2014 et 2024 : action_save ne plante pas, et chaque
        action qui annonce un JS de la cible a son DD et ses effets."""
        for ed in ("2014", "2024"):
            base = make("Guerrier", 1, ed=ed)
            classes = base.db.classes if isinstance(base.db.classes, list) else list(base.db.classes.values())
            for c in classes:
                for sub in [{"nom": ""}] + list(c.get("sous_classes", [])):
                    eng = make(c["nom"], 20, sub["nom"], ed)
                    for a in eng.class_actions():
                        sv = eng.action_save(a)
                        if sv is not None:
                            self.assertTrue(sv["carac"] and sv["echec"] and sv["dd"] >= 8, (ed, a["id"]))
                        if a.get("js"):
                            self.assertIsNotNone(sv, (ed, sub["nom"], a["id"]))


if __name__ == "__main__":
    unittest.main()
