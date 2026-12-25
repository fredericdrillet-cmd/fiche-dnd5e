"""
Pics de magie sauvage systématiques (v53, règle de la table « magie_sauvage_maison ») — logique pure.

Après chaque sort d'ensorceleur de niveau 1+ d'un Ensorceleur de Magie sauvage : d20 (seuil 1, ou 1 à 10 après
Vague de chaos) ; sur un pic, d100 sur data/tables/magie_sauvage_maison.json. Un pic par tour au plus. Le niveau de
sort de la table est celui du sort déclencheur (ou le niveau minimal du sort produit) ; un sort produit est lancé sans
emplacement, sans concentration ni métamagie ; DD des effets qui ne sont pas des sorts : 10 + niveau du sort.

`apply_house_surge(roll, level)` applique ce que la fiche peut appliquer seule (effets, PV, emplacement, points de
sorcellerie, dés de vie, Sagesse, or, action, repos long) et renvoie les instructions pour l'interface (sort à
résoudre, dégâts à lancer, question, d20 secondaire).
"""
from __future__ import annotations

import json
import math
import random
import re
from functools import lru_cache
from typing import Optional

from .paths import get_resource_path
from .rules import norm

RULE = "magie_sauvage_maison"


@lru_cache(maxsize=1)
def house_table() -> list[dict]:
    try:
        with open(get_resource_path("data/tables/magie_sauvage_maison.json"), encoding="utf-8") as fh:
            return json.load(fh).get("table", [])
    except (OSError, ValueError):
        return []


def level_formula(text: str, n: int) -> str:
    """« {N}d6 », « {2*N}d6 », « {1+N//3}d10 » -> formule chiffrée pour le niveau de sort n."""
    def sub(m):
        expr = m.group(1)
        if not re.fullmatch(r"[0-9N+*/ ]+", expr):
            return m.group(0)
        return str(int(eval(expr, {"__builtins__": {}}, {"N": int(n)})))   # noqa: S307 — expressions de la table
    return re.sub(r"\{([^}]+)\}", sub, text or "")


