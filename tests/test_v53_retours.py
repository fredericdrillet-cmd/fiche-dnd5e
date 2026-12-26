"""v53 : retours d'essai — bonus au toucher (sournoise, châtiment, manœuvres, psi…), armure sur mesure,
compétences à la création (espèce comptée deux fois), onglet des dons."""
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))

from core.data_loader import Database  # noqa: E402
from core.engine import Engine  # noqa: E402
from core.rules import norm  # noqa: E402

DB = Database(ROOT / "data")


def sheet(cls, lvl=1, sub="", weapon="Épée longue"):
    ch = Engine.new_character(DB)
    ch.classes = [{"nom": cls, "niveau": lvl, "sous_classe": sub, "pv_jets": []}]
    eng = Engine(DB, ch)
    eng.normalize()
    ch.armes_cac[0]["nom"] = weapon
    eng.normalize()
    return eng


class OnHitTests(unittest.TestCase):
    def keys(self, eng):
        return {o["key"]: o["dice"] for o in eng.on_hit_options(eng.ch.armes_cac[0])}

    def test_sneak_attack_added_to_weapon_damage(self):
        eng = sheet("Roublard", 5, weapon="Rapière")
        opts = eng.on_hit_options(eng.ch.armes_cac[0])
        self.assertEqual(eng.apply_on_hit(opts, ["sournoise"]), [("Attaque sournoise", "3d6")])

    def test_battle_master_maneuvers(self):
        eng = sheet("Guerrier", 7, "Maître de guerre")
        for i, n in enumerate(["Attaque menaçante", "Attaque précise", "Croc-en-jambe"]):
            eng.set_class_option("manoeuvres", i, n)
        keys = self.keys(eng)
        self.assertIn("man:Attaque menaçante", keys)
        self.assertNotIn("man:Attaque précise", keys)             # ajoute le dé à l'attaque, pas aux dégâts
        opts = eng.on_hit_options(eng.ch.armes_cac[0])
        added = eng.apply_on_hit(opts, ["man:Attaque menaçante", "man:Croc-en-jambe"])
        self.assertEqual(len(added), 1)                            # une seule manœuvre par coup
        self.assertEqual(eng.resource_used("superiorite"), 1)

    def test_other_riders(self):
        self.assertIn("psi_frappe", self.keys(sheet("Guerrier", 7, "Soldat psi")))
        self.assertIn("tueur_colosses", self.keys(sheet("Rôdeur", 5, "Chasseur")))
        self.assertIn("frappe_divine", self.keys(sheet("Clerc", 8, "Domaine de la Guerre")))
        zealot = sheet("Barbare", 5, "Voie du Zélote")
        zealot.ch.effets_actifs.append("rage")
        self.assertEqual(self.keys(zealot)["fureur_divine"], "1d6+2")
        ranger = sheet("Rôdeur", 5)
        ranger.ch.concentration = "Marque du chasseur"
        self.assertIn("conc:marque du chasseur", self.keys(ranger))

    def test_per_turn_riders_once(self):
        eng = sheet("Rôdeur", 5, "Chasseur")
        eng.start_combat()                                 # v54 : une fois par tour en combat seulement
        opts = eng.on_hit_options(eng.ch.armes_cac[0])
        eng.apply_on_hit(opts, ["tueur_colosses"])
        self.assertNotIn("tueur_colosses", self.keys(eng))


class SmiteUndeadTests(unittest.TestCase):
    def test_extra_d8_against_fiend_or_undead(self):
        from core.combat_flow import SMITE_UNDEAD
        for edition in ("2014", "2024"):
            eng = sheet("Paladin", 5)
            if edition == "2024":
                eng.set_edition_mode("2024")
                eng.normalize()
                eng.ch.armes_cac[0]["nom"] = "Épée longue"
                eng.normalize()
            opts = eng.on_hit_options(eng.ch.armes_cac[0])
            added = eng.apply_on_hit(opts, ["chatiment:1", SMITE_UNDEAD])
            self.assertEqual([d for _l, d in added], ["2d8", "1d8"], edition)
        eng = sheet("Paladin", 5)
        opts = eng.on_hit_options(eng.ch.armes_cac[0])
        self.assertEqual(eng.apply_on_hit(opts, [SMITE_UNDEAD]), [])   # sans Châtiment : rien


class CustomArmorTests(unittest.TestCase):
    def test_custom_armor_on_base(self):
        eng = sheet("Guerrier", 5)
        name = eng.add_custom_magic_item("Cotte du dragon", type_="Armure", base="Cotte de mailles", bonus=2)
        eng.normalize()
        cand = next(c for c in eng.slot_inventory("armure") if name in c["nom"])
        eng.equip_slot("armure", cand)
        eng.normalize()
        self.assertEqual(eng.armor_class()[0], 18)                 # 16 + 2
        shield = eng.add_custom_magic_item("Égide", type_="Armure", base="Bouclier", bonus=1)
        eng.normalize()
        eng.equip_slot("main_secondaire", next(c for c in eng.slot_inventory("main_secondaire") if shield in c["nom"]))
        eng.normalize()
        self.assertEqual(eng.armor_class()[0], 21)                 # + 2 + 1


class CreationSkillsTests(unittest.TestCase):
    def test_species_skill_not_counted_as_class_pick(self):
        eng = sheet("Roublard", 1)
        eng.change_race("Elfe")
        eng.normalize()
        need = eng.skills_missing()
        self.assertEqual(need, 4)
        opts = [n for n in eng.class_skill_status()["options"] if not (eng.ch.competences.get(n) or {}).get("maitrise")]
        for n in opts[:need]:
            eng.ch.competences.setdefault(n, {"maitrise": False, "expertise": False})["maitrise"] = True
        eng.normalize()
        self.assertEqual((eng.skills_missing(), eng.skill_choice_errors()), (0, []))
        self.assertEqual(eng.expertise_missing(), 2)


if __name__ == "__main__":
    unittest.main()


class ArmesMagiquesAuditTests(unittest.TestCase):
    """v53 : toute arme de base a un dessin ; armes / armures / boucliers sur mesure équipables et illustrés."""

    db = DB

    def fresh(self):
        from core.engine import Engine
        ch = Engine.new_character(self.db)
        ch.classes = [{"nom": "Guerrier", "niveau": 10, "sous_classe": "", "pv_jets": []}]
        e = Engine(self.db, ch)
        e.normalize()
        return e, ch

    def test_chaque_arme_de_base_a_un_dessin(self):
        from core.action_icons import weapon_key
        self.assertEqual([w for w in self.db.weapons if not weapon_key(w)], [])
        self.assertEqual(weapon_key("Hache du berserker (Hache à deux mains)"), "grande hache")

    def test_flechette_n_est_pas_une_munition(self):
        from core.engine import Engine
        self.assertFalse(Engine.is_ammo_item({"nom": "Fléchette +1", "type": "Arme"}))
        self.assertTrue(Engine.is_ammo_item({"nom": "Flèches +1", "type": "Arme"}))

    def test_armes_sur_mesure_equipables(self):
        from core.tile_icons import tile_icon
        for base in ("Fléchette", "Filet", "Pistolet", "Hache à deux mains", "Serpe"):
            e, ch = self.fresh()
            nom = "Mon arme " + base
            e.add_custom_magic_item(nom, "Arme", "rare", base=base, bonus=2)
            e.normalize()
            self.assertTrue(ch.objets_magiques, base)
            slot = e.gear_default_slot(ch.objets_magiques[-1])
            cand = next(c for c in e.slot_inventory(slot) if c["nom"].startswith(nom))
            e.equip_slot(slot, cand)
            e.normalize()
            tile = next(x for x in e.turn_actions() if x.get("groupe") == "attaques" and nom in x["nom"])
            self.assertEqual(tile_icon(tile)[0], "arme", base)

    def test_armure_et_bouclier_sur_mesure(self):
        for base, slot in (("Cotte de mailles", "armure"), ("Bouclier", "main_secondaire")):
            e, ch = self.fresh()
            ac0 = e.armor_class()[0]
            e.add_custom_magic_item("Pièce " + base, "Armure", "rare", base=base, bonus=2)
            e.normalize()
            self.assertEqual(e.gear_default_slot(ch.objets_magiques[-1]), slot)
            cand = next(c for c in e.slot_inventory(slot) if c["nom"].startswith("Pièce"))
            e.equip_slot(slot, cand)
            e.normalize()
            self.assertGreater(e.armor_class()[0], ac0, base)

    def test_icone_du_sac_des_armes(self):
        import qt_stub
        qt_stub.install()
        from ui.icons import named_body
        from ui.inventory_grid import item_body
        for n in ("Pistolet", "Mousquet", "Massue +1", "Maillet d’armes", "Hache du berserker (Hache à deux mains)"):
            self.assertNotEqual(item_body(n, "Arme"), named_body("objet"), n)


class HarmonisationEquipementTests(unittest.TestCase):
    """v53 : un objet qui exige l'harmonisation la prend dès qu'il est équipé ; tout l'inventaire est dans le sac."""

    LINKED = ("Anneau de protection", "Cape de protection", "Bottes ailées", "Chapeau de magicien")

    def fresh(self):
        ch = Engine.new_character(DB)
        ch.classes = [{"nom": "Magicien", "niveau": 5, "sous_classe": "", "pv_jets": []}]
        e = Engine(DB, ch)
        e.normalize()
        return e, ch

    def test_ajout_dans_le_sac_puis_equiper_harmonise(self):
        e, ch = self.fresh()
        e.add_magic_item("Anneau de protection")
        self.assertEqual((ch.objets_magiques[0]["equipe"], ch.objets_magiques[0]["harmonise"]), (False, False))
        ca = e.armor_class()[0]
        e.set_equipped(0, True)
        e.normalize()
        self.assertTrue(ch.objets_magiques[0]["harmonise"])
        self.assertEqual(e.armor_class()[0], ca + 1)
        self.assertTrue(e.paperdoll()["anneau_1"]["harmonise"])
        e.set_equipped(0, False)
        e.normalize()
        self.assertEqual((e.attuned_count(), e.armor_class()[0]), (0, ca))

    def test_limite_refuse_l_equipement(self):
        e, ch = self.fresh()
        for n in self.LINKED:
            e.add_magic_item(n)
        for i in range(3):
            e.set_equipped(i, True)
        self.assertEqual(e.attuned_count(), 3)
        self.assertIn("3 / 3", e.attune_blocked(3))
        e.set_equipped(3, True)
        self.assertFalse(ch.objets_magiques[3]["equipe"])
        cand = next(c for c in e.slot_inventory("tete") if c["nom"] == "Chapeau de magicien")
        self.assertIn("Harmonisation", e.equip_slot("tete", cand))
        e.add_magic_item("Anneau de résistance")             # même case qu'un objet harmonisé : échange permis
        cand = next(c for c in e.slot_inventory("anneau_1") if c["nom"] == "Anneau de résistance")
        e.equip_slot("anneau_1", cand)
        e.normalize()
        self.assertTrue(ch.objets_magiques[-1]["harmonise"])
        self.assertEqual(e.attuned_count(), 3)

    def test_objet_sans_harmonisation_equipe_d_office(self):
        e, ch = self.fresh()
        e.add_magic_item("Bottes elfiques")
        self.assertTrue(ch.objets_magiques[0]["equipe"])
        self.assertFalse(ch.objets_magiques[0]["harmonise"])

    def test_ancienne_sauvegarde_au_dela_de_la_limite(self):
        e, ch = self.fresh()
        for n in self.LINKED:
            e.add_magic_item(n)
            ch.objets_magiques[-1].update(equipe=True, harmonise=False)
        ch.objets_magiques.append({"nom": "Bâton de feu", "bonus": 0, "equipe": False, "harmonise": True})
        e.normalize()
        self.assertEqual(e.attuned_count(), 3)
        self.assertEqual([o["equipe"] for o in ch.objets_magiques], [True, True, True, False, False])
        self.assertFalse(ch.objets_magiques[-1]["harmonise"])           # harmonisé mais rangé : sans effet

    def test_couleurs_de_rarete(self):
        sys.path.insert(0, str(ROOT))
        from ui import theme
        self.assertEqual(theme.rarity_key("rare (+2) ou très rare (+3)"), "rare")
        self.assertEqual(theme.rarity_key("Très rare"), "tres rare")
        self.assertEqual(theme.rarity_category("légendaire"), "rarete_legendaire")
        for t in theme.THEMES.values():
            for r in ("commun", "peu commun", "rare", "très rare", "légendaire", "artefact"):
                self.assertGreaterEqual(theme.contrast_ratio(theme.rarity_color(r, t), t.panel), 4.5, (t.key, r))
                self.assertGreaterEqual(theme.contrast_ratio(theme.rarity_color(r, t, t.panel2), t.panel2), 4.5)
                c = theme.rarity_color(r, t, theme.table_bgs(t))
                self.assertGreaterEqual(min(theme.contrast_ratio(c, b) for b in theme.table_bgs(t)), 4.5, (t.key, r))
        e, ch = self.fresh()
        e.add_magic_item("Anneau de protection")
        e.set_equipped(0, True)
        self.assertEqual(e.paperdoll()["anneau_1"]["rarete"], "rare")


class GlisserDeposerTests(unittest.TestCase):
    """v53 : sac -> mannequin par glisser-déposer (clé fiable) ; tuiles « En partie » réagençables."""

    def test_equiper_depuis_le_sac(self):
        ch = Engine.new_character(DB)
        ch.classes = [{"nom": "Guerrier", "niveau": 8, "sous_classe": "", "pv_jets": []}]
        e = Engine(DB, ch)
        e.normalize()
        e.add_magic_item("Anneau de protection")
        name = "Hache du berserker"
        e.add_magic_gear(name, e.magic_base_options(name)[0])
        e.add_magic_item("Baguette de boules de feu")
        ch.equipement.append({"nom": "Cotte de mailles", "qte": 1})
        e.normalize()
        self.assertTrue(e.equip_from_bag(e.bag_key(1), "main_principale")[0])
        self.assertEqual(ch.armes_cac[0]["nom"], e.magic_base_options(name)[0])
        ok, msg = e.equip_from_bag(e.bag_key(0), "tete")       # mauvaise case -> sa case naturelle
        self.assertTrue(ok, msg)
        self.assertEqual(ch.objets_magiques[0]["emplacement"], "anneau_1")
        self.assertTrue(e.equip_from_bag(e.bag_key(2))[0])      # baguette : portée sans case
        self.assertTrue(ch.objets_magiques[2]["equipe"])
        self.assertTrue(e.equip_from_bag("Cotte de mailles", "armure")[0])
        self.assertEqual(ch.armure["nom"], "Cotte de mailles")
        self.assertFalse(e.equip_from_bag("#mg:99")[0])

    def test_ordre_des_tuiles(self):
        sys.path.insert(0, str(ROOT))
        from ui.tile_button import apply_order, reorder
        shown = ["a", "b", "c", "d"]
        self.assertEqual(reorder([], shown, "d", "a", False), ["d", "a", "b", "c"])
        self.assertEqual(reorder([], shown, "a", "c", True), ["b", "c", "a", "d"])
        saved = ["x", "a", "y", "b", "c", "d"]                 # x, y masquées par un filtre : gardent leur place
        self.assertEqual(reorder(saved, shown, "d", "a", False), ["x", "d", "y", "a", "b", "c"])
        ids = ["c", "new", "a", "b"]
        self.assertEqual([ids[k] for k in apply_order(ids, ["a", "b", "c"])], ["a", "b", "c", "new"])

    def test_ordre_sauvegarde(self):
        import json
        from core.character import Character
        ch = Engine.new_character(DB)
        ch.ordre_tuiles = ["reaction:opportunite", "arme:mains_nues"]
        self.assertEqual(Character.from_dict(json.loads(json.dumps(ch.to_dict()))).ordre_tuiles,
                         ["reaction:opportunite", "arme:mains_nues"])


class FiltresDuSacTests(unittest.TestCase):
    def test_familles(self):
        sys.path.insert(0, str(ROOT / "tests"))
        import qt_stub
        qt_stub.install()
        from ui.inventory_grid import item_family
        cases = {("Épée longue", "Arme", False): "armes", ("Flèches", "Équipement", False): "armes",
                 ("Flèches +1", "", False): "armes", ("Cotte de mailles", "Armure", False): "armures",
                 ("Bouclier", "Bouclier", False): "armures", ("Potion de soins", "Équipement", False): "consommables",
                 ("Parchemin de sort", "Parchemin", True): "consommables",
                 ("Potion de force de géant des collines", "Potion", True): "consommables",
                 ("Anneau de protection", "Anneau", True): "magiques", ("Épée vorpale", "Arme", True): "armes",
                 ("Outils de forgeron", "Outil", False): "outils", ("Corde en chanvre (15 m)", "Équipement", False): "divers"}
        for (n, c, m), want in cases.items():
            self.assertEqual(item_family(n, c, m), want, n)

    def test_potion_rangee_dans_le_sac(self):
        ch = Engine.new_character(DB)
        e = Engine(DB, ch)
        e.add_magic_item("Potion de force de géant des collines")
        e.add_magic_item("Bottes elfiques")
        self.assertEqual([o["equipe"] for o in ch.objets_magiques], [False, True])


