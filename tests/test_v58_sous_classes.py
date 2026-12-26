"""v58 — vérification des sous-classes : sorts toujours préparés, utilisations, récupérations et dés (2014 / 2024)."""
import unittest

from core.class_tiles import TILES
from core.data_loader import Database
from core.engine import Engine

DB = Database("data")


def hero(cls, lvl, sub, ed=2014, **scores):
    ch = Engine.new_character(DB)
    ch.edition_mode = str(ed)
    ch.classes = [{"nom": cls, "niveau": lvl, "sous_classe": sub, "pv_jets": [], "edition": ed}]
    e = Engine(DB, ch)
    e.normalize()
    for k, v in scores.items():
        ch.scores_achat[k] = v
    ch.pv_actuels = e.hp_max()
    return Engine(DB, ch)


def acts(e):
    return {a["id"].replace("cap:", ""): a for a in e.class_actions()}


def tracks(e):
    return {t["key"].replace("cap:", ""): t for t in e.resource_trackers()}


class TraitsEspeceTests(unittest.TestCase):
    """v72 : traits d'espèce — JS imposés, tuiles à deux options, armes naturelles, réactions qui réduisent les dégâts."""
    def of(self, race, lvl=6, pick=None, cls="Guerrier", sub="Champion"):
        e = hero(cls, lvl, sub, 2014, Constitution=16, Charisme=16)
        e.ch.race = race
        if pick:
            e.ch.options_classe["espece:ascendance_gigante"] = [pick]
        return e, {a["id"].split(":", 2)[-1]: a for a in e.class_actions() if a.get("origine") == "race"}

    def test_js(self):
        for race, tile, carac in (("Léonin", "rugissement-intimidant", "Sagesse"), ("Kender", "provocation", "Sagesse"),
                                  ("Aasimar déchu", "voile-necrotique", "Charisme")):
            e, a = self.of(race)
            save = e.action_save(a[tile], "")
            self.assertEqual((save["carac"], save["dd"]), (carac, 8 + e.prof + e.mod("Constitution" if race == "Léonin" else "Charisme")), race)
            self.assertTrue(save["echec"])

    def test_deux_options(self):
        e, a = self.of("Myconide éveillé", 11)
        self.assertEqual((a["spores-pacifiantes-ou-toxiques"]["degats"], a["spores-pacifiantes-ou-toxiques:pacifiantes"]["degats"]),
                         ("3d6", ""))
        self.assertTrue(e.use_class_action("race:myconide-eveille:spores-pacifiantes-ou-toxiques:pacifiantes")["ok"])
        key = "race:myconide-eveille:spores-pacifiantes-ou-toxiques"
        self.assertEqual(e.resource_used(key), 1)         # une seule réserve pour les deux
        self.assertEqual([t["key"] for t in e.race_action_trackers()].count(key), 1)
        e, a = self.of("Drakéide métallique")
        self.assertEqual({x["js_race"]["carac"] for k, x in a.items() if k.startswith("arme-de-souffle-metallique")},
                         {"Constitution", "Force"})

    def test_types_d_action(self):
        self.assertEqual(self.of("Drakéide diamantin")[1]["vol-gemme"]["type"], "Action bonus")
        self.assertEqual(self.of("Aasimar fléau")[1]["consomption-radiante"]["type"], "Action")
        e, a = self.of("Goliath (2024)", pick="Endurance de la pierre (géants des pierres)")
        self.assertNotIn("ascendance-gigante", a)
        stone = a["endurance-de-la-pierre-geants-des-pierres"]
        self.assertEqual((stone["type"], stone["degats"]), ("Réaction", "1d12+3"))

    def test_reduire_les_degats(self):
        for race in ("Goliath", "Hadozi"):
            e, _a = self.of(race)
            opt = next(o for o in e.defense_options("degats") if o["key"].startswith("race:"))
            self.assertEqual(opt["effet"], "reduction")
            got = e.use_defense(opt)
            self.assertTrue(got["ok"] and got["reduction"] > 0, got)
            self.assertEqual(e.defense_options("degats"), [])   # réaction dépensée

    def test_etats_et_attaques(self):
        e, a = self.of("Minotaure")
        got = e.use_class_action("race:minotaure:ruee-cornue")
        self.assertIsNotNone(got["attaque"])
        self.assertTrue(got["degats"].formula.startswith("1d6"))
        e, a = self.of("Minotaure")
        e.ch.armes_cac = [{"nom": "Épée longue"}]
        opts = e.on_hit_options(e.ch.armes_cac[0])
        key = "race:minotaure:cornes-martelantes"
        self.assertIn(key, [o["key"] for o in opts])
        e.apply_on_hit(opts, [key])
        self.assertEqual((e.last_on_hit_saves[0]["carac"], e.last_on_hit_saves[0]["echec"]), ("Force", "repoussée de 3 m"))
        self.assertTrue(e.ch.tour_bonus)                 # une seule action bonus par tour
        self.assertNotIn(key, [o["key"] for o in e.on_hit_options(e.ch.armes_cac[0])])
        e, a = self.of("Tortle")
        ca = e.armor_class()[0]
        e.use_class_action("race:tortle:defense-de-carapace")
        self.assertEqual((e.armor_class()[0], e.speed()), (ca + 4, 0))
        e, a = self.of("Firbolg")
        e.use_class_action("race:firbolg:pas-invisible")
        self.assertEqual(e.effect_rounds("invisibilite_sort"), 1)
        self.assertEqual({t["nom"] for t in self.of("Gobelin")[0].class_actions() if t["id"].startswith("ruse_")},
                         {"Fuite agile : Se désengager", "Fuite agile : Se cacher"})


