"""v78 : états qui s'affichaient sans rien changer (Arme magique au toucher, Lame affûtée, Transe de l'ordre…)."""
import unittest

from tests.test_v78_auras import hero as blank


def hero(cls, lvl, sub, edition=2014, effets=(), **k):
    e = blank()
    e.ch.classes = [dict(e.ch.classes[0], nom=cls, niveau=lvl, sous_classe=sub)]
    e.ch.armes_cac = [{"nom": "Dague"}]
    e.ch.effets_actifs = list(effets)
    for key, v in k.items():
        setattr(e.ch, key, v)
    e.normalize()
    return e


def total(spec):
    return sum(t.value for t in spec.terms)


class SilentStates(unittest.TestCase):
    def test_bonus_au_toucher_dans_le_jet(self):
        for fx, etat in ((["arme_magique"], {"sort_force": {"arme_magique": 2}}),
                         (["huile_affutage"], {"huile_affutage": "Épée longue"})):
            e = hero("Guerrier", 9, "Champion", effets=fx, armes_cac=[{"nom": "Épée longue"}])
            e.ch.etat_classe.update(etat)
            slot = e.ch.armes_cac[0]
            self.assertEqual(total(e.weapon_attack_spec(slot)), e.weapon_stats(slot)["attaque"], fx)

    def test_lame_affutee(self):
        e = hero("Moine", 11, "Voie du Kensei", armes_cac=[{"nom": "Épée longue"}])
        e.ch.options_classe["armes_kensei"] = ["Épée longue"]
        slot, before = e.ch.armes_cac[0], None
        before = e.weapon_stats(slot)["attaque"]
        e.variable_n = 3
        r = e.use_class_action("cap:lame_affutee")
        self.assertTrue(r["ok"], r)
        st = e.weapon_stats(slot)
        self.assertEqual(st["attaque"], before + 3)
        self.assertIn(("Lame affûtée", 3), st["bonus_degats"])
        self.assertEqual(total(e.weapon_attack_spec(slot)), st["attaque"])

    def test_transe_de_l_ordre(self):
        e = hero("Ensorceleur", 14, "Âme mécanique", effets=["transe_ordre"], armes_cac=[{"nom": "Dague"}])
        for spec in (e.weapon_attack_spec(e.ch.armes_cac[0]), e.save_spec("Force"), e.skill_spec("Athlétisme"),
                     e.spell_attack_spec("Trait de feu")):
            self.assertEqual(spec.d20_min, 10)
        self.assertEqual(hero("Ensorceleur", 14, "Âme mécanique").save_spec("Force").d20_min, 1)

    def test_martyr_ecarlate(self):
        e = hero("Paladin", 20, "Serment du Sang", effets=["martyr_ecarlate"], pv_actuels=10, armes_cac=[{"nom": "Épée longue"}])
        self.assertEqual(sum("martyr" in o["key"] for o in e.on_hit_options(e.ch.armes_cac[0])), 1)
        e.take_damage(30)
        self.assertEqual(e.ch.pv_actuels, 1)
        e.remove_effect("martyr_ecarlate")
        self.assertEqual(e.exhaustion_level(), 1)
        e.remove_effect("martyr_ecarlate")
        self.assertEqual(e.exhaustion_level(), 1)

    def test_phases_et_camouflage(self):
        row = lambda e, n: next(r for r in e.skill_rows() if r["nom"] == n)
        e = hero("Ensorceleur", 14, "Sorcellerie lunaire", effets=["phase_nouvelle_lune"])
        self.assertTrue(row(e, "Discrétion")["avantage"])
        e = hero("Ensorceleur", 14, "Sorcellerie lunaire", effets=["phase_croissant"])
        self.assertIn("radiant", [t for t, _ in e.defenses()["resistances"]])
        e = hero("Ensorceleur", 13, "Sorcellerie lunaire", effets=["phase_croissant"])
        self.assertNotIn("radiant", [t for t, _ in e.defenses()["resistances"]])
        a = hero("Rôdeur", 10, "Chasseur")
        b = hero("Rôdeur", 10, "Chasseur", effets=["camouflage_rodeur"])
        self.assertEqual(total(b.skill_spec("Discrétion")) - total(a.skill_spec("Discrétion")), 10)

    def test_formes_choisies(self):
        e = hero("Druide", 6, "Cercle de la Mutation")
        self.assertTrue(e.use_class_action("cap:chair_adaptable", 0, "Vision dans le noir")["ok"])
        self.assertEqual(e.darkvision()["portee"], 18)
        self.assertTrue(e.use_class_action("cap:chair_adaptable")["ok"])   # active : la tuile l'arrête
        self.assertEqual(e.ch.effets_actifs, [])
        e = hero("Druide", 6, "Cercle de la Mutation", effets=["chair_adaptable_nage"])
        self.assertTrue({"nage", "escalade"} <= set(e.other_speeds()))
        e = hero("Magicien", 10, "École de divination")
        e.use_class_action("cap:troisieme_oeil", 0, "Voir l'invisible")
        self.assertIn("oeil_invisible", e.ch.effets_actifs)

    def test_arme_sacree_seulement_l_arme(self):
        e = hero("Paladin", 9, "Serment de dévotion", armes_cac=[{"nom": "Épée longue"}],
                 methode="manuel", scores_manuel=dict.fromkeys(("Force", "Dextérité", "Constitution", "Intelligence",
                                                               "Sagesse", "Charisme"), 16))
        spec = lambda n: total(e.weapon_attack_spec({"nom": n, "bonus": 0}))
        before = {n: spec(n) for n in ("Épée longue", "Mains nues")}
        e.ch.effets_actifs = ["arme_sacree"]
        self.assertEqual(spec("Épée longue"), before["Épée longue"] + 3)
        self.assertEqual(spec("Mains nues"), before["Mains nues"])
        self.assertEqual(e.weapon_stats({"nom": "Mains nues", "bonus": 0})["attaque"], before["Mains nues"])
        self.assertEqual(total(e.spell_attack_spec("Éclair traçant", "Paladin")), e.casters()[0]["attaque"])

    def test_vitesses_et_vision(self):
        e = hero("Druide", 9, "", effets=["pattes_araignee", "adaptation_aquatique", "pic_vision_noir"])
        sp = e.other_speeds()
        self.assertEqual((sp["escalade"], sp["nage"]), (e.speed(), e.speed()))
        self.assertEqual((e.darkvision()["portee"], e.darkvision()["magique"]), (36.0, True))

    def test_pics_de_la_table(self):
        e = hero("Ensorceleur", 9, "Magie sauvage")
        ids = lambda: {a["id"] for a in e.class_actions()}
        self.assertFalse({"cap:pic_saut", "cap:pic_decharge"} & ids())
        e.apply_house_surge(85, 3)
        out = e.apply_house_surge(97, 3)
        self.assertLessEqual({"cap:pic_saut", "cap:pic_decharge"}, ids())
        a = next(x for x in e.class_actions() if x["id"] == "cap:pic_decharge")
        sv = e.action_save(a)
        self.assertEqual((sv["dd"], sv["carac"], a["degats"]), (15, "Intelligence", "4d8+4"))
        self.assertTrue(e.use_class_action("cap:pic_decharge")["ok"])
        self.assertFalse(next(x for x in e.class_actions() if x["id"] == "cap:pic_decharge")["disponible"])
        out = e.apply_house_surge(44, 3)
        self.assertIn("feu", out["choix_type"])
        e.surge_resist_type("feu")
        self.assertEqual([e.damage_after_defenses(20, t)[0] for t in ("feu", "froid", "tranchant")], [10, 40, 40])
        out = e.apply_house_surge(51, 3, "Boule de feu", rng=__import__("random").Random(1))
        self.assertEqual((out["degats_plus"]["des"], out["degats_plus"]["type"]), ("3d6", "feu"))
        self.assertNotIn("pic_degats_sup", e.ch.effets_actifs)
        self.assertNotIn("degats_plus", e.apply_house_surge(51, 3, "Foulée brumeuse"))

    def test_pic_a_viser(self):
        e = hero("Ensorceleur", 9, "Magie sauvage")
        mine = lambda: [a for a in e.class_actions() if a["id"] in ("cap:pic_sort", "cap:pic_effroi", "cap:pic_bond")]
        self.assertEqual(mine(), [])
        e.etat["pic_du"] = {"n": 68, "tuile": "pic_sort", "sort": "Éclair", "niveau": 3, "nom": "Éclair", "des": "8d6", "type": "foudre"}
        self.assertEqual([(a["nom"], a["degats"], a["type"]) for a in mine()], [("Éclair (pic)", "8d6", "Gratuit")])
        e.etat["pic_du"] = {"n": 86, "tuile": "pic_bond"}
        self.assertEqual([a["id"] for a in mine()], ["cap:pic_bond"])
        e.surge_turn_start()                               # pas lancé avant le tour suivant : perdu
        self.assertEqual(mine(), [])

    def test_epuisement_2024_affiche(self):
        e = hero("Magicien", 9, "", edition=2024, edition_mode="2024", effets=["epuisement_2"])
        c = e.casters()[0]
        self.assertEqual(c["attaque_vue"], total(e.spell_attack_spec("Trait de feu", "Magicien")))
        self.assertEqual(c["attaque_vue"], c["attaque"] - 4)


if __name__ == "__main__":
    unittest.main()
