"""
Mécaniques de sous-classe « de niche » (v53) — logique pure mélangée à Engine. L'interface fait les dés animés
et les questions ; le moteur garde l'état (ch.etat_classe) et applique les effets.

Lot 1 — tables et réserves
  - Ensorceleur, Magie sauvage : Excès de magie sauvage (d100 ; deux tirages au niveau 14), déclenché par le MJ ou
    automatiquement au sort suivant après Marée du chaos (qui revient) ; Torrent arcanique (18) rappelé.
  - Barbare, Magie sauvage : Accès sauvage (d8 à chaque rage ; deux dés au 14), effet actif jusqu'à la fin de la
    rage ; Riposte capricieuse (10).
  - Barde, Esprits : Récits d'outre-tombe (dé d'inspiration sur la table, récit « en tête », Raconter).
  - Magicien, Divination : Présage (d20 tirés au repos long, gardés, remplaçant un jet).
  - Magicien, Abjuration : Égide arcanique (réserve de PV qui absorbe les dégâts ; recharge par les sorts
    d'abjuration ; Égide projetée).
Lot 2 — Génie, Crépuscule, Âme divine, Chronurgie / Graviturgie, Fantôme, Astre intérieur.
Lot 3 — Chevalier de l'Écho.
Les tables de magie sauvage sont dans data/tables/magie_sauvage.json (résumés à vérifier avec le livre).
"""
from __future__ import annotations

import json
import math
import random
import re
from functools import lru_cache
from typing import Optional

from . import dice as D
from .paths import get_resource_path
from .rules import norm


@lru_cache(maxsize=1)
def wild_tables() -> dict:
    try:
        with open(get_resource_path("data/tables/magie_sauvage.json"), encoding="utf-8") as fh:
            return json.load(fh)
    except (OSError, ValueError):
        return {"ensorceleur": [], "barbare": []}


def surge_text(roll: int) -> tuple[str, str]:
    """(plage « 37-38 », texte) d'un d100 sur la table Excès de magie sauvage."""
    rows = wild_tables().get("ensorceleur", [])
    roll = max(1, min(100, int(roll)))
    idx = (roll - 1) // 2
    lo, hi = idx * 2 + 1, idx * 2 + 2
    label = "{:02d}-{:02d}".format(lo, hi % 100)
    return label, (rows[idx] if idx < len(rows) else "Effet n° {} — voir le livre.".format(label))


def barbarian_surge_text(roll: int) -> str:
    rows = wild_tables().get("barbare", [])
    roll = max(1, min(8, int(roll)))
    return rows[roll - 1] if roll - 1 < len(rows) else "Effet n° {} — voir le livre.".format(roll)


@lru_cache(maxsize=1)
def spirit_tales() -> list[str]:
    """Les 12 lignes de la table Récits des esprits (data/editions)."""
    try:
        with open(get_resource_path("data/editions/classes_fr.json"), encoding="utf-8") as fh:
            data = json.load(fh)
    except (OSError, ValueError):
        return []
    subs = list(data.get("sous_classes", []) or [])
    for c in data.get("classes", []):
        subs += list(c.get("sous_classes", []) or [])
    for sc in subs:
        for t in sc.get("tables", []) or []:
            if norm(t.get("titre", "")).startswith("recits des esprits"):
                return [re.sub(r"^\d+\s*", "", x) for x in t.get("lignes", [])]
    return []


def tale_title(text: str) -> str:
    return text.split(".")[0].strip()


GENIES = {"dao": ("contondants", "contondant"), "djinn": ("tonnerre", "tonnerre"), "efrit": ("feu", "feu"),
          "maride": ("froid", "froid")}