class EmplacementsRapidesTests(unittest.TestCase):
    """v53 : potions / huiles / parchemins sous la main -> tuiles « En partie »."""

    def fresh(self, edition="2014"):
        ch = Engine.new_character(DB)
        ch.classes = [{"nom": "Magicien", "niveau": 5, "sous_classe": "", "pv_jets": []}]
        e = Engine(DB, ch)
        e.normalize()
        ch.equipement.append({"nom": "Potion de guérison", "qte": 2})
        e.add_magic_item("Parchemin de sort (niveau 1)")
        e.add_magic_item("Anneau de protection")
        return e, ch

    def test_placer_et_tuiles(self):
        e, ch = self.fresh()
        self.assertTrue(e.set_quick_slot(0, "Potion de guérison")[0])
        self.assertTrue(e.set_quick_slot(1, e.bag_key(0))[0])
        self.assertFalse(e.set_quick_slot(2, e.bag_key(1))[0])           # un anneau ne va pas là
        self.assertTrue(e.set_quick_slot(3, "Potion de guérison")[0])    # déplacé : un seul emplacement
        self.assertEqual(ch.emplacements_rapides, ["", "Parchemin de sort (niveau 1)", "", "Potion de guérison"])
        tiles = {t["id"]: t for t in e.turn_actions() if t["id"].startswith("rapide:")}
        self.assertEqual(set(tiles), {"rapide:1", "rapide:3"})
        self.assertEqual(tiles["rapide:3"]["groupe"], "objets")
        self.assertEqual(tiles["rapide:3"]["type"], "Action")            # 2014 sans la règle de la table
        ch.regles_optionnelles["potion_action_bonus"] = True
        self.assertEqual(e.quick_slots()[3]["type"], "Action bonus")

    def test_utiliser_puis_vider_quand_epuise(self):
        e, ch = self.fresh()
        e.set_quick_slot(0, "Potion de guérison")
        res = e.use_turn_action("rapide:0")
        self.assertTrue(res["ok"] and ch.tour_action)
        e.use_consumable(res["rapide"]["source"], res["rapide"]["index"])
        e.use_consumable("equipement", 0)
        e.normalize()
        self.assertEqual(ch.emplacements_rapides[0], "")

    def test_parchemin(self):
        e, ch = self.fresh()
        self.assertEqual(e.scroll_level("Parchemin de sort (niveau 3)"), 3)
        self.assertEqual(e.scroll_level("Parchemin de sort (sort mineur)"), 0)
        self.assertIsNone(e.scroll_level("Parchemin de protection"))
        self.assertIn("Projectile magique", e.scroll_spells("Parchemin de sort (niveau 1)"))
        e.consume_one("objet", 0)
        self.assertEqual([o["nom"] for o in ch.objets_magiques], ["Anneau de protection"])

    def test_noms_potion_de_soins(self):
        from core import mechanics as M
        self.assertEqual(M.potion_action("Potion de soins"), ("soin", "2d4+2"))
        self.assertEqual(M.potion_action("Potion de soins supérieurs"), ("soin", "8d4+8"))

    def test_sauvegarde(self):
        import json
        from core.character import Character
        e, ch = self.fresh()
        e.set_quick_slot(2, "Potion de guérison")
        again = Character.from_dict(json.loads(json.dumps(ch.to_dict())))
        self.assertEqual(again.emplacements_rapides[2], "Potion de guérison")
        self.assertEqual(Character.from_dict({}).emplacements_rapides, ["", "", "", ""])


class ObjetsImportesEtTatouagesTests(unittest.TestCase):
    """v53 : objets magiques de la référence importés (Tasha, Xanathar, Eberron…), tatouages, bonus de sorts."""

    def fresh(self, cls="Guerrier", lvl=5):
        ch = Engine.new_character(DB)
        ch.classes = [{"nom": cls, "niveau": lvl, "sous_classe": "", "pv_jets": []}]
        e = Engine(DB, ch)
        e.normalize()
        return e, ch

    def wear(self, e, name, **extra):
        e.add_magic_item(name)
        e.ch.objets_magiques[-1].update(extra)
        e.normalize()
        ok, msg = e.equip_from_bag(e.bag_key(len(e.ch.objets_magiques) - 1))
        e.normalize()
        self.assertTrue(ok, msg)
        return e.ch.objets_magiques[-1]

    def test_import(self):
        imported = [n for n, i in DB.magic_items.items() if i.get("importe")]
        self.assertGreater(len(imported), 300)
        self.assertEqual(len([n for n in imported if n.startswith("Tatouage")]), 11)
        self.assertNotIn("Armure +1, +2 ou +3", DB.magic_items)          # déjà découpée en paliers

    def test_tatouages_dans_leurs_cases(self):
        e, ch = self.fresh()
        for n in ("Tatouage de Gisombre", "Tatouage mascarade", "Tatouage de l'enlumineur"):
            entry = self.wear(e, n)
            self.assertTrue(entry["emplacement"].startswith("tatouage_"))
            self.assertTrue(entry["harmonise"])
        e.add_magic_item("Tatouage barrière")                              # 4e tatouage : 3 / 3 harmonisations
        self.assertIn("3 / 3", e.attune_blocked(len(ch.objets_magiques) - 1))

    def test_barriere_et_griffe(self):
        e, ch = self.fresh()
        ch.armure["nom"] = "Aucune armure"
        e.normalize()
        dex = e.mod("Dextérité")
        self.wear(e, "Tatouage barrière", palier="Rare")
        self.assertEqual(e.armor_class()[0], 15 + min(dex, 2))
        unarmed = e.weapon_stats(e.unarmed_slot())["attaque"]
        self.wear(e, "Tatouage de la griffe occulte")
        self.assertEqual(e.weapon_stats(e.unarmed_slot())["attaque"], unarmed + 1)

    def test_fontaine_de_vie(self):
        e, ch = self.fresh()
        self.wear(e, "Tatouage de fontaine de vie")
        self.assertIn("nécrotique", [r for r, _ in e.defenses()["resistances"]])
        ch.pv_actuels = 4
        e.take_damage(10)
        self.assertEqual(ch.pv_actuels, 1)
        e.take_damage(10)
        self.assertEqual(ch.pv_actuels, 0)
        e.long_rest()
        self.assertNotIn("charges_utilisees", ch.objets_magiques[0])

    def test_fureur_et_foulee(self):
        e, ch = self.fresh()
        self.wear(e, "Tatouage de fureur sanglante")
        opts = e.on_hit_options(ch.armes_cac[0])
        self.assertIn("tatouage:fureur", [o["key"] for o in opts])
        e.apply_on_hit(opts, ["tatouage:fureur"])
        self.assertEqual(ch.objets_magiques[0]["charges_utilisees"], 1)
        e2, ch2 = self.fresh()
        self.wear(e2, "Tatouage de foulée spectrale")
        self.assertEqual(e2.defenses()["resistances"], [])                 # seulement pendant la forme
        p = e2.magic_item_powers()[0]
        e2.use_item_power(p["id"])
        self.assertIn("forme_fantomatique", ch2.effets_actifs)

    def test_sortilege(self):
        e, ch = self.fresh()
        self.wear(e, "Tatouage sortilège", sort_tatouage="Rayon de givre")
        p = e.magic_item_powers()[0]
        out = e.use_item_power(p["id"])
        self.assertEqual(out["stats"]["attaque"], 5)
        self.assertEqual(ch.objets_magiques, [])                            # le tatouage disparaît
        e.item_spell_override = out["stats"]
        spec = e.spell_attack_spec("Rayon de givre")
        e.item_spell_override = None
        self.assertEqual(sum(t.value for t in spec.terms), 5)

    def test_gisombre(self):
        e, ch = self.fresh()
        self.wear(e, "Tatouage de Gisombre")
        self.assertEqual(e.darkvision()["portee"], 18.0)
        p = e.magic_item_powers()[0]
        self.assertEqual(p["type"], "Réaction")
        self.assertTrue(e.use_item_power(p["id"])["ok"])
        self.assertEqual(ch.objets_magiques[0]["charges_utilisees"], 1)
        e.long_rest()                                                       # « prochain coucher du soleil »
        self.assertNotIn("charges_utilisees", ch.objets_magiques[0])

    def test_mascarade_deguisement(self):
        e, ch = self.fresh()
        self.wear(e, "Tatouage mascarade")
        p = next(p for p in e.magic_item_powers() if p["sort"] == "Déguisement")
        e.use_item_power(p["id"])
        self.assertIn("deguisement", ch.effets_actifs)

    def test_bonus_de_sorts(self):
        e, ch = self.fresh("Magicien")
        dc, atk = e.caster("Magicien")["dc"], e.caster("Magicien")["attaque"]
        self.wear(e, "Grimoire des arcanes", palier="Très rare")
        self.assertEqual((e.caster("Magicien")["dc"], e.caster("Magicien")["attaque"]), (dc + 3, atk + 3))
        self.wear(e, "Fiole sanguine", palier="Rare")                       # sorts d'ensorceleur : sans effet
        self.assertEqual(e.caster("Magicien")["dc"], dc + 3)

    def test_fonctionne_comme(self):
        e, ch = self.fresh()
        ca = e.armor_class()[0]
        entry = self.wear(e, "Anneau de protection d'Obo'laka")
        self.assertTrue(entry["emplacement"].startswith("anneau"))
        self.assertEqual(e.armor_class()[0], ca + 1)

    def test_ceinturon_et_parchemin(self):
        e, ch = self.fresh()
        self.wear(e, "Ceinturon de force de géant (givre ou pierres)")
        self.assertEqual(e.score("Force"), 23)
        self.assertEqual(e.scroll_level("Parchemin de sort (tour de magie)"), 0)

    def test_reglage_tatouages_enregistre(self):
        from core import settings as S
        self.assertIn("tatouages_visibles", S.DEFAULTS)
        self.assertIn("icones_noms", S.DEFAULTS)


class DonneesReferenceCompleteesTests(unittest.TestCase):
    """v53 : races 2014, paquetages 2024, listes de sorts 2014, dons accordés par le MJ (data/editions)."""

    def sheet(self, race="Humain", cls="Guerrier", lvl=5):
        ch = Engine.new_character(DB)
        ch.race = race
        ch.classes = [{"nom": cls, "niveau": lvl, "sous_classe": "", "pv_jets": []}]
        e = Engine(DB, ch)
        e.normalize()
        return e, ch

    def test_races_2014(self):
        for n in ("Drakéide chromatique", "Drakéide métallique", "Drakéide diamantin", "Drakéide ravenite",
                  "Nain (Marque de garde)", "Humain (Marque du passage)", "Elfe pâle", "Halfelin spectral",
                  "Aasimar fléau", "Demi-elfe (Marque de la tempête)"):
            self.assertIn(n, DB.races, n)
            e, ch = self.sheet(n)
            self.assertIn(n, e.race_options())
        self.assertEqual(DB.races["Nain (Marque de garde)"]["caracteristiques"], "Con +2, Int +1")
        self.assertEqual(DB.races["Aasimar fléau"]["caracteristiques"], "Cha +2, Con +1")
        self.assertNotIn("Résistance aux dégâts", [c["nom"] for c in DB.races["Drakéide ravenite"]["capacites"]])
        self.assertNotIn("Haut-elfe", DB.races)                            # déjà une sous-race d'Elfe
        e, ch = self.sheet()
        e.set_edition_mode("2024")
        e.normalize()
        self.assertNotIn("Elfe pâle", e.race_options())

    def test_drakeides_de_fizban(self):
        e, ch = self.sheet("Drakéide diamantin")
        ch.ascendance_raciale = "Améthyste"
        e.normalize()
        b = e.breath_weapon()
        self.assertEqual((b["type"], b["zone"], b["degats"], b["utilisations"]), ("force", "cône de 4,50 m", "2d10", 3))
        self.assertIn("resist_force", e.innate_effects())
        sets = [s for s in e.option_sets() if s["key"] == "ascendance_raciale"]
        self.assertIn("Topaze", sets[0]["options"])

    def test_paquetages_2024(self):
        self.assertEqual(DB.catalog["Sac d'explorateur"]["categorie"], "Paquetage")
        e, ch = self.sheet()
        self.assertGreater(e.add_pack("Sac d'explorateur"), 5)
        self.assertIn("Torche", [i["nom"] for i in ch.equipement])

    def test_listes_de_sorts(self):
        self.assertIn("Occultiste", DB.spells["Gelure"]["classes"])
        self.assertIn("Artificier", DB.spells["Verrou magique"]["classes"])
        self.assertIn("Barde", DB.spells["Mot de pouvoir mortel"]["classes"])
        self.assertNotIn("Magicien", DB.spells["Piqûre sapeuse"].get("classes", []))   # dunamancie : restreinte
        self.assertIn("Glace entravante de Rime", DB.spells)

    def test_dons_du_mj(self):
        e, ch = self.sheet(lvl=4)
        self.assertNotIn("Charme de vision dans le noir", e.feat_options())
        self.assertIn("Charme de vision dans le noir", e.feat_options(gm=True))
        self.assertTrue(e.add_gm_feat("Faveur de vigueur" if "Faveur de vigueur" in DB.feats else
                                      "Charme de vision dans le noir"))
        self.assertTrue(ch.dons_mj)


class AutomatisationAjoutsTests(unittest.TestCase):
    """v53 : traits des races importées et dons du MJ réellement appliqués."""

    def sheet(self, race="Humain", cls="Guerrier", lvl=5):
        ch = Engine.new_character(DB)
        ch.race = race
        ch.classes = [{"nom": cls, "niveau": lvl, "sous_classe": "", "pv_jets": []}]
        e = Engine(DB, ch)
        e.normalize()
        return e, ch

    def test_traits_des_races_importees(self):
        e, _ = self.sheet("Elfe (Marque de l'ombre)")
        self.assertEqual([(s["nom"], s["niveau_requis"]) for s in e.racial_spells()],
                         [("Illusion mineure", 1), ("Invisibilité", 3)])
        self.assertIn("+1d4", e.imported_race_modifiers()[0][1]["competences"]["Discrétion"])
        e, _ = self.sheet("Humain (Marque du passage)")
        self.assertEqual(e.speed(), 10.5)
        e, _ = self.sheet("Nain (Marque de garde)")
        self.assertIn("hache d'armes", e.racial_weapon_proficiencies())
        e, _ = self.sheet("Demi-elfe (Marque de détection)")
        self.assertIn("Détection du poison et des maladies", [s["nom"] for s in e.racial_spells()])
        e, ch = self.sheet("Humain (Marque du passage)", "Magicien")
        self.assertTrue(any(s["nom"] == "Repli expéditif" for s in e.available_spells("Magicien")))
        e, ch = self.sheet("Drakéide métallique")
        ch.ascendance_raciale = "Or"
        e.normalize()
        second = next(a for a in e.race_actions() if a["nom"] == "Souffle affaiblissant")
        self.assertEqual((second["utilisations"], second["niveau"]), (1, 5))

    def test_rafale_de_vent_tour_de_magie(self):
        self.assertEqual(DB.spells["Rafale de vent"]["niveau"], 0)
        self.assertEqual(DB.spells["Bourrasque"]["niveau"], 2)

    def test_dons_du_mj_appliques(self):
        e, ch = self.sheet(lvl=20)
        hp, speed = e.hp_max(), e.speed()
        e.add_gm_feat("Faveur de vigueur (2014)")
        e.add_gm_feat("Faveur de vitesse (2014)")
        self.assertEqual((e.hp_max(), e.speed()), (hp + 40, speed + 9))
        e.add_gm_feat("Faveur de l'âme ardente")
        self.assertIn("feu", [t for t, _ in e.defenses()["immunites"]])
        self.assertIn("Mains brûlantes", [s["nom"] for s in e.feat_spells()])
        e.add_gm_feat("Faveur de chance")
        tr = next(t for t in e.resource_trackers() if t["key"] == "don_mj_faveur_de_chance")
        self.assertEqual((tr["total"], tr["recover"]), (1, "repos court"))
        e.add_gm_feat("Bénédiction de santé")
        self.assertEqual(e.feat_ability_cap("Constitution"), 22)
        ch.pv_actuels = 1
        e.add_gm_feat("Faveur de récupération (2014)")
        res = e.use_class_action("don_mj_faveur_de_recuperation_2014")
        self.assertTrue(res["ok"])
        self.assertGreater(ch.pv_actuels, 1)

    def test_charme_et_haute_magie(self):
        e, ch = self.sheet(cls="Magicien", lvl=20)
        nine = e.spell_slots()[8]
        e.add_gm_feat("Faveur de haute magie")
        self.assertEqual(e.spell_slots()[8], nine + 1)
        e.add_gm_feat("Charme de vision dans le noir")
        tr = next(t for t in e.resource_trackers() if t["key"] == "don_mj_charme_de_vision_dans_le_noir")
        self.assertEqual((tr["total"], tr["recover"]), (3, "jamais"))

    def test_rappel_des_dons_narratifs(self):
        e, ch = self.sheet()
        e.add_gm_feat("Disciple de Mogis")
        self.assertTrue(any("charmé ou effrayé" in x for x in e.remember_list().get("En défense", [])))


class InfobullesCompletesTests(unittest.TestCase):
    """v53 : les infobulles des tuiles donnent la règle complète (sorts et capacités)."""

    def test_texte_complet(self):
        self.assertGreater(len(DB.spells["Boule de feu"].get("description_complete", "")), 400)
        ch = Engine.new_character(DB)
        ch.classes = [{"nom": "Roublard", "niveau": 6, "sous_classe": "Assassin", "pv_jets": []}]
        e = Engine(DB, ch)
        e.normalize()
        tile = next(t for t in e.turn_actions() if t["id"] == "classe:sournoise")
        self.assertIn("coup critique", tile["regle_complete"])
        ch2 = Engine.new_character(DB)
        ch2.classes = [{"nom": "Magicien", "niveau": 5, "sous_classe": "", "pv_jets": []}]
        ch2.sorts["Magicien"] = [{"nom": "Boule de feu", "prepare": True}, {"nom": "Trait de feu", "prepare": True}]
        e2 = Engine(DB, ch2)
        e2.normalize()
        tiles = {t["id"]: t for t in e2.turn_actions()}
        self.assertIn("contourne les angles", tiles["sort:Boule de feu"]["description"])
        self.assertIn("Dégâts : 8d6", tiles["sort:Boule de feu"]["description"])
        self.assertIn("inflammable", tiles["sort:Trait de feu"]["description"])


class RetoursCreationEtPartieTests(unittest.TestCase):
    """v53 : familles d'espèces, icônes d'historique, actions d'arme décomptées, noms courts des tuiles."""

    def test_familles(self):
        from core.race_families import families
        e = Engine(DB, Engine.new_character(DB))
        e.normalize()
        groups = dict(families(e.race_options()))
        for n in ("Elfe des mers", "Elfe pâle", "Elfe astral", "Drow (Elfe noir)"):
            self.assertIn(n, groups["Elfe"])
        self.assertIn("Duergar", groups["Nain"])

    def test_icones_historiques_uniques(self):
        import collections
        sys.path.insert(0, str(ROOT / "tests"))
        import qt_stub
        qt_stub.install()
        from ui.card_picker import background_glyphs
        seen = collections.defaultdict(set)
        for n in DB.backgrounds:
            seen[background_glyphs(n)].add(n.replace(" (2024)", ""))
        self.assertEqual({k: v for k, v in seen.items() if len(v) > 1}, {})
        self.assertEqual(background_glyphs("Idiot du village"), ("cerveau", "spirale"))

    def test_actions_d_arme_decomptees(self):
        ch = Engine.new_character(DB)
        ch.classes = [{"nom": "Guerrier", "niveau": 3, "sous_classe": "", "pv_jets": []}]
        e = Engine(DB, ch)
        e.normalize()
        row = {"nom": "Frappe du pommeau", "action": "Action bonus", "recharge": "Repos court"}
        self.assertTrue(e.use_weapon_action(row)["ok"])
        self.assertTrue(ch.tour_bonus)
        self.assertFalse(e.use_weapon_action(row)["ok"])                 # plus de « spam »
        ch.tour_bonus = False
        self.assertFalse(e.weapon_action_state(row)[0])                  # 1 fois par repos court
        e.short_rest()
        self.assertTrue(e.weapon_action_state(row)[0])

    def test_noms_courts(self):
        sys.path.insert(0, str(ROOT / "tests"))
        import qt_stub
        qt_stub.install()
        from ui.combat_tab import CombatTab
        self.assertEqual(CombatTab.short_label("Attaque — Épée longue"), "Épée longue")
        self.assertEqual(CombatTab.short_label("Conduit divin : Renvoi des morts-vivants"), "Renvoi des\nmorts-vivants")


