"""v79 — les cinq personnages de la table (2014) : artilleur, quatre éléments, vengeance, Grand Ancien, draconique."""
import unittest

from core.class_tiles_mains import tiles
from core.engine import Engine
from tests.test_v58_sous_classes import DB, acts, hero


def sub(cls, word):
    return next(n for n in (x if isinstance(x, str) else x["nom"] for x in DB.classes[cls]["sous_classes"]) if word in n.lower())


class ArtilleurTests(unittest.TestCase):
    def of(self, lvl):
        return hero("Artificier", lvl, sub("Artificier", "artilleur"), Intelligence=18)

    def test_arme_a_feu_arcanique(self):
        e4, e5 = self.of(4), self.of(5)
        self.assertEqual(e4.spell_values("Fracassement")["degats"], "3d8")
        self.assertEqual(e5.spell_values("Fracassement")["degats"], "4d8")     # +1d8, une seule fois
        self.assertEqual(e5.cantrip_stats("Trait de feu")["degats"].count("1d8"), 1)
        self.assertEqual(e5.spell_values("Projectile magique")["des_bonus"], [])   # pas un sort d'artificier

    def test_un_seul_rayon(self):
        f = self.of(5).spell_resolution("Rayon ardent")
        self.assertEqual((f["rayons"], f["rayon_degats"].formula), (3, "2d6"))
        self.assertIn("1d8", f["rayon_premier"].formula)

    def test_stockage(self):
        e = self.of(11)
        names = acts(e)["stockage_sort"]["sorts_libres"]
        self.assertIn("Toile d'araignée", names)           # jamais préparé
        self.assertIn("Fracassement", names)               # sort d'artilleur
        self.assertNotIn("Boule de feu", names)
        self.assertNotIn("Bouclier", names)                # une réaction
        e.tile_choice = "Toile d'araignée"
        self.assertTrue(e.use_turn_action("classe:cap:stockage_sort")["ok"])
        self.assertEqual(acts(Engine(DB, e.ch))["stockage_sort"]["sorts_libres"], ["Toile d'araignée"])
        e.long_rest()
        self.assertGreater(len(acts(Engine(DB, e.ch))["stockage_sort"]["sorts_libres"]), 20)


