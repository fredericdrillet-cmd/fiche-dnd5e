"""v54 : un sort de convocation (Appel de familier, Animation des morts, Convocation de bête…) ajoute la créature
appelée à l'onglet Familiers / Invocations ; nombre selon le niveau d'emplacement ; disparition à la fin de la
concentration ; sorts 2024 sans créature."""
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))

import qt_stub  # noqa: E402

qt_stub.install()

from core import companions as C  # noqa: E402
from core.data_loader import Database  # noqa: E402
from core.engine import Engine  # noqa: E402

DB = Database(ROOT / "data")


def make(cls="Magicien", lvl=17, ed="2014", pacte=""):
    ch = Engine.new_character(DB)
    ch.edition_mode = ed
    ch.classes = [{"nom": cls, "niveau": lvl, "sous_classe": "", "pv_jets": []}]
    eng = Engine(DB, ch)
    eng.normalize()
    if pacte:
        eng.ch.pacte = pacte
    return eng


def ids(opts):
    return {o["id"]: o["nombre"] for o in opts}


class OptionsTests(unittest.TestCase):
    def test_chaque_sort_source_existe(self):
        """Chaque sort cité par une créature se retrouve par son nom (Appel infernal compris, ajouté en v54)."""
        eng = make()
        missing = set()
        for e in DB.entities.values():
            for s in (e.get("summon_info") or {}).get("sources", []):
                if s.get("kind") != "spell":
                    continue
                names = [n for n in DB.spells if C.spell_base(n) == C.spell_base(s["name"])]
                if not names:
                    missing.add(s["name"])
        self.assertEqual(missing, set())
        self.assertTrue(eng.summon_options("Convocation de rejeton d'ombre", 3))
        self.assertTrue(eng.summon_options("Convocation d'artificiel", 4))
        self.assertTrue(eng.summon_options("Invocation d'êtres sylvestres", 4))

    def test_familier_et_pacte(self):
        eng = make()
        self.assertIn("chat", ids(eng.summon_options("Appel de familier", 1)))
        self.assertNotIn("diablotin", ids(eng.summon_options("Appel de familier", 1)))
        chain = make("Occultiste", 3, pacte="Pacte de la chaîne")
        self.assertIn("diablotin", ids(chain.summon_options("Appel de familier", 1)))

    def test_nombres_selon_niveau(self):
        eng = make()
        self.assertEqual(ids(eng.summon_options("Animation des morts", 3))["squelette"], 1)
        self.assertEqual(ids(eng.summon_options("Animation des morts", 5))["zombi"], 5)
        cdm = ids(eng.summon_options("Création de mort-vivant", 8))
        self.assertEqual((cdm["goule"], cdm["bleme"]), (5, 2))
        self.assertNotIn("momie", cdm)
        self.assertEqual(ids(eng.summon_options("Invocation d'animaux", 3))["loup"], 8)
        self.assertEqual(ids(eng.summon_options("Invocation d'animaux", 5))["ours_blanc"], 2)
        self.assertEqual(ids(eng.summon_options("Invocation d'élémentaires mineurs", 8))["gargouille"], 3)
        self.assertEqual(eng.summon_options("Boule de feu", 3), [])

    def test_2024(self):
        eng = make(ed="2024")
        self.assertEqual(eng.summon_options("Invocation d'animaux (2024)", 3), [])
        self.assertEqual(set(ids(eng.summon_options("Appel de destrier (2024)", 2))),
                         {"destrier_outremonde_celeste", "destrier_outremonde_fee", "destrier_outremonde_fielon"})
        self.assertIn("squelette", ids(eng.summon_options("Animation des morts (2024)", 3)))
        self.assertIn("esprit_bestial_air", ids(eng.summon_options("Convocation de bête (2024)", 2)))

    def test_destrier_2014(self):
        opts = ids(make("Paladin", 5).summon_options("Appel de destrier", 2))
        self.assertEqual(set(opts), {"cheval_guerre", "poney", "chameau", "matin", "srd_elan"})


