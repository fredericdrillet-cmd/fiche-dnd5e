"""v54 — Audit des dons : textes officiels, doublons, augmentations de caractéristique lues dans le texte, effets
calculés des dons officiels qui n'en avaient pas (géants, Dragonlance, Strixhaven, dons raciaux…)."""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from core.data_loader import Database  # noqa: E402
from core.engine import Engine  # noqa: E402
from core.feat_effects import REG  # noqa: E402

DB = Database(ROOT / "data")


def sheet(feat: str, opts: dict | None = None, lvl: int = 5, race: str = "Humain", ed: int = 2014) -> Engine:
    ch = Engine.new_character(DB)
    ch.edition_mode = str(ed)
    ch.race = race
    ch.classes = [{"nom": "Guerrier", "niveau": lvl, "sous_classe": "", "pv_jets": []}]
    eng = Engine(DB, ch)
    eng.normalize()
    ch.ameliorations[eng.asi_slots()[0]["id"]] = {"mode": "don", "don": feat}
    ch.options_classe = dict(opts or {})
    eng.normalize()
    return eng


class DonneesDesDonsTests(unittest.TestCase):

    def test_textes_officiels(self):
        self.assertGreater(len(DB.feats["Alerte"]["description"]), 200)          # plus un résumé d'une ligne
        self.assertIn("•", DB.feats["Adresse du géant des pierres"]["description"])

    def test_doublons_masques(self):
        self.assertEqual(DB.feats["Résistant"]["doublon_de"], "Résilient")
        self.assertEqual(DB.feats["Agilité des courts-sur-pattes"]["doublon_de"], "Trapu mais agile")
        opts = sheet("Alerte").feat_options()
        self.assertNotIn("Résistant", opts)
        self.assertIn("Résilient", opts)
        self.assertIn("Résistant", sheet("Résistant").feat_options())          # déjà pris : reste proposé

    def test_dons_non_officiels_en_mode_libre(self):
        self.assertTrue(DB.feats["Agent secret"]["non_officiel"])
        self.assertNotIn("Agent secret", sheet("Alerte").feat_options())
        self.assertIn("Agent secret", sheet("Agent secret").feat_options())              # déjà pris : gardé
        eng = sheet("Alerte")
        eng.ch.edition_mode = "libre"
        self.assertIn("Agent secret", eng.feat_options())

    def test_augmentation_lue_dans_le_texte(self):
        for name, abs_ in (("Fureur orc", ["Force", "Constitution"]), ("Précision elfique",
                                                                         ["Dextérité", "Intelligence", "Sagesse",
                                                                          "Charisme"])):
            self.assertEqual(DB.feats[name]["carac_choix"], abs_, name)


