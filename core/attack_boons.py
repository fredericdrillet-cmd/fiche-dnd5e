"""v78 — sorts qui renforcent les attaques de celui qui les porte (données : `buff_spells._ATK`) : bonus à cocher après avoir
touché, Lame d'ombres (arme créée), Gourdin magique et Coup au but 2024 (caractéristique d'incantation), Frappe du zéphyr."""
from __future__ import annotations

import random
import re
from typing import Optional

from . import effects as FX
from .rules import fmt_bonus, norm

SHADOW = "Lame d'ombres"
CLUBS = ("gourdin", "baton de combat")
ZEPHYR = "Frappe du zéphyr"
ELEMENTS = ("acide", "froid", "feu", "foudre")


class AttackBoonsMixin:
    """Mélangé à Engine."""

    def _boon(self, prefix: str) -> str:
        return next((k for k in self.ch.effets_actifs if k.startswith(prefix)), "")

    def casting_mod_ability(self) -> str:
        """Meilleure caractéristique d'incantation du personnage ; « » sans magie."""
        abs_ = [c["carac"] for c in self.casters() if c.get("carac")]
        return max(abs_, key=self.mod) if abs_ else ""

    # ---- armes
    def shadow_weapon(self) -> dict:
        return {"nom": SHADOW, "categorie": "courante", "type": "cac", "degats": "{}d8".format(max(2, self.buff_power("lame_ombres"))),
                "type_degats": "psychiques", "proprietes": ["Finesse", "Légère", "Lancer"], "portee": "6 / 18", "polyvalent": "", "botte": ""}

    def shadow_slot(self) -> dict:
        return {"nom": SHADOW, "bonus": 0, "maitrise": True, "affichage": SHADOW}

    def shadow_state(self) -> str:
        """« » en main ; « lancee » jusqu'à la fin du tour ; « absente » ensuite (action bonus pour la faire réapparaître)."""
        return str((self.ch.etat_classe or {}).get("lame_ombres") or "")

    def throw_shadow(self) -> str:
        self.ch.etat_classe["lame_ombres"] = "lancee"
        return "🎯 Lame d'ombres lancée : elle disparaît à la fin du tour. Ensuite, une action bonus la fait réapparaître dans votre main."

    def shadow_fades(self) -> None:
        """Fin du tour : l'épée lancée disparaît."""
        if self.shadow_state() == "lancee":
            self.ch.etat_classe["lame_ombres"] = "absente"

    def shadow_tiles(self, open_: bool, why: str, count_txt: str) -> list[dict]:
        """Attaque, lancer et (une fois lancée) réapparition de la Lame d'ombres."""
        slot, gone = self.shadow_slot(), self.shadow_state()
        st, out = self.weapon_stats(slot), []
        if gone:
            open_, why = False, "Lame d'ombres lancée : faites-la réapparaître (action bonus)."
        out.append({"id": "arme:lame_ombres", "nom": "Attaque — Lame d'ombres", "icone": "🗡️", "type": "Action",
                    "origine": "sort Lame d'ombres (concentration){}".format(count_txt),
                    "description": "Jet de toucher {} ; si l'attaque touche : {} psychiques. Finesse, légère, lancer (6 / 18 m). Avantage si "
                                   "la cible est dans une lumière faible ou dans les ténèbres.\nCalcul des dégâts : {}".format(
                                       fmt_bonus(st["attaque"]), st["degats"], st.get("calcul", "")),
                    "disponible": open_, "raison": why, "cout": "", "ref": {"lame_ombres": True}})
        if not gone:
            self._throw_tile(out, slot, st, "arme:lame_ombres:lancer", {"lame_ombres": True}, "", False, open_, why, "Action", count_txt, "")
            out[-1]["description"] = ("Attaque à distance : jet de toucher {} ; si l'attaque touche : {} psychiques.\nL'épée disparaît à la "
                                      "fin du tour ; ensuite, une action bonus la fait réapparaître dans votre main.".format(
                                          fmt_bonus(st["attaque"]), st["degats"]))
            return out
        ok = gone == "absente" and not self.ch.tour_bonus
        out.append({"id": "rappel:lame_ombres", "nom": "Faire réapparaître la Lame d'ombres", "icone": "🗡️", "type": "Action bonus",
                    "origine": "sort Lame d'ombres (concentration)",
                    "description": "L'épée d'ombres réapparaît dans votre main, sans dépenser d'emplacement.",
                    "disponible": ok, "raison": "" if ok else "L'épée lancée ne disparaît qu'à la fin de ce tour : au prochain tour."
                    if gone == "lancee" else "Action bonus déjà utilisée ce tour.", "cout": "", "ref": {"rappel": True}})
        return out

    def true_strike(self) -> bool:
        """Coup au but (2024) lancé : l'attaque en cours utilise la caractéristique d'incantation."""
        row = (self.ch.etat_classe or {}).get("sort_impact") or {}
        return bool(row.get("lame")) and norm(row.get("sort") or "").startswith("coup au but")

    def spell_weapon(self, w: dict, ab: str, offhand: bool) -> tuple[dict, str, str]:
        """(arme, caractéristique, note) avec Gourdin magique ou Coup au but (2024)."""
        cast = self.casting_mod_ability()
        if "gourdin_magique" in self.ch.effets_actifs and norm(w["nom"]) in CLUBS and not offhand:
            lvl, new = self.total_level, self.sheet_edition == 2024
            die = "1d8" if not new or lvl < 5 else "1d10" if lvl < 11 else "1d12" if lvl < 17 else "2d6"
            w = dict(w, degats=die, polyvalent=die if w.get("polyvalent") else "", type_degats="force" if new else w["type_degats"])
            if cast and self.mod(cast) > self.mod(ab):
                ab = cast
            return w, ab, "Gourdin magique : dé de {}, arme magique".format(die.replace("1d", "d"))
        if w["nom"] == "Mains nues" and self.sheet_edition == 2024 and "armes_naturelles" in self.ch.effets_actifs:
            if cast and self.mod(cast) > self.mod(ab):
                return w, cast, "Armes naturelles : caractéristique d'incantation"
        if cast and w["nom"] != "Mains nues" and self.true_strike():
            return dict(w, type_degats="radiants"), cast, "Coup au but : caractéristique d'incantation, dégâts radiants"
        return w, ab, ""

    # ---- protections et effets de tour
    def evades(self) -> bool:
        """Évasion, Dérobade, Bouclier de platine : contre un demi-dégât sur la Dextérité, 0 si réussi, moitié sinon."""
        on = self.active_effect_keys()
        if "bouclier_platine" in on:
            return True
        return bool(self.evasion_note()) and not (self.sheet_edition == 2024 and set(on) & {
            "neutralise", "paralyse", "etourdi", "inconscient", "petrifie"})

    def blink_end(self) -> list[str]:
        """Clignotement, fin du tour : d20 (11+) ou d6 en 2024 (4+)."""
        if "clignotement" not in self.ch.effets_actifs:
            return []
        faces, need = (6, 4) if self.sheet_edition == 2024 else (20, 11)
        n = random.randint(1, faces)
        if n < need:
            return ["💫 Clignotement (d{} : {}) : vous restez là.".format(faces, n)]
        self.add_effect("clignotement_ether")
        return ["💫 Clignotement (d{} : {}) : vous disparaissez dans le plan Éthéré jusqu'au début de votre prochain tour.".format(faces, n)]

    def boons_turn_start(self) -> list[str]:
        out = []
        if "clignotement_ether" in self.ch.effets_actifs:
            self.remove_effect("clignotement_ether")
            out.append("Clignotement : vous revenez, sur une case libre à 3 m ou moins de l'endroit quitté")
        if "regeneration_sort" in self.ch.effets_actifs and not self.is_dead():
            n = self.heal(1)
            if n:
                out.append("Régénération : +1 PV")
        return out

    def boon_advantage(self, ability: str) -> list[str]:
        """Gardien de la nature : avantage selon la caractéristique de l'attaque."""
        want = {"gardien_bete": ("Force",), "gardien_arbre": ("Dextérité", "Sagesse")}
        return [FX.EFFECTS[k]["nom"] for k, abs_ in want.items() if k in self.ch.effets_actifs and ability in abs_]

    # ---- Frappe du zéphyr
    def zephyr_ready(self) -> bool:
        return "frappe_zephyr" in self.ch.effets_actifs and not self.ch.etat_classe.get("zephyr")

    def before_attack_roll(self, situations: Optional[list] = None, weapon: bool = True) -> str:
        """Au moment du d20 : la Frappe du zéphyr cochée est dépensée (vitesse +9 m) ; celle d'une attaque passée est oubliée."""
        if weapon and ZEPHYR in (situations or []) and self.zephyr_ready():
            self.ch.etat_classe["zephyr"] = "prete"
            self.add_effect("zephyr_elan")
            return "Frappe du zéphyr : avantage, et vitesse +9 m jusqu'à la fin du tour."
        if self.ch.etat_classe.get("zephyr") == "prete":
            self.ch.etat_classe["zephyr"] = "faite"
        return ""

    # ---- cases de « Touché ! »
    def boon_on_hit(self, slot: Optional[dict]) -> list[dict]:
        out, st = [], self.ch.etat_classe or {}
        near = slot is None or not self.is_ranged_attack(slot)
        row = lambda key, label, dice, **k: dict({"key": key, "label": label, "dice": dice, "cout": "", "action": "",
                                                  "niveau": 0, "coche": True}, **k)
        if slot is not None and st.get("zephyr") == "prete":
            out.append(row("zephyr", "Frappe du zéphyr (force)", "1d8", etat_fin=("zephyr", "faite")))
        ab = st.get("absorption") or {}
        if ab.get("t") and slot is not None and near:
            out.append(row("absorption", "Absorption des éléments ({})".format(ab["t"]), "{}d6".format(max(1, int(ab.get("n") or 1))),
                           etat_fin=("absorption", None)))
        if slot is not None and slot.get("nom") != "Mains nues" and not self.per_turn_used("flamme_purificatrice") and any(
                k.startswith("flamme_purificatrice_") for k in self.ch.effets_actifs):
            out.append(row("flamme_purificatrice", "Flamme purificatrice (feu)", str(max(1, self.mod("Charisme"))),
                           cout="une fois par tour", tour="flamme_purificatrice"))
        veil = self._boon("voile_spirituel")
        if veil:
            kind = {"radiants": "radiants", "necrotiques": "nécrotiques"}.get(veil.split("_")[-1], "froid")
            out.append(row("voile_spirituel", "Voile spirituel ({}), cible à 3 m ou moins".format(kind),
                           "{}d8".format(self.buff_power(veil)), coche=near and slot is not None, portee=2))
        if "elementaires_mineurs" in self.ch.effets_actifs:
            n = max(2, self.buff_power("elementaires_mineurs"))
            out += [row("elementaires:" + t, "Élémentaires mineurs ({}), cible à 4,50 m ou moins".format(t), "{}d8".format(n),
                        coche=i == 0 and near and slot is not None, portee=3, groupe="elementaires") for i, t in enumerate(ELEMENTS)]
        return out

    def boon_started(self, key: str, level: int) -> str:
        """Suites immédiates du sort : PV temporaires, compteurs remis à zéro."""
        from .buff_spells import TEMP_HP
        if key == "lame_ombres":
            self.ch.etat_classe.pop("lame_ombres", None)
        if key == "frappe_zephyr":
            self.ch.etat_classe.pop("zephyr", None)
        if key in TEMP_HP:
            return "{} PV temporaires".format(self.apply_temp_hp(TEMP_HP[key]))
        return ""

    def burn_arrow(self) -> str:
        """Une munition des Flèches enflammées est tirée ; la dernière met fin au sort."""
        if "fleches_enflammees" not in self.ch.effets_actifs:
            return ""
        left = self.buff_power("fleches_enflammees") - 1
        if left > 0:
            self.ch.etat_classe.setdefault("sort_force", {})["fleches_enflammees"] = left
            return "Flèches enflammées : encore {}.".format(left)
        self.remove_effect("fleches_enflammees")
        if norm(self.ch.concentration or "") == "fleches enflammees":
            self.break_concentration()
        return "Flèches enflammées : dernière munition, le sort prend fin."

    def absorption_turn(self) -> None:
        """Début de votre tour : la résistance d'Absorption des éléments finit, son énergie passe dans votre prochaine attaque."""
        self.ch.etat_classe.pop("absorption", None)
        key = self._boon("absorption_")
        if key:
            self.ch.etat_classe["absorption"] = {"t": re.sub("^absorption_", "", key), "n": self.buff_power(key)}