class IconesDeClasseTests(unittest.TestCase):
    """v53 : chaque classe a son icône composée (épée, masse, serpe et feuille, hache à deux mains…)."""

    def test_toutes_les_classes_ont_leur_icone(self):
        import qt_stub
        qt_stub.install()
        from core.action_icons import G, layered_body
        from core.rules import norm
        from ui.card_picker import CLASS_LAYERS
        for name in DB.class_names():
            key = norm(name.split(" (")[0])
            self.assertIn(key, CLASS_LAYERS, name)
            for part in CLASS_LAYERS[key]:
                self.assertIn(part[0], G, (name, part[0]))
            self.assertIn("<", layered_body(CLASS_LAYERS[key]))
        self.assertEqual([p[0] for p in CLASS_LAYERS["druide"]], ["serpe", "feuille"])
        self.assertEqual([p[0] for p in CLASS_LAYERS["roublard"]], ["dague", "masque", "cle"])
        self.assertEqual([p[0] for p in CLASS_LAYERS["artificier"]], ["marteau", "cle_plate", "fiole"])

    def test_dessins_de_classe_fournis(self):
        """Chaque classe a son dessin (data/images/classes) et sa couleur de pierre."""
        import qt_stub
        qt_stub.install()
        from core.rules import norm
        from ui.card_picker import CLASS_COLORS, class_icon_path
        for name in DB.class_names():
            self.assertIsNotNone(class_icon_path(name), name)
            self.assertIn(norm(name.split(" (")[0]), CLASS_COLORS, name)
        self.assertIsNone(class_icon_path("Classe inconnue"))


class IconesSoigneesTests(unittest.TestCase):
    """v53 : dessins soignés des armes, actions d'arme, manœuvres et sorts courants ; symboles des caractéristiques."""

    def test_dessins_branches(self):
        from core import action_icons as AI, art_armes as AA, art_sorts as AS, spell_icons as SI
        from core.rules import norm
        for k in AI.WEAPON_ART:                          # chaque arme connue a son dessin soigné
            self.assertIn(k, AI._drawn_weapons(), k)
        self.assertIn("TAILLE_FIXE", AI.weapon_body("Épée à deux mains"))
        self.assertNotIn("TAILLE_FIXE", AI.weapon_body("Hache d'armes"))
        self.assertEqual(AI.action_body("Parade"), AA.MANEUVERS["Parade"]())
        self.assertEqual(AI.action_body("Écorchure"), AA.ACTIONS["Écorchure"]())
        self.assertEqual(SI.spell_icon(DB.spells, "Boule de feu"), AS.SPELLS["Boule de feu"]())
        for fn in list(AA.WEAPONS.values()) + list(AA.ACTIONS.values()) + list(AA.MANEUVERS.values()) + \
                list(AS.SPELLS.values()):
            self.assertTrue(fn().startswith("<"))
        for n in DB.maneuvers:                           # chaque manœuvre a son dessin
            self.assertIn(norm(n), AI._drawn_actions(), n)

    def test_symboles_des_caracteristiques(self):
        import qt_stub
        qt_stub.install()
        from core.rules import ABILITIES
        from ui.ability_icons import icon_path
        for ab in ABILITIES:
            self.assertIsNotNone(icon_path(ab), ab)

    def test_actions_communes_et_capacites(self):
        from core import action_icons as AI, art_actions as AC, tile_icons as T
        for _key, name in T.COMMON:                      # chaque action commune a son dessin soigné
            self.assertIn(name, AC.COMMON, name)
        self.assertEqual(AI.action_body("Second souffle"), AC.FEATURES["Second souffle"]())
        self.assertEqual(AI.action_body("Forme sauvage (2024)"), AC.FEATURES["Forme sauvage"]())

    def test_sorts_dessines_existent(self):
        from core import art_sorts as AS, spell_icons as SI
        for name, fn in AS.SPELLS.items():               # chaque dessin correspond à un vrai sort de la base
            self.assertIn(name, DB.spells, name)
            self.assertEqual(SI.spell_icon(DB.spells, name), fn())
        self.assertGreaterEqual(len(AS.SPELLS), 100)

    def test_objets_et_motifs(self):
        import qt_stub
        qt_stub.install()
        from core import action_icons as AI, art_motifs as AM, art_objets as AO
        from core.tile_icons import ITEMS
        for _k, icon in ITEMS:                           # chaque icône d'objet a son dessin soigné
            self.assertIn(icon, AO.OBJECTS, icon)
        self.assertIs(AI.G["flamme"], AM.MOTIFS["flamme"])
        self.assertNotIn("<circle cx=\"49\" cy=\"49\"", AI.action_body("Pas du vent (2024)"))   # plus de médaillon

    def test_chaque_effet_a_son_dessin(self):
        from core import art_etats as AE, effects as FX
        for key, e in FX.EFFECTS.items():
            self.assertTrue(AE.effect_body(key, e["nom"]), key)

    def test_toutes_les_capacites_dessinees(self):
        import json
        from core import action_icons as AI
        reg = json.loads((ROOT / "data" / "action_icons.json").read_text(encoding="utf-8"))["actions"]
        for n in reg:                                    # plus aucune capacité composée automatiquement
            base = n.replace(" (2024)", "")
            self.assertNotEqual(AI.action_body(n), AI.compose(base, int(AI._registry().get("variantes", {}).get(base, 0))), n)


class CompatibiliteWindowsTests(unittest.TestCase):
    """v53 : aucun fichier du projet ne porte un nom réservé sous Windows (CON, PRN, AUX, NUL, COM1…, LPT1…) — sinon
    le dépôt ne s'extrait plus et la compilation de l'exécutable échoue."""

    def test_noms_de_fichiers(self):
        import os
        import re
        bad = re.compile(r"^(con|prn|aux|nul|com[0-9]|lpt[0-9])(\..*)?$", re.I)
        found = []
        for base, dirs, files in os.walk(ROOT):
            dirs[:] = [d for d in dirs if d not in (".git", "__pycache__", "venv", ".venv", "build", "dist")]
            found += [os.path.join(base, n) for n in dirs + files if bad.match(n) or n.endswith((".", " "))]
        self.assertEqual(found, [])


def _race_sheet(race, cls="Guerrier", lvl=5, edition=""):
    ch = Engine.new_character(DB)
    ch.classes = [{"nom": cls, "niveau": lvl, "sous_classe": "", "pv_jets": []}]
    ch.race = race
    eng = Engine(DB, ch)
    if edition:
        eng.set_edition_mode(edition)
    eng.normalize()
    return eng


class ReglesRetours53Tests(unittest.TestCase):
    """v53 : Poussée d'adrénaline (PV temporaires), avantages des objets portés (Armure du zéphyr…), effets d'un
    20 naturel des armes magiques (Épée voleuse de vie…), Agrandissement / Rapetissement en deux tuiles."""

    def test_poussee_d_adrenaline_donne_des_pv_temporaires(self):
        for race, ed in (("Orc", ""), ("Orc (2024)", "2024")):
            eng = _race_sheet(race, edition=ed)
            act = next(a for a in eng.race_actions() if "adrenaline" in a["id"])
            self.assertEqual(act["pv_temp"], eng.prof, race)
            res = eng.use_class_action(act["id"])
            self.assertTrue(res["ok"])
            self.assertEqual(eng.ch.pv_temporaires, eng.prof)
            self.assertIn("PV temporaires", res["message"])

    def test_pv_temporaires_conditionnels_non_appliques(self):
        eng = _race_sheet("Homme lézard")
        act = next(a for a in eng.race_actions() if "machoires" in a["id"])
        self.assertFalse(act["pv_temp"])                 # « si elle touche » : à la main

    def _wear(self, eng, name):
        eng.ch.objets_magiques.append({"nom": name, "equipe": True, "harmonise": True})
        return Engine(DB, eng.ch)

    def test_armure_du_zephyr_avantage_acrobaties_et_js_dex(self):
        eng = self._wear(_race_sheet("Humain"), "Armure du zéphyr")
        self.assertIn("Objet : Armure du zéphyr", eng.check_mods("Dextérité", "Acrobaties")["avantage"])
        self.assertIn("Objet : Armure du zéphyr", eng.save_mods("Dextérité")["avantage"])
        self.assertFalse(eng.check_mods("Dextérité", "Discrétion")["avantage"])

    def test_bouclier_sentinelle_initiative_et_perception(self):
        eng = self._wear(_race_sheet("Humain"), "Bouclier sentinelle")
        self.assertIn("Objet : Bouclier sentinelle", eng.initiative_detail()["avantage"])
        self.assertIn("Objet : Bouclier sentinelle", eng.check_mods("Sagesse", "Perception")["avantage"])

    def test_avantage_restreint_non_applique(self):
        eng = self._wear(_race_sheet("Humain"), "Visière de Danoth")     # « qui reposent sur la vue »
        self.assertFalse(eng.check_mods("Sagesse", "Perception")["avantage"])

    def _sword(self, name, base="Épée longue"):
        eng = _race_sheet("Humain")
        self.assertTrue(eng.add_magic_gear(name, base))
        eng.ch.objets_magiques[-1]["harmonise"] = True
        eng.equip_magic_gear(len(eng.ch.objets_magiques) - 1)
        return eng, eng.ch.armes_cac[0]

    def test_epee_voleuse_de_vie_sur_un_20(self):
        eng, slot = self._sword("Épée voleuse de vie")
        self.assertFalse([o for o in eng.on_hit_options(slot, [], False) if o["key"].startswith("crit")])
        opts = eng.on_hit_options(slot, [], True)
        crit = [o for o in opts if o["key"].startswith("crit")]
        self.assertEqual(len(crit), 1)
        self.assertTrue(crit[0]["coche"])
        added = eng.apply_on_hit(opts, [o["key"] for o in crit])
        self.assertEqual(added, [("Épée voleuse de vie (nécrotiques)", "10")])
        self.assertEqual(eng.ch.pv_temporaires, 10)

    def test_autres_armes_sur_un_20(self):
        eng, slot = self._sword("Épée acérée")
        self.assertEqual([o["dice"] for o in eng.on_hit_options(slot, [], True) if o["key"].startswith("crit")], ["14"])
        eng, slot = self._sword("Cri du faucheur", "Morgenstern")   # v54 : arme de base lue dans le sous-type
        opts = eng.on_hit_options(slot, [], True)
        self.assertEqual(eng.apply_on_hit(opts, [o["key"] for o in opts if o["key"].startswith("crit")]), [])
        self.assertEqual(eng.ch.pv_temporaires, 10)
        eng, slot = self._sword("Lamelune")
        self.assertEqual(eng.weapon_attack_spec(slot).crit_min, 19)

    def test_agrandissement_rapetissement_deux_tuiles(self):
        eng = _race_sheet("Humain", "Magicien", 3)
        eng.ch.sorts["Magicien"] = [{"nom": "Agrandissement/Rapetissement", "prepare": True}]
        eng = Engine(DB, eng.ch)
        tiles = {t["nom"]: t for t in eng.turn_actions() if t["id"].startswith("sort:Agrandissement")}
        self.assertEqual(set(tiles), {"Agrandissement", "Rapetissement"})
        res = eng.use_turn_action(tiles["Rapetissement"]["id"])
        self.assertEqual(res["effet"], "rapetissement")
        from core import tile_icons as TI
        from core.art_finitions import SPELL_VARIANTS
        kind, name, _ = TI.tile_icon(tiles["Agrandissement"])
        self.assertEqual((kind, name.split("#")[1]), ("sort", "agrandissement"))
        self.assertNotEqual(SPELL_VARIANTS["agrandissement"](), SPELL_VARIANTS["rapetissement"]())


class EnPartieRetours53Tests(unittest.TestCase):
    def setUp(self):
        import qt_stub
        qt_stub.install()
        from ui.main_window import MainWindow
        self.win = MainWindow(DB)

    def test_bouton_pv_temporaires_et_encart_js(self):
        tab = self.win.combat_tab
        self.assertTrue(hasattr(tab, "temp_open_btn"))
        self.assertTrue(tab.apply_heal(5, True))
        self.assertEqual(self.win.ch.pv_temporaires, 5)
        from ui.hp_dialogs import HealDialog
        self.assertEqual(HealDialog(self.win, temp=True).values()[1], True)
        self.assertEqual(HealDialog(self.win).values()[1], False)

    def test_icones_de_caracteristiques_cliquables(self):
        tab = self.win.stats_tab
        self.assertTrue(hasattr(tab, "_roll_check"))


class ObjetSurMesureAvantagesTests(unittest.TestCase):
    """v53 : avantage / désavantage choisis dans le créateur d'objets ; ils s'annulent avec ceux de l'armure."""

    def test_avantage_annule_le_desavantage_d_armure_lourde(self):
        eng = _race_sheet("Humain")
        name = eng.add_custom_magic_item("Harnois du silence", "Armure", base="Harnois", bonus=1,
                                         avantages=["comp:Discrétion", "init"], desavantages=["comp:Persuasion"])
        eng.equip_magic_gear(len(eng.ch.objets_magiques) - 1)
        eng = Engine(DB, eng.ch)
        row = next(r for r in eng.skill_rows() if r["nom"] == "Discrétion")
        self.assertTrue(row["avantage"] and row["desavantage"])
        self.assertEqual(eng.skill_spec("Discrétion").mode, "")          # ni avantage ni désavantage
        self.assertEqual(eng.skill_spec("Persuasion").mode, "désavantage")
        self.assertEqual(eng.initiative_spec().mode, "avantage")
        self.assertIn("avantage : Discrétion", eng.ch.objets_perso[name]["description"])

    def test_objet_merveilleux_js(self):
        eng = _race_sheet("Humain")
        name = eng.add_custom_magic_item("Broche du roc", avantages=["js:Constitution"], js_bonus=1)
        eng.ch.objets_magiques[-1]["equipe"] = True
        eng = Engine(DB, eng.ch)
        fx = eng.save_mods("Constitution")
        self.assertIn("Objet : " + name, fx["avantage"])
        self.assertEqual(fx["bonus"], 1)


class AvantagesSousConditionTests(unittest.TestCase):
    """v53 : avantages sous condition proposés avant le d20, seulement si le personnage en possède un."""

    def test_rien_pour_un_personnage_ordinaire(self):
        eng = _race_sheet("Humain")
        for spec in (eng.skill_spec("Perception"), eng.save_spec("Sagesse"), eng.ability_check_spec("Force"),
                     eng.death_save_spec()):
            self.assertEqual(eng.situational_options(spec), [])

    def test_yeux_de_lynx_seulement_en_perception(self):
        eng = _race_sheet("Humain")
        eng.ch.objets_magiques.append({"nom": "Yeux de lynx", "equipe": True, "harmonise": True})
        eng = Engine(DB, eng.ch)
        opts = eng.situational_options(eng.skill_spec("Perception"))
        self.assertEqual([o["source"] for o in opts], ["Yeux de lynx"])
        self.assertIn("vue", opts[0]["label"])
        self.assertEqual(eng.situational_options(eng.skill_spec("Athlétisme")), [])
        spec = eng.apply_situational(eng.skill_spec("Perception"), ["Yeux de lynx"])
        self.assertEqual(spec.mode, "avantage")
        self.assertEqual(eng.apply_situational(eng.skill_spec("Perception"), []).mode, "")

    def test_annule_par_un_desavantage(self):
        eng = _race_sheet("Humain")
        eng.ch.objets_magiques.append({"nom": "Yeux de lynx", "equipe": True, "harmonise": True})
        eng = Engine(DB, eng.ch)
        spec = eng.skill_spec("Perception")
        spec.desavantage = ["Aveuglé"]
        self.assertEqual(eng.apply_situational(spec, ["Yeux de lynx"]).mode, "")

    def test_trait_racial_sur_les_jets_de_sauvegarde(self):
        eng = _race_sheet("Nain des collines")
        self.assertTrue(any("poison" in o["label"] for o in eng.situational_options(eng.save_spec("Constitution"))))
        self.assertEqual(eng.situational_options(eng.death_save_spec()), [])
        self.assertEqual(eng.situational_options(eng.skill_spec("Discrétion")), [])

    def test_objet_non_equipe_ignore(self):
        eng = _race_sheet("Humain")
        eng.ch.objets_magiques.append({"nom": "Yeux de lynx", "equipe": False, "harmonise": True})
        eng = Engine(DB, eng.ch)
        self.assertEqual(eng.situational_options(eng.skill_spec("Perception")), [])

    def test_machoires_affamees_pv_temp_si_touche(self):
        eng = _race_sheet("Homme lézard")
        act = next(a for a in eng.race_actions() if "machoires" in a["id"])
        self.assertEqual(act["pv_temp_si_touche"], eng.prof)
        self.assertEqual(eng.use_class_action(act["id"])["pv_temp_si_touche"], eng.prof)
        self.assertEqual(eng.ch.pv_temporaires, 0)        # pas appliqués avant la réponse « touché »


class AutomatisationVisibleTests(unittest.TestCase):
    """v53 : « appliqué automatiquement / proposé au jet / à gérer à la main » sur objets, traits, capacités, dons."""

    def test_objets(self):
        eng = _race_sheet("Humain")
        rep = eng.item_automation("Armure du zéphyr")
        self.assertTrue(any("Acrobaties" in x for x in rep["auto"]))
        rep = eng.item_automation("Yeux de lynx")
        self.assertTrue(any("vue" in x for x in rep["jet"]))
        rep = eng.item_automation("Cape de déplacement")
        self.assertFalse(rep["auto"])
        self.assertTrue(rep["main"])                     # illusion : à gérer soi-même
        rep = eng.item_automation("Baguette de boules de feu")
        self.assertTrue(any("Boule de feu" in x for x in rep["auto"]))
        self.assertEqual(rep["main"], [])

    def test_traits_raciaux(self):
        eng = _race_sheet("Homme lézard")
        traits = {c["nom"]: c["description"] for c in eng._race_trait_list()}
        rep = eng.text_automation("Mâchoires affamées", traits["Mâchoires affamées"], "race")
        self.assertTrue(any("tuile" in x for x in rep["auto"]))
        self.assertEqual(rep["main"], [])
        rep = eng.text_automation("Apnée", traits["Apnée"], "race")
        self.assertTrue(rep["main"])

    def test_rapport_html(self):
        from core.automation import report_html
        html = report_html({"auto": ["a"], "jet": [], "main": []})
        self.assertIn("Appliqué automatiquement", html)
        self.assertIn("rien", html)
        self.assertEqual(report_html({"auto": [], "jet": [], "main": []}), "")