class AutresTests(unittest.TestCase):
    def test_fouet_de_l_onde_est_une_action(self):
        self.assertEqual(next(t for t in tiles() if t["id"].endswith("fouet_onde"))["type"], "Action")

    def test_ame_vengeresse(self):
        s = sub("Paladin", "vengeance")
        self.assertFalse(hero("Paladin", 14, s).vengeful_soul())
        e = hero("Paladin", 15, s)
        self.assertTrue(e.vengeful_soul())
        self.assertIn("Âme vengeresse", e.reactions()[0]["effet"])

    def test_bouclier_mental(self):
        s = sub("Occultiste", "ancien")
        self.assertFalse(hero("Occultiste", 9, s).reflects_psychic())
        self.assertTrue(hero("Occultiste", 10, s).reflects_psychic())

    def test_sorts_du_protecteur(self):
        """2014 : la liste étendue s'ajoute aux sorts à apprendre, selon le niveau, sans être offerte."""
        e = hero("Occultiste", 1, "Le Grand Ancien")
        self.assertTrue(e.can_learn("Occultiste", "Murmures dissonants"))
        self.assertFalse(e.can_learn("Occultiste", "Force fantasmagorique"))
        self.assertNotIn("Murmures dissonants", e.known_spell_names())
        e = hero("Occultiste", 9, "Le Grand Ancien")
        self.assertTrue(all(e.can_learn("Occultiste", n) for n in e.patron_spells("Occultiste")))
        self.assertFalse(hero("Occultiste", 9, "Le Fiélon").can_learn("Occultiste", "Murmures dissonants"))
        self.assertTrue(hero("Occultiste", 9, "Le Fiélon").can_learn("Occultiste", "Boule de feu"))
        for s in DB.classes["Occultiste"]["sous_classes"]:   # chaque nom existe
            self.assertEqual([n for n in s.get("sorts_domaine") or [] if not DB.find_spell(n)], [], s["nom"])

    def test_affinite_elementaire(self):
        e = hero("Ensorceleur", 6, sub("Ensorceleur", "dracon"))
        e.ch.ascendance_ensorceleur = "Rouge"
        e = Engine(DB, e.ch)
        self.assertEqual(e.elemental_affinity_type(), "feu")
        self.assertTrue(e.use_class_action("cap:affinite_elementaire")["ok"])
        self.assertIn("resist_feu", e.ch.effets_actifs)

    def test_canon_explosif(self):
        for lvl, dice in ((8, "2d8"), (9, "3d8")):
            e = hero("Artificier", lvl, sub("Artificier", "artilleur"))
            row = e.entity_sheet(e.cannon_create("Baliste de force")[0])["actions"][0]
            self.assertEqual(row["damage_dice"], dice)
            self.assertIn(dice, row["description"])

    def test_2024(self):
        a = acts(hero("Ensorceleur", 7, "Sorcellerie draconique", 2024))
        self.assertEqual(sum(1 for x in a.values() if x["nom"].startswith("Sorcellerie innée (2")), 1)
        self.assertNotIn("maitre_occulte", acts(hero("Occultiste", 20, "Protecteur Grand Ancien", 2024)))
        self.assertIn("maitre_occulte", acts(hero("Occultiste", 20, sub("Occultiste", "ancien"))))
        m = acts(hero("Moine", 5, "Credo des Éléments", 2024))
        self.assertEqual((m["defense_patiente_libre"]["effet"], m["pas_du_vent_libre"]["effet"]), ("desengagement", "foncer"))


if __name__ == "__main__":
    unittest.main()


