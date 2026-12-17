"""v55 : objets sur mesure tenus en main ou portés en armure, sorts accordés par le MJ (retours de l'interface web)."""
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from core.data_loader import Database  # noqa: E402
from core.engine import Engine  # noqa: E402

DB = Database(ROOT / "data")


def fresh():
    ch = Engine.new_character(DB)
    ch.classes = [{"nom": "Guerrier", "niveau": 3, "sous_classe": "", "pv_jets": []}]
    e = Engine(DB, ch)
    e.normalize()
    return e, ch


def doll(e):
    return {k: v["nom"] for k, v in e.paperdoll().items()}


class ObjetSurMesureTenuTests(unittest.TestCase):
    def test_baton_tenu_en_main_et_attaque_comme_baton_de_combat(self):
        e, ch = fresh()
        name = e.add_custom_magic_item("armure de terreur", "Bâton", "rare")   # le nom ne décide plus de la case
        i = len(ch.objets_magiques) - 1
        self.assertEqual(ch.objets_magiques[i]["base"], "Bâton de combat")
        ok, _msg = e.equip_from_bag(e.bag_key(i))
        self.assertTrue(ok)
        self.assertEqual(doll(e)["main_principale"], name + " (Bâton de combat)")
        self.assertEqual(ch.armes_cac[0]["nom"], "Bâton de combat")
        self.assertTrue(e.weapon_stats(ch.armes_cac[0]))

    def test_baguette_en_main_libre_puis_remplacee(self):
        e, ch = fresh()
        e.add_custom_magic_item("Bâton d'ordre", "Bâton", "rare")
        e.equip_from_bag(e.bag_key(0))
        e.add_custom_magic_item("Baguette d'ordre", "Baguette", "rare", case="mains")
        ok, _msg = e.equip_from_bag(e.bag_key(1))
        self.assertTrue(ok)
        self.assertEqual(doll(e)["main_secondaire"], "Baguette d'ordre")      # la main libre d'abord
        ok, msg = e.equip_from_bag(e.bag_key(1), "main_principale")
        self.assertIn("remplace", msg)
        self.assertEqual(doll(e)["main_principale"], "Baguette d'ordre")
        self.assertFalse(ch.objets_magiques[0]["equipe"])
        e.equip_from_bag(e.bag_key(0), "main_principale")                     # le bâton revient : la baguette part
        self.assertFalse(ch.objets_magiques[1]["equipe"])

    def test_case_armure_libere_l_armure(self):
        e, ch = fresh()
        ch.equipement.append({"nom": "Cotte de mailles", "qte": 1})
        e.equip_from_bag("Cotte de mailles", "armure")
        e.add_custom_magic_item("Plastron d'ombre", "Armure", "rare", case="armure")
        e.equip_from_bag(e.bag_key(len(ch.objets_magiques) - 1))
        self.assertEqual(doll(e)["armure"], "Plastron d'ombre")
        self.assertEqual(ch.armure["nom"], "Aucune armure")
        e.equip_from_bag("Cotte de mailles", "armure")
        self.assertFalse(ch.objets_magiques[-1]["equipe"])

    def test_aucune_case(self):
        e, ch = fresh()
        e.add_custom_magic_item("Pierre porte-bonheur", "Objet merveilleux", case="aucune")
        e.equip_from_bag(e.bag_key(0))
        self.assertTrue(ch.objets_magiques[0]["equipe"])
        self.assertEqual(ch.objets_magiques[0].get("emplacement", ""), "")


