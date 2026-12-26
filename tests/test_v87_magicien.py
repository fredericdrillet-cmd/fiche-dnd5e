"""v87 : audit des seize écoles de magie jusqu'au niveau 20 (règles 2014)."""
import unittest
from unittest import mock

from tests.test_v58_sous_classes import hero


def wiz(sub, level=20, book=(), **k):
    e = hero("Magicien", level, sub, **dict({"Intelligence": 20, "Constitution": 14}, **k))
    e.ch.sorts["Magicien"] = [{"nom": n, "prepare": True} for n in book]
    e.ch.pv_actuels = e.hp_max()
    e.ensure_combat_started()
    return e


def act(e, aid):
    return next((a for a in e.class_actions() if a["id"] == "cap:" + aid), None)


def use(e, aid, choice=""):
    return e.use_class_action("cap:" + aid, 0, choice)


BOOK = ("Projectile magique", "Bouclier", "Foulée brumeuse", "Rayon ardent", "Boule de feu", "Contresort", "Éclair")


class GrimoireTests(unittest.TestCase):
    def test_choix_dans_le_grimoire(self):
        e = wiz("École d'Évocation", 20, BOOK)
        sets = {s["key"]: s for s in e.build_option_sets()}
        self.assertEqual(set(sets["maitrise_sorts_1"]["options"]), {"Projectile magique", "Bouclier"})
        self.assertEqual(set(sets["maitrise_sorts_2"]["options"]), {"Foulée brumeuse", "Rayon ardent"})
        self.assertEqual(set(sets["sorts_predilection"]["options"]), {"Boule de feu", "Contresort", "Éclair"})
        keys = lambda n: {s["key"] for s in wiz("École d'Évocation", n, BOOK).build_option_sets()}
        self.assertFalse(keys(17) & {"maitrise_sorts_1", "sorts_predilection"})
        self.assertNotIn("sorts_predilection", keys(19))

    def test_maitrise_des_sorts(self):
        e = wiz("École d'Évocation", 18, BOOK)
        e.ch.options_classe = {"maitrise_sorts_1": ["Projectile magique"], "maitrise_sorts_2": ["Rayon ardent"]}
        for _ in range(3):
            self.assertTrue(e.cast_spell("Projectile magique")["ok"])
            self.assertTrue(e.cast_spell("Rayon ardent", slot_level=2)["ok"])
        self.assertEqual(sum(e.ch.emplacements_utilises), 0)
        self.assertEqual(e.cast_spell("Projectile magique", slot_level=3)["emplacement"], "slot:3")
        self.assertEqual(e.cast_spell("Bouclier")["emplacement"], "slot:1")
        e.ch.emplacements_utilises = list(e.spell_slots())
        t = {x["id"]: x for x in e.turn_actions()}
        self.assertTrue(t["sort:Projectile magique"]["disponible"])
        self.assertFalse(t["sort:Bouclier"]["disponible"])
        e.ch.sorts["Magicien"][0]["prepare"] = False      # plus préparé : plus à volonté
        self.assertFalse(e.mastered("Projectile magique"))

    def test_sorts_de_predilection(self):
        e = wiz("École d'Évocation", 20, BOOK)
        e.ch.options_classe = {"sorts_predilection": ["Boule de feu", "Contresort"]}
        self.assertEqual(e.spell_duplicates(), [])        # ils viennent du grimoire
        self.assertEqual(e.spell_counts("Magicien")["prepares"], len(BOOK) - 2)
        e.ch.sorts["Magicien"][4]["prepare"] = False
        self.assertIn("Boule de feu", e.known_spell_names())
        self.assertIsNone(e.cast_spell("Boule de feu").get("emplacement"))
        self.assertEqual(e.cast_spell("Boule de feu")["emplacement"], "slot:3")
        self.assertIsNone(e.cast_spell("Contresort").get("emplacement"))
        e.short_rest()
        self.assertIsNone(e.cast_spell("Boule de feu").get("emplacement"))

    def test_bouclier_maitrise_sans_emplacement(self):
        e = wiz("École d'Évocation", 18, BOOK)
        e.ch.options_classe = {"maitrise_sorts_1": ["Bouclier"]}
        e.ch.emplacements_utilises = list(e.spell_slots())
        o = next(o for o in e.defense_options("attaque") if o["key"] == "bouclier")
        self.assertTrue(e.use_defense(o)["ok"])