class WildSurgeMixin:
    """Mélangé à Engine (utilise NicheMixin.etat)."""

    def house_surge_active(self) -> bool:
        return bool(self.wild_sorcerer_level()) and self.rule_active(RULE)

    def surge_threshold(self) -> int:
        return 10 if self.etat.get("vague_chaos") else 1

    def is_sorcerer_spell(self, spell: dict) -> bool:
        """Sort lancé en tant qu'ensorceleur : connu dans la liste d'ensorceleur de la fiche (ou seul incantateur)."""
        known = {norm(s.get("nom", "")) for s in (self.ch.sorts or {}).get("Ensorceleur", [])}
        if norm(spell.get("nom", "")) in known:
            return True
        casters = [c["classe"] for c in self.casters()]
        return casters == ["Ensorceleur"]

    def queue_surge_check(self, spell: dict, cast_level: int) -> None:
        """Après un sort : prépare le d20 de pic (l'interface le lance) — un pic par tour au plus."""
        self.surge_check = None
        lvl = int(spell.get("niveau") or 0)
        if self.etat.get("pic_aveugle") and lvl >= 1:    # n° 18 : aveuglé jusqu'au prochain sort de niveau 1+
            self.etat["pic_aveugle"] = False
            self.remove_effect("aveugle")
        if lvl < 1 or not self.house_surge_active() or not self.is_sorcerer_spell(spell):
            return
        if self.etat.get("pic_tour"):
            return
        self.surge_check = {"sort": spell["nom"], "niveau": max(lvl, int(cast_level or lvl)),
                            "seuil": self.surge_threshold(), "concentration": bool(spell.get("concentration"))}

    def resolve_surge_check(self, d20: int) -> bool:
        """d20 du pic : True si un pic se produit (Vague de chaos rendue, chances de nouveau à 1)."""
        check = getattr(self, "surge_check", None) or {}
        if int(d20) > int(check.get("seuil", 1)):
            return False
        self.etat["pic_tour"] = True
        if self.etat.get("vague_chaos"):
            self.etat["vague_chaos"] = False
            self.set_resource_used("cap:marees_chaos", 0)
        return True

    def surge_row(self, roll: int) -> dict:
        rows = house_table()
        roll = max(1, min(100, int(roll)))
        return next((r for r in rows if r["d100"] == roll), {"d100": roll, "texte": "—", "auto": {}})

    def surge_dc(self, level: int) -> int:
        return 10 + int(level)

    # ------------------------------------------------------------------ application
    def _lowest_spent_slot(self) -> str:
        used = list(self.ch.emplacements_utilises)
        lvl = next((i for i, u in enumerate(used) if u > 0), None)
        if lvl is not None:
            self.ch.emplacements_utilises[lvl] -= 1
            return "emplacement de niveau {} récupéré".format(lvl + 1)
        if self.ch.pacte_utilises > 0:
            self.ch.pacte_utilises -= 1
            return "emplacement de Pacte récupéré"
        return "aucun emplacement dépensé à récupérer"

    def _add_timed(self, key: str) -> None:
        from . import effects as FX
        if key in FX.EFFECTS:
            self.add_effect(key)
            from .durations import parse_rounds
            rounds = parse_rounds(FX.EFFECTS[key].get("duree", ""))
            if rounds:
                self.start_effect_timer(key, rounds)

    def apply_house_surge(self, roll: int, level: int, trigger: str = "", rng=None) -> dict:
        """Applique le résultat `roll` (d100) au niveau de sort `level` ; renvoie {d100, texte, lignes (ce qui a été
        appliqué), sort, sort_niveau, cible, degats, type, js, question, d20, soin_egal, double}."""
        rng = rng or random
        row = self.surge_row(roll)
        a = dict(row.get("auto") or {})
        spell = self.db.find_spell(trigger) if trigger else None
        out = {"d100": row["d100"], "texte": row["texte"], "lignes": [], "niveau": level, "dd": self.surge_dc(level)}
        done = out["lignes"]
        if a.get("table_mj"):
            done.append("La magie sauvage est imprévisible : le MJ décide de l'effet.")
        if a.get("effet"):
            key = a["effet"]
            if key == "aveugle":
                self.add_effect("aveugle")
                self.etat["pic_aveugle"] = True
                done.append("État « Aveuglé » jusqu'à votre prochain sort de niveau 1 ou plus.")
            else:
                self._add_timed(key)
                from . import effects as FX
                done.append("Effet « {} » actif.".format(FX.EFFECTS.get(key, {}).get("nom", key)))
        if a.get("des_vie"):
            n = level
            for p in self.hit_dice_pool():
                take = min(n, p["total"] - p["utilises"])
                if take > 0:
                    self.ch.des_vie_utilises[p["de"]] = p["utilises"] + take
                    n -= take
            done.append("{} dé(s) de vie perdu(s).".format(level - n))
        if a.get("carac"):
            ab, formula = a["carac"]
            delta = rng.randint(1, 4) - 2
            self.ch.bonus_divers[ab] = int(self.ch.bonus_divers.get(ab, 0)) + delta
            done.append("{} {:+d} définitivement (1d4 − 2).".format(ab, delta))
        if a.get("or"):                                  # l'interface lance le d100 puis appelle surge_add_gold
            out["or"] = a["or"]
        if a.get("action_sup"):
            self.ch.tour_action = False
            done.append("Action de nouveau disponible ce tour.")
        if a.get("sorcellerie_toutes"):
            spent = self.resource_used("sorcellerie")
            if spent:
                self.set_resource_used("sorcellerie", 0)
                done.append("Tous vos points de sorcellerie sont récupérés ({}).".format(spent))
            else:
                done.append(self._lowest_spent_slot().capitalize() + ".")
        if a.get("soin_sorcellerie"):
            n = max(1, self.resource_used("sorcellerie"))
            gained = self.heal(sum(rng.randint(1, 6) for _ in range(n)))
            done.append("+{} PV ({}d6, points de sorcellerie dépensés).".format(gained, n))
        if a.get("repos_long"):
            self.long_rest()
            done.append("Repos long appliqué.")
        cond = a.get("condition")
        conc = bool(spell and spell.get("concentration"))
        if cond == "concentration_libre":
            if conc and self.ch.concentration:
                self.ch.concentration, self.ch.concentration_effet = "", self.ch.concentration_effet
                done.append("Le sort ne requiert plus de concentration (durée maximale).")
            else:
                done.append("Vous pourrez relancer le sort au début de votre prochain tour.")
        if cond == "concentration_verrou":
            done.append("Concentration verrouillée : impossible de la rompre ni de lancer un autre sort à "
                        "concentration." if conc else "Le sort échoue ; relancez-le au début de votre prochain tour.")
        slot = a.get("emplacement_si")
        if slot == "pas_materielle_consommee":
            comp = norm((spell or {}).get("composantes", ""))
            if "consomm" in comp:
                done.append("La composante matérielle n'est pas consommée.")
            else:
                done.append(self._lowest_spent_slot().capitalize() + ".")
        elif slot == "pas_feu_froid_foudre":
            dt = norm((spell or {}).get("degats_type", "") + " " + (spell or {}).get("description", ""))
            if re.search(r"degats? de (feu|froid|foudre)", dt):
                done.append("Cibles touchées par le feu / le froid / la foudre : effrayées / entravées / aveuglées "
                            "jusqu'à la fin de votre prochain tour.")
            else:
                done.append(self._lowest_spent_slot().capitalize() + ".")
        elif slot == "question_metamagie":
            out["question"] = {"texte": "Avez-vous utilisé une métamagie ce tour-ci ?",
                               "oui": "Cette métamagie ne coûte plus de points de sorcellerie jusqu'au repos long.",
                               "non": "emplacement"}
        if a.get("effet") == "pic_metamagie_un":           # n° 95 : l'interface fait choisir la métamagie
            out["choix_metamagie"] = list(self.metamagic_table())
        if a.get("effet") == "pic_resistance_choix":       # v78 : n° 44, un type au choix
            out["choix_type"] = list(self.DAMAGE_TYPES)
        if a.get("effet") == "pic_degats_sup" and spell and str(spell.get("degats") or "").strip():   # n° 51
            out["degats_plus"] = {"sort": spell["nom"], "des": "{}d6".format(max(1, level)),
                                  "type": str(spell.get("type_degats") or "")}
            if not spell.get("concentration"):           # sort déjà terminé : rien à garder actif
                self.remove_effect("pic_degats_sup")
        if a.get("d20"):
            out["d20"] = {"options": list(a["d20"]), "effets": list(a.get("effet_d20") or [])}
        if a.get("sort"):
            sp = self.db.find_spell(a["sort"])
            out["sort"] = a["sort"]
            out["sort_niveau"] = max(level, int((sp or {}).get("niveau") or 0))
            out["cible"] = "soi" if a.get("soi") else "choix" if a.get("choix_cible") else ""
            out["double"] = bool(a.get("double") or a.get("double_degats"))
            out["sans_degats"] = bool(a.get("sans_degats"))
            if a.get("ca_bonus"):
                out["ca_bonus"] = int(level_formula(a["ca_bonus"], level))
        if a.get("degats"):                              # niveau du sort produit s'il y en a un (Boule de feu : 3+)
            out["degats"] = level_formula(a["degats"], out.get("sort_niveau", level))
            out["type"] = a.get("type", "")
            out["js"] = a.get("js")
            out["soin_egal"] = bool(a.get("soin_egal"))
        if a.get("degats_soi"):
            from . import dice as D
            formula = level_formula(a["degats_soi"], level)
            dice, flat = D.parse_damage(formula)
            n = max(0, flat + sum(sg * sum(rng.randint(1, f) for _ in range(k)) for sg, k, f in dice))
            msg = self.take_damage(n)
            done.append("Vous perdez {} PV ({}). {}".format(n, formula, msg).strip())
        if a.get("degats_info"):
            out["degats_info"] = level_formula(a["degats_info"], level)
        self.log("Pic de magie sauvage : {} (niveau {})".format(row["d100"], level))
        return out

    def surge_add_gold(self, n: int) -> str:
        """n° 57 : les pièces régurgitées rejoignent la bourse du personnage."""
        self.ch.pieces["po"] = int(self.ch.pieces.get("po", 0)) + max(0, int(n))
        self.log("Pic de magie sauvage : +{} po".format(n))
        return "💰 {} pièces d'or ajoutées à votre bourse (total : {} po).\nÀ votre prochain tour, vous utilisez " \
               "votre action pour les régurgiter.".format(n, self.ch.pieces["po"])

    @staticmethod
    def surge_is_narrative(out: dict) -> bool:
        """Effet sans automatisation : purement narratif (à jouer avec le MJ)."""
        if 21 <= int(out.get("d100", 0)) <= 30:          # 21-30 : le MJ décide (pas de mention « narratif »)
            return False
        return not (out.get("lignes") or out.get("sort") or out.get("degats") or out.get("d20") or
                    out.get("question") or out.get("or"))

    def surge_mage_armor(self, bonus: int) -> str:
        """n° 75 : Armure de mage sur vous, CA de l'armure augmentée (+1, +1 tous les 3 niveaux de sort)."""
        self._add_timed("armure_mage")
        self.etat["armure_mage_pic"] = int(bonus)
        return "Armure de mage : CA {} (13 + Dex + {} du pic) pendant 8 heures.".format(self.armor_class()[0], bonus)

    @staticmethod
    def double_dice(formula: str) -> str:
        """« 1d8+2 » -> « 2d8+2 » (dés doublés, bonus fixe inchangé)."""
        return re.sub(r"(\d*)d(\d+)", lambda m: "{}d{}".format(2 * int(m.group(1) or 1), m.group(2)), formula or "")

    @staticmethod
    def magic_missile_darts(level: int) -> int:
        return 3 + max(0, int(level) - 1)

    def surge_metamagic_answer(self, used: bool, name: str = "") -> str:
        """n° 64 : métamagie utilisée ce tour-ci (`name`) -> gratuite jusqu'au repos long ; sinon emplacement rendu."""
        if used:
            self.etat["pic_metamagie_gratuite"] = name or True
            return "{} ne coûte plus de points de sorcellerie jusqu'à votre prochain repos long.".format(
                "Métamagie : " + name if name else "Cette métamagie")
        return self._lowest_spent_slot().capitalize() + "."

    def surge_resist_type(self, dtype: str) -> str:
        """n° 44 : résistance au type choisi, vulnérabilité à tous les autres."""
        if dtype not in self.DAMAGE_TYPES:
            return ""
        self.etat["pic_resistance"] = dtype
        return "Résistance : {}. Vulnérabilité à tous les autres types de dégâts.".format(dtype)

    def surge_resist_mech(self) -> dict:
        mine = self.etat.get("pic_resistance")
        if "pic_resistance_choix" not in self.ch.effets_actifs or mine not in self.DAMAGE_TYPES:
            return {}
        return {"resistances": [mine], "vulnerabilites": [t for t in self.DAMAGE_TYPES if t != mine]}

    @staticmethod
    def surge_extra_text(plus: dict, total: int) -> str:
        return "{} : {} dégâts {} de plus à chaque créature qu'il a blessée (la moitié si elle n'a subi que la moitié). " \
               "Le MJ les retire de leurs PV. S'il continue d'infliger des dégâts aux tours suivants, ajoutez {} à " \
               "chaque fois.".format(plus["sort"], total, plus["type"], plus["des"]).replace("  ", " ")

    def surge_metamagic_one(self, name: str) -> str:
        """n° 95 : métamagie choisie — utilisable même si elle n'est pas connue, 1 point de moins."""
        self.etat["pic_metamagie_un"] = name
        return "Métamagie : {} — utilisable et 1 point de sorcellerie de moins jusqu'à votre prochain repos " \
               "long.".format(name)

    def surge_metamagic_names(self, known: list[str]) -> list[str]:
        """Métamagies utilisables : connues + toutes (pic « accès ») + celle du n° 95."""
        table = self.metamagic_table()
        names = list(known)
        if "pic_metamagie_acces" in self.ch.effets_actifs:
            names += [n for n in table if n not in names]
        one = self.etat.get("pic_metamagie_un") if "pic_metamagie_un" in self.ch.effets_actifs else None
        if one in table and one not in names:
            names.append(one)
        return names

    def surge_metamagic_cost(self, name: str, cost: int) -> tuple[int, str]:
        """Coût réel d'une métamagie après les pics n° 64 (gratuite), 95 (−1 sur une) et 96 (−1 sur toutes)."""
        free = self.etat.get("pic_metamagie_gratuite")
        if free and (free is True or free == name):
            return 0, "gratuite (pic de magie sauvage)"
        variable = "jumeau" in norm(name) and self.sheet_edition != 2024   # coût = niveau du sort (min. 1)
        notes = []
        if "pic_metamagie_toutes" in self.ch.effets_actifs:
            cost -= 1
            notes.append("−1 (pic)")
        if "pic_metamagie_un" in self.ch.effets_actifs and self.etat.get("pic_metamagie_un") == name:
            cost -= 1
            notes.append("−1 (pic, métamagie choisie)")
        if variable and notes:                           # Sort jumeau : la baisse porte sur le niveau du sort
            return max(0, cost + len(notes)), "niveau du sort " + " ".join(notes)
        return max(0, cost), " ".join(notes)

    def surge_turn_start(self) -> list[str]:
        """Début de tour : un nouveau pic redevient possible ; régénérations de la table."""
        out = []
        self.etat["pic_tour"] = False
        self.etat.pop("pic_du", None)                    # v78 : pic à viser, perdu s'il n'a pas été lancé
        out += self.boons_turn_start()                   # v78 : Clignotement, Régénération
        if "ms_regeneration" in self.ch.effets_actifs:
            out.append("Magie sauvage : +{} PV".format(self.heal(5)))
        if "pic_regen_aleatoire" in self.ch.effets_actifs:
            n = random.randint(1, 20) - 10
            if n >= 0:
                out.append("Énergie instable : +{} PV".format(self.heal(n)))
            else:
                self.take_damage(-n)
                out.append("Énergie instable : −{} PV".format(-n))
        return out
