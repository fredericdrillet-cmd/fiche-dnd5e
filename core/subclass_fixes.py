"""
Corrections des sous-classes de 2014 (v58, vérification des règles) : sorts toujours préparés (domaines, serments,
Sorcellerie lunaire) et listes étendues d'Occultiste faux ou absents des données, appliqués au chargement.
"""
from __future__ import annotations

# (classe, sous-classe, sort faux, sort du livre)
SPELL_FIXES = [
    ("Clerc", "Domaine de la Mort", "Contagion", "Coquille antivie"),
    ("Clerc", "Domaine de la Tombe", "Bannissement", "Flétrissement"),
    ("Clerc", "Domaine de l'Ordre", "Communication à distance", "Mot de guérison de groupe"),
    ("Clerc", "Domaine de la Paix", "Sanctuaire privé de Mordenkainen", "Sphère résiliente d'Otiluke"),
    ("Paladin", "Serment des Guetteurs", "Aura de vie", "Aura de pureté"),
]
# listes absentes des données importées
SPELL_LISTS = {
    ("Paladin", "Parjure"): [
        "Représailles infernales", "Blessure", "Couronne du dément", "Ténèbres", "Animation des morts", "Malédiction",
        "Flétrissement", "Confusion", "Contagion", "Domination de personne"],
    ("Paladin", "Serment de la Couronne"): [
        "Injonction", "Duel forcé", "Lien de protection", "Zone de vérité", "Aura de vitalité", "Esprits gardiens",
        "Bannissement", "Gardien de la foi", "Cercle de pouvoir", "Quête"],
    # par palier : pleine lune, nouvelle lune, croissant de lune
    ("Ensorceleur", "Sorcellerie lunaire"): [
        "Flamme sacrée", "Bouclier", "Rayon empoisonné", "Couleurs dansantes", "Restauration partielle",
        "Cécité/Surdité", "Modification d'apparence", "Dissipation de la magie", "Toucher du vampire", "Monture fantôme",
        "Protection contre la mort", "Confusion", "Terrain hallucinatoire", "Lien télépathique de Rary",
        "Immobilisation de monstre", "Double illusoire"],
    ("Occultiste", "L'Immortel"): [
        "Simulacre de vie", "Rayon empoisonné", "Cécité/Surdité", "Silence", "Mort simulée", "Communication avec les morts",
        "Aura de vie", "Protection contre la mort", "Contagion", "Mythes et légendes"],
    ("Occultiste", "Le Mort-vivant"): [
        "Fléau", "Simulacre de vie", "Cécité/Surdité", "Force fantasmagorique", "Monture fantôme",
        "Communication avec les morts", "Protection contre la mort", "Invisibilité supérieure", "Coquille antivie",
        "Brume mortelle"],
}


def apply(db) -> None:
    for cls, data in db.classes.items():
        for sub in data.get("sous_classes", []):
            if str(sub.get("edition", 2014)) != "2014":
                continue
            wanted = SPELL_LISTS.get((cls, sub["nom"]))
            if wanted:
                sub["sorts_domaine"] = list(wanted)
            for c, name, old, new in SPELL_FIXES:
                spells = sub.get("sorts_domaine") or []
                if (c, name) == (cls, sub["nom"]) and new not in spells:
                    sub["sorts_domaine"] = [new if s == old else s for s in spells]