class EcolesTests(unittest.TestCase):
    def test_reactions_en_double(self):
        for sub, name in (("École d'Abjuration", "Égide projetée"), ("École d'Illusion", "Double illusoire"),
                          ("Magie de guerre", "Déviation arcanique & Esprit tactique"), ("Chantelame", "Chant de défense")):
            self.assertNotIn("reaction:apt:" + name, {t["id"] for t in wiz(sub).turn_actions()}, sub)

    def test_abjuration(self):
        e = wiz("École d'Abjuration", 20, ("Bouclier",))
        self.assertFalse(act(e, "protection_projetee")["disponible"])
        e.hit_spell = True
        self.assertEqual(e.damage_after_defenses(20, "feu")[0], 10)
        e.take_damage(20, "feu")
        self.assertEqual(e.hp_max() - e.ch.pv_actuels, 10)
        e.take_damage(20, "feu")                          # une attaque : pas de résistance
        self.assertEqual(e.hp_max() - e.ch.pv_actuels, 30)
        e.cast_spell("Bouclier")
        self.assertTrue(act(e, "protection_projetee")["disponible"])
        self.assertEqual(wiz("École d'Abjuration", 13).school("abjuration", 14), 0)

    def test_divination_experte(self):
        e = wiz("École de Divination", 10, ("Clairvoyance", "Détection de la magie"))
        e.ch.emplacements_utilises[1] = e.ch.emplacements_utilises[0] = 1
        e.cast_spell("Clairvoyance")
        self.assertEqual(e.ch.emplacements_utilises[:3], [1, 0, 1])
        e.cast_spell("Détection de la magie")             # niveau 1 : rien
        self.assertEqual(e.ch.emplacements_utilises[0], 2)

    def test_enchantement(self):
        e = wiz("École d'Enchantement", 14, ("Charme-personne",))
        self.assertTrue(e.shares_charm(e.db.find_spell("Immobilisation de personne")))
        self.assertFalse(e.shares_charm(e.db.find_spell("Boule de feu")))
        self.assertFalse(e.shares_charm(e.db.find_spell("Sommeil")))
        self.assertEqual(e.action_save(act(e, "alteration_memorielle"), "")["carac"], "Intelligence")

    def test_surcharge_magique(self):
        e = wiz("École d'Évocation", 14, ("Boule de feu",))
        for n in range(3):
            self.assertTrue(act(e, "surcharge_magique_2014")["disponible"], n)
            self.assertTrue(use(e, "surcharge_magique_2014")["ok"])
            before = e.ch.pv_actuels
            e.cast_spell("Boule de feu")
            with mock.patch("core.engine.Engine._roll_formula", side_effect=lambda f, _r: int(f.split("d")[0])):
                res = e.spell_resolution("Boule de feu", 3)
                e.apply_max_damage(res)
            self.assertTrue(res["degats"].maximise)
            self.assertEqual(before - e.ch.pv_actuels, (0, 6, 9)[n])   # 2d12 puis 3d12 par niveau du sort
        e.long_rest()
        self.assertEqual(e.etat.get("surcharge"), None)

    def test_invocation(self):
        e = wiz("École de l'Invocation", 14, ("Nappe de brouillard", "Hâte", "Convocation de fée"))
        use(e, "transposition")
        self.assertFalse(act(e, "transposition")["disponible"])
        e.cast_spell("Nappe de brouillard")
        self.assertTrue(act(e, "transposition")["disponible"])
        self.assertIn("votre concentration tient", e.take_damage(30, "feu"))
        self.assertEqual(e.pending_concentration, 0)
        e.cast_spell("Hâte")
        e.take_damage(4, "feu")
        self.assertEqual(e.pending_concentration, 4)
        o = e.summon_options("Convocation de fée", 3)[0]
        self.assertTrue(all(i["pv_temp"] == 30 for i in e.summon_cast("Convocation de fée", 3, o["id"], 2)))

    def test_pierre_du_transmutateur(self):
        e = wiz("École de la Transmutation", 14, ("Agrandissement/Rapetissement",))
        self.assertFalse(use(e, "pierre_transmutateur")["ok"])
        self.assertTrue(use(e, "pierre_transmutateur", "Feu")["ok"])
        self.assertEqual(e.damage_after_defenses(10, "feu")[0], 5)
        self.assertFalse(act(e, "pierre_transmutateur")["disponible"])
        e.cast_spell("Agrandissement/Rapetissement")
        self.assertTrue(use(e, "pierre_transmutateur", "Constitution")["ok"])
        self.assertEqual(e.stone(), "pierre_constitution")
        self.assertTrue(next(r for r in e.save_rows() if r["carac"] == "Constitution")["maitrise"])
        self.assertTrue(use(e, "maitre_transmutateur")["ok"])
        self.assertEqual((e.stone(), act(e, "pierre_transmutateur")["disponible"]), ("", False))
        e.long_rest()
        self.assertTrue(act(e, "pierre_transmutateur")["disponible"])

    def test_magie_de_guerre(self):
        e = wiz("Magie de guerre", 14, ("Boule de feu", "Trait de feu"))
        self.assertIsNone(act(e, "linceul_deflecteur"))
        o = next(o for o in e.defense_options("attaque") if o["key"] == "cap:deviation_arcanique")
        self.assertEqual(e.use_defense(o)["ca"], 2)
        self.assertFalse(e.cast_spell("Boule de feu")["ok"])
        self.assertTrue(e.cast_spell("Trait de feu")["ok"])
        self.assertEqual(act(e, "linceul_deflecteur")["formule"], "7")
        use(e, "linceul_deflecteur")
        self.assertIsNone(act(e, "linceul_deflecteur"))
        e.new_round()
        self.assertFalse(e.cast_spell("Boule de feu")["ok"])
        e.new_round()
        self.assertTrue(e.cast_spell("Boule de feu")["ok"])

    def test_deviation_sur_un_jet_rate(self):
        e = wiz("Magie de guerre", 6)
        o = next(o for o in e.after_roll_actions("sauvegarde") if o["id"] == "cap:deviation_arcanique")
        self.assertEqual((o["de"], e.use_after_roll(o["id"], "sauvegarde")["bonus"]), ("4", 4))
        self.assertIn("deviation_arcanique", e.ch.effets_actifs)

    def test_chant_de_defense(self):
        e = wiz("Chantelame", 10)
        self.assertEqual([o for o in e.defense_options("degats") if o.get("chant")], [])
        e.use_class_action("chant_lame")
        opts = [o for o in e.defense_options("degats") if o.get("chant")]
        self.assertEqual([o["chant"] for o in opts], [1, 2, 3, 4, 5])
        r = e.use_defense(opts[2])
        self.assertEqual((r["reduction"], e.ch.emplacements_utilises[2], bool(e.ch.reaction_utilisee)), (15, 1, True))

    def test_scribes(self):
        e = wiz("Ordre des scribes", 14, ("Boule de feu", "Éclair", "Projectile magique"))
        self.assertTrue(use(e, "grimoire_type", "Foudre")["ok"])
        e.cast_spell("Boule de feu")
        self.assertEqual(e.spell_resolution("Boule de feu", 3)["degats"].damage_type, "foudre")
        e.cast_spell("Boule de feu")
        self.assertEqual(e.spell_resolution("Boule de feu", 3)["degats"].damage_type, "feu")
        use(e, "grimoire_type", "Foudre")                 # aucun sort de foudre de niveau 1
        e.cast_spell("Projectile magique")
        self.assertNotIn("type_sort", e.etat)
        self.assertEqual([o for o in e.defense_options("degats") if o.get("union")], [])
        use(e, "esprit_manifeste")
        o = next(o for o in e.defense_options("degats") if o.get("union"))
        self.assertEqual(e.damage_after_reactions(60, [e.use_defense(o)]), 0)
        self.assertNotIn("esprit_manifeste", e.ch.effets_actifs)

    def test_parchemin_de_maitre_scribe(self):
        e = wiz("Ordre des scribes", 10, ("Projectile magique",))
        with mock.patch.object(type(e), "in_combat", lambda self: False):
            self.assertTrue(use(e, "parchemin_scribe", "Projectile magique")["ok"])
        r = e.use_turn_action("classe:cap:parchemin_lancer")
        self.assertEqual((r["sort_classe"], r["sort_niveau"]), ("Projectile magique", 2))
        self.assertIsNone(act(e, "parchemin_lancer"))

    def test_magicien_du_sang(self):
        e = wiz("Magicien du Sang", 10, ("Rayon empoisonné", "Hâte"))
        self.assertEqual(e.pierces("Rayon empoisonné"), "nécrotique|poison")
        self.assertFalse(act(e, "sacrifice_arcanique")["disponible"])
        e.ch.emplacements_utilises[1] = 1
        e.cast_spell("Hâte")
        e.ch.emplacements_utilises[2] = 0
        hp = e.ch.pv_actuels
        r = use(e, "sacrifice_arcanique")
        self.assertEqual((r["ok"], e.ch.emplacements_utilises[1], sum(e.ch.des_vie_utilises.values())), (True, 0, 2))
        self.assertTrue(2 <= hp - e.ch.pv_actuels <= 12)
        self.assertNotIn("JS de Constitution", r["message"])
        hp = e.ch.pv_actuels
        self.assertEqual(use(e, "saignee")["degats"].formula, "1d6")
        self.assertTrue(1 <= hp - e.ch.pv_actuels <= 6)
        low = wiz("Magicien du Sang", 6, ("Hâte",))
        low.cast_spell("Hâte")
        self.assertIn("JS de Constitution", use(low, "saignee")["message"])

    def test_liaison_elementaire(self):
        e = wiz("Liaison élémentaire", 14, ("Boule de feu", "Cône de froid"))
        e.ch.options_classe = {"element_liaison": ["Froid"]}
        self.assertEqual(e.element(), "froid")
        self.assertEqual(e.damage_after_defenses(10, "froid")[0], 5)
        self.assertEqual(e.pierces("Cône de froid"), "froid")
        use(e, "affinite_liaison")
        self.assertEqual(e.spell_resolution("Boule de feu", 3)["degats"].damage_type, "froid")
        self.assertEqual((e.damage_die_min("Dégâts — Boule de feu", "froid"), e.damage_die_min("Dégâts — Boule de feu", "feu")), (2, 1))
        self.assertEqual(e.spell_damage_bonus(e.db.find_spell("Boule de feu")), [])
        use(e, "incarner_element")
        e.cast_spell("Boule de feu")
        self.assertEqual([n for _l, n in e.spell_damage_bonus(e.db.find_spell("Boule de feu"))], [e.mod("Intelligence")])
        e.cast_spell("Cône de froid")                     # une fois par tour
        self.assertEqual(e.spell_damage_bonus(e.db.find_spell("Cône de froid")), [])
        self.assertEqual(act(e, "aura_elementaire")["type_degats"], "froid")

    def test_runes(self):
        e = wiz("Gravure runique", 14, ("Boule de feu",))
        with mock.patch.object(type(e), "in_combat", lambda self: False):
            self.assertFalse(act(e, "rune_infinite")["disponible"])
            self.assertTrue(use(e, "rune_infinie_graver", "Boule de feu")["ok"])
            self.assertEqual(e.ch.emplacements_utilises[2], 1)
            self.assertTrue(use(e, "graver_rune")["ok"])
        self.assertIn("rune_gravee", e.ch.effets_actifs)
        o = next(o for o in e.defense_options("attaque") if o.get("rune"))
        self.assertEqual(e.use_defense(o)["ca"], 2)
        self.assertNotIn("rune_gravee", e.ch.effets_actifs)
        r = e.use_turn_action("classe:cap:rune_infinite")
        self.assertEqual(r["sort_classe"], "Boule de feu")
        n = e.resource_used("cap:graver_rune")
        use(e, "detonation_runique")
        self.assertEqual(e.resource_used("cap:graver_rune"), n + 1)

    def test_graviturgie(self):
        e = wiz("Graviturgie", 6, ("Ralentissement",))
        self.assertFalse(act(e, "puits_gravitationnel")["disponible"])
        e.cast_spell("Ralentissement")
        self.assertTrue(use(e, "puits_gravitationnel")["ok"])
        self.assertFalse(act(e, "puits_gravitationnel")["disponible"])

    def test_2024_inchange(self):
        e = wiz("École d'Abjuration", 20)
        with mock.patch.object(type(e), "sheet_edition", 2024):
            self.assertEqual(e.school("abjuration", 14), 0)


if __name__ == "__main__":
    unittest.main()