class DonsV72Tests(unittest.TestCase):
    """v72 : dons — cases manquantes, JS imposés, réactions défensives, états appliqués."""
    def of(self, feat, ed=2014, **scores):
        e = hero("Guerrier", 12, "Champion", ed, **scores)
        e.ch.ameliorations["mj|" + feat] = {"mode": "don", "don": feat, "don_carac": "", "a1": "", "a2": ""}
        e.ch.dons_mj = [feat]
        e.ch.armes_cac = [{"nom": "Épée longue"}]
        self.assertIn(feat, e.chosen_feats())
        return e, {a["id"]: a for a in e.class_actions() if a["id"].startswith("don")}

    def test_js(self):
        for feat, ed, tile, carac, ok, dice in (
                ("Télékinésiste", 2014, "don_telekinesie", "Force", "aucun", ""),
                ("Télékinésiste (2024)", 2024, "don_telekinesie", "Force", "aucun", ""),
                ("Don des dragons diamantins", 2014, "don_mj_don_des_dragons_diamantins", "Force", "moitie", "2d8"),
                ("Fureur du géant du givre", 2014, "don_mj_fureur_du_geant_du_givre", "Constitution", "aucun", "1d8+4"),
                ("Braises du géant du feu", 2014, "don_mj_braises_du_geant_du_feu", "Dextérité", "moitie", "1d8+4"),
                ("Maître des poisons", 2014, "don_poison", "Constitution", "aucun", "2d8")):
            e, acts = self.of(feat, ed)
            save = e.action_save(acts[tile], "")
            self.assertEqual((save["carac"], save["succes"], acts[tile]["formule"]), (carac, ok, dice), feat)
            self.assertTrue(e.use_class_action(tile)["ok"], feat)
        self.assertEqual(save["dd"], 14)                 # Maître des poisons : DD fixe

    def test_au_toucher(self):
        for feat, ed, key in (("Expert de la charge (2024)", 2024, "don_charge_2024"), ("Dévot de Keranos", 2014, "don_mj_devot_de_keranos"),
                              ("Chevalier de l'Épée", 2014, "don_mj_chevalier_de_l_epee"),
                              ("Maître des boucliers (2024)", 2024, "don_bouclier")):
            e, _acts = self.of(feat, ed)
            self.assertIn(key, [o["key"] for o in e.on_hit_options(e.ch.armes_cac[0])], feat)
        e.apply_on_hit(e.on_hit_options(e.ch.armes_cac[0]), ["don_bouclier_pousse"])
        self.assertEqual(e.last_on_hit_saves[0]["echec"], "repoussée de 1,50 m")

    def test_reactions_defensives(self):
        for feat, stage, effet in (("Deuxième chance", "attaque", "relance"), ("Don des dragons métalliques", "attaque", "ca"),
                                   ("Ruse du géant des nuages", "degats", "moitie"), ("Bénédiction de résilience", "degats", "moitie")):
            e, _acts = self.of(feat)
            opt = next(o for o in e.defense_options(stage) if o["key"].startswith("don_mj_"))
            self.assertEqual(opt["effet"], effet, feat)
            self.assertTrue(e.use_defense(opt)["ok"])
            self.assertEqual(e.defense_options(stage), [])

    def test_etats(self):
        e, _acts = self.of("Dévot de Karametra")
        ca = e.armor_class()[0]
        e.use_class_action("don_mj_devot_de_karametra")
        self.assertEqual(e.armor_class()[0], ca + 1)
        e, _acts = self.of("Disciple d’Érébos")
        e.use_class_action("don_erebos")
        self.assertEqual(e.ch.pv_temporaires, 12)
        e, _acts = self.of("Expert de la charge")
        got = e.use_class_action("don_charge")
        self.assertTrue(got["attaque"] and ": +5" in got["degats"].note, got)

    def test_precision_elfique(self):
        from core import dice as D
        e, _acts = self.of("Précision elfique")
        spec = lambda stat, mode: e.prepare_d20_spec(D.RollSpec("Attaque", "attaque", [D.Term("Modificateur de " + stat, 3)], mode))
        self.assertEqual(len(D.roll_d20(spec("Dextérité", "avantage")).d20s), 3)
        self.assertEqual(len(D.roll_d20(spec("Dextérité", "")).d20s), 1)
        self.assertEqual(len(D.roll_d20(spec("Force", "avantage")).d20s), 2)

    def test_rappels_de_reaction(self):
        keys = lambda f, ed: [r["cle"] for r in self.of(f, ed)[0].reactions()]
        self.assertIn("don:Lanceur de sorts", keys("Lanceur de sorts", 2014))
        self.assertIn("don:Maître d'hast", keys("Maître d'hast", 2024))
        self.assertNotIn("don:Tueur de mages (2024)", keys("Tueur de mages (2024)", 2024))


