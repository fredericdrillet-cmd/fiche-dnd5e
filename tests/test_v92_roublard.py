"""v92 : audit des onze archétypes du roublard jusqu'au niveau 20 (règles 2014)."""
import unittest

from tests.test_v58_sous_classes import hero

BLADE = {"nom": "Rapière", "qualite": "", "magique": 0, "mains": 1}
GUN = {"nom": "Pistolet", "qualite": "", "magique": 0, "mains": 1}


def rog(sub, level=20, ed=2014, fight=True, **opts):
    e = hero("Roublard", level, sub, ed, Dextérité=16)
    e.ch.armes_cac = [dict(BLADE)]
    e.ch.armes_distance = [dict(GUN if "Pist" in sub else {"nom": "Arc court", "qualite": "", "magique": 0, "mains": 2})]
    e.ch.options_classe = dict(e.ch.options_classe or {}, **opts)
    if fight:
        e.ch.combat_etat = dict(e.ch.combat_etat or {}, en_combat=True, rounds=1)
        e.start_turn()
    return e


def tiles(e):
    return {t["id"]: t for t in e.turn_actions()}


def use(e, tid):
    e.ch.tour_action = e.ch.tour_bonus = False
    return e.use_turn_action("classe:cap:" + tid)


def hits(e, far=False):
    return {o["key"]: o for o in e.on_hit_options((e.ch.armes_distance if far else e.ch.armes_cac)[0])}


