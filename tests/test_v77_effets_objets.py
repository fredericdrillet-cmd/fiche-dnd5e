"""v77 — effets exacts des objets magiques (core/item_effects.py) : la table contre les textes officiels, dépenses,
« une fois par aube », options « Touché ! », réactions défensives."""
from __future__ import annotations

import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from core import effects as FX, item_effects as IE  # noqa: E402
from core.rules import norm  # noqa: E402
from tests.test_v54_audit_objets import DB, gear, make, wear  # noqa: E402


def put(eng, name):
    """Objet équipé, arme et armure comprises, à son état le plus fort."""
    if eng.magic_gear_kind(name):
        gear(eng, name)
    else:
        wear(eng, name)
    e = eng.ch.objets_magiques[-1]
    e["equipe"] = True
    states = eng.evolution_states(e)
    if states:
        e["etat_evolution"] = states[-1]
    return e


def power(eng, cle):
    return next(p for p in eng.magic_item_powers() if p.get("cle") == cle)


def flat(value):
    return list(value) if isinstance(value, tuple) else [value]


class TableTests(unittest.TestCase):
    def test_noms_du_catalogue(self):
        for name in list(IE.EFFETS) + list(IE.AU_TOUCHER) + list(IE.AU_TOUCHER_2) + list(IE.RETIRE):
            self.assertIn(name, DB.magic_items)

    def test_nombres_du_texte_officiel(self):
        bad = []
        for name, rows in IE.EFFETS.items():
            text = re.sub(r"\s+", " ", DB.magic_items[name]["description"])
            low = norm(text)
            for p in rows:
                for dc in flat(p["js"][1]) if p.get("js") else []:
                    if isinstance(dc, int) and not re.search(r"\b{}\b".format(dc), text):
                        bad.append((name, p["cle"], "DD", dc))
                if p.get("js") and norm(p["js"][0]) not in low:
                    bad.append((name, p["cle"], p["js"][0]))
                for dice in flat(p["degats"][0]) if p.get("degats") else []:
                    for one in dice.split(" + "):
                        if one not in text.replace(" d", "d"):
                            bad.append((name, p["cle"], one))
                for m in (() if p.get("arme") or p.get("vecna") else (p.get("vise") or ())[1:2]):
                    if not re.search(r"\b{}(?:,?0+)? ?m".format(str(m).replace(".", "[,.]")), text):
                        bad.append((name, p["cle"], "portée", m))
        for d in (list(IE.AU_TOUCHER.items()), list(IE.AU_TOUCHER_2.items()), IE.AU_TOUCHER_3):
            for name, o in d:
                text = DB.magic_items[name]["description"]
                if o.get("des") and o["des"] not in text or o.get("js") and any(str(x) not in text for x in flat(o["js"][1])):
                    bad.append((name, "touché", o))
        self.assertEqual(bad, [])

    def test_etats_connus_et_tuiles(self):
        for name, rows in IE.EFFETS.items():
            eng = make("Magicien", 12)
            put(eng, name)
            got = {p.get("cle"): p for p in eng.magic_item_powers()}
            self.assertEqual({p["cle"] for p in rows if not p.get("etat_max") or p["etat_max"] > 2} - set(got) - {p["cle"] for p in rows if p.get("vecna")}, set(), name)
            self.assertFalse(any(k.endswith(":effet") for k in (p["id"] for p in got.values())), name)
            for p in rows:
                for fx in (p.get("effet"), p.get("exige")):
                    self.assertTrue(not fx or fx in FX.EFFECTS, (name, fx))
            for t in eng.turn_actions():
                self.assertTrue(t["description"])

    def test_charges_de_l_objet_suffisantes(self):
        for name, rows in IE.EFFETS.items():
            total = IE.item_total(DB.magic_items[name])
            for p in rows:
                if p["cout"]:
                    self.assertGreaterEqual(total, p.get("max") or p["cout"], (name, p["cle"], total))


