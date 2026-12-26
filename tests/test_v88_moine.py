"""v88 : audit des voies du moine jusqu'au niveau 20 (règles 2014)."""
import unittest

from tests.test_v58_sous_classes import hero

BOW, STAFF = {"nom": "Arc court"}, {"nom": "Bâton de combat"}


def monk(sub, level=20, ed=2014):
    e = hero("Moine", level, sub, ed, **{"Dextérité": 15, "Sagesse": 14})
    e.ch.pv_actuels = e.hp_max()
    e.ensure_combat_started()
    return e


def tiles(e):
    return {t["id"][7:]: t for t in e.turn_actions() if t["id"].startswith("classe:")}


def use(e, aid, choice=""):
    e.tile_choice = choice
    return e.use_turn_action("classe:" + aid)


def keys(e, slot):
    return [o["key"] for o in e.on_hit_options(slot)]


class FrappesTests(unittest.TestCase):
    def test_deluge_est_une_frappe_a_mains_nues(self):
        e = monk("Voie de la Paume")
        r = e.use_turn_action("arme:mains_nues")
        self.assertIn("frappe_etourdissante", keys(e, r["slot"]))
        self.assertFalse([k for k in keys(e, r["slot"]) if k.startswith("paume_")])   # seulement au Déluge
        r = use(e, "deluge_coups")
        self.assertEqual((r["frappes"], r["attaque"].title, r["degats"].formula), (2, "Déluge de coups", "1d10+3"))
        got = keys(e, r["slot"])
        for k in ("frappe_etourdissante", "paume_renverser", "paume_repousser", "paume_reactions", "cap:paume_vibratoire"):
            self.assertIn(k, got)
        for ed, sub in ((2024, "Crédo de la Paume"),):
            r = monk(sub, 5, ed).use_turn_action("classe:frappe_martiale")
            self.assertEqual(r["slot"]["nom"], "Mains nues")

    def test_mains_nues_une_arme_en_main(self):
        e = monk("Voie de la Paume", 5)
        e.ch.armes_cac = [dict(STAFF)]
        self.assertIn("arme:mains_nues", {t["id"] for t in e.turn_actions()})
        g = hero("Guerrier", 5, "Champion")
        g.ch.armes_cac = [dict(STAFF)]
        self.assertNotIn("arme:mains_nues", {t["id"] for t in g.turn_actions()})

    def test_types_au_choix(self):
        for sub, want in (("Voie du Sang", ["contondant", "nécrotique"]), ("Voie de la Tempête", ["contondant", "foudre", "tonnerre"]),
                          ("Voie de la Paume", []), ("Voie du dragon ascendant", ["contondant", "acide", "froid", "feu", "foudre", "poison"])):
            e = monk(sub, 3)
            self.assertEqual(e.weapon_damage_spec(e.unarmed_slot()).type_choices, want)
        e.etat["type_frappe"] = "feu"
        self.assertEqual(e.weapon_damage_spec(e.unarmed_slot()).type_choices[:2], ["feu", "contondant"])

    def test_projectile_renvoye(self):
        e = monk("Voie de la Paume", 5)
        self.assertNotIn("cap:renvoi_projectile", tiles(e))
        opt = {"key": "cap:parade_projectiles", "action": "cap:parade_projectiles", "effet": "reduction", "valeur": "1d10+7", "label": "x", "cout": ""}
        e.use_defense(opt)
        self.assertFalse(e.catch_missile(40, "perforant"))
        e.new_round()
        e.use_defense(opt)
        self.assertTrue(e.catch_missile(5, "perforant"))
        r = use(e, "cap:renvoi_projectile")
        self.assertEqual((r["degats"].damage_type, e.resource_used("ki")), ("perforant", 1))
        self.assertNotIn("cap:renvoi_projectile", tiles(e))


