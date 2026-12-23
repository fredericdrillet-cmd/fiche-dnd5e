"""v63 — Morsure vampirique du dhampir (Van Richten) : une arme naturelle, donc un jet d'attaque de l'action Attaquer
(Constitution + maîtrise, avantage tant qu'il manque la moitié des PV ou plus), puis 1d4 + Con perforants si elle
touche. Au toucher, on peut se renforcer (bonus de maîtrise fois par repos long) : regagner les PV des dégâts de la
morsure, ou ajouter ce nombre au prochain test de caractéristique ou jet d'attaque. Logique pure, sans Qt."""
from __future__ import annotations

from typing import Optional

from .rules import norm

BITE = "Morsure vampirique"
BITE_WEAPON = {"nom": BITE, "categorie": "courante", "type": "cac", "degats": "1d4", "type_degats": "perforant",
               "proprietes": [], "portee": "", "polyvalent": "", "botte": "", "naturelle": True}
BITE_BONUS = "morsure:bonus"                             # ressources_utilisees : bonus en attente (0 = aucun)
BITE_HEAL, BITE_NEXT = "morsure:soin", "morsure:prochain_jet"
_NEXT_KINDS = ("attaque", "sort", "test", "competence")


class VampireBiteMixin:
    def has_vampire_bite(self) -> bool:
        return any(norm(c.get("nom", "")) == norm(BITE) for c in self._race_trait_list())

    def bite_slot(self) -> dict:
        return {"nom": BITE, "bonus": 0, "maitrise": True, "affichage": BITE}

    def bite_bloodied(self) -> bool:
        """« Tant qu'il vous manque la moitié ou plus de vos points de vie »."""
        pv = int(self.ch.pv_actuels)
        return 0 <= pv and pv * 2 <= self.hp_max()       # négatif : PV au maximum

    def bite_resource(self) -> str:
        return next((a["ressource_race"] for a in self.race_actions() if norm(a["nom"]) == norm(BITE)), "")

    def bite_uses_left(self) -> int:
        key = self.bite_resource()
        return max(0, self.prof - self.resource_used(key)) if key else 0

    def bite_on_hit(self, slot: Optional[dict]) -> list[dict]:
        if not slot or slot.get("nom") != BITE or self.bite_uses_left() < 1:
            return []
        cost = "1 utilisation ({} / {})".format(self.bite_uses_left(), self.prof)
        return [{"key": key, "label": "{} (cible ni artificielle, ni mort-vivante)".format(text), "dice": "",
                 "cout": cost, "action": "", "niveau": 0, "groupe": "morsure", "ressource": self.bite_resource()}
                for key, text in ((BITE_HEAL, "Se renforcer : regagner les PV des dégâts de la morsure"),
                                  (BITE_NEXT, "Se renforcer : ajouter ces dégâts à votre prochain test ou jet d'attaque"))]

    def bite_result(self, chosen: list, total: int) -> str:
        """Après les dégâts de la morsure (perforants infligés) : applique le renforcement choisi."""
        n = max(0, int(total))
        if BITE_HEAL in (chosen or []):
            return "{} : vous regagnez {} PV.".format(BITE, self.heal(n))
        if BITE_NEXT in (chosen or []) and n:
            self.set_resource_used(BITE_BONUS, n)
            return "{} : +{} à votre prochain test de caractéristique ou jet d'attaque.".format(BITE, n)
        return ""

    def bite_modifiers(self) -> list[tuple[str, dict]]:
        n = self.resource_used(BITE_BONUS)
        return [(BITE, {"attaque": [n], "tests": {"*": [n]}})] if n else []

    def bite_bonus_spent(self, kind: str) -> None:
        """Le jet qui vient d'être fait a pris le bonus en attente."""
        if kind in _NEXT_KINDS and self.resource_used(BITE_BONUS):
            self.set_resource_used(BITE_BONUS, 0)