class UsageTests(unittest.TestCase):
    def test_une_fois_par_aube(self):
        eng = make()
        put(eng, "Fléau de Tiamat")
        p = power(eng, "souffle")
        self.assertEqual(eng.item_type_choices(p["id"]), list(IE.ELEMENTS))
        eng.tile_choice = "froid"
        r = eng.use_turn_action(p["id"])
        self.assertTrue(r["ok"], r)
        rule = r["objet"]["regle"]
        self.assertEqual((rule["degats"], rule["type_degats"], rule["js"]["dd"], rule["js"]["succes"]), ("14d6", "froid", 18, "moitie"))
        eng.new_turn()
        eng.ch.tour_action = False
        t = next(x for x in eng.turn_actions() if x["id"] == p["id"])
        self.assertFalse(t["disponible"])
        self.assertIn("repos long", t["raison"])
        self.assertFalse(eng.use_item_power(p["id"])["ok"])
        eng.recharge_magic_items()
        self.assertTrue(eng.use_item_power(p["id"])["ok"])

    def test_charges_multipliees(self):
        eng = make()
        put(eng, "Anneau du bélier")
        p = power(eng, "belier")
        self.assertEqual(eng.item_count_choice(p["id"])["max"], 3)
        self.assertEqual(eng.use_item_power(p["id"], 2)["regle"]["degats"], "4d10")
        self.assertEqual(eng.item_count_choice(p["id"])["max"], 1)

    def test_consomme(self):
        eng = make()
        put(eng, "Perle de force")
        r = eng.use_item_power(power(eng, "lancer")["id"])
        self.assertEqual(r["regle"]["js"]["carac"], "Dextérité")
        self.assertEqual(eng.ch.objets_magiques, [])

    def test_etat_de_l_objet(self):
        eng = make()
        e = put(eng, "Volonté de la Serre")
        self.assertEqual(power(eng, "souffle_feu")["regle"]["js"]["dd"], 17)
        self.assertEqual(power(eng, "souffle_feu")["regle"]["degats"], "5d6")
        e["etat_evolution"] = eng.evolution_states(e)[0]
        self.assertEqual(power(eng, "souffle_feu")["regle"]["js"]["dd"], 13)

    def test_a_activer_d_abord(self):
        eng = make()
        put(eng, "Bouclier du cuirassé ardent")
        self.assertFalse(eng.use_item_power(power(eng, "coup")["id"])["ok"])
        eng.use_item_power(power(eng, "lave")["id"])
        self.assertIn("objet_ardent", eng.ch.effets_actifs)
        r = eng.use_item_power(power(eng, "coup")["id"])
        self.assertEqual(r["regle"]["js"]["dd"], 8 + eng.prof + eng.mod("Force"))

    def test_sort_mal_lu(self):
        for name, lost in IE.RETIRE.items():
            eng = make()
            put(eng, name)
            self.assertFalse([p for p in eng.magic_item_powers() if p["sort"] in lost], name)

    def test_sorts_gardes(self):
        eng = make()
        put(eng, "Baguette de peur")
        self.assertEqual({p["sort"] or p["cle"] for p in eng.magic_item_powers()}, {"Injonction", "cone"})