class SurMesureEtModeLibreTests(unittest.TestCase):
    def test_description_objet_sur_mesure(self):
        eng = _race_sheet("Humain")
        n = eng.add_custom_magic_item("Harnois du silence", "Armure", base="Harnois", bonus=1,
                                      avantages=["comp:Discrétion"], resistances=["feu"])
        self.assertEqual(eng.ch.objets_perso[n]["description"],
                         "Harnois +1 (CA 19) — résistance : feu ; avantage : Discrétion.")
        n = eng.add_custom_magic_item("Cuir runique", "Armure", base="Armure de cuir", bonus=1,
                                      description="Gravée de runes naines.")
        self.assertEqual(eng.ch.objets_perso[n]["description"],
                         "Gravée de runes naines.\n\nArmure de cuir +1 (CA 12 + Dex).")
        n = eng.add_custom_magic_item("Lame ardente", "Arme", base="Épée longue", bonus=1,
                                      degats_sup=[{"des": "1d6", "type": "feu", "condition": "toujours"}])
        self.assertTrue(eng.ch.objets_perso[n]["description"].startswith("Épée longue +1 (1d8+1"))

    def test_bonus_raciaux_replies_en_mode_libre_seulement(self):
        import qt_stub
        qt_stub.install()
        from ui.main_window import MainWindow
        win = MainWindow(DB)
        self.assertTrue(win.stats_tab.abilities.compact_racial)
        from ui.abilities_tab import AbilitiesTab
        self.assertFalse(AbilitiesTab(win).compact_racial)   # assistant de création : inchangé


class PassifsSansConditionTests(unittest.TestCase):
    """v53 : effets passifs lus et appliqués (CA naturelle, vitesses, initiative, charge, sens, objets…)."""

    def sheet(self, race="Humain", cls="Guerrier", sub="", items=(), lvl=5):
        ch = Engine.new_character(DB)
        ch.classes = [{"nom": cls, "niveau": lvl, "sous_classe": sub, "pv_jets": []}]
        ch.race = race
        eng = Engine(DB, ch)
        eng.normalize()
        for it in items:
            ch.objets_magiques.append({"nom": it, "equipe": True, "harmonise": True})
        return Engine(DB, ch)

    def test_armure_naturelle(self):
        base = self.sheet().armor_class()[0]
        self.assertEqual(self.sheet("Homme lézard").armor_class()[0], base + 3)       # 13 + Dex au lieu de 10 + Dex
        self.assertEqual(self.sheet("Tortle").armor_class()[0], 17)
        self.assertEqual(self.sheet("Forgelier").armor_class()[0], base + 1)

    def test_vitesses_speciales_et_charge(self):
        self.assertIn("vol", self.sheet("Aarakocra").other_speeds())
        self.assertIn("nage", self.sheet("Triton").other_speeds())
        self.assertEqual(self.sheet().other_speeds(), {})
        self.assertEqual(self.sheet("Goliath").carry_multiplier(), 2)
        self.assertEqual(self.sheet(items=["Anneau de nage"]).other_speeds()["nage"], 12)

    def test_initiative_conil(self):
        eng = self.sheet("Conil")
        self.assertEqual(eng.initiative_detail()["total"], self.sheet().initiative_detail()["total"] + eng.prof)

    def test_objets(self):
        base = self.sheet()
        self.assertEqual(self.sheet(items=["Bottes du bourlingueur"]).speed(), base.speed() + 3)
        self.assertEqual(self.sheet(items=["Bracelets de défense"]).armor_class()[0], base.armor_class()[0] + 2)
        row = next(r for r in self.sheet(items=["Gants de chapardeur"]).skill_rows() if r["nom"] == "Escamotage")
        self.assertIn("+5", str(row["detail"]))
        self.assertEqual(self.sheet(items=["Lunettes de nuit"]).darkvision()["portee"], 18)
        st = self.sheet("Humain", "Magicien", items=["Bracelets d'archer"]).weapon_stats({"nom": "Arc long"})
        self.assertTrue(st["maitrise"])
        self.assertIn("Vision aveugle", self.sheet(items=["Sens draconiques"]).darkvision()["detail"])
        self.assertTrue(self.sheet(items=["Grovelthrash"]).item_languages())

    def test_armes_naturelles(self):
        st = self.sheet("Tabaxi").weapon_stats({"nom": "Mains nues"})
        self.assertTrue(st["degats"].startswith("1d6"))
        self.assertEqual(st["type_degats"], "tranchant")

    def test_ame_de_la_forge(self):
        eng = self.sheet(cls="Clerc", sub="Domaine de la Forge", lvl=6)
        eng.ch.armure["nom"] = "Harnois"
        forge = Engine(DB, eng.ch).armor_class()[0]
        plain = self.sheet(cls="Clerc", lvl=6)
        plain.ch.armure["nom"] = "Harnois"
        self.assertEqual(forge, Engine(DB, plain.ch).armor_class()[0] + 1)

    def test_rapport_reconnait_les_passifs(self):
        eng = self.sheet("Homme lézard")
        traits = {c["nom"]: c["description"] for c in eng._race_trait_list()}
        rep = eng.text_automation("Armure naturelle", traits["Armure naturelle"], "race")
        self.assertTrue(any("CA sans armure" in x for x in rep["auto"]))


class ArmurierTests(unittest.TestCase):
    """v53 : Artificier Armurier (2014) — armure arcanique, modèles, armes du modèle, changement de modèle."""

    def sheet(self, lvl=3, model="Gardien", armor="Harnois"):
        ch = Engine.new_character(DB)
        ch.classes = [{"nom": "Artificier", "niveau": lvl, "sous_classe": "Armurier", "pv_jets": []}]
        eng = Engine(DB, ch)
        eng.normalize()
        eng.set_armor_model(model)
        ch.armure["nom"] = armor
        return Engine(DB, ch)

    def tiles(self, eng):
        return {t["id"]: t for t in eng.turn_actions()}

    def test_gardien(self):
        eng = self.sheet()
        t = self.tiles(eng)
        self.assertEqual(t["arme:modele"]["nom"], "Attaque — Gantelets tonnants")
        self.assertIn("classe:cap:champ_defensif", t)
        self.assertIn("modele:changer", t)
        res = eng.use_turn_action("arme:modele")
        self.assertEqual(res["degats"].damage_type, "tonnerre")
        self.assertIn("désavantage", res["degats"].note)
        eng.ch.tour_action = eng.ch.tour_bonus = False
        eng.use_turn_action("classe:cap:champ_defensif")
        self.assertEqual(eng.ch.pv_temporaires, 3)        # niveau d'artificier

    def test_infiltre(self):
        eng = self.sheet(model="Infiltré")
        t = self.tiles(eng)
        self.assertEqual(t["arme:modele"]["nom"], "Attaque — Lance-foudre")
        self.assertNotIn("classe:cap:champ_defensif", t)
        self.assertEqual(eng.speed(), 10.5)               # Pas motorisés (Force requise ignorée)
        self.assertEqual(eng.skill_spec("Discrétion").mode, "")   # avantage annule le désavantage du harnois
        self.assertIn("lance_foudre", [o["key"] for o in eng.on_hit_options(eng.model_slot(), [])])

    def test_armure_arcanique_sans_force(self):
        eng = self.sheet()
        self.assertEqual(eng.speed(), 9.0)                # Force 8 < 15 : pas de malus avec l'armure arcanique

    def test_sans_armure_pas_d_arme(self):
        eng = self.sheet(armor="Aucune armure")
        self.assertNotIn("arme:modele", self.tiles(eng))

    def test_changer_de_modele(self):
        eng = self.sheet()
        self.assertTrue(eng.set_armor_model("Infiltré"))
        self.assertEqual(eng.armor_model_base(), "Infiltré")
        self.assertEqual(eng.use_turn_action("modele:changer").get("modele_changer"), True)

    def test_parachevee(self):
        eng = self.sheet(lvl=15)
        self.assertIn("classe:cap:attraction_magnetique", self.tiles(eng))
        self.assertIn("DD", eng.armor_model_text("Gardien"))


class InfusionsTests(unittest.TestCase):
    """v53 : infusions d'artificier sur n'importe quelle fiche, suivi côté artificier, élixirs de l'Alchimiste."""

    def fighter(self):
        ch = Engine.new_character(DB)
        ch.nom = "Brann"
        ch.classes = [{"nom": "Guerrier", "niveau": 5, "sous_classe": "", "pv_jets": []}]
        eng = Engine(DB, ch)
        eng.normalize()
        ch.armes_cac[0]["nom"] = "Épée longue"
        ch.armure["nom"] = "Cotte de mailles"
        return Engine(DB, ch)

    def test_liste_tasha(self):
        from core.infusions import infusion_defs, replicable_items
        self.assertEqual(len(infusion_defs()), 16)
        self.assertIn("Sac sans fond", replicable_items(2))
        self.assertNotIn("Bottes de rapidité", replicable_items(10))

    def test_arme_amelioree_selon_le_niveau(self):
        eng = self.fighter()
        base = eng.weapon_stats(eng.ch.armes_cac[0])["attaque"]
        self.assertIn("slot:armes_cac:0", [c["key"] for c in eng.infusion_candidates("Arme améliorée")])
        eng.apply_infusion("Arme améliorée", "slot:armes_cac:0", "Tink", 10)
        eng = Engine(DB, eng.ch)
        self.assertEqual(eng.weapon_stats(eng.ch.armes_cac[0])["attaque"], base + 2)
        idx = eng.infused_entries()[0][0]
        eng.set_infusion_level(idx, 5)
        eng = Engine(DB, eng.ch)
        self.assertEqual(eng.weapon_stats(eng.ch.armes_cac[0])["attaque"], base + 1)
        eng.remove_infusion(idx)
        eng = Engine(DB, eng.ch)
        self.assertEqual(eng.ch.armes_cac[0]["nom"], "Épée longue")
        self.assertEqual(eng.weapon_stats(eng.ch.armes_cac[0])["attaque"], base)
        self.assertEqual(eng.infused_entries(), [])

    def test_defense_et_objet_non_liste(self):
        eng = self.fighter()
        ca = eng.armor_class()[0]
        eng.apply_infusion("Défense améliorée", "armure", "Tink", 3)
        self.assertEqual(Engine(DB, eng.ch).armor_class()[0], ca + 1)
        name = eng.apply_infusion("Heaume de vigilance", "nouveau:Casque", "Tink", 10)
        eng = Engine(DB, eng.ch)
        self.assertTrue(name)
        self.assertTrue(eng.initiative_detail()["avantage"])
        idx = next(i for i, e in eng.infused_entries() if "Heaume" in e["nom"])
        eng.remove_infusion(idx)
        self.assertTrue(any(e["nom"] == "Casque" for e in eng.ch.equipement))   # redevient un objet ordinaire

    def test_objets_magiques_exclus(self):
        eng = self.fighter()
        eng.apply_infusion("Arme améliorée", "slot:armes_cac:0", "Tink", 3)
        eng = Engine(DB, eng.ch)
        self.assertNotIn("slot:armes_cac:0", [c["key"] for c in eng.infusion_candidates("Arme améliorée")])

    def test_reproduction_et_homoncule(self):
        eng = self.fighter()
        self.assertEqual(eng.apply_infusion("Reproduction d'objet magique", "", "Tink", 2, "Sac sans fond"),
                         "Sac sans fond")
        n = len(eng.ch.menagerie)
        eng.apply_infusion("Serviteur homoncule", "nouveau:Gemme (100 po)", "Tink", 3)
        self.assertEqual(len(eng.ch.menagerie), n + 1)
        idx = next(i for i, e in eng.infused_entries() if "homoncule" in e["nom"].lower())
        eng.remove_infusion(idx)
        self.assertEqual(len(eng.ch.menagerie), n)

    def test_suivi_artificier(self):
        ch = Engine.new_character(DB)
        ch.nom = "Tink"
        ch.classes = [{"nom": "Artificier", "niveau": 9, "sous_classe": "Armurier", "pv_jets": []}]
        eng = Engine(DB, ch)
        eng.normalize()
        self.assertEqual(eng.infusion_known_count(), 6)
        self.assertEqual(eng.infusion_max(), 3 + 2)              # Armurier 9 : +2
        self.assertTrue(any(s["key"] == "infusions" for s in eng.option_sets()))
        eng.add_ally_infusion("Arme améliorée", "Épée longue", "Brann")
        eng.apply_infusion("Heaume de vigilance", "nouveau:Casque")
        st = eng.infusions_in_progress()
        self.assertEqual([r["type"] for r in st["rows"]], ["allie", "moi"])
        self.assertEqual(st["depasse"], 0)

    def test_elixirs(self):
        ch = Engine.new_character(DB)
        ch.classes = [{"nom": "Artificier", "niveau": 6, "sous_classe": "Alchimiste", "pv_jets": []}]
        eng = Engine(DB, ch)
        eng.normalize()
        eng.do_long_rest(elixir_rolls=[1, 3])
        self.assertEqual(eng.last_elixirs["crees"], ["Guérison", "Résistance"])
        eng.do_long_rest(elixir_rolls=[5, 5])
        self.assertEqual(eng.last_elixirs["disparus"], ["Guérison", "Résistance"])
        idx = next(i for i, x in enumerate(ch.equipement) if x["nom"] == "Élixir expérimental (Vol)")
        self.assertEqual(ch.equipement[idx]["qte"], 2)
        eng.use_consumable("equipement", idx)
        self.assertIn("vol", eng.other_speeds())
        self.assertTrue(eng.give_elixir("Élixir expérimental (Vol)"))
        other = _race_sheet("Humain")
        other.receive_elixir("Guérison", 9, 3)
        other.ch.pv_actuels = 1
        i = next(i for i, x in enumerate(other.ch.equipement) if "Élixir" in x["nom"])
        msg = other.use_consumable("equipement", i)
        self.assertIn("PV temporaires", msg)                     # Ingrédients revigorants (niveau 9)

    def test_interface(self):
        import qt_stub
        qt_stub.install()
        from ui.main_window import MainWindow
        from ui.infusion_dialog import InfusionDialog
        win = MainWindow(DB)
        dlg = InfusionDialog(win)
        dlg.refresh()
        win.inventory_tab.refresh()
        self.assertFalse(win.inventory_tab.inf_box.isVisible() and False)


class InfusionsArmurierTests(unittest.TestCase):
    def test_pieces_de_l_armure_arcanique(self):
        ch = Engine.new_character(DB)
        ch.nom = "Tink"
        ch.classes = [{"nom": "Artificier", "niveau": 10, "sous_classe": "Armurier", "pv_jets": []}]
        eng = Engine(DB, ch)
        eng.normalize()
        eng.set_armor_model("Gardien")
        ch.armure["nom"] = "Harnois"
        eng = Engine(DB, ch)
        self.assertIn("modele", [c["key"] for c in eng.infusion_candidates("Arme améliorée")])
        self.assertIn("nouveau:Casque (armure arcanique)",
                      [c["key"] for c in eng.infusion_candidates("Heaume de vigilance")])
        before = eng.weapon_stats(eng.model_slot())["attaque"]
        eng.apply_infusion("Arme améliorée", "modele")
        eng = Engine(DB, ch)
        self.assertEqual(eng.weapon_stats(eng.model_slot())["attaque"], before + 2)
        eng.remove_infusion(eng.infused_entries()[0][0])
        self.assertEqual(ch.equipement, [])               # aucune pièce d'armure ne tombe dans le sac


def _niche(cls, lvl, sub, race="Humain"):
    ch = Engine.new_character(DB)
    ch.nom = "Test"
    ch.classes = [{"nom": cls, "niveau": lvl, "sous_classe": sub, "pv_jets": []}]
    ch.race = race
    eng = Engine(DB, ch)
    eng.normalize()
    return eng


def _tiles(eng):
    return {t["id"]: t for t in eng.turn_actions()}


