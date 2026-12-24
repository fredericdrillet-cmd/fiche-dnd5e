"""v71 : une tuile par option de Conduit divin, Frappe malicieuse au toucher, capacités appliquées d'office."""
import unittest

from tests.test_v70_options_au_toucher import DB, hit, keys, mk


def acts(e):
    return {a["id"]: a for a in e.class_actions()}


class ConduitTests(unittest.TestCase):
    def test_une_tuile_par_option(self):
        e = mk("Clerc", 6, "Domaine de la Lumière")
        a = acts(e)["conduit:radiance-de-l-aube"]
        self.assertEqual((a["type"], a["formule"]), ("Action", "2d10+6"))
        self.assertNotIn("conduit_clerc", acts(e))
        res = e.use_turn_action("classe:conduit:radiance-de-l-aube")
        self.assertEqual((res["degats"].formula, e.resource_used("conduit_clerc") or e.resource_used("conduit")), ("2d10+6", 1))

    def test_toutes_les_options_ont_une_tuile(self):
        for cls in ("Clerc", "Paladin"):
            for sub in DB.subclasses(cls):
                e = mk(cls, 20, sub["nom"])
                got = {a.get("conduit") for a in e.class_actions()} - {None, ""}
                for o in e.channel_options(cls):
                    self.assertIn(o["nom"], got, sub["nom"])

    def test_au_toucher(self):
        e = mk("Clerc", 20, "Domaine de la Mort")
        self.assertIn("conduit:toucher-de-la-mort", keys(e, "Masse d’armes"))
        self.assertIn("45", str(hit(e, "Masse d’armes", "conduit:toucher-de-la-mort")))
        e = mk("Paladin", 7, "Serment du Sang")
        top = e.hp_max()
        e.ch.pv_actuels = top
        self.assertIn("2d8+7", str(hit(e, "Épée longue", "conduit:lame-de-sacrifice")))
        self.assertTrue(2 <= e.last_on_hit_loss <= 12)
        self.assertEqual(e.ch.pv_actuels, top - e.last_on_hit_loss)

    def test_frappe_guidee_apres_le_jet(self):
        e = mk("Clerc", 6, "Domaine de la Guerre")
        self.assertIn("conduit:frappe-guidee", [a["id"] for a in e.after_roll_actions("attaque")])
        self.assertEqual(e.use_after_roll("conduit:frappe-guidee", "attaque")["bonus"], 10)

    def test_fureur_destructrice(self):
        e = mk("Clerc", 6, "Domaine de la Tempête")
        e.use_turn_action("classe:conduit:fureur-destructrice")
        self.assertTrue(e.use_turn_action("classe:cap:courroux_tempete")["degats"].maximise)
        self.assertNotIn("fureur_destructrice", e.ch.effets_actifs)


class RoublardTests(unittest.TestCase):
    def test_frappe_malicieuse(self):
        from tests.test_v52_aide import _sheet
        e, slot = _sheet("Roublard", 5, "2024"), {"nom": "Rapière", "bonus": 0, "maitrise": None}
        opts = e.on_hit_options(slot)
        got = e.apply_on_hit(opts, ["sournoise", "frappe_malicieuse_poison", "frappe_malicieuse_croc_en_jambe"])
        self.assertEqual(got, [("Attaque sournoise", "2d6")])          # un seul effet avant le niveau 11 : 1d6 retiré
        self.assertEqual([s["carac"] for s in e.last_on_hit_saves], ["Constitution"])
        e = _sheet("Roublard", 11, "2024")
        opts = e.on_hit_options(slot)
        got = e.apply_on_hit(opts, ["sournoise", "frappe_malicieuse_poison", "frappe_malicieuse_croc_en_jambe"])
        self.assertEqual((got, len(e.last_on_hit_saves)), ([("Attaque sournoise", "4d6")], 2))


class PassifsTests(unittest.TestCase):
    def test_bonus_d_armes(self):
        e = mk("Paladin", 7, "Parjure")
        self.assertIn("Aura de haine", [x[0] for x in e.weapon_stats({"nom": "Épée longue"})["bonus_degats"]])
        e = mk("Guerrier", 15, "Chevalier de Sang")
        e.ch.pv_actuels = e.hp_max() // 4
        self.assertIn(("Frénésie sanguine", 4), e.weapon_stats({"nom": "Épée longue"})["bonus_degats"])

    def test_sort_mineur_puissant(self):
        for level, rule in ((5, "aucun"), (6, "moitie")):
            e = mk("Magicien", level, "École d'Évocation")
            self.assertEqual(e.spell_resolution("Aspersion d'acide")["succes"], rule)
        self.assertEqual(mk("Magicien", 6, "École d'Illusion").spell_resolution("Aspersion d'acide")["succes"], "aucun")


if __name__ == "__main__":
    unittest.main()
