"""v61 — sorts de soutien qui dépensaient leur emplacement sans rien appliquer (Aura sacrée, Prémonition, Forteresse
d'intellect, Lueur d'espoir…) et choix d'un seul type de résistance (Protection contre une énergie, Bouclier de feu).
Données seules : `mechanics.py` les enregistre dans la bibliothèque d'effets."""
from __future__ import annotations

ADV = "avantage"
SKILLS = ("Acrobaties", "Arcanes", "Athlétisme", "Discrétion", "Dressage", "Escamotage", "Histoire", "Intimidation",
          "Investigation", "Médecine", "Nature", "Perception", "Perspicacité", "Persuasion", "Religion", "Représentation",
          "Survie", "Tromperie")


def skill_key(name: str) -> str:
    from .rules import norm
    return "talent_" + norm(name)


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
SPELLS += [
    ("faveur_fortune", "Faveur de la fortune", "🍀", "Faveur de la fortune", 2, "1 heure", False,
     "Une fois avant la fin du sort, après un jet d'attaque, un test ou un jet de sauvegarde : lancez un d20 de plus et "
     "gardez celui de votre choix (bouton de la fenêtre de dés). Aussi contre une attaque qui vous vise.",
     {"notes": ["Un d20 de plus, une fois"]}, None),
    ("double_illusoire", "Double illusoire", "👥", "Double illusoire", 5, "1 heure", True,
     "Vous êtes invisible et un double de vous apparaît à votre place. L'invisibilité prend fin si vous attaquez ou lancez "
     "un sort ; le double, lui, reste jusqu'à la fin du sort.",
     {"attaque": ADV, "notes": ["Invisible : attaques contre vous avec désavantage"]}, None),
    ("voir_invisible", "Voir l'invisible", "👁️", "Voir l'invisible", 2, "1 heure", False,
     "Vous voyez les créatures et les objets invisibles comme s'ils étaient visibles, et vous voyez dans le plan Éthéré : "
     "l'invisibilité ne gêne plus vos attaques et n'aide plus celles qui vous visent.",
     {"notes": ["Voit les créatures invisibles"]}, None),
]
for _s in SKILLS:
    SPELLS.append((skill_key(_s), "Compétence améliorée ({})".format(_s), "🎓", "Amélioration de compétences", 5, "1 heure",
                   True, "Votre bonus de maîtrise est doublé pour {} (compétence maîtrisée, sans expertise).".format(_s),
                   {"notes": ["Expertise : " + _s]}, None))
for _k, _label, _icon in (("acide", "acide", "🧪"), ("froid", "froid", "❄️"), ("feu", "feu", "🔥"),
                          ("foudre", "foudre", "⚡"), ("tonnerre", "tonnerre", "🔊")):
    SPELLS.append(("arme_elementaire_" + _k, "Arme élémentaire ({})".format(_label), _icon, "Arme élémentaire", 3, "1 heure",
                   True, "Une arme non magique gagne +1 au toucher et inflige 1d4 dégâts de {} de plus (+2 et 2d4 avec un "
                   "emplacement de niveau 5, +3 et 3d4 au niveau 7).".format(_label),
                   {"attaque": 1, "degats": "+1d4 " + _label}, None))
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

