"""
« 🛡 On m'attaque ! » (v52) — réactions défensives proposées au bon moment, logique pure mélangée à Engine.

1. `attack_check(total)` : l'attaque touche-t-elle votre CA ?
2. `defense_options("attaque")` : réactions qui changent le résultat avant les dégâts — Bouclier (+5 CA),
   Duelliste défensif (+ bonus de maîtrise à la CA), Mots cinglants (dé d'inspiration retiré du jet),
   Illumination protectrice / Éclat protecteur (désavantage).
3. `defense_options("degats")` : réactions qui réduisent les dégâts — Esquive instinctive (moitié), Parade de
   projectiles 2014 / Déviation d'assaut 2024, manœuvre Parade.
4. `use_defense(key)` dépense la réaction et le coût (emplacement, dé, utilisation) et renvoie l'effet chiffré.
Les dégâts restants passent par `take_damage` (type, résistances, réductions). On peut toujours subir les dégâts
sans réaction.
"""
from __future__ import annotations

import random
from typing import Optional

from . import dice as D
from .rules import norm


# v55 (audit des capacités, lot 4) : réactions défensives de sous-classe proposées dans « On m'attaque ! »
# id -> (étape, effet, valeur, précision du libellé, mêlée : True / False / None = toute attaque)
DEFENSE_REACTIONS = {
    "cap:moi_illusoire": ("attaque", "rate", 0, "l'attaque rate automatiquement", None),
    "cap:garde_entropique": ("attaque", "desavantage", 0, "désavantage ; si elle rate, avantage à votre prochaine "
                             "attaque contre elle", None),
    "cap:deviation_arcanique": ("attaque", "ca", 2, "+2 CA ; ensuite seulement des sorts mineurs jusqu'à la fin de "
                                "votre prochain tour", None),
    "cap:champ_stase_reaction": ("attaque", "ca", 5, "attaque à distance : projectile figé, +5 CA", None),
    "cap:sentinelle_mort": ("attaque", "normal", 0, "le coup critique devient un coup normal", None),
    "cap:balancement_ivre": ("attaque", "info", 0, "si l'attaque au corps à corps vous rate : redirigée vers une "
                             "créature à 1,50 m", None),
    "cap:resister_maree": ("attaque", "info", 0, "si l'attaque au corps à corps vous rate : l'ennemi la répète "
                           "contre une autre créature de votre choix", None),
    "cap:esquive_ombres": ("attaque", "desavantage", 0, "désavantage à son jet, si elle n'avait pas l'avantage", None),   # v91
    "cap:defense_spectrale": ("degats", "moitie", 0, "résistance à tous les dégâts de cette attaque", None),
    "cap:esquive_instinctive_chasseur": ("degats", "moitie", 0, "moitié des dégâts", None),
    "cap:fuite_brumeuse": ("degats", "invisible", 0, "après les dégâts : invisible et téléporté jusqu'à 18 m", None),
    "inv:tombe_levistus": ("degats", "info", 0, "PV temporaires d'abord : 10 par niveau d'occultiste ; puis neutralisé, vitesse 0 "
                           "et vulnérable au feu jusqu'à la fin de votre prochain tour", None),   # v89
    "cap:defense_glorieuse": ("attaque", "ca", "CHA", "modificateur de Charisme à la CA", None),   # v58
    "cap:dispersion_essaim": ("degats", "moitie", 0, "résistance à ces dégâts, téléportation à 9 m", None),
    "cap:chance_alteree": ("attaque", "malus", "FORMULE", "1d4 retiré du jet d'attaque", None),   # v86
    "cap:retablir_equilibre": ("attaque", "info", 0, "si l'attaque avait l'avantage : seul son premier d20 compte", None),
    "cap:attenuation_elements": ("degats", "moitie", 0, "acide, froid, feu, foudre ou tonnerre seulement", None),   # v84
    # v58 : réactions qui servent aussi pour un allié (ALLY_TOO)
    "bouclier_runique": ("attaque", "relance", 0, "l'attaquant relance son d20 et garde le nouveau résultat", None),
    "cap:dephasage_chronal": ("attaque", "relance", 0, "l'attaquant relance son d20 et garde le nouveau résultat", None),
    "rune:rune-du-nuage": ("attaque", "redirige", 0, "l'attaque vise une autre créature à 9 m, même jet", None),
    "cap:manoeuvre_protectrice": ("attaque", "ca_des", "FORMULE", "dé ajouté à la CA ; si elle touche quand même : "
                                  "résistance aux dégâts", None),
    "cap:queue_parade": ("attaque", "ca_de", "FORMULE", "1d8 ajouté à la CA contre cette attaque, à 3 m ou moins", None),   # v82
    "cap:charme_instinctif": ("attaque", "info", 0, "JS de Sagesse de l'attaquant : s'il échoue, il vise la créature "
                              "la plus proche", None),
    "psi_champ": ("degats", "reduction", "FORMULE", "dé psi + modificateur d'Intelligence", None),
    "cap:defenses_captivantes": ("degats", "moitie", 0, "moitié des dégâts ; JS de Sagesse ou l'attaquant subit "
                                 "autant de dégâts psychiques", None),
    "cap:deviation_energie": ("degats", "reduction", "FORMULE", "acide, feu, force, foudre, froid ou tonnerre "
                              "seulement", None),
    "cap:resistance_reflexe": ("degats", "moitie", 0, "votre drake à 9 m : résistance à ces dégâts", None),
    # v72 : dons
    "don_mj_deuxieme_chance": ("attaque", "relance", 0, "l'attaquant relance son d20 et garde le nouveau résultat", None),
    "don_mj_don_des_dragons_metalliques": ("attaque", "ca", "PROF", "bonus de maîtrise à la CA", None),
    "don_mj_ruse_du_geant_des_nuages": ("degats", "moitie", 0, "résistance, puis téléportation jusqu'à 9 m : glissez "
                                        "votre jeton", None),
    "don_mj_don_des_dragons_chromatiques_2": ("degats", "moitie", 0, "acide, froid, feu, foudre ou poison seulement", None),
    "don_mj_benediction_de_resilience": ("degats", "moitie", 0, "acide, froid, feu, foudre ou tonnerre seulement", None),
}
ALLY_TOO = {"cap:defense_glorieuse", "cap:resistance_reflexe", "bouclier_runique", "cap:dephasage_chronal",
            "rune:rune-du-nuage", "cap:manoeuvre_protectrice", "psi_champ", "don_mj_don_des_dragons_metalliques", "cap:attenuation_elements",
            "cap:chance_alteree", "cap:retablir_equilibre"}
