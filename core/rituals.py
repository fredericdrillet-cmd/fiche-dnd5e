"""
Rituels, temps d'incantation et sorts non préparés (v54) — logique pure mélangée à Engine.

- Qui peut lancer un sort en rituel (+10 minutes, sans emplacement) :
  - 2014 : Magicien (sort de son grimoire, même non préparé), Clerc / Druide / Artificier (sort préparé),
    Barde (sort connu) ; pas l'Ensorceleur, l'Occultiste, le Paladin ni le Rôdeur (hors don / manifestation) ;
  - 2024 : tout lanceur dont le sort est préparé (règle générale), et le Magicien depuis son grimoire
    (Adepte des rituels) même sans l'avoir préparé.
- En combat (`in_combat`), pas de rituel (10 minutes) ni de sort dont l'incantation dépasse un round
  (1 minute ou plus) ; exception : Grimoire éveillé (Magicien, Ordre des scribes), rituel au temps d'incantation normal.
- Une classe qui prépare ses sorts ne lance pas un sort non préparé (sauf rituel du grimoire du Magicien).
"""
from __future__ import annotations

import re

from .rules import norm

RITUAL_2014 = {"Magicien": "grimoire", "Clerc": "prepare", "Druide": "prepare", "Artificier": "prepare",
               "Barde": "connu"}
QUICK_RITUAL = "cap:rituel_rapide"                     # tuile Grimoire éveillé (Ordre des scribes, 1 / repos long)
RITUAL_TEXT = "+10 minutes d'incantation, sans emplacement"


def casting_within_round(spell: dict) -> bool:
    """Incantation d'au plus un round (action, action bonus, réaction) : possible en combat."""
    t = norm(spell.get("temps", "")).strip()
    if not t:
        return True
    return bool(re.match(r"^(?:1 )?(?:action|reaction|bonus)\b", t))


def casting_time_text(spell: dict) -> str:
    t = (spell.get("temps") or "").strip()
    return re.split(r"\s+ou\s+rituel", t, flags=re.I)[0] or t


class RitualsMixin:
    """Mélangé à Engine."""

    # ------------------------------------------------------------------ sorts de classe
    def _class_spell_entry(self, cls: str, name: str):
        from .rules import spell_key
        key = spell_key(name)
        return next((s for s in self.ch.sorts.get(cls, []) if spell_key(s.get("nom", "")) == key), None)

    def _always_prepared(self, cls: str, name: str) -> bool:
        from .rules import spell_key
        entry = self.ch.find_class(cls)
        return bool(entry) and spell_key(name) in {spell_key(d) for d in self.domain_spells(entry)}

    def spell_prepared(self, cls: str, name: str) -> bool:
        """Sort prêt à être lancé par cette classe (préparé, connu, ou toujours préparé)."""
        c = self.caster(cls)
        if not c:
            return False
        if self._always_prepared(cls, name):
            return True
        s = self._class_spell_entry(cls, name)
        if s is None:
            return False
        return c["mode"] == "known" or bool(s.get("prepare", False))

    def spell_classes(self, name: str) -> list[str]:
        """Classes de lanceur qui ont ce sort (liste, grimoire ou toujours préparé)."""
        return [c["classe"] for c in self.casters()
                if self._class_spell_entry(c["classe"], name) is not None or self._always_prepared(c["classe"], name)]

    def ritual_ability(self, name: str, cls: str = "") -> dict:
        """{possible, seul, classe} : le sort peut-il être lancé en rituel par l'une des classes (ou `cls`) ?
        `seul` : rituel uniquement (Magicien, sort du grimoire non préparé)."""
        spell = self.db.find_spell(name) or {}
        out = {"possible": False, "seul": False, "classe": ""}
        if not spell.get("rituel") or not spell.get("niveau"):
            return out
        for c in self.casters():
            k = c["classe"]
            if cls and k != cls:
                continue
            in_list = self._class_spell_entry(k, name) is not None or self._always_prepared(k, name)
            if not in_list:
                continue
            prepared = self.spell_prepared(k, name)
            ed = int(c.get("edition") or 2014)
            if k == "Magicien":                          # grimoire : préparé ou non
                ok, alone = True, not prepared
            elif ed >= 2024:
                ok, alone = prepared, False
            else:
                rule = RITUAL_2014.get(k)
                ok, alone = bool(rule) and prepared, False
            if ok and (not out["possible"] or (out["seul"] and not alone)):
                out = {"possible": True, "seul": alone, "classe": k}
        return out

    def unprepared_block(self, name: str, cls: str = "") -> str:
        """Message si le sort ne peut pas être lancé normalement faute d'être préparé ('' sinon)."""
        spell = self.db.find_spell(name) or {}
        if not spell.get("niveau"):
            return ""
        classes = [cls] if cls else self.spell_classes(name)
        classes = [k for k in classes if self.caster(k)]
        if not classes or any(self.spell_prepared(k, name) for k in classes):
            return ""
        if self.knows_granted(name):                      # accordé par ailleurs (don, espèce, objet…)
            return ""
        return "« {} » n'est pas préparé : préparez-le (onglet Magie) avant de le lancer.".format(spell.get("nom", name))

    def knows_granted(self, name: str) -> bool:
        from .rules import spell_key
        key = spell_key(name)
        return any(spell_key(g.get("nom", "")) == key for g in self.granted_spells()) or \
            any(spell_key(r.get("nom", "")) == key and r.get("debloque") for r in self.racial_spells())

    # ------------------------------------------------------------------ Grimoire éveillé
    def quick_ritual_left(self) -> int:
        tr = next((t for t in self.class_tile_trackers() if t["key"] == QUICK_RITUAL), None)
        if not tr:
            return 0
        return max(0, int(tr["total"]) - int(self.ch.ressources_utilisees.get(QUICK_RITUAL, 0)))

    # ------------------------------------------------------------------ choix au lancement
    def cast_modes(self, name: str, cls: str = "", ritual_only: bool = False) -> dict:
        """Modes de lancement possibles maintenant.
        {emplacement: bool, rituel: bool, rituel_rapide: bool, raison: str (rien de possible), note: str}.
        `ritual_only` : ligne « rituel uniquement » (Livre des secrets anciens…)."""
        spell = self.db.find_spell(name) or {}
        combat = self.in_combat()
        ability = self.ritual_ability(name, cls) if not ritual_only else {"possible": True, "seul": True}
        ritual_ok = bool(ability["possible"]) or ritual_only
        alone = ritual_only or bool(ability.get("seul"))
        short = casting_within_round(spell)
        quick = ritual_ok and self.quick_ritual_left() > 0 and short and (
            ability.get("classe") == "Magicien" or ritual_only and self.class_level("Magicien"))
        out = {"emplacement": not alone, "rituel": ritual_ok and not combat, "rituel_rapide": bool(quick and combat),
               "raison": "", "note": ""}
        if combat and not short:
            out.update(emplacement=False, rituel=False, rituel_rapide=False,
                       raison="« {} » : incantation de {} — impossible en combat (plus d'un round).".format(
                           spell.get("nom", name), casting_time_text(spell)))
            return out
        if not out["emplacement"] and not out["rituel"] and not out["rituel_rapide"]:
            out["raison"] = ("« {} » : rituel uniquement — impossible en combat (10 minutes d'incantation)."
                             .format(spell.get("nom", name)))
        elif not alone and not ritual_ok:
            block = self.unprepared_block(name, cls)
            if block:
                out.update(emplacement=False, raison=block)
        if combat and ritual_ok and not alone:
            out["note"] = "En combat : pas de rituel (10 minutes), le sort utilise un emplacement."
        return out
