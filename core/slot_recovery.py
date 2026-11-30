"""
Récupération d'emplacements (v53) — Récupération arcanique (Magicien 1) et Récupération naturelle (Druide, Cercle de
la Terre : 2014 « Ressourcement » niveau 2, 2024 niveau 6).

Une fois par repos long (utilisation de la tuile) : emplacements dépensés dont la somme des niveaux est au plus la
moitié du niveau de la classe (arrondie au supérieur), aucun de niveau 6+. Utilisable via la tuile à tout moment
(choix de la table) et proposée à la fin d'un repos court si elle n'a pas servi.
"""
from __future__ import annotations

import math

RECOVERIES = {   # clé : (classe, tuile 2014, tuile 2024, nom)
    "arcanique": ("Magicien", "cap:recuperation_arcanique", "cap:recuperation_arcanique", "Récupération arcanique"),
    "naturelle": ("Druide", "cap:ressourcement", "cap:recuperation_naturelle_emplacements", "Récupération naturelle"),
}
TILE_KIND = {"cap:recuperation_arcanique": "arcanique", "cap:ressourcement": "naturelle",
             "cap:recuperation_naturelle_emplacements": "naturelle"}


class SlotRecoveryMixin:
    """Mélangé à Engine."""

    def recovery_tile_id(self, kind: str) -> str:
        cls, t14, t24, _ = RECOVERIES[kind]
        return t24 if self.sheet_edition == 2024 else t14

    def recovery_available(self, kind: str) -> bool:
        """La tuile existe pour ce personnage et n'a pas servi depuis le repos long."""
        tid = "classe:" + self.recovery_tile_id(kind)
        t = next((x for x in self.turn_actions() if x["id"] == tid), None)
        return bool(t and self.resource_used(self.recovery_tile_id(kind)) == 0)

    def recovery_budget(self, kind: str) -> int:
        return math.ceil(self.class_level(RECOVERIES[kind][0]) / 2)

    def recovery_spent_levels(self) -> list[int]:
        """Niveaux des emplacements dépensés récupérables (1 à 5), un par emplacement."""
        out = []
        for i, used in enumerate(self.ch.emplacements_utilises[:5]):
            out += [i + 1] * int(used)
        return out

    def recovery_auto(self, kind: str) -> list[int] | None:
        """Tous les emplacements dépensés tiennent dans le budget : la liste ; sinon None (choix nécessaire)."""
        spent = self.recovery_spent_levels()
        return spent if sum(spent) <= self.recovery_budget(kind) else None

    def recover_slots(self, kind: str, levels: list[int]) -> str:
        budget = self.recovery_budget(kind)
        done = []
        for lvl in sorted(levels, reverse=True):
            if lvl > 5 or lvl > budget or self.ch.emplacements_utilises[lvl - 1] <= 0:
                continue
            self.ch.emplacements_utilises[lvl - 1] -= 1
            budget -= lvl
            done.append(lvl)
        name = RECOVERIES[kind][3]
        if not done:
            return "{} : aucun emplacement récupéré.".format(name)
        return "{} : emplacement{} de niveau {} récupéré{}.".format(
            name, "s" * (len(done) > 1), ", ".join(str(x) for x in sorted(done)), "s" * (len(done) > 1))

    # ------------------------------------------------------------------ Chant reposant (Barde 2014)
    def song_of_rest_die(self) -> int:
        """Dé du Chant reposant (Barde 2014, niveau 2 : d6 ; 9 : d8 ; 13 : d10 ; 17 : d12), 0 sinon."""
        lvl = self.class_level("Barde")
        e = self.ch.find_class("Barde")
        if lvl < 2 or (e and self.class_edition(e) == 2024) or self.sheet_edition == 2024:
            return 0
        return 12 if lvl >= 17 else 10 if lvl >= 13 else 8 if lvl >= 9 else 6

    def spent_hit_dice_this_rest(self) -> bool:
        return bool(getattr(self, "_rest_hd_spent", False))
