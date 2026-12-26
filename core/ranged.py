"""
Taille, armes lourdes et distance des attaques à distance (v53) — logique pure mélangée à Engine.

- Armes lourdes : désavantage pour une créature de petite taille seulement si sa Force (Dextérité pour une arme à
  distance) est inférieure à 13 (choix de la table : un halfelin barbare reste possible).
- Distance (en cases de 1,50 m, demandée avant le d20) : ennemi au contact (1 case) -> désavantage, sauf Expert en
  arbalètes / Tireur d'élite 2024 ; au-delà de la portée normale -> désavantage, sauf Tireur d'élite ; au-delà de la
  portée longue -> impossible.
- v54 : aussi les armes de corps à corps LANCÉES (propriété « lancer », portée 6 / 18 m…) et les attaques de sort
  à distance (test « A » : portée du sort, pas de portée longue ; Artillerie magique 2014 double la portée, 2024 :
  +18 m et pas de désavantage au contact).
"""
from __future__ import annotations

import re

from .rules import fmt_meters, norm

SMALL_RACES = ("halfelin", "gnome", "kobold", "gobelin", "goblin", "svirfneblin", "fee", "pixie", "lutin")
CASE = 1.5


# v69 : sorts qui frappent aux tours suivants par une attaque de sort à distance (portée en mètres)
THROWN_LATER = {"couronne d'etoiles": 36.0, "sphere de tempete": 18.0}