# ---- v78 : protections (résistances, immunités, abri) et effets personnels
_ALL = ["acide", "contondants", "feu", "force", "foudre", "froid", "nécrotiques", "perforants", "poison", "radiants", "tonnerre", "tranchants"]
_PRIMAL = ["acide", "feu", "foudre", "froid", "tonnerre"]
_FIZBAN = ["acide", "feu", "foudre", "froid", "poison"]
_ARMS = ["contondants", "perforants", "tranchants"]
SPELLS += [
    ("protection_armes", "Protection contre les armes", "🛡️", "Protection contre les armes", 0, "1 round", False,
     "Résistance aux dégâts contondants, perforants et tranchants des attaques d'armes jusqu'à la fin de votre prochain tour.",
     {"resistances": _ARMS}, {"resistances": _ARMS}),
    ("protection_armes_24", "Protection contre les armes (2024)", "🛡️", "Protection contre les armes", 0, "1 minute", True,
     "Chaque créature qui vous attaque soustrait 1d4 à son jet d'attaque.", {"notes": ["Attaques contre vous : −1d4"]}, None),
    ("esprit_impenetrable", "Esprit impénétrable", "🧠", "Esprit impénétrable", 8, "24 heures", False,
     "Immunité aux dégâts psychiques et à l'état charmé ; vos pensées et vos émotions ne peuvent être ni lues ni détectées.",
     {"immunites": ["psychiques"], "notes": ["Ne peut pas être charmé"]}, {"immunites": ["psychiques"]}),
    ("invulnerabilite_sort", "Invulnérabilité (sort)", "💎", "Invulnérabilité", 9, "10 minutes", True,
     "Vous êtes immunisé contre tous les dégâts.", {"immunites": ["tous les dégâts"]}, {"immunites": ["tous les dégâts"]}),
    ("protection_primordiale", "Protection primordiale", "🌈", "Protection primordiale", 6, "1 minute", True,
     "Résistance aux dégâts d'acide, de feu, de foudre, de froid et de tonnerre. En réaction, quand vous subissez l'un d'eux : "
     "immunité à ce type (ces dégâts compris) jusqu'à la fin de votre prochain tour, puis le sort prend fin.",
     {"resistances": _PRIMAL, "notes": ["Réaction : immunité à un de ces types"]}, {"resistances": _PRIMAL}),
    ("bouclier_platine", "Bouclier de platine de Fizban", "🔆", "Bouclier de platine de Fizban", 6, "1 minute", True,
     "Demi-abri (+2 à la CA et aux jets de sauvegarde de Dextérité) ; résistance aux dégâts d'acide, de feu, de foudre, de froid et "
     "de poison ; contre un effet à demi-dégâts sur un JS de Dextérité : aucun dégât si réussi, la moitié sinon.",
     {"ca": 2, "resistances": _FIZBAN, "notes": ["+2 aux JS de Dextérité"]},
     {"ca": 2, "js": {"Dextérité": [2]}, "resistances": _FIZBAN}),
    ("dissipation_mal", "Dissipation du mal et du bien", "✨", "Dissipation du mal et du bien", 5, "1 minute", True,
     "Les célestes, élémentaires, fées, fiélons et morts-vivants ont le désavantage aux jets d'attaque contre vous. Une action met fin "
     "au sort : libérer une créature charmée, effrayée ou possédée par eux, ou renvoyer l'un d'eux dans son plan (JS de Charisme).",
     {"notes": ["Attaques de ces créatures contre vous : désavantage"]}, None),
    ("don_alacrite", "Don d'alacrité", "⚡", "Don d'alacrité", 1, "8 heures", False,
     "Vous ajoutez 1d8 à vos jets d'initiative.", {"notes": ["+1d8 à l'initiative"]}, None),
    ("regeneration_sort", "Régénération", "💚", "Régénération", 7, "1 heure", False,
     "Vous récupérez 1 PV au début de chacun de vos tours ; un membre sectionné repousse en 2 minutes.",
     {"notes": ["+1 PV au début de chaque tour"]}, None),
    ("clignotement", "Clignotement", "💫", "Clignotement", 3, "1 minute", False,
     "À la fin de chacun de vos tours, un dé décide si vous disparaissez dans le plan Éthéré jusqu'au début de votre prochain tour "
     "(d20 : 11 ou plus ; 2024 : d6, 4 ou plus).", {"notes": ["Dé lancé à la fin de chaque tour"]}, None),
    ("armes_naturelles", "Armes naturelles", "🐾", "Modification d'apparence", 2, "1 heure", True,
     "Vos mains nues infligent 1d6 dégâts (2014 : +1 au toucher et aux dégâts, magiques ; 2024 : caractéristique d'incantation).",
     {"notes": ["Mains nues : 1d6"]}, None),
    ("adaptation_aquatique", "Adaptation aquatique", "🐟", "Modification d'apparence", 2, "1 heure", True,
     "Vous respirez sous l'eau et votre vitesse de nage est égale à votre vitesse au sol.",
     {"notes": ["Respire sous l'eau", "Nage à sa vitesse au sol"]}, None),
    ("mort_simulee", "Mort simulée", "⚰️", "Mort simulée", 3, "1 heure", False,
     "Vous paraissez mort : aveuglé, neutralisé, vitesse 0, résistance à tous les dégâts sauf psychiques. Une action pour vous "
     "toucher met fin au sort.", {"resistances": _ALL, "vitesse_mult": 0.0, "notes": ["Aveuglé et neutralisé"]},
     {"resistances": _ALL, "vitesse_mult": 0.0}),
]