class SortsDuMJTests(unittest.TestCase):
    def test_quatre_modes(self):
        from core.engine_extras import GM_USAGES
        self.assertEqual(GM_USAGES, ["À volonté", "Avec vos emplacements de sort", "1 fois par repos long",
                                     "1 fois par repos court"])

    def test_compteur_et_tuile(self):
        e, ch = fresh()
        e.add_gm_spell("Appel de destrier supérieur", "1 fois par repos long")
        e.add_gm_spell("Boule de feu", "1 fois par repos court")
        tiles = {t["id"]: t for t in e.turn_actions()}
        steed = tiles["sort:Appel de destrier supérieur"]          # 10 minutes d'incantation : tuile quand même
        self.assertEqual(steed["type"], "Gratuit")
        self.assertFalse(steed["ref"]["emplacement"])
        key = e.gm_spell_key("Boule de feu")
        self.assertEqual(tiles["sort:Boule de feu"]["ref"]["limite"], key)
        e.spend_granted_limit(key)
        tile = next(t for t in e.turn_actions() if t["id"] == "sort:Boule de feu")
        self.assertFalse(tile["disponible"])
        self.assertIn("repos court", tile["raison"])
        e.short_rest()
        self.assertEqual(e.granted_limit_left(key), 1)
        steed_key = e.gm_spell_key("Appel de destrier supérieur")
        e.spend_granted_limit(steed_key)
        e.short_rest()
        self.assertEqual(e.granted_limit_left(steed_key), 0)
        e.long_rest()
        self.assertEqual(e.granted_limit_left(steed_key), 1)


if __name__ == "__main__":
    unittest.main()


def dragonborn(race, edition="2014", color="", level=1):
    ch = Engine.new_character(DB)
    ch.race, ch.edition_mode, ch.ascendance_raciale = race, edition, color
    ch.classes = [{"nom": "Magicien", "niveau": level, "sous_classe": "", "pv_jets": [], "edition": int(edition)}]
    e = Engine(DB, ch)
    e.normalize()
    return e


def breath_tiles(e):
    return [t for t in e.turn_actions() if t["id"] in ("classe:souffle", "classe:potion_souffle")]


class SouffleDraconiqueTests(unittest.TestCase):
    """Retour web : une tuile de souffle par personnage, nommée et dessinée selon l'élément, teintée selon le
    dragon d'origine ; DD affiché avec les dégâts ; Potion de souffle enflammé : 3 souffles puis fin de l'état."""

    def test_une_tuile_par_drakeide_des_le_niveau_1(self):
        for race, ed, color, name in (("Drakéide", "2014", "Rouge", "Souffle draconique — feu"),
                                      ("Drakéide (2024)", "2024", "Bleu", "Souffle draconique — foudre"),
                                      ("Drakéide chromatique", "2014", "Vert", "Souffle draconique — poison"),
                                      ("Drakéide métallique", "2014", "Argent", "Souffle draconique — froid"),
                                      ("Drakéide diamantin", "2014", "Améthyste", "Souffle draconique — force")):
            e = dragonborn(race, ed, color)
            tiles = breath_tiles(e)
            self.assertEqual([t["nom"] for t in tiles], [name], race)
            a = next(x for x in e.race_actions() if x["id"] == "souffle")
            self.assertEqual(a["teinte"], AS.BREATH_TINTS[color])
            res = e.use_turn_action("classe:souffle")
            self.assertEqual(res["degats"].save["dd"], 8 + e.prof + e.mod("Constitution"))

    def test_drakeide_2024_choisit_sa_couleur(self):
        e = dragonborn("Drakéide (2024)", "2024")
        self.assertIn("ascendance_raciale", [s["key"] for s in e.option_sets()])
        self.assertEqual(dragonborn("Drakéide (2024)", "2024", "Or", 5).breath_weapon()["degats"], "2d10")
        self.assertIn("resist_feu", dragonborn("Drakéide (2024)", "2024", "Or").innate_effects())

    def test_dessins_par_element(self):
        from core import action_icons as AI
        bodies = {AI.action_body(AS.breath_tile_name(t)) for t in AS.EMISSIONS}
        self.assertEqual(len(bodies), len(AS.EMISSIONS))

    def test_potion_de_souffle_enflamme(self):
        e, ch = fresh()
        e.add_effect("potion_souffle")
        for i in range(3):
            self.assertEqual([t["nom"] for t in breath_tiles(e)], ["Souffle enflammé (potion)"])
            res = e.use_class_action("potion_souffle")
            self.assertTrue(res["ok"])
            self.assertEqual((res["degats"].formula, res["degats"].save["dd"]), ("4d6", 13))
        self.assertNotIn("potion_souffle", ch.effets_actifs)
        self.assertEqual(breath_tiles(e), [])

    def test_prerequis_drakeide(self):
        e = dragonborn("Drakéide", "2014", "Rouge")
        self.assertEqual(e.feat_status("Peur du dragon")[0], "ok")
        self.assertEqual(dragonborn("Humain").feat_status("Peur du dragon")[0], "ko")


