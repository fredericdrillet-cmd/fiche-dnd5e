"""
Objets qui évoluent (v54) — logique pure mélangée à Engine.

Deux familles du catalogue changent d'effets au fil de la campagne, sur décision du MJ :
  - Wildemount (Explorer's Guide) — Bras des Traîtres et Vestiges de la Divergence : Dormant → Éveillé → Exalté ;
  - Fizban (Trésor draconique) — objets de trésor : Endormi → Agité → Éveillé → Ascendant.

Au chargement (`mark_evolving`), la description est découpée en introduction + un texte par état
(item["evolution"] = {"intro": str, "etats": [{"etat", "description", "rarete"}]}). Le joueur choisit l'état de
SON exemplaire (clic droit dans l'inventaire) : entry["etat_evolution"] (nom de l'état, le premier par défaut).

`entry_item(entry)` renvoie la fiche de l'objet telle qu'elle s'applique à cet exemplaire : description limitée aux
états atteints (les états sont cumulatifs : tuiles, dégâts au toucher et passifs ne lisent que ce qui est débloqué),
bonus d'arme (+N attaque et dégâts) et de CA de l'état atteint, rareté de l'état (Fizban).
"""
from __future__ import annotations

import re
from typing import Optional

from .rules import norm

STATE_HEAD = re.compile(r"(?m)^(Dormante?|Éveillée?|Exaltée?)\.[ \t]*")
WEAPON_BONUS = re.compile(r"(?:bonus de \+(\d) aux jets d'attaque et de dégâts|attaque et de dégâts[^.\n]{0,60}?"
                          r"passe à \+(\d))")
AC_BONUS = re.compile(r"(?:bonus de \+(\d) à la CA|CA[^.\n]{0,40}?passe à \+(\d))")
VESTIGE_NOTE = re.compile(r"\n(?=Évolution d'un )")


def split_states(description: str) -> Optional[dict]:
    """Description Wildemount « Dormant. … Éveillé. … Exalté. … » -> {"intro", "etats"} ; None sans états."""
    heads = list(STATE_HEAD.finditer(description or ""))
    if len(heads) < 2:
        return None
    states = []
    for i, m in enumerate(heads):
        end = heads[i + 1].start() if i + 1 < len(heads) else len(description)
        text = description[m.end():end].strip()
        if i + 1 == len(heads):                          # note « Évolution d'un Vestige… » : hors des états
            text = VESTIGE_NOTE.split(text)[0].strip()
        states.append({"etat": m.group(1), "description": text, "rarete": ""})
    return {"intro": description[:heads[0].start()].strip(), "etats": states}


def mark_evolving(db, catalog_states: Optional[dict] = None) -> int:
    """Ajoute item["evolution"] aux objets qui évoluent. `catalog_states` : {nom: [{"etat", "rarete",
    "description"}]} des objets de Fizban (états fournis à part dans la référence). Renvoie le nombre d'objets."""
    n = 0
    for name, item in db.magic_items.items():
        evo = None
        extra = (catalog_states or {}).get(name)
        if extra:
            evo = {"intro": (item.get("description") or "").strip(),
                   "etats": [{"etat": s.get("etat", ""), "description": (s.get("description") or "").strip(),
                              "rarete": s.get("rarete", "")} for s in extra]}
            item["description"] = evo["intro"] + "\n" + "\n".join(
                "{} ({}). {}".format(s["etat"], s["rarete"], s["description"]) for s in evo["etats"])
        elif item.get("type") in ("Arme", "Armure", "Objet merveilleux"):
            evo = split_states(item.get("description", ""))
        if evo:
            item["evolution"] = evo
            n += 1
    return n


def _state_bonus(text: str, rx) -> Optional[int]:
    m = rx.search((text or "").replace("’", "'"))
    return int(m.group(1) or m.group(2)) if m else None


class EvolvingItemsMixin:
    """Mélangé à Engine."""

    def evolution_states(self, entry_or_name) -> list[str]:
        name = entry_or_name.get("nom", "") if isinstance(entry_or_name, dict) else entry_or_name
        evo = (self.magic_item(name) or {}).get("evolution")
        return [s["etat"] for s in evo["etats"]] if evo else []

    def evolution_index(self, entry: dict) -> int:
        states = self.evolution_states(entry)
        if not states:
            return -1
        cur = norm(entry.get("etat_evolution") or "")
        return next((i for i, s in enumerate(states) if norm(s) == cur), 0)

    def evolution_state(self, entry: dict) -> str:
        states = self.evolution_states(entry)
        return states[self.evolution_index(entry)] if states else ""

    def set_evolution_state(self, index: int, state: str) -> str:
        """Change l'état d'un objet de ch.objets_magiques ; renvoie un message (« » si refusé)."""
        if not 0 <= index < len(self.ch.objets_magiques):
            return ""
        entry = self.ch.objets_magiques[index]
        states = self.evolution_states(entry)
        hit = next((s for s in states if norm(s) == norm(state)), None)
        if not hit:
            return ""
        entry["etat_evolution"] = hit
        self.sync_magic_gear()                           # bonus de l'arme / de l'armure portée
        return "{} : état {}.".format(entry.get("nom", ""), hit.lower())

    def entry_item(self, entry: dict) -> dict:
        """Fiche de l'objet pour CET exemplaire (état d'évolution appliqué) ; {} si l'objet est inconnu."""
        item = self.magic_item((entry or {}).get("nom", "")) or {}
        evo = item.get("evolution")
        if not evo:
            return item
        k = self.evolution_index(entry)
        reached = evo["etats"][:k + 1]
        out = dict(item)
        out["description"] = "\n".join([evo["intro"]] + ["{}. {}".format(s["etat"], s["description"])
                                                          for s in reached]).strip()
        if reached[-1].get("rarete"):
            out["rarete"] = reached[-1]["rarete"]
        weapon = ac = None
        for s in reached:                                # les états sont cumulatifs : le dernier bonus cité compte
            weapon = _state_bonus(s["description"], WEAPON_BONUS) or weapon
            ac = _state_bonus(s["description"], AC_BONUS) or ac
        kind = self.magic_gear_kind(item)
        if kind == "arme":
            out["bonus_fixe"] = weapon or 0
            if not weapon:                               # Fizban, état Endormi : pas encore de bonus
                out["description"] = out["description"].replace("+", "+​")
        elif kind in ("armure", "bouclier") or ac:
            out["ca"] = ac or 0
        return out