class NicheMixin:
    """Mélangé à Engine."""

    # ------------------------------------------------------------------ outils
    @property
    def etat(self) -> dict:
        if not isinstance(getattr(self.ch, "etat_classe", None), dict):
            self.ch.etat_classe = {}
        return self.ch.etat_classe

    def _sub_level(self, cls: str, frag: str) -> int:
        for e in self.ch.classes:
            if e["nom"] == cls and norm(frag) in norm(self.active_subclass(e)):
                return e["niveau"]
        return 0

    # ================================================================== Lot 1
    # ---- Ensorceleur, Magie sauvage
    def wild_sorcerer_level(self) -> int:
        return self._sub_level("Ensorceleur", "sauvage")

    def on_tides_used(self) -> None:
        """Marée du chaos utilisée : avantage au prochain d20 (état « maree_chaos », v55) ; le prochain sort
        d'ensorceleur de niveau 1+ déclenche un excès (et la rend)."""
        self.add_effect("maree_chaos")
        if self.house_surge_active():                    # v53 : règle de la table — Vague de chaos (1 à 10 sur le d20)
            self.etat["vague_chaos"] = True
            return
        self.etat["maree_utilisee"] = True

    def tides_advantage(self, spec) -> bool:
        """v55 : l'état Marées du chaos donne l'avantage au prochain jet d'attaque, test ou jet de sauvegarde (pas
        l'initiative lancée d'office ni les JS contre la mort), puis il disparaît."""
        if "maree_chaos" not in self.ch.effets_actifs or spec is None:
            return False
        title = norm(getattr(spec, "title", "") or "")
        if getattr(spec, "kind", "") not in ("test", "competence", "sauvegarde", "attaque", "sort") or \
                "initiative" in title or "mort" in title:
            return False
        from . import dice as _D
        spec.avantage = list(spec.avantage) + ["Marées du chaos"]
        _D.sync_mode(spec)
        spec.note = ((spec.note + " — ") if spec.note else "") + "🎲 Marées du chaos : avantage."
        self.remove_effect("maree_chaos")
        return True

    def after_spell_cast(self, spell: dict, slot_level: int) -> None:
        """Après un sort lancé : excès automatique (Magie sauvage), Égide arcanique (Abjuration)."""
        lvl = int(spell.get("niveau") or 0)
        self.surge_due = False
        self.queue_surge_check(spell, slot_level)         # v53 : pic systématique (règle de la table)
        if lvl >= 1 and self.wild_sorcerer_level() and self.etat.get("maree_utilisee") and \
                not self.house_surge_active():
            self.etat["maree_utilisee"] = False
            self.set_resource_used("cap:marees_chaos", 0)
            self.surge_due = True                         # l'interface lance le d100
        if lvl >= 1 and self.abjurer_level() >= 2 and norm(spell.get("ecole", "")).startswith("abjuration"):
            self.charge_ward(max(lvl, int(slot_level or lvl)))

    def surge_rolls_count(self) -> int:
        return 2 if self.wild_sorcerer_level() >= 14 else 1

    def apply_surge(self, roll: int, rng=None) -> str:
        """Applique un résultat de la table Excès de magie sauvage ; renvoie le texte affiché."""
        rng = rng or random
        label, text = surge_text(roll)
        idx = (max(1, min(100, int(roll))) - 1) // 2
        extra = ""
        if idx == 7:
            self.add_effect("ms_regeneration")
        elif idx == 19:
            n = rng.randint(1, 10) + rng.randint(1, 10)
            extra = " → +{} PV".format(self.heal(n))
        elif idx == 25:
            self.add_effect("ms_bouclier")
        elif idx == 29:
            used = list(self.ch.emplacements_utilises)
            lvl = next((i for i, u in enumerate(used) if u > 0), None)
            if lvl is not None:
                self.ch.emplacements_utilises[lvl] -= 1
                extra = " → emplacement de niveau {} récupéré".format(lvl + 1)
        elif idx == 35:
            self.add_effect("ms_resistance")
        elif idx == 44 and "invisible" in self.FX_keys():
            self.add_effect("invisible")
        elif idx == 49:
            self.set_resource_used("sorcellerie", 0)
            extra = " → points de sorcellerie récupérés"
        for key in ("ms_regeneration", "ms_bouclier", "ms_resistance"):
            if key in self.ch.effets_actifs and key not in self.ch.effets_potions:
                self.ch.effets_potions.append(key)       # temporaires (1 minute) : retirés au repos
        return "Excès de magie sauvage {} : {}{}".format(label, text, extra)

    @staticmethod
    def FX_keys():  # noqa: N802
        from . import effects as FX
        return FX.EFFECTS

    # ---- Barbare, Magie sauvage
    def wild_barbarian_level(self) -> int:
        return self._sub_level("Barbare", "magie sauvage")

    def barbarian_surge(self) -> int:
        """Effet d'Accès sauvage en cours (1-8), 0 hors de la rage."""
        return int(self.etat.get("acces_sauvage", 0) or 0) if "rage" in self.ch.effets_actifs else 0

    def barbarian_surge_dc(self) -> int:
        return 8 + self.prof + self.mod("Constitution")

    def set_barbarian_surge(self, roll: int, rng=None) -> str:
        rng = rng or random
        roll = max(1, min(8, int(roll)))
        self.etat["acces_sauvage"] = roll
        text = barbarian_surge_text(roll)
        extra = ""
        if roll == 1:                                    # 1d12 + niveau de barbare (Chaudron de Tasha)
            d12 = rng.randint(1, 12)
            n = d12 + self.class_level("Barbare")
            self.apply_temp_hp(n)
            extra = "\n\n✔ {} PV temporaires (1d12 = {} + niveau {}).".format(n, d12, self.class_level("Barbare"))
        dmg = self.barbarian_surge_damage(roll)
        if dmg:
            extra += "\n✔ JS de {} DD {} (8 + maîtrise + mod. de Constitution).".format(dmg[2], self.barbarian_surge_dc())
        if roll == 6:
            extra += "\n✔ +1 à la CA jusqu'à la fin de la rage."
        if roll == 8:
            extra += "\n✔ Arme tenue : dégâts de force, légère et lancer (6 / 18 m)."
        if roll in (2, 3, 4):
            extra += "\n✔ Tuile d'action bonus disponible jusqu'à la fin de la rage."
        return "Accès sauvage ({}) : {}{}".format(roll, text, extra)

    @staticmethod
    def barbarian_surge_damage(roll: int):
        """(dés, type, JS) des effets d'Accès sauvage qui infligent des dégâts — None sinon."""
        return {1: ("1d12", "nécrotique", "Constitution"), 3: ("1d6", "force", "Dextérité"),
                4: ("1d6", "radiant", "Constitution")}.get(int(roll))

    def galvanize_slot(self, d3: int) -> str:
        """Magie galvanisante (emplacement) sur vous : l'emplacement dépensé le plus élevé de niveau ≤ d3 revient."""
        used = list(self.ch.emplacements_utilises)
        lvl = next((i for i in range(min(3, int(d3)) - 1, -1, -1) if i < len(used) and used[i] > 0), None)
        if lvl is not None:
            self.ch.emplacements_utilises[lvl] -= 1
            return "1d3 = {} : emplacement de niveau {} récupéré.".format(d3, lvl + 1)
        if self.pact()[0] and self.ch.pacte_utilises and self.pact()[1] <= int(d3):
            self.ch.pacte_utilises -= 1
            return "1d3 = {} : emplacement de Pacte récupéré.".format(d3)
        return "1d3 = {} : aucun emplacement dépensé de niveau {} ou moins.".format(d3, d3)

    def surge_d8_count(self) -> int:
        return 2 if self.wild_barbarian_level() >= 14 else 1

    # ---- Barde, Esprits
    def spirits_bard_level(self) -> int:
        return self._sub_level("Barde", "esprits")

    def set_tale(self, roll: int) -> str:
        tales = spirit_tales()
        roll = max(1, min(len(tales) or 12, int(roll)))
        self.etat["recit"] = roll
        return "Récit en tête : {}".format(tale_title(tales[roll - 1])) if tales else ""

    def current_tale(self) -> Optional[dict]:
        n = int(self.etat.get("recit", 0) or 0)
        tales = spirit_tales()
        if not n or n > len(tales):
            return None
        return {"numero": n, "titre": tale_title(tales[n - 1]), "texte": tales[n - 1]}

    def tell_tale(self) -> Optional[dict]:
        tale = self.current_tale()
        self.etat["recit"] = 0
        return tale

    # ---- Magicien, Divination
    def diviner_level(self) -> int:
        return self._sub_level("Magicien", "divination")

    def portent_count(self) -> int:
        lvl = self.diviner_level()
        return 0 if lvl < 2 else 3 if lvl >= 14 else 2

    def set_portents(self, rolls: list[int]) -> None:
        self.etat["presage"] = [int(r) for r in rolls][:self.portent_count()]

    def portents(self) -> list[int]:
        return list(self.etat.get("presage", []) or [])

    def use_portent(self, value: int) -> bool:
        p = self.portents()
        if value not in p:
            return False
        p.remove(value)
        self.etat["presage"] = p
        return True

    # ---- Magicien, Abjuration
    def abjurer_level(self) -> int:
        return self._sub_level("Magicien", "abjuration")

    def ward_max(self) -> int:
        return 2 * self.abjurer_level() + self.mod("Intelligence") if self.abjurer_level() >= 2 else 0

    def ward(self) -> dict:
        w = self.etat.get("egide") or {}
        return {"pv": int(w.get("pv", 0)), "max": self.ward_max(), "active": bool(w.get("cree"))}

    def charge_ward(self, spell_level: int) -> str:
        w = self.etat.setdefault("egide", {})
        if not w.get("cree"):
            w.update(cree=True, pv=self.ward_max())
            return "Égide arcanique créée : {} PV.".format(w["pv"])
        w["pv"] = min(self.ward_max(), int(w.get("pv", 0)) + 2 * int(spell_level))
        return "Égide arcanique rechargée : {} / {} PV.".format(w["pv"], self.ward_max())

    def ward_absorb(self, amount: int) -> tuple[int, int]:
        """(absorbé, reste) : l'égide prend les dégâts en premier."""
        w = self.etat.get("egide") or {}
        if not w.get("cree"):
            return 0, amount
        took = min(int(w.get("pv", 0)), max(0, int(amount)))
        w["pv"] = int(w.get("pv", 0)) - took
        return took, amount - took

    # ================================================================== Lot 2
    def genie_kind(self) -> tuple[str, str, int]:
        """(type de dégâts au pluriel, au singulier, niveau) du patron génie ; ("", "", 0) sinon."""
        for e in self.ch.classes:
            sub = norm(self.active_subclass(e))
            if e["nom"] == "Occultiste" and "genie" in sub:
                for key, (plural, single) in GENIES.items():
                    if key in sub.replace("é", "e"):
                        return plural, single, e["niveau"]
                return "", "", e["niveau"]
        return "", "", 0

    def wish_cooldown(self) -> int:
        return int(self.etat.get("souhait_repos", 0) or 0)

    def use_limited_wish(self, rng=None) -> str:
        n = (rng or random).randint(1, 4)
        self.etat["souhait_repos"] = n
        return "Souhait limité utilisé : indisponible pendant {} repos long{}.".format(n, "s" * (n > 1))

    def twilight_level(self) -> int:
        return self._sub_level("Clerc", "crepuscule")

    def twilight_temp_hp(self, rng=None) -> int:
        return (rng or random).randint(1, 6) + self.class_level("Clerc")

    def divine_soul_level(self) -> int:
        return self._sub_level("Ensorceleur", "ame divine")

    def favored_left(self) -> bool:
        return self.divine_soul_level() >= 1 and self.resource_used("cap:faveur_dieux") < 1

    def spend_favored(self) -> None:
        self.set_resource_used("cap:faveur_dieux", self.resource_used("cap:faveur_dieux") + 1)

    # v55 (demande utilisateur) : capacités de classe qui s'utilisent APRÈS avoir vu le d20, depuis la fenêtre de
    # dés (comme Chance du nombre) ; leur tuile explique seulement. effet : relance (nouveau d20, le nouveau résultat
    # s'impose), vingt (le d20 devient 20), sans_desavantage (relance sans le désavantage), points (+bonus par point
    # dépensé, `max` points au plus).
    AFTER_ROLL = {
        "tueur_ennemis": {"jets": ("attaque",), "effet": "de", "icone": "🏹"},   # v81 : proposé par foe_slayer(), sans tuile
        "cap:inflexible": {"jets": ("sauvegarde",), "effet": "relance", "icone": "🛡"},
        "cap:legende_touche": {"jets": ("attaque",), "effet": "vingt", "icone": "🏆",      # v90
                               "aide": "Attaque d'arme ratée : elle touche, sans être un critique. Une fois par tour."},
        "cap:legende_sauvegarde": {"jets": ("sauvegarde",), "effet": "relance", "icone": "🏆"},
        "cap:ame_diamantee": {"jets": ("sauvegarde",), "effet": "relance", "icone": "💎"},
        "cap:eclair_genie": {"jets": ("sauvegarde", "test", "competence"), "effet": "de", "icone": "💡",
                             "aide": "Réaction : ajoutez votre modificateur d'Intelligence (+{de}) à ce jet."},
        "cap:deviation_arcanique": {"jets": ("sauvegarde",), "effet": "de", "de": "4", "icone": "🛡",   # v87 : +4, sans dé
                                    "aide": "Réaction : +4 à ce jet raté, puis seulement des sorts mineurs jusqu'à la fin de votre prochain "
                                            "tour."},
        "cap:survivant_discipline": {"jets": ("sauvegarde",), "effet": "relance", "icone": "💎"},
        "cap:guidage_magique": {"jets": ("test", "competence"), "effet": "relance", "icone": "✨"},
        "cap:relance_draconique": {"jets": ("test", "competence"), "effet": "relance", "icone": "🐉",   # v88
                                    "titre": ("intimidation", "persuasion")},
        "cap:precision_infaillible": {"jets": ("attaque",), "effet": "relance", "icone": "🎯"},
        "cap:tir_incurve": {"jets": ("attaque",), "effet": "relance", "icone": "🏹"},
        "cap:ricochet_acrobatique": {"jets": ("attaque",), "effet": "relance", "icone": "🔫"},
        "cap:coup_chance": {"jets": ("attaque", "test", "competence"), "effet": "vingt", "icone": "🍀"},
        "cap:chance_ivrogne": {"jets": ("attaque", "test", "competence", "sauvegarde"), "effet": "sans_desavantage",
                               "icone": "🍺"},
        "cap:visee_concentree": {"jets": ("attaque",), "effet": "points", "bonus": 2, "max": 3, "icone": "🎯"},
        # v70 : dé de la capacité ajouté au total (manœuvres sans attaque, Chance du ténébreux, dé psionique…)
        "manoeuvre:attaque-precise": {"jets": ("attaque",), "effet": "de", "icone": "🎯"},
        "manoeuvre:presence-imposante": {"jets": ("test", "competence"), "effet": "de", "icone": "👑",
                                         "titre": ("intimidation", "representation", "persuasion")},
        "manoeuvre:evaluation-tactique": {"jets": ("test", "competence"), "effet": "de", "icone": "🧭",
                                          "titre": ("investigation", "histoire", "perspicacite")},
        "manoeuvre:embuscade": {"jets": ("test", "competence", "initiative"), "effet": "de", "icone": "🌫",
                                "titre": ("discretion", "initiative")},
        "frappes_autoguidees": {"jets": ("attaque",), "effet": "de", "icone": "🧠", "titre": ("lame psychique", "lames psychiques")},
        "savoir_faire": {"jets": ("test", "competence"), "effet": "de", "icone": "🧠"},
        "cap:chance_tenebres": {"jets": ("test", "competence", "sauvegarde"), "effet": "de", "icone": "😈"},
        "cap:capacite_inegalee": {"jets": ("test", "competence"), "effet": "de", "icone": "🎓"},
        "cap:maitre_duelliste": {"jets": ("attaque",), "effet": "relance_avantage", "icone": "🤺"},
        "cap:obstination_fanatique": {"jets": ("sauvegarde",), "effet": "relance", "icone": "🙏"},
        "meta:sort_guide": {"jets": ("sort",), "effet": "relance", "icone": "🔮"},       # v78 : attaque de sort ratée
        "meta:sort_chercheur": {"jets": ("sort",), "effet": "relance", "icone": "🔮"},
        "conduit:frappe-guidee": {"jets": ("attaque",), "effet": "de", "de": "10", "icone": "🔆",   # v71 : +10, sans dé
                                  "aide": "+10 à ce jet d'attaque, après avoir vu le d20."},
    }
    AFTER_ROLL_HELP = {
        "relance": "Relancez le d20 : le nouveau résultat s'impose.",
        "vingt": "Le d20 devient un 20 (une attaque ratée touche, un test raté réussit).",
        "sans_desavantage": "Annulez le désavantage : le jet est relancé normalement.",
        "points": "+{bonus} au jet par point dépensé ({max} au plus).",
        "de": "Lancez {de} et ajoutez-le au total, après avoir vu le d20.",
        "relance_avantage": "Attaque ratée : relancez le d20 avec l'avantage.",
    }

    def after_roll_actions(self, kind: str, mode: str = "", title: str = "") -> list[dict]:
        """Capacités de classe utilisables maintenant sur ce jet de d20 : [{id, nom, effet, aide, max, bonus}].
        `title` : intitulé du jet (v70), pour celles d'une compétence ou d'une arme précise."""
        low = norm(title)
        found = [aid for aid, spec in self.AFTER_ROLL.items() if kind in spec["jets"]
                 and (not spec.get("titre") or any(x in low for x in spec["titre"]))
                 and (spec["effet"] != "sans_desavantage" or mode == "désavantage")]
        if found:                                        # seulement les capacités du personnage
            with self.batch():
                mine = {a["id"]: a for a in self.class_actions()}
            found = [aid for aid in found if aid in mine]
        slayer = self.foe_slayer() if kind == "attaque" else None
        out = [] if not slayer else [{   # v81 : Tueur d'ennemis (rôdeur 20), au jet d'attaque ou aux dégâts
            "id": "tueur_ennemis", "nom": "Tueur d'ennemis", "effet": "de", "icone": "🏹", "max": 1, "bonus": 0,
            "cout": "une fois par tour", "de": str(slayer["bonus"]),
            "aide": "Attaque ratée {} : ajoutez votre modificateur de Sagesse (+{}) au jet. Une fois par tour, au jet d'attaque ou "
                    "aux dégâts.".format(slayer["contre"], slayer["bonus"])}]
        if not found:
            return out
        with self.batch():
            tiles = {t["id"]: t for t in self.turn_actions() if t["id"].startswith("classe:")}
        for aid in found:
            t = tiles.get("classe:" + aid)
            if t is None or not t["disponible"] or mine[aid].get("type") == "Réaction" and self.ch.reaction_utilisee:
                continue
            spec = self.AFTER_ROLL[aid]
            n = 1
            if spec["effet"] == "points":                # autant de points que la ressource le permet
                n = self._after_roll_points(aid, spec["max"])
                if n < 1:
                    continue
            die = str(spec.get("de") or mine[aid].get("formule") or "") if spec["effet"] == "de" else ""
            if spec["effet"] == "de" and not die:
                continue
            out.append({"id": aid, "nom": t["nom"], "effet": spec["effet"], "icone": spec["icone"], "max": n,
                        "bonus": spec.get("bonus", 0), "cout": t.get("cout", ""), "de": die,
                        "aide": (spec.get("aide") or self.AFTER_ROLL_HELP[spec["effet"]]).format(bonus=spec.get("bonus", 0), max=n, de=die)
                        + (" Coût : {}.".format(t["cout"]) if t.get("cout") else "")})
        return out

    def _after_roll_points(self, aid: str, most: int) -> int:
        """Points encore payables pour une capacité « points » (1 par clic dans l'exe)."""
        a = next((x for x in self.class_actions() if x["id"] == aid), None)
        cost = (a or {}).get("cout") or {}
        key = cost.get("ressource") if isinstance(cost, dict) else None
        if not key:
            return most
        tr = self._tracker_by_key().get(key)
        if tr is None or tr.get("total") is None:
            return most
        each = int(cost.get("n") or 1)
        return max(0, min(most, (tr["total"] - self.resource_used(key)) // max(1, each)))

    def use_after_roll(self, aid: str, kind: str, mode: str = "", points: int = 1, title: str = "", rng=None) -> dict:
        """Dépense la capacité (ressource et économie d'action) : {ok, effet, bonus, text}."""
        opt = next((o for o in self.after_roll_actions(kind, mode, title) if o["id"] == aid), None)
        if opt is None:
            return {"ok": False, "effet": "", "bonus": 0, "text": ""}
        if aid == "tueur_ennemis":
            self.mark_per_turn("tueur_ennemis")
            return {"ok": True, "effet": "de", "bonus": int(opt["de"]), "text": "{} +{}".format(opt["nom"], opt["de"])}
        n = max(1, min(int(points or 1), opt["max"])) if opt["effet"] == "points" else 1
        a = next((x for x in self.class_actions() if x["id"] == aid), None)
        for _i in range(n):
            res = self.use_class_action(aid)
            if not res["ok"]:
                return {"ok": False, "effet": "", "bonus": 0, "text": res["message"]}
        kind_eco = (a or {}).get("type", "")
        if kind_eco in ("Action", "Action bonus"):
            self.spend_economy(kind_eco)
        bonus = opt["bonus"] * n if opt["effet"] == "points" else 0
        if opt["effet"] == "de":                          # v70 : dé de supériorité, d10 du fiélon, dé psionique…
            groups, flat = D.parse_damage(opt["de"])
            roll = (rng or random.Random()).randint
            bonus = max(1, flat + sum(sg * sum(roll(1, f) for _ in range(k)) for sg, k, f in groups))
            return {"ok": True, "effet": "de", "bonus": bonus, "text": "{} +{}".format(opt["nom"], bonus) + (" ({})".format(opt["de"]) if groups else "")}
        text = "{}{}".format(opt["nom"], " +{} ({} point{})".format(bonus, n, "s" * (n > 1)) if bonus else "")
        return {"ok": True, "effet": opt["effet"], "bonus": bonus, "text": text}

    def chronurgy_level(self) -> int:
        return self._sub_level("Magicien", "chronurgie")

    def dephasing_left(self) -> int:
        return max(0, 2 - self.resource_used("cap:dephasage_chronal")) if self.chronurgy_level() >= 2 else 0

    def spend_dephasing(self) -> None:
        self.set_resource_used("cap:dephasage_chronal", self.resource_used("cap:dephasage_chronal") + 1)

    def graviturgy_level(self) -> int:
        return self._sub_level("Magicien", "graviturgie")

    def phantom_level(self) -> int:
        return self._sub_level("Roublard", "fantome")

    def soul_trinkets(self) -> int:
        return int(self.etat.get("babioles", 0) or 0)

    def add_soul_trinket(self) -> str:
        n = min(self.prof, self.soul_trinkets() + 1)
        self.etat["babioles"] = n
        return "Babiole d'âme : {} / {}.".format(n, self.prof)

    def spend_soul_trinket(self) -> bool:
        if self.soul_trinkets() <= 0:
            return False
        self.etat["babioles"] = self.soul_trinkets() - 1
        return True

    def wails_left(self) -> bool:
        return self.phantom_level() >= 3 and (self.resource_used("cap:plaintes_tombe") < self.prof)

    def wails_dice(self) -> str:
        sneak = self.sneak_attack_dice() if hasattr(self, "sneak_attack_dice") else "1d6"
        m = re.match(r"(\d+)d6", sneak or "")
        return "{}d6".format(max(1, math.ceil(int(m.group(1)) / 2))) if m else "1d6"

    def astral_level(self) -> int:
        return self._sub_level("Moine", "astre")

    def echo_level(self) -> int:
        return self._sub_level("Guerrier", "echo")

    def echo_ac(self) -> int:
        return 14 + self.prof

    def echo_count(self) -> int:
        return int(self.etat.get("echo", 0) or 0) if "echo_actif" in self.ch.effets_actifs else 0

    def manifest_echo(self) -> str:
        n = 2 if self.echo_level() >= 18 else 1
        self.etat["echo"] = n
        self.add_effect("echo_actif")
        return "Écho{} manifesté{} (CA {}, 1 PV).".format("s" * (n > 1), "s" * (n > 1), self.echo_ac())

    def destroy_echo(self) -> None:
        n = max(0, self.echo_count() - 1)
        self.etat["echo"] = n
        if n == 0:
            self.ch.effets_actifs = [k for k in self.ch.effets_actifs if k != "echo_actif"]

    def dismiss_echo(self) -> None:
        self.etat["echo"] = 0
        self.ch.effets_actifs = [k for k in self.ch.effets_actifs if k != "echo_actif"]

    def potential_left(self) -> bool:
        return self.echo_level() >= 15 and self.resource_used("cap:recuperation_potentiel") < max(
            1, self.mod("Constitution")) and not self.ch.pv_temporaires

    # ------------------------------------------------------------------ modificateurs passifs / d'état
    def niche_modifiers(self) -> list[tuple[str, dict]]:
        out = []
        active = set(self.ch.effets_actifs)
        if self.barbarian_surge() == 6:
            out.append(("Accès sauvage : lumières protectrices", {"ca": 1}))
        plural, single, glvl = self.genie_kind()
        if glvl >= 6 and single:
            out.append(("Présent élémentaire ({})".format(single), {"resistances": [single]}))
        if "sanctuaire_crepuscule" in active and self.twilight_level() >= 17:
            out.append(("Linceul crépusculaire", {"ca": 2, "js": {"Dextérité": [2]}}))
        if self.flourish_ac():                            # v70 : Fioriture défensive
            out.append(("Fioriture défensive", {"ca": self.flourish_ac()}))
        if self.phantom_level() >= 9 and self.soul_trinkets() > 0:
            out.append(("Babiole d'âme", {"js": {"Constitution": ["avantage"], "mort": ["avantage"]}}))
        if "visage_astral" in active:
            out.append(("Visage astral", {"competences": {"Perspicacité": ["avantage"], "Intimidation": ["avantage"]}}))
        if self.starry_form() and self._sub_level("Druide", "astres") >= 14:   # v69 : Plénitude stellaire
            out.append(("Plénitude stellaire", {"resistances": ["contondant", "perforant", "tranchant"]}))
        if self.ch.concentration and self._sub_level("Magicien", "magie de guerre") >= 10:   # v71
            out.append(("Magie durable", {"ca": 2, "js": {"*": [2]}}))
        if self._sub_level("Ensorceleur", "lunaire") >= 14:   # v78 : Renforcement lunaire
            if "phase_nouvelle_lune" in active:
                out.append(("Nouvelle lune", {"competences": {"Discrétion": ["avantage"]}}))
            if "phase_croissant" in active:
                out.append(("Croissant de lune", {"resistances": ["nécrotique", "radiant"]}))
        if self._sub_level("Rôdeur", "vagabond") >= 3:   # Charme de l'autre monde
            out.append(("Charme de l'autre monde", {"tests": {"Charisme": ["mod:Sagesse"]}}))
        if getattr(self, "sheet_edition", 2014) == 2024 and self._sub_level("Guerrier", "champion") >= 3:
            out.append(("Athlète accompli", {"competences": {"Athlétisme": ["avantage"]}}))
        if "incarnation_element" in active:              # Liaison élémentaire 14 : l'élément choisi
            own = [norm(x) for x in (self.ch.options_classe or {}).get("element_liaison", [])[:1]]
            out.append(("Incarnation de l'élément", {
                "immunites": [t for t in ("acide", "feu", "foudre", "froid", "tonnerre") if any(t in x for x in own)],
                "resistances": ["contondant (non magique)", "perforant (non magique)", "tranchant (non magique)"]}))
        if "astre_accompli" in active:
            out.append(("Armure de l'esprit (Astre intérieur)", {"ca": 2}))
        return out

    def niche_long_rest(self) -> None:
        """Repos long : égide dissipée, souhait limité décompté, récit oublié, babiole du Fantôme 17, écho congédié."""
        self.etat.pop("egide", None)
        if self.wish_cooldown():
            self.etat["souhait_repos"] = self.wish_cooldown() - 1
        self.etat["recit"] = 0
        self.etat["maree_utilisee"] = False
        if self.phantom_level() >= 17 and self.soul_trinkets() == 0:
            self.etat["babioles"] = 1
        self.dismiss_echo()

    def niche_short_rest(self) -> None:
        self.etat["recit"] = 0
