"""
Corrections des espèces au chargement (v54) — relecture avec les textes de Monstres du Multivers (MotM) et de Theros
fournis par l'auteur. Les fichiers data/*.json ne sont pas réécrits : les corrections s'appliquent à la base chargée.

- Aasimar de MotM ajouté pour les fiches 2014 (« Aasimar (Multivers) ») : seuls les trois Aasimar de Volo (protecteur,
  fléau, déchu) étaient proposés, l'« Aasimar » de la base étant celui du Manuel des joueurs 2024.
- Gobelours : Attaque surprise sans limite d'une fois par combat (MotM).
- Centaure : Morphologie équine — pousser ou tirer (pas soulever).
- Elfe des mers : +2/+1 ou +1/+1/+1, Commun + une langue au choix ; Ami de la mer : Bêtes ayant une vitesse de nage.
- Genasi de terre : Passage sans trace au niveau 5 (et non 3) ; Marche sur la terre : tout terrain difficile (vitesse de
  marche au sol).
"""
from __future__ import annotations

AASIMAR_MOTM = "Aasimar (Multivers)"

_AASIMAR = {
    "nom": AASIMAR_MOTM, "source": "Monstres du Multivers", "edition": 2014,
    "caracteristiques": "+2, +1 (ou +1, +1, +1)", "langues": ["Commun", "Au choix"],
    "capacites": [
        {"nom": "Taille", "description": "Moyenne ou Petite, au choix à la création du personnage. Votre type de "
                                         "créature est Humanoïde."},
        {"nom": "Résistance céleste", "description": "Vous avez la résistance aux dégâts nécrotiques et aux dégâts "
                                                     "radiants."},
        {"nom": "Vision dans le noir", "description": "Vous voyez dans une lumière faible jusqu'à 18 mètres comme "
                                                      "s'il s'agissait d'une lumière vive, et dans l'obscurité comme "
                                                      "en lumière faible (en nuances de gris uniquement)."},
        {"nom": "Mains guérisseuses", "description": "Par une action, vous touchez une créature et lancez un nombre "
                                                     "de d4 égal à votre bonus de maîtrise. La créature récupère un "
                                                     "nombre de points de vie égal au total obtenu. Une fois ce trait "
                                                     "utilisé, vous ne pouvez plus l'utiliser avant d'avoir terminé un "
                                                     "repos long."},
        {"nom": "Porteur de lumière", "description": "Vous connaissez le tour de magie *Lumière*. Le Charisme est "
                                                     "votre caractéristique d'incantation pour ce sort."},
        {"nom": "Révélation céleste",
         "description": "Au niveau 3, choisissez une des révélations ci-dessous (choix définitif). Ensuite, par une "
                        "action bonus, vous libérez l'énergie céleste qui est en vous et obtenez les bénéfices de "
                        "cette révélation. La transformation dure 1 minute ou jusqu'à ce que vous y mettiez fin par "
                        "une action bonus. Une fois transformé, vous ne pouvez plus le faire avant d'avoir terminé un "
                        "repos long. Pendant la transformation, une fois à chacun de vos tours, vous pouvez infliger "
                        "à une cible des dégâts supplémentaires égaux à votre bonus de maîtrise quand vous lui "
                        "infligez des dégâts avec une attaque ou un sort (nécrotiques pour Linceul nécrotique, "
                        "radiants pour Consumation radieuse et Âme radieuse)."},
        {"nom": "Linceul nécrotique",
         "description": "Vos yeux deviennent des puits de ténèbres et des ailes spectrales incapables de voler "
                        "jaillissent de votre dos. Les créatures autres que vos alliés situées à 3 m ou moins de vous "
                        "et qui vous voient doivent réussir un jet de sauvegarde de Charisme (DD 8 + votre bonus de "
                        "maîtrise + votre modificateur de Charisme) ou être effrayées par vous jusqu'à la fin de votre "
                        "prochain tour."},
        {"nom": "Consumation radieuse",
         "description": "Une lumière brûlante irradie de vos yeux et de votre bouche. Pendant la durée, vous émettez "
                        "une lumière vive dans un rayon de 3 m et une lumière faible sur 3 m supplémentaires, et à la "
                        "fin de chacun de vos tours, chaque créature située à 3 m ou moins de vous subit des dégâts "
                        "radiants égaux à votre bonus de maîtrise."},
        {"nom": "Âme radieuse",
         "description": "Deux ailes spectrales lumineuses jaillissent de votre dos. Jusqu'à la fin de la "
                        "transformation, vous avez une vitesse de vol égale à votre vitesse de marche."},
    ],
}

# (espèce, capacité, ancien texte, nouveau texte) ; ancien texte vide : description remplacée entièrement
TEXT_FIXES = [
    # v58 : phrases entières, lues par core/situational.py
    ("Vedalken", "Détachement vedalken", "Avantage JS Int, Sag et Cha.",
     "Vous avez l'avantage à tous les jets de sauvegarde d'Intelligence, de Sagesse et de Charisme."),
    ("Elfe astral", "Ascendance féerique", "Avantage aux JS contre le charme.",
     "Vous avez l'avantage aux jets de sauvegarde pour éviter ou mettre fin à l'état charmé."),
    ("Kobold", "Héritage kobold", "Défiance : avantage aux jets",
     "Défiance : vous avez l'avantage aux jets"),
    ("Orc", "Poussée d'adrénaline", " (les utilisations reviennent aussi après un repos court)", ""),   # v58 : MotM
    ("Gobelours", "Attaque surprise", " Une seule fois par combat.", ""),
    ("Centaure", "Morphologie équine", "pousser, tirer ou soulever", "pousser ou tirer"),
    ("Elfe des mers", "Ami de la mer", "",
     "Vous pouvez communiquer des idées simples à toute Bête disposant d'une vitesse de nage. Elle comprend le sens de "
     "vos paroles, mais vous n'avez aucune capacité particulière à la comprendre en retour."),
    ("Genasi de terre", "Fusion avec la pierre", "Niveau 3 : *Passage sans trace*", "Niveau 5 : *Passage sans trace*"),
    ("Genasi de terre", "Marche sur la terre", "",
     "Vous pouvez traverser un terrain difficile sans dépenser de mouvement supplémentaire si vous utilisez votre "
     "vitesse de marche sur le sol ou un plancher."),
]


def apply(db) -> list[str]:
    """Applique les corrections à `db.races` ; renvoie la liste de ce qui a été changé (pour les tests)."""
    done = []
    if AASIMAR_MOTM not in db.races:
        import copy
        db.races[AASIMAR_MOTM] = copy.deepcopy(_AASIMAR)
        done.append(AASIMAR_MOTM)
    sea = db.races.get("Elfe des mers")
    if sea and sea.get("edition", 2014) == 2014:
        sea["caracteristiques"] = "+2, +1 (ou +1, +1, +1)"
        sea["langues"] = ["Commun", "Au choix"]
        done.append("Elfe des mers : caractéristiques et langues")
    for race, cap, old, new in TEXT_FIXES:
        entry = next((c for c in (db.races.get(race) or {}).get("capacites", []) if c.get("nom") == cap), None)
        if entry is None:
            continue
        if not old:
            entry["description"] = new
        elif old in entry["description"]:
            entry["description"] = entry["description"].replace(old, new)
        else:
            continue
        done.append("{} : {}".format(race, cap))
    return done