class ToucheTests(unittest.TestCase):
    def staff(self, name):
        eng = make()
        put(eng, name)
        eng.ch.armes_cac[0].update(nom="Bâton de combat")
        return eng, eng.ch.armes_cac[0]

    def test_baton_percussif(self):
        eng, slot = self.staff("Bâton percussif")
        opts = [o for o in eng.on_hit_options(slot) if o["key"].startswith("objet:")]
        self.assertEqual([o["dice"] for o in opts], ["1d6", "2d6", "3d6"])
        out = eng.apply_on_hit(opts, [opts[2]["key"], opts[0]["key"]])
        self.assertEqual([d for _l, d in out], ["1d6"])   # une seule case du groupe
        self.assertEqual(eng.ch.objets_magiques[0]["charges_utilisees"], 1)

    def test_baton_de_fletrissement(self):
        eng, slot = self.staff("Bâton de flétrissement")
        o = next(o for o in eng.on_hit_options(slot) if o["key"].startswith("objet:"))
        self.assertEqual(eng.apply_on_hit([o], [o["key"]])[0][1], "2d10")
        self.assertEqual(eng.last_on_hit_saves[0]["dd"], 15)

    def test_tonnerre_une_fois_par_aube(self):
        eng, slot = self.staff("Bâton de tonnerre et de foudre")
        opts = [o for o in eng.on_hit_options(slot) if o["key"].startswith("objet:")]
        self.assertEqual(len(opts), 2)
        eng.apply_on_hit(opts, [o["key"] for o in opts])
        self.assertFalse([o for o in eng.on_hit_options(slot) if o["key"].startswith("objet:")])

    def test_arme_tenue_seulement(self):
        eng = make()
        slot = gear(eng, "Tueuse de géants")
        self.assertTrue([o for o in eng.on_hit_options(slot) if o["key"].startswith("objet:")])
        self.assertFalse([o for o in eng.on_hit_options({"nom": "Dague", "bonus": 0}) if o["key"].startswith("objet:")])


class ArmesParticulieresTests(unittest.TestCase):
    def opts(self, name, crit=False, state=None):
        eng = make()
        slot = gear(eng, name)
        if state is not None:
            e = eng.ch.objets_magiques[-1]
            e["etat_evolution"] = eng.evolution_states(e)[state]
        return eng, slot, [o for o in eng.on_hit_options(slot, crit=crit) if o["key"].startswith("objet:")]

    def test_fouet_des_ombres(self):
        for state, n, dc in ((0, 2, 13), (1, 3, 15), (2, 4, 17)):
            eng, slot, opts = self.opts("Fouet des ombres", state=state)
            self.assertEqual((len(opts), {o["save"]["dd"] for o in opts}), (n, {dc}))
        eng.apply_on_hit(opts, [o["key"] for o in opts[:2]])
        self.assertEqual(len(eng.last_on_hit_saves), 1)   # un seul poison par coup
        eng.apply_on_hit(opts, [opts[1]["key"]])
        self.assertNotIn("Yeux morts", " ".join(o["label"] for o in eng.on_hit_options(slot)))   # une fois par aube

    def test_vingt_naturel(self):
        for name in ("Voleuse des neuf vies", "Fendeur d'orcs"):
            self.assertFalse(self.opts(name)[2], name)
            self.assertTrue(self.opts(name, True)[2][0]["save"]["chute"], name)

    def test_blessure_une_fois_par_tour(self):
        eng, slot, opts = self.opts("Épée mordante")
        eng.ch.combat_etat = {"round": 1}
        eng.apply_on_hit(opts, [opts[0]["key"]])
        self.assertEqual(eng.last_on_hit_fx[0]["continu"]["f"], "1d4")
        self.assertFalse([o for o in eng.on_hit_options(slot) if o["key"].startswith("objet:")])

    def test_attaque_avec_l_arme_tenue(self):
        eng = make()
        gear(eng, "Cimeterre de rapidité")
        p = next(p for p in eng.magic_item_powers() if p["cle"] == "rapide")
        self.assertEqual((p["type"], p["regle"]["arme"]), ("Action bonus", eng.ch.objets_magiques[-1]["uid"]))
        eng.ch.armes_cac[0]["objet"] = ""
        self.assertFalse([p for p in eng.magic_item_powers() if p.get("cle") == "rapide"])

    def test_ressources_rendues(self):
        eng = make()
        put(eng, "Tambour de cadence")
        p = next(p for p in eng.magic_item_powers() if p["cle"] == "cadence")
        self.assertFalse(eng.use_item_power(p["id"])["ok"])   # rien à récupérer
        eng.ch.classes = [{"nom": "Barde", "niveau": 5, "sous_classe": ""}]
        eng.ch.scores_manuel["Charisme"] = eng.ch.scores_achat["Charisme"] = eng.ch.bonus_divers["Charisme"] = 8
        eng.set_resource_used("inspiration", 2)
        self.assertTrue(eng.use_item_power(p["id"])["ok"])
        self.assertEqual(eng.resource_used("inspiration"), 1)
        self.assertFalse(eng.use_item_power(p["id"])["ok"])


