"""
Source de magie (v53) — Ensorceleur : conversion entre points de sorcellerie et emplacements de sorts.

- Emplacement -> points : dépensez un emplacement (ou de Pacte), gagnez autant de points que son niveau (sans dépasser
  le maximum). 2014 : action bonus ; 2024 : sans action.
- Points -> emplacement (action bonus) : niveau 1 = 2 points, 2 = 3, 3 = 5, 4 = 6, 5 = 7 (niveau 5 au plus ; 2024 :
  niveau d'ensorceleur minimal 2 / 3 / 5 / 7 / 9). Un emplacement dépensé de ce niveau revient ; s'il n'y en a pas,
  l'emplacement est ajouté en plus (ch.etat_classe["emplacements_crees"]) et disparaît au repos long.
"""
from __future__ import annotations

SLOT_COST = {1: 2, 2: 3, 3: 5, 4: 6, 5: 7}
MIN_LEVEL_2024 = {1: 2, 2: 3, 3: 5, 4: 7, 5: 9}


class SorceryMixin:
    """Mélangé à Engine."""

    def font_of_magic(self) -> bool:
        return self.class_level("Ensorceleur") >= 2

    def sorcery_points(self) -> tuple[int, int]:
        """(restants, total) des points de sorcellerie (0, 0 sans réserve)."""
        tr = next((t for t in self.resource_trackers("magie") if t["key"] == "sorcellerie"), None)
        if not tr or not tr.get("total"):
            return 0, 0
        return max(0, tr["total"] - self.resource_used("sorcellerie")), tr["total"]

    def created_slots(self) -> list[int]:
        raw = (self.ch.etat_classe or {}).get("emplacements_crees") or []
        return [int(x) for x in (list(raw) + [0] * 9)[:9]]

    def creatable_slot_levels(self) -> list[int]:
        left, _ = self.sorcery_points()
        lvl = self.class_level("Ensorceleur")
        return [n for n, cost in SLOT_COST.items() if cost <= left and
                (self.sheet_edition != 2024 or lvl >= MIN_LEVEL_2024[n])]

    def convertible_slots(self) -> list[tuple[str, int]]:
        """Emplacements qu'on peut convertir : [(« slot:N » | « pacte », niveau)]."""
        out = []
        slots = self.spell_slots()
        for i, n in enumerate(slots):
            if n and self.ch.emplacements_utilises[i] < n:
                out.append(("slot:{}".format(i + 1), i + 1))
        count, plvl = self.pact()
        if count and self.ch.pacte_utilises < count:
            out.append(("pacte", plvl))
        return out

    def create_spell_slot(self, level: int) -> str:
        level = int(level)
        if level not in self.creatable_slot_levels():
            return "Impossible de créer un emplacement de niveau {}.".format(level)
        cost = SLOT_COST[level]
        self.set_resource_used("sorcellerie", self.resource_used("sorcellerie") + cost)
        used = self.ch.emplacements_utilises
        if used[level - 1] > 0:
            used[level - 1] -= 1
        else:
            extra = self.created_slots()
            extra[level - 1] += 1
            self.ch.etat_classe = dict(self.ch.etat_classe or {}, emplacements_crees=extra)
        left, total = self.sorcery_points()
        return "Source de magie : emplacement de niveau {} créé ({} points ; reste {} / {}).".format(
            level, cost, left, total)

    def convert_slot_to_points(self, slot: str) -> str:
        opts = dict(self.convertible_slots())
        if slot not in opts:
            return "Cet emplacement n'est pas disponible."
        level = opts[slot]
        if slot == "pacte":
            self.ch.pacte_utilises += 1
        else:
            self.ch.emplacements_utilises[level - 1] += 1
        before = self.resource_used("sorcellerie")
        self.set_resource_used("sorcellerie", max(0, before - level))
        gained = before - self.resource_used("sorcellerie")
        left, total = self.sorcery_points()
        return "Source de magie : emplacement de niveau {} converti en {} point{} de sorcellerie ({} / {}).".format(
            level, gained, "s" * (gained > 1), left, total)

    def sorcery_tiles(self) -> list[dict]:
        if not self.font_of_magic():
            return []
        left, total = self.sorcery_points()
        costs = ", ".join("niv. {} = {}".format(n, c) for n, c in SLOT_COST.items())
        return [
            {"id": "sorc:creer", "nom": "Créer un emplacement de sort", "icone": "🔮", "type": "Action bonus",
             "origine": "Source de magie ({} / {} points)".format(left, total),
             "description": "Dépensez des points de sorcellerie pour créer un emplacement ({}) ; niveau 5 au plus. "
                            "Un emplacement créé en plus disparaît au repos long.".format(costs),
             "disponible": bool(self.creatable_slot_levels()),
             "raison": "" if self.creatable_slot_levels() else "Pas assez de points de sorcellerie."},
            {"id": "sorc:convertir", "nom": "Convertir un emplacement en points", "icone": "♻️",
             "type": "Gratuit" if self.sheet_edition == 2024 else "Action bonus",
             "origine": "Source de magie ({} / {} points)".format(left, total),
             "description": "Dépensez un emplacement de sort : vous gagnez autant de points de sorcellerie que son "
                            "niveau (sans dépasser votre maximum).",
             "disponible": bool(self.convertible_slots()) and left < total,
             "raison": "" if left < total else "Points de sorcellerie déjà au maximum."
             if self.convertible_slots() else "Aucun emplacement disponible."}]
