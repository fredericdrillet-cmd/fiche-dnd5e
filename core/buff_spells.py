"""v61 — sorts de soutien qui dépensaient leur emplacement sans rien appliquer (Aura sacrée, Prémonition, Forteresse
d'intellect, Lueur d'espoir…) et choix d'un seul type de résistance (Protection contre une énergie, Bouclier de feu).
Données seules : `mechanics.py` les enregistre dans la bibliothèque d'effets."""
from __future__ import annotations

ADV = "avantage"
NON_MAGIC = ["contondants non magiques", "perforants non magiques", "tranchants non magiques"]
_BODY = {"Force": [ADV], "Dextérité": [ADV], "Constitution": [ADV]}

# clé, nom, icône, sort, niveau, durée, concentration, description, mods affichés, modificateur appliqué
SPELLS = [
    ("forteresse_intellect", "Forteresse d'intellect", "🧠", "Forteresse d'intellect", 3, "1 heure", True,
     "Vous avez l'avantage aux jets de sauvegarde d'Intelligence, de Sagesse et de Charisme, et la résistance aux dégâts "
     "psychiques.",
     {"resistances": ["psychiques"], "notes": ["Avantage aux JS de Intelligence", "Avantage aux JS de Sagesse",
                                               "Avantage aux JS de Charisme"]},
     {"js": {"Intelligence": [ADV], "Sagesse": [ADV], "Charisme": [ADV]}, "resistances": ["psychiques"]}),
    ("lueur_espoir", "Lueur d'espoir", "🌅", "Lueur d'espoir", 3, "1 minute", True,
     "Vous avez l'avantage aux jets de sauvegarde de Sagesse et aux jets contre la mort, et chaque soin vous rend le "
     "maximum de points de vie possible.",
     {"notes": ["Avantage aux JS de Sagesse", "Avantage aux jets contre la mort", "Soins reçus au maximum"]},
     {"js": {"Sagesse": [ADV], "mort": [ADV]}}),
    ("aura_sacree", "Aura sacrée", "😇", "Aura sacrée", 8, "1 minute", True,
     "Une lumière divine vous baigne : vous avez l'avantage à tous les jets de sauvegarde, et les autres créatures ont "
     "le désavantage aux jets d'attaque contre vous. Un fiélon ou un mort-vivant qui vous touche au corps à corps doit "
     "réussir un JS de Constitution ou être aveuglé.",
     {"js": ADV, "notes": ["Attaques contre vous : désavantage"]}, {"js": {"*": [ADV]}}),
    ("premonition", "Prémonition", "🔮", "Prémonition", 9, "8 heures", False,
     "Vous voyez le futur immédiat : avantage aux jets d'attaque, aux tests de caractéristique et aux jets de sauvegarde ; "
     "vous ne pouvez pas être surpris, et les autres créatures ont le désavantage aux jets d'attaque contre vous.",
     {"attaque": ADV, "js": ADV, "tests": ADV, "notes": ["Attaques contre vous : désavantage", "Jamais surpris"]},
     {"attaque": [ADV], "js": {"*": [ADV]}, "tests": {"*": [ADV]}}),
    ("aura_purete", "Aura de pureté", "🤍", "Aura de pureté", 4, "10 minutes", True,
     "Dans l'aura, vous résistez aux dégâts de poison et avez l'avantage aux jets de sauvegarde contre les effets qui "
     "rendent aveuglé, charmé, assourdi, effrayé, paralysé, empoisonné ou étourdi ; vous ne pouvez pas tomber malade.",
     {"resistances": ["poison"], "notes": ["Avantage aux JS contre aveuglé, charmé, assourdi, effrayé, paralysé, "
                                           "empoisonné, étourdi"]}, None),
    ("fontaine_lune", "Fontaine de lune", "🌙", "Fontaine de lune", 4, "10 minutes", True,
     "Une lumière fraîche vous enveloppe (vive 6 m, faible 6 m de plus). Résistance aux dégâts radiants ; vos attaques de "
     "corps à corps infligent 2d6 dégâts radiants de plus. En réaction, après des dégâts reçus d'une créature à 18 m ou "
     "moins : JS de Constitution ou elle est aveuglée jusqu'à la fin de votre prochain tour.",
     {"resistances": ["radiants"], "degats": "+2d6 radiants"}, None),
    ("costume_inferieur", "Costume d'Outremonde (Plans inférieurs)", "👿", "Costume d'Outremonde de Tasha", 6, "1 minute",
     True, "Immunité aux dégâts de feu et de poison et à l'état empoisonné, vol 12 m, +2 à la CA ; vos attaques d'arme sont "
     "magiques, peuvent utiliser votre caractéristique d'incantation, et vous attaquez deux fois par action Attaquer.",
     {"ca": 2, "vol": 12, "immunites": ["feu", "poison"], "notes": ["Deux attaques par action Attaquer"]}, None),
    ("costume_superieur", "Costume d'Outremonde (Plans supérieurs)", "👼", "Costume d'Outremonde de Tasha", 6, "1 minute",
     True, "Immunité aux dégâts radiants et nécrotiques et à l'état charmé, vol 12 m, +2 à la CA ; vos attaques d'arme sont "
     "magiques, peuvent utiliser votre caractéristique d'incantation, et vous attaquez deux fois par action Attaquer.",
     {"ca": 2, "vol": 12, "immunites": ["radiants", "nécrotiques"], "notes": ["Deux attaques par action Attaquer"]}, None),
    ("festin_heros", "Festin des héros", "🍗", "Festin des héros", 6, "24 heures", False,
     "Vous ne pouvez être ni effrayé ni empoisonné, vous avez l'avantage aux jets de sauvegarde de Sagesse et la "
     "protection contre les dégâts de poison. Vos PV et votre maximum de PV augmentent de 2d10 (à lancer et à ajouter).",
     {"immunites": ["poison"], "notes": ["Avantage aux JS de Sagesse", "Ni effrayé ni empoisonné", "+2d10 PV maximums à ajouter"]},
     {"js": {"Sagesse": [ADV]}, "immunites": ["poison"]}),
    ("bagou", "Bagou", "🗣️", "Bagou", 8, "1 heure", False,
     "Quand vous faites un test de Charisme, un d20 inférieur à 15 compte comme 15. La magie qui détecte les mensonges "
     "vous croit toujours sincère.", {"notes": ["Tests de Charisme : d20 d'au moins 15"]}, None),
    ("marche_vent", "Marche sur le vent", "🌬️", "Marche sur le vent", 6, "8 heures", False,
     "Vous êtes un nuage : vitesse de vol 90 m et résistance aux dégâts des armes non magiques. Seules actions possibles : "
     "Se précipiter ou reprendre votre forme (1 minute).",
     {"vol": 90, "resistances": NON_MAGIC, "notes": ["Ni attaque ni sort"]}, None),
    ("forme_gazeuse_sort", "Forme gazeuse (sort)", "🌫", "Forme gazeuse", 3, "1 heure", True,
     "Vous êtes un nuage de brume : vol 3 m seulement, résistance aux dégâts des armes non magiques, avantage aux jets de "
     "sauvegarde de Force, Dextérité et Constitution. Ni parole, ni objets, ni attaque, ni sort.",
     {"vol": 3, "resistances": NON_MAGIC, "notes": ["Avantage aux JS de Force", "Avantage aux JS de Dextérité",
                                                  "Avantage aux JS de Constitution", "Ni attaque ni sort"]},
     {"js": _BODY, "resistances": NON_MAGIC}),
]
for _k, _label, _icon in (("acide", "acide", "🧪"), ("froid", "froid", "❄️"), ("feu", "feu", "🔥"),
                          ("foudre", "foudre", "⚡"), ("tonnerre", "tonnerre", "🔊")):
    SPELLS.append(("protection_energie_" + _k, "Protection contre l'énergie ({})".format(_label), _icon,
                   "Protection contre une énergie", 3, "1 heure", True,
                   "Résistance aux dégâts de type {}.".format(_label), {"resistances": [_label]}, None))