class BonusLusTests(unittest.TestCase):
    def test_bonus_d_arme(self):
        from core.magic_gear import text_weapon_bonus
        want = {"Tueuse de dragons": 1, "Épée radieuse": 2, "Marteau de lancer nain": 3, "Marteau de tonnerre": 1, "Vengeresse sacrée": 3,
                "Épée de réponse": 3, "Marque-page": 3, "Perceur": 1, "Lame sanguinaire": 0}
        self.assertEqual({n: text_weapon_bonus(DB.magic_items[n]) for n in want}, want)

    def test_bonus_de_sorts_et_caracteristiques(self):
        for name, cls, want in (("Sceptre du gardien des pactes +2", "Occultiste", (2, 2)), ("Sceptre du gardien des pactes +2", "Barde", (0, 0)),
                                ("Robe de l'archimage", "Magicien", (2, 2)), ("Talisman du bien ultime", "Clerc", (2, 0))):
            eng = make()
            put(eng, name)
            got = eng.item_spell_bonuses(cls)
            self.assertEqual((got["attaque"], got["dd"]), want, name + cls)
        for name, ab, delta in (("Orbe du Voile", "Sagesse", 2), ("Pierre de Ioun (commandement)", "Charisme", 2)):
            eng = make()
            before = eng.score(ab)
            put(eng, name)
            self.assertEqual(eng.score(ab), before + delta, name)
        eng = make()
        put(eng, "Main de Vecna")
        self.assertEqual(eng.score("Force"), 20)
        eng = make()
        eng.ch.bonus_divers = {"Sagesse": 11}
        put(eng, "Orbe du Voile")
        self.assertEqual(eng.score("Sagesse"), 22)

    def test_main_et_oeil_de_vecna(self):
        """Chacun ses 8 charges et ses sorts (DD 18) ; les deux ensemble : gelée, Souhait (30 jours), poison, 1d10 PV par tour."""
        eng = make()
        put(eng, "Main de Vecna")
        sorts = lambda e: {p["sort"]: p["cout"] for p in e.magic_item_powers() if p["sort"]}
        self.assertEqual(sorts(eng), {"Doigt de mort": 5, "Sommeil": 1, "Lenteur": 2, "Téléportation": 3})
        self.assertFalse(any("gelée" in p["nom"] for p in eng.magic_item_powers()))
        self.assertNotIn("empoisonne", eng.item_condition_immunities())
        self.assertEqual(eng.vecna_turn_start(), [])
        res = eng.use_item_power(next(p["id"] for p in eng.magic_item_powers() if p["sort"] == "Doigt de mort"))
        self.assertIn("Suggestion", res["message"])
        self.assertIn("charges : 3 / 8", res["message"])
        put(eng, "Œil de Vecna")
        self.assertEqual({k: v for k, v in sorts(eng).items() if k not in ("Doigt de mort", "Sommeil", "Lenteur", "Téléportation")},
                         {"Clairvoyance": 2, "Couronne du dément": 1, "Désintégration": 4, "Domination de monstre": 5, "Mauvais œil": 4,
                          "Souhait": 0})
        res = eng.use_item_power(next(p["id"] for p in eng.magic_item_powers() if p["sort"] == "Désintégration"))
        self.assertIn("charges : 4 / 8", res["message"])      # réserve à part de celle de la Main
        self.assertIn("d100", res["message"])
        self.assertIn("empoisonne", eng.item_condition_immunities())
        self.assertIn("poison", [t for t, _ in eng.defenses()["immunites"]])
        self.assertTrue(any("Vision véritable" in s for s in eng.passive_senses()))
        wish = next(p["id"] for p in eng.magic_item_powers() if p["sort"] == "Souhait")
        self.assertTrue(eng.use_item_power(wish)["ok"])
        self.assertIn("30 jours", eng.use_item_power(wish)["message"])
        for _ in range(30):
            eng.recharge_magic_items()
        self.assertTrue(eng.use_item_power(wish)["ok"])
        eng.ch.pv_actuels = 1
        eng.vecna_turn_start()
        self.assertGreater(eng.ch.pv_actuels, 1)
        eng.ch.pv_actuels = 0
        self.assertEqual(eng.vecna_turn_start(), [])

    def test_icone_du_sort_lance_par_l_objet(self):
        from core.tile_icons import tile_icon
        eng = make()
        put(eng, "Main de Vecna")
        got = {tile_icon(t)[:2] for t in eng.turn_actions() if t["id"].startswith("objet:")}
        self.assertEqual(got, {("sort", s) for s in ("Doigt de mort", "Sommeil", "Lenteur", "Téléportation")})

    def _spells(self, name):
        eng = make()
        put(eng, name)
        return eng, {p["sort"]: p for p in eng.magic_item_powers() if p["sort"]}

    def test_sorts_cites_mais_pas_lances(self):
        for name in ("Épée vengeresse", "Armure de vulnérabilité", "Robe de vision totale", "Grimoire Infinitus", "Clé-charme"):
            self.assertEqual(self._spells(name)[1], {}, name)
        self.assertNotIn("Souhait", self._spells("Épée de Kas")[1])

    def test_instruments_de_barde(self):
        eng, got = self._spells("Harpe d'Anstruth")
        self.assertEqual(set(got), {"Contrôle du climat", "Soins", "Mur d'épines", "Vol", "Invisibilité", "Lévitation",
                                    "Protection contre le mal et le bien"})
        self.assertEqual((got["Soins"]["niveau"], got["Soins"]["type"]), (5, "Action"))
        self.assertTrue(eng.use_item_power(got["Vol"]["id"])["ok"])
        self.assertFalse(eng.use_item_power(got["Vol"]["id"])["ok"])          # une fois par sort…
        self.assertTrue(eng.use_item_power(got["Soins"]["id"])["ok"])
        eng.recharge_magic_items()
        self.assertTrue(eng.use_item_power(got["Vol"]["id"])["ok"])           # … jusqu'à l'aube

    def test_limites_des_sorts_d_objet(self):
        eng, got = self._spells("Bâton des collines enracinées")              # la rune ne sert qu'une fois, pour l'un ou l'autre
        self.assertTrue(eng.use_item_power(got["Immobilisation de personne"]["id"])["ok"])
        self.assertFalse(eng.use_item_power(got["Communication avec les plantes"]["id"])["ok"])
        eng, got = self._spells("Hache des seigneurs nains")
        self.assertTrue(eng.use_item_power(got["Téléportation"]["id"])["ok"])
        for ok in (False, False, True):
            eng.recharge_magic_items()
            self.assertEqual(eng.use_item_power(got["Téléportation"]["id"])["ok"], ok)
        eng, got = self._spells("Gemme élémentaire")
        n = len(eng.ch.objets_magiques)
        self.assertTrue(eng.use_item_power(got["Invocation d'élémentaire"]["id"])["ok"])
        self.assertEqual(len(eng.ch.objets_magiques), n - 1)
        eng, got = self._spells("Charme de Botte-de-paille")
        for _ in range(3):
            eng.recharge_magic_items()                                         # trois utilisations en tout, sans recharge
            self.assertTrue(eng.use_item_power(got["Forme éthérée"]["id"])["ok"])
        self.assertEqual(len(eng.ch.objets_magiques), n - 1)
        eng, got = self._spells("Heaume scintillant")
        pid, casts = got["Rayons prismatiques"]["id"], 0
        while eng.use_item_power(pid)["ok"]:
            casts += 1
        self.assertTrue(1 <= casts <= 10)
        self.assertTrue(eng.use_item_power(got["Boule de feu"]["id"])["ok"])
        eng, got = self._spells("Robe aux étoiles")
        self.assertEqual((got["Projectile magique"]["niveau"], got["Projectile magique"]["charges"]), (5, 6))
        eng, got = self._spells("Collier de perles de prière")
        n = got["Soins"]["charges"]
        for _ in range(n):
            self.assertTrue(eng.use_item_power(got["Soins"]["id"])["ok"])
        self.assertFalse(eng.use_item_power(got["Soins"]["id"])["ok"])
        eng.recharge_magic_items()
        self.assertTrue(eng.use_item_power(got["Soins"]["id"])["ok"])

    def test_regles_du_parchemin(self):
        eng = make()
        self.assertEqual([eng.scroll_stats(n)["dd"] for n in range(10)], [13, 13, 13, 15, 15, 17, 17, 18, 18, 19])
        self.assertEqual(eng.quick_tile_type("Parchemin de sort : Bouclier"), "Réaction")
        self.assertEqual(eng.quick_tile_type("Parchemin de sort : Boule de feu"), "Action")
        self.assertEqual(eng.scroll_reading("Souhait")["hors_liste"], not eng.casters())

    def test_action_de_chaque_sort_d_objet(self):
        self.assertEqual({p["type"] for p in self._spells("Bâton du thaumaturge")[1].values()}, {"Action"})   # était « Réaction »
        self.assertEqual({p["type"] for p in self._spells("Grovelthrash")[1].values()}, {"Action"})
        self.assertEqual({p["type"] for p in self._spells("Collier de perles de prière")[1].values()}, {"Action bonus"})
        self.assertEqual(self._spells("Bracelet bienfaisant de Bigby")[1]["Main de Bigby"]["niveau"], 9)
        self.assertEqual(self._spells("Mastix, le fouet d'Érèbe")[1]["Cercle de mort"]["stats"]["dd"], 18)

    def test_ancien_objet_double_de_vecna(self):
        eng = make()
        eng.ch.objets_magiques = [{"nom": "Oeil et Main de Vecna", "bonus": 0, "equipe": True, "harmonise": True, "charges_utilisees": 3}]
        eng.normalize()
        eng.normalize()
        self.assertEqual([e["nom"] for e in eng.ch.objets_magiques], ["Main de Vecna", "Œil de Vecna"])
        self.assertTrue(eng.vecna_pair())

    def test_cout_et_niveau_des_sorts_d_objet(self):
        def rows(name):
            eng = make()
            put(eng, name)
            return {p["sort"]: (p["niveau"], p["cout"], bool(p["multi"])) for p in eng.magic_item_powers() if p["sort"]}
        got = rows("Bâton du thaumaturge")
        self.assertEqual((got["Boule de feu"], got["Lumière"][1], got["Verrou magique"][1]), ((7, 7, False), 0, 0))
        self.assertEqual(rows("Bâton de surpuissance")["Éclair"], (5, 5, False))
        got = rows("Orbe des dragons")
        self.assertEqual((got["Soins"][:2], got["Détection de la magie"][1], "Suggestion" in got), ((5, 3), 0, False))
        self.assertEqual(rows("Bâton de feu")["Mur de feu"], (4, 4, False))
        self.assertEqual(rows("Baguette de boules de feu")["Boule de feu"], (3, 1, True))

    def test_objets_manies_comme_des_armes(self):
        from core.magic_gear import WIELDED
        want = {"baton de fletrissement": 0, "baton des collines enracinees": 1, "baton des forets": 2, "baton de surpuissance": 2,
                "baton de tonnerre et de foudre": 2, "baton du thaumaturge": 2}
        seen = set()
        for name, item in DB.magic_items.items():
            from core.magic_gear import wielded_base
            base = wielded_base(item)
            if not base:
                continue
            seen.add(norm(name))
            eng = make()
            slot = gear(eng, name)
            self.assertIsNotNone(slot, name)
            self.assertEqual((slot["nom"], slot["bonus"]), (base, want.get(norm(name), 3)), name)
        self.assertEqual(len(seen), len(WIELDED))

    def test_des_sans_doublon(self):
        for name, always, cond, hit in (("Bâton percussif", 0, 0, 3), ("Baguette d'Orcus", 1, 0, 0), ("Bâton de l'Oublié", 1, 0, 0),
                                        ("Épée de Kas", 0, 1, 0), ("Sceptre de puissance seigneuriale", 0, 0, 2)):
            eng = make()
            slot = gear(eng, name)
            a, c = eng.item_damage_riders(slot)
            opts = [o for o in eng.on_hit_options(slot) if o["key"].startswith("objet:")]
            self.assertEqual((len(a), len(c), len(opts)), (always, cond, hit), name)

    def test_anciens_batons_repris(self):
        eng = make()
        for main, bound in (("", True), ("Bâton de combat", True), ("Dague", False)):
            eng.ch.armes_cac[0] = {"nom": main, "bonus": 0, "maitrise": None}
            eng.ch.objets_magiques = [{"nom": "Bâton des forêts", "bonus": 0, "equipe": True, "harmonise": True}]
            eng.normalize()
            e = eng.ch.objets_magiques[0]
            self.assertTrue(e["equipe"] and e["harmonise"], main)
            self.assertEqual((bool(e.get("base")), eng.ch.armes_cac[0]["bonus"]), (bound, 2 if bound else 0), main)

    def test_kas_et_bavoir(self):
        eng = make()
        slot = gear(eng, "Épée de Kas")
        self.assertEqual(eng.weapon_attack_spec(slot).crit_min, 19)
        self.assertIn("1d10", str([t.dice for t in eng.initiative_spec().terms]))
        eng = make()
        put(eng, "Bavoir du boucher")
        for weapon, crit in (("Épée longue", 19), ("Gourdin", 20)):
            eng.ch.armes_cac[0] = {"nom": weapon, "bonus": 0, "maitrise": None}
            self.assertEqual(eng.weapon_attack_spec(eng.ch.armes_cac[0]).crit_min, crit, weapon)

    def test_resistances_exactes(self):
        def hit(eng, kind, magical=False):
            return eng.damage_after_defenses(20, kind, magical)[0]
        for name, kind in (("Bottes des terres gelées", "froid"), ("Armure vivante", "psychique"), ("Armure d'invulnérabilité", "tranchants"),
                           ("Anneau de contrôle des élémentaires du feu", "feu")):
            eng = make()
            put(eng, name)
            self.assertEqual(hit(eng, kind), 10, name)
        eng = make()
        put(eng, "Armure d'invulnérabilité")
        self.assertEqual(hit(eng, "tranchants", True), 20)
        eng.ch.effets_actifs.append("objet_invulnerable")
        self.assertEqual((hit(eng, "tranchants"), hit(eng, "tranchants", True)), (0, 20))
        eng = make()
        put(eng, "Armure de vulnérabilité")
        eng.ch.objets_magiques[-1]["resistance_choisie"] = "perforant"
        self.assertEqual([hit(eng, k) for k in ("perforants", "tranchants", "contondants")], [10, 40, 40])

    def test_armure_vivante_et_orbe(self):
        self.assertEqual([make().magic_gear_tier(DB.magic_items[n]) for n in ("Armure vivante", "Bouclier antiprojectiles")], [1, 0])
        eng = make()
        before = eng.concentration_save_spec(10).flat, eng.save_spec("Constitution").flat
        put(eng, "Orbe de Skoraeus")
        self.assertEqual((eng.concentration_save_spec(10).flat, eng.save_spec("Constitution").flat), (before[0] + 2, before[1]))

    def test_type_choisi_par_le_mj(self):
        from core.item_passives import type_question
        eng = make()
        self.assertTrue(type_question(DB.magic_items["Armure de résistance"]))
        slot = gear(eng, "Arme de courroux du dragon", "Épée longue")
        e = eng.ch.objets_magiques[-1]
        e["resistance_choisie"] = "froid"
        for state, dice in (("Endormie", ""), ("Agitée", "1d6"), ("Ascendante", "3d6")):
            e["etat_evolution"] = state
            eng.normalize()
            got = eng.item_damage_riders(slot)[0]
            self.assertEqual([(d, t) for _l, d, t in got], [(dice, "froid")] if dice else [], state)
        p = [p for p in eng.magic_item_powers() if p.get("regle")]
        self.assertEqual([(x["regle"]["degats"], x["regle"]["type_degats"], x["regle"]["js"]["dd"]) for x in p], [("12d6", "froid", 18)])

    def test_des_supplementaires(self):
        for name, n in (("Tueuse de dragons", 1), ("Tueuse de cadavres", 1), ("Arme axiomatique", 1), ("Marteau de lancer nain", 2)):
            eng = make()
            self.assertEqual(len(eng.item_damage_riders(gear(eng, name))[1]), n, name)
        eng = make()
        opts = [o for o in eng.on_hit_options(gear(eng, "Fléau de Tiamat")) if o["key"].startswith("objet:")]
        self.assertEqual(len(eng.apply_on_hit(opts, [o["key"] for o in opts])), 1)   # un seul type

    def test_une_seule_sauvegarde(self):
        base = {r["carac"]: r["bonus"] for r in make().save_rows()}
        for name, ab in (("Chronolomètre", "Intelligence"), ("Boucle dimensionnelle", "Force"), ("Engrenage lointain", "Charisme"),
                         ("Rotor de retour", "Constitution"), ("Horloge de voyage", "Dextérité"), ("Roue des étoiles", "Sagesse")):
            eng = make()
            put(eng, name)
            self.assertEqual({r["carac"]: r["bonus"] - base[r["carac"]] for r in eng.save_rows() if r["bonus"] != base[r["carac"]]}, {ab: 1}, name)

    def test_force_du_marteau(self):
        eng = make()
        slot = gear(eng, "Marteau de tonnerre")
        wear(eng, "Gantelets de puissance d'ogre")
        self.assertEqual(eng.score("Force"), 19)          # il manque le ceinturon
        p = next(p for p in eng.magic_item_powers() if p["cle"] == "lancer")
        self.assertIn("ceinturon", eng.use_item_power(p["id"])["message"])
        wear(eng, "Ceinturon de force de géant des collines")
        self.assertEqual(eng.score("Force"), 25)
        self.assertTrue(eng.use_item_power(p["id"])["ok"])
        self.assertTrue([o for o in eng.on_hit_options(slot, crit=True) if "Fléau des géants" in o["label"]])


class DefenseTests(unittest.TestCase):
    def test_embleme_gardien(self):
        eng = make()
        put(eng, "Emblème gardien")
        o = next(o for o in eng.defense_options("attaque") if o.get("objet"))
        self.assertTrue(eng.use_defense(o)["normal"])
        self.assertEqual(eng.ch.objets_magiques[0]["charges_utilisees"], 1)

    def test_gants(self):
        eng = make()
        put(eng, "Gants piégeurs de projectiles")
        self.assertFalse([o for o in eng.defense_options("degats", melee=True) if o.get("objet")])
        o = next(o for o in eng.defense_options("degats", melee=False) if o.get("objet"))
        self.assertGreaterEqual(eng.use_defense(o)["reduction"], 0)


if __name__ == "__main__":
    unittest.main()
