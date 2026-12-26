"""v90 — audit des onze serments du paladin jusqu'au niveau 20 (règles 2014) : ce qui n'avait qu'un texte.

- Dévotion : Pureté de l'esprit (Protection contre le mal et le bien en permanence) ; Nimbe sacré, seulement en cours ;
- Anciens : Champion antique, sorts de paladin d'une action lancés par une action bonus ;
- Conquête : Réprimande méprisante (lue par le site) ; Rédemption : Esprit protecteur en fin de tour ;
- Gloire : Défense glorieuse puis riposte, Légende vivante (l'attaque ratée touche, le JS raté est relancé) ;
- Sang : Châtiment de vampirisme ; Couronne : Allégeance divine, Champion exalté (vous et les alliés à 9 m).
Ce qui touche une autre créature est appliqué par le site (web/serments.py)."""
from __future__ import annotations

import random

from . import dice as D
from .rules import norm

VAMPIRE = "chatiment_vampire"
RIPOSTE = "cap:riposte_glorieuse"


class PaladinMixin:
    """Mélangé à Engine, en premier."""

    def oath(self, frag: str, lvl: int = 1) -> int:
        """Niveau de paladin si le serment porte `frag` (règles 2014) et que l'aptitude de niveau `lvl` est acquise, sinon 0."""
        if self.sheet_edition == 2024 or not self.class_level("Paladin"):
            return 0
        n = self._sub_level("Paladin", frag)
        return n if n >= lvl else 0

    # ------------------------------------------------------------------ défenses et sauvegardes
    def pure_mind(self) -> bool:
        """Pureté de l'esprit (Dévotion 15) : sous Protection contre le mal et le bien, en permanence."""
        return bool(self.oath("devotion", 15))

    def scornful_rebuke(self) -> int:
        """Réprimande méprisante (Conquête 15) : dégâts psychiques subis par qui vous touche ; 0 sinon."""
        return max(1, self.mod("Charisme")) if self.oath("conquete", 15) and not self.at_zero() and not self.incapacitated() else 0

    def situational_options(self, spec) -> list[dict]:
        out = super().situational_options(spec)
        if "nimbe_sacre" in self.ch.effets_actifs:
            return out
        return [o for o in out if norm(o.get("source") or "") != "nimbe sacre"]

    def aura_term(self, spec, kind: str = "js"):
        spec = super().aura_term(spec, kind)
        who = (self.aura_allies or {}).get("exalte")
        if who and kind == "js" and (spec.ability == "mort" or spec.ability == "Sagesse" and "champion_exalte" not in self.ch.effets_actifs):
            spec.avantage = list(spec.avantage) + ["Champion exalté ({})".format(who)]
            D.sync_mode(spec)
        return spec

    def ally_auras(self) -> dict:
        out = super().ally_auras()
        if not out:
            return out
        if self.oath("couronne", 7) and not self.ch.reaction_utilisee and not self.incapacitated():
            out.update(garde=1, garde_cases=1, garde_nom="Allégeance divine")
        if "champion_exalte" in self.ch.effets_actifs:
            out["exalte"] = 6
        if self.oath("parjure", 7):
            out["haine"] = max(1, self.mod("Charisme"))
        return out

    # ------------------------------------------------------------------ sorts
    def quick_spell(self, spell: dict) -> bool:
        """Champion antique : les sorts de paladin d'une action se lancent par une action bonus."""
        if "champion_antique" in self.ch.effets_actifs and self.oath("anciens", 20) and "Paladin" in (spell.get("classes") or []) \
                and norm(spell.get("temps", "")).startswith(("1 action", "action")) and "bonus" not in norm(spell.get("temps", "")):
            return True
        return super().quick_spell(spell)

    # ------------------------------------------------------------------ au toucher
    def on_hit_options(self, slot=None, riders=None, crit: bool = False, psy: bool = False) -> list[dict]:
        out = super().on_hit_options(slot, riders, crit, psy)
        last = max((i for i, o in enumerate(out) if o.get("groupe") == "chatiment"), default=-1)
        if last >= 0 and self.oath("serment du sang", 15):
            out.insert(last + 1, {
                "key": VAMPIRE, "label": "Châtiment de vampirisme — le châtiment devient nécrotique et vous rend la moitié de ses dégâts "
                                         "(aucun soin contre un mort-vivant ou une créature artificielle)",
                "dice": "", "cout": "avec un Châtiment divin", "action": "", "niveau": 0, "coche": True})
        return out

    def apply_on_hit(self, options: list[dict], chosen: list[str]) -> list[tuple[str, str]]:
        out = super().apply_on_hit(options, chosen)
        if VAMPIRE in chosen and any(o["key"] == VAMPIRE for o in options) and any(la.startswith("Châtiment divin") and "amélioré" not in la for la, _d in out):
            out = [(la + " (nécrotiques)" if la.startswith("Châtiment divin") and "amélioré" not in la else la, d) for la, d in out]
            self.last_on_hit_fx.append({"nom": "Châtiment divin", "soin": True, "vampire": True, "des": ""})
        return out

    # ------------------------------------------------------------------ réactions
    def reactions(self, *a, **k) -> list[dict]:
        """Une option de Conduit divin a sa propre tuile : pas une seconde fois sous le nom de l'aptitude."""
        return [r for r in super().reactions(*a, **k) if not (r["cle"].startswith("apt:Conduit divin") and self.oath("redemption"))]

    # ------------------------------------------------------------------ tour
    def protective_spirit(self) -> str:
        """Esprit protecteur (Rédemption 15) : 1d6 + la moitié du niveau à la fin de votre tour, à la moitié de vos PV ou moins."""
        lvl = self.oath("redemption", 15)
        if not lvl or self.ch.pv_actuels <= 0 or 2 * self.ch.pv_actuels > self.hp_max():
            return ""
        return "Esprit protecteur : +{} PV.".format(self.heal(random.randint(1, 6) + lvl // 2))

    def end_turn(self) -> list[str]:
        got = self.protective_spirit()
        return [got] * bool(got) + super().end_turn()

    def new_round(self) -> list[str]:
        self.etat.pop("glorieuse", None)
        return super().new_round()

    # ------------------------------------------------------------------ tuiles
    def use_class_action(self, action_id: str, slot_level: int = 0, choice: str = "") -> dict:
        res = super().use_class_action(action_id, slot_level, choice)
        if res.get("ok") and action_id == "cap:defense_glorieuse":
            self.etat["glorieuse"] = 1                    # l'attaque rate : riposte possible
        elif res.get("ok") and action_id == RIPOSTE:
            self.etat.pop("glorieuse", None)
        return res

    def class_action_state(self, a: dict, slot_level: int = 0) -> dict:
        out = super().class_action_state(a, slot_level)
        if a.get("id") == RIPOSTE and not self.etat.get("glorieuse"):
            out.update(disponible=False, raison="Juste après une attaque que Défense glorieuse a fait rater.")
        return out