class FichesManuellesTests(unittest.TestCase):
    def test_destrier_outremonde_echelonne(self):
        eng = make("Paladin", 9, ed="2024")
        inst = eng.summon_cast("Appel de destrier (2024)", 4, "destrier_outremonde_fielon")[0]
        sh = eng.entity_sheet(inst)
        self.assertEqual((sh["ca"], sh["pv_max"]), (14, 45))
        self.assertEqual(sh["actions"][0]["damage_dice"], "1d8+4")

    def test_appel_infernal_et_demon_majeur(self):
        eng = make("Magicien", 9)
        self.assertIn("Occultiste", DB.find_spell("Appel infernal")["classes"])
        self.assertIn("diablotin", ids(eng.summon_options("Appel infernal", 5)))
        self.assertEqual(set(ids(eng.summon_options("Convocation de démon majeur", 4))), {"barlgura", "demon_ombres"})

    def test_serviteurs_morts_vivants(self):
        eng = make("Magicien", 8)
        eng.ch.classes[0]["sous_classe"] = "École de la Nécromancie"
        self.assertEqual(ids(eng.summon_options("Animation des morts", 3))["zombi"], 2)
        inst = eng.summon_cast("Animation des morts", 3, "zombi", 1)[0]
        sh = eng.entity_sheet(inst)
        self.assertEqual(sh["pv_max"], DB.entities["zombi"]["hp_base"] + 8)
        self.assertEqual(sh["actions"][0]["damage_dice"], "1d6+4")
        plain = make("Magicien", 8)
        self.assertEqual(ids(plain.summon_options("Animation des morts", 3))["zombi"], 1)


class CompagnonRodeur2014Tests(unittest.TestCase):
    """Maître des bêtes 2014 : choix du compagnon à la montée de niveau, ajout automatique, fiche selon le niveau."""

    def test_choix_a_la_montee_de_niveau(self):
        eng = make("Rôdeur", 2)
        sim = eng.simulate_level_up("Rôdeur")
        sim.ch.find_class("Rôdeur")["sous_classe"] = "Maître des bêtes"
        sim.normalize()
        self.assertEqual(eng.level_option_keys(sim), {"compagnon_rodeur"})
        self.assertIn("options", {m["kind"] for m in eng.level_up_report(sim, "Rôdeur")["dans_assistant"]})
        opts = next(s for s in sim.option_sets() if s["key"] == "compagnon_rodeur")["options"]
        self.assertIn("Loup (FP 1/4)", opts)
        self.assertNotIn("Cheval de selle (FP 1/4)", opts)             # taille G : exclu
        self.assertIn("Bête de la terre (compagnon primal, Tasha)", opts)
        sim.set_class_option("compagnon_rodeur", 0, "Loup (FP 1/4)")
        sim.normalize()
        self.assertEqual([(m["id"], m["auto"]) for m in sim.ch.menagerie], [("loup", True)])

    def test_fiche_suit_le_niveau(self):
        eng = make("Rôdeur", 3)
        eng.ch.classes[0]["sous_classe"] = "Maître des bêtes"
        eng.set_class_option("compagnon_rodeur", 0, "Loup (FP 1/4)")
        eng.normalize()
        inst = eng.ch.menagerie[0]
        sh = eng.entity_sheet(inst)                                     # loup : CA 13, 11 PV, +4, 2d4+2
        self.assertEqual((sh["ca"], sh["pv_max"], inst["pv"]), (15, 12, 12))
        self.assertEqual((sh["actions"][0]["attack_bonus"], sh["actions"][0]["damage_dice"]), (6, "2d4+4"))
        self.assertEqual(sh["competences"], {"Discrétion": 6, "Perception": 5})
        self.assertIsNone(sh["attaques_multiples"])
        eng.ch.classes[0]["niveau"] = 11
        eng.normalize()
        sh = eng.entity_sheet(inst)
        self.assertEqual((sh["ca"], sh["pv_max"], inst["pv"]), (17, 44, 44))   # PV suivent la montée de niveau
        self.assertEqual((sh["actions"][0]["attack_bonus"], sh["actions"][0]["damage_dice"]), (8, "2d4+6"))
        self.assertEqual(sh["attaques_multiples"], 2)
        self.assertIn("Niveau 11", [t["name"] for t in sh["traits"]])
        tiles = [t for t in eng.turn_actions() if str(t.get("id", "")).startswith("compagnon:")]
        self.assertTrue(tiles and "votre action" in tiles[0]["description"])

    def test_bete_convoquee_independante(self):
        eng = make("Rôdeur", 5)
        eng.ch.classes[0]["sous_classe"] = "Maître des bêtes"
        eng.set_class_option("compagnon_rodeur", 0, "Loup (FP 1/4)")
        eng.normalize()
        spell = eng.summon_cast("Invocation d'animaux", 3, "loup", 2)
        eng.normalize()
        self.assertEqual(len(eng.ch.menagerie), 3)
        self.assertEqual(eng.entity_sheet(spell[0])["ca"], 13)            # loup convoqué : non renforcé

    def test_2024_et_autres_classes(self):
        self.assertIsNone(make("Rôdeur", 5, ed="2024").ranger_option_set())
        self.assertIsNone(make("Rôdeur", 5).ranger_option_set())        # sans sous-classe