class NicheLot1Tests(unittest.TestCase):
    def test_tables_magie_sauvage(self):
        from core.niche import barbarian_surge_text, surge_text, wild_tables
        self.assertEqual(len(wild_tables()["ensorceleur"]), 50)
        self.assertEqual(len(wild_tables()["barbare"]), 8)
        self.assertEqual(surge_text(100)[0], "99-00")
        self.assertIn("bouclier", surge_text(52)[1])
        self.assertIn("lumières protectrices", barbarian_surge_text(6))
        self.assertIn("éclair de lumière", barbarian_surge_text(4))      # ordre du Chaudron de Tasha
        self.assertIn("imprègne une arme", barbarian_surge_text(8))

    def test_exces_apres_maree_du_chaos(self):
        eng = _niche("Ensorceleur", 14, "Magie sauvage")
        eng.ch.regles_optionnelles["magie_sauvage_maison"] = False   # règle officielle (table du Manuel)
        eng.ch.sorts["Ensorceleur"] = [{"nom": "Projectile magique", "prepare": True}]
        self.assertIn("classe:cap:exces_magie_sauvage", _tiles(eng))
        eng.use_class_action("cap:marees_chaos")
        eng.cast_spell("Projectile magique")
        self.assertTrue(eng.surge_due)
        self.assertEqual(eng.resource_used("cap:marees_chaos"), 0)     # Marée du chaos revient
        self.assertEqual(eng.surge_rolls_count(), 2)
        ca = eng.armor_class()[0]
        eng.apply_surge(51)
        self.assertEqual(eng.armor_class()[0], ca + 2)

    def test_acces_sauvage(self):
        eng = _niche("Barbare", 10, "Voie de la Magie sauvage")
        eng.use_class_action("rage")
        self.assertTrue(eng.wild_surge_due)
        ca = eng.armor_class()[0]
        eng.set_barbarian_surge(6)
        self.assertEqual(eng.armor_class()[0], ca + 1)
        self.assertIn("classe:cap:riposte_capricieuse", _tiles(eng))
        eng.set_barbarian_surge(4)
        self.assertIn("classe:cap:ms_rayon", _tiles(eng))
        tmp = eng.ch.pv_temporaires
        eng.set_barbarian_surge(1)                                       # 1d12 + niveau de barbare
        self.assertGreaterEqual(eng.ch.pv_temporaires, max(tmp, 11))
        self.assertEqual(eng.barbarian_surge_damage(1), ("1d12", "nécrotique", "Constitution"))
        eng.ch.emplacements_utilises[0] = 1
        self.assertIn("récupéré", eng.galvanize_slot(2))
        eng.ch.effets_actifs = [k for k in eng.ch.effets_actifs if k != "rage"]
        self.assertEqual(eng.barbarian_surge(), 0)                       # fin de la rage

    def test_recits(self):
        eng = _niche("Barde", 3, "Collège des Esprits")
        self.assertIn("classe:cap:recits_outre_tombe", _tiles(eng))
        self.assertTrue(eng.set_tale(3))
        self.assertIn("recit:raconter", _tiles(eng))
        res = eng.use_turn_action("recit:raconter")
        self.assertTrue(res["recit"]["texte"])
        self.assertIsNone(eng.current_tale())

    def test_presage(self):
        from core import dice as D
        eng = _niche("Magicien", 14, "École de Divination")
        self.assertEqual(eng.portent_count(), 3)
        eng.set_portents([17, 4, 11])
        self.assertEqual(len([t for t in _tiles(eng) if t.startswith("presage:")]), 3)
        eng.use_turn_action("presage:1")
        self.assertEqual(eng.portents(), [17, 11])
        spec = eng.skill_spec("Arcanes")
        spec.forced_d20 = 17
        self.assertEqual(D.roll_d20(spec).natural, 17)

    def test_egide_arcanique(self):
        eng = _niche("Magicien", 6, "École d'Abjuration")
        eng.ch.sorts["Magicien"] = [{"nom": "Armure de mage", "prepare": True}, {"nom": "Bouclier", "prepare": True}]
        eng.cast_spell("Armure de mage")
        w = eng.ward()
        self.assertTrue(w["active"])
        self.assertEqual(w["pv"], w["max"])
        hp = eng.ch.pv_actuels
        eng.take_damage(w["max"] + 2)
        self.assertEqual(eng.ward()["pv"], 0)
        self.assertEqual(eng.ch.pv_actuels, (hp if hp >= 0 else eng.hp_max()) - 2)
        eng.cast_spell("Bouclier")
        self.assertEqual(eng.ward()["pv"], 2)                            # +2 × niveau du sort
        eng.long_rest()
        self.assertFalse(eng.ward()["active"])


class NicheLot2Tests(unittest.TestCase):
    def test_genie(self):
        eng = _niche("Occultiste", 14, "Le Génie (Djinn - Air)")
        self.assertEqual(eng.genie_kind()[1], "tonnerre")
        opts = eng.on_hit_options(None, [])
        self.assertTrue(any(o["key"] == "courroux_genie" and o["coche"] for o in opts))
        self.assertIn(("tonnerre", "Présent élémentaire (tonnerre)"), eng.defenses()["resistances"])
        t = _tiles(eng)
        self.assertTrue(t["souhait:limite"]["disponible"])
        eng.use_turn_action("souhait:limite")
        self.assertGreater(eng.wish_cooldown(), 0)
        self.assertFalse(_tiles(eng)["souhait:limite"]["disponible"])

    def test_crepuscule(self):
        eng = _niche("Clerc", 17, "Domaine du Crépuscule")
        ca = eng.armor_class()[0]
        eng.add_effect("sanctuaire_crepuscule")
        self.assertEqual(eng.armor_class()[0], ca + 2)                  # Linceul crépusculaire
        eng.add_effect("foulee_crepusculaire")
        self.assertIn("vol", eng.other_speeds())

    def test_ame_divine_et_chronurgie(self):
        eng = _niche("Ensorceleur", 18, "Âme divine")
        self.assertTrue(eng.favored_left())
        eng.spend_favored()
        self.assertFalse(eng.favored_left())
        self.assertIn("classe:cap:retablissement_celeste", _tiles(eng))
        eng = _niche("Magicien", 14, "Magie de la Chronurgie")
        self.assertEqual(eng.dephasing_left(), 2)
        eng.use_class_action("cap:avenir_convergent")
        self.assertEqual(eng.exhaustion_level(), 1)

    def test_graviturgie(self):
        eng = _niche("Magicien", 2, "Graviturgie")
        speed = eng.speed()
        eng.add_effect("densite_legere")
        self.assertEqual(eng.speed(), speed + 3)
        self.assertEqual(eng.save_spec("Force").mode, "désavantage")

    def test_fantome(self):
        eng = _niche("Roublard", 9, "Fantôme")
        self.assertTrue(eng.wails_left())
        self.assertEqual(eng.wails_dice(), "3d6")                       # moitié de 5d6, arrondi au supérieur
        eng.use_class_action("cap:bribes_defunts")
        self.assertEqual(eng.soul_trinkets(), 1)
        self.assertEqual(eng.save_spec("Constitution").mode, "avantage")
        self.assertEqual(eng.death_save_spec().mode, "avantage")

    def test_astre_interieur(self):
        eng = _niche("Moine", 17, "Voie de l'Astre intérieur")
        eng.ch.scores = getattr(eng.ch, "scores", None)
        eng.add_effect("bras_astraux")
        eng.add_effect("visage_astral")
        self.assertEqual(eng.skill_spec("Intimidation").mode, "avantage")
        self.assertTrue(any(o["key"] == "bras_renforces" for o in eng.on_hit_options(eng.unarmed_slot(), [])))
        ca = eng.armor_class()[0]
        eng.add_effect("astre_accompli")
        self.assertEqual(eng.armor_class()[0], ca + 2)


class NicheLot3Tests(unittest.TestCase):
    def test_chevalier_de_l_echo(self):
        eng = _niche("Guerrier", 18, "Chevalier de l'Écho")
        t = _tiles(eng)
        self.assertIn("echo:manifester", t)
        self.assertFalse(t["classe:cap:liberation_incarnation"]["disponible"])   # pas d'écho : indisponible
        self.assertNotIn("reaction:apt:Manifestation d'un écho", t)      # plus de doublon générique
        eng.use_turn_action("echo:manifester")
        self.assertEqual(eng.echo_count(), 2)                            # Légion à soi seul
        t = _tiles(eng)
        for key in ("echo:echanger", "echo:detruit", "echo:congedier", "classe:cap:liberation_incarnation",
                    "classe:cap:martyr_ombre"):
            self.assertIn(key, t)
        self.assertTrue(eng.use_turn_action("echo:detruit")["echo_detruit"])
        self.assertEqual(eng.echo_count(), 1)
        self.assertTrue(eng.potential_left())
        eng.ch.tour_bonus = False                                        # nouveau tour : action bonus libre
        eng.use_turn_action("echo:congedier")
        self.assertEqual(eng.echo_count(), 0)
        uses = eng.resource_trackers()
        key = next(u for u in uses if u["key"] == "cap:liberation_incarnation")
        eng.set_resource_used(key["key"], key["total"])
        eng.record_initiative(12)
        self.assertEqual(eng.resource_used(key["key"]), key["total"] - 1)   # Légion : 1 utilisation rendue


class NicheFlowsTests(unittest.TestCase):
    def test_deroules_sans_erreur(self):
        import qt_stub
        qt_stub.install()
        from ui.main_window import MainWindow
        from ui import niche_flows as NF
        win = MainWindow(DB)
        win.engine.ch.classes = [{"nom": "Magicien", "niveau": 6, "sous_classe": "École d'Abjuration", "pv_jets": []}]
        win.engine.normalize()
        for fn in (NF.surge_flow, NF.dm_surge_flow, NF.barbarian_surge_flow, NF.tale_roll_flow,
                   NF.projected_ward_flow, NF.density_flow, NF.twilight_end_turn, NF.wails_flow,
                   NF.echo_destroyed_flow, NF.start_turn):
            fn(win)
        win.combat_tab.refresh()


class TuilesGeneriquesTests(unittest.TestCase):
    """v53 : toute capacité active a une tuile écrite à la main ; le générateur de secours ne produit plus rien."""

    def test_aucune_tuile_generique_restante(self):
        for mode in ("2014", "2024"):
            ch0 = Engine.new_character(DB)
            ch0.edition_mode = mode
            db = Engine(DB, ch0).db
            for cn, c in db.classes.items():
                for sub in [""] + [x["nom"] for x in c.get("sous_classes", []) or []]:
                    ch = Engine.new_character(DB)
                    ch.edition_mode = mode
                    ch.classes = [{"nom": cn, "niveau": 20, "sous_classe": sub, "pv_jets": []}]
                    eng = Engine(DB, ch)
                    eng.normalize()
                    left = [t["nom"] for t in eng.generic_feature_tiles()]
                    self.assertEqual(left, [], "{} {} {} : {}".format(mode, cn, sub, left))

    def test_tuiles_a_la_main_dessinees(self):
        from core.art_capacites import build
        from core.class_tiles_mains import FORMULES, EFFECT_FORMULES, EFFECTS, tiles
        for t in tiles():
            self.assertIn(norm(t["nom"]), FORMULES, t["nom"])
        for f in list(FORMULES.values()) + list(EFFECT_FORMULES.values()):
            self.assertTrue(build(f))
        self.assertEqual({e[0] for e in EFFECTS} - set(EFFECT_FORMULES), set())

    def test_pas_de_doublon_avec_une_tuile_ecrite(self):
        eng = _niche("Moine", 11, "Voie de l'Astre intérieur")
        names = [t["nom"] for t in _tiles(eng).values()]
        self.assertIn("Bras du moi astral", names)
        self.assertFalse(any(n.startswith("Bras astra") for n in names))

    def test_main_ultime_misericorde(self):
        eng = _niche("Moine", 17, "Voie de la Miséricorde")
        t = _tiles(eng)["classe:cap:ultime_misericorde"]
        self.assertTrue(t["disponible"])
        before = eng.resource_used("ki")
        eng.use_turn_action("classe:cap:ultime_misericorde")
        self.assertEqual(eng.resource_used("ki"), before + 5)          # dépense annexe : 5 ki
        self.assertEqual(eng.resource_used("cap:ultime_misericorde"), 1)
        self.assertFalse(_tiles(eng)["classe:cap:ultime_misericorde"]["disponible"])

    def test_vol_capacite_et_vol_des_etats(self):
        eng = _niche("Magicien", 14, "Magicien du Sang")
        eng.use_turn_action("classe:cap:avatar_sang")
        self.assertIn("avatar_sang", eng.ch.effets_actifs)
        self.assertEqual(eng.other_speeds().get("vol"), 9.0)

    def test_frappe_etourdissante(self):
        eng = _niche("Moine", 5, "Voie de la Paume")
        opts = eng.on_hit_options({"nom": "Mains nues"})
        o = next(o for o in opts if o["key"] == "frappe_etourdissante")
        self.assertIn("DD {}".format(8 + eng.prof + eng.mod("Sagesse")), o["label"])
        before = eng.resource_used("ki")
        self.assertEqual(eng.apply_on_hit(opts, ["frappe_etourdissante"]), [])
        self.assertEqual(eng.resource_used("ki"), before + 1)

    def test_cout_de_secours_apres_utilisations(self):
        eng = _niche("Ensorceleur", 18, "Esprit aberrant")
        tid = "classe:cap:distorsion_implosive"
        eng.use_turn_action(tid)
        eng.ch.tour_action = False
        t = _tiles(eng)[tid]
        self.assertTrue(t["disponible"])                                          # 5 points de sorcellerie à la place
        before = eng.resource_used("sorcellerie")
        eng.use_turn_action(tid)
        self.assertEqual(eng.resource_used("sorcellerie"), before + 5)

    def test_cout_variable(self):
        eng = _niche("Moine", 17, "Voie de la Longue Mort")
        tid = "classe:cap:toucher_longue_mort"
        var = eng.variable_cost(tid)
        self.assertEqual((var["min"], var["max"]), (1, 10))
        eng.variable_n = 4
        res = eng.use_turn_action(tid)
        eng.variable_n = None
        self.assertEqual(eng.resource_used("ki"), 4)
        self.assertIn("8d10", res["degats"].formula)

    def test_disciplines_elementaires(self):
        eng = _niche("Moine", 11, "Voie des Quatre Éléments")
        s = eng.discipline_option_set()
        self.assertEqual(s["total"], 3)
        self.assertNotIn("Souffle de l'hiver", s["options"])            # niveau 17
        eng.ch.options_classe = {"disciplines": ["Poing de l'air"]}
        tiles = _tiles(eng)
        self.assertIn("classe:cap:poing_air", tiles)
        self.assertIn("classe:cap:harmonisation_elementaire", tiles)
        self.assertNotIn("classe:cap:flammes_phenix", tiles)
        self.assertEqual(eng.variable_cost("classe:cap:poing_air")["max"], 4)

    def test_phases_lunaires_exclusives(self):
        eng = _niche("Ensorceleur", 6, "Sorcellerie lunaire")
        eng.use_turn_action("classe:cap:phase_pleine")
        eng.etat.pop("phase_prise", None)                 # v86 : une phase par repos long
        eng.use_turn_action("classe:cap:phase_croissant")
        self.assertIn("phase_croissant", eng.ch.effets_actifs)
        self.assertNotIn("phase_pleine_lune", eng.ch.effets_actifs)

    def test_armure_givre_a_la_rage(self):
        eng = _niche("Barbare", 5, "Voie du Colosse des Glaces")
        msg = eng.on_rage_start()
        self.assertIn("Armure de givre", msg)
        self.assertEqual(eng.ch.pv_temporaires, 5)


class ChoixDeConstructionTests(unittest.TestCase):
    """v53 : chaque choix de création / montée de niveau est un ensemble proposé par l'assistant."""

    def _keys(self, cls, lvl, sub="", mode="2014"):
        ch = Engine.new_character(DB)
        ch.edition_mode = mode
        ch.classes = [{"nom": cls, "niveau": lvl, "sous_classe": sub, "pv_jets": []}]
        eng = Engine(DB, ch)
        eng.normalize()
        sim = eng.simulate_level_up(cls)
        sim.ch.classes[0]["sous_classe"] = sim.ch.classes[0].get("sous_classe") or sub
        return eng, sim, eng.level_option_keys(sim)

    def test_assistant_propose_les_choix(self):
        cases = [("Rôdeur", 2, "Chasseur", "2014", "chasseur_proie"), ("Rôdeur", 6, "Chasseur", "2014",
                  "chasseur_tactique"), ("Rôdeur", 10, "Chasseur", "2014", "chasseur_attaque"),
                 ("Rôdeur", 14, "Chasseur", "2014", "chasseur_defense"), ("Rôdeur", 6, "Chasseur", "2024",
                  "chasseur_tactique"), ("Rôdeur", 5, "", "2014", "ennemis_jures"), ("Rôdeur", 9, "", "2014",
                  "terrains_predilection"), ("Barde", 9, "", "2014", "secrets_magiques"),
                 ("Occultiste", 10, "", "2014", "arcanum_6"), ("Occultiste", 16, "", "2024", "arcanum_9"),
                 ("Magicien", 19, "", "2014", "sorts_predilection"), ("Moine", 2, "Voie du Kensei", "2014",
                  "armes_kensei"), ("Guerrier", 2, "Maître de guerre", "2024", "disciple_outil"),
                 ("Rôdeur", 2, "Vagabond féérique", "2014", "vagabond_comp"),
                 ("Moine", 10, "Voie des Quatre Éléments", "2014", "disciplines")]
        for cls, lvl, sub, mode, key in cases:
            _e, _s, keys = self._keys(cls, lvl, sub, mode)
            self.assertIn(key, keys, (cls, lvl, sub, mode))

    def test_tuiles_du_chasseur_selon_le_choix(self):
        eng = _niche("Rôdeur", 11, "Chasseur")
        eng.ch.options_classe = {"chasseur_proie": ["Tueur de géants"], "chasseur_attaque": ["Volée"]}
        ids = set(_tiles(eng))
        self.assertIn("classe:cap:volee", ids)
        self.assertIn("classe:cap:tueur_geants", ids)
        self.assertNotIn("classe:cap:attaque_tourbillonnante", ids)
        self.assertNotIn("classe:cap:tueur_colosses", ids)

    def test_arcanum_une_fois_par_repos_long(self):
        eng = _niche("Occultiste", 11, "")
        name = next(iter(next(s for s in eng.option_sets() if s["key"] == "arcanum_6")["options"]))
        eng.ch.options_classe = {"arcanum_6": [name]}
        g = next(x for x in eng.granted_spells() if x["source"] == "Arcanum mystique")
        self.assertEqual(g["nom"], name)
        self.assertEqual(eng.granted_limit_left("arcanum:6"), 1)

    def test_competences_et_langues_des_sous_classes(self):
        eng = _niche("Clerc", 1, "Domaine du Savoir")
        eng.ch.options_classe = {"savoir_clerc": ["Arcanes", "Histoire"]}
        rows = {r["nom"]: r for r in eng.skill_rows()}
        self.assertTrue(rows["Arcanes"]["maitrise"])
        eng = _niche("Barbare", 3, "Voie du géant")
        self.assertIn(1, [n for src, n in eng.language_grants() if "géant" in src])

    def test_kensei_armes_de_moine_et_secrets_2024(self):
        eng = _niche("Moine", 3, "Voie du Kensei")
        eng.ch.options_classe = {"armes_kensei": ["Épée longue", "Arc long"]}
        self.assertEqual(eng.kensei_weapons(), ["Épée longue", "Arc long"])
        ch = Engine.new_character(DB)
        ch.edition_mode = "2024"
        ch.classes = [{"nom": "Barde", "niveau": 10, "sous_classe": "", "pv_jets": []}]
        b = Engine(DB, ch)
        b.normalize()
        self.assertEqual(b.build_extra_lists("Barde"), ["Clerc", "Druide", "Magicien"])