# Réactions qui protègent une autre créature : la tuile demande les dégâts qu'elle subit
ALLY_DAMAGE = {
    "cap:aura_gardien": "Vous subissez ces dégâts à sa place (sans résistance ni immunité).",
    "cap:allegeance_divine": "Vous subissez ces dégâts à sa place : rien ne peut les réduire.",
    "cap:lien_protecteur": "Vous vous téléportez à 1,50 m d'elle et subissez ces dégâts à sa place.",
    "cap:protection_projetee": "Votre Égide arcanique absorbe ces dégâts ; le reste va à la créature.",
}


class DefenseMixin:
    """Mélangé à Engine."""

    def defense_tile(self, a: dict) -> bool:
        """v55 : la tuile d'une réaction défensive l'explique seulement : elle s'utilise dans « On m'attaque ! »."""
        if a.get("type") != "Réaction" or a.get("id") in ALLY_TOO:
            return False                                 # v58 : pas une réaction en 2024 ; protège aussi un allié
        return a.get("id") in DEFENSE_REACTIONS or a.get("id") in ("esquive_instinctive", "cap:eclat_protecteur")

    def ally_damage(self, tile_id: str) -> Optional[dict]:
        """v55 : réaction qui protège une autre créature — {nom, texte} pour demander les dégâts qu'elle subit."""
        aid = tile_id[len("classe:"):] if tile_id.startswith("classe:") else tile_id
        if aid not in ALLY_DAMAGE:
            return None
        a = next((x for x in self.class_actions() if x["id"] == aid), None)
        return {"nom": a["nom"] if a else aid, "texte": ALLY_DAMAGE[aid]} if a else None

    def apply_ally_damage(self, aid: str, amount: int) -> str:
        """v55 : après la dépense de la réaction — dégâts pris à la place de l'allié ou absorbés par l'Égide."""
        amount = max(0, int(amount))
        if aid == "cap:protection_projetee":
            took, rest = self.ward_absorb(amount)
            return "Égide arcanique : {} dégât(s) absorbé(s) ({} PV restants) — la créature subit {} dégât(s).".format(
                took, self.ward()["pv"], rest)
        return self.take_damage(amount)

    COVER = [("Aucun abri", 0), ("Abri important (+2 CA)", 2), ("Abri supérieur (+5 CA)", 5),
             ("Abri total (impossible à cibler)", None)]

    def attack_check(self, total: int, crit: bool = False, cover: Optional[int] = 0) -> dict:
        """v52 : `cover` = bonus d'abri à la CA (None : abri total, l'attaque ne peut pas vous viser)."""
        ca = self.armor_class()[0] + int(cover or 0)
        if cover is None:
            return {"ca": ca, "touche": False, "total": int(total), "abri_total": True}
        return {"ca": ca, "touche": crit or int(total) >= ca, "total": int(total)}

    def _shield_spell(self) -> str:
        for name in ("Bouclier (2024)", "Bouclier") if self.sheet_edition == 2024 else ("Bouclier",):
            if name in self.known_spell_names():
                return name
        return ""

    def defense_options(self, stage: str, total: int = 0, melee: Optional[bool] = None) -> list[dict]:
        """Réactions possibles à ce stade (« attaque » avant les dégâts, « degats » après) ; [] si réaction prise."""
        luck = self.luck_defense_option() if stage == "attaque" else []   # v52 : Chanceux 2024 (sans réaction)
        if stage == "attaque" and self.possibility_left():   # v54 : fragment de possibilité (sans réaction)
            luck = luck + [{"key": "fragment", "label": "Fragment de possibilité ({}) : votre d20 contre celui de "
                            "l'attaquant, le moins bon".format(self.possibility_left()), "effet": "desavantage",
                            "valeur": 0, "cout": "1 fragment", "fragment": True}]
        if self.ch.reaction_utilisee or self.incapacitated():   # v54 : neutralisé — pas de réaction
            return luck
        acts = {a["id"]: a for a in self.class_actions()}
        out = list(luck)
        if stage == "attaque":
            spell = self._shield_spell()
            if spell and any(self.smite_levels()):
                out.append({"key": "bouclier", "label": "Bouclier (sort, emplacement de niveau 1+)", "effet": "ca",
                            "valeur": 5, "cout": "1 emplacement", "spell": spell})
            if any("duelliste defensif" in norm(f) for f in self.chosen_feats()):
                slot = self.main_hand_slot()
                if slot and "finesse" in self._props(slot):
                    out.append({"key": "duelliste", "label": "Duelliste défensif (arme de finesse)", "effet": "ca",
                                "valeur": self.prof, "cout": "réaction"})
            for aid, label in (("cap:mots_cinglants", "Mots cinglants"),):
                a = acts.get(aid)
                if a and a.get("disponible") and a.get("formule"):
                    out.append({"key": aid, "label": label + " (dé d'inspiration retiré du jet)", "effet": "malus",
                                "valeur": a["formule"], "cout": a.get("cout_txt", ""), "action": aid})
            a = acts.get("cap:eclat_protecteur")
            if a and a.get("disponible"):
                out.append({"key": "cap:eclat_protecteur", "label": a["nom"] + " (désavantage au jet)",
                            "effet": "desavantage", "valeur": 0, "cout": a.get("cout_txt", ""),
                            "action": "cap:eclat_protecteur"})
        for aid, (st, effet, val, what, _melee) in DEFENSE_REACTIONS.items():   # v55 : lot 4
            a = acts.get(aid)
            if a and a.get("type") != "Réaction":        # v58 : Combattant clairvoyant (2024) n'est pas une réaction
                continue
            val = self.prof if val == "PROF" else max(1, self.mod("Charisme")) if val == "CHA" else a.get("formule") if a and val == "FORMULE" else val
            if st == stage and a and a.get("disponible"):
                out.append({"key": aid, "label": "{} ({})".format(a["nom"], what), "effet": effet, "valeur": val,
                            "cout": a.get("cout_txt", "") or "réaction", "action": aid})
        if stage != "attaque":
            a = acts.get("esquive_instinctive")
            if a and a.get("disponible"):
                out.append({"key": "esquive_instinctive", "label": "Esquive instinctive (moitié des dégâts)",
                            "effet": "moitie", "valeur": 0, "cout": "réaction", "action": "esquive_instinctive"})
            a = acts.get("cap:parade_projectiles")
            if a and a.get("disponible") and (self.sheet_edition == 2024 or melee is not True):
                what = "toute attaque (contondant, perforant, tranchant)" if self.sheet_edition == 2024 \
                    else "attaque d'arme à distance"
                out.append({"key": "cap:parade_projectiles", "label": "{} ({})".format(a["nom"], what),
                            "effet": "reduction", "valeur": a["formule"], "cout": "réaction",
                            "action": "cap:parade_projectiles"})
            for a in acts.values():                      # v72 : Endurance de pierre (Goliath), Esquive hadozi
                if a.get("origine") == "race" and a.get("disponible") and a.get("type") == "Réaction" and \
                        D.has_dice(str(a.get("formule") or "")) and "les degats de ce total" in norm(
                                a.get("description", "")):
                    out.append({"key": a["id"], "label": a["nom"], "effet": "reduction", "valeur": a["formule"],
                                "cout": a.get("cout_txt", "") or "réaction", "action": a["id"]})
            for a in acts.values():
                if a.get("manoeuvre") == "Parade" and a.get("disponible") and melee is not False:
                    out.append({"key": a["id"], "label": "Manœuvre Parade (attaque au corps à corps)",
                                "effet": "reduction", "valeur": a["formule"], "cout": a.get("cout_txt", ""),
                                "action": a["id"]})
        out += self.item_defenses(stage, melee)          # v77 : Emblème gardien, Gants piégeurs de projectiles
        return out

    def use_defense(self, option: dict, rng=None) -> dict:
        """Applique une réaction : {ok, message, ca, malus, moitie, reduction}."""
        rng = rng or random
        res = {"ok": True, "message": "", "ca": 0, "malus": 0, "moitie": False, "reduction": 0,
               "desavantage": False, "rate": False, "normal": False, "relance": False}
        if option.get("chance"):                         # v52 : point de chance, pas de réaction
            if not self.spend_luck():
                return dict(res, ok=False, message="Plus de point de chance.")
            return dict(res, desavantage=True, message="Chanceux : désavantage imposé à l'attaquant (point de chance "
                                                         "dépensé).")
        if option.get("fragment"):                       # v54 : fragment de possibilité, pas de réaction
            if not self.spend_possibility():
                return dict(res, ok=False, message="Plus de fragment de possibilité.")
            return dict(res, desavantage=True, message="Fragment de possibilité : lancez un d20, l'attaquant garde "
                                                         "le moins bon des deux (fragment dépensé).")
        if option.get("spell"):
            cast = self.cast_spell(option["spell"], slot_level=1, effect="bouclier")   # +5 CA jusqu'à votre tour
            if not cast["ok"]:
                return dict(res, ok=False, message=cast["message"])
        elif option.get("objet"):                        # v77 : charge de l'objet magique
            r = self.use_item_power(option["objet"])
            if not r.get("ok"):
                return dict(res, ok=False, message=r.get("message", ""))
        elif option.get("action"):
            r = self.use_class_action(option["action"])
            if not r.get("ok"):
                return dict(res, ok=False, message=r.get("message", ""))
        self.ch.reaction_utilisee = self.ch.reaction_utilisee or option["key"]
        kind, val = option["effet"], option["valeur"]
        if kind == "ca":
            res["ca"] = 0 if option.get("spell") else int(val)          # Bouclier : effet actif, déjà dans la CA
            res["message"] = "{} : +{} à la CA contre cette attaque.".format(option["label"].split(" (")[0], val)
        elif kind == "ca_des":                           # v58 : Manœuvre protectrice (Cavalier)
            res["ca"], res["moitie"] = max(0, self._roll_formula(val, rng)), True
            res["message"] = "{} : +{} à la CA contre cette attaque ; résistance aux dégâts si elle touche.".format(
                option["label"].split(" (")[0], res["ca"])
        elif kind == "ca_de":                            # v82 : Queue (Voie de la Bête)
            res["ca"] = max(0, self._roll_formula(val, rng))
            res["message"] = "{} : +{} à la CA contre cette attaque.".format(option["label"].split(" (")[0], res["ca"])
        elif kind == "relance":                          # v58 : Bouclier runique, Déphasage chronal
            res["relance"] = True
            res["message"] = "{} : l'attaquant relance son d20 et garde le nouveau résultat.".format(
                option["label"].split(" (")[0])
        elif kind == "redirige":                         # v58 : Rune du nuage
            res["rate"] = True
            res["message"] = "{} : l'attaque vise une autre créature à 9 m ou moins (pas l'attaquant), avec le même " \
                             "jet.".format(option["label"].split(" (")[0])
        elif kind == "malus":
            n = self._roll_formula(val, rng)
            res["malus"] = n
            res["message"] = "{} : −{} au jet d'attaque.".format(option["label"].split(" (")[0], n)
        elif kind == "desavantage":
            res["desavantage"] = True
            res["message"] = "Désavantage imposé : l'attaquant relance un d20 et garde le moins bon."
        elif kind == "moitie":
            res["moitie"] = True
            res["message"] = "{} : dégâts divisés par deux.".format(option["label"].split(" (")[0])
        elif kind == "rate":                             # v55 : Moi illusoire / Double illusoire
            res["rate"] = True
            res["message"] = "{} : l'attaque rate.".format(option["label"].split(" (")[0])
        elif kind == "normal":                           # v55 : Sentinelle aux portes de la mort
            res["normal"] = True
            res["message"] = "{} : le coup critique devient un coup normal.".format(option["label"].split(" (")[0])
        elif kind == "invisible":                        # v55 : Fuite brumeuse
            self.add_effect("invisible")
            res["message"] = "{} : vous devenez invisible et vous téléportez jusqu'à 18 m (jusqu'au début de votre " \
                             "prochain tour, ou jusqu'à ce que vous attaquiez ou lanciez un sort).".format(
                                 option["label"].split(" (")[0])
        elif kind == "info":
            res["message"] = "{} : {}.".format(*option["label"].rstrip(")").split(" (", 1))
        elif kind == "reduction":
            n = max(0, self._roll_formula(val, rng))
            res["reduction"] = n
            res["message"] = "{} : dégâts réduits de {} ({}).".format(option["label"].split(" (")[0], n, val)
        return res

    @staticmethod
    def _roll_formula(formula: str, rng) -> int:
        dice, flat = D.parse_damage(formula)
        total = flat
        for sign, n, sides in dice:
            total += sign * sum(rng.randint(1, sides) for _ in range(n))
        return total

    def damage_after_reactions(self, amount: int, effects: list[dict]) -> int:
        for e in effects:
            if e.get("reduction"):
                amount = max(0, amount - e["reduction"])
            if e.get("moitie"):
                amount //= 2
        return amount

    # ------------------------------------------------------------------ v52 : jet de concentration
    def concentration_dc(self, damage: int) -> int:
        dc = max(10, int(damage) // 2)
        return min(dc, 30) if self.sheet_edition == 2024 else dc

    def concentration_save_spec(self, damage: int) -> "D.RollSpec":
        """JS de Constitution pour maintenir la concentration : maîtrise, effets, Mage de guerre, Esprit occulte…"""
        spec = self.save_spec("Constitution")
        extra = [s for s in self.concentration_advantage() if s not in spec.avantage]
        spec.avantage = list(spec.avantage) + extra
        spec.mode = D.mode_of(spec.avantage, spec.desavantage, spec.echec)
        if self.wears_magic("orbe de skoraeus"):
            spec.terms = list(spec.terms) + [D.Term("Orbe de Skoraeus", 2)]   # v77 : Esprit astucieux
        if "constellation_dragon" in self.ch.effets_actifs:
            self.dragon_floor(spec)                      # v69
        spec.title = "Concentration — {} (DD {})".format(self.ch.concentration or "sort", self.concentration_dc(damage))
        spec.note = (spec.note + " — " if spec.note else "") + "DD {} : moitié des dégâts subis, minimum 10".format(
            self.concentration_dc(damage))
        return spec

    def resolve_concentration(self, total: int, damage: int) -> str:
        """Applique le résultat : sur un échec, le sort et ses effets prennent fin."""
        dc = self.concentration_dc(damage)
        self.pending_concentration = 0
        if int(total) >= dc:
            return "Concentration maintenue sur {} ({} contre DD {}).".format(self.ch.concentration, total, dc)
        old = self.break_concentration()
        return "Concentration rompue ({} contre DD {}) : {} prend fin.".format(total, dc, old)
