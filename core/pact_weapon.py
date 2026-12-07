"""
Arme de pacte (v53) — Pacte de la lame de l'occultiste, logique pure mélangée à Engine.

2014 (Manuel des joueurs) :
  - « Invoquer l'arme de pacte » : une action, arme de corps à corps au choix (aussi arc / arbalète avec Arme de pacte
    améliorée), maîtrisée, magique pour les résistances ; une nouvelle invocation remplace la précédente ;
  - « Lier une arme magique » : rituel d'une heure (repos court) ; l'arme liée reparaît ensuite à chaque invocation ;
    ni artefact ni arme consciente.
2024 (manifestation) :
  - action bonus : conjurer une arme de corps à corps courante ou de guerre, OU se lier à une arme magique touchée ;
  - Charisme au lieu de Force / Dextérité, maîtrise, focaliseur ; dégâts nécrotiques, psychiques ou radiants au choix ;
  - un nouveau lien met fin au précédent (l'arme conjurée disparaît).

L'arme conjurée est une entrée de ch.objets_magiques : {"nom": PACT_ITEM, "base": arme, "uid", "pacte": True,
"invoquee": True, "type_degats_pacte"} ; une arme magique liée porte "pacte": True. Toutes deux s'équipent comme
les autres armes magiques (mannequin de l'inventaire).
"""
from __future__ import annotations

from typing import Optional

from .rules import norm

PACT_ITEM = "Arme de pacte"
PACT_ITEM_DATA = {"nom": PACT_ITEM, "type": "Arme", "precision": "arme de corps à corps", "rarete": "spéciale",
                  "lien": False, "pacte": True, "ca": 0, "js": 0, "source": "Pacte de la lame",
                  "description": "Arme invoquée par le Pacte de la lame : maîtrisée tant que vous la maniez, magique "
                                 "pour surmonter la résistance et l'immunité aux dégâts non magiques. Elle disparaît si "
                                 "elle reste à plus de 1,50 m de vous pendant 1 minute, si vous l'invoquez à nouveau, "
                                 "si vous la congédiez (aucune action) ou si vous mourez."}
PACT_DAMAGE_TYPES = ["nécrotique", "psychique", "radiant"]
RANGED_IMPROVED = ("Arc court", "Arc long", "Arbalète légère", "Arbalète lourde")