class VoiesTests(unittest.TestCase):
    def test_paume(self):
        e = monk("Voie de la Paume")
        e.subclass_after_rest(True)
        self.assertIn("sanctuaire", e.ch.effets_actifs)
        self.assertEqual(e.etat["dd_sanctuaire"], e.ki_dc())
        e.reveal_after_attack()
        self.assertNotIn("sanctuaire", e.ch.effets_actifs)
        self.assertFalse(tiles(e)["cap:paume_vibratoire_fin"]["disponible"])
        e.use_class_action("cap:paume_vibratoire")
        self.assertTrue(use(e, "cap:paume_vibratoire_fin")["ok"])
        self.assertNotIn("vibrations", e.etat)

    def test_ombre(self):
        e = monk("Voie de l'Ombre")
        self.assertIn("Illusion mineure", [s["nom"] for s in e.granted_spells()])
        self.assertTrue(use(e, "cap:linceul_ombres_11")["ok"])
        e.reveal_after_attack()
        self.assertNotIn("linceul_ombres_11", e.ch.effets_actifs)
        self.assertNotIn("apt:Opportuniste", [r["cle"] for r in e.reactions()])
        self.assertIsNotNone(use(e, "cap:opportuniste_ombre")["attaque"])

    def test_ame_solaire(self):
        e = monk("Voie de l'Âme solaire")
        self.assertFalse(tiles(e)["cap:rayons_supplementaires"]["disponible"])
        self.assertEqual([use(e, "cap:rayon_soleil")["ok"] for _ in range(3)], [True, True, False])
        self.assertEqual(use(e, "cap:rayons_supplementaires")["frappes"], 2)
        e.new_round()
        self.assertFalse(tiles(e)["cap:riposte_solaire"]["disponible"])
        use(e, "cap:bouclier_solaire")
        self.assertEqual(use(e, "cap:riposte_solaire")["degats"].formula, "7")

    def test_kensei(self):
        e = monk("Voie du Kensei")
        e.ch.options_classe["armes_kensei"] = ["Arc court", "Bâton de combat"]
        e.ch.armes_distance, e.ch.armes_cac = [dict(BOW)], [dict(STAFF)]
        use(e, "cap:tir_kensei")
        self.assertIn("1d4", e.weapon_damage_spec(e.ch.armes_distance[0]).formula)
        self.assertNotIn("1d4", e.weapon_damage_spec(e.ch.armes_cac[0]).formula)
        ca = e.armor_class()[0]
        e.use_turn_action("arme:mains_nues")
        self.assertEqual(e.armor_class()[0], ca + 2)
        self.assertIn("cap:frappe_precise", keys(e, e.ch.armes_cac[0]))
        self.assertNotIn("cap:frappe_precise", keys(e, {"nom": "Dague"}))
        e.new_round()
        self.assertFalse({"tir_kensei", "parade_agile"} & set(e.ch.effets_actifs))

    def test_maitre_ivre(self):
        e = monk("Voie du Maître ivre")
        self.assertIn("Représentation", e.subclass_skill_grants())
        speed = e.speed()
        e.use_turn_action("arme:mains_nues")
        use(e, "deluge_coups")
        self.assertEqual(e.speed(), speed + 3)
        self.assertIn("desengagement", e.ch.effets_actifs)
        self.assertEqual([use(e, "cap:frappe_deluge")["ok"] for _ in range(4)], [True, True, True, False])
        self.assertFalse(tiles(e)["cap:balancement_ivre"]["disponible"])
        self.assertTrue(e.missed_by([("2d6+3", "tranchant"), ("1d6", "feu")]))
        r = use(e, "cap:balancement_ivre")
        self.assertEqual(r["degats"].parts, [("2d6+3", "tranchant"), ("1d6", "feu")])
        self.assertFalse(e.missed_by([("1d6", "feu")]))   # réaction déjà prise

    def test_misericorde(self):
        e = monk("Voie de la Miséricorde", 10)
        self.assertFalse(tiles(e)["cap:soin_deluge"]["disponible"])
        r = e.use_turn_action("arme:mains_nues")
        o = next(o for o in e.on_hit_options(r["slot"]) if o["key"] == "cap:main_souffrance")
        self.assertEqual((o["cout"], o["marque"], o["type"]), ("1 point de ki", ("empoisonne", "f"), "nécrotique"))
        self.assertEqual([d for _l, d in e.apply_on_hit([o], [o["key"]])], [o["dice"]])   # un point de ki, une fois par tour
        self.assertEqual((e.resource_used("ki"), "cap:main_souffrance" in keys(e, r["slot"])), (1, False))
        self.assertTrue(use(e, "cap:soin_deluge")["soin"])
        self.assertNotIn("cap:soin_deluge_suite", tiles(e))
        self.assertTrue(use(e, "cap:frappe_deluge")["ok"])
        self.assertNotIn("cap:frappe_deluge", tiles(e))
        e = monk("Voie de la Miséricorde", 11)
        e.ch.ressources_utilisees["ki"] = 10
        e.use_turn_action("arme:mains_nues")
        r = use(e, "deluge_coups")
        opts = e.on_hit_options(r["slot"])
        e.apply_on_hit(opts, ["cap:main_souffrance"])     # plus un point de ki : gratuit avec le Déluge
        self.assertEqual(e.resource_used("ki"), 11)
        self.assertNotIn("cap:main_souffrance", keys(e, r["slot"]))

    def test_sang_et_longue_mort(self):
        e = monk("Voie du Sang")
        e.ch.ressources_utilisees["ki"] = 3
        self.assertEqual(e.felled(False, True, True), [])
        self.assertEqual(len(e.felled(True, True, False)), 1)
        self.assertEqual((e.resource_used("ki"), e.ch.pv_temporaires, e.felled(True, True, True)), (2, 20, []))
        e = monk("Voie de la Longue Mort", 3)
        self.assertEqual((e.felled(False, True, False), e.felled(False, False, True, near=False)), ([], []))
        self.assertIn("5 PV", e.felled(False, False, True)[0])

    def test_tempete(self):
        e = monk("Voie de la Tempête")
        speed = e.speed()
        self.assertEqual(use(e, "cap:appel_foudre_moine")["sort_classe"], "Appel de la foudre")
        self.assertEqual((e.resource_used("ki"), e.speed()), (4, speed + 3))
        use(e, "cap:forme_eclair")
        self.assertEqual(e.speed(), speed + 9)
        self.assertIn("desengagement", e.ch.effets_actifs)
        e.new_round()
        self.assertEqual(e.speed(), speed)

    def test_dragon(self):
        e = monk("Voie du dragon ascendant")
        self.assertFalse(use(e, "cap:souffle_dragon_moine")["ok"])   # type à choisir
        r = use(e, "cap:souffle_dragon_moine", "Feu")
        self.assertEqual((r["degats"].formula, r["degats"].damage_type, e.ch.tour_attaques), ("3d10", "feu", 1))
        use(e, "cap:souffle_amplifie", "Froid")
        self.assertEqual((e.resource_used("cap:souffle_dragon_moine"), e.resource_used("ki")), (2, 1))
        self.assertFalse(tiles(e)["cap:souffle_dragon_moine"]["disponible"])   # les deux attaques sont faites
        self.assertFalse(tiles(e)["cap:ailes_deployees"]["disponible"])
        use(e, "pas_du_vent")
        use(e, "cap:ailes_deployees")
        self.assertIn("vol", e.other_speeds_detail())
        e.new_round()
        self.assertNotIn("vol", e.other_speeds_detail())
        self.assertFalse(tiles(e)["cap:fureur_explosive"]["disponible"])
        use(e, "cap:aspect_ver", "Résistance : feu")
        self.assertIn("feu", [t for t, _s in e.defenses()["resistances"]])
        self.assertEqual(use(e, "cap:fureur_explosive", "Acide")["degats"].damage_type, "acide")
        self.assertFalse(tiles(e)["cap:fureur_explosive"]["disponible"])
        self.assertEqual([o["id"] for o in e.after_roll_actions("competence", "", "Persuasion")], ["cap:relance_draconique"])
        e = monk("Voie du dragon ascendant", 11)
        use(e, "cap:aspect_ver", "Présence terrifiante")
        self.assertEqual(tiles(e)["cap:presence_terrifiante_ver"]["type"], "Gratuit")
        use(e, "cap:presence_terrifiante_ver")
        self.assertEqual(tiles(e)["cap:presence_terrifiante_ver"]["type"], "Action bonus")


class TuilesUniquesTests(unittest.TestCase):
    def test_un_identifiant_par_tuile(self):
        """Deux classes ne partagent pas un identifiant : les règles de l'une s'appliqueraient à l'autre."""
        from core import class_tiles as CT
        rows = next(v for v in vars(CT).values() if isinstance(v, (list, tuple)) and len(v) > 400 and isinstance(v[0], dict) and "id" in v[0])
        ids = [x["id"] for x in rows]
        self.assertEqual(sorted({i for i in ids if ids.count(i) > 1}), [])


if __name__ == "__main__":
    unittest.main()