class SrdImportTests(unittest.TestCase):
    """Créatures du bestiaire SRD (GrimoireMJ) ajoutées au chargement par data/Invocations_SRD.json."""

    def test_fichier_et_fusion(self):
        import json
        data = json.loads((ROOT / "data" / "Invocations_SRD.json").read_text(encoding="utf-8"))
        self.assertIn("CC BY 4.0", data["source"])
        for e in data["entites_supplementaires"]:
            self.assertIn(e["id"], DB.entities)
            self.assertTrue(e["summon_info"]["sources"], e["id"])
        for eid, sources in data["liens_sources"].items():
            names = {s["name"] for s in DB.entities[eid]["summon_info"]["sources"]}
            self.assertTrue({s["name"] for s in sources} <= names, eid)
        names = [e["name"] for e in DB.entities.values()]
        self.assertEqual(len(names), len(set(names)), "créature en double")

    def test_sorts_completes(self):
        eng = make()
        self.assertIn("srd_lion", ids(eng.summon_options("Invocation d'animaux", 3)))
        self.assertIn("srd_griffon", ids(eng.summon_options("Appel de destrier supérieur", 4)))
        self.assertNotIn("srd_licorne", ids(eng.summon_options("Invocation de céleste", 7)))
        self.assertIn("srd_licorne", ids(eng.summon_options("Invocation de céleste", 9)))
        demons = ids(eng.summon_options("Convocation de démons mineurs", 3))
        self.assertEqual((demons["srd_dretch"], demons["quasit"]), (8, 2))
        self.assertIn("srd_xorn", ids(eng.summon_options("Invocation d'élémentaire", 5)))
        self.assertEqual(make(ed="2024").summon_options("Invocation de céleste (2024)", 7), [])

    def test_fiche_calculee(self):
        eng = make()
        inst = eng.summon_cast("Appel de destrier supérieur", 4, "srd_griffon")[0]
        sheet = eng.entity_sheet(inst)
        self.assertEqual(sheet["ca"], 12)
        self.assertEqual(sheet["pv_max"], 59)
        self.assertEqual([a.get("attack_bonus") for a in sheet["actions"] if a.get("attack_bonus")], [6, 6])


class CastTests(unittest.TestCase):
    def test_ajout_et_niveau_du_sort(self):
        eng = make()
        low = eng.summon_cast("Convocation de bête", 2, "esprit_bestial_air")[0]
        pv2 = low["pv"]
        inst = eng.summon_cast("Convocation de bête", 4, "esprit_bestial_air")[0]
        self.assertEqual(inst["niveau_sort"], 4)
        self.assertGreater(inst["pv"], pv2)
        self.assertEqual(len([m for m in eng.ch.menagerie if m["id"] == "esprit_bestial_air"]), 1)   # remplacé

    def test_concentration_rompue(self):
        eng = make()
        eng.summon_cast("Convocation de bête", 2, "esprit_bestial_terre")
        eng.summon_cast("Animation des morts", 3, "squelette")
        eng.ch.concentration = "Convocation de bête"
        eng.break_concentration()
        self.assertEqual([m["id"] for m in eng.ch.menagerie], ["squelette"])

    def test_plusieurs_et_familier_unique(self):
        eng = make()
        added = eng.summon_cast("Animation des morts", 5, "zombi", 3)
        self.assertEqual([m["nom"] for m in added], ["Zombi 1", "Zombi 2", "Zombi 3"])
        eng.summon_cast("Appel de familier", 1, "chat")
        eng.summon_cast("Appel de familier", 1, "chouette")
        fam = [m["id"] for m in eng.ch.menagerie if m.get("sort") == "appel de familier"]
        self.assertEqual(fam, ["chouette"])

    def test_lancement_reel(self):
        """Le sort lancé depuis la fiche dépense l'emplacement ; la créature s'ajoute ensuite."""
        eng = make()
        res = eng.cast_spell("Animation des morts", True, "", "", 3)
        self.assertTrue(res["ok"])
        self.assertEqual(eng.ch.emplacements_utilises[2], 1)
        eng.summon_cast("Animation des morts", res["niveau"], "squelette", 1)
        self.assertTrue(any(m["id"] == "squelette" for m in eng.ch.menagerie))