# ---- v78 : sorts qui renforcent les attaques (dés ajoutés : damage_riders ; à cocher : AttackBoonsMixin.boon_on_hit)
_ATK = [
    ("arme_sacree_sort", "Arme sacrée (sort)", "🌞", "Arme sacrée", 5, "1 heure", True,
     "L'arme touchée est magique, éclaire (vive 9 m, faible 9 m de plus) et inflige 2d8 dégâts radiants de plus. Action bonus : "
     "vous pouvez dissiper le sort ; chaque créature choisie à 9 m fait un JS de Constitution (4d8 radiants et aveuglée 1 "
     "minute, moitié sans aveuglement sur une réussite).", {"degats": "+2d8 radiants"}, None),
    ("transformation_tenser", "Transformation de Tenser", "⚔️", "Transformation de Tenser", 6, "10 minutes", True,
     "50 PV temporaires, avantage aux attaques d'arme, 2d12 dégâts de force de plus par attaque d'arme qui touche, deux attaques "
     "par action Attaquer, maîtrise des armes, des armures et des JS de Force et de Constitution. Vous ne pouvez pas lancer de "
     "sorts. À la fin : JS de Constitution DD 15 ou un niveau d'épuisement.",
     {"attaque": ADV, "degats": "+2d12 force", "notes": ["Deux attaques par action Attaquer", "Ni sort ni incantation"]},
     {"attaque": [ADV]}),
    ("fleches_enflammees", "Flèches enflammées", "🏹", "Flèches enflammées", 3, "1 heure", True,
     "Les munitions de ce carquois infligent 1d6 dégâts de feu de plus. Le sort prend fin après 12 munitions tirées (2 de plus "
     "par niveau d'emplacement au-dessus du 3e).", {"degats": "+1d6 feu"}, None),
    ("gardien_bete", "Gardien de la nature (bête primordiale)", "🐻", "Gardien de la nature", 4, "1 minute", True,
     "Vitesse +3 m, vision dans le noir 36 m, avantage aux jets d'attaque basés sur la Force ; vos attaques de corps à corps "
     "infligent 1d6 dégâts de force de plus.",
     {"degats": "+1d6 force", "vitesse": 3, "notes": ["Avantage aux attaques de Force", "Vision dans le noir 36 m"]},
     {"vitesse_bonus": 3.0}),
    ("gardien_arbre", "Gardien de la nature (grand arbre)", "🌳", "Gardien de la nature", 4, "1 minute", True,
     "10 PV temporaires, avantage aux JS de Constitution et aux jets d'attaque basés sur la Dextérité ou la Sagesse. Le sol à "
     "4,50 m autour de vous est un terrain difficile pour vos ennemis.",
     {"notes": ["Avantage aux JS de Constitution", "Avantage aux attaques de Dextérité et de Sagesse",
                "Terrain difficile à 4,50 m pour les ennemis"]}, {"js": {"Constitution": [ADV]}}),
    ("frappe_zephyr", "Frappe du zéphyr", "🌪️", "Frappe du zéphyr", 1, "1 minute", True,
     "Vos déplacements ne provoquent pas d'attaque d'opportunité. Une seule fois, à votre tour : avantage à une attaque d'arme "
     "(case avant le d20), 1d8 dégâts de force de plus si elle touche, et vitesse +9 m jusqu'à la fin du tour.",
     {"notes": ["Pas d'attaque d'opportunité", "Une fois : avantage, +1d8 force, +9 m"]}, None),
    ("foulee_ashardalon", "Foulée d'Ashardalon", "🐲", "Foulée d'Ashardalon", 3, "1 minute", True,
     "Vitesse +6 m (1,50 m de plus par niveau d'emplacement au-dessus du 3e), vos déplacements ne provoquent pas d'attaque "
     "d'opportunité. Chaque créature dont vous passez à 1,50 m subit 1d6 dégâts de feu (1d6 de plus par niveau au-dessus du "
     "3e), une fois par tour.", {"vitesse": 6, "notes": ["Pas d'attaque d'opportunité", "1d6 feu à qui vous frôlez"]},
     {"vitesse_bonus": 6.0}),
    ("escapade_cinetique", "Escapade cinétique", "💃", "Escapade cinétique", 2, "1 minute", True,
     "Vitesse +3 m, vos déplacements ne provoquent pas d'attaque d'opportunité et vous traversez l'espace des autres créatures.",
     {"vitesse": 3, "notes": ["Pas d'attaque d'opportunité", "Traverse les créatures"]}, {"vitesse_bonus": 3.0}),
    ("lame_ombres", "Lame d'ombres", "🗡️", "Lame d'ombres", 2, "1 minute", True,
     "Une épée d'ombre dans votre main (tuile d'attaque) : finesse, légère, 2d8 dégâts psychiques, 3d8 avec un emplacement de "
     "niveau 3, 4d8 au niveau 5, 5d8 au niveau 7. Avantage si la cible est dans une lumière faible ou les ténèbres.",
     {"notes": ["Avantage contre une cible dans la pénombre ou les ténèbres"]}, None),
    ("elementaires_mineurs", "Élémentaires mineurs", "🌀", "Invocation d'élémentaires mineurs (2024)", 4, "10 minutes", True,
     "Toute attaque qui touche une créature à 4,50 m ou moins inflige 2d8 dégâts de plus (2d8 par niveau d'emplacement au-dessus "
     "du 4e) : acide, froid, feu ou foudre, au choix à chaque attaque. Le sol y est un terrain difficile pour vos ennemis.",
     {"notes": ["+2d8 à 4,50 m (à cocher)", "Terrain difficile à 4,50 m pour les ennemis"]}, None),
    ("coup_au_but", "Coup au but", "🎯", "Coup au but", 0, "1 round", True,
     "Avantage à votre premier jet d'attaque contre la cible, à votre prochain tour.",
     {"attaque": ADV, "notes": ["Première attaque du prochain tour"]}, {"attaque": [ADV]}),
    ("gourdin_magique", "Gourdin magique", "🌿", "Gourdin magique", 0, "1 minute", False,
     "Votre gourdin ou votre bâton est magique, utilise votre caractéristique d'incantation et son dé devient un d8 (2024 : "
     "d10 au niveau 5, d12 au niveau 11, 2d6 au niveau 17, dégâts de force).", {"notes": ["Gourdin et bâton seulement"]}, None),
    ("ombre_egarement", "Ombre d'égarement", "🌑", "Ombre d'égarement", 5, "1 minute", True,
     "Des ombres vous dissimulent ; résistance aux dégâts radiants. Une créature à 3 m ou moins qui vous touche avec une attaque "
     "subit 2d8 dégâts nécrotiques.", {"resistances": ["radiants"], "notes": ["Riposte 2d8 nécrotiques à 3 m"]},
     {"resistances": ["radiants"]}),
]
_ATK += [("voile_spirituel_" + _k, "Voile spirituel ({})".format(_label), "👻", "Voile spirituel", 3, "1 minute", True,
          "Vos attaques contre une créature à 3 m ou moins infligent 1d8 dégâts {} de plus (1d8 de plus tous les deux niveaux "
          "au-dessus du 3e) ; elle ne peut pas récupérer de PV jusqu'au début de votre prochain tour.".format(_label),
          {"notes": ["+1d8 {} à 3 m (à cocher)".format(_label)]}, None)
         for _k, _label in (("radiants", "radiants"), ("necrotiques", "nécrotiques"), ("froid", "de froid"))]