from core import art_souffles as AS  # noqa: E402


def hero(cls, level=1, edition="2014", sub="", race="Humain", background="Soldat"):
    ch = Engine.new_character(DB)
    ch.race, ch.edition_mode, ch.historique = race, edition, background
    ch.classes = [{"nom": cls, "niveau": level, "sous_classe": sub, "pv_jets": [], "edition": int(edition)}]
    e = Engine(DB, ch)
    e.normalize()
    return e


class AptitudesRetoursWebTests(unittest.TestCase):
    """Retours web, lot 4 : Marées du chaos (avantage au prochain d20), Déluge de coups, maîtrises de compétence
    limitées à la liste de la classe, JS des traits raciaux."""

    def test_marees_du_chaos_avantage_puis_disparait(self):
        from core import dice as D
        e = hero("Ensorceleur", 1, sub="Magie sauvage")
        e.on_tides_used()
        self.assertIn("maree_chaos", e.ch.effets_actifs)
        init = D.RollSpec("Initiative", "test", [])
        self.assertFalse(e.tides_advantage(init))         # l'initiative ne le consomme pas
        spec = e.skill_spec("Athlétisme")
        self.assertTrue(e.tides_advantage(spec))
        self.assertIn("Marées du chaos", spec.avantage)
        self.assertNotIn("maree_chaos", e.ch.effets_actifs)
        self.assertFalse(e.tides_advantage(e.skill_spec("Athlétisme")))

    def test_deluge_de_coups(self):
        e = hero("Moine", 10)
        e.start_combat()
        t = next(t for t in e.turn_actions() if t["id"] == "classe:deluge_coups")
        self.assertFalse(t["disponible"])                 # 2014 : après l'action Attaquer
        e.use_turn_action("arme:mains_nues")
        res = e.use_turn_action("classe:deluge_coups")
        self.assertTrue(res["ok"])
        self.assertEqual((res["frappes"], res["degats"].formula.split("d")[1][:1]), (2, "6"))
        e = hero("Moine", 10, "2024")
        e.start_combat()
        res = e.use_turn_action("classe:deluge_coups")    # 2024 : sans condition, 3 frappes au niveau 10
        self.assertTrue(res["ok"])
        self.assertEqual((res["frappes"], res["degats"].formula.split("d")[1][:1]), (3, "8"))
        self.assertIn("point de concentration", res["message"])

    def test_maitrises_dans_la_liste_de_la_classe(self):
        e = hero("Guerrier")
        self.assertIn("Guerrier", e.skill_pick_refusal("Arcanes"))
        self.assertEqual(e.skill_pick_refusal("Acrobaties"), "")
        e = hero("Guerrier", race="Demi-elfe")            # Polyvalence : deux compétences au choix
        self.assertEqual(e.skill_pick_refusal("Arcanes"), "")
        e = hero("Guerrier")
        for n in ("Acrobaties", "Perception"):
            e.ch.competences[n] = {"maitrise": True, "expertise": False}
        e.normalize()
        self.assertIn("déjà choisies", e.skill_pick_refusal("Survie"))
        self.assertEqual(e.skill_pick_refusal("Perception"), "")   # décocher reste possible

    def test_spores_du_myconide_affichent_le_dd(self):
        e = hero("Guerrier", 3, race="Myconide éveillé")
        a = next(a for a in e.race_actions() if "spores" in a["nom"].lower())
        res = e.use_turn_action("classe:" + a["id"])
        self.assertEqual(res["degats"].save["carac"], "Constitution")
        self.assertEqual(res["degats"].save["dd"], 8 + e.prof + e.mod("Constitution"))
