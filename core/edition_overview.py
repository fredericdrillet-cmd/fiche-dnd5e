"""
Résumé d'une édition pour la fenêtre « Nouveau personnage » (v54) : ce que chaque édition propose à la création
(espèces, classes et nombre de sous-classes, historiques, dons, sorts) — calculé sur la base chargée, avec les mêmes
filtres que la fiche (Engine.race_options(), background_options(), feat_options(), editions.filter_items()).
"""
from __future__ import annotations

from . import editions as E

HIGHLIGHTS = {
    E.MODE_2014: [
        "Bonus de caractéristiques donnés par l'espèce (règle\u00a0«\u00a0Tasha\u00a0» +2/+1 libre en option)",
        "Sous-classe choisie au niveau 1, 2 ou 3 selon la classe",
        "Artificier jouable, nombreuses sous-classes des suppléments (Xanathar, Tasha, Wildemount…)",
    ],
    E.MODE_2024: [
        "Bonus de caractéristiques et don d'origine donnés par l'historique",
        "Sous-classe au niveau 3 pour toutes les classes ; bottes d'arme (maîtrises d'armes)",
        "Règles révisées du Manuel des joueurs 2024 (sorts, dons, classes rééquilibrés)",
    ],
}


def _subclass_family(name: str) -> str:
    """« Voie totémique - Ours » et « Voie totémique - Loup » comptent pour une seule sous-classe."""
    return name.split(" - ")[0].strip()


def edition_overview(db, mode: str) -> dict:
    """{classes: [(nom, nb de sous-classes)], especes, historiques, dons, sorts, points: [...]}."""
    from .engine import Engine
    eng = Engine(db, Engine.new_character(db))
    eng.set_edition_mode(mode)
    view = eng.db
    classes = []
    for cls in view.class_names():
        subs = {_subclass_family(s.get("nom", "")) for s in view.subclasses(cls) if eng.allowed(s) and s.get("nom")}
        classes.append((cls, len(subs)))
    return {"classes": classes, "especes": len(eng.race_options()), "historiques": len(eng.background_options()),
            "dons": len(eng.feat_options()), "sorts": len(E.filter_items(db.spells.values(), mode)),
            "points": list(HIGHLIGHTS.get(mode, []))}