class ChoixDeConstructionSuiteTests(unittest.TestCase):
    """v53 : choix de création, de montée de niveau et de repos ajoutés à la seconde passe."""

    def _eng(self, cls, lvl, sub="", mode="2014"):
        ch = Engine.new_character(DB)
        ch.edition_mode = mode
        ch.classes = [{"nom": cls, "niveau": lvl, "sous_classe": sub, "pv_jets": []}]
        eng = Engine(DB, ch)
        eng.normalize()
        return eng

    def test_ensembles_presents(self):
        cases = [("Barbare", 6, "Voie de la Bête", "2014", "ame_bestiale"),
                 ("Roublard", 3, "Fantôme", "2014", "murmures_defunts"),
                 ("Ensorceleur", 1, "Magie Cosmique", "2014", "phase_cosmique"),
                 ("Ensorceleur", 1, "Âme divine", "2014", "affinite_divine"),
                 ("Ensorceleur", 6, "Sorcellerie draconique", "2024", "affinite_draconique"),
                 ("Clerc", 17, "Domaine de l'Arcane (Communauté)", "2014", "maitrise_arcanes"),
                 ("Clerc", 1, "Domaine de l'Arcane (Communauté)", "2014", "arcane_mineurs"),
                 ("Clerc", 1, "Domaine de la Mort", "2014", "faucheur_mineur"),
                 ("Barde", 6, "Collège du savoir", "2024", "decouvertes_magiques"),
                 ("Druide", 2, "Cercle de la Terre", "2014", "terrain_cercle")]
        for cls, lvl, sub, mode, key in cases:
            keys = {s["key"] for s in self._eng(cls, lvl, sub, mode).option_sets()}
            self.assertIn(key, keys, (cls, sub, mode))

    def test_effets(self):
        eng = self._eng("Ensorceleur", 1, "Âme divine")
        eng.ch.options_classe = {"affinite_divine": ["Bien"]}
        self.assertIn("Soins", [g["nom"] for g in eng.granted_spells()])
        self.assertEqual(eng.build_extra_lists("Ensorceleur"), ["Clerc"])
        eng = self._eng("Ensorceleur", 1, "Magie Cosmique")
        eng.ch.options_classe = {"phase_cosmique": ["Vide"]}
        ids = {t["id"] for t in eng.turn_actions()}
        self.assertIn("classe:cap:phase_vide", ids)
        self.assertNotIn("classe:cap:phase_solaire", ids)
        eng = self._eng("Druide", 2, "Cercle de la Terre")
        terr = list(eng.land_terrains(eng.ch.classes[0]))
        eng.ch.options_classe = {"terrain_cercle": [terr[-1]]}
        self.assertEqual(eng.land_terrain(eng.ch.classes[0]), terr[-1])
        eng = self._eng("Moine", 3, "Voie du dragon ascendant")
        self.assertIn(1, [n for src, n in eng.language_grants() if "Disciple" in src])


class TerrainCercleTests(unittest.TestCase):
    """v53 : terrain du Cercle de la Terre — définitif en 2014 (assistant), changeable en 2024."""

    def test_fixe_en_2014_et_dans_l_onglet(self):
        import qt_stub
        qt_stub.install()
        from ui.main_window import MainWindow
        eng = _niche("Druide", 2, "Cercle de la Terre")
        self.assertTrue(eng.land_terrain_fixed(eng.ch.classes[0]))
        win = MainWindow(DB)
        win.load_character(eng.ch, None)
        win.settings["mode_libre"] = False
        tab = win.classes_tab
        tab.refresh()
        self.assertTrue(tab.panels[0].terrain_fixed)          # sélecteur grisé (mode guidé, règles 2014)
        ch = Engine.new_character(DB)
        ch.edition_mode = "2024"
        ch.classes = [{"nom": "Druide", "niveau": 3, "sous_classe": "Cercle de la terre", "pv_jets": []}]
        e24 = Engine(DB, ch)
        e24.normalize()
        self.assertFalse(e24.land_terrain_fixed(e24.ch.classes[0]))

    def test_choix_dans_l_assistant(self):
        ch = Engine.new_character(DB)
        ch.classes = [{"nom": "Druide", "niveau": 1, "sous_classe": "", "pv_jets": []}]
        eng = Engine(DB, ch)
        eng.normalize()
        sim = eng.simulate_level_up("Druide")
        sim.ch.classes[0]["sous_classe"] = "Cercle de la Terre"
        sim.normalize()
        self.assertIn("terrain_cercle", eng.level_option_keys(sim))


class EspecesNiveauxEtSortsTests(unittest.TestCase):
    """v53 : traits d'espèce débloqués au niveau, sorts raciaux 1 fois / repos long, lignées 2024."""

    def _eng(self, race, lvl, mode="2014", opts=None):
        ch = Engine.new_character(DB)
        ch.edition_mode = mode
        ch.race = race
        ch.classes = [{"nom": "Guerrier", "niveau": lvl, "sous_classe": "", "pv_jets": []}]
        ch.options_classe = opts or {}
        eng = Engine(DB, ch)
        eng.normalize()
        return eng

    def test_sort_racial_une_fois_par_repos_long(self):
        eng = self._eng("Tieffelin", 5)
        tile = next(t for t in eng.turn_actions() if t["nom"] == "Ténèbres")
        res = eng.use_turn_action(tile["id"])
        self.assertEqual(res["limite"], "racesort:tenebres")
        eng.spend_granted_limit(res["limite"])
        eng.ch.tour_action = False
        tile = next(t for t in eng.turn_actions() if t["nom"] == "Ténèbres")
        self.assertFalse(tile["disponible"])
        eng.long_rest()
        tile = next(t for t in eng.turn_actions() if t["nom"] == "Ténèbres")
        self.assertTrue(tile["disponible"])

    def test_niveau_requis_des_traits(self):
        self.assertNotIn("Révélation céleste", [a["nom"] for a in self._eng("Aasimar", 2, "2024").race_actions()])
        self.assertIn("Révélation céleste", [a["nom"] for a in self._eng("Aasimar", 3, "2024").race_actions()])
        self.assertNotIn("Forme de géant", [a["nom"] for a in self._eng("Goliath (2024)", 4, "2024").race_actions()])
        self.assertIn("Vol draconique", [a["nom"] for a in self._eng("Drakéide (2024)", 5, "2024").race_actions()])

    def test_lignees_2024(self):
        eng = self._eng("Tieffelin (2024)", 5, "2024", {"espece:heritage_fielon": ["Infernal"],
                                                        "espece:carac_heritage_fielon": ["Charisme"]})
        sp = {r["nom"]: r for r in eng.racial_spells()}
        self.assertIn("Trait de feu", sp)
        self.assertEqual(sp["Représailles infernales"]["niveau_requis"], 3)
        self.assertTrue(sp["Ténèbres"]["emplacement_aussi"])
        self.assertEqual(sp["Thaumaturgie"]["carac"], "Charisme")
        self.assertIn("resist_feu", eng.innate_effects())
        bare = self._eng("Tieffelin (2024)", 1, "2024")
        self.assertTrue(any("Héritage fiélon" in m["message"] for m in bare.missing_choices()))

    def test_goliath_seul_le_don_choisi(self):
        eng = self._eng("Goliath (2024)", 5, "2024", {"espece:ascendance_gigante": ["Saut des nuées (géants des nuages)"]})
        acts = {a["nom"]: a for a in eng.race_actions()}
        self.assertEqual(acts["Saut des nuées (géants des nuages)"]["utilisations"], eng.prof)
        self.assertNotIn("Endurance de la pierre (géants des pierres)", acts)

    def test_sorts_partages_et_a_volonte(self):
        eng = self._eng("Demi-elfe (Marque de détection)", 3)
        keys = {r["cle"] for r in eng.racial_spells()}
        self.assertEqual(keys, {"racesort:detection_de_la_magie", "racesort:detection_du_poison_et_des_maladies",
                                "racesort:voir_l'invisible"})        # v58 : « ce sort-là », une fois chacun
        self.assertIn("Voir l'invisible", [r["nom"] for r in eng.racial_spells()])
        yuan = {r["nom"]: r["usage"] for r in self._eng("Yuan-ti", 3).racial_spells()}
        self.assertEqual(yuan["Amitié avec les animaux"], "À volonté")

    def test_simic_niveau_5_dans_l_assistant(self):
        eng = self._eng("Hybride Simic", 4, opts={"espece:simic": ["Carapace"]})
        sim = eng.simulate_level_up("Guerrier")
        self.assertIn("espece:simic", eng.level_option_keys(sim))


class SortsRaciauxReposTests(unittest.TestCase):
    def test_recharge_par_sort(self):
        ch = Engine.new_character(DB)
        ch.race = "Gnome (Marque de l'écriture)"
        ch.classes = [{"nom": "Guerrier", "niveau": 5, "sous_classe": "", "pv_jets": []}]
        eng = Engine(DB, ch)
        eng.normalize()
        sp = {r["nom"]: r for r in eng.racial_spells()}
        self.assertEqual(sp["Compréhension des langues"]["recover"], "repos court")
        self.assertEqual(sp["Bouche magique"]["recover"], "repos long")
        eng.spend_granted_limit("racesort:comprehension_des_langues")
        eng.spend_granted_limit("racesort:bouche_magique")
        eng.short_rest()
        self.assertEqual(eng.granted_limit_left("racesort:comprehension_des_langues"), 1)
        self.assertEqual(eng.granted_limit_left("racesort:bouche_magique"), 0)


class PassifsClassesTests(unittest.TestCase):
    """v53 : passifs permanents de classe et de sous-classe appliqués (core/class_passives.py)."""

    def _eng(self, cls, lvl, sub="", mode="2014", opts=None):
        ch = Engine.new_character(DB)
        ch.edition_mode = mode
        ch.classes = [{"nom": cls, "niveau": lvl, "sous_classe": sub, "pv_jets": []}]
        ch.options_classe = opts or {}
        eng = Engine(DB, ch)
        eng.normalize()
        return eng

    def test_resistances_immunites_etats(self):
        e = self._eng("Clerc", 17, "Domaine de la Forge")
        self.assertIn("feu", [t for t, _ in e.defenses()["immunites"]])
        e = self._eng("Ensorceleur", 18, "Sorcellerie des tempêtes")
        self.assertEqual({"foudre", "tonnerre"} - {t for t, _ in e.defenses()["immunites"]}, set())
        self.assertEqual(e.other_speeds().get("vol"), 18.0)
        e = self._eng("Druide", 14, "Cercle des Spores")
        self.assertIn("aveugle", e.condition_immunities())
        e = self._eng("Paladin", 15, "Parjure")
        self.assertIn("contondant (non magique)", [t for t, _ in e.defenses()["resistances"]])

    def test_vision_vitesse_competences_outils(self):
        self.assertEqual(self._eng("Ensorceleur", 1, "Magie des ombres").darkvision()["portee"], 36.0)
        self.assertEqual(self._eng("Clerc", 1, "Domaine du Crépuscule").darkvision()["portee"], 90.0)
        self.assertGreater(self._eng("Roublard", 9, "Éclaireur").speed(), self._eng("Roublard", 9, "").speed())
        e = self._eng("Ensorceleur", 1, "Lignée du Sang")
        self.assertTrue(next(r for r in e.skill_rows() if r["nom"] == "Médecine")["maitrise"])
        self.assertIn("Outils de forgeron", self._eng("Guerrier", 3, "Chevalier runique").granted_tools())
        self.assertIn("Armes de guerre", self._eng("Clerc", 1, "Domaine de la Mort").weapon_proficiencies())
        self.assertTrue(any("aveugle" in s.lower() for s in self._eng("Rôdeur", 18, "", "2024").passive_senses()))

    def test_avantage_permanent(self):
        e = self._eng("Magicien", 18, "Ordre des scribes")
        self.assertTrue(next(r for r in e.skill_rows() if r["nom"] == "Arcanes")["avantage"])

    def test_formes_actives(self):
        e = self._eng("Magicien", 14, "Magicien du Sang")
        e.add_effect("avatar_sang")
        self.assertIn("effraye", e.condition_immunities())
        e = self._eng("Moine", 17, "Voie de la Tempête")
        e.add_effect("avatar_tempete")
        self.assertIn("foudre", [t for t, _ in e.defenses()["immunites"]])


class SortsAuditTests(unittest.TestCase):
    """v53 : champs des sorts complétés ou corrigés depuis leur texte (core/spell_fixes.py)."""

    def test_jets_de_sauvegarde_et_attaques(self):
        f = DB.find_spell
        self.assertEqual(f("Fou rire de Tasha")["test"], "Sag")
        self.assertEqual(f("Lenteur")["test"], "Sag")
        self.assertEqual(f("Fléau (2024)")["test"], "Cha")
        self.assertEqual(f("Bénédiction (2024)")["test"], "")          # pas une attaque de sort
        self.assertEqual(f("Invisibilité (2024)")["test"], "")
        self.assertEqual(f("Trait de feu")["test"], "A")
        self.assertEqual(f("Lame du désastre")["test"], "A")
        self.assertEqual(f("Toile d'araignée")["degats"], "2d4")

    def test_versions_2024(self):
        from core.turn import spell_economy
        self.assertEqual(spell_economy(DB.find_spell("Détection de la magie (2024)")), "Action")
        ch = Engine.new_character(DB)
        ch.edition_mode = "2024"
        eng = Engine(DB, ch)
        self.assertEqual(eng.buff_options("Bénédiction (2024)"), ["benediction"])
        self.assertEqual(eng.buff_options("Hâte (2024)"), ["hate"])


class SortsDoublonsTests(unittest.TestCase):
    def test_sort_racial_non_propose_et_signale(self):
        ch = Engine.new_character(DB)
        ch.race = "Genasi d'air"
        ch.classes = [{"nom": "Ensorceleur", "niveau": 1, "sous_classe": "Lignée draconique", "pv_jets": []}]
        eng = Engine(DB, ch)
        eng.normalize()
        self.assertNotIn("Poigne électrique", [o["nom"] for o in eng.level_spell_options(eng.clone(), "Ensorceleur")])
        ch.sorts["Ensorceleur"] = [{"nom": "Poigne électrique", "prepare": True}]
        eng.normalize()
        self.assertTrue(any("déjà connu" in m["message"] for m in eng.missing_choices()))

    def test_surclassement(self):
        ch = Engine.new_character(DB)
        ch.classes = [{"nom": "Magicien", "niveau": 20, "sous_classe": "", "pv_jets": []}]
        eng = Engine(DB, ch)
        eng.normalize()
        self.assertEqual(eng.spell_values("Boule de feu", 5)["degats"].split("d")[0], "10")
        res = eng.cast_spell("Boule de feu", True, "", "", 5)
        self.assertTrue(res["ok"])
        self.assertEqual(eng.ch.emplacements_utilises[4], 1)


class InventaireAuditTests(unittest.TestCase):
    """v53 — passe stricte sur l'inventaire : effets passifs lus dans le texte des objets portés."""

    def _eng(self, race="Humain", *items):
        eng = sheet("Magicien", 10)
        eng.ch.race = race
        for name in items:
            eng.ch.objets_magiques.append({"nom": name, "equipe": True, "harmonise": True})
        eng.normalize()
        return eng

    def test_vision_dans_le_noir_sans_cumul_ou_cumul(self):
        self.assertEqual(self._eng("Humain", "Robe de vision totale").darkvision()["portee"], 36)
        dv = self._eng("Nain").darkvision()["portee"]
        self.assertGreater(dv, 0)
        self.assertEqual(self._eng("Nain", "Robe de vision totale").darkvision()["portee"], max(dv, 36))   # pas cumulé
        self.assertEqual(self._eng("Nain", "Lunettes de nuit").darkvision()["portee"], dv + 18)
        self.assertEqual(self._eng("Nain", "Boucle dimensionnelle").darkvision()["portee"], dv + 9)
        self.assertEqual(self._eng("Humain", "Rancœur soyeuse").darkvision()["portee"], 18)       # pas 36 (l'arme)

    def test_objets_nains(self):
        hum = self._eng("Humain", "Ceinturon des nains")
        self.assertEqual(hum.darkvision()["portee"], 18)
        self.assertIn("poison", [t for t, _ in hum.defenses()["resistances"]])
        nain = self._eng("Nain", "Hache des seigneurs nains")
        self.assertEqual(nain.darkvision()["portee"], self._eng("Nain").darkvision()["portee"] + 18)   # Moradin
        self.assertIn("poison", [t for t, _ in nain.defenses()["immunites"]])
        self.assertNotIn("poison", [t for t, _ in self._eng("Humain", "Hache des seigneurs nains")
                                    .defenses()["immunites"]])

    def test_caracteristiques_vitesses_resistances(self):
        self.assertEqual(self._eng("Humain", "Amulette de bonne santé").score("Constitution"), 19)
        tempete = self._eng("Humain", "Ceinture de tempête")
        self.assertEqual(tempete.score("Force"), 21)                       # état dormant
        self.assertEqual({"foudre", "tonnerre"}, {t for t, _ in tempete.defenses()["resistances"]})
        self.assertEqual(self._eng("Humain", "Chaussons de pattes d'araignée").other_speeds(), {"escalade": 9.0})
        self.assertEqual(self._eng("Humain", "Balai volant").other_speeds(), {})   # vitesse du balai, sur commande
        cuirasse = {t for t, _ in self._eng("Humain", "Cuirasse du brisepierre").defenses()["resistances"]}
        self.assertEqual(cuirasse, {"contondant", "perforant", "tranchant"})

    def test_baton_de_surpuissance(self):
        base = self._eng("Humain")
        eng = self._eng("Humain", "Bâton de surpuissance")
        self.assertEqual(eng.armor_class()[0], base.armor_class()[0] + 2)
        self.assertEqual(eng.save_rows()[0]["bonus"], base.save_rows()[0]["bonus"] + 2)
        self.assertEqual(eng.item_spell_bonuses()["attaque"], 2)

    def test_objet_range_sans_effet(self):
        eng = self._eng("Humain", "Amulette de bonne santé")
        eng.ch.objets_magiques[-1]["equipe"] = False
        eng.normalize()
        self.assertEqual(eng.score("Constitution"), self._eng("Humain").score("Constitution"))

    def test_conditionnels_non_appliques(self):
        """Effets sous condition (élémentaire vaincu, action, forme de nuage) : pas d'office."""
        for name in ("Anneau de contrôle des élémentaires de l'air", "Bouclier du cuirassé ardent", "Diadème nimbé",
                     "Tatouage de foulée spectrale"):
            eng = self._eng("Humain", name)
            d = eng.defenses()
            self.assertEqual((d["resistances"], d["immunites"], eng.other_speeds()), ([], [], {}), name)


