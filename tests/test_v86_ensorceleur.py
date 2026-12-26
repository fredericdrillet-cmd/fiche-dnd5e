"""v86 : audit des dix origines magiques jusqu'au niveau 20 (règles 2014)."""
import unittest
from unittest import mock

from tests.test_v58_sous_classes import hero


def sorc(sub, level=20, **k):
    e = hero("Ensorceleur", level, sub, **dict({"Charisme": 18, "Constitution": 14}, **k))
    e.ch.pv_actuels = e.hp_max()
    e.ensure_combat_started()
    return e


def act(e, aid):
    return next((a for a in e.class_actions() if a["id"] == "cap:" + aid), None)


def use(e, aid, choice="", n=None):
    e.variable_n = n
    return e.use_class_action("cap:" + aid, 0, choice)


class OriginesTests(unittest.TestCase):
    def test_ombres_tenebres(self):
        self.assertNotIn("Ténèbres", sorc("Magie des ombres", 2).known_spell_names())
        e = sorc("Magie des ombres", 3)
        self.assertIn("Ténèbres", e.known_spell_names())
        r = e.use_turn_action("classe:cap:tenebres_ombre")
        self.assertEqual((r["sort_classe"], e.sorcery_points()), ("Ténèbres", (1, 3)))
        self.assertFalse(act(e, "tenebres_ombre")["disponible"])

    def test_force_de_la_tombe(self):
        for kind, crit, ok in (("feu", False, True), ("radiant", False, False), ("feu", True, False)):
            e = sorc("Magie des ombres")
            e.hit_crit = crit
            e.take_damage(e.hp_max() + 3, kind)
            self.assertEqual((e.ch.pv_actuels, act(e, "force_tombe")["disponible"]), (0, ok), (kind, crit))

    def test_coeur_de_la_tempete(self):
        e, bolt = sorc("Sorcellerie des tempêtes"), "Éclair"
        self.assertEqual(e.storm_heart(e.db.find_spell(bolt)), 10)
        self.assertEqual(e.storm_heart(e.db.find_spell("Boule de feu")), 0)
        self.assertEqual(e.storm_heart(e.db.find_spell("Poigne électrique")), 0)        # sort mineur
        self.assertIn("Cœur de la tempête : 10", e.cast_spell(bolt)["message"])
        self.assertEqual(sorc("Sorcellerie des tempêtes", 5).storm_heart(e.db.find_spell(bolt)), 0)

    def test_sorcellerie_psionique(self):
        e = sorc("Esprit aberrant", 6)
        e.tile_choice = "Détection des pensées"
        r = e.use_turn_action("classe:cap:sorcellerie_psionique")
        self.assertEqual((r["sort_classe"], e.sorcery_points()[0]), ("Détection des pensées", 4))
        e.set_resource_used("sorcellerie", 5)                          # un point : sorts de niveau 1 seulement
        self.assertEqual(act(e, "sorcellerie_psionique")["sorts_libres"], ["Tentacules de Hadar", "Murmures dissonants"])
        e.tile_choice = "Télékinésie"
        self.assertFalse(e.use_turn_action("classe:cap:sorcellerie_psionique")["ok"])

    def test_revelation_plusieurs_avantages(self):
        e = sorc("Esprit aberrant", 14)
        use(e, "revelation_chair", "Vol")
        self.assertEqual(act(e, "revelation_chair")["type"], "Gratuit")
        use(e, "revelation_chair", "Vision")
        self.assertEqual((e.sorcery_points()[0], {"chair_vol", "chair_vision"} <= set(e.ch.effets_actifs)), (12, True))

    def test_bastion_de_la_loi(self):
        e = sorc("Âme mécanique")
        self.assertTrue(use(e, "bastion_loi", n=3)["ok"])
        self.assertEqual((e.bastion_dice(), e.sorcery_points()[0]), (3, 17))
        e.ch.reaction_utilisee = "autre"                               # pas une réaction
        rows = e.defense_options("degats")
        self.assertEqual([o["key"] for o in rows], ["bastion:1", "bastion:2", "bastion:3"])
        r = e.use_defense(rows[1])
        self.assertTrue(2 <= r["reduction"] <= 16)
        self.assertEqual(e.bastion_dice(), 1)
        e.use_defense(rows[0])
        self.assertNotIn("bastion_loi", e.ch.effets_actifs)

    def test_sacrifice_vital(self):
        e = sorc("Lignée du Sang")
        e.set_resource_used("sorcellerie", 5)
        r = use(e, "sacrifice_vital")
        lost = e.hp_max() - e.ch.pv_actuels
        self.assertTrue(1 <= lost <= 6, r["message"])
        self.assertEqual((r["degats"], e.sorcery_points()[0]), (None, 16))

    def test_metamagie_sanguine(self):
        e = sorc("Lignée du Sang")
        e.ch.options_classe = {"metamagie": ["Sort intensifié", "Sort accéléré"]}
        e.set_resource_used("sorcellerie", 19)                         # 1 point pour une option qui en coûte 3
        self.assertFalse(e.use_class_action("meta:sort_intensifie")["ok"])
        self.assertTrue(use(e, "metamagie_sanguine")["ok"])
        self.assertTrue(e.use_class_action("meta:sort_intensifie")["ok"])
        self.assertEqual((e.sorcery_points()[0], e.resource_used("cap:metamagie_sanguine")), (0, 1))
        self.assertTrue(2 <= e.hp_max() - e.ch.pv_actuels <= 12)

    def test_metamagie_sanguine_armee(self):
        e = sorc("Lignée du Sang")
        e.ch.options_classe = {"metamagie": ["Sort intensifié", "Sort accéléré"]}
        use(e, "metamagie_sanguine")
        e.arm_metamagic("intensifie")
        self.assertEqual(e.sorcery_points()[0], 20)                    # armer ne dépense rien
        out = e.begin_metamagic(e.db.find_spell("Boule de feu"), 3, True)
        self.assertIn("Métamagie sanguine", out[-1])
        self.assertEqual(e.sorcery_points()[0], 19)

    def test_saut_stellaire_change_la_phase(self):
        e = sorc("Magie Cosmique")
        e.ch.options_classe = {"phase_cosmique": ["Solaire"]}
        self.assertIn("Lumière", e.known_spell_names())
        self.assertFalse(use(e, "saut_stellaire")["ok"])               # rien de choisi : rien de dépensé
        self.assertEqual(e.sorcery_points()[0], 20)
        self.assertEqual([o["nom"] for o in act(e, "saut_stellaire")["options_effet"]], ["Lunaire", "Vide"])
        self.assertTrue(use(e, "saut_stellaire", "Lunaire")["ok"])
        self.assertIsNone(act(e, "phase_solaire"))
        self.assertFalse(act(e, "phase_lunaire_cosmique")["disponible"])   # il faut d'abord un sort
        e.cast_spell("Boule de feu", slot_level=5)
        self.assertEqual(act(e, "phase_lunaire_cosmique")["formule"], "1d4+5")
        use(e, "phase_lunaire_cosmique")
        self.assertFalse(act(e, "phase_lunaire_cosmique")["disponible"])

    def test_phases_lunaires(self):
        e = sorc("Sorcellerie lunaire")
        self.assertFalse(act(e, "sort_lunaire")["disponible"])
        use(e, "phase_pleine")
        self.assertFalse(act(e, "phase_nouvelle")["disponible"])
        self.assertEqual(e.use_turn_action("classe:cap:sort_lunaire")["sort_classe"], "Bouclier")
        self.assertFalse(act(e, "sort_lunaire")["disponible"])         # un sort par phase
        use(e, "croissance_decroissance", "Nouvelle lune")
        self.assertEqual((e.lunar_phase(), act(e, "phenomene_nouvelle")["type"]), ("phase_nouvelle_lune", "Gratuit"))
        self.assertEqual(act(e, "sort_lunaire")["sorts_libres"], ["Rayon empoisonné"])
        e.subclass_after_rest(True)
        self.assertTrue(act(e, "phase_pleine")["disponible"])

    def test_faveurs_lunaires(self):
        """Écoles du livre corrigé : la nouvelle lune va à l'enchantement et à la nécromancie, pas à l'évocation."""
        e = sorc("Sorcellerie lunaire")
        e.ch.options_classe = {"metamagie": ["Sort intensifié", "Sort accéléré"]}
        use(e, "phase_nouvelle")
        e.arm_metamagic("intensifie")
        e.begin_metamagic(e.db.find_spell("Immobilisation de personne"), 2)          # enchantement : 3 points, un rendu
        self.assertEqual((e.sorcery_points()[0], e.resource_used("cap:faveurs_lunaires")), (18, 1))
        e.arm_metamagic("intensifie")
        e.begin_metamagic(e.db.find_spell("Boule de feu"), 3, True)                 # évocation : rien
        self.assertEqual(e.sorcery_points()[0], 15)

    def test_phenomene_pleine_lune(self):
        e = sorc("Sorcellerie lunaire")
        use(e, "phase_pleine")
        self.assertIsNone(act(e, "phenomene_pleine_soin"))
        self.assertIsNone(use(e, "phenomene_pleine")["degats"])
        self.assertEqual(use(e, "phenomene_pleine_soin")["degats"].formula, "3d8")
        self.assertIsNone(act(e, "phenomene_pleine_soin"))

    def test_soins_ameliores(self):
        e = sorc("Âme divine")
        use(e, "soins_ameliores")
        self.assertTrue(e.healing_reroll())
        self.assertEqual(e.sorcery_points()[0], 20)                    # payé seulement si un dé est relancé
        e.pay_healing_reroll()
        self.assertEqual((e.healing_reroll(), e.sorcery_points()[0]), (False, 19))
        self.assertFalse(act(e, "retablissement_celeste")["disponible"])   # plus de la moitié des PV

    def test_reactions_defensives(self):
        e = sorc("Magie sauvage")
        o = next(x for x in e.defense_options("attaque") if x["key"] == "cap:chance_alteree")
        with mock.patch("random.randint", return_value=3):
            self.assertEqual(e.use_defense(o)["malus"], 3)
        self.assertEqual(e.sorcery_points()[0], 18)
        self.assertIn("cap:retablir_equilibre", [x["key"] for x in sorc("Âme mécanique").defense_options("attaque")])

    def test_phase_solaire_suit_un_sort(self):
        e = sorc("Magie Cosmique", options_classe={"phase_cosmique": ["Solaire"]})
        self.assertFalse(act(e, "phase_solaire")["disponible"])
        self.assertTrue(e.cast_spell("Boule de feu", 3)["ok"])
        self.assertEqual(act(e, "phase_solaire")["type_degats"], "feu")
        use(e, "phase_solaire")
        self.assertFalse(act(e, "phase_solaire")["disponible"])
        e.cast_spell("Boule de feu", 3)
        e.new_round()
        self.assertFalse(act(e, "phase_solaire")["disponible"])

    def test_supernova_au_choix(self):
        for choix, ty in (("Force", "force"), ("Radiants", "radiant")):
            e = sorc("Magie Cosmique", options_classe={"phase_cosmique": ["Vide"]})
            self.assertEqual(e.use_class_action("cap:supernova", 0, choix)["degats"].damage_type, ty)

    def test_feu_lunaire(self):
        e = sorc("Sorcellerie lunaire")
        self.assertTrue(e.reaper(e.db.find_spell("Flamme sacrée")))
        self.assertFalse(e.reaper(e.db.find_spell("Rayon de givre")))
        self.assertFalse(sorc("Âme divine").reaper(e.db.find_spell("Flamme sacrée")))


if __name__ == "__main__":
    unittest.main()
