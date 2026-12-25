"""v78 : tuiles de sous-classe qui dépensaient leur utilisation sans rien appliquer (Entité symbiotique, Conduits divins de paladin…)."""
import unittest

from core import dice as D  # noqa: F401
from tests.test_v78_auras import hero


def of(cls, level, sub, **ch):
    e = hero()
    e.ch.classes = [dict(e.ch.classes[0], nom=cls, niveau=level, sous_classe=sub)]
    e.ch.armes_cac = [{"nom": "Épée longue"}]
    for k, v in ch.items():
        setattr(e.ch, k, v)
    e.normalize()
    return e


def use(t, e, aid, choice=""):
    r = e.use_class_action(aid, choice=choice)
    t.assertTrue(r["ok"], r["message"])
    return r


class EtatsSousClasses(unittest.TestCase):
    def test_entite_symbiotique(self):
        e = of("Druide", 10, "Cercle des Spores")
        halo = lambda: next(a for a in e.class_actions() if a["id"] == "cap:halo_spores")["formule"]
        self.assertEqual(halo(), "1d8")
        self.assertFalse(e.use_class_action("cap:domination_spores")["ok"])
        use(self, e, "cap:entite_symbiotique")
        self.assertEqual(e.ch.pv_temporaires, 40)
        self.assertEqual(halo(), "2d8")
        self.assertIn("1d6", e.weapon_damage_spec(e.ch.armes_cac[0]).formula)
        self.assertIn(("1d6", "nécrotiques"), e.weapon_damage_spec(e.ch.armes_cac[0]).parts)
        e.take_damage(15)
        self.assertIn("entite_symbiotique", e.ch.effets_actifs)
        e.take_damage(30)
        self.assertNotIn("entite_symbiotique", e.ch.effets_actifs)
        self.assertEqual(halo(), "1d8")

    def test_conduits_de_paladin(self):
        e = of("Paladin", 5, "Serment de Rédemption")
        before = e.skill_bonus("Persuasion") if hasattr(e, "skill_bonus") else None
        use(self, e, "conduit:emissaire-de-paix")
        self.assertIn("emissaire_paix", e.ch.effets_actifs)
        if before is not None:
            self.assertEqual(e.skill_bonus("Persuasion"), before + 5)
        e = of("Paladin", 5, "Serment de la Gloire")
        use(self, e, "conduit:athlete-d-exception")
        self.assertIn("athlete_exception", e.ch.effets_actifs)
        e = of("Paladin", 5, "Serment des Guetteurs")
        self.assertEqual(e.state_targets("classe:conduit:volonte-du-guetteur")["cible"], "aura")
        use(self, e, "conduit:volonte-du-guetteur")
        self.assertIn("volonte_guetteur", e.ch.effets_actifs)

    def test_flamme_purificatrice(self):
        e = of("Paladin", 5, "Serment des Cendres")
        slot = e.ch.armes_cac[0]
        for choice, kind in (("Feu", "feu"), ("Radiants", "radiant")):
            e.ch.effets_actifs, e.ch.ressources_utilisees = [], {}
            use(self, e, "conduit:flamme-purificatrice", choice)
            self.assertEqual(e.weapon_stats(slot)["type_degats"], kind)
            row = next(o for o in e.on_hit_options(slot) if o["key"] == "flamme_purificatrice")
            self.assertEqual(row["dice"], str(max(1, e.mod("Charisme"))))

    def test_ange_vengeur_et_croissant(self):
        e = of("Paladin", 20, "Serment de Vengeance")
        use(self, e, "cap:ange_vengeur")
        self.assertIn("ange_vengeur", e.ch.effets_actifs)
        self.assertEqual(e.ch.effets_rounds.get("ange_vengeur"), 600)
        e = of("Ensorceleur", 18, "Sorcellerie lunaire", effets_actifs=["phase_croissant"])
        use(self, e, "cap:phenomene_croissant")
        self.assertIn("phenomene_croissant", e.ch.effets_actifs)
        self.assertEqual(e.damage_after_defenses(20, "force")[0], 10)


if __name__ == "__main__":
    unittest.main()