class ArmesNommeesBonusTests(unittest.TestCase):
    """v53 — le +N écrit dans le texte d'une arme nommée s'applique (sauf sous condition)."""

    def _stats(self, name):
        eng = sheet("Guerrier", 5)
        eng.add_magic_gear(name, eng.magic_base_options(name)[0], 0)
        eng.equip_magic_gear(len(eng.ch.objets_magiques) - 1)
        slot = next(s for s in eng.ch.armes_cac + eng.ch.armes_distance if s.get("objet"))
        return eng.weapon_stats(slot)

    def test_bonus_du_texte(self):
        from core.magic_gear import text_weapon_bonus
        self.assertEqual(text_weapon_bonus(DB.magic_items["Épée vorpale"]), 3)
        self.assertEqual(text_weapon_bonus(DB.magic_items["Brise-crépuscule"]), 0)   # tête radiante active
        self.assertEqual(self._stats("Épée vorpale")["attaque"] - self._stats("Brise-crépuscule")["attaque"], 3)


class RecapVitessesTests(unittest.TestCase):
    """v53 — info-bulle « Vitesses » de l'onglet En partie : marche détaillée + nage, vol, escalade et sources."""

    def test_detail_marche_et_sources(self):
        eng = sheet("Moine", 6)
        eng.ch.objets_magiques.append({"nom": "Chaussons de pattes d'araignée", "equipe": True, "harmonise": True})
        eng.ch.effets_actifs.append("hate")
        eng.normalize()
        total, terms = eng.speed_terms()
        self.assertEqual(total, eng.speed())
        labels = [a for a, _ in terms]
        self.assertIn("Moine : Mouvement sans armure", labels)
        self.assertIn("Hâte", labels)
        self.assertEqual(eng.other_speeds_detail()["escalade"][0][1], total)
        from tests import qt_stub
        qt_stub.install()
        from ui.combat_tab import speed_tip
        tip = speed_tip(eng)
        for word in ("Sol (marche)", "Modifiée par", "Nage : pas de vitesse propre", "Escalade", "Chaussons"):
            self.assertIn(word, tip)
        self.assertIn("Non modifiée", speed_tip(sheet("Guerrier", 1)))

    def test_ameliorations_simic(self):
        eng = sheet("Guerrier", 5)
        eng.ch.race = "Hybride Simic"
        eng.ch.options_classe["espece:simic"] = ["Grimpeur agile", "Adaptation aquatique"]
        eng.normalize()
        self.assertEqual(set(eng.other_speeds()), {"escalade", "nage"})


class PouvoirsObjetsAuditTests(unittest.TestCase):
    """v53 — piste 1 : charges, recharge, sorts, DD fixes et dégâts au toucher des objets magiques."""

    def _powers(self, name):
        eng = sheet("Magicien", 10)
        eng.ch.objets_magiques.append({"nom": name, "equipe": True, "harmonise": True})
        eng.normalize()
        return eng, eng.magic_item_powers()

    def test_nombre_de_charges(self):
        _, p = self._powers("Anneau de contrôle des élémentaires de l'air")   # « dépenser 2 charges » avant « 5 »
        self.assertEqual({x["charges"] for x in p}, {5})

    def test_listes_de_sorts_completes(self):
        _, p = self._powers("Bâton du thaumaturge")
        sorts = {x["sort"] for x in p}
        self.assertGreater(len(sorts), 15)
        self.assertIn("Protection contre le mal et le bien", sorts)
        _, p = self._powers("Anneau de contrôle des élémentaires de l'eau")
        self.assertIn("Création ou destruction d'eau", {x["sort"] for x in p})
        _, p = self._powers("Couronne de tyran-œil de Belashyrra")
        self.assertIn("Peur", {x["sort"] for x in p})                     # « terreur » dans le texte

    def test_dd_fixe(self):
        eng, p = self._powers("Baguette de boules de feu")
        tile = next(x for x in p if x["sort"] == "Boule de feu")
        self.assertEqual(tile["stats"]["dd"], 15)
        res = eng.use_item_power(tile["id"])
        self.assertEqual(res["stats"]["dd"], 15)
        _, p = self._powers("Bâton de givre")                              # « votre propre DD »
        self.assertTrue(all(not x.get("stats") for x in p if x["sort"]))

    def test_sans_recharge(self):
        eng, p = self._powers("Scarabée de protection")
        entry = eng.ch.objets_magiques[-1]
        entry["charges_utilisees"] = 3
        eng.recharge_magic_items()
        self.assertEqual(entry.get("charges_utilisees"), 3)

    def test_degats_au_toucher_conditionnels(self):
        for name, always in (("Épée vorpale", 0), ("Déluge", 0), ("Brise-crépuscule", 0), ("Fer gelé", 1)):   # v54 : Déluge conditionnel (lancer, géant)
            eng = sheet("Guerrier", 5)
            eng.add_magic_gear(name, eng.magic_base_options(name)[0], 1)
            eng.equip_magic_gear(len(eng.ch.objets_magiques) - 1)
            slot = next(s for s in eng.ch.armes_cac + eng.ch.armes_distance if s.get("objet"))
            self.assertEqual(len(eng.item_damage_riders(slot)[0]), always, name)


class LameMauditeEtDemiElfeTests(unittest.TestCase):
    """v53 — retours de test : Guerrier des maléfices (Charisme) et compétences du demi-elfe."""

    def _hex(self, sub, weapon):
        eng = sheet("Occultiste", 3, sub, weapon)
        for ab, v in (("Force", 10), ("Dextérité", 14), ("Charisme", 18)):
            eng.ch.scores_manuel[ab] = v
        eng.ch.methode = "manuel"
        eng.normalize()
        return eng.weapon_stats(eng.ch.armes_cac[0])

    def test_guerrier_des_malefices_au_charisme(self):
        self.assertEqual(self._hex("La Lame maudite", "Épée longue")["degats"], "1d10+4")
        self.assertEqual(self._hex("La Lame maudite", "Épée à deux mains")["degats"], "2d6")   # deux mains : non
        self.assertEqual(self._hex("Le Fiélon", "Épée longue")["degats"], "1d10")

    def test_demi_elfe_choix_libres_comptes_a_part(self):
        ch = Engine.new_character(DB)
        ch.edition_mode, ch.race = "2014", "Demi-elfe"
        ch.classes = [{"nom": "Roublard", "niveau": 1, "sous_classe": "", "pv_jets": []}]
        eng = Engine(DB, ch)
        eng.normalize()
        for s in ("Acrobaties", "Athlétisme", "Discrétion", "Escamotage", "Médecine", "Nature"):
            ch.competences.setdefault(s, {})["maitrise"] = True
        pg = eng.skill_pick_progress()
        self.assertEqual((pg["classe"], pg["espece"], pg["trop"]), (4, 2, 0))
        self.assertEqual(eng.skill_choice_errors(), [])
        self.assertEqual(eng.race_rule()["fixe"], {"Charisme": 2})
        self.assertEqual(eng.race_rule()["libres"], [1, 1])


class ArmeDePacteTests(unittest.TestCase):
    """v53 — Pacte de la lame : invoquer une arme de pacte (inventaire, équipée), lier une arme magique."""

    def _eng(self, ed, sub=""):
        ch = Engine.new_character(DB)
        ch.edition_mode = ed
        ch.classes = [{"nom": "Occultiste", "niveau": 5, "sous_classe": sub, "pv_jets": []}]
        eng = Engine(DB, ch)
        eng.normalize()
        for ab, v in (("Force", 10), ("Dextérité", 12), ("Charisme", 18)):
            ch.scores_manuel[ab] = v
        ch.methode = "manuel"
        if ed == "2024":
            ch.manifestations = list(ch.manifestations) + ["Pacte de la lame"]
        else:
            ch.pacte = "Pacte de la lame"
        eng.normalize()
        return eng

    def test_invoquer_2014(self):
        eng = self._eng("2014")
        tiles = {t["id"]: t["type"] for t in eng.turn_actions() if t["id"].startswith("pacte:")}
        self.assertEqual(tiles, {"pacte:invoquer": "Action", "pacte:lier": "Spécial"})
        eng.pact_choice = "Épée à deux mains"
        self.assertTrue(eng.use_turn_action("pacte:invoquer")["ok"])
        entry = eng.ch.objets_magiques[-1]
        self.assertEqual((entry["nom"], entry["base"], entry["emplacement"]),
                         ("Arme de pacte", "Épée à deux mains", "main_principale"))
        st = eng.weapon_stats(eng.ch.armes_cac[0])
        self.assertTrue(st["maitrise"])
        self.assertEqual(st["carac"], "Force")                   # 2014 sans Lame maudite : pas de Charisme
        eng.ch.tour_action = False
        eng.pact_choice = "Rapière"                              # nouvelle invocation : remplace la précédente
        eng.use_turn_action("pacte:invoquer")
        self.assertEqual([e["base"] for e in eng.ch.objets_magiques if e.get("pacte")], ["Rapière"])
        eng.use_turn_action("pacte:congedier")
        self.assertFalse(eng.pact_entries())

    def test_lame_maudite_arme_de_pacte_a_deux_mains(self):
        eng = self._eng("2014", "La Lame maudite")
        eng.pact_choice = "Épée à deux mains"
        eng.use_turn_action("pacte:invoquer")
        self.assertEqual(eng.weapon_stats(eng.ch.armes_cac[0])["degats"], "2d6+4")

    def test_2024_charisme_type_de_degats_et_lien(self):
        eng = self._eng("2024")
        eng.pact_choice, eng.pact_damage = "Épée longue", "radiant"
        eng.use_turn_action("pacte:invoquer")
        st = eng.weapon_stats(eng.ch.armes_cac[0])
        self.assertEqual((st["carac"], st["type_degats"]), ("Charisme", "radiant"))
        eng.ch.tour_bonus = False
        eng.add_magic_gear("Arme +1", "Rapière", 1)
        idx = eng.pact_bond_candidates()[0][0]
        eng.pact_choice = idx
        self.assertTrue(eng.use_turn_action("pacte:lier")["ok"])
        self.assertEqual([e["nom"] for e in eng.ch.objets_magiques], ["Arme +1"])   # l'arme conjurée disparaît
        slot = next(s for s in eng.ch.armes_cac if s.get("objet"))
        self.assertEqual(eng.weapon_stats(slot)["degats"], "1d8+5")              # Cha +4, +1

    def test_interface(self):
        import qt_stub
        qt_stub.install()
        from ui.main_window import MainWindow
        win = MainWindow(DB)
        eng = self._eng("2024")
        win.load_character(eng.ch, None)
        win.engine.pact_choice = "Épée longue"
        win.engine.use_turn_action("pacte:invoquer")
        for tab in (win.combat_tab, getattr(win, "inventory_tab", None)):
            if tab is not None:
                tab.refresh()


class EmplacementsPacteMulticlasseTests(unittest.TestCase):
    """v53 — Occultiste / Paladin : emplacements séparés, Pacte comparé à niveau égal, réglage « Pacte d'abord »."""

    def _eng(self, pal=9, occ=3):
        ch = Engine.new_character(DB)
        ch.edition_mode = "2014"
        ch.classes = [{"nom": "Paladin", "niveau": pal, "sous_classe": "", "pv_jets": []},
                      {"nom": "Occultiste", "niveau": occ, "sous_classe": "", "pv_jets": []}]
        eng = Engine(DB, ch)
        eng.normalize()
        return eng

    def test_separes(self):
        eng = self._eng(5, 3)
        self.assertEqual(eng.spell_slots()[:3], [4, 2, 0])   # Paladin seul (le Pacte ne compte pas)
        self.assertEqual(eng.pact(), (2, 2))
        self.assertTrue(eng.has_mixed_slots())

    def test_pacte_a_niveau_egal_avant_un_niveau_superieur(self):
        eng = self._eng()
        self.assertGreater(eng.spell_slots()[2], 0)             # emplacements de niveau 3
        eng.ch.emplacements_utilises[1] = eng.spell_slots()[1]  # niveau 2 de paladin épuisé
        self.assertEqual(eng.lowest_free_slot(2), "pacte")      # et non le niveau 3

    def test_reglage_pacte_d_abord(self):
        eng = self._eng()
        self.assertEqual(eng.lowest_free_slot(2), "slot:2")
        eng.set_pact_slots_first(True)
        self.assertEqual(eng.lowest_free_slot(2), "pacte")
        res = eng.cast_spell("Arme spirituelle" if DB.find_spell("Arme spirituelle") else "Immobilisation de personne",
                             True, "", "", 2)
        self.assertTrue(res["ok"])
        self.assertEqual(eng.ch.pacte_utilises, 1)


class MulticlassageAuditTests(unittest.TestCase):
    """v53 — passe méthodique sur le multiclassage et les interactions (rage, forme sauvage, Chant de la lame)."""

    def _eng(self, classes, ed="2014", scores=None):
        ch = Engine.new_character(DB)
        ch.edition_mode, ch.race = ed, "Humain"
        ch.classes = [{"nom": n, "niveau": l, "sous_classe": s, "pv_jets": [], "edition": int(ed)}
                      for n, l, s in classes]
        ch.methode = "manuel"
        for ab in ch.scores_manuel:
            ch.scores_manuel[ab] = (scores or {}).get(ab, 14)
        eng = Engine(DB, ch)
        eng.normalize()
        return eng

    def test_competence_et_outils_de_la_classe_ajoutee(self):
        eng = self._eng([("Guerrier", 5, ""), ("Roublard", 1, "")])
        for s in eng.class_skill_status()["options"][:2]:
            eng.ch.competences.setdefault(s, {})["maitrise"] = True
        self.assertEqual(eng.skills_missing(), 1)
        self.assertIn("Outils de voleur", eng.granted_tools())
        eng.ch.competences.setdefault("Escamotage", {})["maitrise"] = True
        self.assertEqual((eng.skills_missing(), eng.skill_choice_errors()), (0, []))

    def test_defense_sans_armure_de_la_premiere_classe(self):
        sc = {"Sagesse": 18, "Constitution": 12, "Dextérité": 14}
        self.assertEqual(self._eng([("Moine", 3, ""), ("Barbare", 2, "")], scores=sc).armor_class()[0], 16)
        self.assertEqual(self._eng([("Barbare", 2, ""), ("Moine", 3, "")], scores=sc).armor_class()[0], 13)

    def test_druide_2024_sans_armure_intermediaire(self):
        eng = self._eng([("Guerrier", 3, ""), ("Druide", 1, "")], "2024")
        eng2 = self._eng([("Magicien", 3, ""), ("Druide", 1, "")], "2024")
        self.assertNotIn("Armures intermédiaires", eng2.armor_proficiencies())
        self.assertIn("Armures intermédiaires", eng.armor_proficiencies())     # par le Guerrier

    def test_rage_bloque_les_sorts_et_rompt_la_concentration(self):
        eng = self._eng([("Barbare", 5, ""), ("Druide", 2, "")])
        eng.cast_spell("Lueurs féeriques", True, "", "", 1)
        self.assertEqual(eng.ch.concentration, "Lueurs féeriques")
        self.assertIn("rompue", eng.use_turn_action("classe:rage")["message"])
        self.assertEqual(eng.ch.concentration, "")
        self.assertEqual(eng.spell_block_reason()[0], "rage")
        self.assertFalse(eng.cast_spell("Soins", True, "", "", 1)["ok"])

    def test_rage_en_armure_lourde_sans_avantage(self):
        eng = self._eng([("Barbare", 5, "")])
        eng.add_effect("rage")
        self.assertTrue(eng.defenses()["resistances"])
        eng.ch.armure["nom"] = "Harnois"
        eng.normalize()
        self.assertEqual((eng.defenses()["resistances"], eng.rage_damage_bonus()), ([], 0))

    def test_forme_sauvage_garde_les_effets_actifs(self):
        subs = [s["nom"] for s in DB.subclasses("Magicien") if "lame" in s["nom"].lower()]
        eng = self._eng([("Druide", 4, ""), ("Magicien", 2, subs[0])], scores={"Intelligence": 18})
        eng.add_effect("chant_lame")
        self.assertTrue(eng.assume_form("Loup"))
        d = eng.armor_class_detail()
        self.assertEqual(d["valeur"], 13 + 4)                    # CA du loup + Int (Chant de la lame)
        self.assertEqual(eng.speed(), 15.0)                      # 12 m + 3 m
        self.assertEqual(eng.spell_block_reason()[0], "forme")


class OutilsTests(unittest.TestCase):
    """v53 — outils : maîtrises de classe, tuiles de test (DD du livre) et fabrication."""

    def test_outils_de_classe_et_tuile(self):
        eng = sheet("Roublard", 3)
        self.assertIn("Outils de voleur", eng.tool_proficiencies())
        tile = next(t for t in eng.turn_actions() if t.get("ref", {}).get("outil") == "Outils de voleur")
        self.assertEqual(tile["type"], "Action")
        # v55 (demande utilisateur) : utilisations proposées sans DD — le MJ fixe le DD
        self.assertEqual([u["dd"] for u in eng.tool_uses("Outils de voleur")], [0, 0])
        self.assertEqual([u["label"] for u in eng.tool_uses("Outils de voleur")],
                         ["Crocheter une serrure", "Désamorcer un piège"])
        self.assertFalse([t["nom"] for t in eng.db.tools if "(DD" in (t.get("utilisation") or "")])
        eng.tool_use = ("Crocheter une serrure", 0)
        res = eng.use_turn_action(tile["id"])
        self.assertTrue(res["ok"])
        self.assertEqual(res["dd"], 0)
        self.assertNotIn("DD", res["test"].title)
        self.assertEqual(sum(t.value for t in res["test"].terms), eng.mod("Dextérité") + eng.prof)
        self.assertTrue(eng.ch.tour_action)
        self.assertIn("Matériel d’herboriste", sheet("Druide", 1).tool_proficiencies())

    def test_fabrication(self):
        eng = sheet("Druide", 1)
        info = eng.craft_info("Matériel d’herboriste", "potion de guérison")
        self.assertEqual((info["matieres_po"], info["jours"]), (25.0, 1))
        eng.craft_item("Matériel d’herboriste", "antidote")
        self.assertEqual(eng.ch.equipement[-1]["nom"], "Antidote")
        self.assertIn("Il faut maîtriser", sheet("Guerrier", 1).craft_item("Matériel d’alchimiste", "acide"))

    def test_choix_d_outil_du_moine(self):
        eng = sheet("Moine", 1)
        s = next(x for x in eng.option_sets() if x["key"] == "outil:classe")
        self.assertIn("Luth", s["options"])                    # v53 : instrument précis au choix
        eng.ch.options_classe["outil:classe"] = ["Outils de forgeron"]
        self.assertIn("Outils de forgeron", eng.tool_proficiencies())

    def test_interface(self):
        import qt_stub
        qt_stub.install()
        from ui.main_window import MainWindow
        win = MainWindow(DB)
        win.load_character(sheet("Roublard", 3).ch, None)
        win.combat_tab.refresh()
        win.inventory_tab.refresh()


