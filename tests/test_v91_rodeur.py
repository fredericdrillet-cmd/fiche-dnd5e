"""v91 : audit des dix archétypes du rôdeur jusqu'au niveau 20 (règles 2014)."""
import unittest

from tests.test_v58_sous_classes import hero

SWORD = {"nom": "Épée longue", "qualite": "", "magique": 0, "mains": 1}


def ran(sub, level=20, ed=2014, **opts):
    e = hero("Rôdeur", level, sub, ed, Sagesse=16)
    e.ch.pv_actuels = e.hp_max()
    e.ch.armes_cac = [dict(SWORD)]
    e.ch.options_classe = dict(e.ch.options_classe or {}, **opts)
    e.start_turn()
    return e


def tiles(e):
    return {t["id"]: t for t in e.turn_actions()}


def hits(e, **k):
    return {o["key"]: o for o in e.on_hit_options(e.ch.armes_cac[0], **k)}


class RodeurTests(unittest.TestCase):
    def test_pas_de_reaction_en_double(self):
        for sub in ("Chasseur", "Tueur de monstres", "Arpenteur de l'horizon", "Traqueur de sang", "Artisan des pièges"):
            self.assertEqual([r["cle"] for r in ran(sub).reactions()], ["opportunite"], sub)

    def test_derobade(self):
        self.assertTrue(ran("Chasseur", chasseur_defense=["Dérobade"]).evades())
        self.assertFalse(ran("Chasseur", chasseur_defense=["Esquive instinctive"]).evades())
        self.assertFalse(ran("Chasseur", 14, chasseur_defense=["Dérobade"]).evades())

    def test_ordre_au_compagnon(self):
        e = ran("Maître des bêtes")
        beast = next(k for k, v in e.ranger_beasts_2014().items() if v not in e.PRIMAL_2024.values())
        e.ch.options_classe["compagnon_rodeur"] = [beast]
        self.assertEqual(tiles(e)["classe:cap:ordre_compagnon"]["type"], "Action")
        self.assertTrue(e.use_turn_action("classe:cap:ordre_compagnon")["ok"])
        self.assertTrue(e.ch.tour_action)
        sword = "arme:armes_cac:0"
        self.assertTrue(tiles(e)[sword]["disponible"])   # il reste une attaque
        e.use_turn_action(sword)
        self.assertFalse(tiles(e)[sword]["disponible"])

    def test_traqueur_premier_tour(self):
        e = ran("Traqueur des ténèbres")
        first = "classe:cap:embuscade_terrible"
        self.assertEqual(e.speed(), 12)
        self.assertFalse(tiles(e)[first]["disponible"])
        e.use_turn_action("arme:armes_cac:0")
        self.assertTrue(tiles(e)[first]["disponible"])
        e.end_turn()
        e.start_turn()
        self.assertEqual(e.speed(), 9)
        e.use_turn_action("arme:armes_cac:0")
        self.assertIn("premier tour", tiles(e)[first]["raison"])

    def test_rafale(self):
        e = ran("Traqueur des ténèbres")
        e.tracks_misses = True
        burst = "classe:cap:rafale_traqueur"
        e.use_turn_action("arme:armes_cac:0")
        self.assertFalse(tiles(e)[burst]["disponible"])
        e.note_miss(True)
        self.assertTrue(e.use_turn_action(burst)["ok"])
        e.note_miss(True)
        self.assertFalse(tiles(e)[burst]["disponible"])   # une fois par tour

    def test_reactions_defensives(self):
        keys = lambda s, st: [o["key"] for o in ran(s).defense_options(st)]
        self.assertIn("cap:esquive_ombres", keys("Traqueur des ténèbres", "attaque"))
        self.assertIn("cap:defense_spectrale", keys("Arpenteur de l'horizon", "degats"))

    def test_guerrier_planaire(self):
        e = ran("Arpenteur de l'horizon")
        self.assertNotIn("planaire", hits(e))
        self.assertIsNone(e.use_turn_action("classe:cap:guerrier_planaire").get("degats"))
        o = hits(e)["planaire"]
        self.assertEqual((o["dice"], o["convertit"]), ("2d8", "force"))
        e.hit_marks = {"cible_planaire": False}                             # sur la carte : une autre créature
        self.assertNotIn("planaire", hits(e))
        e.hit_marks = None
        e.apply_on_hit(e.on_hit_options(e.ch.armes_cac[0]), ["planaire"])
        self.assertNotIn("planaire", hits(e))

    def test_troisieme_frappe(self):
        e = ran("Arpenteur de l'horizon")
        e.tracks_misses = True
        third = "classe:cap:troisieme_frappe"
        for t in ("a", "a"):
            e.use_turn_action("arme:armes_cac:0")
            e.note_target(t)
        self.assertFalse(tiles(e)[third]["disponible"])
        e.note_target("b")
        self.assertTrue(tiles(e)[third]["disponible"])

    def test_proie_du_tueur(self):
        e = ran("Tueur de monstres")
        counter = "classe:cap:contre_attaque_tueur"
        self.assertFalse(tiles(e)[counter]["disponible"])
        e.use_turn_action("classe:cap:proie_tueur")
        self.assertTrue(tiles(e)[counter]["disponible"])
        opts = e.on_hit_options(e.ch.armes_cac[0])
        self.assertIn("proie_tueur", [o["key"] for o in opts])
        e.apply_on_hit(opts, ["proie_tueur"])
        self.assertNotIn("proie_tueur", hits(e))          # une fois par tour
        e.short_rest()
        e.start_turn()
        self.assertNotIn("proie_tueur", hits(e))

    def test_essaim_au_choix(self):
        e = ran("Gardien des nuées")
        got = hits(e)
        self.assertEqual(got["cap:essaim"]["dice"], "1d8")
        self.assertIn("à terre", got["essaim:repousser"]["save"]["echec"])
        self.assertFalse(tiles(e)["classe:cap:essaim_pas"]["disponible"])
        added = e.apply_on_hit(e.on_hit_options(e.ch.armes_cac[0]), ["essaim:pas", "cap:essaim"])
        self.assertEqual(len(added), 1)                   # un seul effet
        self.assertNotIn("essaim:pas", hits(e))
        e.start_turn()
        e.apply_on_hit(e.on_hit_options(e.ch.armes_cac[0]), ["essaim:pas"])
        self.assertTrue(tiles(e)["classe:cap:essaim_pas"]["disponible"])

    def test_lame_sanguine(self):
        e = ran("Traqueur de sang")
        o = hits(e)["cap:lame_sanguine"]
        self.assertTrue(o["soin"] and o["sang"] and o["marque"])
        e.apply_on_hit([o], ["cap:lame_sanguine"])
        self.assertEqual(sum(e.ch.des_vie_utilises.values()), 1)
        self.assertTrue(e.refund_blood())
        self.assertEqual(sum(e.ch.des_vie_utilises.values()), 0)
        self.assertEqual(ran("Traqueur de sang", 10).refund_blood(), "")

    def test_saut_ecarlate(self):
        e = ran("Traqueur de sang")
        self.assertFalse(tiles(e)["classe:cap:saut_ecarlate"]["disponible"])
        e.use_turn_action("classe:cap:predateur_ecarlate")
        self.assertTrue(e.use_turn_action("classe:cap:saut_ecarlate")["ok"])
        self.assertEqual(e.ch.tour_deplacement, 3)

    def test_pieges(self):
        acts = {a["id"]: a for a in ran("Artisan des pièges").class_actions()}
        self.assertEqual(acts["cap:piege_explosif"]["formule"], "3d6+3")
        self.assertEqual(acts["cap:piege_immobilisant"]["formule"], "1d6+3")
        low = ran("Artisan des pièges", 3)
        acts = {a["id"]: a for a in low.class_actions()}
        self.assertEqual((acts["cap:piege_explosif"]["formule"], acts["cap:piege_immobilisant"]["formule"]), ("2d6", ""))
        self.assertNotIn("assourdie", low.action_save(acts["cap:piege_aveuglant"])["echec"])

    def test_drake(self):
        e = ran("Gardien de drake")
        reflex = "cap:resistance_reflexe"
        self.assertNotIn(reflex, [o["key"] for o in e.defense_options("degats")])
        inst = e.feature_creature_add("cap:invoquer_drake", "Feu") if hasattr(e, "feature_creature_add") else None
        if inst is None:
            e.ch.menagerie.append({"uid": "d", "id": "compagnon_drake", "nom": "Drake (Feu)", "choix": "Feu", "pv": 50, "statut": "Actif"})
        self.assertIn(["feu"], [m.get("resistances") for _l, m in e.modifier_sources()])
        self.assertIn(reflex, [o["key"] for o in e.defense_options("degats")])
        self.assertEqual(hits(e)["frappe_infusee"]["dice"], "2d6")
        sh = e.entity_sheet(next(m for m in e.ch.menagerie if m["id"] == "compagnon_drake"))
        self.assertEqual(sh["entite"]["damage_immunities"], ["Feu"])
        e.apply_on_hit(e.on_hit_options(e.ch.armes_cac[0]), ["frappe_infusee"])
        self.assertNotIn("frappe_infusee", hits(e))

    def test_2024_inchange(self):
        e = ran("Chasseur", ed=2024)
        self.assertEqual(e.conclave("chasseur"), 0)

    def test_souffle_du_drake_type_choisi(self):
        e = ran("Gardien de drake")
        a = next(x for x in e.class_actions() if x["id"] == "cap:souffle_drake")
        self.assertEqual(len(a["options_effet"]), 5)
        self.assertEqual(e.use_class_action("cap:souffle_drake", 0, "Froid")["degats"].damage_type, "froid")

    def test_ennemi_favori_suit_la_marque(self):
        e = ran("Chasseur", tasha=["Ennemi favori"])
        e.ch.concentration = "Ennemi favori"
        got = lambda: [r[0] for r in e.class_weapon_riders(e.ch.armes_cac[0])[1]]
        base = got()
        e.hit_marks = {"ennemi_favori": False}
        self.assertFalse([x for x in got() if x.startswith("Ennemi favori")])
        e.hit_marks = {"ennemi_favori": True}
        self.assertEqual(got(), base)


if __name__ == "__main__":
    unittest.main()