_ATK += [("absorption_" + _k, "Absorption des éléments ({})".format(_k), _icon, "Absorption des éléments", 1,
          "Jusqu'au début de votre prochain tour", False,
          "Résistance aux dégâts de {0} jusqu'au début de votre prochain tour ; à ce tour, votre première attaque de corps à corps "
          "qui touche inflige 1d6 dégâts de {0} de plus (1d6 par niveau d'emplacement).".format(_k),
          {"resistances": [_k], "notes": ["Prochain tour : +1d6 au corps à corps"]}, {"resistances": [_k]})
         for _k, _icon in (("acide", "🧪"), ("froid", "❄️"), ("feu", "🔥"), ("foudre", "⚡"), ("tonnerre", "🔊"))]
SPELLS += _ATK
EDITION = {"coup_au_but": False, "protection_armes": False, "protection_armes_24": True, "elementaires_mineurs": True}   # sort différent dans l'autre édition (True : 2024)
ON_ARM = ("arme_sacree_sort", "transformation_tenser")    # une arme, pas les mains nues
AMMO_ONLY = ("fleches_enflammees",)
NO_OPPORTUNITY = ("frappe_zephyr", "foulee_ashardalon", "escapade_cinetique")   # déplacements sans attaque d'opportunité
TEMP_HP = {"transformation_tenser": 50, "gardien_arbre": 10}