class VagabondFeeriqueTests(unittest.TestCase):
    """v80 — le sixième : elfe astral, rôdeur Vagabond féérique (2014)."""

    def of(self, lvl):
        e = hero("Rôdeur", lvl, sub("Rôdeur", "vagabond"), Sagesse=16)
        e.ch.race = "Elfe astral"
        e.normalize()
        return e

    def test_tueur_d_ennemis(self):
        e = self.of(20)
        e.ch.armes_distance = [{"nom": "Arc long"}]
        e.ch.options_classe["ennemis_jures"] = ["Géants", "Morts-vivants", "Humanoïdes (deux espèces au choix)"]
        e.normalize()
        e.start_turn()
        opt = lambda: next((o for o in e.on_hit_options(e.ranged_slot()) if o["key"] == "tueur_ennemis"), None)   # noqa: E731
        post = lambda: [o["id"] for o in e.after_roll_actions("attaque", "", "Attaque — Arc long")]   # noqa: E731
        for kind, seen, sure in (("Géant", True, True), ("Mort-vivant", True, True), ("Humanoïde (elfe)", True, False),
                                 ("Dragon", False, False), ("", True, False)):
            e.hit_type = kind
            self.assertEqual(bool(opt()), seen, kind)
            self.assertEqual(bool(opt() and opt()["coche"]), sure, kind)
            self.assertEqual("tueur_ennemis" in post(), seen, kind)
        e.hit_type = "Géant"
        w = e.mod("Sagesse")
        self.assertEqual(opt()["dice"], str(w))
        self.assertEqual(e.use_after_roll("tueur_ennemis", "attaque")["bonus"], w)
        self.assertEqual((opt(), post()), (None, []))          # une fois par tour, jet ou dégâts
        e.start_turn()
        self.assertTrue(opt())
        self.assertIsNone(self.of(19).foe_slayer())
        self.assertEqual(e.AFTER_ROLL["tueur_ennemis"]["effet"], "de")   # le site y lit « ajout au total », pas « relance »

    def test_feu_astral_un_seul(self):
        e = self.of(3)
        self.assertEqual(e.racial_spells(), [])
        self.assertEqual(e.racial_choices_missing(), 1)
        key = e.racial_choice_slots()[0]["cle"]
        self.assertEqual([s["nom"] for s in e.racial_choice_options(key)], ["Lumières dansantes", "Lumière", "Flamme sacrée"])
        self.assertFalse(e.set_racial_choice(key, "Trait de feu"))
        self.assertTrue(e.set_racial_choice(key, "Flamme sacrée"))
        self.assertEqual([(s["nom"], s["carac"]) for s in e.racial_spells()], [("Flamme sacrée", "Sagesse")])

    def test_transe(self):
        e = self.of(3)
        self.assertEqual((e.long_rest_minutes(), e.trance_rule()), (240, (1, 1)))
        self.assertIn("Arcanes", e.trance_options()["competences"])
        self.assertIn("Outils de voleur", e.trance_options()["outils"])
        self.assertNotIn("Arc long", e.trance_options()["outils"])      # déjà maîtrisé
        missing = e.skills_missing()
        self.assertIn("Arcanes", e.set_trance(["Arcanes", "Histoire"], ["Outils de voleur"]))
        rows = {r["nom"]: r["maitrise"] for r in e.skill_rows()}
        self.assertTrue(rows["Arcanes"] and not rows["Histoire"])
        self.assertIn("Outils de voleur", e.tool_proficiencies())
        self.assertEqual(e.skills_missing(), missing)                   # hors du compte des compétences de classe
        self.assertIn("Arcanes", e.trance_options()["competences"])     # reproposée au repos suivant
        self.assertEqual(e.set_trance([], []), "")
        self.assertNotIn("Outils de voleur", e.tool_proficiencies())

    def test_transe_arme(self):
        e = hero("Magicien", 3, "", Intelligence=16)
        e.ch.race = "Elfe astral"
        e.normalize()
        self.assertIn("Épée longue", e.trance_options()["outils"])
        e.set_trance([], ["Épée longue"])
        self.assertIn("Épée longue", e.weapon_proficiencies())

    def test_renforts_feeriques(self):
        self.assertEqual(self.of(7).fey_reinforcements(), [])
        e = self.of(11)
        g = next(x for x in e.granted_spells() if x["nom"] == "Convocation de fée")
        self.assertEqual(e.granted_limit_left(g["cle"]), 1)
        e.spend_granted_limit(g["cle"])
        self.assertEqual(e.granted_limit_left(g["cle"]), 0)
        e.do_long_rest()
        self.assertEqual(e.granted_limit_left(g["cle"]), 1)
        self.assertTrue(e.may_drop_concentration("Convocation de fée"))
        self.assertFalse(e.may_drop_concentration("Convocation de bête"))

    def test_fee_une_minute(self):
        e = self.of(11)
        o = e.summon_options("Convocation de fée", 3)[0]
        inst = e.summon_cast("Convocation de fée", 3, o["id"], 1, brief=True)[0]
        self.assertFalse(inst["concentration"])
        e.tick_effects(9)
        self.assertEqual(len(e.ch.menagerie), 1)
        self.assertIn(inst["nom"], e.tick_effects(1))
        self.assertEqual(e.ch.menagerie, [])

    def test_frappes_par_creature(self):
        e = self.of(11)
        e.ch.armes_distance = [{"nom": "Arc long"}]
        e.start_turn()
        slot = e.ranged_slot()

        def row(target):
            e.hit_target = target
            opts = e.on_hit_options(slot)
            return opts, next((o for o in opts if o["key"] == "cap:frappes_terribles"), None)
        opts, o = row("a")
        self.assertEqual((o["dice"], o["type"], o["label"]), ("1d6", "psychiques", "Frappes redoutables"))
        e.apply_on_hit(opts, [o["key"]])
        self.assertIsNone(row("a")[1])                                  # la même créature : une fois par tour
        self.assertIsNotNone(row("b")[1])                               # une autre : oui
        e.start_turn()
        self.assertIsNotNone(row("a")[1])

    def test_gratuit_puis_emplacement(self):
        """Une fois sans emplacement, ensuite avec : jamais les deux à la fois."""
        e = self.of(11)
        key = "sous:renforts_feeriques"
        ref = lambda: next(t for t in e.turn_actions() if t["id"] == "sort:Convocation de fée")["ref"]
        self.assertEqual((ref()["limite"], ref()["emplacement"]), (key, False))
        self.assertEqual(e.grant_payment(key, True, 4, 3), ("", True))   # niveau supérieur choisi : l'emplacement
        e.spend_granted_limit(key)
        self.assertEqual((ref()["limite"], ref()["emplacement"]), ("", True))
        self.assertEqual(e.grant_payment("autre", True, 0, 3), ("autre", True))


