"""v83 — audit des dix collèges bardiques jusqu'au niveau 20 (règles 2014) : ce qui n'avait qu'un texte.

- Éloquence : Faconde (un d20 de 9 ou moins compte 10 en Persuasion et en Tromperie) ;
- Épées : Moulinet (+3 m après l'action Attaquer), Moulinet de maître (un d6 gratuit au lieu du dé d'inspiration) ;
- Vaillance : Magie guerrière demande un sort lancé avec l'action ; l'Inspiration martiale passe par la tuile Inspiration
  bardique (le bénéficiaire garde le dé), elle n'a plus de tuile à part ;
- Commandants : Hymne de ralliement (avantage contre charmé / effrayé à qui détient le dé) ;
- Discorde : Fréquence résonnante (un 1 compte 2 aux dés de tonnerre et psychiques ; résistance au tonnerre ignorée au
  niveau 10, appliquée par le site) ;
- Esprits : Assistance offert, d6 du Focaliseur spirituel (niveau 6), Séance spirituelle (choix de core/build_choices.py).
"""
from __future__ import annotations

from typing import Optional

from .rules import norm

FLOURISHES = ("cap:fioriture_defensive", "cap:fioriture_tranchante", "cap:fioriture_mobile")
SCHOOLS = ("divination", "necromancie")