REPLACED = {"protection_energie", "bouclier_feu", "arme_elementaire"}   # anciens effets sans type : gardés pour les sauvegardes
GROUP = {"aura sacree", "aura de purete", "festin des heros"}   # portée personnelle, mais des alliés choisis
TARGETS = {"forteresse d'intellect": (1, 3, 3), "lueur d'espoir": (12, 0, 0), "aura sacree": (12, 0, 0),
           "aura de purete": (12, 0, 0), "festin des heros": (12, 0, 0), "marche sur le vent": (11, 0, 0),
           "faveur de la fortune": (1, 2, 2)}
MELEE_ONLY = {"fontaine_lune", "maillet_occulte", "gardien_bete", "entite_symbiotique"}         # dés ajoutés au corps à corps seulement
IMMUNITIES = {"heroisme": ("effraye",), "festin_heros": ("effraye", "empoisonne"), "costume_inferieur": ("empoisonne",),
              "costume_superieur": ("charme",),
              "esprit_impenetrable": ("charme",)}

# ---- v62 : effets dont la force dépend de l'emplacement dépensé (rangée dans etat_classe["sort_force"])
HP = {"aide": 5, "festin_heros": 0}                       # PV maximums (et actuels) ajoutés, valeur sans lancement
INVISIBLE = ("invisibilite_sort", "invisibilite_sup", "double_illusoire", "corps_vide", "linceul_ombre", "linceul_ombres_11")
FRAGILE = ("invisibilite_sort", "double_illusoire", "sanctuaire", "linceul_ombres_11")   # rompus en attaquant ou en lançant un sort


def is_weapon_buff(key: str) -> bool:
    return key == "arme_magique" or key.startswith("arme_elementaire")


def element(key: str) -> str:
    """Type de dégâts d'une Arme élémentaire (« » : type non choisi, ancienne sauvegarde)."""
    return key[len("arme_elementaire_"):] if key.startswith("arme_elementaire_") else ""


def power(key: str, level: int, new: bool = False, rng=None) -> int:
    """Force de l'effet pour un emplacement de niveau `level` (`new` : sort de 2024) ; 0 : l'effet n'en dépend pas."""
    level = int(level or 0)
    if key == "aide":
        return 5 * max(1, level - 1)
    if key == "arme_magique":
        return 3 if level >= 6 else 2 if level >= (3 if new else 4) else 1
    if key.startswith("arme_elementaire"):
        return 3 if level >= 7 else 2 if level >= 5 else 1
    if key == "fleches_enflammees":                       # munitions encore enflammées
        return 12 + 2 * max(0, level - 3)
    if key == "lame_ombres":
        return 5 if level >= 7 else 4 if level >= 5 else 3 if level >= 3 else 2
    if key == "elementaires_mineurs":
        return 2 * max(1, level - 3)
    if key.startswith("voile_spirituel"):
        return 1 + max(0, level - 3) // 2
    if key.startswith("absorption_") or key == "foulee_ashardalon":
        return max(1, level - (2 if key == "foulee_ashardalon" else 0))
    if key == "festin_heros":
        import random
        return sum((rng or random).randint(1, 10) for _ in range(2))
    return 0