for _k, _nom, _res, _hit, _icon in (("bouclier_feu_chaud", "Bouclier de feu (chaud)", "froid", "feu", "🔥"),
                                    ("bouclier_feu_froid", "Bouclier de feu (froid)", "feu", "froid", "❄️")):
    SPELLS.append((_k, _nom, _icon, "Bouclier de feu", 4, "10 minutes", False,
                   "Des flammes vous entourent : résistance aux dégâts de {}. Une créature à 1,5 m qui vous touche au corps à "
                   "corps subit 2d8 dégâts de {}.".format(_res, _hit),
                   {"resistances": [_res], "notes": ["2d8 dégâts de {} à l'attaquant au corps à corps".format(_hit)]}, None))

REPLACED = {"protection_energie", "bouclier_feu"}         # anciens effets sans type : gardés pour les sauvegardes
GROUP = {"aura sacree", "aura de purete", "festin des heros"}   # portée personnelle, mais des alliés choisis
TARGETS = {"forteresse d'intellect": (1, 3, 3), "lueur d'espoir": (12, 0, 0), "aura sacree": (12, 0, 0),
           "aura de purete": (12, 0, 0), "festin des heros": (12, 0, 0), "marche sur le vent": (11, 0, 0)}
MELEE_ONLY = {"fontaine_lune", "maillet_occulte"}         # dés ajoutés au corps à corps seulement
IMMUNITIES = {"heroisme": ("effraye",), "festin_heros": ("effraye", "empoisonne"), "costume_inferieur": ("empoisonne",),
              "costume_superieur": ("charme",)}