class BardeMixin:
    """Mélangé à Engine, en premier."""

    def college(self, frag: str, lvl: int = 3) -> int:
        """Niveau de barde si le collège porte `frag` et que l'aptitude de niveau `lvl` est acquise, sinon 0."""
        n = self._sub_level("Barde", frag)
        return n if n >= lvl else 0

    # ------------------------------------------------------------------ jets
    def skill_spec(self, name: str):
        spec = super().skill_spec(name)
        if name in ("Persuasion", "Tromperie") and spec.d20_min < 10 and self.college("eloquence"):
            spec.d20_min, spec.floor_label = 10, "Faconde"
            spec.note = (spec.note + " — " if spec.note else "") + "Faconde : un d20 de 9 ou moins compte 10"
        return spec

    def advantages_against(self, spec, states=(), magic: bool = False) -> list[str]:
        out = super().advantages_against(spec, states, magic)
        held = self.bardic_held() or {}
        if held.get("college") == "commandants" and {"charme", "effraye"} & set(states or ()):
            out.append("Hymne de ralliement")
        return out

    def class_speed_bonus(self, armor_category: str) -> float:
        more = 3.0 if int(self.ch.tour_attaques or 0) > 0 and self.college("epees") and self.in_combat() else 0.0
        return super().class_speed_bonus(armor_category) + more

    # ------------------------------------------------------------------ sorts
    def bard_spell(self, spell: dict) -> bool:
        n = norm(spell.get("nom", ""))
        return "Barde" in (spell.get("classes") or []) or any(
            norm(s.get("nom", "")) == n for s in self.ch.sorts.get("Barde", [])) or any(
            norm(x) == n for k in ("secrets_magiques", "seance_spirituelle")
            for x in (self.ch.options_classe or {}).get(k) or [])

    def focus_dice(self, spell: dict) -> list[tuple[str, str]]:
        """Focaliseur spirituel (Esprits 6) : 1d6 à un jet de dégâts ou de soins d'un sort de barde."""
        return [("Focaliseur spirituel", "1d6")] if self.college("esprits", 6) and self.bard_spell(spell) else []

    def spell_damage_dice(self, spell: dict) -> list[tuple[str, str]]:
        through = norm(spell.get("nom", "")) in self.THROUGH_WEAPON
        return super().spell_damage_dice(spell) + ([] if through else self.focus_dice(spell))

    def damage_die_min(self, title: str, damage_type: str = "", kind: str = "degats") -> int:
        """Plus petite valeur d'un dé de ce jet : 2 avec Fréquence résonnante (sort de barde, tonnerre ou psychique)."""
        if kind != "degats" or not self.college("discorde") or \
                not any(w in norm(damage_type) for w in ("tonnerre", "psychique")):
            return 1
        name = str(title or "").split(" — ")[-1].split(" (critique")[0].split(" (niveau")[0].strip()
        spell = self.db.find_spell(name)
        return 2 if spell and self.bard_spell(spell) else 1

    def pierces(self, spell_name: str) -> str:
        """Type dont ce sort ignore la résistance (Fréquence résonnante, niveau 10) ou ''."""
        spell = self.db.find_spell(spell_name) if spell_name and self.college("discorde", 10) else None
        return "tonnerre" if spell and self.bard_spell(spell) else ""

    def bard_granted_spells(self) -> list[dict]:
        out = []

        def add(name, src, usage):
            sp = self.db.find_spell(name)
            if sp:
                out.append({"nom": sp["nom"], "niveau": sp["niveau"], "usage": usage, "source": src, "sort": sp,
                            "categorie": "Barde", "emplacement": bool(sp["niveau"]), "limite": "", "cle": "", "cible": "",
                            "classe": "Barde", "carac": "Charisme"})
        if self.college("esprits"):
            add("Assistance", "Murmures guides", "Sort mineur connu, portée 18 m (à volonté)")
        if self.college("esprits", 6):
            for name in self.build_choice("seance_spirituelle"):
                add(name, "Séance spirituelle", "Sort de barde connu jusqu'au repos long")
        return out

    def seance_options(self) -> dict:
        """Sorts de divination ou de nécromancie, de niveau ≤ participants (bonus de maîtrise) et que vous pouvez lancer."""
        top = min(self.prof, max((i + 1 for i, n in enumerate(self.spell_slots()) if n), default=0))
        return {s["nom"]: "" for s in self.db.all_spells() if s["niveau"] <= top and self.allowed(s)
                and norm(s.get("ecole", "")).startswith(SCHOOLS)}

    # ------------------------------------------------------------------ tuiles
    def class_tile_actions(self) -> list[dict]:
        out = super().class_tile_actions()
        if self.sheet_edition != 2024 and self.college("creation", 14):
            for a in out:
                if a["id"] == "cap:representation_creation":
                    a["description"] = ("Créez jusqu'à {} objets non magiques à la fois, sans limite de valeur : un seul de "
                                        "taille Très grande au plus, les autres de taille P ou TP. (Ensuite : emplacement "
                                        "de niveau 2+.)").format(max(2, self.mod("Charisme")))
        return [a for a in out if a["id"] != "cap:inspiration_combat"]

    def class_action_state(self, a: dict, slot_level: int = 0) -> dict:
        st = super().class_action_state(a, slot_level)
        if a["id"] == "cap:magie_guerriere" and st["disponible"] and self.in_combat() and not (
                self.per_turn_used("sort_action") or self.per_turn_used("mineur_action")):
            st.update(disponible=False, raison="Lancez d'abord un sort de barde avec votre action.")
        return st

    def table_riders(self, slot: Optional[dict], acts: dict, psy: bool = False) -> list[dict]:
        """Moulinet de maître (Épées 14) : chaque fioriture aussi avec un d6, sans dépenser d'inspiration."""
        from .hit_riders import EXTRA, RIDERS
        out = super().table_riders(slot, acts, psy)
        if not self.college("epees", 14) or self.per_turn_used("fioriture") or not self.rider_weapon_fits("arme", slot, psy):
            return out
        for aid in FLOURISHES:
            a, row = acts.get(aid), RIDERS[aid]
            if a:
                out.append({"key": aid + ":d6", "label": "{} (Moulinet de maître) — un d6, sans inspiration".format(a["nom"]),
                            "dice": "1d6", "type": "", "cout": "", "action": "", "niveau": 0, "groupe": "fioriture",
                            "tour": "fioriture", "sans_des": False, **{k: row[k] for k in EXTRA if row.get(k)}})
        return out