class PactWeaponMixin:
    """Mélangé à Engine."""

    # ------------------------------------------------------------------ état
    def has_pact_blade(self) -> bool:
        return norm(getattr(self.ch, "pacte", "") or "").startswith("pacte de la lame") and \
            self.class_level("Occultiste") >= (1 if self.sheet_edition == 2024 else 3)

    def pact_entries(self) -> list[tuple[int, dict]]:
        return [(i, e) for i, e in enumerate(self.ch.objets_magiques) if e.get("pacte")]

    def pact_entry_for_slot(self, slot: Optional[dict]) -> Optional[dict]:
        uid = (slot or {}).get("objet")
        if not uid or not self.has_pact_blade():
            return None
        return next((e for e in self.ch.objets_magiques if e.get("uid") == uid and e.get("pacte")), None)

    def pact_conjure_options(self) -> list[str]:
        """Formes possibles de l'arme invoquée (2014 : toute arme de corps à corps, + arcs et arbalètes avec Arme de
        pacte améliorée ; 2024 : arme de corps à corps courante ou de guerre)."""
        out = [n for n, w in self.db.weapons.items() if w.get("type") == "cac" and n != "Mains nues"
               and w.get("categorie") in ("courante", "guerre")]
        if self.sheet_edition != 2024 and "arme_pacte:+1" in self.invocation_effects():
            out += [n for n in RANGED_IMPROVED if n in self.db.weapons]
        return sorted(out, key=norm)

    def pact_bond_candidates(self) -> list[tuple[int, str]]:
        """Armes magiques de l'inventaire qui peuvent devenir l'arme de pacte : [(indice, nom affiché)]
        (ni artefact, ni arme consciente, ni l'arme conjurée)."""
        out = []
        for i, e in enumerate(self.ch.objets_magiques):
            if not e.get("base") or e.get("invoquee") or e.get("detruit"):
                continue
            item = self.magic_item(e.get("nom", "")) or {}
            if self.magic_gear_kind(item) != "arme" or norm(item.get("rarete", "")).startswith("artef"):
                continue
            if "doue de conscience" in norm(item.get("description", "")) or "arme consciente" in \
                    norm(item.get("description", "")):
                continue
            out.append((i, self.magic_display_name(e)))
        return out

    # ------------------------------------------------------------------ commandes
    def _drop_conjured(self) -> None:
        for i, e in reversed(self.pact_entries()):
            if e.get("invoquee"):
                self.unequip_magic_gear(i)
                del self.ch.objets_magiques[i]

    def conjure_pact_weapon(self, base: str, damage_type: str = "") -> str:
        """Invoque l'arme de pacte (forme `base`) dans la main ; 2014 : l'arme magique liée reparaît à la place si
        `base` est son nom affiché. Renvoie le message."""
        if not self.has_pact_blade():
            return "Pas de Pacte de la lame."
        bonded = [(i, e) for i, e in self.pact_entries() if not e.get("invoquee")]
        if self.sheet_edition != 2024 and bonded and base == self.magic_display_name(bonded[0][1]):
            self._drop_conjured()
            i, e = bonded[0]
            msg = self.equip_magic_gear(i)
            return "Arme de pacte : {} reparaît dans votre main. {}".format(self.magic_display_name(e), msg).strip()
        if base not in self.pact_conjure_options():
            return "Forme d'arme de pacte inconnue : {}.".format(base)
        self._drop_conjured()
        if self.sheet_edition == 2024:                   # 2024 : un nouveau lien met fin au précédent
            for _, e in self.pact_entries():
                e.pop("pacte", None)
                e.pop("type_degats_pacte", None)
        entry = {"nom": PACT_ITEM, "base": base, "bonus": 0, "uid": self._new_uid(), "equipe": False,
                 "harmonise": False, "pacte": True, "invoquee": True}
        if damage_type in PACT_DAMAGE_TYPES and self.sheet_edition == 2024:
            entry["type_degats_pacte"] = damage_type
        self.ch.objets_magiques.append(entry)
        msg = self.equip_magic_gear(len(self.ch.objets_magiques) - 1)
        return "Arme de pacte invoquée : {}{}. {}".format(base, " (dégâts {})".format(damage_type)
                                                          if entry.get("type_degats_pacte") else "", msg).strip()

    def bind_pact_weapon(self, index: int, damage_type: str = "") -> str:
        """Lie l'arme magique n° `index` : elle devient l'arme de pacte (l'ancien lien et l'arme conjurée cessent)."""
        if not self.has_pact_blade():
            return "Pas de Pacte de la lame."
        if index not in [i for i, _ in self.pact_bond_candidates()]:
            return "Cette arme ne peut pas devenir votre arme de pacte."
        target = self.ch.objets_magiques[index]
        uid = target.get("uid")
        self._drop_conjured()
        for _, e in self.pact_entries():
            e.pop("pacte", None)
            e.pop("type_degats_pacte", None)
        idx = next(i for i, e in enumerate(self.ch.objets_magiques) if e.get("uid") == uid)
        entry = self.ch.objets_magiques[idx]
        entry["pacte"] = True
        if damage_type in PACT_DAMAGE_TYPES and self.sheet_edition == 2024:
            entry["type_degats_pacte"] = damage_type
        msg = self.equip_magic_gear(idx) if self.sheet_edition == 2024 else ""   # 2024 : touchée -> en main
        return "{} est désormais votre arme de pacte{}. {}".format(
            self.magic_display_name(entry), " (rituel d'une heure)" if self.sheet_edition != 2024 else "",
            msg).strip()

    def dismiss_pact_weapon(self) -> str:
        """Congédie l'arme conjurée (aucune action) ; 2014 : l'arme liée rejoint son espace extradimensionnel."""
        names = []
        for i, e in reversed(self.pact_entries()):
            names.append(self.magic_display_name(e))
            if e.get("invoquee"):
                self.unequip_magic_gear(i)
                del self.ch.objets_magiques[i]
            elif self.sheet_edition != 2024:
                self.unequip_magic_gear(i)
        return "Arme de pacte congédiée{}.".format(" : " + ", ".join(names) if names else "")

    def pact_on_death(self) -> str:
        """v54 : l'arme conjurée disparaît à la mort de l'occultiste (l'arme magique liée reste dans l'inventaire)."""
        conj = [e for _, e in self.pact_entries() if e.get("invoquee")]
        if not conj:
            return ""
        self._drop_conjured()
        return " L'arme de pacte invoquée disparaît."

    # ------------------------------------------------------------------ tuiles
    def pact_tiles(self) -> list[dict]:
        if not self.has_pact_blade():
            return []
        ed24 = self.sheet_edition == 2024
        kind = "Action bonus" if ed24 else "Action"
        conj = [e for _, e in self.pact_entries() if e.get("invoquee")]
        bonded = [e for _, e in self.pact_entries() if not e.get("invoquee")]
        desc = ("Conjurez une arme de corps à corps courante ou de guerre dans votre main : vous la maîtrisez, "
                "attaquez avec votre Charisme si c'est mieux, et pouvez infliger des dégâts nécrotiques, psychiques ou "
                "radiants. Elle apparaît dans l'inventaire, équipée." if ed24 else
                "Créez une arme de corps à corps au choix dans votre main vide : maîtrisée, magique pour les "
                "résistances. Elle apparaît dans l'inventaire, équipée ; une nouvelle invocation remplace la "
                "précédente." + (" Votre arme magique liée peut reparaître à la place." if bonded else ""))
        out = [{"id": "pacte:invoquer", "nom": "Invoquer l'arme de pacte", "icone": "🗡", "type": kind,
                "origine": "Pacte de la lame", "description": desc}]
        out.append({"id": "pacte:lier", "nom": "Lier une arme magique", "icone": "🔗",
                    "type": kind if ed24 else "Spécial", "origine": "Pacte de la lame",
                    "description": ("Créez un lien avec une arme magique que vous touchez (personne d'autre n'y est "
                                    "harmonisé) : elle devient votre arme de pacte ; l'ancien lien prend fin."
                                    if ed24 else "Rituel d'une heure (possible pendant un repos court) en tenant une "
                                    "arme magique : elle devient votre arme de pacte et reparaît à chaque invocation. "
                                    "Ni artefact, ni arme consciente.")})
        if conj or (bonded and not ed24):
            out.append({"id": "pacte:congedier", "nom": "Congédier l'arme de pacte", "icone": "✋", "type": "Gratuit",
                        "origine": "Pacte de la lame", "description": "Aucune action : l'arme conjurée disparaît"
                        + ("" if ed24 else " ; l'arme liée rejoint son espace extradimensionnel") + "."})
        return out

    # ------------------------------------------------------------------ effets sur l'arme
    def pact_damage_riders(self, slot: dict) -> tuple[list, list]:
        """Dégâts des manifestations sur l'arme de pacte : Buveuse de vie 2014 (+Cha nécrotiques à chaque coup),
        2024 (1d6 au choix, une fois par tour : à cocher)."""
        if self.pact_entry_for_slot(slot) is None:
            return [], []
        names = {norm(m["nom"]) for m in self.active_invocations()}
        if "buveuse de vie" not in names:
            return [], []
        if self.sheet_edition == 2024:
            return [], [("Buveuse de vie : +1d6 (nécrotique, psychique ou radiant, une fois par tour)", "1d6",
                         "nécrotique")]
        cha = max(1, self.mod("Charisme"))
        return [("Buveuse de vie : +{} nécrotique".format(cha), str(cha), "nécrotique")], []