class NiveauVingtTests(unittest.TestCase):
    """v82 : les cinq autres personnages de la table au niveau 20 (2014)."""

    def test_corps_vide(self):
        e = hero("Moine", 20, sub("Moine", "quatre"))
        self.assertEqual(e.damage_after_defenses(20, "feu")[0], 20)
        e.add_effect("corps_vide")
        self.assertEqual([e.damage_after_defenses(20, t)[0] for t in ("feu", "contondant", "radiant", "force")], [10, 10, 10, 20])

    def test_yo_perfectionne_a_sec_seulement(self):
        e = hero("Moine", 20, sub("Moine", "quatre"))
        for left, after in ((0, 4), (2, 2), (5, 5)):
            e.set_resource_used("ki", 20 - left)
            e.initiative_recovery()
            self.assertEqual(20 - e.resource_used("ki"), after)

    def test_noms_des_disciplines(self):
        from core import disciplines as DI
        text = " ".join(f["description"] for s in DB.classes["Moine"]["sous_classes"] if isinstance(s, dict) and "uatre" in s["nom"]
                        for f in s.get("capacites", []) if isinstance(f, dict))
        for name in ("Torrent de flammes voraces", "Vague de terre grondante", "Destrier des vents"):
            self.assertIn(name, DI.LEVELS)
            self.assertIn(name, text)

    def test_eclair_de_genie_apres_le_jet(self):
        e = hero("Artificier", 20, sub("Artificier", "artilleur"), Intelligence=15)
        e.ensure_combat_started()                                       # hors combat, la réaction est rendue
        o = next(o for o in e.after_roll_actions("sauvegarde") if o["id"] == "cap:eclair_genie")
        self.assertEqual(o["de"], str(e.mod("Intelligence")))
        self.assertEqual(e.use_after_roll("cap:eclair_genie", "sauvegarde")["bonus"], e.mod("Intelligence"))
        self.assertTrue(e.ch.reaction_utilisee)
        self.assertEqual([o for o in e.after_roll_actions("sauvegarde") if o["id"] == "cap:eclair_genie"], [])
        e.start_turn()                                                  # la tuile sert toujours pour un allié
        self.assertNotIn("apres_jet", e.use_turn_action("classe:cap:eclair_genie"))

    def test_deux_canons(self):
        self.assertEqual(hero("Artificier", 14, sub("Artificier", "artilleur")).cannon_pairs(), [])
        e = hero("Artificier", 15, sub("Artificier", "artilleur"))
        self.assertEqual(len(e.cannon_pairs()), 6)
        self.assertIn("niveau 1", e.cannon_create_pair("Lance-flammes + Protecteur"))
        self.assertEqual([m["canon_type"] for m in e.ch.menagerie if m["id"] == "canon_occulte"], ["Lance-flammes", "Protecteur"])
        self.assertEqual(e.ch.emplacements_utilises[0], 1)