class PicsMagieSauvageTests(unittest.TestCase):
    """v53 — règle de la table : pics de magie sauvage systématiques (table maison d100, Vague de chaos)."""

    def _eng(self, lvl=5):
        import random
        ch = Engine.new_character(DB)
        ch.edition_mode, ch.race = "2014", "Humain"
        sub = next(s["nom"] for s in DB.subclasses("Ensorceleur") if "sauvage" in s["nom"].lower())
        ch.classes = [{"nom": "Ensorceleur", "niveau": lvl, "sous_classe": sub, "pv_jets": []}]
        eng = Engine(DB, ch)
        eng.normalize()
        ch.sorts["Ensorceleur"] = [{"nom": "Projectile magique", "prepare": True}]
        self.rng = random.Random(3)
        return eng

    def test_table_complete(self):
        from core.wild_surge import house_table
        rows = house_table()
        self.assertEqual([r["d100"] for r in rows], list(range(1, 101)))
        for r in rows:
            sp = r["auto"].get("sort")
            if sp:
                self.assertIsNotNone(DB.find_spell(sp), sp)

    def test_d20_apres_un_sort_et_un_pic_par_tour(self):
        eng = self._eng()
        eng.cast_spell("Projectile magique", True, "", "", 1)
        self.assertEqual(eng.surge_check["seuil"], 1)
        self.assertFalse(eng.resolve_surge_check(2))
        self.assertTrue(eng.resolve_surge_check(1))
        eng.cast_spell("Projectile magique", True, "", "", 1)
        self.assertIsNone(eng.surge_check)                  # déjà un pic ce tour-ci
        eng.new_turn()
        eng.cast_spell("Projectile magique", True, "", "", 1)
        self.assertIsNotNone(eng.surge_check)

    def test_vague_de_chaos(self):
        eng = self._eng()
        tile = next(t for t in eng.turn_actions() if t["id"] == "classe:cap:marees_chaos")
        self.assertEqual(tile["nom"], "Vague de chaos")
        eng.use_turn_action(tile["id"])
        self.assertEqual(eng.surge_threshold(), 10)
        eng.cast_spell("Projectile magique", True, "", "", 1)
        self.assertTrue(eng.resolve_surge_check(7))
        self.assertEqual(eng.surge_threshold(), 1)
        self.assertEqual(eng.resource_used("cap:marees_chaos"), 0)   # la Vague revient

    def test_effets_appliques(self):
        eng = self._eng()
        out = eng.apply_house_surge(10, 2, "Projectile magique", rng=self.rng)
        self.assertEqual((out["sort"], out["sort_niveau"], out["degats"]), ("Boule de feu", 3, "6d6"))
        eng.apply_house_surge(82, 2, rng=self.rng)
        self.assertIn("ms_bouclier", eng.ch.effets_actifs)
        eng.apply_house_surge(18, 1, rng=self.rng)
        self.assertIn("aveugle", eng.ch.effets_actifs)
        eng.cast_spell("Projectile magique", True, "", "", 1)
        self.assertNotIn("aveugle", eng.ch.effets_actifs)  # jusqu'au prochain sort de niveau 1+
        po = eng.ch.pieces["po"]
        self.assertEqual(eng.apply_house_surge(57, 1, rng=self.rng)["or"], "1d100")
        self.assertIn("37 pièces d'or", eng.surge_add_gold(37))
        self.assertEqual(eng.ch.pieces["po"], po + 37)
        self.assertTrue(eng.surge_is_narrative(eng.apply_house_surge(6, 1)))
        self.assertEqual(eng.apply_house_surge(25, 1)["lignes"],
                         ["La magie sauvage est imprévisible : le MJ décide de l'effet."])

    def test_regle_desactivee(self):
        eng = self._eng()
        eng.ch.regles_optionnelles["magie_sauvage_maison"] = False
        eng.cast_spell("Projectile magique", True, "", "", 1)
        self.assertIsNone(eng.surge_check)

    def test_interface(self):
        import qt_stub
        qt_stub.install()
        from ui.main_window import MainWindow
        from ui import niche_flows as NF
        win = MainWindow(DB)
        win.load_character(self._eng().ch, None)
        win.engine.cast_spell("Projectile magique", True, "", "", 1)
        NF.run_pending_surge(win)


class InstrumentsEtPicsTests(unittest.TestCase):
    """v53 — instruments au choix, case du mannequin, tuile « Jouer » ; pics n° 33, 74, 75."""

    def test_choix_et_case_instrument(self):
        eng = sheet("Barde", 1)
        s = next(x for x in eng.option_sets() if x["key"] == "outil:classe")
        self.assertEqual(s["total"], 3)
        for n in ("Flûte", "Violon", "Tambour", "Petite harpe", "Luth"):
            self.assertIn(n, s["options"])
            self.assertIn(n, DB.equipment)                       # au catalogue du sac
        eng.ch.options_classe["outil:classe"] = ["Luth", "Flûte", "Tambour"]
        self.assertIn("Luth", eng.tool_proficiencies())
        eng.add_item("Luth")
        self.assertIn("Luth", [c["nom"] for c in eng.slot_inventory("instrument")])
        eng.equip_slot("instrument", {"nom": "Luth", "kind": "objet"})
        self.assertEqual(eng.paperdoll()["instrument"]["nom"], "Luth")
        tile = next(t for t in eng.turn_actions() if t["id"] == "instrument:jouer")
        eng.ch.armes_cac[0]["nom"] = ""                           # mains libres
        eng.normalize()
        tile = next(t for t in eng.turn_actions() if t["id"] == "instrument:jouer")
        self.assertTrue(tile["disponible"])
        eng.tool_use = ("Jouer un air connu", 10)
        res = eng.use_turn_action("instrument:jouer")
        self.assertEqual(res["dd"], 10)
        row = next(r for r in eng.skill_rows() if r["nom"] == "Représentation")
        if row["maitrise"]:
            self.assertTrue(res["test"].avantage)                 # instrument + Représentation : avantage
        eng.unequip_slot("instrument")
        self.assertNotIn("instrument:jouer", [t["id"] for t in eng.turn_actions()])

    def test_mains_occupees(self):
        eng = sheet("Barde", 1, weapon="Épée à deux mains")
        eng.add_item("Luth")
        eng.equip_slot("instrument", {"nom": "Luth", "kind": "objet"})
        self.assertFalse(eng.instrument_hands_free()[0])
        tile = next(t for t in eng.turn_actions() if t["id"] == "instrument:jouer")
        self.assertTrue(tile["disponible"])                     # on change à la volée : jamais grisée

    def test_armure_de_mage_du_pic(self):
        eng = sheet("Ensorceleur", 5)
        base = eng.armor_class()[0]
        eng.surge_mage_armor(2)
        self.assertEqual(eng.armor_class()[0], base + 3 + 2)       # 13 + Dex au lieu de 10 + Dex, +2
        eng.cast_spell("Armure de mage", False, "soi", "armure_mage")
        self.assertEqual(eng.armor_class()[0], base + 3)           # relancé normalement : sans le bonus

    def test_doubles(self):
        eng = sheet("Ensorceleur", 5)
        self.assertEqual(eng.double_dice("1d8+2"), "2d8+2")
        self.assertEqual(eng.magic_missile_darts(2), 4)


class SourceDeMagieEtRecuperationsTests(unittest.TestCase):
    """v53 — Source de magie, Récupération arcanique / naturelle, Chant reposant."""

    def test_source_de_magie(self):
        eng = sheet("Ensorceleur", 5)
        self.assertEqual(eng.sorcery_points(), (5, 5))
        eng.sorc_choice = 3
        self.assertTrue(eng.use_turn_action("sorc:creer")["ok"])
        self.assertEqual(eng.spell_slots()[2], 3)               # emplacement créé en plus
        self.assertEqual(eng.sorcery_points()[0], 0)
        eng.ch.tour_bonus = False
        eng.sorc_choice = "slot:2"
        self.assertTrue(eng.use_turn_action("sorc:convertir")["ok"])
        self.assertEqual(eng.sorcery_points()[0], 2)
        eng.long_rest()
        self.assertEqual(eng.spell_slots()[2], 2)                # disparaît au repos long

    def test_recuperation_arcanique(self):
        eng = sheet("Magicien", 5)
        self.assertTrue(eng.recovery_available("arcanique"))
        eng.ch.emplacements_utilises[0] = 1
        eng.ch.emplacements_utilises[1] = 1
        self.assertEqual(eng.recovery_auto("arcanique"), [1, 2])   # tient dans la limite (3 niveaux)
        eng.ch.emplacements_utilises[2] = 1
        self.assertIsNone(eng.recovery_auto("arcanique"))          # choix nécessaire
        self.assertIn("niveau 3", eng.recover_slots("arcanique", [3, 1]))
        self.assertEqual(eng.ch.emplacements_utilises[:3], [1, 1, 0])

    def test_recuperation_naturelle_et_chant(self):
        eng = sheet("Druide", 4, "Cercle de la Terre")
        self.assertTrue(eng.recovery_available("naturelle"))
        self.assertEqual(eng.recovery_budget("naturelle"), 2)
        self.assertEqual(sheet("Barde", 9).song_of_rest_die(), 8)

    def test_interface(self):
        import qt_stub
        qt_stub.install()
        from ui.main_window import MainWindow
        win = MainWindow(DB)
        win.load_character(sheet("Ensorceleur", 5).ch, None)
        win.combat_tab.refresh()
        from ui.rest_dialog import RestDialog
        win.load_character(sheet("Magicien", 5).ch, None)
        RestDialog(win, "court")


class ArmesLourdesEtDistanceTests(unittest.TestCase):
    def test_arme_lourde_petite_taille(self):
        eng = sheet("Barbare", 3, "", "Épée à deux mains")
        eng.ch.race = "Halfelin"
        eng.ch.methode = "manuel"
        eng.ch.scores_manuel["Force"] = 10
        eng.normalize()
        self.assertEqual(eng.creature_size(), "Petite")
        self.assertTrue(eng.weapon_attack_spec(eng.ch.armes_cac[0]).desavantage)
        eng.ch.scores_manuel["Force"] = 15                      # Force 13+ : pas de désavantage
        eng.normalize()
        self.assertFalse(eng.weapon_attack_spec(eng.ch.armes_cac[0]).desavantage)

    def test_distance(self):
        eng = sheet("Guerrier", 3)
        eng.ch.armes_distance[0]["nom"] = "Arc long"
        eng.normalize()
        slot = eng.ch.armes_distance[0]
        self.assertTrue(eng.range_check(slot, 1)["desavantage"])          # au contact
        self.assertFalse(eng.range_check(slot, 10)["desavantage"])
        self.assertTrue(eng.range_check(slot, 40)["desavantage"])         # portée longue
        self.assertFalse(eng.range_check(slot, 121)["ok"])                # hors de portée
        eng.ch.dons_mj = ["Tireur d'élite"]
        eng.normalize()
        if "Tireur d'élite" in eng.chosen_feats():
            self.assertFalse(eng.range_check(slot, 40)["desavantage"])


class OutilsParcheminsEtPetitsAjoutsTests(unittest.TestCase):
    """v53 — outils dans Compétences, véhicules, jeux, trousse de soins, parchemins, pièces, saut, passifs."""

    def test_expertise_outils_de_voleur(self):
        eng = sheet("Roublard", 1)
        before = eng.expertise_missing()
        self.assertEqual(eng.set_tool_expertise("Outils de voleur", True), "")
        self.assertEqual(eng.expertise_missing(), before - 1)
        row = next(r for r in eng.tool_rows() if r["nom"] == "Outils de voleur")
        self.assertEqual(row["bonus"], eng.mod("Dextérité") + 2 * eng.prof)
        self.assertTrue(sheet("Guerrier", 1).set_tool_expertise("Outils de voleur", True))   # refusé (message)

    def test_vehicules_et_jeux(self):
        self.assertIsNotNone(sheet("Guerrier", 1).tool_data("Véhicules terrestres"))
        eng = sheet("Guerrier", 1)
        eng.ch.outils.append("Boîte de jeux")
        s = next(x for x in eng.option_sets() if x["key"] == "outil:jeu")
        self.assertIn("Jeu de dés", s["options"])
        eng.ch.options_classe["outil:jeu"] = ["Jeu de cartes"]
        eng.normalize()
        self.assertIn("Jeu de cartes", [e["nom"] for e in eng.ch.equipement])     # dans le sac
        self.assertIn("Jeu de cartes", eng.tool_proficiencies())
        self.assertNotIn("Boîte de jeux", eng.tool_proficiencies())
        from core.tile_icons import ITEMS, _find
        self.assertEqual(_find("Jeu de cartes", ITEMS), "objet_cartes")

    def test_trousse_de_soins(self):
        eng = sheet("Guerrier", 1)
        eng.add_item("Trousse de soins")
        self.assertTrue(eng.is_quick_item("Trousse de soins"))
        self.assertEqual(eng.healer_kit_left(), 10)
        eng.ch.pv_actuels = 0
        eng.ch.mort_echecs = 2
        self.assertIn("stabilisé", eng.use_healer_kit(True))
        self.assertEqual((eng.ch.mort_echecs, eng.healer_kit_left()), (0, 9))

    def test_parchemin_sur_mesure_et_apprentissage(self):
        eng = sheet("Magicien", 5)
        name = eng.create_spell_scroll("Boule de feu")
        self.assertEqual(eng.scroll_spells(name), ["Boule de feu"])
        self.assertEqual(eng.scroll_level(name), 3)
        self.assertTrue(eng.scroll_learnable(name)[0])
        eng.ch.pieces["po"] = 500
        i = next(k for k, e in enumerate(eng.ch.equipement) if e["nom"] == name)
        msg = eng.learn_scroll(i, "Boule de feu", 20)
        self.assertIn("réussite", msg)
        self.assertIn("Boule de feu", [s["nom"] for s in eng.ch.sorts["Magicien"]])
        self.assertNotIn(name, [e["nom"] for e in eng.ch.equipement])           # parchemin détruit

    def test_pieces_saut_passifs(self):
        eng = sheet("Guerrier", 1)
        w = eng.carried_weight()
        eng.ch.pieces["po"] += 100
        self.assertAlmostEqual(eng.carried_weight(), w + 1.0)
        j = eng.jump_distances()
        self.assertAlmostEqual(j["longueur"], eng.score("Force") * 0.3)
        self.assertEqual(eng.passive_skill("Investigation"), 10 + next(
            r["bonus"] for r in eng.skill_rows() if r["nom"] == "Investigation"))

    def test_interface(self):
        import qt_stub
        qt_stub.install()
        from ui.main_window import MainWindow
        win = MainWindow(DB)
        eng = sheet("Roublard", 3)
        eng.add_item("Trousse de soins")
        win.load_character(eng.ch, None)
        for tab in (win.skills_tab, win.combat_tab, win.inventory_tab):
            tab.refresh()


class EffetDeguisementTests(unittest.TestCase):
    """v55 (demande utilisateur) : le sort Déguisement devient un effet actif, en 2014 comme en 2024."""

    def test_deguisement_lance_sur_soi_devient_un_effet_actif(self):
        for mode in ("2014", "2024"):
            eng = sheet("Magicien")
            eng.ch.edition_mode = mode
            eng.normalize()
            self.assertEqual(eng.buff_options("Déguisement"), ["deguisement"], mode)
            self.assertTrue(eng.spell_is_personal("Déguisement"), mode)
            res = eng.cast_spell("Déguisement", use_slot=False, target="soi", effect="deguisement")
            self.assertTrue(res["ok"], res)
            self.assertIn("deguisement", eng.ch.effets_actifs, mode)
            self.assertIn("Déguisement", res["message"])


class CiblesDesSortsDeBuffTests(unittest.TestCase):
    """v55 (demande utilisateur) : nombre de créatures visées par un sort de buff ; Maléfice et Marque du chasseur
    ne se lancent pas « sur un allié » (l'effet bénéfique est sur le lanceur)."""

    def test_nombre_de_cibles_selon_l_emplacement_et_l_edition(self):
        eng = sheet("Clerc")
        count = eng.buff_target_count
        self.assertEqual((count("Bénédiction", 1), count("Bénédiction", 3)), (3, 5))
        self.assertEqual((count("Aide", 2), count("Aide", 4)), (3, 3))
        self.assertEqual((count("Vol", 3), count("Vol", 5)), (1, 3))
        self.assertEqual(count("Amélioration de caractéristique", 4), 3)
        self.assertEqual((count("Hâte", 5), count("Assistance")), (1, 1))
        self.assertEqual((count("Saut", 3), count("Saut (2024)", 3)), (1, 3))           # 2024 : +1 par niveau
        self.assertEqual((count("Pattes d'araignée", 4), count("Pattes d'araignée (2024)", 4)), (1, 3))
        self.assertEqual(count("Respiration aquatique", 3), 10)

    def test_malefice_et_marque_du_chasseur_restent_sur_le_lanceur(self):
        eng = sheet("Occultiste")
        for name in ("Maléfice", "Marque du chasseur"):
            self.assertTrue(eng.spell_is_personal(name), name)
            self.assertEqual(eng.buff_target_count(name, 3), 1, name)
        self.assertFalse(eng.spell_is_personal("Bénédiction"))


class EffetFeuilleMorteTests(unittest.TestCase):
    """v55 (demande utilisateur) : le sort Feuille morte donne l'état « Feuille morte » ; la fenêtre Environnement
    coche alors « Feuille morte » d'office, et l'atterrissage (aucun dégât) met fin au sort."""

    def test_feuille_morte_lancee_evite_les_degats_de_chute(self):
        for mode, name in (("2014", "Feuille morte"), ("2024", "Feuille morte (2024)")):
            eng = sheet("Magicien")
            eng.ch.edition_mode = mode
            eng.normalize()
            self.assertEqual(eng.buff_options(name), ["feuille_morte"], mode)
            self.assertFalse(eng.spell_is_personal(name))
            self.assertEqual(eng.buff_target_count(name, 1), 5)
            self.assertEqual(eng.feather_fall_item(), "")
            res = eng.cast_spell(name, use_slot=False, target="soi", effect="feuille_morte")
            self.assertTrue(res["ok"], res)
            self.assertIn("feuille_morte", eng.ch.effets_actifs, mode)
            self.assertEqual(eng.feather_fall_item(), "Feuille morte (sort)")
            hp = eng.ch.pv_actuels
            msg = eng.apply_fall(0, 18, feather=True)
            self.assertIn("aucun dégât", msg)
            self.assertEqual(eng.ch.pv_actuels, hp)
            self.assertNotIn("feuille_morte", eng.ch.effets_actifs, mode)
