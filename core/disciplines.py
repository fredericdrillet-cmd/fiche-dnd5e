"""
Disciplines élémentaires du Moine, Voie des Quatre Éléments (2014, v53) — logique pure mélangée à Engine.

Les textes viennent de data/editions (options de la sous-classe) ; les niveaux minimaux et le nombre de
disciplines connues suivent le Manuel des joueurs : une au niveau 3 (plus Lien élémentaire, toujours connu), une de
plus aux niveaux 6, 11 et 17. Chaque discipline connue reçoit une tuile (core/class_tiles_mains.py).
"""
from __future__ import annotations

import json
from functools import lru_cache
from typing import Optional

from .paths import get_resource_path
from .rules import norm

LEVELS = {"Étreinte du vent du nord": 6, "Gong du sommet": 6, "Défense de la montagne éternelle": 11,
          "Flammes du phénix": 11, "Posture de brume": 11, "Destrier des vents": 11, "Souffle de l'hiver": 17,
          "Torrent de flammes voraces": 17, "Vague de terre grondante": 17}
ALWAYS = "Lien élémentaire"
KI_MAX = {3: 2, 5: 3, 9: 4, 13: 5, 17: 6}           # ki maximal par discipline selon le niveau de moine


@lru_cache(maxsize=1)
def discipline_defs() -> dict[str, str]:
    """{nom: description} des disciplines élémentaires."""
    try:
        with open(get_resource_path("data/editions/classes_fr.json"), encoding="utf-8") as fh:
            data = json.load(fh)
    except (OSError, ValueError):
        return {}
    out: dict[str, str] = {}

    def walk(o):
        if isinstance(o, dict):
            if o.get("categorie") == "Discipline élémentaire" and o.get("nom"):
                out[o["nom"]] = o.get("description", "") or ""
                return
            for v in o.values():
                walk(v)
        elif isinstance(o, list):
            for v in o:
                walk(v)
    walk(data)
    return out


def known_count(level: int) -> int:
    return 0 if level < 3 else 1 if level < 6 else 2 if level < 11 else 3 if level < 17 else 4


class DisciplinesMixin:
    """Mélangé à Engine."""

    def elements_monk_level(self) -> int:
        e = self.ch.find_class("Moine")
        if not e or getattr(self, "sheet_edition", 2014) == 2024 or "quatre elements" not in norm(
                e.get("sous_classe", "")):
            return 0
        return e["niveau"]

    def discipline_option_set(self) -> Optional[dict]:
        lvl = self.elements_monk_level()
        total = known_count(lvl)
        if not total:
            return None
        opts = {n: ("Prérequis : moine de niveau {}. ".format(LEVELS[n]) if n in LEVELS else "") + d
                for n, d in discipline_defs().items() if n != ALWAYS and LEVELS.get(n, 3) <= lvl}
        return {"key": "disciplines", "label": "Disciplines élémentaires (Voie des Quatre Éléments)", "total": total,
                "options": opts, "chosen": [n for n in (self.ch.options_classe or {}).get("disciplines", [])
                                            if n in opts][:total]}

    def known_disciplines(self) -> list[str]:
        s = self.discipline_option_set()
        return ([ALWAYS] + list(s["chosen"])) if s else []

    def discipline_ki_max(self) -> int:
        lvl = self.elements_monk_level()
        return max((v for k, v in KI_MAX.items() if k <= lvl), default=2)