class UiTests(unittest.TestCase):
    def test_flux(self):
        from ui import summon_flow as SF
        from ui import dialogs

        class Win:
            def statusBar(self):
                class B:
                    def showMessage(self, *a):
                        pass
                return B()
        eng = make()
        old_choice, old_int = SF.ask_choice, SF.ask_int
        try:
            SF.ask_choice = lambda *a: next(x for x in a[3] if x.startswith("Zombi"))
            SF.ask_int = lambda *a: 2
            added = SF.summon_flow(Win(), eng, "Animation des morts", 4)
        finally:
            SF.ask_choice, SF.ask_int = old_choice, old_int
        self.assertEqual(len(added), 2)
        self.assertTrue(hasattr(dialogs, "ask_int"))
        self.assertEqual(SF.summon_flow(Win(), eng, "Boule de feu", 3), [])

    def test_compagnon_sauvage(self):
        self.assertEqual(C.FEATURE_SUMMONS["cap:compagnon_sauvage"], "Appel de familier")


class ObjetsEtServiteursTests(unittest.TestCase):
    """v66 : Animation d'objets, Serviteur miniature / invisible, Monture fantôme."""
    def test_objets_2014(self):
        o = ids(make().summon_options("Animation d'objets", 5))
        self.assertEqual(o, {"objet_anime_tp": 10, "objet_anime_p": 10, "objet_anime_m": 5, "objet_anime_g": 2, "objet_anime_tg": 1})
        self.assertEqual(ids(make().summon_options("Animation d'objets", 7))["objet_anime_g"], 3)

    def test_objets_2024(self):
        e = make(ed="2024")
        e.ch.bonus_divers["Intelligence"] = 10
        mod = e.mod("Intelligence")
        o = ids(e.summon_options("Animation d'objets (2024)", 7))
        self.assertEqual(o["objet_anime_2024_m"], mod)
        self.assertEqual(o["objet_anime_2024_g"], mod // 2)
        inst = e.summon_cast("Animation d'objets (2024)", 7, "objet_anime_2024_g", 1)[0]
        a = e.entity_sheet(inst)["actions"][0]
        self.assertEqual((a["damage_dice"], a["attack_bonus"]), ("4d6+{}".format(3 + mod), e.prof + mod))

    def test_serviteurs_et_monture(self):
        e = make()
        self.assertEqual(ids(e.summon_options("Serviteur miniature", 5)), {"serviteur_miniature": 5})
        for n in ("Serviteur invisible", "Serviteur invisible (2024)"):
            self.assertEqual(ids(e.summon_options(n, 1)), {"serviteur_invisible": 1})
        inst = e.summon_cast("Serviteur invisible", 1, "serviteur_invisible", 1)[0]
        self.assertEqual([a["damage_dice"] for a in e.entity_sheet(inst)["actions"]], ["1"])   # règle de la table : un Coup faible
        steed = e.summon_cast("Monture fantôme (2024)", 3, "monture_fantome", 1)[0]
        self.assertTrue(e.is_rideable(steed))
        self.assertIn("estompe", e.creature_damage(steed["uid"], 1))
        self.assertIsNone(e.menagerie_get(steed["uid"]))

    def test_le_sort_n_attaque_pas(self):
        """L'attaque lue dans le texte est celle de la créature : le lanceur n'en fait pas."""
        names = [n for n in DB.spells if make().summon_options(n, 9)]
        self.assertGreater(len(names), 30)
        for n in names:
            self.assertFalse(DB.find_spell(n).get("test") or DB.find_spell(n).get("degats"), n)

    def test_toucher_guerisseur_suit_le_niveau_du_sort(self):
        """v67 : 2d8 + niveau du sort, et non toujours + 5 (esprit céleste, destrier d'outre-monde)."""
        def heal(eid, lvl):
            sh = make().entity_sheet({"id": eid, "uid": "x", "niveau_sort": lvl})
            return next(a["damage_dice"] for a in sh["actions"] if "guérisseur" in a["name"])
        self.assertEqual([heal("esprit_celeste_vengeur", n) for n in (5, 7, 9)], ["2d8+5", "2d8+7", "2d8+9"])
        self.assertEqual([heal("destrier_outremonde_celeste", n) for n in (2, 5)], ["2d8+2", "2d8+5"])

    def test_resistance_partagee(self):
        """v68 : la résistance choisie dure tant que l'esprit est là."""
        e = make()
        inst = e.summon_cast("Convocation d'esprit draconique", 5, "esprit_draconique_chromatique", 1)[0]
        inst["resist"] = "feu"
        self.assertTrue(any("feu" in t.lower() for t, _s in e.defenses()["resistances"]))
        e.menagerie_remove(inst["uid"])
        self.assertFalse(e.defenses()["resistances"])


if __name__ == "__main__":
    unittest.main()