class RoublardTests(unittest.TestCase):
    def test_reactions_sans_doublon(self):
        for sub in ("Éclaireur", "Fantôme", "Lame d'ombre", "Pistoléro", "Conspirateur"):
            self.assertFalse([r["cle"] for r in rog(sub).reactions() if r["cle"].startswith("apt:") and "Esquive" not in r["cle"]], sub)

    def test_maitrises(self):
        from core.tools import norm
        self.assertIn("materiel de contrefacon", [norm(t) for t in rog("Conspirateur").tool_proficiencies()])
        self.assertIn("accessoires de deguisement", [norm(t) for t in rog("Assassin").tool_proficiencies()])
        e = rog("Pistoléro")
        self.assertIn("outils de bricoleur", [norm(t) for t in e.tool_proficiencies()])
        self.assertTrue(e.weapon_stats(e.ch.armes_distance[0])["maitrise"])
        self.assertFalse(rog("Voleur", 3).weapon_stats(dict(GUN))["maitrise"])

    def test_jeu_du_conspirateur(self):
        e = rog("Conspirateur", conspirateur_jeu=["Osselets"])
        self.assertIn("Osselets", e.tool_proficiencies())

    def test_eclaireur_survivaliste(self):
        prof, exp = rog("Éclaireur").feat_skill_grants()
        self.assertTrue({"Nature", "Survie"} <= prof & exp)
        self.assertFalse(rog("Voleur").feat_skill_grants()[1])

    def test_sournoise_au_tour_d_un_autre(self):
        e = rog("Voleur")
        o = e.on_hit_options(e.ch.armes_cac[0])
        e.apply_on_hit(o, ["sournoise"])
        self.assertNotIn("sournoise", hits(e))
        e.end_turn()
        self.assertIn("sournoise", hits(e))

    def test_visee_stable_sans_bouger(self):
        e = rog("Voleur")
        self.assertTrue(tiles(e)["classe:cap:visee_stable"]["disponible"])
        e.ch.tour_deplacement = 3.0
        self.assertFalse(tiles(e)["classe:cap:visee_stable"]["disponible"])

    def test_frappe_tenebreuse(self):
        e = rog("Lame d'ombre")
        self.assertIn("tenebreuse:necrotique", hits(e))
        self.assertNotIn("tenebreuse:force", hits(e))
        self.assertTrue(use(e, "pas_ombres")["ok"])
        self.assertEqual(e.resource_used("cap:pas_ombres"), 1)
        o = e.on_hit_options(e.ch.armes_cac[0])
        got = e.apply_on_hit(o, ["sournoise", "tenebreuse:force"])
        self.assertEqual([x for x in got if "10d6" in x[1]], [("Attaque sournoise (force)", "10d6")])

    def test_clone_d_ombre(self):
        e = rog("Lame d'ombre")
        self.assertFalse(tiles(e)["classe:cap:clone_echange"]["disponible"])
        self.assertTrue(use(e, "clone_ombre")["ok"])
        self.assertIn("clone_ombre", e.ch.effets_actifs)
        self.assertTrue(use(e, "clone_echange")["ok"])
        self.assertNotIn("clone_ombre", e.ch.effets_actifs)
        self.assertFalse(e.ch.concentration)
        self.assertTrue(e.ch.reaction_utilisee)
        self.assertTrue(use(e, "clone_ombre")["ok"])     # payé de deux Pas des ombres
        self.assertEqual(e.resource_used("cap:pas_ombres"), 2)

    def test_execution_tenebreuse(self):
        e = rog("Lame d'ombre")
        self.assertFalse(tiles(e)["classe:cap:execution_bond"]["disponible"])
        use(e, "execution_tenebreuse")
        self.assertNotIn("execution_max", hits(e))
        self.assertTrue(use(e, "execution_bond")["ok"])
        self.assertIn("avantage_prochaine_attaque", e.ch.effets_actifs)
        o = hits(e)["execution_max"]
        self.assertEqual(o["save"]["dd"], 8 + e.prof + e.mod("Dextérité"))
        e.apply_on_hit(list(hits(e).values()), ["sournoise", "execution_max"])
        self.assertFalse(tiles(e)["classe:cap:execution_bond"]["disponible"])

    def test_enrayement(self):
        e = rog("Pistoléro")
        t = tiles(e)
        self.assertFalse(t["classe:cap:degager_arme"]["disponible"] and e.tracks_misses)
        self.assertEqual(e.note_natural(e.ch.armes_cac[0], True), "")
        self.assertTrue(e.note_natural(e.ch.armes_distance[0], True))
        self.assertFalse(tiles(e)["arme:armes_distance:0"]["disponible"])
        self.assertTrue(tiles(e)["arme:armes_cac:0"]["disponible"])
        self.assertTrue(use(e, "degager_ruse")["ok"])
        e.ch.tour_action = False
        self.assertTrue(tiles(e)["arme:armes_distance:0"]["disponible"])

    def test_tir_au_contact(self):
        e = rog("Pistoléro")
        self.assertFalse(e.range_check(e.ch.armes_distance[0], 1)["desavantage"])
        e = rog("Pistoléro", 8)
        self.assertTrue(e.range_check(e.ch.armes_distance[0], 1)["desavantage"])

    def test_pluie_de_plomb(self):
        e = rog("Pistoléro")
        r = use(e, "pluie_plomb")
        self.assertIn("Pistolet", r["attaque"].title)
        got = e.apply_on_hit(e.on_hit_options(e.ch.armes_distance[0]), ["sournoise"])
        self.assertIn("10d6", [d for _l, d in got])
        got = e.apply_on_hit(e.on_hit_options(e.ch.armes_distance[0]), ["sournoise"])
        self.assertIn("5d6", [d for _l, d in got])
        e.end_turn()
        e.start_turn()
        self.assertEqual(e.sneak_attack_dice(), "10d6")

    def test_frappe_soudaine(self):
        e = rog("Éclaireur")
        self.assertFalse(tiles(e)["classe:cap:frappe_soudaine"]["disponible"])
        e.use_turn_action("arme:armes_cac:0")
        e.hit_target = "a"
        e.apply_on_hit(e.on_hit_options(e.ch.armes_cac[0]), ["sournoise"])
        self.assertTrue(e.use_turn_action("classe:cap:frappe_soudaine")["ok"])
        self.assertNotIn("sournoise", hits(e))           # même cible
        e.hit_target = "b"
        self.assertIn("sournoise", hits(e))
        e.apply_on_hit(e.on_hit_options(e.ch.armes_cac[0]), ["sournoise"])
        e.hit_target = "c"
        self.assertNotIn("sournoise", hits(e))

    def test_babioles(self):
        e = rog("Fantôme")
        self.assertFalse(tiles(e)["classe:cap:question_babiole"]["disponible"])
        e.add_soul_trinket()
        e.add_soul_trinket()
        self.assertTrue(use(e, "question_babiole")["ok"])
        self.assertEqual(e.soul_trinkets(), 1)
        self.assertTrue(use(e, "marche_spectrale")["ok"])
        self.assertEqual(e.soul_trinkets(), 1)
        e.remove_effect("marche_spectrale")
        self.assertTrue(use(e, "marche_spectrale")["ok"])   # rendue par une babiole
        self.assertEqual(e.soul_trinkets(), 0)
        e.remove_effect("marche_spectrale")
        self.assertFalse(tiles(e)["classe:cap:marche_spectrale"]["disponible"])

    def test_detecteur_de_mensonges(self):
        e = rog("Enquêteur", 3)
        self.assertEqual(e.skill_spec("Perspicacité").d20_min, 8)
        self.assertEqual(e.skill_spec("Perception").d20_min, 1)

    def test_manteau_d_obscurite(self):
        src = [o["source"] for o in rog("Lame d'ombre", 9).situational_advantages()]
        self.assertIn("Manteau d'obscurité", src)

    def test_coup_meurtrier_seulement_surprise(self):
        e = rog("Assassin")
        self.assertIn("coup_meurtrier", hits(e))
        e.hit_surprised = False
        self.assertNotIn("coup_meurtrier", hits(e))
        e.hit_surprised = True
        self.assertIn("coup_meurtrier", hits(e))

    def test_2024_inchange(self):
        for sub in ("Voleur", "Assassin"):
            e = rog(sub, ed=2024)
            self.assertEqual(e.archetype(""), 0)
            self.assertIn("sournoise", hits(e))


if __name__ == "__main__":
    unittest.main()