class RangedMixin:
    """Mélangé à Engine."""

    def creature_size(self) -> str:
        """« Petite », « Moyenne »… lue dans les traits de l'espèce (trait « Taille »), sinon d'après l'espèce."""
        for c in self.race_capacities():
            n, d = norm(c.get("nom", "")), norm(c.get("description", ""))
            if n.startswith("taille") or d.startswith("taille"):
                text = d.split("taille", 1)[-1][:60] if d.startswith("taille") else d[:60]
                if "petite" in text and "moyenne" not in text:
                    return "Petite"
                if "moyenne" in text and "petite" not in text:
                    return "Moyenne"
        race = norm(self.ch.race or "")
        if any(race.startswith(x) for x in SMALL_RACES):
            return "Petite"
        return "Moyenne"

    def heavy_weapon_penalty(self, weapon: dict) -> str:
        """Raison du désavantage d'arme lourde (petite taille et Force / Dextérité < 13), « » sinon."""
        props = [norm(p) for p in weapon.get("proprietes", [])]
        if "lourde" not in props or self.ch.forme_active or self.creature_size() != "Petite":
            return ""
        ab = "Dextérité" if weapon.get("type") == "distance" else "Force"
        if self.score(ab) >= 13:
            return ""
        return "Arme lourde : petite taille et {} < 13".format(ab)

    def weapon_ranges(self, weapon: dict) -> tuple[float, float]:
        """(portée normale, portée longue) en mètres ; (0, 0) sans portée."""
        m = re.match(r"\s*([\d,.]+)\s*/\s*([\d,.]+)", str(weapon.get("portee", "") or ""))
        if not m:
            return 0.0, 0.0
        return float(m.group(1).replace(",", ".")), float(m.group(2).replace(",", "."))

    def is_ranged_attack(self, slot: dict) -> bool:
        name = (slot or {}).get("nom", "")               # v93 : Lance-foudre, Carte tranchante
        w = self.db.weapons.get(name) or self.model_weapon(name) or {}
        return w.get("type") == "distance"

    def is_thrown_weapon(self, slot: dict) -> bool:
        """v54 : arme de corps à corps qu'on peut lancer (dague, hachette, javeline…) avec une portée lisible."""
        w = self.db.weapons.get((slot or {}).get("nom", "")) or {}
        return w.get("type") != "distance" and self.slot_ranges(slot)[0] > 0

    @staticmethod
    def spell_range_m(spell: dict) -> float:
        """Portée en mètres d'un sort (« 36 m », « 18 mètres ») ; 0 pour contact / personnel / portée non chiffrée."""
        m = re.match(r"\s*([\d,.]+)\s*m", norm(str((spell or {}).get("portee", ""))))
        return float(m.group(1).replace(",", ".")) if m else 0.0

    def ranged_spell_reach(self, spell: dict) -> float:
        """Portée effective d'une attaque de sort à distance (0 si le sort n'en est pas une)."""
        thrown = THROWN_LATER.get(norm((spell or {}).get("nom", "")))
        if thrown:                                       # v69 : la portée est celle de l'étoile ou de l'éclair
            return thrown
        if (spell or {}).get("test") != "A":
            return 0.0
        reach = self.spell_range_m(spell)
        if reach <= CASE:
            return 0.0
        if "distant" in self.metamagic_running(spell.get("nom") or ""):   # v78 : Sort distant
            reach *= 2
        if self._has_feat("artillerie magique") or self._has_feat("percheur"):   # v58 : « Percheur » = 2014
            reach = reach + 18 if self.sheet_edition == 2024 else reach * 2
        return reach

    def range_check_spell(self, spell: dict, cases: int) -> dict:
        """{ok, desavantage, metres, message} pour une attaque de sort à distance contre une cible à `cases` cases."""
        reach = self.ranged_spell_reach(spell)
        dist = max(1, int(cases)) * CASE
        out = {"ok": True, "desavantage": [], "metres": dist, "message": ""}
        if reach and dist > reach:
            out.update(ok=False, message="Cible à {} m : au-delà de la portée du sort ({} m), l'attaque est "
                                         "impossible.".format(fmt_meters(dist), fmt_meters(reach)))
            return out
        sniper24 = self._has_feat("artillerie magique") and self.sheet_edition == 2024
        if int(cases) <= 1 and not sniper24:
            out["desavantage"].append("Ennemi au contact (1,50 m)")
        notes = list(out["desavantage"])
        if int(cases) <= 1 and sniper24:
            notes.append("Artillerie magique : pas de désavantage au contact")
        out["message"] = "; ".join(notes)
        return out

    def _has_feat(self, frag: str) -> bool:
        return any(norm(f).startswith(frag) for f in self.chosen_feats())

    def range_check(self, slot: dict, cases: int) -> dict:
        """{ok, desavantage: [raisons], message} pour une attaque à distance contre une cible à `cases` cases."""
        w = self.db.weapons.get((slot or {}).get("nom", "")) or {}
        normal, long_ = self.slot_ranges(slot)            # v54 : portée de lancer d'un objet magique
        dist = max(1, int(cases)) * CASE
        out = {"ok": True, "desavantage": [], "metres": dist}
        sharp = self._has_feat("tireur d'elite")
        sharp24 = any(norm(f).startswith("tireur d'elite") and "2024" in f for f in self.chosen_feats())
        crossbow = (self._has_feat("expert en arbalete") or self._has_feat("maitre-arbaletrier")) and ("arbalete" in norm(w.get("nom", ""))
                                                             or self.sheet_edition != 2024)
        if long_ and dist > long_:
            out.update(ok=False, message="Cible à {} m : au-delà de la portée longue ({} m), l'attaque est "
                                         "impossible.".format(fmt_meters(dist), fmt_meters(long_)))
            return out
        if normal and dist > normal and not sharp:
            out["desavantage"].append("Portée longue ({} m > {} m)".format(fmt_meters(dist), fmt_meters(normal)))
        if int(cases) <= 1 and not crossbow and not sharp24:
            out["desavantage"].append("Ennemi au contact (1,50 m)")
        notes = []
        if normal and dist > normal and sharp:
            notes.append("Tireur d'élite : pas de désavantage à longue portée")
        if int(cases) <= 1 and (crossbow or sharp24):
            notes.append("{} : pas de désavantage au contact".format("Expert en arbalètes" if crossbow
                                                                    else "Tireur d'élite"))
        out["message"] = "; ".join(out["desavantage"] + notes)
        return out