class EffetsDesDonsTests(unittest.TestCase):

    def test_trapu_mais_agile(self):
        base = sheet("Alerte").speed()
        eng = sheet("Trapu mais agile", {"don:trapu_mais_agile:competence": ["Acrobaties"]})
        self.assertEqual(eng.speed(), base + 1.5)
        self.assertIn("Acrobaties", eng.feat_skill_grants()[0])

    def test_dons_des_geants(self):
        eng = sheet("Braises du géant du feu")
        self.assertIn(("Don : Braises du géant du feu", {"resistances": ["feu"]}), eng.feat_modifiers())
        tr = {t["key"]: t["total"] for t in eng.feat_trackers()}
        self.assertEqual(tr["don_mj_braises_du_geant_du_feu"], eng.prof)
        act = next(a for a in eng.feat_actions() if a["id"] == "don_mj_braises_du_geant_du_feu")
        self.assertIn("DD ", act["description"])
        self.assertEqual(sheet("Adresse du géant des pierres").darkvision()["portee"], 18)
        self.assertEqual(sheet("Adresse du géant des pierres", race="Nain des collines").darkvision()["portee"], 36)

    def test_deux_pouvoirs(self):
        keys = [t["key"] for t in sheet("Don des dragons chromatiques").feat_trackers()]
        self.assertEqual(keys, ["don_mj_don_des_dragons_chromatiques", "don_mj_don_des_dragons_chromatiques_2"])

    def test_strixhaven(self):
        eng = sheet("Initié de Strixhaven")
        self.assertEqual([o["label"].split(" : ")[1] for o in eng.feat_option_sets()],
                         ["collège de Strixhaven", "caractéristique d'incantation"])
        eng = sheet("Initié de Strixhaven", {"don:initie_de_strixhaven:college": ["Prismari"],
                                             "don:initie_de_strixhaven:carac": ["Charisme"],
                                             "don:initie_de_strixhaven:mineurs": ["Trait de feu", "Prestidigitation"],
                                             "don:initie_de_strixhaven:sort1": ["Orbe chromatique"]})
        sets = {o["key"]: o for o in eng.feat_option_sets()}
        self.assertEqual(set(sets["don:initie_de_strixhaven:sort1"]["options"]), {"Orbe chromatique", "Vague tonnante"})
        spells = {s["nom"]: s for s in eng.feat_spells()}
        self.assertEqual(set(spells), {"Trait de feu", "Prestidigitation", "Orbe chromatique"})
        self.assertEqual(spells["Orbe chromatique"]["carac"], "Charisme")
        self.assertTrue(spells["Orbe chromatique"]["cle"])                 # 1 lancer gratuit par repos long

    def test_robes_suivent_la_haute_sorcellerie(self):
        eng = sheet("Initié de la Haute Sorcellerie", {"don:initie_de_la_haute_sorcellerie:carac": ["Sagesse"]}, lvl=8)
        eng.ch.ameliorations[eng.asi_slots()[1]["id"]] = {"mode": "don", "don": "Adepte des Robes rouges"}
        eng.ch.options_classe["don:adepte_des_robes_rouges:sort2"] = ["Flou"]
        eng.normalize()
        flou = next(s for s in eng.feat_spells() if s["nom"] == "Flou")
        self.assertEqual(flou["carac"], "Sagesse")

    def test_magie_rituelle_selon_la_maitrise(self):
        for lvl in (1, 5, 9):
            eng = sheet("Magie rituelle", lvl=max(lvl, 4), ed=2024)
            o = next(o for o in eng.feat_option_sets() if o["key"].endswith(":rituels"))
            self.assertEqual(o["total"], eng.prof)
            self.assertTrue(all(DB.find_spell(n).get("rituel") for n in o["options"]))

    def test_sorts_raciaux(self):
        eng = sheet("Magie svirfneblin")
        spells = {s["nom"]: s for s in eng.feat_spells()}
        self.assertEqual(spells["Antidétection"]["usage"], "À volonté")
        self.assertEqual(spells["Flou"]["carac"], "Intelligence")
        eng = sheet("Favorisé des dieux", {"don:favorise_des_dieux:liste": ["Druide"]})
        o = next(o for o in eng.feat_option_sets() if o["key"].endswith(":sort1"))
        self.assertIn("Baies nourricières", o["options"])

    def test_constitution_infernale_et_prodige(self):
        eng = sheet("Constitution infernale")
        self.assertIn(("Don : Constitution infernale", {"resistances": ["froid", "poison"]}), eng.feat_modifiers())
        eng = sheet("Prodige", {"don:prodige:competence": ["Arcanes"], "don:prodige:expertise": ["Arcanes"],
                                "don:prodige:outil": ["Outils de voleur"]})
        prof, exp = eng.feat_skill_grants()
        self.assertIn("Arcanes", prof)
        self.assertIn("Arcanes", exp)
        self.assertIn("Outils de voleur", eng.feat_tools())

    def test_registre_coherent(self):
        names = {n for n in DB.feats} | {n for n in DB.view_2024().feats}
        from core.feat_effects import feat_base
        bases = {feat_base(n) for n in names}
        for (base, _ed), spec in REG.items():
            self.assertIn(base, bases, base)
            for c in spec.get("choix", []):
                if c.get("kind") == "sort":
                    self.assertIn("niveau", c)
            for row in (spec.get("table") or {}).get("options", {}).values():
                for spells in row.values():
                    for s in spells:
                        self.assertTrue(DB.find_spell(s), s)


if __name__ == "__main__":
    unittest.main()