class ZeroPVTests(unittest.TestCase):
    """v72 : à 0 PV tout est grisé, sauf ce qui sert justement à se relever."""
    def down(self, cls, lvl, sub, ed=2014, race="", rage=False):
        e = hero(cls, lvl, sub, ed, Charisme=16)
        if race:
            e.ch.race = race
        e.ch.pv_actuels = e.hp_max()
        if rage:
            self.assertTrue(e.use_class_action("rage")["ok"])
        e.take_damage(e.hp_max() + e.ch.pv_temporaires, "force")
        self.assertEqual(e.ch.pv_actuels, 0)
        return e

    def free(self, e):
        return [t["id"] for t in e.turn_actions() if t["disponible"] and not t["id"].startswith("inspiration:")]

    def test_se_relever(self):
        for cls, lvl, sub, ed, tile, hp in (
                ("Occultiste", 14, "Le Céleste", 2014, "vengeance_ardente", "moitie"),
                ("Occultiste", 14, "Protecteur Céleste", 2024, "vengeance_aveuglante", "moitie"),
                ("Moine", 11, "Voie de la longue mort", 2014, "maitrise_mort", 1),
                ("Paladin", 15, "Serment des anciens", 2014, "sentinelle_immortelle_2014", 1),
                ("Paladin", 15, "Serment des anciens", 2024, "sentinelle_immortelle", 46),
                ("Druide", 14, "Cercle des Fournaises", 2014, "renaissance_flamboyante", "moitie")):
            with self.subTest(sub, ed=ed):
                e = self.down(cls, lvl, sub, ed)
                if cls == "Druide":                       # v85 : l'esprit du feu sauvage doit être là
                    e.menagerie_add("esprit_feu_sauvage")
                self.assertEqual(self.free(e), ["classe:cap:" + tile])
                self.assertTrue(e.use_turn_action("classe:cap:" + tile)["ok"])
                self.assertEqual(e.ch.pv_actuels, e.hp_max() // 2 if hp == "moitie" else hp)
                self.assertFalse({"inconscient", "a_terre"} & set(e.ch.effets_actifs))

    def test_endurance_implacable(self):
        for race in ("Demi-orque", "Orc (2024)"):
            e = self.down("Guerrier", 5, "Champion", 2014, race)
            tile = next(iter(self.free(e)))
            self.assertTrue(tile.endswith(":endurance-implacable"))
            self.assertTrue(e.use_turn_action(tile)["ok"])
            self.assertEqual(e.ch.pv_actuels, 1)
            e.take_damage(5, "force")
            self.assertEqual(self.free(e), [])            # une fois par repos long

    def test_js_pour_rester_debout(self):
        for ed, hp in ((2014, 1), (2024, 22)):
            e = self.down("Barbare", 11, "Voie du berserker", ed, rage=True)
            self.assertEqual(e.zero_save("cap:rage_implacable"), {"carac": "Constitution", "dd": 10})
            e.zero_save_total = 10
            self.assertTrue(e.use_turn_action("classe:cap:rage_implacable")["ok"])
            self.assertEqual(e.ch.pv_actuels, hp)
            e.take_damage(hp, "force")
            self.assertEqual(e.zero_save("cap:rage_implacable")["dd"], 15)
            e.zero_save_total = 14
            e.use_turn_action("classe:cap:rage_implacable")
            self.assertEqual((e.ch.pv_actuels, self.free(e)), (0, []))   # raté : pas de second essai pour cette chute
        e = self.down("Ensorceleur", 3, "Magie des ombres")
        self.assertEqual(e.zero_save("cap:force_tombe"), {"carac": "Charisme", "dd": 5 + e.hp_max()})

    def test_mort_ou_stabilise(self):
        e = self.down("Guerrier", 5, "Champion", 2014, "Demi-orque")
        e.ch.stabilise = True
        self.assertEqual(self.free(e), [])
        e.ch.stabilise, e.ch.mort_echecs = False, 3
        self.assertEqual(self.free(e), [])

    def test_rage_au_dela_de_la_mort(self):
        e = self.down("Barbare", 14, "Voie du zélote", rage=True)
        self.assertNotIn("inconscient", e.ch.effets_actifs)
        self.assertGreater(len(self.free(e)), 5)
        self.assertEqual(self.free(self.down("Barbare", 14, "Voie du zélote")), [])


class DoublonsTests(unittest.TestCase):
    """Une aptitude, une tuile : pas deux traductions, ni la version 2014 à côté de celle de 2024."""
    def test_une_seule_tuile(self):
        for cls, lvl, sub, ed, garde, retire in (
                ("Moine", 6, "Voie de l'âme solaire", 2014, "vague_brulante", "frappe_arc_ardent"),
                ("Moine", 3, "Voie de l'âme solaire", 2014, "rayon_soleil", "trait_solaire"),
                ("Ensorceleur", 14, "Magie des ombres", 2014, "traverser_ombres", "pas_ombre"),
                ("Ensorceleur", 1, "Sorcellerie des tempêtes", 2014, "magie_tumultueuse", "magie_tempetueuse"),
                ("Roublard", 3, "Enquêteur", 2014, "sagacite_combat", "combat_perspicace"),
                ("Magicien", 2, "École d'invocation", 2014, "menue_invocation", "conjuration_mineure"),
                ("Paladin", 15, "Serment des anciens", 2014, "sentinelle_immortelle_2014", "sentinelle_immortelle"),
                ("Paladin", 15, "Serment des anciens", 2024, "sentinelle_immortelle", "sentinelle_immortelle_2014"),
                ("Roublard", 17, "Escroc arcanique", 2014, "voleur_sort", "voleur_sort_2024"),
                ("Roublard", 17, "Escroc arcanique", 2024, "voleur_sort_2024", "voleur_sort")):
            with self.subTest(sub, ed=ed, lvl=lvl):
                got = acts(hero(cls, lvl, sub, ed))
                self.assertIn(garde, got)
                self.assertNotIn(retire, got)

    def test_niveaux_et_portees(self):
        self.assertIn("obstination_fanatique", acts(hero("Barbare", 6, "Voie du Zélote")))
        vow = [a for k, a in acts(hero("Paladin", 3, "Serment de vengeance", 2024)).items() if "voeu" in k]
        self.assertEqual([(a["id"], a["type"]) for a in vow], [("conduit:voeu-d-hostilite", "Spécial")])

    def test_rayons_et_attaque_du_ki_lancent_une_attaque(self):
        e = hero("Moine", 6, "Voie de l'âme solaire", Sagesse=16, **{"Dextérité": 16})
        for tile, strikes in (("cap:rayon_soleil", 1), ("cap:rayons_supplementaires", 2)):
            with self.subTest(tile):
                got = e.use_class_action(tile)
                self.assertTrue(got["ok"], got)
                self.assertIsNotNone(got["attaque"])
                self.assertEqual((got["frappes"], got["lancer_maintenant"], got["degats"].damage_type), (strikes, False, "radiant"))

    def test_textes_2024(self):
        """Une tuile 2024 dit quoi faire : jamais la phrase d'ambiance qui ouvre l'aptitude dans le livre."""
        flavour = ("Vous pouvez faire appel", "Vous avez la capacité", "Votre patron", "Vous obtenez", "Votre maîtrise", "Vous apprenez",
                   "Vous avez appris", "Vous avez maîtrisé", "Vous acquérez", "Vous avez créé", "Votre lien", "Vous invoquez",
                   "Vous pouvez puiser", "Vous pouvez libérer", "Vous pouvez manipuler", "Vous pouvez vous renforcer",
                   "Vous pouvez renforcer", "La magie de", "Votre concentration surnaturelle", "Vous pouvez transformer",
                   "Vous pouvez utiliser votre esprit", "Vous pouvez former", "Chaque fois que vous terminez")
        for cls in ("Barbare", "Barde", "Clerc", "Druide", "Ensorceleur", "Guerrier", "Magicien", "Moine", "Occultiste", "Paladin",
                    "Rôdeur", "Roublard"):
            for sub in [s["nom"] for s in hero(cls, 1, "", 2024).db.subclasses(cls) if str(s.get("edition", "")) == "2024"]:
                for k, a in acts(hero(cls, 20, sub, 2024)).items():
                    if a.get("origine_cap"):
                        with self.subTest(sub, tuile=k):
                            self.assertFalse(a["description"].startswith(flavour), a["description"])

    def test_embruns_et_tentacule(self):
        for cls, lvl, sub, ed, first, then in (("Druide", 6, "Cercle des Mers", 2024, "courroux_mers", "courroux_mers_embruns"),
                                               ("Occultiste", 3, "L'Insondable", 2014, "tentacule_profondeurs", "tentacule_frappe")):
            with self.subTest(sub):
                e = hero(cls, lvl, sub, ed, Sagesse=16)
                self.assertFalse(acts(e)[then]["disponible"])
                e.use_class_action("cap:" + first)
                spent = dict(e.ch.ressources_utilisees)
                self.assertTrue(acts(e)[then]["disponible"])
                e.use_class_action("cap:" + then)
                self.assertEqual({k: v for k, v in e.ch.ressources_utilisees.items() if v}, {k: v for k, v in spent.items() if v})
        pull = next(t for t in TILES if t["id"] == "cap:attraction_magnetique")
        self.assertIn("attirée de 7,50 m", pull["description"])   # v93 : la distance du texte


class SpellsTest(unittest.TestCase):
    def names(self, cls, lvl, sub):
        e = hero(cls, lvl, sub)
        return e.domain_spells(e.ch.classes[0])

    def test_serments_sans_sorts(self):
        self.assertEqual(self.names("Paladin", 5, "Parjure"),
                         ["Représailles infernales", "Blessure", "Couronne du dément", "Ténèbres"])
        self.assertEqual(self.names("Paladin", 17, "Serment de la Couronne")[-2:], ["Cercle de pouvoir", "Quête"])
        self.assertEqual(len(self.names("Paladin", 20, "Serment de la Couronne")), 10)

    def test_sorts_lunaires(self):
        self.assertEqual(self.names("Ensorceleur", 1, "Sorcellerie lunaire"),
                         ["Flamme sacrée", "Bouclier", "Rayon empoisonné", "Couleurs dansantes"])
        self.assertEqual(len(self.names("Ensorceleur", 9, "Sorcellerie lunaire")), 16)

    def test_listes_corrigees(self):
        from core.subclass_fixes import SPELL_FIXES, SPELL_LISTS
        for cls, sub, old, new in SPELL_FIXES:
            names = self.names(cls, 20, sub)
            self.assertIn(new, names, sub)
            self.assertNotIn(old, names, sub)
            self.assertEqual(len(names), 10, sub)
        for key, names in SPELL_LISTS.items():
            for n in names:
                self.assertTrue(DB.find_spell(n), (key, n))


class Rules2014Test(unittest.TestCase):
    def test_des(self):
        self.assertEqual(acts(hero("Barbare", 13, "Voie du géant"))["fendoir_elementaire"]["degats"], "1d6")
        self.assertEqual(acts(hero("Barbare", 14, "Voie du géant"))["fendoir_elementaire"]["degats"], "2d6")
        self.assertTrue(acts(hero("Druide", 9, "Cercle des Astres"))["forme_etoilee"]["degats"].startswith("1d8"))
        self.assertTrue(acts(hero("Druide", 10, "Cercle des Astres"))["forme_etoilee"]["degats"].startswith("2d8"))

    def test_utilisations(self):
        self.assertEqual(tracks(hero("Ensorceleur", 9, "Âme mécanique"))["retablir_equilibre"]["total"], 4)
        self.assertEqual(tracks(hero("Artificier", 17, "Armurier"))["attraction_magnetique"]["total"], 6)
        for cls, lvl, sub, key, n in [
                ("Paladin", 15, "Serment des Anciens", "sentinelle_immortelle_2014", 1),
                ("Paladin", 15, "Serment de la Gloire", "defense_glorieuse", 4),
                ("Barde", 14, "Collège de l'Éloquence", "inspiration_contagieuse", 4),
                ("Guerrier", 18, "Samouraï", "force_avant_mort", 1),
                ("Roublard", 17, "Bretteur", "maitre_duelliste", 1),
                ("Roublard", 17, "Arnaqueur arcanique", "voleur_sort", 1),
                ("Druide", 10, "Cercle des Fournaises", "flammes_cauterisantes", 4),
                ("Druide", 14, "Cercle des Fournaises", "renaissance_flamboyante", 1),
                ("Rôdeur", 15, "Gardien des nuées", "dispersion_essaim", 5),
                ("Rôdeur", 15, "Gardien de drake", "resistance_reflexe", 5),
                ("Ensorceleur", 6, "Sorcellerie lunaire", "faveurs_lunaires", 3),
                ("Occultiste", 10, "L'Insondable", "tentacules_agrippants", 1)]:
            with self.subTest(sub=sub, key=key):
                e = hero(cls, lvl, sub, Charisme=18)
                e.ch.scores_achat["Charisme"] = 18
                self.assertEqual(tracks(e)[key]["total"], max(1, e.mod("Charisme")) if n == 4 and
                                 cls in ("Paladin", "Barde") else n)
                self.assertIn(key, acts(e))
                nom = acts(e)[key]["nom"].split(" :")[0]
                tiles = [t for t in e.turn_actions() if t["nom"].split(" :")[0] == nom]
                self.assertEqual(len(tiles), 2 if key == "flammes_cauterisantes" else 1, [t["id"] for t in tiles])   # brûler ou soigner

    def test_sans_limite(self):
        self.assertNotIn("charme_instinctif", tracks(hero("Magicien", 6, "École d'Enchantement")))
        self.assertNotIn("ajustement_densite", tracks(hero("Magicien", 6, "Graviturgie")))

    def test_surtension(self):
        e = hero("Magicien", 6, "Magie de guerre", Intelligence=16)
        left = lambda: tracks(e)["surtension"]["total"] - e.resource_used("cap:surtension")
        self.assertGreater(tracks(e)["surtension"]["total"], 1)
        e.long_rest()
        self.assertEqual(left(), 1)
        self.assertTrue(e.use_class_action("cap:surtension_gain")["ok"])
        self.assertEqual(left(), 2)
        e.short_rest()
        self.assertEqual(left(), 2)
        e.set_resource_used("cap:surtension", tracks(e)["surtension"]["total"])
        e.short_rest()
        self.assertEqual(left(), 1)

    def test_carapace_1d4_repos(self):
        e = hero("Occultiste", 10, "Le Mort-vivant")
        self.assertTrue(e.use_class_action("cap:carapace_necrotique")["ok"])
        n = e.etat["carapace_repos"]
        for i in range(n):
            self.assertFalse(acts(e)["carapace_necrotique"]["disponible"])
            e.long_rest()
            e.new_round()
        self.assertTrue(acts(e)["carapace_necrotique"]["disponible"])

    def test_defense(self):
        e = hero("Paladin", 15, "Serment de la Gloire", Charisme=16)
        o = next(x for x in e.defense_options("attaque") if x["key"] == "cap:defense_glorieuse")
        self.assertEqual(o["valeur"], e.mod("Charisme"))
        self.assertEqual(e.use_defense(o)["ca"], e.mod("Charisme"))
        ally = hero("Paladin", 15, "Serment de la Gloire").use_turn_action("classe:cap:defense_glorieuse")
        self.assertTrue(ally["ok"], ally)                # la tuile sert aussi à protéger un allié
        goo = hero("Occultiste", 6, "Protecteur Grand Ancien", 2024)
        self.assertTrue(goo.use_turn_action("classe:cap:garde_entropique")["ok"])
        self.assertNotIn("cap:garde_entropique", [x["key"] for x in goo.defense_options("attaque")])
        e = hero("Rôdeur", 15, "Gardien des nuées")
        o = next(x for x in e.defense_options("degats") if x["key"] == "cap:dispersion_essaim")
        self.assertTrue(e.use_defense(o)["moitie"])


class Rules2024Test(unittest.TestCase):
    def test_utilisations(self):
        S, C, L = "Sagesse", "Charisme", "repos long"
        for cls, lvl, sub, key, ab, rec, kind in [
                ("Clerc", 3, "Domaine de la guerre", "pretre_guerre", S, "repos court", "Action bonus"),
                ("Clerc", 5, "Domaine de la lumière", "eclat_protecteur", S, L, "Réaction"),
                ("Clerc", 6, "Domaine de la lumière", "eclat_protecteur", S, "repos court", "Réaction"),
                ("Clerc", 17, "Domaine de la lumière", "couronne_lumiere", S, L, "Action"),
                ("Druide", 17, "Cercle des Astres", "eclair_tracant_carte", S, L, "Action"),
                ("Druide", 17, "Cercle des Astres", "presage_cosmique_fortune", S, L, "Réaction"),
                ("Moine", 6, "Credo de la Paume", "plenitude_corps", S, L, "Action bonus"),
                ("Rôdeur", 3, "Traqueur des ténèbres", "embuscade_terrible", S, L, "Spécial"),
                ("Occultiste", 3, "Protecteur Archifée", "presence_feerique", C, L, "Action bonus"),
                ("Occultiste", 6, "Protecteur Fiélon", "chance_tenebres", C, L, "Spécial"),
                ("Ensorceleur", 17, "Sorcellerie mécanique", "retablir_equilibre", C, L, "Réaction"),
                ("Paladin", 15, "Serment de Gloire", "defense_glorieuse", C, L, "Réaction")]:
            with self.subTest(sub=sub, key=key):
                e = hero(cls, lvl, sub, 2024, Sagesse=16, Charisme=16)
                t = tracks(e)[key]
                self.assertEqual((t["total"], t["recover"]), (e.mod(ab), rec))
                self.assertEqual(acts(e)[key]["type"], kind)

    def test_des_et_couts(self):
        a = acts(hero("Rôdeur", 11, "Traqueur des ténèbres", 2024))["embuscade_terrible"]
        self.assertEqual((a["degats"], a["type_degats"]), ("2d8", "psychique"))
        a = acts(hero("Ensorceleur", 6, "Sorcellerie sauvage", 2024))["chance_alteree"]
        self.assertEqual(a["cout"]["n"], 1)
        a = acts(hero("Barde", 5, "Collège de la Séduction", 2024))["manteau_inspiration"]
        self.assertEqual(a["degats"], "1d8")
        self.assertIn("DEUX FOIS", a["description"])
        e = hero("Barbare", 14, "Voie du berserker", 2024, Force=18, Charisme=8)
        a = acts(e)["presence_intimidante"]
        self.assertEqual(a["type"], "Action bonus")
        self.assertIn("DD {}".format(8 + e.prof + e.mod("Force")), a["description"])
        self.assertTrue(e.use_class_action("cap:presence_intimidante")["ok"])
        self.assertTrue(acts(e)["presence_intimidante"]["secours"])       # ensuite : une rage
        for sub, key in (("Serment de dévotion", "nimbe_sacre"), ("Serment de vengeance", "ange_vengeur"),
                         ("Serment des anciens", "champion_antique")):
            self.assertEqual(acts(hero("Paladin", 20, sub, 2024))[key]["type"], "Action bonus")

    def test_archifee(self):
        self.assertNotIn("magie_envoutante_occ", acts(hero("Occultiste", 13, "Protecteur Archifée", 2024)))
        e = hero("Occultiste", 14, "Protecteur Archifée", 2024, Charisme=16)
        self.assertNotIn("magie_envoutante_occ", tracks(e))
        self.assertNotIn("fuite_brumeuse", tracks(e))
        self.assertTrue(e.use_class_action("cap:fuite_brumeuse")["ok"])
        self.assertEqual(e.resource_used("cap:presence_feerique"), 1)

    def test_sorts_libres_2024_d_une_action(self):
        """Les sorts 2024 sont notés « Action » : stockage de sort, Main d'as et Incarnation de la loi doivent les proposer."""
        for cls, lvl, sub, key in (("Artificier", 11, "Alchimiste", "cap:stockage_sort"), ("Clerc", 6, "Domaine de l'Ordre", "cap:incarnation_loi")):
            e = hero(cls, lvl, sub, 2024)
            e.known_spell_names = lambda: ["Fléau (2024)", "Mot de guérison (2024)"]
            self.assertEqual(e._free_spells(key), ["Fléau (2024)"])

    def test_cout_des_aptitudes_qui_lancent_un_sort_2024(self):
        """Bénédiction du dieu de la guerre 2024 : une action bonus (réaction en 2014) ; Créatures fantasmagoriques : une action."""
        k = "conduit:benediction-du-dieu-de-la-guerre"
        self.assertEqual(next(a for a in hero("Clerc", 6, "Domaine de la guerre", 2024).class_actions() if a["id"] == k)["type"], "Action bonus")
        self.assertEqual(next(a for a in hero("Clerc", 6, "Domaine de la Guerre", 2014).class_actions() if a["id"] == k)["type"], "Réaction")
        self.assertEqual(next(a for a in hero("Clerc", 6, "Domaine de l'Ordre", 2014).class_actions()
                              if a["id"] == "cap:incarnation_loi")["type"], "Action bonus")
        e = hero("Magicien", 6, "Illusionniste", 2024)
        self.assertEqual(next(a for a in e.class_actions() if a["id"] == "cap:creatures_fantasmagoriques")["type"], "Action")

    def test_maitre_telekinetique_attaque_par_action_bonus(self):
        e = hero("Guerrier", 18, "Soldat psi", 2014)
        tile = lambda: next((t for t in e.turn_actions() if t["id"] == "classe:psi_maitre_attaque"), None)
        self.assertIsNone(tile())
        e.ch.armes_cac = [{"nom": "Épée longue"}]
        e.ch.concentration = "Télékinésie"
        e.start_combat()
        e.start_turn()
        self.assertEqual(tile()["type"], "Action bonus")
        r = e.use_turn_action("classe:psi_maitre_attaque")
        self.assertTrue(r["ok"], r["message"])
        self.assertIsNotNone(r["attaque"])
        self.assertTrue(e.ch.tour_bonus)
        self.assertFalse(e.use_turn_action("classe:psi_maitre_attaque")["ok"])

    def test_draconique(self):
        e = hero("Ensorceleur", 18, "Sorcellerie draconique", 2024)
        self.assertNotIn("affinite_elementaire", acts(e))
        e.ch.options_classe["affinite_draconique"] = ["Feu"]
        self.assertEqual(e.elemental_affinity_type(), "feu")
        self.assertIn("feu", str(e.subclass24_modifiers()).lower())
        self.assertEqual(acts(e)["compagnon_draconique"]["sorts_libres"], ["Convocation de dragon"])
        self.assertEqual(tracks(e)["ailes_dragon"]["total"], 1)

    def test_doublons(self):
        for cls, lvl, sub in (("Magicien", 14, "Évocateur"), ("Roublard", 17, "Âme acérée"),
                              ("Clerc", 17, "Domaine de la lumière")):
            names = [a["nom"] for a in hero(cls, lvl, sub, 2024).class_actions()]
            self.assertEqual(len(names), len(set(names)), names)
        self.assertNotIn("rupture", acts(hero("Roublard", 17, "Âme acérée", 2024)))


class AstresTests(unittest.TestCase):
    """v69 : Forme étoilée (trois constellations) et Voie de l'Astre intérieur."""

    def test_archer(self):
        e = hero("Druide", 6, "Cercle des Astres", Sagesse=15)
        self.assertFalse(acts(e)["fleche_etoilee"]["disponible"])
        used = e.resource_used("forme")
        r = e.use_class_action("cap:forme_etoilee")
        self.assertTrue(r["ok"] and r["degats"].formula.startswith("1d8"))
        self.assertEqual(e.resource_used("forme"), used + 1)
        self.assertEqual(e.ch.effets_actifs, ["constellation_archer"])   # pas une forme de bête
        e.ch.tour_bonus = 0
        self.assertTrue(acts(e)["fleche_etoilee"]["disponible"])
        self.assertTrue(e.use_class_action("cap:fleche_etoilee")["ok"])
        self.assertEqual(e.resource_used("forme"), used + 1)

    def test_calice(self):
        e = hero("Druide", 6, "Cercle des Astres", Sagesse=15)
        e.ch.sorts = {"Druide": [{"nom": "Soins", "prepare": True}]}
        e.cast_spell("Soins")
        e.ch.effets_actifs.append("constellation_calice")
        self.assertFalse(acts(e)["calice_soin"]["disponible"])
        self.assertIn("Calice", e.cast_spell("Soins")["message"])
        r = e.use_class_action("cap:calice_soin")
        self.assertEqual((r["ok"], r["degats"].kind), (True, "soins"))
        self.assertFalse(acts(e)["calice_soin"]["disponible"])       # une fois par sort

    def test_dragon(self):
        e = hero("Druide", 6, "Cercle des Astres", Sagesse=15)
        self.assertEqual(e.concentration_save_spec(10).d20_min, 1)
        e.ch.effets_actifs.append("constellation_dragon")
        e = type(e)(DB, e.ch)
        self.assertEqual(e.concentration_save_spec(10).d20_min, 10)

    def test_scintillante_et_plenitude(self):
        for ed in (2014, 2024):
            e = hero("Druide", 14, next(s["nom"] for s in DB.subclasses("Druide") if "astres" in s["nom"].lower()
                                        or "étoiles" in s["nom"].lower()), ed, Sagesse=15)
            e.use_class_action("cap:forme_etoilee")
            t = acts(e)
            self.assertNotIn("forme_etoilee", t)
            self.assertEqual((t["forme_etoilee_dragon"]["type"], t["forme_etoilee_dragon"]["nom"]), ("Gratuit", "Constellation : Dragon"))
            used = e.resource_used("forme")
            e.ch.effets_rounds["constellation_archer"] = 40
            self.assertTrue(e.use_class_action("cap:forme_etoilee_dragon")["ok"])
            self.assertEqual((e.ch.effets_actifs, e.resource_used("forme")), (["constellation_dragon"], used))
            self.assertEqual(e.effect_rounds("constellation_dragon"), 40)
            self.assertEqual(len(e.defenses()["resistances"]), 3)

    def test_astre_interieur(self):
        e = hero("Moine", 17, "Voie de l'Astre intérieur", Sagesse=15)
        self.assertEqual(e.attacks_per_action(), 2)
        self.assertFalse(acts(e)["deviation_energie"]["disponible"])
        r = e.use_class_action("cap:astre_accompli")
        self.assertTrue(r["ok"], r)
        self.assertEqual(set(e.ch.effets_actifs), {"astre_accompli", "bras_astraux", "visage_astral"})
        self.assertEqual((e.attacks_per_action(), e.darkvision()["portee"], e.darkvision()["magique"]), (3, 36.0, True))
        self.assertTrue(acts(e)["deviation_energie"]["disponible"])
        row = next(r for r in e.save_rows() if r["carac"] == "Force")
        self.assertIn("Bras astraux", str(row["detail"]))


if __name__ == "__main__":
    unittest.main()
