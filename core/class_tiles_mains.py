"""
Tuiles écrites à la main (v53) des capacités actives qui n'en avaient pas encore — format `class_tiles.T`.

Chaque tuile porte « capacite » : le nom exact de la capacité qu'elle réalise (plusieurs tuiles peuvent réaliser
la même capacité : variantes, réaction). NO_TILE liste les capacités sans tuile propre, avec la raison (incluses
dans une autre tuile ou appliquées automatiquement). Le générateur de secours (core/feature_tiles.py) ignore les
deux : un test vérifie qu'il ne produit plus rien.
FORMULES : dessin de chaque tuile (syntaxe de core/art_capacites).
"""
from __future__ import annotations

LONG, SHORT = "repos long", "repos court"


def _T(tid, nom, icone, classe, sc, niveau, kind, desc, capacite="", ed=0, **kw):
    from .class_tiles import T
    t = T(tid, nom, icone, classe, sc, niveau, kind, desc, **kw)
    t["capacite"] = capacite or nom
    if ed:
        t["ed"] = ed
    return t


def KI(n=1):
    return {"ressource": "ki", "n": n}


def SORC(n=1):
    return {"ressource": "sorcellerie", "n": n}


INSP = {"ressource": "inspiration", "n": 1}
CONDUIT = {"ressource": "conduit", "n": 1}
SLOT = {"emplacement": True}


def SLOT_MIN(n):
    return {"emplacement": True, "min": n}


def tiles() -> list[dict]:
    return (_artificier() + _barbare() + _barde() + _clerc() + _druide() + _ensorceleur() + _guerrier() + _magicien() + _moine() + _occultiste() + _paladin() + _rodeur() + _roublard() + _complements())


# états propres à ces tuiles : (clé, nom, icône, catégorie, source, durée, description, modificateurs)
# — enregistrés par core/effects.py, dessinés par EFFECT_FORMULES
EFFECTS = [
    ("destin_carreau", "Carreau (Tirage du destin)", "🃏", "Bonus", "Cartomancien", "1 minute",
     "+1 à votre CA, jusqu'au tirage suivant.", {"ca": 1}),
    ("destin_pique", "Pique (Tirage du destin)", "🃏", "Bonus", "Cartomancien", "1 minute",
     "Une fois par tour, vos Cartes tranchantes ou vos attaques de sort infligent 1d4 dégâts de plus (feu, froid ou foudre) : proposé au toucher.", {}),
    ("destin_trefle", "Trèfle (Tirage du destin)", "🃏", "Bonus", "Cartomancien", "1 minute",
     "+1d4 à vos jets de sauvegarde, jusqu'au tirage suivant.", {"js": "+1d4"}),
    ("clone_ombre", "Clone d'ombre", "👥", "Bonus", "Lame d'ombre", "1 minute (concentration)",
     "Votre ombre se tient à part : votre CA, 1 PV. Au contact d'une créature, elle permet l'Attaque sournoise ; quand une attaque vous "
     "touche, votre réaction échange vos places et le clone est détruit.", {}),
    ("fendoir_elementaire", "Arme imprégnée", "🪓", "Aptitude", "Voie du Géant", "Durée de la rage",
     "Votre arme inflige le type de dégâts choisi, avec des dés en plus, et peut être lancée (6 / 18 m) : elle revient aussitôt "
     "dans votre main.", {}),
    ("chair_adaptable", "Chair adaptable", "🧬", "Bonus", "Cercle de la Mutation", "1 heure",
     "Adaptation choisie : vision dans le noir 18 m, ou escalade et nage égales à votre vitesse et respiration "
     "aquatique, ou armes naturelles magiques (1d8 + Sagesse).", {}),
    ("forme_ombre", "Forme d'ombre", "🌑", "Bonus", "Magie des ombres", "1 minute",
     "Résistance à tous les dégâts sauf de force et radiants ; vous traversez créatures et objets (terrain "
     "difficile ; 5 dégâts de force si vous finissez votre tour dans un objet).",
     {"resistances": ["acide", "contondant", "feu", "foudre", "froid", "nécrotique", "perforant", "poison",
                      "psychique", "tonnerre", "tranchant"]}),
    ("fioriture_defensive", "Fioriture défensive", "🗡", "Bonus", "Collège des Épées",
     "Jusqu'au début de votre prochain tour", "Le dé d'inspiration lancé s'ajoute à votre CA.", {}),
    ("manteau_majeste", "Manteau de majesté", "👑", "Bonus", "Collège de la Séduction", "1 minute (concentration)",
     "Injonction sans emplacement par une action bonus à chacun de vos tours ; une créature que vous avez charmée rate d'office "
     "son JS.", {}),
    ("majeste_inebranlable", "Majesté inébranlable", "👑", "Bonus", "Collège de la Séduction", "1 minute",
     "La première fois qu'une créature veut vous attaquer à un tour : JS de Charisme, ou elle doit choisir une autre cible. "
     "Réussi : désavantage à ses JS contre vos sorts à votre prochain tour.", {}),
    ("transe_ordre", "Transe d'ordre", "⚙️", "Bonus", "Âme mécanique", "1 minute",
     "Les attaques contre vous ne peuvent pas avoir l'avantage ; un 9 ou moins au d20 de vos jets d'attaque, "
     "tests et JS compte comme un 10.", {}),
    ("bastion_loi", "Bastion de la loi", "🛡", "Bonus", "Âme mécanique", "Jusqu'au repos long",
     "Des d8 de protection : quand vous subissez des dégâts, lancez-en autant que vous voulez et retirez leur total.", {}),
    ("phase_pleine_lune", "Phase : pleine lune", "🌕", "Aptitude", "Sorcellerie lunaire", "Jusqu'au repos long",
     "Sorts de pleine lune ; au niveau 14 : lumière en action bonus, avantage en Investigation et Perception dans "
     "votre lumière vive.", {}),
    ("phase_nouvelle_lune", "Phase : nouvelle lune", "🌑", "Aptitude", "Sorcellerie lunaire", "Jusqu'au repos long",
     "Sorts de nouvelle lune ; au niveau 14 : avantage en Discrétion, désavantage aux attaques contre vous dans "
     "l'obscurité totale.", {}),
    ("phase_croissant", "Phase : croissant de lune", "🌙", "Aptitude", "Sorcellerie lunaire", "Jusqu'au repos long",
     "Sorts de croissant de lune ; au niveau 14 : résistance aux dégâts nécrotiques et radiants.", {}),
    ("avatar_sang", "Avatar de sang", "🩸", "Bonus", "Magicien du Sang", "1 minute",
     "Immunité contre effrayé et empoisonné, vol 9 m ; action bonus : drain de 4d8 nécrotiques (JS de Con.).",
     {"vol": 9, "etats": ["effraye", "empoisonne"]}),
    ("incarnation_element", "Incarnation de l'élément", "🔥", "Bonus", "Liaison élémentaire", "1 minute",
     "Immunité aux dégâts de votre élément, vol 9 m (stationnaire), résistance aux dégâts contondants, perforants "
     "et tranchants non magiques ; + Int à un jet de dégâts de votre élément par tour.", {"vol": 9}),
    ("troisieme_oeil", "Troisième œil", "👁️", "Bonus", "Divination", "Jusqu'au repos",
     "Avantage choisi : vision dans le noir, vision éthérée, lecture des langues ou vision de l'invisible.", {}),
    ("corps_vide", "Corps vide", "👻", "Bonus", "Moine niv. 18", "1 minute",
     "Invisible ; résistance à tous les dégâts sauf de force.",
     {"resistances": ["acide", "contondant", "feu", "foudre", "froid", "nécrotique", "perforant", "poison",
                      "psychique", "radiant", "tonnerre", "tranchant"]}),
    ("avatar_tempete", "Avatar de la tempête", "⛈️", "Bonus", "Voie de la Tempête", "1 minute (concentration)",
     "Vol égal à votre vitesse, immunité à la foudre, résistance au tonnerre ; au début de vos tours, 2d10 "
     "tonnerre et recul de 3 m autour de vous (JS de Con.).", {"vol": "marche", "resistances": ["tonnerre"],
                                                              "immunites": ["foudre"]}),
    ("aspect_ver", "Aspect du ver", "🐲", "Aura", "Voie du dragon ascendant", "1 minute",
     "Aura draconique de 3 m : présence terrifiante (action bonus, JS de Sag.) ou résistance à un type de dégâts "
     "pour vous et vos alliés dans l'aura.", {}),
    *[("aspect_ver_" + _k, "Aspect du ver : " + _k, "🐲", "Aura", "Voie du dragon ascendant", "1 minute",
       "Aura draconique de 3 m : vous et vos alliés dans l'aura résistez à ce type de dégâts.", {"resistances": [_k]})
      for _k in ("acide", "froid", "feu", "foudre", "poison")],
    ("ailes_deployees", "Ailes déployées", "🪽", "Bonus", "Voie du dragon ascendant", "Jusqu'à la fin du tour",
     "Ailes spectrales : vol égal à votre vitesse.", {"vol": "marche"}),
    ("tir_kensei", "Tir du kensei", "🏹", "Bonus", "Voie du Kensei", "Jusqu'à la fin du tour",
     "+1d4 dégâts avec une arme de kensei à distance.", {"degats": "+1d4"}),
    ("parade_agile", "Parade agile", "🛡", "Bonus", "Voie du Kensei", "Jusqu'au début de votre prochain tour", "+2 à la CA.", {"ca": 2}),
    ("technique_ivrogne", "Technique de l'ivrogne", "🍶", "Bonus", "Voie du Maître ivre", "Jusqu'à la fin du tour", "Vitesse +3 m.",
     {"vitesse_bonus": 3.0}),
    ("pas_fulgurant", "Pas fulgurant", "⚡", "Bonus", "Voie de la Tempête", "Jusqu'à la fin du tour", "Vitesse +3 m.", {"vitesse_bonus": 3.0}),
    ("forme_eclair", "Forme d'éclair", "⚡", "Bonus", "Voie de la Tempête", "Jusqu'à la fin du tour",
     "Vitesse +6 m, vous traversez les créatures hostiles sans attaque d'opportunité.", {"vitesse_bonus": 6.0}),
    ("linceul_ombres_11", "Linceul d'ombre", "🌑", "Bonus", "Voie de l'Ombre", "Jusqu'à une attaque ou un sort",
     "Invisible jusqu'à ce que vous attaquiez, lanciez un sort ou entriez dans une lumière vive (retirez alors cet état).", {}),
    ("bouclier_solaire", "Bouclier solaire", "🌞", "Aura", "Voie de l'Âme solaire", "Permanente",
     "Lumière vive sur 9 m, faible sur 9 m de plus ; réaction : 5 + Sagesse radiants à qui vous touche au corps à corps.", {}),
    ("lame_affutee", "Lame affûtée", "🗡️", "Bonus", "Voie du Kensei", "1 minute",
     "Bonus aux jets d'attaque et de dégâts de l'arme de kensei égal aux points de ki dépensés.", {}),
    ("linceul_ombre", "Linceul d'ombre", "🌑", "Bonus", "Credo de l'Ombre", "1 minute",
     "Invisible ; vous traversez les espaces occupés (terrain difficile) ; Déluge de coups sans point de "
     "concentration. Fin si vous terminez votre tour en lumière vive.", {}),
    ("marche_macabre", "Marche macabre", "👻", "Bonus", "Le Moissonneur", "Jusqu'à la fin du tour",
     "Semi-intangible : traversée des créatures et objets (terrain difficile), résistance aux dégâts contondants, "
     "perforants et tranchants, désavantage aux attaques d'opportunité contre vous.",
     {"resistances": ["contondant", "perforant", "tranchant"]}),
    ("avatar_mort", "Avatar de la Mort", "💀", "Aura", "Le Moissonneur", "1 minute",
     "Aura de 3 m : les hostiles ne récupèrent pas de PV ; 3d8 nécrotiques au début de leur tour (JS de Con.) ; "
     "vos dégâts nécrotiques ignorent la résistance.", {}),
    ("forme_effroi", "Forme d'effroi", "☠️", "Bonus", "Le Mort-vivant", "1 minute",
     "Immunité contre l'état effrayé ; une fois par tour, en touchant : JS de Sagesse ou la cible est effrayée.",
     {"etats": ["effraye"]}),
    ("projection_spirituelle", "Projection spirituelle", "👻", "Bonus", "Le Mort-vivant", "1 heure (concentration)",
     "Résistance aux dégâts contondants, perforants et tranchants ; vol égal à votre vitesse ; sorts d'invocation "
     "et de nécromancie sans composantes.", {"vol": "marche", "resistances": ["contondant", "perforant",
                                                                           "tranchant"]}),
    ("rempart_mortels", "Rempart des mortels", "🛡️", "Bonus", "Serment des Guetteurs", "1 minute",
     "Vision véritable 36 m ; avantage aux attaques contre aberrations, célestes, élémentaires, fées et fiélons ; "
     "en les blessant : JS de Charisme ou bannis.", {}),
    ("martyr_ecarlate", "Avatar du martyr écarlate", "🩸", "Bonus", "Serment du Sang", "1 minute",
     "Vos PV tombent à 1 au lieu de 0 ; une fois par tour, +2d6 nécrotiques en touchant et vous regagnez autant. "
     "Un niveau d'épuisement à la fin.", {}),
    ("brasier_eternel", "Avatar du brasier éternel", "🔥", "Bonus", "Serment des Cendres", "1 minute",
     "Vol 18 m, immunité au feu, lumière vive 9 m ; 5 feu + 5 radiants aux hostiles qui commencent leur tour à 3 m ; "
     "vos attaques d'arme ignorent la résistance au feu.", {"vol": 18, "immunites": ["feu"]}),
    # v90 : états de deux aptitudes qui n'en posaient pas
    ("nimbe_sacre", "Nimbe sacré", "😇", "Aura", "Serment de Dévotion", "1 minute",
     "Lumière vive 9 m ; 10 dégâts radiants aux ennemis qui y commencent leur tour ; avantage aux JS contre les sorts des "
     "fiélons et des morts-vivants.", {}),
    ("ange_vengeur", "Ange vengeur", "👼", "Aura", "Serment de Vengeance", "1 heure",
     "Vol 18 m ; aura de menace de 9 m : JS de Sagesse ou effrayé 1 minute, et l'avantage aux attaques contre ceux qui le sont.",
     {"vol": 18}),
    ("seigneur_effroi", "Seigneur de l'effroi", "🌑", "Aura", "Parjure", "1 minute",
     "Aura de ténèbres de 9 m : 4d10 psychiques aux ennemis effrayés qui y commencent leur tour ; désavantage aux "
     "attaques (vue) contre vous et vos alliés drapés d'ombre.", {}),
    ("champion_exalte", "Champion exalté", "👑", "Bonus", "Serment de la Couronne", "1 heure",
     "Résistance aux dégâts physiques non magiques ; avantage aux JS de Sagesse (vous et vos alliés à 9 m) et "
     "aux JS contre la mort de vos alliés à 9 m.", {"resistances": ["contondant", "perforant", "tranchant"]}),
    ("maree_fremissante", "Marée frémissante", "🐝", "Bonus", "Gardien des nuées", "1 minute",
     "L'essaim vous soulève : vol 3 m, surplace.", {"vol": 3}),
    ("predateur_ecarlate", "Forme du prédateur écarlate", "🩸", "Bonus", "Traqueur de sang", "1 minute",
     "Résistance aux dégâts contondants, perforants et tranchants ; avantage en Discrétion dans la pénombre ; une fois "
     "par tour, 3 m de déplacement pour vous téléporter près d'une créature saignante à 9 m.",
     {"resistances": ["contondant", "perforant", "tranchant"]}),
    ("rage_dieux", "Rage des dieux", "😇", "Bonus", "Voie du Zélote", "1 minute",
     "Forme de guerrier divin : vol égal à votre vitesse, résistance aux dégâts nécrotiques, psychiques et "
     "radiants ; réaction : une créature à 9 m tombant à 0 PV remonte à votre niveau de barbare en PV.",
     {"vol": "marche", "resistances": ["nécrotique", "psychique", "radiant"]}),
    ("defense_superieure", "Défense supérieure", "🛡️", "Bonus", "Moine niv. 18", "1 minute",
     "Résistance à tous les dégâts sauf de force.",
     {"resistances": ["acide", "contondant", "feu", "foudre", "froid", "nécrotique", "perforant", "poison",
                      "psychique", "radiant", "tonnerre", "tranchant"]}),
    ("camouflage_rodeur", "Camouflage", "🌿", "Bonus", "Rôdeur niv. 10", "Tant que vous restez immobile",
     "+10 aux tests de Dextérité (Discrétion) tant que vous restez immobile contre une surface.", {}),
    ("defense_attaques_multiples", "Défense contre les attaques multiples", "🛡️", "Bonus", "Chasseur",
     "Jusqu'à la fin du tour", "+4 CA contre les attaques suivantes de la créature qui vous a touché.", {"ca": 4}),
    ("entite_symbiotique", "Entité symbiotique", "🍄", "Aptitude", "Cercle des Spores", "10 minutes",
     "Dés du Halo de spores doublés et +1d6 dégâts nécrotiques à vos attaques d'arme au corps à corps. Prend fin quand vous n'avez "
     "plus de PV temporaires, ou en utilisant à nouveau Forme sauvage.", {"degats": "+1d6 nécrotiques"}),
    ("phenomene_croissant", "Phénomène lunaire", "🌙", "Bonus", "Sorcellerie lunaire", "Jusqu'au début de votre prochain tour",
     "Résistance à tous les dégâts.", {}),
    ("ange_vengeur", "Ange vengeur", "😇", "Bonus", "Serment de Vengeance", "1 heure",
     "Des ailes vous portent : vitesse de vol de 18 m. Aura de menace autour de vous.", {"vol": 18}),
    ("emissaire_paix", "Émissaire de paix", "🕊️", "Bonus", "Serment de Rédemption", "10 minutes",
     "+5 aux tests de Charisme (Persuasion).", {}),
    ("paix_rompue", "Paix rompue", "🕊️", "Malus", "Serment de Rédemption", "Jusqu'au prochain repos long",
     "Émissaire de la rédemption est suspendu : plus de résistance ni de dégâts renvoyés.", {}),
    ("athlete_exception", "Athlète d'exception", "🏋️", "Bonus", "Serment de la Gloire", "10 minutes",
     "Avantage aux tests de Force (Athlétisme) et de Dextérité (Acrobaties) ; sauts plus longs et plus hauts de 3 m.", {}),
    ("volonte_guetteur", "Volonté du guetteur", "👁️", "Bonus", "Serment des Guetteurs", "1 minute",
     "Avantage aux jets de sauvegarde d'Intelligence, de Sagesse et de Charisme.", {}),
    ("flamme_purificatrice_feu", "Flamme purificatrice (feu)", "🔥", "Bonus", "Serment des Cendres", "1 minute",
     "Votre arme est magique et inflige des dégâts de feu ; une fois par tour, votre modificateur de Charisme en dégâts de feu en plus.", {}),
    ("flamme_purificatrice_radiants", "Flamme purificatrice (radiants)", "🔥", "Bonus", "Serment des Cendres", "1 minute",
     "Votre arme est magique et inflige des dégâts radiants ; une fois par tour, votre modificateur de Charisme en dégâts de feu en plus.",
     {}),
    ("chair_adaptable_vision", "Chair adaptable : vision", "🧬", "Bonus", "Cercle de la Mutation", "1 heure",
     "Vision dans le noir à 18 m.", {}),
    ("chair_adaptable_nage", "Chair adaptable : nage", "🧬", "Bonus", "Cercle de la Mutation", "1 heure",
     "Escalade et nage égales à votre vitesse ; vous respirez sous l'eau.", {"nage": "marche", "escalade": "marche"}),
    ("pierre_vision", "Pierre du transmutateur : vision", "💎", "Bonus", "Transmutation", "Permanente",
     "Vision dans le noir à 18 m.", {}),
    ("pierre_vitesse", "Pierre du transmutateur : vitesse", "💎", "Bonus", "Transmutation", "Permanente",
     "Vitesse +3 m si vous n'êtes pas encombré.", {"vitesse_bonus": 3.0}),
    ("pierre_constitution", "Pierre du transmutateur : Constitution", "💎", "Bonus", "Transmutation", "Permanente",
     "Maîtrise des jets de sauvegarde de Constitution.", {}),
    ("pierre_acide", "Pierre du transmutateur : acide", "💎", "Bonus", "Transmutation", "Permanente",
     "Résistance à l'acide.", {"resistances": ["acide"]}),
    ("pierre_feu", "Pierre du transmutateur : feu", "💎", "Bonus", "Transmutation", "Permanente",
     "Résistance au feu.", {"resistances": ["feu"]}),
    ("pierre_foudre", "Pierre du transmutateur : foudre", "💎", "Bonus", "Transmutation", "Permanente",
     "Résistance à la foudre.", {"resistances": ["foudre"]}),
    ("pierre_froid", "Pierre du transmutateur : froid", "💎", "Bonus", "Transmutation", "Permanente",
     "Résistance au froid.", {"resistances": ["froid"]}),
    ("pierre_tonnerre", "Pierre du transmutateur : tonnerre", "💎", "Bonus", "Transmutation", "Permanente",
     "Résistance au tonnerre.", {"resistances": ["tonnerre"]}),
    ("esprit_manifeste", "Esprit manifesté", "📜", "Aptitude", "Ordre des scribes", "Jusqu'à utilisation",
     "L'esprit de votre grimoire flotte à 90 m ou moins de vous : vous voyez et entendez par lui.", {}),
    ("sort_depuis_esprit", "Sort depuis l'esprit", "📜", "Aptitude", "Ordre des scribes", "Jusqu'à utilisation",
     "Votre prochain sort de magicien part de la place de votre esprit manifesté.", {}),
    ("deviation_arcanique", "Déviation arcanique", "🛡", "Malus", "Magie de guerre", "Jusqu'à la fin de votre prochain tour",
     "Vous ne pouvez lancer que des sorts mineurs.", {}),
    ("rune_gravee", "Rune gravée", "ᚱ", "Bonus", "Gravure runique", "Jusqu'au repos long",
     "À consommer une fois : +2 à la CA contre une attaque ou moitié d'un coup élémentaire (proposés au moment du coup), ou "
     "l'avantage à un test de caractéristique : cochez l'avantage puis retirez cet état.", {}),
    ("oeil_noir", "Troisième œil : vision dans le noir", "👁️", "Bonus", "Divination", "Jusqu'au repos",
     "Vision dans le noir à 18 m (36 m avec les règles 2024).", {}),
    ("oeil_invisible", "Troisième œil : voir l'invisible", "👁️", "Bonus", "Divination", "Jusqu'au repos",
     "Vous voyez les créatures et les objets invisibles à 3 m (règles 2024 : comme le sort Voir l'invisible).", {}),
    ("oeil_ethere", "Troisième œil : vision éthérée", "👁️", "Bonus", "Divination", "Jusqu'au repos",
     "Vous voyez le plan éthéré à 18 m.", {}),
    ("lumiere_pleine_lune", "Lumière de pleine lune", "🌕", "Bonus", "Sorcellerie lunaire", "Jusqu'au repos long",
     "Lumière vive sur 3 m, faible sur 3 m de plus ; avantage en Investigation et Perception dans la lumière vive.", {}),
    ("couronne_lumiere", "Couronne de lumière", "👑", "Aura", "Domaine de la Lumière", "1 minute",
     "Lumière vive sur 18 m (+9 m faible) : vos ennemis dans la lumière vive ont un désavantage aux JS contre les "
     "sorts de feu ou radiants.", {}),
]


# ====================================================================================================== ARTIFICIER
def _artificier():
    A = "Artificier"
    return [
        _T("stockage_sort", "Objet de stockage de sort", "🪄", A, "", 11, "Action",
           "La créature qui tient l'objet produit l'effet du sort stocké (niveau 1 ou 2, temps d'incantation d'une "
           "action) avec votre DD et votre bonus d'attaque, sans emplacement ni composante. Utilisations : 2 × mod. "
           "d'Intelligence ; le premier sort choisi reste dans l'objet jusqu'à la fin d'un repos long.", uses="MOD2:Intelligence"),
        _T("restauration_alchimiste", "Restauration partielle (alchimie)", "⚗️", A, "alchimiste", 9, "Action",
           "Ingrédients revigorants : lancez Restauration partielle sans emplacement ni préparation, outils "
           "d'alchimiste comme focaliseur. (Vos élixirs donnent aussi 2d6 + Int PV temporaires : appliqué en les "
           "buvant.)", capacite="Ingrédients revigorants", uses="MOD:Intelligence"),
        _T("restauration_chimique", "Restauration supérieure (alchimie)", "⚗️", A, "alchimiste", 15, "Action",
           "Maîtrise chimique : lancez Restauration supérieure sans emplacement, sans préparation ni composante matérielle, outils "
           "d'alchimiste comme focaliseur.", capacite="Maîtrise chimique", uses=1),
        _T("guerison_chimique", "Guérison (alchimie)", "⚗️", A, "alchimiste", 15, "Action",
           "Maîtrise chimique : lancez Guérison sans emplacement, sans préparation ni composante matérielle, outils d'alchimiste comme "
           "focaliseur.", capacite="Maîtrise chimique", uses=1),
        _T("position_fortifiee", "Position fortifiée", "🏰", A, "artilleur", 15, "Spécial",
           "À 3 m ou moins d'un de vos canons occultes : vous et vos alliés avez un abri partiel (+2 CA et aux JS de "
           "Dextérité). Deux canons à la fois, créés par la même action, activés par la même action bonus.",
           effet="abri_partiel", bascule=True),
        _T("drone_ordre", "Ordre au drone", "🛸", A, "automaturge", 3, "Action bonus",
           "Votre drone (CA 14, PV 2 × niveau d'artificier, vol 9 m) se déplace et prend l'action Aider, Chercher, "
           "Se cacher ou Utiliser un objet. Sans ordre, il Esquive. Il peut délivrer vos sorts de contact à 30 m.",
           capacite="Concepteur de drones"),
        _T("drone_sens", "Sens du drone", "👁️", A, "automaturge", 3, "Action bonus",
           "Jusqu'au début de votre prochain tour, vous percevez par les sens de votre drone (30 m ou moins).",
           capacite="Concepteur de drones"),
        _T("protocole_stabilisation", "Protocole : stabilisation", "🩹", A, "automaturge", 3, "Action bonus",
           "Le drone touche une créature à 0 PV à 1,50 m : elle est stable et récupère 1 PV.",
           capacite="Protocoles de soutien", uses="BM"),
        _T("protocole_diversion", "Protocole : diversion", "🌀", A, "automaturge", 3, "Action bonus",
           "Une créature à 1,50 m du drone : JS de Sagesse ou désavantage à sa première attaque avant le début de "
           "votre prochain tour.", capacite="Protocoles de soutien", js="INT", js_carac="Sagesse"),
        _T("surcharge_flash", "Surcharge : flash", "💥", A, "automaturge", 5, "Action",
           "Drone à 30 m : chaque créature choisie à 3 m de lui fait un JS de Constitution ou est aveuglée jusqu'à "
           "la fin de votre prochain tour. Le drone ne peut plus se déplacer jusqu'à la fin de votre prochain tour.",
           capacite="Surcharges de sous-système", uses="BM", js="INT", js_carac="Constitution"),
        _T("surcharge_decharge", "Surcharge : décharge", "⚡", A, "automaturge", 5, "Action",
           "Drone à 30 m : chaque créature choisie à 3 m de lui fait un JS de Constitution — dégâts de foudre et "
           "pas de réaction jusqu'au début de son prochain tour (moitié en cas de réussite).",
           capacite="Surcharges de sous-système", partage="surcharge_flash", degats={5: "2d8", 11: "3d8"},
           type_degats="foudre", js="INT", js_carac="Constitution"),
        _T("singularite_mecanique", "Singularité mécanique", "🌌", A, "automaturge", 15, "Action",
           "Champ d'absorption de 3 m autour d'un drone, 1 minute (concentration) : les créatures choisies ont "
           "l'avantage aux JS contre les sorts et la résistance aux dégâts des sorts. Une fois : Contresort niveau 3 "
           "par le drone sans emplacement. (Ensuite : emplacement de niveau 4 ou plus.)", uses=1, ou_cout=SLOT_MIN(4),
           concentration=True),
        _T("reseau_maille", "Réseau maillé", "🔀", A, "automaturge", 9, "Réaction",
           "Une attaque ou un JS vous vise : vous échangez votre place avec un de vos drones à 30 m avant la résolution, et l'effet "
           "s'applique à l'emplacement d'arrivée.", uses="MOD:Intelligence"),
        _T("tirage_destin", "Tirage du destin", "🃏", A, "cartomancien", 3, "Action bonus",
           "1d4, 1 minute : 1 Carreau +1 CA — 2 Cœur 1d6 + Int PV temporaires (vous ou une créature à 9 m) — "
           "3 Pique +1d4 dégâts (feu, froid ou foudre) une fois par tour — 4 Trèfle +1d4 aux JS.",
           uses="BM", degats="1d4"),
        _T("carte_piegee", "Carte piégée (Quinte de sorts)", "🎴", A, "cartomancien", 5, "Action",
           "Imprégnez une carte d'un sort d'artificier (niveau 1+, une action) et posez-la ou lancez-la à 9 m : "
           "piège 1 heure, déclenché par une créature à 1,50 m ou par votre action bonus. Une carte à la fois. "
           "(Action Attaquer : une des deux attaques peut être un sort mineur d'artificier.)",
           capacite="Quinte de sorts", cout=SLOT),
        _T("main_as", "Main d'as : libérer une carte", "🂡", A, "cartomancien", 9, "Action bonus",
           "Lancez le sort stocké dans une carte (niveau 1 à 3, emplacement déjà dépensé au repos long), avec votre "
           "DD et votre bonus d'attaque.", capacite="Main d'as", uses={9: 2, 15: 3}),
        _T("quinte_flush", "Quinte flush royale", "👑", A, "cartomancien", 15, "Réaction",
           "Vous ou une créature à 18 m ratez un JS : il devient une réussite ; ou vous touchez avec une attaque : le coup devient critique. "
           "(Ensuite : emplacement de niveau 5.)", capacite="Quinte flush royale", uses=1, ou_cout=SLOT_MIN(5)),
        _T("retrogradation", "Rétrogradation", "⏪", A, "horloger", 3, "Réaction",
           "Une créature à 9 m touche avec un jet d'attaque : elle relance le d20 et garde le nouveau résultat ; ou une créature "
           "consentante à 9 m finit son déplacement : elle revient à son point de départ, sans attaque d'opportunité.",
           capacite="Cadran d'arcanes & Rétrogradation", uses="BM"),
        _T("rouages_efficacite", "Rouages d'efficacité", "⚙️", A, "horloger", 3, "Action bonus",
           "Une créature consentante à 9 m : +3 m de vitesse et +1 CA pendant 1 minute (une seule à la fois).",
           uses="BM"),
        _T("surcharge_temporelle", "Surcharge temporelle", "⏱️", A, "horloger", 5, "Action bonus",
           "Une créature consentante à 9 m peut, avant la fin de votre prochain tour, utiliser sa réaction pour une "
           "attaque d'arme : +1d6 dégâts de force par niveau d'emplacement au-delà du 1er.", cout=SLOT),
        _T("champ_stase", "Champ de stase", "⏸️", A, "horloger", 9, "Action",
           "Une créature à 18 m : JS de Constitution ou entravée et sans réaction jusqu'à la fin de votre prochain "
           "tour.", uses="MOD:Intelligence", js="INT", js_carac="Constitution"),
        _T("champ_stase_reaction", "Champ de stase : projectile figé", "🛑", A, "horloger", 9, "Réaction",
           "Une attaque à distance vise une créature à 9 m de vous : le projectile est figé, +5 CA contre cette "
           "attaque.", capacite="Champ de stase", partage="champ_stase"),
        _T("grande_horloge", "Grande Horloge", "🕰️", A, "horloger", 15, "Action",
           "Sphère de 9 m centrée sur vous, 1 minute (concentration) : un ennemi qui y entre ou y commence son tour "
           "fait un JS de Sagesse ou subit Lenteur jusqu'au début de son prochain tour ; vos alliés ont la vitesse "
           "doublée, +2 CA et l'avantage aux JS de Dextérité. (Ensuite : emplacement de niveau 5.)", uses=1, ou_cout=SLOT_MIN(5),
           concentration=True, js="INT", js_carac="Sagesse"),
    ]


# ========================================================================================================= BARBARE
def _barbare():
    B = "Barbare"
    return [
        _T("totem_aigle_foncer", "Foncer (totem de l'aigle)", "🦅", B, "aigle", 3, "Action bonus",
           "En rage sans armure lourde : action Foncer par une action bonus (et désavantage aux attaques "
           "d'opportunité contre vous).", capacite="Totem spirituel (Aigle)", effet="foncer", requiert="rage"),
        _T("harmonisation_loup", "Croc du loup : renverser", "🐺", B, "loup", 14, "Action bonus",
           "En rage, après avoir touché une créature de taille G ou inférieure au corps à corps : elle est jetée à "
           "terre.", capacite="Harmonisation totémique (Loup)", requiert="rage"),
        _T("fureur_contagieuse", "Fureur contagieuse", "🤯", B, "voie de la bete", 10, "Spécial",
           "En rage, quand vous touchez avec vos armes naturelles : JS de Sagesse. En cas d'échec, elle attaque une "
           "autre créature de votre choix avec sa réaction, ou subit 2d12 dégâts psychiques.", uses="BM",
           degats="2d12", type_degats="psychique", js="CON", js_carac="Sagesse", requiert="rage"),
        _T("hallali", "Hallali", "📯", B, "voie de la bete", 14, "Spécial",
           "En entrant en rage : jusqu'à mod. de Constitution créatures consentantes à 9 m. Vous gagnez 5 PV "
           "temporaires par créature ; pendant la rage, chacune inflige 1d6 dégâts supplémentaires une fois par tour "
           "quand elle touche.", uses="BM", pv_temp_des="5", degats="1d6", requiert="rage"),
        _T("magie_galvanisante_bonus", "Magie galvanisante : bonus", "✨", B, "magie sauvage", 6, "Action",
           "Une créature touchée (vous compris), 10 minutes : elle peut ajouter 1d3 à un jet d'attaque ou un test "
           "de caractéristique.", capacite="Magie galvanisante", uses="BM"),
        _T("magie_galvanisante_emplacement", "Magie galvanisante : emplacement", "🔮", B, "magie sauvage", 6,
           "Action", "Une créature touchée récupère un emplacement de sort dépensé de niveau ≤ 1d3.",
           capacite="Magie galvanisante", partage="magie_galvanisante_bonus", degats="1d3"),
        _T("onde_choc_meteore", "Impact gravitationnel", "💫", B, "meteore", 3, "Spécial",
           "En rage, en atterrissant après un saut ou une chute de 3 m ou plus (une fois par tour) : chaque créature "
           "choisie à 1,50 m fait un JS de Force ; dégâts de force et à terre en cas d'échec.",
           capacite="Impact gravitationnel", degats="1d6+{MOD_FOR}", type_degats="force", js="CON",
           js_carac="Force", requiert="rage", par_tour=True),
        _T("projection_meteoritique", "Projection météoritique", "☄️", B, "meteore", 6, "Action bonus",
           "En rage : projetez une créature agrippée (M ou moins) ou un objet lourd à 9 m. Chaque créature à 1,50 m "
           "de l'impact fait un JS de Dextérité (moitié en cas de réussite) ; la créature projetée subit les mêmes "
           "dégâts et tombe à terre.", uses="BM", degats="2d6", type_degats="contondant", js="CON",
           js_carac="Dextérité", requiert="rage"),
        _T("puits_gravite", "Puits de gravité", "🌀", B, "meteore", 10, "Action bonus",
           "En rage : une créature à 9 m fait un JS de Force ; en cas d'échec, attirée de 4,50 m vers vous et "
           "incapable de s'éloigner à plus de 4,50 m jusqu'au début de votre prochain tour.", uses="BM", js="CON",
           js_carac="Force", requiert="rage"),
        _T("cataclysme_celeste", "Cataclysme céleste", "🌠", B, "meteore", 14, "Action",
           "En rage : bond de 9 m de haut, retombée à 9 m (sans attaque d'opportunité ni dégâts de chute). Chaque "
           "créature à 3 m fait un JS de Constitution : dégâts de force et étourdie jusqu'à la fin de votre "
           "prochain tour en cas d'échec.", uses=1, degats="4d8", type_degats="force", js="CON",
           js_carac="Constitution", requiert="rage"),
        _T("riposte_givre", "Riposte de givre", "🧊", B, "colosse des glaces", 3, "Spécial",
           "Tant que vous avez les PV temporaires de l'Armure de givre éternel (appliqués en entrant en rage) : une "
           "créature qui vous touche au corps à corps à 1,50 m subit 1d4 dégâts de froid (une fois par tour).",
           capacite="Armure de givre éternel", degats="1d4", type_degats="froid", par_tour=True, requiert="rage"),
        _T("avalanche_percutante", "Avalanche percutante", "🏔️", B, "colosse des glaces", 10, "Spécial",
           "Avec Attaque téméraire : chargez en ligne droite jusqu'à votre vitesse sans attaque d'opportunité. Chaque "
           "créature G ou moins sur la trajectoire fait un JS de Force ou est repoussée de 1,50 m et jetée à terre.",
           uses="BM", js="FOR", js_carac="Force"),
        _T("jugement_blizzard", "Jugement du blizzard", "🌨️", B, "colosse des glaces", 14, "Spécial",
           "En entrant en rage : blizzard de 3 m qui vous suit, 1 minute (zone légèrement obscurcie, terrain "
           "difficile et désavantage aux attaques à distance pour vos ennemis). Une créature choisie qui y commence "
           "son tour subit 2d6 dégâts de froid (JS de Constitution pour moitié).", uses=1, degats="2d6",
           type_degats="froid", js="CON", js_carac="Constitution", requiert="rage"),
        _T("fendoir_elementaire", "Fendoir élémentaire", "🪓", B, "voie du geant", 6, "Spécial",
           "En entrant en rage : une arme tenue inflige acide, froid, feu, tonnerre ou foudre et +1d6 dégâts de ce "
           "type (2d6 au niveau 14) ; elle gagne la propriété lancer (6/18 m) et revient dans votre main.",
           degats={6: "1d6", 14: "2d6"},
           requiert="rage", par_tour=False),
        _T("impulsion_puissante", "Impulsion puissante", "🫸", B, "voie du geant", 10, "Action bonus",
           "En rage : déplacez une créature de taille M ou inférieure à votre portée vers un espace libre à 9 m "
           "(non consentante : JS de Force).", js="FOR", js_carac="Force", requiert="rage"),
        _T("pointes_armure", "Pointes de l'armure", "🦔", B, "fou de guerre", 3, "Action bonus",
           "En rage, avec une armure à pointes : attaque au corps à corps avec les pointes (Force), 1d4 perforants. "
           "Empoignade réussie avec l'action Attaquer : 3 dégâts perforants.",
           capacite="Armure de rageur de bataille", naturelle=("1d4", "perforant"), requiert="rage"),
        _T("charge_rageur", "Charge du rageur de bataille", "🏃", B, "fou de guerre", 10, "Action bonus",
           "En rage : action Foncer par une action bonus.", effet="foncer", requiert="rage"),
        _T("guerrier_dieux", "Guerrier des dieux", "🙏", B, "zelote", 3, "Action bonus",
           "Réserve de d12 de soins (4, puis 5 au niveau 6, 6 au niveau 12, 7 au niveau 17) : dépensez-en, lancez-"
           "les et récupérez autant de PV (un dé par clic).", ed=2024, uses={3: 4, 6: 5, 12: 6, 17: 7},
           degats="1d12", soin=True),
    ]


NO_TILE = {
    "Bond instinctif": "inclus dans Rage (message à l'entrée en rage)",
    "Bond instinctif (option Tasha)": "inclus dans Rage (message à l'entrée en rage)",
    "Onde de choc": "même capacité qu'Impact gravitationnel",
}

EFFECT_FORMULES = {
    "clone_ombre": "lune+foule", "destin_carreau": "parchemin+bouclier", "destin_pique": "parchemin+epee", "destin_trefle": "parchemin+feuille",
    "fendoir_elementaire": "hache d'armes+flamme",
    "objet_tempete": "nuage+eclair", "objet_ardent": "bouclier+flamme", "objet_vipere": "baguette+goutte",
    "objet_scintillant": "cape+etoile", "objet_bottes_rapidite": "botte+eclair", "objet_vol": "aile+etoile", "objet_ailes": "aile+cape",
    "objet_nuage": "nuage+aile", "objet_invulnerable": "armure+bouclier",
    "objet_bouclier_anime": "bouclier+aile", "objet_poings": "griffes+etoile",
    "defense_attaques_multiples": "bouclier+fleches",
    "rage_dieux": "ange+flamme", "defense_superieure": "bouclier+etoile", "camouflage_rodeur": "feuille+cape",
    "maree_fremissante": "insecte+aile", "predateur_ecarlate": "goutte+fantome",
    "rempart_mortels": "bouclier+oeil", "martyr_ecarlate": "goutte+couronne", "brasier_eternel": "flamme+ange",
    "nimbe_sacre": "ange+soleil", "ange_vengeur": "ange+aile",
    "seigneur_effroi": "lune+crane", "champion_exalte": "couronne+bouclier",
    "marche_macabre": "fantome+botte", "avatar_mort": "crane+ondes", "forme_effroi": "crane+masque",
    "projection_spirituelle": "fantome+aile",
    "corps_vide": "fantome+etoile", "avatar_tempete": "nuage+eclair", "aspect_ver": "dragon+bouclier",
    "yeux_nuit": "lune+oeil", "lien_enhardissant": "coeur+chaine", "savoir_ages": "livre+sablier",
    "lame_affutee": "epee+eclat", "linceul_ombre": "fantome+lune",
    **{"aspect_ver_" + _k: "dragon+" + _d for _k, _d in (("acide", "goutte"), ("froid", "flocon"), ("feu", "flamme"), ("foudre", "eclair"),
                                                        ("poison", "fiole"))},
    "ailes_deployees": "dragon+aile", "tir_kensei": "arc+eclat", "parade_agile": "epee+bouclier", "technique_ivrogne": "fiole+botte",
    "pas_fulgurant": "botte+eclair", "forme_eclair": "eclair+botte", "linceul_ombres_11": "cape+lune", "bouclier_solaire": "soleil+bouclier",
    "pierre_vision": "pierres+oeil", "pierre_vitesse": "pierres+botte", "pierre_constitution": "pierres+coeur",
    "pierre_acide": "pierres+goutte", "pierre_feu": "pierres+flamme", "pierre_foudre": "pierres+eclair", "pierre_froid": "pierres+flocon",
    "pierre_tonnerre": "pierres+ondes", "esprit_manifeste": "livre+fantome", "sort_depuis_esprit": "livre+fleche",
    "deviation_arcanique": "bouclier+eclat", "rune_gravee": "rune+bouclier",
    "avatar_sang": "goutte+aile", "incarnation_element": "flamme+aile", "troisieme_oeil": "oeil+etoile",
    "chair_adaptable": "silhouette+griffes", "forme_ombre": "fantome+lune", "fioriture_defensive": "rapiere+bouclier",
    "manteau_majeste": "cape+couronne", "majeste_inebranlable": "couronne+bouclier",
    "transe_ordre": "cerveau+cycle", "bastion_loi": "bouclier+outil",
    "paix_rompue": "bouclier+epee", "phase_pleine_lune": "cercle:lune", "phase_nouvelle_lune": "lune+oeil_clos", "phase_croissant": "lune+etoile",
    "chair_adaptable_vision": "silhouette+oeil", "chair_adaptable_nage": "silhouette+goutte", "oeil_noir": "oeil+lune",
    "oeil_invisible": "oeil+fantome", "oeil_ethere": "oeil+portail", "lumiere_pleine_lune": "lune+soleil",
    "couronne_lumiere": "couronne+soleil", "entite_symbiotique": "crane+feuille", "phenomene_croissant": "lune+bouclier",
    "ange_vengeur": "aile+epee", "emissaire_paix": "coeur+soleil", "athlete_exception": "poing+etoile",
    "volonte_guetteur": "oeil+bouclier", "flamme_purificatrice_feu": "epee+flamme", "flamme_purificatrice_radiants": "epee+soleil",
}

FORMULES = {
    "objet de stockage de sort": "baguette+etoile", "restauration partielle (alchimie)": "fiole+soin",
    "position fortifiee": "mousquet+bouclier", "ordre au drone": "outil+bulle", "sens du drone": "outil+oeil",
    "protocole : stabilisation": "outil+soin", "protocole : diversion": "outil+spirale",
    "surcharge : flash": "outil+explosion", "surcharge : decharge": "outil+eclair",
    "singularite mecanique": "outil+portail", "tirage du destin": "parchemin+etoile",
    "carte piegee (quinte de sorts)": "parchemin+explosion", "main d'as : liberer une carte": "parchemin^eclat",
    "rouages d'efficacite": "outil+botte", "surcharge temporelle": "sablier+epee", "champ de stase": "sablier+chaine",
    "champ de stase : projectile fige": "fleche+sablier", "grande horloge": "cercle:sablier",
    "foncer (totem de l'aigle)": "oiseau+botte", "croc du loup : renverser": "bete+fleche",
    "fureur contagieuse": "cerveau+flamme", "hallali": "foule+note", "magie galvanisante : bonus": "main+etoile",
    "magie galvanisante : emplacement": "main+gemme", "impact gravitationnel": "meteores+ondes",
    "projection meteoritique": "meteores+main", "puits de gravite": "spirale+chaine",
    "cataclysme celeste": "meteores+explosion", "riposte de givre": "flocon+bouclier",
    "avalanche percutante": "pierres+botte", "jugement du blizzard": "tornade^flocon",
    "fendoir elementaire": "hache d'armes+flamme", "impulsion puissante": "main+fleche_haut",
    "pointes de l'armure": "armure+lance", "charge du rageur de bataille": "botte+flamme",
    "guerrier des dieux": "soleil+coeur",
}


# =========================================================================================================== BARDE
def _barde():
    B = "Barde"
    return [
        _T("capacite_inegalee", "Capacité inégalée", "🎓", B, "college du savoir", 14, "Spécial",
           "Après un test de caractéristique (avant que le MD annonce le résultat) : ajoutez un dé d'inspiration "
           "bardique.", cout=INSP, degats="1{DE_INSP}"),
        _T("magie_guerriere", "Magie guerrière", "🗡️", B, "vaillance", 14, "Action bonus",
           "Après avoir lancé un sort de barde avec votre action : une attaque avec une arme par une action bonus.",
           attaque_arme=True),
        _T("representation_envoutante", "Représentation envoûtante", "💃", B, "seduction", 3, "Spécial",
           "Après 1 minute de prestation : jusqu'à mod. de Charisme humanoïdes à 18 m font un JS de Sagesse ou sont "
           "charmés 1 heure (vous idolâtrent). Fin si vous les blessez ou les attaquez.", uses=1, recover=SHORT,
           js="CHA", js_carac="Sagesse"),
        _T("majeste_inebranlable", "Majesté inébranlable", "👑", B, "seduction", 14, "Action bonus",
           "1 minute : la première fois qu'une créature tente de vous attaquer à un tour, JS de Charisme ou elle "
           "doit choisir une autre cible ; en cas de réussite, désavantage à ses JS contre vos sorts à votre "
           "prochain tour.", uses=1, recover=SHORT, js="CHA", js_carac="Charisme", effet="majeste_inebranlable", etat_rounds=10),
        _T("mots_terreur", "Mots de terreur", "😨", B, "murmures", 3, "Spécial",
           "Après 1 minute de conversation seul à seul avec un humanoïde : JS de Sagesse ou effrayé (par vous ou "
           "une créature choisie) pendant 1 heure.", uses=1, recover=SHORT, js="CHA", js_carac="Sagesse"),
        _T("savoir_ombres", "Savoir des ombres", "🤫", B, "murmures", 14, "Action",
           "Une créature à 9 m qui vous entend et partage une langue : JS de Sagesse ou charmée 8 heures — elle croit "
           "que vous connaissez son secret le plus honteux et obéit sans se mettre en danger.", uses=1, js="CHA",
           js_carac="Sagesse"),
        _T("discours_universel", "Discours universel", "🗣️", B, "eloquence", 6, "Action",
           "Jusqu'à mod. de Charisme créatures à 18 m vous comprennent, quelle que soit la langue, pendant 1 heure. "
           "(Ensuite : en dépensant un emplacement de sort.)", uses=1, ou_cout=SLOT),
        _T("ordres_tactiques", "Ordres tactiques", "📣", B, "commandants", 3, "Action bonus",
           "Un allié à 18 m utilise sa réaction : attaque avec une arme (+ dé d'inspiration aux dégâts) ou "
           "déplacement de la moitié de sa vitesse sans attaque d'opportunité.", cout=INSP, degats="1{DE_INSP}"),
        _T("prescience_bataille", "Prescience de bataille", "🧭", B, "commandants", 3, "Spécial",
           "En lançant l'initiative : jusqu'à mod. de Charisme alliés à 9 m ajoutent le dé à leur initiative. (Votre "
           "mod. de Charisme s'ajoute déjà à votre initiative.)", cout=INSP, degats="1{DE_INSP}"),
        _T("hymne_ralliement", "Hymne de ralliement", "🎺", B, "commandants", 6, "Action",
           "Mettez fin à l'état charmé ou effrayé d'un allié à 18 m qui vous entend. (Les détenteurs de vos dés "
           "d'inspiration ont l'avantage aux JS contre charmé et effrayé.)", cout=INSP),
        _T("commandement_absolu", "Commandement absolu", "🎖️", B, "commandants", 14, "Action",
           "Jusqu'à deux alliés à 18 m attaquent avec leur réaction, + dé d'inspiration à l'attaque et aux dégâts. "
           "Si les deux touchent la même cible : désavantage à son prochain JS avant la fin de votre prochain tour.",
           cout={"ressource": "inspiration", "n": 2}, degats="1{DE_INSP}"),
        _T("dissonance_cacophonique", "Dissonance cacophonique", "🔊", B, "discorde", 3, "Action bonus",
           "Une créature à 18 m qui vous entend : JS de Constitution — dégâts de tonnerre = dé d'inspiration + Cha "
           "et désavantage à sa prochaine attaque (moitié en cas de réussite).", cout=INSP,
           degats="1{DE_INSP}+{MOD_CHA}", type_degats="tonnerre", js="CHA", js_carac="Constitution"),
        _T("onde_choc_acoustique", "Onde de choc acoustique", "🔊", B, "discorde", 6, "Réaction",
           "Une créature que vous voyez arrive à 1,50 m ou moins de vous : JS de Force — 2d8 tonnerre et repoussée de 3 m "
           "(moitié sans recul en cas de réussite).", uses="BM", degats="2d8", type_degats="tonnerre", js="CHA",
           js_carac="Force"),
        _T("voile_murmure", "Voile de murmure", "🌫️", B, "murmures", 6, "Réaction",
           "Un humanoïde meurt à 9 m ou moins : capturez son ombre, gardée jusqu'au repos long. Plus tard, par une action : "
           "vous prenez son apparence pendant 1 heure (Perspicacité contre votre Tromperie + 5 pour vous démasquer).",
           uses=1, recover=SHORT),
        _T("manteau_injonction", "Injonction (Manteau de majesté)", "👑", B, "seduction", 6, "Action bonus",
           "Tant que dure le Manteau de majesté : Injonction sans emplacement. Une créature que vous avez charmée rate d'office "
           "son JS.", capacite="Manteau de majesté", requiert="manteau_majeste"),
        _T("crescendo_destructeur", "Crescendo destructeur", "📢", B, "discorde", 14, "Action",
           "Cône de 9 m, créatures choisies : JS de Constitution — 6d8 tonnerre, assourdies 1 minute et sans "
           "réaction jusqu'au début de votre prochain tour (moitié en cas de réussite). (Sinon : emplacement de "
           "niveau 5+.)", uses=1, ou_cout=SLOT_MIN(5), degats="6d8", type_degats="tonnerre", js="CHA", js_carac="Constitution"),
    ]


# =========================================================================================================== CLERC
def _clerc():
    C = "Clerc"
    return [
        _T("couronne_lumiere", "Couronne de lumière", "👑", C, "domaine de la lumiere", 17, "Action",
           "Aura de lumière solaire 1 minute (congédiée par une action) : lumière vive 18 m ; vos ennemis dans la "
           "lumière vive ont un désavantage aux JS contre les sorts de feu ou radiants.", effet="couronne_lumiere",
           bascule=True),
        _T("maitre_nature", "Maître de la nature", "🌿", C, "domaine de la nature", 17, "Action bonus",
           "Ordonnez verbalement à toutes les créatures charmées par votre Charme des animaux et des plantes ce "
           "qu'elles feront à leur prochain tour."),
        _T("replique_amelioree", "Déplacer les répliques", "👥", C, "domaine de la ruse", 17, "Action bonus",
           "Jusqu'à quatre doubles (Invocation de réplique) : déplacez-en autant que voulu de 9 m chacun (à 36 m de "
           "vous). Vous pouvez lancer vos sorts depuis n'importe lequel.", capacite="Réplique améliorée"),
        _T("gardien_ames", "Gardien des âmes", "👻", C, "domaine de la tombe", 17, "Spécial",
           "Un ennemi visible meurt à 18 m : vous ou une créature à 18 m récupérez autant de PV que ses dés de vie "
           "(une fois par tour).", par_tour=True),
        _T("yeux_nuit", "Yeux de la nuit", "🌙", C, "domaine du crepuscule", 1, "Action",
           "Partagez votre vision dans le noir (90 m) pendant 1 heure avec jusqu'à mod. de Sagesse créatures "
           "consentantes à 3 m. (Ensuite : en dépensant un emplacement de sort.)", uses=1, ou_cout=SLOT_MIN(1)),
        _T("attenuation_elements", "Atténuation des éléments", "🌈", C, "domaine de la nature", 6, "Réaction",
           "Vous ou une créature à 9 m subissez des dégâts d'acide, de froid, de feu, de foudre ou de tonnerre : résistance à "
           "ces dégâts (moitié)."),
        _T("vision_passe", "Vision du passé", "🏺", C, "domaine du savoir", 17, "Spécial",
           "Après 1 minute de méditation (concentration) : dernier propriétaire d'un objet tenu, ou événements marquants du "
           "lieu sur autant de jours que votre valeur de Sagesse. Le MJ décrit ce que vous voyez.", uses=1, recover=SHORT,
           concentration=True),
        _T("benediction_vigilance", "Bénédiction de vigilance", "⏰", C, "domaine du crepuscule", 1, "Action",
           "Une créature (vous compris) a l'avantage à son prochain jet d'initiative."),
        _T("incarnation_loi", "Incarnation de la loi", "⚖️", C, "domaine de l'ordre", 6, "Action bonus",
           "Lancez un sort d'enchantement de niveau 1+ (temps d'incantation d'une action) par une action bonus.",
           uses="MOD:Sagesse"),
        _T("sens_vie", "Sens de la vie", "💓", C, "domaine du sang", 1, "Action",
           "1 minute : vous percevez toute créature vivante blessée à 18 m (sauf abri total).", uses="MOD:Sagesse"),
        _T("marionnette_pantin", "Marionnette de sang : pantin", "🩸", C, "domaine du sang", 6, "Action",
           "Une créature vivante G ou moins à 9 m : JS de Constitution ou vous la déplacez de la moitié de sa "
           "vitesse (attaques d'opportunité possibles) et elle perd sa réaction jusqu'au début de votre prochain "
           "tour.", capacite="Marionnette de sang", cout=CONDUIT, js="SAG", js_carac="Constitution"),
        _T("marionnette_cadavre", "Marionnette de sang : cadavre", "🧟", C, "domaine du sang", 6, "Action",
           "Un cadavre M ou moins mort depuis moins d'une minute se relève en zombi sous votre contrôle, 1 minute.",
           capacite="Marionnette de sang", cout=CONDUIT),
        _T("transfusion_vasculaire", "Transfusion vasculaire", "💉", C, "domaine du sang", 17, "Action",
           "Sphère de 6 m à 18 m, créatures choisies : JS de Constitution, 6d8 nécrotiques (moitié en cas de "
           "réussite). Répartissez la moitié des dégâts infligés en soins entre des créatures à 18 m.", uses=1,
           degats="6d8", type_degats="necrotique", js="SAG", js_carac="Constitution"),
    ]


NO_TILE.update({
    "Apparence inspirante": "tuile Manteau d'inspiration (même capacité)",
    "Apparence majestueuse": "tuile Manteau de majesté (même capacité)",
    "Créativité concrète": "tuile Représentation de la création (même capacité)",
    "Inspiration martiale": "donnée avec la tuile Inspiration bardique : le bénéficiaire garde le dé",
    "Crescendo créatif": "incluse dans la tuile Représentation de la création",
    "Prestation dansante": "tuile Représentation animée (même capacité)",
    "Cercle de mortalité": "soins au maximum sur une créature à 0 PV (appliqués par la carte) ; Épargner les mourants est "
                           "l'action bonus Stabilisation, à 9 m",
    "Préservation de la vie": "option de la tuile Conduit divin",
    "Radiance de l'aube": "option de la tuile Conduit divin",
    "Invocation de réplique": "option de la tuile Conduit divin",
    "Troc du filou": "incluse dans l'option Invocation de réplique du Conduit divin",
    "Frappe guidée": "option de la tuile Conduit divin",
    "Bénédiction du dieu de la guerre": "option de la tuile Conduit divin",
})

FORMULES.update({
    "capacite inegalee": "livre+etoile", "magie guerriere": "epee longue+note",
    "representation envoutante": "note+coeur", "majeste inebranlable": "couronne+bouclier",
    "mots de terreur": "bulle+crane", "savoir des ombres": "bulle+oeil_clos", "discours universel": "bulle+etoile",
    "ordres tactiques": "note+epee", "prescience de bataille": "note+sablier", "hymne de ralliement": "note+chaine_brisee",
    "commandement absolu": "couronne+epee", "dissonance cacophonique": "note+ondes",
    "crescendo destructeur": "note+explosion", "onde de choc acoustique": "ondes+bouclier",
    "voile de murmure": "fantome+masque", "injonction (manteau de majeste)": "couronne+bulle", "couronne de lumiere": "couronne+soleil",
    "attenuation des elements": "flamme+bouclier", "vision du passe": "oeil+sablier",
    "maitre de la nature": "feuille+bulle", "deplacer les repliques": "masque+silhouette",
    "gardien des ames": "fantome+coeur", "yeux de la nuit": "oeil+lune", "benediction de vigilance": "oeil+sablier",
    "incarnation de la loi": "balance+eclair", "sens de la vie": "coeur+oeil",
    "marionnette de sang : pantin": "goutte+chaine", "marionnette de sang : cadavre": "goutte+crane",
    "transfusion vasculaire": "goutte+explosion",
})


# ========================================================================================================== DRUIDE
def _druide():
    D = "Druide"
    FORME = {"ressource": "forme", "n": 1}
    return [
        _T("eclair_tracant_carte", "Éclair traçant (carte stellaire)", "🌟", D, "astres", 2, "Action",
           "Carte stellaire : lancez Éclair traçant sans emplacement (attaque de sort à distance, 36 m ; avantage à "
           "la prochaine attaque contre la cible).", capacite="Carte stellaire & Forme stellaire", uses="BM",
           degats="4d6", type_degats="radiant"),
        _T("presage_cosmique_fortune", "Présage cosmique : bonne fortune", "🍀", D, "astres", 6, "Réaction",
           "Résultat pair au dé lancé après le repos long. Une créature visible à 9 m va faire une attaque, un JS ou "
           "un test : ajoutez 1d6.", capacite="Présage cosmique", uses="BM", degats="1d6"),
        _T("presage_cosmique_sort", "Présage cosmique : mauvais sort", "🌑", D, "astres", 6, "Réaction",
           "Résultat impair au dé lancé après le repos long. Une créature visible à 9 m va faire une attaque, un JS "
           "ou un test : soustrayez 1d6.", capacite="Présage cosmique", partage="presage_cosmique_fortune",
           degats="1d6"),
        _T("chemins_secrets", "Chemins secrets", "🌫️", D, "cercle des reves", 10, "Action bonus",
           "Téléportez-vous jusqu'à 18 m vers un espace libre visible.", uses="MOD:Sagesse"),
        _T("chemins_secrets_allie", "Chemins secrets : allié", "🧚", D, "cercle des reves", 10, "Action",
           "Téléportez une créature consentante touchée jusqu'à 9 m.", capacite="Chemins secrets",
           partage="chemins_secrets"),
        _T("animation_fongique", "Animation fongique", "🍄", D, "cercle des spores", 6, "Réaction",
           "Une bête ou un humanoïde de taille P ou M meurt à 3 m de vous : il se relève en zombi avec 1 PV, qui "
           "agit juste après vous (seulement l'action Attaquer) pendant 1 heure.", uses="MOD:Sagesse"),
        _T("domination_spores", "Domination des spores", "🍄", D, "cercle des spores", 10, "Action bonus",
           "Symbiote actif : cube de spores de 3 m à 9 m, 1 minute. Une créature qui y entre ou y commence son tour "
           "subit les dégâts du Halo (JS de Constitution, une fois par tour). Pas de réaction du Halo tant que le "
           "cube existe.", degats={10: "1d8", 14: "1d10"}, type_degats="nécrotique", js="SAG",
           js_carac="Constitution", requiert="entite_symbiotique"),
        _T("chair_adaptable", "Chair adaptable", "🧬", D, "mutation", 2, "Action bonus",
           "1 heure, sans vous transformer : vision dans le noir 18 m, ou escalade et nage + respiration aquatique, "
           "ou armes naturelles magiques (1d8 + Sagesse). Adaptation modifiable par une action bonus.",
           cout=FORME, effet="chair_adaptable", bascule=True),
        _T("arme_chair_adaptable", "Griffes (chair adaptable)", "🐾", D, "mutation", 2, "Action",
           "Attaque d'arme naturelle magique (Sagesse possible) : 1d8 + mod. tranchants, perforants ou contondants.",
           capacite="Chair adaptable", naturelle=("1d8", "tranchant"), requiert="chair_adaptable"),
        _T("forme_monstrueuse", "Forme monstrueuse", "🐙", D, "mutation", 14, "Action",
           "Deux utilisations de Forme sauvage : forme d'une aberration ou créature monstrueuse déjà vue, FP ≤ "
           "niveau / 3 (règles de Forme sauvage ; ni sorts, ni actions légendaires ; recharge une fois).",
           cout={"ressource": "forme", "n": 2}),
        _T("lien_fluide_vital", "Lien de fluide vital : dégâts", "🩸", D, "sangsue", 2, "Spécial",
           "Juste après un sort de druide de dégâts lancé avec un emplacement : sacrifiez 3 PV par niveau de cet emplacement ; "
           "une cible du sort subit 1d8 nécrotiques de plus par niveau (5d8 au plus).", capacite="Lien de fluide vital",
           uses="BM", type_degats="nécrotique", variable={"min": 1, "max": 5, "par": "1d8"}),
        _T("lien_fluide_vital_soin", "Lien de fluide vital : soins", "🩸", D, "sangsue", 2, "Spécial",
           "Juste après un sort de druide de soins lancé avec un emplacement : sacrifiez 3 PV par niveau de cet emplacement ; "
           "une créature soignée à 36 m regagne 1d8 PV de plus par niveau (5d8 au plus).", capacite="Lien de fluide vital",
           partage="lien_fluide_vital", soin=True, variable={"min": 1, "max": 5, "par": "1d8"}),
        _T("sanguisuga_forme", "Sanguisuga suprême : Forme sauvage", "🧛", D, "sangsue", 14, "Réaction",
           "Une créature (ni artificielle ni morte-vivante) meurt à 9 m : une utilisation de Forme sauvage revient, et vous gagnez "
           "des PV temporaires égaux à votre niveau de druide.", capacite="Sanguisuga suprême", uses=1, recover=SHORT,
           rend="forme", rend_n="1", pv_temp_niveau=True),
        _T("sanguisuga_emplacement", "Sanguisuga suprême : emplacement", "🧛", D, "sangsue", 14, "Réaction",
           "Une créature (ni artificielle ni morte-vivante) meurt à 9 m : votre plus haut emplacement dépensé de niveau 3 ou moins "
           "revient, et vous gagnez des PV temporaires égaux à votre niveau de druide.", capacite="Sanguisuga suprême",
           partage="sanguisuga_forme", rend_emplacement=1, pv_temp_niveau=True),
        _T("generation_alchimique", "Génération alchimique : régénération", "⚗️", D, "mutation", 10, "Réaction",
           "Vous subissez des dégâts d'acide ou de poison (vous y résistez déjà) : regagnez 1d10 + votre niveau de druide PV.",
           capacite="Génération alchimique", uses="BM", degats="1d10+{NIV}", soin=True),
        _T("forme_elementaire", "Forme sauvage élémentaire", "🌋", D, "lune", 10, "Action bonus",
           "Deux utilisations de Forme sauvage : vous devenez un élémentaire de l'air, de l'eau, de la terre ou du feu (FP 5), avec "
           "les règles de Forme sauvage.", cout={"ressource": "forme", "n": 2}),
        _T("invocation_loyale", "Invocation loyale", "🐾", D, "berger", 14, "Spécial",
           "Vous tombez à 0 PV ou êtes neutralisé contre votre volonté : quatre bêtes de FP 2 ou moins, de votre choix, apparaissent à "
           "6 m et vous défendent pendant 1 heure, sans concentration.", uses=1),
        _T("emprise_lymphe", "Emprise de la lymphe", "🫀", D, "sangsue", 10, "Action",
           "Champ de sang (sphère de 4,50 m à 18 m), 1 minute (concentration) : terrain difficile pour vos ennemis ; "
           "une créature choisie qui y commence son tour fait un JS de Constitution — 3d6 nécrotiques et aucun soin "
           "jusqu'à son prochain tour (moitié en cas de réussite).", uses=1, ou_cout=FORME, concentration=True,
           degats="3d6", type_degats="nécrotique", js="SAG", js_carac="Constitution"),
        _T("compagnon_sauvage_druide", "Compagnon sauvage", "🦉", D, "", 2, "Action",
           "Lancez Appel de familier sans composante matérielle (une Fée, qui disparaît au repos long) en dépensant "
           "une utilisation de Forme sauvage.", ed=2024, cout=FORME),
        _T("compagnon_sauvage_druide_sort", "Compagnon sauvage (emplacement)", "🦉", D, "", 2, "Action",
           "Lancez Appel de familier sans composante matérielle en dépensant un emplacement de sort.",
           capacite="Compagnon sauvage", ed=2024, cout=SLOT),
        _T("resurgence_forme", "Résurgence sauvage : Forme sauvage", "🔄", D, "", 5, "Spécial",
           "Une fois par tour, sans plus aucune utilisation de Forme sauvage : un emplacement de sort dépensé vous "
           "en rend une.", capacite="Résurgence sauvage", ed=2024, cout=SLOT, rend="forme", par_tour=True),
        _T("resurgence_emplacement", "Résurgence sauvage : emplacement", "🔄", D, "", 5, "Spécial",
           "Dépensez une utilisation de Forme sauvage : un emplacement de sort de niveau 1 dépensé revient.",
           capacite="Résurgence sauvage", ed=2024, uses=1, depense=FORME, rend_emplacement=1),
        _T("magicien_nature", "Magicien de la nature", "🌳", D, "", 20, "Spécial",
           "Archidruide : convertissez des utilisations de Forme sauvage non dépensées en un emplacement de sort "
           "(2 niveaux par utilisation). (Forme sauvage persistante : à l'initiative sans utilisation, une revient.)",
           capacite="Archidruide", ed=2024, uses=1),
        _T("foulee_selene", "Foulée sélène", "🌙", D, "cercle de la lune", 10, "Action bonus",
           "Téléportation jusqu'à 9 m vers un espace visible ; avantage à votre prochaine attaque ce tour-ci. "
           "(Utilisations rechargeables avec un emplacement de niveau 2+.)", ed=2024, uses="MOD:Sagesse",
           ou_cout=SLOT_MIN(2)),
    ]


# ===================================================================================================== ENSORCELEUR
def _ensorceleur():
    E = "Ensorceleur"
    PHASES = ["phase_pleine_lune", "phase_nouvelle_lune", "phase_croissant"]
    return [
        _T("affinite_elementaire", "Affinité élémentaire : résistance", "🐉", E, "draconique", 6, "Spécial",
           "En lançant un sort du type de dégâts de votre ancêtre (+ Cha à un jet de dégâts) : résistance à ce type "
           "pendant 1 heure.", capacite="Affinité élémentaire", cout=SORC(1)),
        _T("presence_draconique", "Présence draconique", "🐲", E, "draconique", 18, "Action",
           "Aura de 18 m, 1 minute (concentration) : un ennemi qui y commence son tour fait un JS de Sagesse ou est "
           "charmé (fascination) ou effrayé (terreur) jusqu'à la fin de l'aura.", cout=SORC(5), concentration=True,
           js="CHA", js_carac="Sagesse"),
        _T("force_tombe", "Force de la tombe", "⚰️", E, "magie des ombres", 1, "Spécial",
           "Des dégâts (ni radiants ni critique) vous font tomber à 0 PV : JS de Charisme DD 5 + dégâts ; en cas "
           "de réussite, vous restez à 1 PV.", uses=1),
        _T("tenebres_ombre", "Ténèbres (2 points)", "🌑", E, "magie des ombres", 3, "Action",
           "Lancez Ténèbres contre 2 points de sorcellerie au lieu d'un emplacement : vous voyez à travers ces ténèbres.",
           capacite="Yeux de ténèbres", cout=SORC(2)),
        _T("traverser_ombres", "Traverser les ombres", "🌘", E, "magie des ombres", 14, "Action bonus",
           "Dans la lumière faible ou l'obscurité : téléportation jusqu'à 36 m vers un espace visible lui aussi dans "
           "la pénombre."),
        _T("forme_ombre", "Forme d'ombre", "🌑", E, "magie des ombres", 18, "Action bonus",
           "1 minute : résistance à tous les dégâts sauf force et radiants ; vous traversez créatures et objets.",
           cout=SORC(6), effet="forme_ombre", bascule=True),
        _T("magie_tumultueuse", "Magie tumultueuse", "🌬️", E, "tempetes", 1, "Action bonus",
           "Juste avant ou après un sort de niveau 1+ : vol de 3 m sans attaque d'opportunité."),
        _T("guide_tempetes_pluie", "Guide des tempêtes : pluie", "☔", E, "tempetes", 6, "Action",
           "La pluie cesse de tomber dans une sphère de 6 m centrée sur vous (fin par une action bonus).",
           capacite="Guide des tempêtes"),
        _T("guide_tempetes_vent", "Guide des tempêtes : vent", "🌪️", E, "tempetes", 6, "Action bonus",
           "Choisissez la direction du vent dans un rayon de 30 m jusqu'à la fin de votre prochain tour.",
           capacite="Guide des tempêtes"),
        _T("ame_vent", "Âme du vent : partage", "🕊️", E, "tempetes", 18, "Action",
           "Votre vol passe de 18 m à 9 m pendant 1 heure ; jusqu'à 3 + Cha créatures à 9 m gagnent un vol de 9 m "
           "pendant 1 heure.", capacite="Âme du vent", uses=1, recover=SHORT),
        _T("discours_telepathique", "Discours télépathique", "🧠", E, "aberrant", 1, "Action bonus",
           "Liez votre esprit à une créature visible à 9 m : télépathie (langue commune) à 1,5 × Cha km, pendant un "
           "nombre de minutes égal à votre niveau d'ensorceleur."),
        _T("sorcellerie_psionique", "Sorcellerie psionique", "🧠", E, "aberrant", 6, "Action",
           "Lancez un de vos sorts psioniques contre autant de points de sorcellerie que son niveau, sans emplacement, sans "
           "paroles ni gestes.", capacite="Sorcellerie psionique & Défenses psychiques", cout=SORC(1)),
        _T("distorsion_implosive", "Distorsion implosive", "🌀", E, "aberrant", 18, "Action",
           "Téléportation à 36 m ; chaque créature à 9 m de l'espace quitté fait un JS de Force : 3d10 force et "
           "attirée vers cet espace (moitié en cas de réussite).", uses=1, ou_cout=SORC(5), degats="3d10",
           type_degats="force", js="CHA", js_carac="Force"),
        _T("transe_ordre", "Transe d'ordre", "⚙️", E, "mecanique", 14, "Action bonus",
           "1 minute : aucune attaque contre vous avec l'avantage ; un 9 ou moins au d20 compte comme un 10.",
           uses=1, ou_cout=SORC(5), effet="transe_ordre", bascule=True),
        _T("cavalcade_mecanique", "Cavalcade mécanique", "🤖", E, "mecanique", 18, "Action",
           "Cube de 9 m partant de vous : jusqu'à 100 PV répartis entre les créatures choisies, objets réparés, "
           "sorts de niveau 6 ou moins dissipés sur les créatures et objets choisis.", uses=1, ou_cout=SORC(7)),
        _T("sacrifice_vital", "Sacrifice vital", "🩸", E, "lignee du sang", 2, "Action bonus",
           "Dépensez un dé de vie sans le lancer : +1 point de sorcellerie ; vous subissez 1d6 dégâts nécrotiques "
           "(non réductibles). Une fois par tour.", uses="BM", des_de_vie=True, rend="sorcellerie",
           degats="1d6", type_degats="nécrotique", par_tour=True),
        _T("metamagie_sanguine", "Métamagie sanguine", "🩸", E, "lignee du sang", 6, "Gratuit",
           "À préparer avant une métamagie : 2 points de son coût au plus sont payés de votre sang, 1d6 dégâts nécrotiques par "
           "point (que rien ne réduit, sans jet de concentration).", uses="BM"),
        _T("ebullition_magique", "Ébullition magique", "♨️", E, "lignee du sang", 14, "Spécial",
           "Une fois par tour, votre sort blesse une créature déjà blessée : JS de Constitution ou elle saigne "
           "1 minute (2d6 nécrotiques au début de ses tours, nouveau JS à la fin). Une seule à la fois.",
           js="CHA", js_carac="Constitution", par_tour=True),
        _T("souverain_sang", "Souverain du sang", "🫀", E, "lignee du sang", 18, "Action",
           "Créature vivante visible à 18 m : JS de Constitution ou paralysée, ou elle vous obéit (action bonus : "
           "elle se déplace et attaque la cible choisie). 1 minute (concentration), nouveau JS à chacun de ses "
           "tours.", uses=1, ou_cout=SORC(7), concentration=True, js="CHA", js_carac="Constitution"),
        _T("phase_solaire", "Alignement solaire : dégâts", "☀️", E, "magie cosmique", 1, "Spécial",
           "Phase solaire : une fois par tour, un sort de feu ou radiant inflige 1d4 dégâts supplémentaires du même "
           "type à une cible.", capacite="Alignement astronomique", degats="1d4", par_tour=True, choix=("phase_cosmique", "Solaire")),
        _T("phase_lunaire_cosmique", "Alignement lunaire : PV temporaires", "🌙", E, "magie cosmique", 1, "Spécial",
           "Phase lunaire : en lançant un sort de niveau 1+, une créature à 9 m gagne 1d4 + niveau du sort PV "
           "temporaires.", capacite="Alignement astronomique", degats="1d4", choix=("phase_cosmique", "Lunaire")),
        _T("phase_vide", "Alignement du vide : téléportation", "🌌", E, "magie cosmique", 1, "Action bonus",
           "Phase du vide : juste après un sort de niveau 1+, téléportation de 3 m.",
           capacite="Alignement astronomique", choix=("phase_cosmique", "Vide")),
        _T("saut_stellaire", "Saut stellaire", "💫", E, "magie cosmique", 6, "Action bonus",
           "Changez de phase astronomique : chaque créature choisie à 3 m fait un JS de Dextérité, 2d8 force "
           "(moitié en cas de réussite).", cout=SORC(2), degats="2d8", type_degats="force", js="CHA",
           js_carac="Dextérité"),
        _T("gravite_deformee", "Gravité déformée", "🪐", E, "magie cosmique", 14, "Action",
           "Sphère de 6 m qui vous suit, 1 minute (concentration) : terrain difficile pour les hostiles ; "
           "désavantage aux attaques d'arme à distance contre vous et vos alliés dans la sphère.", uses=1,
           ou_cout=SORC(3), concentration=True),
        _T("supernova", "Supernova", "💥", E, "magie cosmique", 18, "Action",
           "Sphère de 6 m à 36 m : les ennemis font un JS de Constitution — 8d6 radiants ou de force et aveuglés "
           "jusqu'à la fin de votre prochain tour (moitié en cas de réussite). Vos alliés dans la zone regagnent "
           "2d8 + Cha PV.", uses=1, depense=SORC(5), degats="8d6", type_degats="radiant", js="CHA",
           js_carac="Constitution"),
        _T("phase_pleine", "Phase : pleine lune", "🌕", E, "lunaire", 1, "Spécial",
           "Phase choisie à la fin du repos long (ou changée par Croissance et décroissance).",
           capacite="Incarnation lunaire", effet="phase_pleine_lune", exclut=PHASES),
        _T("phase_nouvelle", "Phase : nouvelle lune", "🌑", E, "lunaire", 1, "Spécial",
           "Phase choisie à la fin du repos long (ou changée par Croissance et décroissance).",
           capacite="Incarnation lunaire", effet="phase_nouvelle_lune", exclut=PHASES),
        _T("phase_croissant", "Phase : croissant de lune", "🌙", E, "lunaire", 1, "Spécial",
           "Phase choisie à la fin du repos long (ou changée par Croissance et décroissance).",
           capacite="Incarnation lunaire", effet="phase_croissant", exclut=PHASES),
        _T("sort_lunaire", "Sort lunaire gratuit", "🌗", E, "lunaire", 1, "Spécial",
           "Lancez une fois le sort de niveau 1 de votre phase (table des sorts lunaires) sans emplacement. (Niveau "
           "6 : un par phase.)", capacite="Incarnation lunaire", uses={1: 1, 6: 3}),
        _T("croissance_decroissance", "Croissance et décroissance", "🔁", E, "lunaire", 6, "Action bonus",
           "Changez de phase d'Incarnation lunaire.", cout=SORC(1)),
        _T("lumiere_pleine_lune", "Lumière de pleine lune", "🌕", E, "lunaire", 14, "Action bonus",
           "Pleine lune : lumière vive de 3 m (+3 m faible), ou l'éteindre ; avantage en Investigation et "
           "Perception pour vous et les créatures choisies dans votre lumière vive.",
           capacite="Renforcement lunaire", requiert="phase_pleine_lune"),
        _T("phenomene_pleine", "Phénomène lunaire : pleine lune", "🌕", E, "lunaire", 18, "Action bonus",
           "Créatures choisies à 9 m : JS de Constitution ou aveuglées jusqu'à la fin de leur prochain tour ; une "
           "créature choisie récupère 3d8 PV.", capacite="Phénomène lunaire", uses=1, ou_cout=SORC(5),
           js="CHA", js_carac="Constitution", requiert="phase_pleine_lune"),
        _T("phenomene_pleine_soin", "Pleine lune : soigner une créature", "🌕", E, "lunaire", 18, "Gratuit",
           "Suite du Phénomène lunaire : une créature de votre choix à 9 m récupère 3d8 PV.", capacite="Phénomène lunaire",
           degats="3d8", soin=True),
        _T("phenomene_nouvelle", "Phénomène lunaire : nouvelle lune", "🌑", E, "lunaire", 18, "Action bonus",
           "Créatures choisies à 9 m : JS de Dextérité, 3d10 nécrotiques et vitesse 0 jusqu'à la fin de leur "
           "prochain tour. Vous devenez invisible jusqu'à la fin de votre prochain tour (ou votre attaque / sort).",
           capacite="Phénomène lunaire", uses=1, ou_cout=SORC(5), degats="3d10", type_degats="nécrotique",
           js="CHA", js_carac="Dextérité", effet="invisible", requiert="phase_nouvelle_lune"),
        _T("phenomene_croissant", "Phénomène lunaire : croissant", "🌙", E, "lunaire", 18, "Action bonus",
           "Téléportation à 18 m avec une créature consentante à 1,50 m ; vous deux avez la résistance à tous les "
           "dégâts jusqu'au début de votre prochain tour.", capacite="Phénomène lunaire", effet="phenomene_croissant",
           uses=1, ou_cout=SORC(5), requiert="phase_croissant"),
        _T("faveurs_lunaires", "Faveurs lunaires", "🌗", E, "lunaire", 6, "Spécial",
           "Métamagie sur un sort d'une école de votre phase (pleine lune : abjuration, divination ; nouvelle lune : "
           "enchantement, nécromancie ; croissant : illusion, transmutation) : 1 point de sorcellerie rendu. Le site le fait seul.",
           uses="BM", rend="sorcellerie", rend_n=1),
        _T("bouffee_domptee", "Bouffée domptée", "🎲", E, "sorcellerie sauvage", 18, "Spécial",
           "Juste après un sort d'ensorceleur lancé avec un emplacement : choisissez l'effet de la table des vagues "
           "de magie sauvage (sauf la dernière ligne) au lieu de le tirer.", ed=2024, uses=1),
    ]


NO_TILE.update({
    "Sorcellerie incarnée": "tuile Sorcellerie innée (2 points de sorcellerie) de core/class_actions.py",
    "Offrance océanique": "incluse dans la tuile Courroux des mers (cible : un allié, ou vous deux pour 2 Formes)",
    "Magie d'hématologie": "tuile Sacrifice vital",
    "Croissance et décroissance": "tuile Croissance et décroissance",
})

FORMULES.update({
    "eclair tracant (carte stellaire)": "parchemin+etoile", "presage cosmique : bonne fortune": "etoile+plus",
    "presage cosmique : mauvais sort": "etoile+lune", "chemins secrets": "portail+feuille",
    "chemins secrets : allie": "portail+silhouette", "domination des spores": "feuille+crane",
    "animation fongique": "crane+feuille",
    "chair adaptable": "silhouette+griffes", "griffes (chair adaptable)": "griffes+feuille",
    "forme monstrueuse": "bete+tentacules", "lien de fluide vital : degats": "goutte+eclat",
    "lien de fluide vital : soins": "goutte+soin", "sanguisuga supreme : forme sauvage": "bete+goutte",
    "sanguisuga supreme : emplacement": "gemme+goutte", "generation alchimique : regeneration": "fiole+coeur",
    "forme sauvage elementaire": "bete+flamme", "invocation loyale": "patte+bouclier", "emprise de la lymphe": "cercle:goutte",
    "compagnon sauvage": "oiseau+feuille", "compagnon sauvage (emplacement)": "oiseau+gemme",
    "resurgence sauvage : forme sauvage": "bete+cycle", "resurgence sauvage : emplacement": "gemme+cycle",
    "magicien de la nature": "arbre+gemme", "foulee selene": "lune+botte",
    "affinite elementaire : resistance": "dragon+bouclier", "presence draconique": "dragon+couronne",
    "force de la tombe": "cercueil+coeur", "traverser les ombres": "lune+portail", "forme d'ombre": "fantome+lune",
    "magie tumultueuse": "vent+aile", "guide des tempetes : pluie": "nuage+bouclier", "guide des tempetes : vent": "tornade+fleche",
    "ame du vent : partage": "aile+foule", "discours telepathique": "cerveau+bulle", "distorsion implosive": "spirale+explosion",
    "transe d'ordre": "cerveau+cycle", "cavalcade mecanique": "outil+soin", "sacrifice vital": "goutte+gemme",
    "ebullition magique": "goutte+flamme", "souverain du sang": "goutte+couronne",
    "alignement solaire : degats": "soleil+eclat", "alignement lunaire : pv temporaires": "lune+bouclier",
    "alignement du vide : teleportation": "portail+etoile", "saut stellaire": "etoile+ondes",
    "gravite deformee": "spirale+meteores", "supernova": "etoile+explosion", "phase : pleine lune": "cercle:lune",
    "phase : nouvelle lune": "lune+oeil_clos", "phase : croissant de lune": "lune+etoile",
    "sort lunaire gratuit": "lune+parchemin", "croissance et decroissance": "lune+cycle",
    "lumiere de pleine lune": "lune+ampoule", "phenomene lunaire : pleine lune": "lune+soin",
    "pleine lune : soigner une creature": "lune+coeur", "tenebres (2 points)": "lune+oeil_clos", "sorcellerie psionique": "cerveau+gemme",
    "metamagie sanguine": "goutte+gemme",
    "phenomene lunaire : nouvelle lune": "lune+crane", "phenomene lunaire : croissant": "lune+portail",
"sorcellerie innee (2 points)": "flamme+gemme",
    "bouffee domptee": "spirale+main",
})


# ======================================================================================================== GUERRIER
def _guerrier():
    G = "Guerrier"
    return [
        _T("tir_incurve", "Tir incurvé", "🏹", G, "archer arcanique", 7, "Action bonus",
           "Vous ratez avec une flèche magique : relancez le jet d'attaque contre une autre cible à 18 m de la "
           "première."),
        _T("charge_feroce", "Charge féroce", "🐎", G, "cavalier", 15, "Spécial",
           "Après 3 m en ligne droite juste avant de toucher : JS de Force ou la cible tombe à terre (une fois par "
           "tour).", par_tour=True, js="FOR", js_carac="Force"),
        _T("poussee_telekinetique", "Poussée télékinétique", "🫸", G, "soldat psi", 7, "Spécial",
           "Votre Frappe psionique inflige des dégâts : JS de Force ou la cible tombe à terre, ou est repoussée "
           "jusqu'à 3 m (au choix). (Bond psi : tuile dédiée.)", capacite="Adepte télékinétique", js="INT",
           js_carac="Force"),
        _T("lame_sang", "Lame de sang", "🩸", G, "chevalier de sang", 3, "Spécial",
           "Une fois par tour, en touchant au corps à corps : dépensez un dé de vie, la cible subit autant de dégâts "
           "nécrotiques supplémentaires.", uses="BM", des_de_vie=True, degats="1d10", type_degats="nécrotique",
           par_tour=True),
        _T("armure_sang", "Armure de sang", "🛡️", G, "chevalier de sang", 7, "Action bonus",
           "PV temporaires = niveau de guerrier + Con., 1 minute (aussi sans action sur un coup critique).",
           uses=1, recover=SHORT, pv_temp_des="{NIV}+{MOD_CON}"),
        _T("chatiment_sang", "Châtiment de sang", "🩸", G, "chevalier de sang", 10, "Réaction",
           "Une créature à 1,50 m vous blesse avec une attaque de corps à corps : attaque d'arme de corps à corps contre elle, "
           "+1d8 dégâts nécrotiques (2d8 au niveau 18). Lame de sang peut s'y ajouter.", uses="BM", attaque_arme=True,
           degats={10: "1d8", 18: "2d8"}, type_degats="nécrotique"),
        _T("inexorable_martyr", "Inexorable martyr", "💀", G, "chevalier de sang", 18, "Réaction",
           "Des dégâts vous font tomber à 0 PV sans vous tuer : vous restez conscient et agissez normalement jusqu'à la fin de "
           "votre prochain tour. Chaque dégât subi compte un échec contre la mort ; Lame de sang ne coûte rien. À la fin, "
           "toujours à 0 PV : inconscient et stabilisé.", uses=1, effet="sursis_martyr", bascule=True),
        _T("charge_arcanique", "Charge arcanique", "⚡", G, "chevalier occulte", 15, "Gratuit",
           "Téléportez-vous jusqu'à 9 m, dans un espace libre que vous voyez : une fois par Sursaut d'activité, avant ou après "
           "l'action supplémentaire.", par_tour=True),
        _T("prise_fer", "Prise de fer", "✊", G, "pancratiaste", 3, "Action bonus",
           "Pendant l'action Attaquer, une main libre : tentez d'agripper ou de bousculer une créature (Force "
           "(Athlétisme) opposé)."),
        _T("projection_devastatrice", "Projection dévastatrice", "🤼", G, "pancratiaste", 7, "Spécial",
           "Frappe à mains nues contre une créature agrippée : 2d8 + For contondants au lieu des dégâts normaux, fin "
           "de la lutte, à terre à 1,50 m ; JS de Constitution ou étourdie jusqu'à la fin de votre prochain tour. "
           "Projetée sur une autre créature : JS de Dextérité ou 1d8 contondants et à terre.", uses="BM",
           par_tour=True, degats="2d8+{MOD_FOR}", type_degats="contondant", js="FOR", js_carac="Constitution"),
        _T("fracas_ossements", "Fracas d'ossements", "🦴", G, "pancratiaste", 15, "Spécial",
           "Une fois par tour, frappe à mains nues réussie : JS de Constitution ou vitesse 0 jusqu'au début de "
           "votre prochain tour. (Vos frappes à mains nues sont magiques et ignorent la résistance aux dégâts "
           "contondants.)", par_tour=True, js="FOR", js_carac="Constitution"),
        _T("esprit_tactique", "Esprit tactique", "🧠", G, "", 2, "Spécial",
           "Test de caractéristique raté : +1d10 au test. L'utilisation de Second souffle n'est dépensée que si le "
           "test réussit.", ed=2024, cout={"ressource": "second_souffle", "n": 1}, degats="1d10"),
        _T("observation_ennemi", "Observation de l'ennemi", "🔍", G, "maitre de guerre", 7, "Action bonus",
           "Une créature visible à 9 m : vous apprenez ses immunités, résistances et vulnérabilités. (Utilisation "
           "rechargeable avec un dé de supériorité.)", ed=2024, uses=1, ou_cout={"ressource": "superiorite", "n": 1}),
        _T("implacable", "Implacable", "♾️", G, "maitre de guerre", 15, "Spécial",
           "Une fois par tour, une manœuvre ne dépense pas de dé de supériorité (le dé vaut alors 1d8) : cliquez juste après la "
           "manœuvre, ou avant s'il ne vous reste aucun dé — un dé revient.", ed=2024, par_tour=True, rend="superiorite", rend_n=1),
    ]


# ======================================================================================================== MAGICIEN
def _magicien():
    M = "Magicien"
    return [
        _T("recuperation_arcanique", "Récupération arcanique", "📖", M, "", 1, "Spécial",
           "Récupérez des emplacements de sort dépensés : somme des niveaux ≤ la moitié de votre niveau de magicien "
           "(arrondie au supérieur), aucun de niveau 6+. Une fois par repos long (proposée au repos court).",
           capacite="Récupération arcanique", uses=1),
        _T("troisieme_oeil", "Troisième œil", "👁️", M, "ecole de divination", 10, "Action",
           "Jusqu'au repos : vision dans le noir 18 m, vision éthérée 18 m, lecture de toutes les langues, ou "
           "vision de l'invisible à 3 m.", uses=1, recover=SHORT, effet="troisieme_oeil"),
        _T("troisieme_oeil_2024", "Troisième œil", "👁️", M, "devin", 10, "Action bonus",
           "Jusqu'au début d'un repos : vision dans le noir 36 m, lecture de toutes les langues, ou Vision de "
           "l'invisible sans emplacement.", ed=2024, uses=1, recover=SHORT, effet="troisieme_oeil"),
        _T("realite_illusoire", "Réalité illusoire", "🪞", M, "illusion", 14, "Action bonus",
           "Pendant un sort d'illusion de niveau 1+ : un objet inanimé non magique de l'illusion devient réel "
           "1 minute (il ne peut pas blesser directement)."),
        _T("menue_invocation", "Menue invocation", "📦", M, "invocation", 2, "Action",
           "Un objet inanimé non magique déjà vu (90 cm, 5 kg max) apparaît dans votre main ou à 3 m, pour 1 heure."),
        _T("sinistre_moisson", "Sinistre moisson", "💀", M, "necromancie", 2, "Spécial",
           "Une fois par tour, votre sort de niveau 1+ tue : regagnez 2 × niveau du sort PV (3 × pour la "
           "nécromancie). Pas pour les morts-vivants ni les créatures artificielles.", par_tour=True),
        _T("commandement_morts_vivants", "Commandement des morts-vivants", "🧟", M, "necromancie", 14, "Action",
           "Un mort-vivant visible à 18 m : JS de Charisme (avantage si Int 8+) ou il devient amical et vous obéit.",
           js="INT", js_carac="Charisme"),
        _T("maitre_transmutateur", "Maître transmutateur", "⚗️", M, "transmutation", 14, "Action",
           "Détruisez votre pierre du transmutateur : transformation majeure, panacée (tous les PV, fin des "
           "malédictions, maladies, poisons), Rappel à la vie sans emplacement, ou jouvence (−3d10 ans).", uses=1),
        _T("chant_victoire", "Chant de victoire : attaque", "⚔️", M, "chantelame", 14, "Action bonus",
           "Chant de la lame actif, après un sort lancé avec votre action : une attaque avec une arme. (+ Int aux "
           "dégâts de corps à corps pendant le chant.)", capacite="Chant de victoire", attaque_arme=True,
           requiert="chant_lame"),
        _T("plume_mage", "Plume du mage", "🪶", M, "scribes", 2, "Action bonus",
           "Créez une plume magique : elle écrit sans encre, efface (action bonus) et réduit la copie d'un sort à "
           "2 minutes par niveau."),
        _T("rituel_rapide", "Grimoire éveillé : rituel rapide", "📖", M, "scribes", 2, "Spécial",
           "Lancez un sort rituel avec son temps d'incantation normal. (Le grimoire peut aussi changer le type de "
           "dégâts d'un sort.)", capacite="Grimoire éveillé", uses=1),
        _T("sacrifice_arcanique", "Sacrifice arcanique", "🩸", M, "magicien du sang", 2, "Action bonus",
           "Récupérez votre meilleur emplacement dépensé (niveau 3 au plus, et la moitié de votre niveau) : un dé de vie dépensé et "
           "1d6 dégâts nécrotiques, que rien ne réduit, par niveau.", uses=1),
        _T("saignee", "Saignée", "💧", M, "magicien du sang", 2, "Spécial",
           "Une fois par tour, votre sort de magicien inflige des dégâts : perdez 1d6 PV, une cible touchée subit "
           "1d6 nécrotiques supplémentaires.", capacite="Sacrifice arcanique", uses="BM", par_tour=True,
           degats="1d6", type_degats="nécrotique"),
        _T("pacte_sang", "Pacte de sang", "🤝", M, "magicien du sang", 6, "Action bonus",
           "Après les dégâts d'un sort de magicien : JS de Constitution ou, 1 minute, −1d4 à ses attaques et vous "
           "regagnez BM + Int PV la première fois à chacun de vos tours que votre sort la blesse.", uses="BM",
           js="INT", js_carac="Constitution"),
        _T("avatar_sang", "Avatar de sang", "🩸", M, "magicien du sang", 14, "Action",
           "1 minute : immunité contre effrayé et empoisonné, vol 9 m ; drain en action bonus. (Sinon : emplacement "
           "de niveau 5+.)", uses=1, ou_cout=SLOT_MIN(5), effet="avatar_sang", bascule=True),
        _T("drain_avatar", "Drain de l'avatar", "🧛", M, "magicien du sang", 14, "Action bonus",
           "Une créature visible à 9 m : JS de Constitution, 4d8 nécrotiques (moitié en cas de réussite) ; vous "
           "regagnez la moitié des dégâts infligés.", capacite="Avatar de sang", requiert="avatar_sang",
           degats="4d8", type_degats="nécrotique", js="INT", js_carac="Constitution"),
        _T("aura_elementaire", "Aura élémentaire", "🌀", M, "liaison elementaire", 10, "Action bonus",
           "Aura de 3 m, 1 minute (concentration) : une créature choisie qui y entre ou y commence son tour subit "
           "2d6 dégâts de votre élément ; vous et vos alliés dans l'aura avez la résistance à cet élément.",
           uses="BM", concentration=True, degats="2d6"),
        _T("incarner_element", "Incarner l'élément", "🔥", M, "liaison elementaire", 14, "Action",
           "1 minute d'énergie élémentaire pure : immunité à votre élément, vol 9 m, résistance aux dégâts "
           "physiques non magiques. (Sinon : emplacement de niveau 6+.)", uses=1, ou_cout=SLOT_MIN(6),
           effet="incarnation_element", bascule=True),
        _T("detonation_runique", "Détonation runique", "💥", M, "gravure runique", 6, "Action",
           "Une de vos runes visible à 18 m explose : créatures choisies à 3 m font un JS de Force, dégâts de force "
           "et repoussées de 3 m (moitié sans recul en cas de réussite). Elle consomme une de vos runes à graver.", par_tour=True, partage="graver_rune",
           degats={6: "3d8", 14: "4d8"}, type_degats="force", js="INT", js_carac="Force"),
        _T("barriere_glyphes", "Barrière de glyphes", "🔰", M, "gravure runique", 10, "Action",
           "Cercle de 3 m à 9 m, 1 minute (concentration) : les créatures choisies dans le cercle ont un abri aux "
           "trois quarts (+5 CA et JS de Dex.) contre l'extérieur. (Sinon : emplacement de niveau 3+.)", uses=1,
           ou_cout=SLOT_MIN(3), concentration=True),
        _T("rune_infinite", "Rune d'infinité", "♾️", M, "gravure runique", 14, "Action bonus",
           "Déclenchez la rune gravée au repos long : son sort (niveau 6 ou moins, une action) est lancé sans "
           "emplacement ni composante.", uses=1),
        # v87 : audit des écoles (core/magicien.py)
        _T("alteration_memorielle", "Altération mémorielle : oubli", "🧠", M, "enchantement", 14, "Action",
           "Une créature charmée par votre sort d'enchantement, une fois avant la fin du sort : JS d'Intelligence ou elle oublie "
           "jusqu'à 1 + mod. de Charisme heures passées sous le charme. (L'une des créatures charmées ne sait jamais qu'elle l'a été.)",
           capacite="Altération mémorielle", ed=2014, js="INT", js_carac="Intelligence"),
        _T("pierre_transmutateur", "Pierre du transmutateur", "💎", M, "transmutation", 6, "Spécial",
           "Effet de la pierre que vous portez : vision dans le noir, vitesse +3 m, maîtrise des JS de Constitution, ou résistance à un "
           "élément. Changé après chaque sort de transmutation de niveau 1 ou plus.", ed=2014, effet="pierre_vision"),
        _T("linceul_deflecteur", "Linceul déflecteur", "🌩", M, "magie de guerre", 14, "Spécial",
           "Juste après votre Déviation arcanique : jusqu'à trois créatures à 18 m subissent chacune la moitié de votre niveau de "
           "magicien en dégâts de force, sans jet.", ed=2014, degats="{DEMI_NIV}", type_degats="force"),
        _T("chant_defense", "Chant de défense", "🎶", M, "chantelame", 10, "Réaction",
           "Pendant le Chant de la lame, quand vous subissez des dégâts : dépensez un emplacement, les dégâts baissent de 5 par niveau "
           "de l'emplacement. Proposé au moment des dégâts.", ed=2014, requiert="chant_lame"),
        _T("grimoire_type", "Grimoire éveillé : type de dégâts", "📖", M, "scribes", 2, "Spécial",
           "Votre prochain sort lancé avec un emplacement prend le type de dégâts d'un autre sort de votre grimoire du même niveau.",
           capacite="Grimoire éveillé", ed=2014),
        _T("sort_esprit", "Sort lancé depuis l'esprit", "📜", M, "scribes", 6, "Spécial",
           "À votre tour, votre prochain sort de magicien part de la place de votre esprit manifesté. (Sinon : un emplacement.)",
           capacite="Esprit manifesté", ed=2014, uses="BM", ou_cout=SLOT, requiert="esprit_manifeste", effet="sort_depuis_esprit"),
        _T("parchemin_scribe", "Maître scribe : écrire le parchemin", "📜", M, "scribes", 10, "Spécial",
           "Après un repos long : un parchemin d'un sort de niveau 1 ou 2 de votre grimoire (une action), lancé un niveau au-dessus.",
           capacite="Maître scribe", ed=2014, uses=1),
        _T("parchemin_lancer", "Parchemin de maître scribe", "📜", M, "scribes", 10, "Action",
           "Lancez le sort de votre parchemin, un niveau au-dessus du sien, sans emplacement.", capacite="Maître scribe", ed=2014),
        _T("union_verbe", "Union avec le verbe", "💬", M, "scribes", 14, "Réaction",
           "Vous subissez des dégâts et votre esprit manifesté est là : il disparaît et vous ne subissez rien. 3d6 niveaux de sorts "
           "quittent votre grimoire pour 1d6 repos longs. Proposé au moment des dégâts.", ed=2014, uses=1, requiert="esprit_manifeste"),
        _T("affinite_liaison", "Affinité élémentaire : changer les dégâts", "🔁", M, "liaison elementaire", 2, "Spécial",
           "Actif : vos sorts de magicien d'acide, de feu, de foudre, de froid ou de tonnerre infligent des dégâts de type votre élément. "
           "Un clic l'arrête.", capacite="Affinité élémentaire", ed=2014),
        _T("graver_rune", "Graver une rune", "ᚱ", M, "gravure runique", 2, "Spécial",
           "Après un repos : une rune sur vous ou une créature consentante, jusqu'au repos long. Son porteur la consomme pour +2 à la CA "
           "contre une attaque (réaction), la moitié d'un coup élémentaire (réaction) ou l'avantage à un test.",
           capacite="Inscriptions de pouvoir", ed=2014, uses="BM", effet="rune_gravee"),
        _T("rune_infinie_graver", "Rune d'infinité : graver", "♾️", M, "gravure runique", 14, "Spécial",
           "Après un repos long : dépensez un emplacement de niveau 6 ou moins pour graver un sort de votre grimoire de ce niveau.",
           capacite="Rune d'infinité", ed=2014),
        _T("puits_gravitationnel", "Puits gravitationnel", "🧲", M, "graviturgie", 6, "Spécial",
           "Juste après un sort lancé sur une créature consentante, touchée ou qui a raté son JS : déplacez-la de 1,50 m vers une case "
           "libre de votre choix.", ed=2014),
    ]


NO_TILE.update({"Égide projetée": "tuile « Protection projetée »", "Armes du kensei": "choix des armes à la création ; Parade agile automatique"})
NO_TILE.update({
    "Pouvoirs psioniques": "tuiles Champ protecteur, Frappe psionique, Mouvement télékinétique (et réserve de dés)",
    "Défenseur vigilant": "réaction à part de l'attaque d'opportunité (Engine.vigilant_defender)",
    "Adepte télékinésique": "tuiles Bond psi et Poussée télékinétique",
    "Pouvoir psionique": "tuiles Champ protecteur, Frappe psionique, Mouvement télékinétique (et réserve de dés)",
    "Fougue (une utilisation)": "tuile Sursaut d'activité",
    "Déplacement tactique": "incluse dans la tuile Second souffle",
    "Indomptable (une utilisation)": "tuile Inflexible (même capacité)",
    "Indomptable (trois utilisations)": "tuile Inflexible (même capacité)",
    "Indomptable (deux utilisations)": "tuile Inflexible (même capacité)",
    "Fougue (deux utilisations)": "tuile Sursaut d'activité",
    "Formation martiale et artistique": "tuile Chant de la lame",
    "Briseur de sorts": "Clerc : rappelé quand un sort soigne un allié (un sort qui l'affecte prend fin). Magicien : "
                        "Dissipation de la magie par une action bonus, bonus de maîtrise au jet",
    "Illusions améliorées": "Illusion mineure (onglet Magie)",
})

HIDDEN_2024 = {"cap:troisieme_oeil", "cap:paume_vibratoire", "cap:paume_vibratoire_fin",
               "cap:harmonisation_elementaire", "cap:traversee_enfers", "cap:vengeance_ardente"}               # remplacée par sa version 2024 sur une fiche 2024

FORMULES.update({
    "tir incurve": "arc+retour", "charge feroce": "cheval+lance", "poussee telekinetique": "cerveau+fleche",
    "chatiment de sang": "epee longue+goutte", "inexorable martyr": "coeur+bouclier", "charge arcanique": "silhouette+eclair",
    "force avant la mort : finir": "crane+poing", "inexorable martyr : finir": "coeur+bouclier",
    "lame de sang": "epee longue+goutte", "armure de sang": "armure+goutte", "prise de fer": "poing+chaine",
    "projection devastatrice": "poing+explosion", "fracas d'ossements": "poing+crane", "esprit tactique": "cerveau+etoile",
    "observation de l'ennemi": "oeil+bouclier", "emissaire de la redemption : paix rompue": "bouclier+epee", "implacable": "epee+cycle", "troisieme oeil": "oeil+etoile",
    "realite illusoire": "miroir+porte", "menue invocation": "main+gemme", "sinistre moisson": "crane+coeur",
    "commandement des morts-vivants": "crane+couronne", "maitre transmutateur": "fiole+gemme",
    "alteration memorielle : oubli": "cerveau+brume", "pierre du transmutateur": "pierres+etoile", "linceul deflecteur": "bouclier+explosion",
    "chant de defense": "note+bouclier", "grimoire eveille : type de degats": "livre+cycle", "sort lance depuis l'esprit": "livre+fleche",
    "maitre scribe : ecrire le parchemin": "parchemin+main", "parchemin de maitre scribe": "parchemin+eclat", "union avec le verbe": "livre+bulle",
    "affinite elementaire : changer les degats": "flamme+cycle", "graver une rune": "rune+main", "rune d'infinite : graver": "rune+cycle",
    "puits gravitationnel": "spirale+retour",
    "chant de victoire : attaque": "note+epee", "plume du mage": "parchemin+main",
    "grimoire eveille : rituel rapide": "livre+sablier", "sacrifice arcanique": "goutte+gemme",
    "saignee": "goutte+eclat", "pacte de sang": "goutte+chaine", "avatar de sang": "goutte+aile",
    "drain de l'avatar": "goutte+coeur", "aura elementaire": "cercle:flamme", "incarner l'element": "flamme+aile",
    "detonation runique": "rune+explosion", "barriere de glyphes": "glyphe+bouclier", "rune d'infinite": "rune+cycle",
})


# =========================================================================================================== MOINE
DISC = {"min": 2, "max": "KI_DISC"}


def _disc(tid, nom, icone, kind, desc, ki, **kw):
    """Tuile d'une discipline élémentaire connue (core/disciplines.py) : coût de base en ki, ki supplémentaire
    jusqu'au maximum par discipline."""
    var = kw.pop("variable", None)
    t = _T(tid, nom, icone, "Moine", "quatre elements", 3, kind, desc, capacite="Disciple des éléments",
           cout=KI(ki), js=kw.pop("js", "SAG"), **kw)
    t["discipline"] = nom
    if var:
        t["variable"] = var
    return t


def _moine():
    Mo = "Moine"
    MA = "1d{MA}"
    return [
        _T("attaque_ki", "Attaque alimentée par le ki", "👊", Mo, "", 3, "Action bonus",
           "Après avoir dépensé au moins 1 point de ki pendant votre action : une frappe à mains nues ou une attaque "
           "avec une arme de moine.", capacite="Attaque alimentée par le ki (option Tasha)",
           tasha="attaque alimentee par le ki", jet="attaque_mains_nues", degats=MA + "+{MOD_DEX}",
           type_degats="contondant"),
        _T("serenite", "Sérénité", "☮️", Mo, "", 7, "Action",
           "Mettez fin à un effet qui vous impose l'état charmé ou effrayé.", retire=["charme", "effraye"], ed=2014),
        _T("corps_vide", "Corps vide", "👻", Mo, "", 18, "Action",
           "1 minute : invisible et résistance à tous les dégâts sauf de force.", cout=KI(4), effet="corps_vide",
           bascule=True, ed=2014),
        _T("projection_astrale_moine", "Projection astrale (corps vide)", "🌌", Mo, "", 18, "Action",
           "Lancez Projection astrale sans composante matérielle ; vous seul êtes projeté.",
           capacite="Corps vide", cout=KI(8), ed=2014),
        # v88 : audit des voies (core/moine.py)
        _T("renvoi_projectile", "Renvoi du projectile", "🏹", Mo, "", 3, "Spécial",
           "Vous venez d'arrêter un projectile : renvoyez-le aussitôt (portée 6 m, 18 m avec le désavantage ; vous le maîtrisez).",
           capacite="Parade de projectiles", ed=2014, cout=KI(1), jet="attaque_mains_nues", degats=MA + "+{MOD_DEX}",
           type_degats="perforant"),
        _T("frappe_deluge", "Frappe du Déluge", "👊", Mo, "", 3, "Spécial",
           "Une frappe à mains nues encore possible avec votre Déluge de coups.", capacite="Déluge de coups", ed=2014,
           jet="attaque_mains_nues", degats=MA + "+{MOD_DEX}", type_degats="contondant"),
        _T("soin_deluge", "Déluge de coups avec un soin", "🤲", Mo, "misericorde", 3, "Action bonus",
           "Après l'action Attaquer : Déluge de coups dont une frappe devient une Main guérisseuse (dé d'arts martiaux + Sagesse PV à une "
           "créature touchée). L'autre frappe : tuile « Frappe du Déluge ».", capacite="Main guérisseuse", ed=2014, cout=KI(1),
           degats=MA + "+{MOD_SAG}", soin=True),
        _T("soin_deluge_suite", "Second soin du Déluge", "🤲", Mo, "misericorde", 11, "Spécial",
           "La frappe qui reste à votre Déluge de coups devient elle aussi une Main guérisseuse, sans ki.",
           capacite="Déluge de soins et meurtrissures", ed=2014, degats=MA + "+{MOD_SAG}", soin=True),
        _T("suture_deluge", "Déluge de coups avec une suture", "🩹", Mo, "voie du sang", 3, "Action bonus",
           "Après l'action Attaquer : Déluge de coups dont une frappe devient une Suture de ki (dé d'arts martiaux + Sagesse PV à une "
           "créature à 1,50 m, ni mort-vivant ni créature artificielle). L'autre frappe : tuile « Frappe du Déluge ».",
           capacite="Sutures de Ki", ed=2014, cout=KI(1), degats=MA + "+{MOD_SAG}", soin=True),
        _T("linceul_ombres_11", "Linceul d'ombre", "🌑", Mo, "voie de l'ombre", 11, "Action",
           "Dans la lumière faible ou l'obscurité : invisible jusqu'à ce que vous attaquiez, lanciez un sort ou entriez dans une lumière "
           "vive.", ed=2014, effet="linceul_ombres_11", bascule=True),
        _T("opportuniste_ombre", "Opportuniste", "🗡️", Mo, "voie de l'ombre", 17, "Réaction",
           "Une créature à 1,50 m de vous est touchée par l'attaque de quelqu'un d'autre : une attaque au corps à corps contre elle.",
           capacite="Opportuniste", ed=2014, attaque_arme=True),
        _T("bouclier_solaire", "Bouclier solaire", "🌞", Mo, "ame solaire", 17, "Action bonus",
           "Aura de lumière vive sur 9 m et faible sur 9 m de plus. Un clic l'allume, un autre l'éteint.", ed=2014,
           effet="bouclier_solaire", bascule=True),
        _T("riposte_solaire", "Riposte solaire", "☀️", Mo, "ame solaire", 17, "Réaction",
           "Une créature vous touche au corps à corps pendant que votre Bouclier solaire brille : 5 + Sagesse dégâts radiants.",
           capacite="Bouclier solaire", ed=2014, requiert="bouclier_solaire", degats="5+{MOD_SAG}", type_degats="radiant"),
        _T("relance_draconique", "Présence draconique", "🐉", Mo, "dragon ascendant", 3, "Réaction",
           "Vous ratez un test d'Intimidation ou de Persuasion : relancez-le (bouton de la fenêtre de dés). L'utilisation n'est dépensée que "
           "si la relance réussit : sinon, rendez-la dans l'encart des ressources.", capacite="Disciple draconique", ed=2014, uses=1),
        _T("paume_vibratoire", "Paume vibratoire : vibrations", "〰️", Mo, "paume", 17, "Spécial",
           "Après une frappe à mains nues réussie : vibrations imperceptibles pendant votre niveau de moine en "
           "jours (une seule créature à la fois).", capacite="Paume vibratoire", cout=KI(3)),
        _T("paume_vibratoire_fin", "Paume vibratoire : y mettre fin", "💀", Mo, "paume", 17, "Action",
           "Même plan d'existence : JS de Constitution — échec, la cible tombe à 0 PV ; réussite, 10d10 nécrotiques.",
           capacite="Paume vibratoire", degats="10d10", type_degats="nécrotique", js="SAG",
           js_carac="Constitution"),
        _T("paume_fremissante", "Paume frémissante : vibrations", "〰️", Mo, "credo de la paume", 17, "Spécial",
           "Après une frappe à mains nues réussie : vibrations pendant votre niveau de moine en jours (une seule "
           "créature à la fois).", capacite="Paume frémissante", ed=2024, cout=KI(4)),
        _T("paume_fremissante_fin", "Paume frémissante : y mettre fin", "💥", Mo, "credo de la paume", 17, "Action",
           "Une action (ou à la place d'une attaque de l'action Attaquer) : JS de Constitution, 10d12 force (moitié "
           "en cas de réussite).", capacite="Paume frémissante", ed=2024, degats="10d12", type_degats="force",
           js="SAG", js_carac="Constitution"),
        _T("artiste_ombres", "Artiste des ombres", "🌘", Mo, "voie de l'ombre", 3, "Action",
           "Lancez Ténèbres, Vision dans le noir, Passage sans trace ou Silence sans composante matérielle "
           "(Sagesse, DD de ki).", cout=KI(2)),
        _T("rayon_soleil", "Rayon de soleil radiant", "☀️", Mo, "ame solaire", 3, "Action",
           "Attaque à distance (9 m, Dextérité) : dé d'arts martiaux + Dex radiants. Peut remplacer chaque attaque "
           "de l'action Attaquer.", jet="attaque_mains_nues", degats=MA + "+{MOD_DEX}", type_degats="radiant"),
        _T("rayons_supplementaires", "Rayons supplémentaires", "🔆", Mo, "ame solaire", 3, "Action bonus",
           "Après l'action Attaquer : deux rayons de soleil supplémentaires (un jet par rayon).",
           capacite="Rayon de soleil radiant", cout=KI(1), jet="attaque_mains_nues", degats=MA + "+{MOD_DEX}",
           type_degats="radiant"),
        _T("vague_brulante", "Vague brûlante", "🔥", Mo, "ame solaire", 6, "Action bonus",
           "Juste après l'action Attaquer : Mains brûlantes (cône de 4,50 m, JS de Dextérité, moitié en cas de "
           "réussite). Chaque point de ki au-delà de 2 augmente le niveau du sort de 1.", cout=KI(2),
           degats="3d6", type_degats="feu", js="SAG", js_carac="Dextérité",
           variable={"min": 2, "max": "{DEMI_NIV}", "par": "1d6", "offset": 2}),
        _T("eruption_solaire", "Éruption solaire ardente", "🌞", Mo, "ame solaire", 11, "Action",
           "Orbe explosant à 45 m (sphère de 6 m) : JS de Constitution ou 2d6 radiants (rien en cas de réussite). "
           "Jusqu'à 3 points de ki : +2d6 par point.", cout=KI(0), degats="2d6", type_degats="radiant", js="SAG",
           js_carac="Constitution", variable={"min": 0, "max": 3, "par": "2d6"}),
        _T("frappe_precise", "Frappe précise", "🎯", Mo, "kensei", 6, "Spécial",
           "Une fois par tour, en touchant avec une arme de kensei : + dé d'arts martiaux aux dégâts. (Vos armes "
           "de kensei comptent comme magiques.)", cout=KI(1), degats=MA, par_tour=True),
        _T("lame_affutee", "Lame affûtée", "🗡️", Mo, "kensei", 11, "Action bonus",
           "1 minute : l'arme de kensei tenue gagne un bonus aux jets d'attaque et de dégâts égal aux points de ki "
           "dépensés (1 à 3 ; pas sur une arme magique à bonus).", cout=KI(1), effet="lame_affutee",
           variable={"min": 1, "max": 3}),
        _T("chance_ivrogne", "Chance de l'ivrogne", "🍀", Mo, "maitre ivre", 11, "Spécial",
           "Test, attaque ou JS avec le désavantage : annulez le désavantage sur ce jet.", cout=KI(2)),
        _T("sutures_ki", "Sutures de ki", "🩹", Mo, "voie du sang", 3, "Action bonus",
           "Une créature à 1,50 m récupère dé d'arts martiaux + Sag PV (pas les morts-vivants ni créatures "
           "artificielles). Une frappe du Déluge de coups peut devenir une suture sans ki.", cout=KI(1),
           degats=MA + "+{MOD_SAG}", soin=True),
        _T("marionnette_sanguine", "Marionnette sanguine", "🩸", Mo, "voie du sang", 6, "Spécial",
           "Frappe à mains nues sur une créature blessée : JS de Constitution ou vous la déplacez de 4,50 m (sans "
           "attaque d'opportunité de votre part) et elle perd sa réaction. Une fois par tour.", cout=KI(2),
           par_tour=True, js="SAG", js_carac="Constitution"),
        _T("transfusion_combat", "Transfusion de combat", "❤️‍🔥", Mo, "voie du sang", 11, "Spécial",
           "Critique ou créature hostile réduite à 0 PV par une frappe à mains nues : +1 point de ki et votre "
           "niveau de moine en PV temporaires (une fois par tour).", uses="BM", rend="ki", par_tour=True,
           pv_temp_des="{NIV}"),
        _T("ebullition_sang", "Ébullition de sang", "🫀", Mo, "voie du sang", 17, "Action",
           "Créatures choisies à 6 m : JS de Constitution — 6d10 nécrotiques et vitesse 0 jusqu'à la fin de votre "
           "prochain tour (moitié sans autre effet en cas de réussite).", cout=KI(5), degats="6d10",
           type_degats="nécrotique", js="SAG", js_carac="Constitution"),
        _T("vague_tonnante_moine", "Poings d'orage : vague tonnante", "🌩️", Mo, "tempete", 3, "Action",
           "Vague tonnante (cube de 4,50 m, JS de Constitution, 2d8 tonnerre et repoussé de 3 m ; moitié en cas "
           "de réussite). +1 ki par niveau de sort. (Vos frappes peuvent infliger foudre ou tonnerre.)",
           capacite="Poings d'orage", cout=KI(2), degats="2d8", type_degats="tonnerre", js="SAG",
           js_carac="Constitution", variable={"min": 2, "max": "KI_TEMPETE", "par": "1d8", "offset": 2}),
        _T("decharge_conductrice", "Décharge conductrice", "⚡", Mo, "tempete", 6, "Spécial",
           "Une fois par tour, frappe à mains nues réussie : jusqu'à deux autres créatures à 3 m de la cible font un "
           "JS de Dextérité ou subissent deux dés d'arts martiaux de foudre.", cout=KI(1), par_tour=True,
           degats="2d{MA}", type_degats="foudre", js="SAG", js_carac="Dextérité"),
        _T("forme_eclair", "Forme d'éclair", "⚡", Mo, "tempete", 11, "Action bonus",
           "Jusqu'à la fin du tour : +6 m de vitesse, traversée des hostiles sans attaque d'opportunité ; chaque "
           "créature traversée fait un JS de Dextérité, 3d8 foudre (moitié en cas de réussite).", cout=KI(2), effet="forme_eclair",
           degats="3d8", type_degats="foudre", js="SAG", js_carac="Dextérité"),
        _T("appel_foudre_moine", "Appel de la foudre (ki)", "🌩️", Mo, "tempete", 11, "Action",
           "Lancez Appel de la foudre (concentration) : éclair de 3d10 foudre à chaque tour, JS de Dextérité.",
           capacite="Forme d'éclair", cout=KI(4)),
        _T("avatar_tempete", "Avatar de la tempête", "⛈️", Mo, "tempete", 17, "Action bonus",
           "1 minute (concentration) : vol égal à votre vitesse, immunité à la foudre, résistance au tonnerre.",
           cout=KI(5), concentration=True, effet="avatar_tempete"),
        _T("onde_avatar", "Onde de l'avatar", "🌪️", Mo, "tempete", 17, "Spécial",
           "Au début de chacun de vos tours : créatures choisies à 3 m font un JS de Constitution — 2d10 tonnerre et "
           "repoussées de 3 m (moitié sans recul en cas de réussite).", capacite="Avatar de la tempête",
           requiert="avatar_tempete", par_tour=True, degats="2d10", type_degats="tonnerre", js="SAG", js_carac="Constitution"),
        _T("souffle_dragon_moine", "Souffle du dragon", "🐉", Mo, "dragon ascendant", 3, "Spécial",
           "À la place d'une attaque de l'action Attaquer : cône de 6 m ou ligne de 9 m, acide, froid, feu, foudre "
           "ou poison — JS de Dextérité (moitié en cas de réussite). Utilisations épuisées : 2 points de ki.",
           uses="BM", ou_cout=KI(2), degats={3: "2d{MA}", 11: "3d{MA}"}, js="SAG", js_carac="Dextérité"),
        _T("souffle_amplifie", "Souffle amplifié", "🐲", Mo, "dragon ascendant", 17, "Spécial",
           "Votre Souffle du dragon amplifié : cône de 18 m ou ligne de 27 m, quatre dés d'arts martiaux (JS de Dextérité, moitié en cas "
           "de réussite). Une utilisation du souffle (ou 2 points de ki), et 1 point de ki.", capacite="Aspect ascendant",
           partage="souffle_dragon_moine", ou_cout=KI(2), depense=KI(1), degats="4d{MA}", js="SAG",
           js_carac="Dextérité"),
        _T("ailes_deployees", "Ailes déployées", "🪽", Mo, "dragon ascendant", 6, "Spécial",
           "En utilisant Pas du vent : ailes spectrales jusqu'à la fin du tour, vol égal à votre vitesse.",
           uses="BM", effet="ailes_deployees"),
        _T("aspect_ver", "Aspect du ver", "🐲", Mo, "dragon ascendant", 11, "Action bonus",
           "Aura draconique de 3 m, 1 minute : présence terrifiante ou résistance (acide, froid, feu, foudre ou "
           "poison) pour vous et vos alliés dans l'aura. Ensuite : 3 points de ki.", uses=1, ou_cout=KI(3),
           effet="aspect_ver", exclut=["aspect_ver_" + k for k in ("acide", "froid", "feu", "foudre", "poison")], bascule=True),
        _T("presence_terrifiante_ver", "Présence terrifiante", "😱", Mo, "dragon ascendant", 11, "Action bonus",
           "Aura active (gratuit en l'activant, puis une action bonus) : une créature dans l'aura fait un JS de Sagesse ou est effrayée 1 minute (nouveau JS à la "
           "fin de ses tours).", capacite="Aspect du ver", requiert="aspect_ver", js="SAG", js_carac="Sagesse"),
        _T("fureur_explosive", "Fureur explosive", "💥", Mo, "dragon ascendant", 17, "Spécial",
           "En activant Aspect du ver : créatures choisies dans l'aura font un JS de Dextérité ou subissent 3d10 "
           "acide, froid, feu, foudre ou poison.", capacite="Aspect ascendant",
           degats="3d10", js="SAG", js_carac="Dextérité"),
        _T("heure_moisson", "Heure de la moisson", "⏳", Mo, "longue mort", 6, "Action",
           "Chaque créature à 9 m qui vous voit : JS de Sagesse ou effrayée jusqu'à la fin de votre prochain tour.",
           js="SAG", js_carac="Sagesse"),
        _T("maitrise_mort", "Maîtrise de la mort", "💀", Mo, "longue mort", 11, "Spécial",
           "Vous tombez à 0 PV : restez à 1 PV à la place.", cout=KI(1), soin_fixe=1),
        _T("toucher_longue_mort", "Toucher de la Longue Mort", "☠️", Mo, "longue mort", 17, "Action",
           "Une créature à 1,50 m : JS de Constitution, 2d10 nécrotiques par point de ki (1 à 10), moitié en cas "
           "de réussite.", cout=KI(1), type_degats="nécrotique", js="SAG", js_carac="Constitution",
           variable={"min": 1, "max": 10, "par": "2d10"}),
        _T("ultime_misericorde", "Main de l'ultime miséricorde", "🕊️", Mo, "misericorde", 17, "Action",
           "Touchez le cadavre d'une créature morte depuis moins de 24 heures : elle revient à la vie avec 4d10 + Sag "
           "PV, libérée des états aveuglé, assourdi, paralysé, empoisonné et étourdi.", uses=1, depense=KI(5),
           degats="4d10+{MOD_SAG}", soin=True),
        _T("linceul_ombre", "Linceul d'ombre", "🌑", Mo, "credo de l'ombre", 17, "Action",
           "Dans la lumière faible ou l'obscurité, 1 minute : invisible, traversée des espaces occupés, Déluge de "
           "coups sans point de concentration.", ed=2024, cout=KI(3), effet="linceul_ombre", bascule=True),
        # Voie des Quatre Éléments — disciplines connues (core/disciplines.py)
        _T("harmonisation_elementaire", "Harmonisation élémentaire", "🌀", Mo, "quatre elements", 3, "Action",
           "Petit effet élémentaire sans danger : allumer ou éteindre une flamme, refroidir ou réchauffer 500 g de "
           "matière 1 heure, déplacer air, eau, feu ou terre dans un cube de 1,50 m, sculpter un élément 1 minute.",
           capacite="Harmonisation"),
        _disc("souffle_hiver", "Souffle de l'hiver", "❄️", "Action",
              "Cône de froid (cône de 18 m, JS de Constitution, 8d8 froid ; moitié en cas de réussite).", 6,
              degats="8d8", type_degats="froid", js_carac="Constitution"),
        _disc("etreinte_vent_nord", "Étreinte du vent du nord", "🥶", "Action",
              "Immobilisation de personne (JS de Sagesse, concentration). +1 ki : une cible de plus.", 3,
              js_carac="Sagesse", concentration=True, variable={"min": 3, "max": "KI_DISC"}),
        _disc("defense_montagne", "Défense de la montagne éternelle", "🪨", "Action",
              "Peau de pierre sur vous (résistance aux dégâts non magiques, concentration).", 5, js="",
              concentration=True),
        _disc("crochets_serpent", "Crochets du serpent de feu", "🐍", "Spécial",
              "Pendant l'action Attaquer : allonge des frappes à mains nues +3 m ce tour et dégâts de feu. +1 ki "
              "quand vous touchez : +1d10 feu.", 1, js="", degats="1d10", type_degats="feu"),
        _disc("poing_quatre_tonnerres", "Poing des quatre tonnerres", "🌩️", "Action",
              "Vague tonnante (cube de 4,50 m, JS de Constitution, 2d8 tonnerre ; +1d8 par ki supplémentaire).", 2,
              degats="2d8", type_degats="tonnerre", js_carac="Constitution",
              variable=dict(DISC, par="1d8", offset=2)),
        _disc("poing_air", "Poing de l'air", "💨", "Action",
              "Une créature à 9 m : JS de Force — 3d10 contondants (+1d10 par ki supplémentaire), repoussée de 6 m "
              "et à terre ; moitié sans effet en cas de réussite.", 2, degats="3d10", type_degats="contondant",
              js_carac="Force", variable=dict(DISC, par="1d10", offset=2)),
        _disc("flammes_phenix", "Flammes du phénix", "🔥", "Action",
              "Boule de feu (sphère de 6 m, JS de Dextérité, 8d6 feu ; +1d6 par ki supplémentaire).", 4,
              degats="8d6", type_degats="feu", js_carac="Dextérité",
              variable={"min": 4, "max": "KI_DISC", "par": "1d6", "offset": 4}),
        _disc("gong_sommet", "Gong du sommet", "🔔", "Action",
              "Fracassement (sphère de 3 m, JS de Constitution, 3d8 tonnerre ; +1d8 par ki supplémentaire).", 3,
              degats="3d8", type_degats="tonnerre", js_carac="Constitution",
              variable={"min": 3, "max": "KI_DISC", "par": "1d8", "offset": 3}),
        _disc("posture_brume", "Posture de brume", "🌫️", "Action",
              "Forme gazeuse sur vous (concentration).", 4, js="", concentration=True),
        _disc("destrier_vents", "Destrier des vents", "🌬️", "Action",
              "Vol sur vous (vitesse de vol 18 m, concentration).", 4, js="", concentration=True, effet="vol"),
        _disc("torrent_flammes", "Torrent de flammes voraces", "🔥", "Action",
              "Mur de feu (5d8 feu, JS de Dextérité, concentration).", 5, degats="5d8", type_degats="feu",
              js_carac="Dextérité", concentration=True),
        _disc("ruee_esprits_vent", "Ruée des esprits du vent", "🌪️", "Action",
              "Bourrasque (ligne de 18 m, JS de Force ou repoussé de 4,50 m, concentration).", 2,
              js_carac="Force", concentration=True),
        _disc("faconnage_riviere", "Façonnage de la rivière", "🌊", "Action",
              "Zone d'eau ou de glace de 9 m à 36 m : changez l'eau en glace (ou l'inverse) et remodelez-la (sans "
              "piéger ni blesser).", 1, js=""),
        _disc("frappe_cendres", "Frappe de cendres", "🔥", "Action",
              "Mains brûlantes (cône de 4,50 m, JS de Dextérité, 3d6 feu ; +1d6 par ki supplémentaire).", 2,
              degats="3d6", type_degats="feu", js_carac="Dextérité", variable=dict(DISC, par="1d6", offset=2)),
        _disc("fouet_onde", "Fouet de l'onde", "🌊", "Action",   # erratum du Manuel des joueurs : une action
              "Une créature visible à 9 m : JS de Dextérité — 3d10 contondants (+1d10 par ki supplémentaire), à "
              "terre ou attirée de 7,50 m ; moitié sans effet en cas de réussite.", 2, degats="3d10",
              type_degats="contondant", js_carac="Dextérité", variable=dict(DISC, par="1d10", offset=2)),
        _disc("vague_terre", "Vague de terre grondante", "🪨", "Action",
              "Mur de pierre (concentration).", 6, js="", concentration=True),
    ]


NO_TILE.update({
    "Disciple des éléments": "choix des disciplines dans Options, puis une tuile par discipline connue",
    "Maître occulte": "2024 : la tuile Ruse magique rend alors tous les emplacements de pacte",
    "Concentration du moine": "tuiles Déluge de coups, Défense patiente, Pas du vent (points de concentration)",
    "Métabolisme surnaturel": "appliqué automatiquement au jet d'initiative",
    "Armes de kensei magiques": "tuile Frappe précise",
    "Corps de l'astre intérieur": "tuiles Détournement d'énergie et option Bras renforcés au toucher",
    "Instrument de charité": "tuiles Main de guérison et Main de souffrance",
    "Frappe hématologique": "type de dégâts au choix (frappe à mains nues) ; Sutures de ki : tuile dédiée",
    "Foulée preste": "règle d'enchaînement : Pas du vent après une autre action bonus",
})

FORMULES.update({
    "attaque alimentee par le ki": "poing+eclair", "serenite": "cerveau+chaine_brisee", "corps vide": "fantome+etoile",
    "projection astrale (corps vide)": "fantome+portail", "paume vibratoire : vibrations": "main+ondes",
    "paume vibratoire : y mettre fin": "main+crane", "paume fremissante : vibrations": "main+ondes",
    "paume fremissante : y mettre fin": "main+explosion", "artiste des ombres": "lune+masque",
    "renvoi du projectile": "main+fleche", "frappe du deluge": "poing+eclat", "deluge de coups avec un soin": "main+coeur",
    "second soin du deluge": "main+soin", "deluge de coups avec une suture": "poing+soin",
    "opportuniste": "epee+oeil", "bouclier solaire": "soleil+bouclier", "riposte solaire": "soleil+eclat", "presence draconique": "dragon+couronne",
    "rayon de soleil radiant": "soleil+fleche", "rayons supplementaires": "soleil+fleches",
    "vague brulante": "main+flamme", "eruption solaire ardente": "soleil+explosion", "frappe precise": "epee+cible",
    "lame affutee": "epee+eclat", "chance de l'ivrogne": "fiole+etoile", "sutures de ki": "main+soin",
    "marionnette sanguine": "goutte+main", "transfusion de combat": "goutte+bouclier", "ebullition de sang": "goutte+explosion",
    "poings d'orage : vague tonnante": "poing+ondes", "decharge conductrice": "poing+eclair", "forme d'eclair": "eclair+botte",
    "appel de la foudre (ki)": "nuage+eclair", "avatar de la tempete": "nuage+silhouette", "onde de l'avatar": "nuage+ondes",
    "souffle du dragon": "dragon+souffle", "souffle amplifie": "dragon+explosion", "ailes deployees": "dragon+aile",
    "aspect du ver": "dragon+bouclier", "presence terrifiante": "dragon+crane", "fureur explosive": "dragon+flamme",
    "heure de la moisson": "sablier+crane", "maitrise de la mort": "crane+coeur", "toucher de la longue mort": "main+crane",
    "linceul d'ombre": "fantome+lune", "harmonisation elementaire": "flamme+vague", "souffle de l'hiver": "souffle+flocon",
    "etreinte du vent du nord": "vent+chaine", "defense de la montagne eternelle": "pierres+bouclier",
    "crochets du serpent de feu": "poing+flamme", "poing des quatre tonnerres": "poing+ondes", "poing de l'air": "poing+vent",
    "flammes du phenix": "oiseau+flamme", "gong du sommet": "note+ondes", "posture de brume": "brume+silhouette",
    "destrier des vents": "vent+aile", "torrent de flammes voraces": "flamme+vague", "ruee des esprits du vent": "tornade+fleche",
    "faconnage de la riviere": "vague+flocon", "frappe de cendres": "main+flamme", "fouet de l'onde": "vague+chaine",
    "vague de terre grondante": "terre+pierres", "main de l'ultime misericorde": "main+soleil",
})


# ====================================================================================================== OCCULTISTE
PACTE = {"pacte": True}


def _occultiste():
    O = "Occultiste"
    return [
        _T("sombre_delire", "Sombre délire", "🌫️", O, "archifee", 14, "Action",
           "Une créature visible à 18 m : JS de Sagesse ou charmée ou effrayée 1 minute (concentration) — perdue "
           "dans un royaume féerique, elle ne perçoit que vous. Fin si elle subit des dégâts.", uses=1,
           recover=SHORT, concentration=True, js="CHA", js_carac="Sagesse"),
        _T("defenses_captivantes", "Défenses captivantes", "🧚", O, "archifee", 10, "Réaction",
           "Une créature visible vous touche : dégâts réduits de moitié ; JS de Sagesse ou elle subit autant de "
           "dégâts psychiques. (Rechargeable avec un emplacement de pacte.)", ed=2024, uses=1, ou_cout=PACTE,
           js="CHA", js_carac="Sagesse"),
        _T("traversee_enfers", "Traversée des enfers", "🔥", O, "le fielon", 14, "Spécial",
           "En touchant avec un jet d'attaque : la créature disparaît dans les plans inférieurs et revient à la fin "
           "de votre prochain tour ; si ce n'est pas un fiélon, 10d10 psychiques à son retour.", uses=1,
           degats="10d10", type_degats="psychique"),
        _T("traversee_enfers_2024", "Traversée des enfers", "🔥", O, "fielon", 14, "Spécial",
           "Une fois par tour, en touchant : JS de Charisme ou la cible disparaît, subit 8d10 psychiques (sauf "
           "fiélon) et est neutralisée jusqu'à la fin de votre prochain tour. (Rechargeable avec un emplacement de "
           "pacte.)", ed=2024, uses=1, ou_cout=PACTE, par_tour=True, degats="8d10", type_degats="psychique",
           js="CHA", js_carac="Charisme"),
        _T("asservissement", "Asservissement", "🧠", O, "grand ancien", 14, "Action",
           "Touchez un humanoïde neutralisé : charmé jusqu'à Délivrance des malédictions ou nouvel usage ; "
           "télépathie sur le même plan, quelle que soit la distance."),
        _T("esprit_eveille_2024", "Esprit éveillé", "🧠", O, "grand ancien", 3, "Action bonus",
           "Lien télépathique avec une créature visible à 9 m (1,5 × Cha km), pendant votre niveau d'occultiste en "
           "minutes.", ed=2024),
        _T("vengeance_ardente", "Vengeance ardente", "☀️", O, "le celeste", 14, "Spécial",
           "Au lieu d'un JS contre la mort au début de votre tour : relevez-vous avec la moitié de vos PV maximum ; "
           "créatures choisies à 9 m subissent 2d8 + Cha radiants et sont aveuglées jusqu'à la fin du tour.",
           uses=1, soin_moitie=True, degats="2d8+{MOD_CHA}", type_degats="radiant"),
        _T("vengeance_aveuglante", "Vengeance aveuglante", "☀️", O, "celeste", 14, "Spécial",
           "Vous ou un allié à 18 m allez faire un JS contre la mort : la créature récupère la moitié de ses PV "
           "maximum et se relève ; créatures choisies à 9 m d'elle : 2d8 + Cha radiants et aveuglées jusqu'à la fin "
           "du tour.", ed=2024, uses=1, degats="2d8+{MOD_CHA}", type_degats="radiant"),
        _T("spectre_maudit", "Spectre maudit", "👻", O, "lame maudite", 6, "Spécial",
           "Vous tuez un humanoïde : son esprit se relève en spectre à vos ordres jusqu'à votre prochain repos long "
           "(PV temporaires = moitié de votre niveau, + Cha à ses attaques).", uses=1),
        _T("expulser_vaisseau", "Sanctuaire du Vaisseau : expulser", "🏺", O, "genie", 10, "Action bonus",
           "Expulsez une créature de votre vaisseau. (Refuge en bouteille : jusqu'à cinq créatures consentantes "
           "à 9 m vous suivent ; repos court de 10 minutes, + BM aux dés de vie dépensés.)",
           capacite="Sanctuaire du Vaisseau"),
        _T("plongeon_abyssal", "Plongeon abyssal", "🌊", O, "insondable", 14, "Action",
           "Téléportez-vous avec jusqu'à cinq créatures consentantes à 9 m près d'une étendue d'eau déjà vue à "
           "1,5 km ou moins.", uses=1, recover=SHORT),
        _T("toucher_faucheuse", "Toucher de la faucheuse", "💀", O, "moissonneur", 1, "Spécial",
           "Une fois par tour, votre sort mineur nécrotique à cible unique vise une seconde créature à 1,50 m de la "
           "première.", uses="BM", par_tour=True),
        _T("moisson_ames", "Moisson d'âmes", "👻", O, "moissonneur", 6, "Spécial",
           "Une créature hostile (ni artificielle ni morte-vivante) meurt à 9 m : récupérez un emplacement de "
           "pacte (ou votre niveau d'occultiste en PV temporaires).", uses=1, rend_pacte=True),
        _T("marche_macabre", "Marche macabre", "🚶", O, "moissonneur", 10, "Action bonus",
           "Jusqu'à la fin du tour : semi-intangible, résistance aux dégâts physiques, désavantage aux attaques "
           "d'opportunité contre vous (1d10 force par 1,50 m si vous finissez dans un objet).", uses="BM",
           effet="marche_macabre"),
        _T("avatar_mort", "Avatar de la Mort", "💀", O, "moissonneur", 14, "Action bonus",
           "1 minute (sans concentration) : aura de 3 m — les hostiles ne récupèrent pas de PV.", uses=1,
           effet="avatar_mort", bascule=True),
        _T("aura_avatar_mort", "Aura de l'avatar", "☠️", O, "moissonneur", 14, "Spécial",
           "Une créature hostile commence son tour dans l'aura : JS de Constitution, 3d8 nécrotiques (moitié en cas "
           "de réussite).", capacite="Avatar de la Mort", requiert="avatar_mort", degats="3d8",
           type_degats="nécrotique", js="CHA", js_carac="Constitution"),
        _T("saut_meteore", "Saut de météore", "☄️", O, "protecteur astral", 6, "Action bonus",
           "Téléportation de 9 m ; créatures choisies à 3 m du départ : JS de Force ou 1d10 force et attirées de "
           "3 m vers ce point.", uses="BM", degats="1d10", type_degats="force", js="CHA", js_carac="Force"),
        _T("voile_apesanteur", "Voile d'apesanteur", "🪶", O, "protecteur astral", 10, "Action bonus",
           "10 minutes : vol égal à votre vitesse (stationnaire). (Ensuite : un emplacement de pacte.) Vous ne "
           "subissez plus de dégâts de chute.", uses=1, recover=SHORT, ou_cout=PACTE, effet="vol_capacite"),
        _T("effondrement_singulier", "Effondrement singulier", "🕳️", O, "protecteur astral", 14, "Action",
           "Singularité à 36 m (sphère de 6 m) : JS de Force — 6d10 force, attirées de 4,50 m vers le centre et "
           "entravées jusqu'à la fin de votre prochain tour (moitié en cas de réussite).", uses=1, degats="6d10",
           type_degats="force", js="CHA", js_carac="Force"),
        _T("defier_mort", "Défier la mort", "💗", O, "immortel", 6, "Spécial",
           "Vous réussissez un JS contre la mort ou stabilisez une créature : récupérez 1d8 + Con PV.", uses=1,
           degats="1d8+{MOD_CON}", soin=True),
        _T("vie_indestructible", "Vie indestructible", "💖", O, "immortel", 14, "Action bonus",
           "Récupérez 1d8 + votre niveau d'occultiste PV (un membre remis en place se rattache).", uses=1,
           recover=SHORT, degats="1d8+{NIV}", soin=True),
        _T("forme_effroi", "Forme d'effroi", "☠️", O, "mort-vivant", 1, "Action bonus",
           "1 minute : 1d10 + niveau PV temporaires, immunité contre l'état effrayé.", uses="BM",
           pv_temp_des="1d10+{NIV}", effet="forme_effroi", bascule=True),
        _T("effroi_toucher", "Forme d'effroi : effroi", "😱", O, "mort-vivant", 1, "Spécial",
           "Une fois par tour, en touchant : JS de Sagesse ou la cible est effrayée jusqu'à la fin de votre prochain "
           "tour.", capacite="Forme d'effroi", requiert="forme_effroi", par_tour=True, js="CHA",
           js_carac="Sagesse"),
        _T("projection_spirituelle", "Projection spirituelle", "👻", O, "mort-vivant", 14, "Action",
           "Votre esprit quitte votre corps (inconscient) jusqu'à 1 heure (concentration) : résistance aux dégâts "
           "physiques, vol, sorts d'invocation et de nécromancie sans composantes.", uses=1, concentration=True,
           effet="projection_spirituelle"),
        _T("contact_protecteur", "Contact avec le protecteur", "📞", O, "", 9, "Spécial",
           "Lancez Contact avec un autre plan sans emplacement pour contacter votre protecteur (JS réussi "
           "automatiquement).", ed=2024, uses=1),
    ]


NO_TILE.update({
    "Vaisseau du Génie": "tuile Refuge en bouteille et option Courroux du génie au toucher",
    **{"Conduit du génie ({})".format(x): "tuile Refuge en bouteille et option Courroux du génie au toucher"
       for x in ("Terre", "Air", "Feu", "Eau")},
    **{"Présent élémentaire ({})".format(x): "tuile Présent élémentaire (vol) ; résistance appliquée"
       for x in ("Terre", "Air", "Feu", "Eau")},
})

FORMULES.update({
    "sombre delire": "brume+cerveau", "defenses captivantes": "bouclier+coeur", "traversee des enfers": "portail+flamme",
    "asservissement": "cerveau+chaine", "esprit eveille": "cerveau+bulle", "vengeance ardente": "soleil+explosion",
    "vengeance aveuglante": "soleil+oeil_clos", "spectre maudit": "fantome+epee",
    "sanctuaire du vaisseau : expulser": "fiole+main", "plongeon abyssal": "vague+portail",
    "toucher de la faucheuse": "crane+main", "moisson d'ames": "crane+gemme", "marche macabre": "fantome+botte",
    "avatar de la mort": "crane+couronne", "aura de l'avatar": "crane+ondes",
    "saut de meteore": "meteores+portail", "voile d'apesanteur": "aile+etoile", "effondrement singulier": "spirale+chaine",
    "defier la mort": "coeur+crane", "vie indestructible": "coeur+etoile", "forme d'effroi": "crane+masque",
    "forme d'effroi : effroi": "crane+oeil", "projection spirituelle": "fantome+aile",
    "contact avec le protecteur": "bulle+etoile",
})


# ========================================================================================================= PALADIN
def _paladin():
    P = "Paladin"
    return [
        _T("contact_purifiant", "Contact purifiant", "✋", P, "", 14, "Action",
           "Mettez fin à un sort qui vous affecte ou affecte une créature consentante touchée (sans jet).",
           uses="MOD:Charisme", ed=2014),
        _T("rempart_mortels", "Rempart des mortels", "🛡️", P, "guetteurs", 20, "Action bonus",
           "1 minute : vision véritable 36 m, avantage aux attaques contre les créatures extraplanaires ; en les "
           "blessant, JS de Charisme ou bannies. (Ensuite : emplacement de niveau 5.)", uses=1, ou_cout=SLOT_MIN(5),
           effet="rempart_mortels", bascule=True, js="CHA", js_carac="Charisme"),
        _T("martyr_ecarlate", "Avatar du martyr écarlate", "🩸", P, "serment du sang", 20, "Action bonus",
           "1 minute : vos PV tombent à 1 au lieu de 0 (sauf mort instantanée). Un niveau d'épuisement à la fin.",
           uses=1, effet="martyr_ecarlate", bascule=True),
        _T("frappe_martyr", "Frappe du martyr", "💉", P, "serment du sang", 20, "Spécial",
           "Une fois par tour, attaque d'arme réussie : +2d6 nécrotiques et vous regagnez autant de PV.",
           capacite="Avatar du martyr écarlate", requiert="martyr_ecarlate", par_tour=True, degats="2d6",
           type_degats="nécrotique"),
        _T("renouveau_braises", "Renouveau des braises", "🔥", P, "cendres", 15, "Spécial",
           "Vous tombez à 0 PV sans mourir : remontez à votre niveau de paladin en PV ; créatures choisies à 3 m : "
           "JS de Dextérité, 2d8 + Cha feu (moitié en cas de réussite).", uses=1, soin_fixe="{NIV}",
           degats="2d8+{MOD_CHA}", type_degats="feu", js="CHA", js_carac="Dextérité"),
        _T("brasier_eternel", "Avatar du brasier éternel", "🔥", P, "cendres", 20, "Action bonus",
           "1 minute : vol 18 m, immunité au feu ; 5 feu + 5 radiants aux hostiles qui commencent leur tour à 3 m. "
           "(Ensuite : emplacement de niveau 5.)", uses=1, ou_cout=SLOT_MIN(5), effet="brasier_eternel", bascule=True),
        _T("seigneur_effroi", "Seigneur de l'effroi", "🌑", P, "parjure", 20, "Action",
           "Aura de ténèbres de 9 m, 1 minute : 4d10 psychiques aux ennemis effrayés par vous qui y commencent leur "
           "tour ; désavantage aux attaques contre vous et les créatures choisies drapées d'ombre.", uses=1,
           effet="seigneur_effroi", bascule=True, degats="4d10", type_degats="psychique"),
        _T("ombres_seigneur", "Ombres de l'aura", "🖤", P, "parjure", 20, "Action bonus",
           "Aura active : attaque de sort au corps à corps des ombres, 3d10 + Cha nécrotiques.",
           capacite="Seigneur de l'effroi", requiert="seigneur_effroi", degats="3d10+{MOD_CHA}",
           type_degats="nécrotique"),
        _T("paix_rompue", "Émissaire de la rédemption : paix rompue", "🕊️", P, "redemption", 20, "Spécial",
           "D'office, vous résistez à tous les dégâts et renvoyez la moitié de ceux subis (radiants). Sauf contre une créature "
           "que vous avez attaquée, visée d'un sort ou blessée depuis votre dernier repos long : activez cette tuile avant son "
           "attaque, puis désactivez-la.", ed=2014, capacite="Émissaire de la rédemption", effet="paix_rompue", bascule=True),
        _T("champion_exalte", "Champion exalté", "👑", P, "couronne", 20, "Action",
           "1 heure : résistance aux dégâts physiques non magiques ; avantage aux JS de Sagesse pour vous et vos "
           "alliés à 9 m, et à leurs JS contre la mort.", uses=1, effet="champion_exalte", bascule=True),
        _T("abjuration_ennemis", "Abjuration des ennemis", "😨", P, "", 9, "Action",
           "Conduit divin : jusqu'à Cha créatures visibles à 18 m font un JS de Sagesse ou sont effrayées 1 minute "
           "(une seule chose par tour : se déplacer, une action ou une action bonus).", ed=2024, cout=CONDUIT,
           js="CHA", js_carac="Sagesse"),
        _T("contact_restaurateur", "Contact restaurateur", "🤲", P, "", 14, "Spécial",
           "Avec Imposition des mains : retirez aveuglé, charmé, assourdi, effrayé, paralysé ou étourdi (5 PV de la "
           "réserve par état, sans soin).", ed=2024, cout={"ressource": "imposition", "n": 5}),
        _T("sentinelle_immortelle", "Sentinelle immortelle", "🌳", P, "anciens", 15, "Spécial",
           "Vous tombez à 0 PV sans mourir : restez à 1 PV et regagnez 3 × votre niveau de paladin PV.", ed=2024,
           uses=1, soin_fixe="{TROIS_NIV}+1"),
        # v58 : aptitudes à utilisations limitées (compteur, dés) qui n'avaient qu'un texte
        _T("sentinelle_immortelle_2014", "Sentinelle immortelle", "🌳", P, "anciens", 15, "Spécial",
           "Vous tombez à 0 PV sans être tué sur le coup : restez à 1 PV.", uses=1, soin_fixe="1"),
        _T("defense_glorieuse", "Défense glorieuse", "🛡️", P, "gloire", 15, "Réaction",
           "Vous ou une créature à 3 m êtes touché : + mod. de Charisme à la CA contre cette attaque ; si elle rate, "
           "une attaque d'arme contre l'attaquant à portée.", uses="MOD:Charisme"),
        # v90 : audit des serments
        _T("riposte_glorieuse", "Riposte glorieuse", "⚔️", P, "gloire", 15, "Spécial",
           "Défense glorieuse vient de faire rater une attaque : une attaque d'arme contre l'attaquant, s'il est à votre portée "
           "(comprise dans la même réaction).", capacite="Défense glorieuse", attaque_arme=True),
        _T("legende_touche", "Légende vivante : toucher quand même", "🏆", P, "gloire", 20, "Spécial",
           "Une fois par tour, une attaque d'arme que vous venez de rater touche. Proposé dans la fenêtre des dés.", capacite="Légende vivante",
           requiert="legende_vivante", par_tour=True),
        _T("legende_sauvegarde", "Légende vivante : relancer un JS", "🏆", P, "gloire", 20, "Réaction",
           "Vous ratez un jet de sauvegarde : relancez-le et gardez le nouveau résultat. Proposé dans la fenêtre des dés.",
           capacite="Légende vivante", requiert="legende_vivante"),
        _T("allegeance_divine", "Allégeance divine", "🛡️", P, "couronne", 7, "Réaction",
           "Une créature à 1,50 m subit des dégâts : vous les subissez à sa place. Rien ne peut les réduire."),
        _T("inspiration_contagieuse", "Inspiration contagieuse", "🎶", "Barde", "eloquence", 14, "Réaction",
           "Une créature à 18 m réussit grâce à votre dé d'inspiration : une autre créature à 18 m reçoit un dé "
           "d'Inspiration bardique sans utilisation dépensée.", uses="MOD:Charisme"),
        _T("force_avant_mort", "Force avant la mort", "💀", "Guerrier", "samourai", 18, "Réaction",
           "Des dégâts vous font tomber à 0 PV sans vous tuer : jouez immédiatement un tour supplémentaire avant de "
           "tomber inconscient (recliquez pour finir ce tour). Chaque dégât subi pendant ce tour compte un échec contre la mort.",
           uses=1, effet="sursis_samourai", bascule=True),
        _T("maitre_duelliste", "Maître duelliste", "🤺", "Roublard", "bretteur", 17, "Spécial",
           "Vous ratez un jet d'attaque : relancez-le avec l'avantage.", uses=1, recover="repos court"),
        _T("voleur_sort", "Voleur de sort", "📜", "Roublard", "arnaqueur arcanique", 17, "Réaction",
           "Juste après un sort qui vous cible ou vous inclut : le lanceur fait un JS avec sa caractéristique "
           "d'incantation contre le DD de vos sorts ; en cas d'échec, l'effet est annulé contre vous et vous volez le "
           "sort pendant 8 heures.", uses=1),
        _T("flammes_cauterisantes", "Flammes cautérisantes : brûler", "🔥", "Druide", "fournaises", 10, "Réaction",
           "Une créature entre dans l'espace d'une flamme spectrale (créature morte à 9 m de vous ou de votre esprit depuis moins "
           "d'une minute) : elle subit ces dégâts de feu.", capacite="Flammes cautérisantes", uses="BM", degats="2d10+{MOD_SAG}",
           type_degats="feu"),
        _T("flammes_cauterisantes_soin", "Flammes cautérisantes : soigner", "💗", "Druide", "fournaises", 10, "Réaction",
           "Une créature entre dans l'espace d'une flamme spectrale (créature morte à 9 m de vous ou de votre esprit depuis moins "
           "d'une minute) : elle regagne ces PV.", capacite="Flammes cautérisantes", partage="flammes_cauterisantes",
           degats="2d10+{MOD_SAG}", soin=True),
        _T("renaissance_flamboyante", "Renaissance flamboyante", "🔥", "Druide", "fournaises", 14, "Spécial",
           "Vous tombez à 0 PV, votre esprit à 36 m : il tombe à 0 PV, vous récupérez la moitié de vos PV maximum et "
           "vous vous relevez.", uses=1, soin_moitie=True),
        _T("dispersion_essaim", "Dispersion de l'essaim", "🐝", "Rôdeur", "gardien des nuees", 15, "Réaction",
           "Vous subissez des dégâts : résistance à ces dégâts, puis téléportation à 9 m.", uses="BM"),
        _T("resistance_reflexe", "Lien parfait", "🐲", "Rôdeur", "drake", 15, "Réaction",
           "Vous ou votre drake subissez des dégâts à 9 m ou moins l'un de l'autre : résistance à ces dégâts.",
           capacite="Lien parfait", uses="BM"),
        _T("tentacules_agrippants", "Tentacules agrippants", "🐙", "Occultiste", "insondable", 10, "Action",
           "Tentacules noirs d'Evard sans emplacement ; PV temporaires égaux à votre niveau d'occultiste (appliqués) ; "
           "les dégâts ne rompent pas votre concentration sur ce sort.", uses=1, pv_temp_niveau=True),
        _T("carapace_necrotique", "Carapace nécrotique", "💀", "Occultiste", "mort-vivant", 10, "Réaction",
           "Vous tomberiez à 0 PV : restez à 1 PV, chaque créature choisie à 9 m subit ces dégâts, et vous gagnez 1 "
           "niveau d'épuisement. Ensuite, indisponible pendant 1d4 repos longs (lancés et comptés).",
           uses=1, degats="2d10+{NIV}", type_degats="nécrotique", soin_fixe="1"),
    ]


NO_TILE.update({k: "option de la tuile Conduit divin" for k in (
    "Renvoi des impies", "Renvoi des infidèles", "Châtiment exaltant", "Abjuration de l'extraplanaire",
    "Cendres aveuglantes", "Arme sacrée", "Vœu d'hostilité", "Athlète d'exception", "Châtiment d'exaltation", "Courroux de la nature")})

FORMULES.update({
    "contact purifiant": "main+chaine_brisee", "voeu d'hostilite": "cible+epee", "rempart des mortels": "bouclier+oeil",
    "avatar du martyr ecarlate": "goutte+couronne", "frappe du martyr": "epee longue+goutte",
    "renouveau des braises": "oiseau+flamme", "avatar du brasier eternel": "flamme+ange",
    "seigneur de l'effroi": "lune+crane", "ombres de l'aura": "main+lune", "champion exalte": "couronne+bouclier",
    "abjuration des ennemis": "soleil+crane", "contact restaurateur": "main+soin", "sentinelle immortelle": "arbre+coeur",
    "riposte glorieuse": "retour+couronne", "legende vivante : toucher quand meme": "epee+couronne",
    "legende vivante : relancer un js": "cycle+couronne", "allegeance divine": "couronne+coeur",
})


# ========================================================================================================== RÔDEUR
def _rodeur():
    R = "Rôdeur"
    TRAP = "Pose rapide"
    return [
        _T("conscience_primitive", "Conscience primitive", "🌲", R, "", 3, "Action",
           "1 minute par niveau d'emplacement : vous savez si des aberrations, célestes, dragons, élémentaires, "
           "fées, fiélons ou morts-vivants sont à 1,5 km (9 km en terrain de prédilection).", cout=SLOT, ed=2014),
        _T("disparition", "Disparition", "🫥", R, "", 14, "Action bonus",
           "Action Se cacher par une action bonus. (Vous ne pouvez plus être pisté par des moyens non magiques.)",
           effet="cache", ed=2014),
        _T("infatigable_2024", "Infatigable", "💪", R, "", 10, "Action",
           "Gagnez 1d8 + Sag PV temporaires. (Repos court : épuisement −1, retiré automatiquement.)", ed=2024, uses="MOD:Sagesse",
           pv_temp_des="1d8+{MOD_SAG_MIN}"),
        _T("voile_nature_2024", "Voile de la nature", "🍃", R, "", 14, "Action bonus",
           "Vous êtes invisible jusqu'à la fin de votre prochain tour.", ed=2024, uses="MOD:Sagesse",
           effet="invisible"),
        _T("volee", "Volée", "🏹", R, "chasseur", 11, "Action",
           "Attaque multiple (si choisie) : une attaque à distance contre chaque créature à 3 m d'un point visible "
           "(une munition et un jet par cible).", capacite="Attaque multiple", attaque_arme=True,
           choix=("chasseur_attaque", "Volée")),
        _T("attaque_tourbillonnante", "Attaque tourbillonnante", "🌀", R, "chasseur", 11, "Action",
           "Attaque multiple (si choisie) : une attaque au corps à corps contre chaque créature choisie à 1,50 m "
           "(un jet par cible).", capacite="Attaque multiple", attaque_arme=True,
           choix=("chasseur_attaque", "Attaque tourbillonnante")),
        _T("tueur_geants", "Tueur de géants", "🗡️", R, "chasseur", 3, "Réaction",
           "Une créature de taille G ou plus visible à 1,50 m vous touche ou vous rate : attaquez-la juste après.",
           capacite="Proie du chasseur", attaque_arme=True, choix=("chasseur_proie", "Tueur de géants")),
        _T("briseur_hordes", "Briseur de hordes", "⚔️", R, "chasseur", 3, "Spécial",
           "Une fois par tour, après une attaque avec une arme : une autre attaque avec la même arme contre une autre "
           "créature à 1,50 m de la cible initiale.", capacite="Proie du chasseur", attaque_arme=True,
           par_tour=True, choix=("chasseur_proie", "Briseur de hordes")),
        _T("defense_attaques_multiples", "Défense contre les attaques multiples", "🛡️", R, "chasseur", 7,
           "Spécial", "Une créature vous touche : +4 CA contre ses attaques suivantes jusqu'à la fin du tour "
           "(2024 : elle a le désavantage contre vous).", capacite="Tactique défensive",
           effet="defense_attaques_multiples", bascule=True,
           choix=("chasseur_tactique", "Défense contre les attaques multiples")),
        _T("resister_maree", "Résister à la marée", "🌊", R, "chasseur", 15, "Réaction",
           "Une créature hostile vous rate au corps à corps : elle répète l'attaque contre une autre créature de "
           "votre choix.", capacite="Défense de chasseur supérieure", choix=("chasseur_defense", "Résister à la marée")),
        _T("esquive_instinctive_chasseur", "Esquive instinctive (chasseur)", "🤸", R, "chasseur", 15, "Réaction",
           "Un attaquant visible vous touche : dégâts de l'attaque réduits de moitié.",
           capacite="Défense de chasseur supérieure", choix=("chasseur_defense", "Esquive instinctive")),
        _T("entrainement_exceptionnel", "Ordre exceptionnel au compagnon", "🐾", R, "maitre des betes", 7,
           "Action bonus", "Votre compagnon, s'il n'attaque pas, Fonce, se Désengage, Esquive ou Aide à son tour. "
           "(Ses attaques sont magiques ; version Tasha : dégâts de force possibles.)",
           capacite="Entraînement exceptionnel"),
        _T("detection_portail", "Détection de portail", "🌀", R, "arpenteur", 3, "Action",
           "Distance et direction du portail planaire le plus proche à 1,5 km.", uses=1, recover=SHORT),
        _T("sens_chasseur", "Sens du chasseur", "👁️", R, "tueur de monstres", 3, "Action",
           "Une créature visible à 18 m : vous apprenez ses immunités, résistances et vulnérabilités.",
           uses="MOD:Sagesse"),
        _T("maree_fremissante", "Marée frémissante", "🐝", R, "nuees", 7, "Action bonus",
           "1 minute : l'essaim vous soulève, vol 3 m (surplace).", uses="BM", effet="maree_fremissante",
           bascule=True),
        _T("vagabond_brumes", "Vagabond des brumes", "🌫️", R, "vagabond feerique", 15, "Action bonus",
           "Foulée brumeuse sans emplacement (téléportation de 9 m), en emmenant une créature consentante à 1,50 m.",
           uses="MOD:Sagesse"),
        _T("pistage_hematologique", "Pistage hématologique", "🩸", R, "traqueur de sang", 3, "Action",
           "Direction de la créature blessée (dans les 48 h) la plus proche à 1,5 km. (Avantage en Survie et "
           "Perception pour les pister.)", capacite="Pistage hématologique & Lame sanguine"),
        _T("lame_sanguine", "Lame sanguine", "🗡️", R, "traqueur de sang", 3, "Spécial",
           "Une fois par tour, en touchant avec une arme : dépensez un dé de vie — autant de dégâts nécrotiques "
           "supplémentaires, la cible saigne jusqu'à la fin de votre prochain tour. (Niveau 11 : vous regagnez "
           "autant de PV.)", capacite="Pistage hématologique & Lame sanguine", des_de_vie=True, degats="1d10",
           type_degats="nécrotique", par_tour=True),
        _T("predateur_ecarlate", "Forme du prédateur écarlate", "🩸", R, "traqueur de sang", 15, "Action bonus",
           "1 minute : résistance aux dégâts physiques, téléportation vers les créatures saignantes. (Ensuite : "
           "emplacement de niveau 3+.)", uses=1, ou_cout=SLOT_MIN(3), effet="predateur_ecarlate", bascule=True),
        _T("piege_immobilisant", "Piège immobilisant", "🪤", R, "artisan des pieges", 3, "Action bonus",
           "Posé à 1,50 m (ou lancé à 4,50 m) : la créature qui y entre fait un JS de Dextérité ou est entravée "
           "(test de Force contre le DD pour se libérer).", capacite=TRAP, uses="BM", js="SAG",
           degats={11: "1d6+{MOD_SAG}"}, type_degats="perforant", js_carac="Dextérité"),
        _T("piege_aveuglant", "Piège aveuglant", "💡", R, "artisan des pieges", 3, "Action bonus",
           "Posé à 1,50 m (ou lancé à 4,50 m) : JS de Constitution ou aveuglée jusqu'à la fin de son prochain tour.",
           capacite=TRAP, partage="piege_immobilisant", js="SAG", js_carac="Constitution"),
        _T("piege_explosif", "Piège explosif", "💣", R, "artisan des pieges", 3, "Action bonus",
           "Posé à 1,50 m (ou lancé à 4,50 m) : JS de Dextérité, dégâts de feu (moitié en cas de réussite).",
           capacite=TRAP, partage="piege_immobilisant", degats={3: "2d6", 11: "3d6+{MOD_SAG}"}, type_degats="feu", js="SAG",
           js_carac="Dextérité"),
        _T("zone_mort", "Zone de mort", "☠️", R, "artisan des pieges", 15, "Action",
           "Reliez jusqu'à trois pièges actifs à 9 m les uns des autres : ils se déclenchent ensemble, chacun sur "
           "3 m. (Ensuite : emplacement de niveau 3+.)", uses=1, ou_cout=SLOT_MIN(3)),
        _T("invoquer_drake", "Invoquer le drake", "🐉", R, "drake", 3, "Action",
           "Le drake apparaît à 9 m (choisissez son essence draconique). (Ensuite : emplacement de niveau 1+.)",
           capacite="Drake compagnon", uses=1, ou_cout=SLOT),
        _T("ordre_drake", "Ordre au drake", "🦎", R, "drake", 3, "Action bonus",
           "Le drake entreprend une action de son profil (ou une autre) au lieu d'Esquiver.",
           capacite="Drake compagnon"),
        _T("souffle_drake", "Souffle du drake", "🔥", R, "drake", 11, "Action",
           "Cône de 9 m (vous ou le drake) : acide, froid, feu, foudre ou poison — JS de Dextérité (moitié en cas "
           "de réussite). (Ensuite : emplacement de niveau 3+.)", uses=1, ou_cout=SLOT_MIN(3),
           degats={11: "8d6", 15: "10d6"}, js="SAG", js_carac="Dextérité"),
        # v91 : aptitudes 2014 qui n'avaient qu'un texte
        _T("rafale_traqueur", "Rafale du traqueur", "🌪️", R, "traqueur des tenebres", 11, "Spécial",
           "Une fois par tour, après une attaque d'arme ratée : une autre attaque d'arme dans la même action.",
           attaque_arme=True, par_tour=True, ed=2014),
        _T("esquive_ombres", "Esquive des ombres", "🌑", R, "traqueur des tenebres", 15, "Réaction",
           "Une créature vous attaque sans avoir l'avantage : elle a le désavantage à ce jet (à décider avant de savoir si "
           "l'attaque touche).", ed=2014),
        _T("frappe_distance", "Frappe à distance", "🌀", R, "horizon", 11, "Spécial",
           "Téléportation de 3 m avant chaque attaque de l'action Attaquer, vers une case libre que vous voyez.", ed=2014),
        _T("troisieme_frappe", "Frappe à distance : troisième cible", "⚔️", R, "horizon", 11, "Spécial",
           "Une fois par tour, après avoir attaqué deux créatures différentes avec l'action Attaquer : une attaque d'arme de plus "
           "contre une troisième créature.", capacite="Frappe à distance", attaque_arme=True, par_tour=True, ed=2014),
        _T("defense_spectrale", "Défense spectrale", "👻", R, "horizon", 15, "Réaction",
           "Une attaque vous blesse : résistance à tous ses dégâts.", ed=2014),
        _T("contre_attaque_tueur", "Contre-attaque du tueur", "⚔️", R, "tueur de monstres", 15, "Réaction",
           "La cible de votre Proie du tueur vous impose un JS : attaquez-la avant de le lancer. Si l'attaque touche, votre JS est "
           "réussi d'office.", attaque_arme=True, ed=2014),
        _T("frayeur_predatrice", "Frayeur prédatrice", "😱", R, "traqueur de sang", 7, "Réaction",
           "Une créature blessée vous rate avec une attaque : JS de Sagesse ou elle est effrayée par vous jusqu'à la fin de votre "
           "prochain tour.", uses="BM", js="SAG", js_carac="Sagesse", ed=2014),
        _T("saut_ecarlate", "Saut écarlate", "🩸", R, "traqueur de sang", 15, "Spécial",
           "Une fois par tour, pour 3 m de déplacement : téléportation de 9 m vers une case libre à 1,50 m d'une créature saignante.",
           capacite="Forme du prédateur écarlate", par_tour=True, ed=2014),
        _T("essaim_pas", "Essaim : pas de côté", "🐝", R, "nuees", 3, "Spécial",
           "Téléportation de 1,50 m portée par l'essaim, sans attaque d'opportunité.", capacite="Essaim rassemblé", ed=2014),
        _T("rearmement", "Réarmer un piège", "🪤", R, "artisan des pieges", 7, "Réaction",
           "Un de vos pièges se déclenche : il reste en place, armé de nouveau.", capacite="Adaptation du terrain",
           uses="MOD:Sagesse", ed=2014),
    ]


NO_TILE.update({
    "Compagnon primal (option Tasha)": "tuile Commander le compagnon (fiche du compagnon)",
    "Fabrication de pièges": "pièges : tuiles Piège immobilisant, aveuglant et explosif",
    "Exécution vampirique": "incluse dans la tuile Lame sanguine (soins = dégâts nécrotiques)",
    "Infatigable": "tuile Infatigable",
    "Voile de la nature": "tuile Voile de la nature",
})

FORMULES.update({
    "conscience primitive": "arbre+oeil", "disparition": "cape+oeil_clos", "infatigable": "coeur+botte",
    "voile de la nature": "feuille+oeil_clos", "volee": "arc+fleches", "attaque tourbillonnante": "epee longue+cycle",
    "ordre exceptionnel au compagnon": "patte+bulle", "detection de portail": "portail+loupe",
    "sens du chasseur": "oeil+cible", "maree fremissante": "insecte+aile", "vagabond des brumes": "brume+portail",
    "pistage hematologique": "goutte+loupe", "lame sanguine": "dague+goutte",
    "forme du predateur ecarlate": "goutte+fantome", "piege immobilisant": "chaine+cible",
    "piege aveuglant": "ampoule+oeil_clos", "piege explosif": "explosion+cible", "zone de mort": "crane+cible",
    "invoquer le drake": "dragon+portail", "tueur de geants": "epee longue+pierres", "briseur de hordes": "epee+foule",
    "defense contre les attaques multiples": "bouclier+fleches", "resister a la maree": "vague+bouclier",
    "esquive instinctive (chasseur)": "esquive+bouclier", "ordre au drake": "dragon+bulle", "souffle du drake": "dragon+souffle",
    "rafale du traqueur": "epee longue+vent", "esquive des ombres": "lune+esquive", "frappe a distance": "portail+epee",
    "frappe a distance : troisieme cible": "epee+foule", "defense spectrale": "fantome+bouclier",
    "contre-attaque du tueur": "retour+epee", "saut ecarlate": "goutte+portail", "essaim : pas de cote": "insecte+botte",
    "rearmer un piege": "cycle+cible", "frayeur predatrice": "goutte+crane",
})


# ======================================================================================================== ROUBLARD
def _roublard():
    Ro = "Roublard"
    return [
        _T("passe_passe", "Contrôler la main du mage", "🫳", Ro, "arnaqueur arcanique", 3, "Action bonus",
           "Main du mage invisible : ranger ou prendre un objet sur une créature, crocheter ou désamorcer à distance "
           "(Escamotage contre Perception pour ne pas être remarqué).", capacite="Passe-passe à distance"),
        _T("escroquerie_polyvalente", "Escroquerie polyvalente", "🎩", Ro, "arnaqueur arcanique", 13,
           "Action bonus", "Une créature à 1,50 m de la main spectrale : avantage à vos attaques contre elle jusqu'à "
           "la fin du tour (Attaque sournoise possible)."),
        _T("voleur_sort_2024", "Voleur de sort", "📜", Ro, "escroc arcanique", 17, "Réaction",
           "Juste après un sort qui vous cible ou vous inclut : JS d'Intelligence ou l'effet est annulé contre vous "
           "et vous volez le sort (préparé 8 heures ; le lanceur ne peut plus le lancer).", ed=2024,
           capacite="Voleur de sort", uses=1, js="INT", js_carac="Intelligence"),
        _T("manoeuvre_elegante", "Manœuvre élégante", "🤺", Ro, "bretteur", 13, "Action bonus",
           "Avantage à votre prochain test de Dextérité (Acrobaties) ou de Force (Athlétisme) ce tour-ci."),
        _T("frappe_soudaine", "Frappe soudaine", "⚡", Ro, "eclaireur", 17, "Action bonus",
           "Après l'action Attaquer : une attaque supplémentaire, qui peut bénéficier de l'Attaque sournoise (pas "
           "deux fois contre la même cible ce tour).", attaque_arme=True),
        _T("oeil_percant", "Œil perçant", "🔎", Ro, "enqueteur", 3, "Action bonus",
           "Test de Sagesse (Perception) pour repérer une créature ou un objet cachés, ou d'Intelligence "
           "(Investigation) pour trouver des indices."),
        _T("sagacite_combat", "Sagacité au combat", "🧐", Ro, "enqueteur", 3, "Action bonus",
           "Perspicacité contre Tromperie d'une créature visible : en cas de réussite, Attaque sournoise sans "
           "avantage contre elle pendant 1 minute."),
        _T("vision_infaillible", "Vision infaillible", "👁️", Ro, "enqueteur", 13, "Action",
           "Vous percevez illusions, métamorphes et magies trompeuses à 9 m (sans leur nature).",
           uses="MOD:Sagesse"),
        _T("pas_ombres", "Pas des ombres", "🌘", Ro, "lame d'ombre", 3, "Action bonus",
           "Dans la lumière faible ou l'obscurité : téléportez-vous à 9 m au plus, vers une case libre que vous voyez, elle aussi dans la "
           "pénombre. Ce tour-ci, la Frappe ténébreuse peut infliger des dégâts de force.", capacite="Pas des ombres & Frappe ténébreuse",
           uses="BM"),
        _T("pas_ombres_gratuit", "Pas des ombres gratuit", "🌘", Ro, "lame d'ombre", 9, "Action bonus",
           "Manteau d'obscurité : un Pas des ombres (9 m) sans dépenser d'utilisation. (Invisible pour la vision dans le "
           "noir dans l'obscurité ; avantage en Discrétion dans la pénombre.)", capacite="Manteau d'obscurité",
           uses=1, recover=SHORT),
        _T("clone_ombre", "Clone d'ombre", "👥", Ro, "lame d'ombre", 13, "Action bonus",
           "Votre ombre se détache dans une case libre à 9 m (concentration, 1 minute) : votre CA, 1 PV, elle bouge de 9 m à votre tour. Au "
           "contact d'une créature, elle permet l'Attaque sournoise. (Ensuite : 2 utilisations de Pas des ombres.)", uses=1,
           ou_cout={"ressource": "cap:pas_ombres", "n": 2}, concentration=True, effet="clone_ombre"),
        _T("clone_echange", "Échanger avec le clone", "🔄", Ro, "lame d'ombre", 13, "Réaction",
           "Une attaque vous touche : vous prenez la place de votre clone d'ombre, qui la reçoit et disparaît.", capacite="Clone d'ombre"),
        _T("execution_tenebreuse", "Exécution ténébreuse", "🗡️", Ro, "lame d'ombre", 17, "Action bonus",
           "Marquez une créature visible à 18 m (1 minute). Une fois : bond à côté d'elle, avantage à l'attaque et, si l'Attaque "
           "sournoise touche, JS de Constitution ou ses dés infligent leur maximum (tuile « bondir »).",
           uses=1, recover=SHORT),
        _T("execution_bond", "Exécution ténébreuse : bondir", "🌑", Ro, "lame d'ombre", 17, "Spécial",
           "Contre la créature marquée, si l'un de vous est dans la pénombre : téléportez-vous dans une case libre à 1,50 m d'elle, avec "
           "l'avantage à votre prochaine attaque ; si l'Attaque sournoise touche, JS de Constitution ou ses dés infligent leur maximum.",
           capacite="Exécution ténébreuse", effet="avantage_prochaine_attaque"),
        _T("question_babiole", "Interroger une babiole d'âme", "💬", Ro, "fantome", 9, "Action",
           "Détruisez une babiole d'âme : l'esprit qui y est lié répond brièvement à une question, dans une langue qu'il connaissait.",
           capacite="Bribes des défunts"),
        _T("redirection", "Redirection", "↪️", Ro, "conspirateur", 13, "Réaction",
           "Une attaque vous vise et une créature à 1,50 m de vous fait écran : l'attaque prend cette créature pour cible."),
        _T("degager_arme", "Dégager l'arme enrayée", "🔧", Ro, "pistolero", 3, "Action",
           "Un 1 naturel enraye l'arme à feu : une action pour la dégager.", capacite="Armurier"),
        _T("degager_ruse", "Action rusée : dégager l'arme", "🔧", Ro, "pistolero", 3, "Action bonus",
           "Un 1 naturel enraye l'arme à feu : l'action bonus d'Action rusée pour la dégager.", capacite="Armurier"),
        _T("rechargement_eclair", "Rechargement éclair", "⚡", Ro, "pistolero", 9, "Réaction",
           "À votre tour, votre tir d'arme à feu réduit une créature à 0 PV : une attaque d'arme à feu contre une autre créature à portée. "
           "(Ni chargement ni désavantage au contact avec une arme à feu.)", attaque_arme=True),
        _T("tir_cible", "Tir ciblé", "🎯", Ro, "pistolero", 3, "Spécial",
           "Une fois par tour, Attaque sournoise avec une arme à feu : renoncez à 1d6 — jambe (vitesse ÷ 2), bras "
           "(JS de Force ou lâche un objet), tête (JS de Constitution ou désavantage à ses attaques).",
           par_tour=True, js="DEX", js_carac="Force ou Constitution"),
        _T("ricochet_acrobatique", "Ricochet acrobatique", "↪️", Ro, "pistolero", 13, "Spécial",
           "Attaque d'arme à feu ratée : nouveau jet contre une autre créature visible à 3 m de la cible (Attaque "
           "sournoise si pas encore utilisée). (Vos tirs ignorent l'abri partiel.)", uses="BM", attaque_arme=True),
        _T("pluie_plomb", "Pluie de plomb", "🔫", Ro, "pistolero", 17, "Action",
           "Tirez sur jusqu'à 3 créatures visibles (un jet chacune, sans munition supplémentaire) : Attaque "
           "sournoise sans avantage ; la première touchée subit tous les dés, les suivantes la moitié.", uses=1,
           recover=SHORT, attaque_arme=True),
        _T("dechirer_esprit", "Déchirer l'esprit", "🧠", Ro, "ame aceree", 17, "Spécial",
           "Attaque sournoise avec vos Lames psychiques : JS de Sagesse ou étourdie 1 minute (nouveau JS à la fin de "
           "ses tours). (Rechargeable avec trois dés psioniques.)", ed=2024, capacite="Déchirer l’esprit", uses=1,
           ou_cout={"ressource": "psionique", "n": 3}, js="DEX", js_carac="Sagesse"),
    ]


NO_TILE.update({
    "Ruse": "tuile Action rusée (Foncer, Se désengager, Se cacher)",
    "Frappes retorses": "options de Frappe rusée proposées avec l'Attaque sournoise",
})

FORMULES.update({
    "controler la main du mage": "main+etoile", "escroquerie polyvalente": "masque+main", "voleur de sort": "parchemin+main",
    "manoeuvre elegante": "rapiere+botte", "frappe soudaine": "dague+eclair", "oeil percant": "oeil+loupe",
    "sagacite au combat": "cerveau+cible", "vision infaillible": "oeil+masque", "pas des ombres gratuit": "lune+botte", "pas des ombres": "lune+portail", "reseau maille": "outil+cycle", "quinte flush royale": "parchemin+couronne", "retrogradation": "sablier+cycle",
    "restauration superieure (alchimie)": "fiole+etoile", "guerison (alchimie)": "fiole+coeur", "clone d'ombre": "lune+foule", "lamentations sepulcrales": "crane+ondes",
    "echanger avec le clone": "lune+cycle", "execution tenebreuse : bondir": "dague+portail", "interroger une babiole d'ame": "crane+parchemin",
    "redirection": "bouclier+cycle", "action rusee : degager l'arme": "mousquet+botte", "rechargement eclair": "mousquet+eclair",
    "execution tenebreuse": "dague+lune", "degager l'arme enrayee": "mousquet+outil", "tir cible": "mousquet+cible",
    "ricochet acrobatique": "mousquet+retour", "pluie de plomb": "mousquet+fleches", "dechirer l'esprit": "cerveau+eclat",
})


# ===================================================================================== COMPLÉMENTS (audit complet)
def _complements():
    return [
        _T("bricolage_magique", "Bricolage magique", "🔧", "Artificier", "", 1, "Action",
           "Avec des outils : un objet Très petit non magique gagne une propriété (lumière, message enregistré, "
           "odeur ou son, image). Au plus mod. d'Int objets à la fois."),
        _T("exploser_canon", "Faire exploser le canon", "💥", "Artificier", "artilleur", 9, "Action",
           "Un canon occulte à 18 m est détruit : chaque créature à 6 m fait un JS de Dextérité, 3d8 force (moitié "
           "en cas de réussite). (Les dégâts du canon gagnent 1d8.)", capacite="Canon explosif", degats="3d8",
           type_degats="force", js="INT", js_carac="Dextérité"),
        _T("rage_implacable", "Rage implacable", "😤", "Barbare", "", 11, "Spécial",
           "En rage, vous tombez à 0 PV sans mourir : JS de Constitution DD 10 (+5 à chaque nouvelle utilisation, "
           "remis à 10 au repos) — en cas de réussite, vous restez à 1 PV.", requiert="rage", soin_fixe=1),
        _T("ame_tempetes_desert", "Âme des tempêtes : enflammer", "🔥", "Barbare", "desert", 6, "Action",
           "Touchez un objet inflammable que personne ne porte : il s'enflamme. (Résistance au feu.)",
           capacite="Âme des tempêtes (Désert)"),
        _T("ame_tempetes_toundra", "Âme des tempêtes : geler l'eau", "❄️", "Barbare", "toundra", 6, "Action",
           "Gelez un cube d'eau de 1,50 m (fond après 1 minute). (Résistance au froid.)",
           capacite="Âme des tempêtes (Toundra)"),
        _T("tempete_desert", "Tempête déchaînée : désert", "🔥", "Barbare", "desert", 14, "Réaction",
           "En rage, quand une créature dans votre aura vous touche avec une attaque : JS de Dextérité, sinon dégâts "
           "de feu égaux à la moitié de votre niveau de barbare.", capacite="Tempête déchaînée (Désert)",
           degats="{DEMI_NIV}", type_degats="feu", js="CON", js_carac="Dextérité", requiert="rage"),
        _T("tempete_mer", "Tempête déchaînée : mer", "🌊", "Barbare", "mer", 14, "Réaction",
           "En rage, quand vous touchez une créature dans votre aura avec une attaque : JS de Force, sinon elle "
           "tombe à terre.", capacite="Tempête déchaînée (Mer)", js="CON", js_carac="Force", requiert="rage"),
        _T("tempete_toundra", "Tempête déchaînée : toundra", "❄️", "Barbare", "toundra", 14, "Spécial",
           "Chaque fois que votre aura s'active : une créature visible dans l'aura fait un JS de Force, sinon sa "
           "vitesse tombe à 0 jusqu'au début de votre prochain tour.", capacite="Tempête déchaînée (Toundra)",
           js="CON", js_carac="Force", requiert="rage"),
        _T("consulter_esprits", "Consulter les esprits", "🔮", "Barbare", "gardien ancestral", 10, "Action",
           "Lancez Augure ou Clairvoyance sans emplacement ni composante matérielle (Sagesse).", uses=1,
           recover=SHORT),
        _T("obstination_fanatique", "Obstination fanatique", "🙏", "Barbare", "zelote", 6, "Spécial",
           "En rage, JS raté : relancez-le (une fois par rage).", requiert="rage", ed=0),
        _T("concentration_fanatique", "Concentration fanatique", "🙏", "Barbare", "zelote", 6, "Spécial",
           "Une fois par rage, JS raté : relancez-le avec + bonus de dégâts de rage.", ed=2024, requiert="rage",
           degats="{RAGE_DES}"),
        _T("rage_dieux", "Rage des dieux", "😇", "Barbare", "zelote", 14, "Spécial",
           "En entrant en rage, 1 minute : vol, résistances nécrotique, psychique et radiant ; une créature à 9 m "
           "qui tombe à 0 PV remonte à votre niveau de barbare (réaction, une utilisation de rage).", ed=2024,
           uses=1, effet="rage_dieux", bascule=True, requiert="rage"),
        _T("source_inspiration_2024", "Source d'inspiration : emplacement", "🎼", "Barde", "", 5, "Spécial",
           "Dépensez un emplacement de sort : une utilisation d'Inspiration bardique revient.",
           capacite="Source d’inspiration", ed=2024, cout=SLOT, rend="inspiration"),
        _T("magie_envoutante_barde", "Magie envoûtante", "🎭", "Barde", "seduction", 3, "Spécial",
           "Juste après un sort d'enchantement ou d'illusion lancé avec un emplacement : une créature visible à "
           "18 m fait un JS de Sagesse ou est charmée ou effrayée 1 minute. (Ensuite : une Inspiration "
           "bardique.)", ed=2024, uses=1, ou_cout=INSP, js="CHA", js_carac="Sagesse"),
        _T("voix_autorite", "Voix de l'autorité", "📯", "Clerc", "domaine de l'ordre", 1, "Spécial",
           "Votre sort de niveau 1+ lancé avec un emplacement cible un allié : il peut utiliser sa réaction pour une "
           "attaque d'arme contre une créature de votre choix.", capacite="Maîtrises sup. & Voix de l'autorité"),
        _T("mille_formes", "Mille formes", "🎭", "Druide", "cercle de la lune", 14, "Action",
           "Modification d'apparence à volonté, sans emplacement (concentration, 1 heure).", concentration=True),
        _T("ressourcement", "Ressourcement", "🌿", "Druide", "cercle de la terre", 2, "Spécial",
           "Récupérez des emplacements de sort dépensés : somme des niveaux ≤ la moitié de votre niveau de druide "
           "(arrondie au supérieur), aucun de niveau 6+. Une fois par repos long (proposée au repos court).",
           capacite="Sort mineur de druide supplémentaire & Ressourcement", uses=1),
        _T("recuperation_naturelle", "Récupération naturelle", "🌿", "Druide", "cercle de la terre", 6, "Spécial",
           "Lancez un sort de cercle de niveau 1+ sans emplacement (une fois par repos long).", ed=2024, uses=1),
        _T("recuperation_naturelle_emplacements", "Récupération naturelle : emplacements", "🌿", "Druide",
           "cercle de la terre", 6, "Spécial",
           "Récupérez des emplacements de sort dépensés : somme des niveaux ≤ la moitié de votre niveau de druide "
           "(arrondie au supérieur), aucun de niveau 6+. Une fois par repos long (proposée au repos court).",
           capacite="Récupération naturelle", ed=2024, uses=1),
        _T("arpenteur_reves", "Arpenteur des rêves", "🌙", "Druide", "cercle des reves", 14, "Spécial",
           "À la fin d'un repos court : lancez Rêve, Scrutation ou Cercle de téléportation sans emplacement ni "
           "composante matérielle.", uses=1),
        _T("restauration_sorcellerie", "Restauration de sorcellerie", "🔋", "Ensorceleur", "", 20, "Spécial",
           "À la fin d'un repos court : récupérez 4 points de sorcellerie.", uses=1, recover=SHORT,
           rend="sorcellerie", rend_n=4, ed=2014),
        _T("elan_inspirant", "Cri de ralliement", "📣", "Guerrier", "dragon pourpre", 3, "Spécial",
           "En utilisant Second souffle : jusqu'à trois alliés à 18 m, qui peuvent vous voir ou vous entendre, "
           "récupèrent votre niveau de guerrier en PV.", degats="{NIV}", soin=True),
        _T("elan_fougue", "Élan inspirant", "🚩", "Guerrier", "dragon pourpre", 10, "Spécial",
           "En utilisant Sursaut d'activité (Fougue) : un allié à 18 m (deux au niveau 17), qui peut vous voir ou vous entendre, fait une "
           "attaque d'arme avec sa réaction."),
        _T("frappe_eclair_samourai", "Frappe éclair", "⚡", "Guerrier", "samourai", 15, "Spécial",
           "Une fois par tour, avec l'avantage à une attaque de l'action Attaquer : renoncez-y pour une attaque "
           "supplémentaire contre la même cible.", capacite="Frappe éclair", par_tour=True),
        _T("surtension", "Surtension", "⚡", "Magicien", "magie de guerre", 6, "Spécial",
           "Une fois par tour, votre sort inflige des dégâts : dépensez une surtension, +moitié de votre niveau de "
           "magicien en dégâts de force. (Une au repos long, une par sort dissipé ou contré ; max = mod. d'Int.)",
           uses="MOD:Intelligence", par_tour=True, degats="{DEMI_NIV}", type_degats="force"),
        _T("surtension_gain", "Surtension : sort dissipé ou contré", "⚡", "Magicien", "magie de guerre", 6, "Spécial",
           "Votre Dissipation de la magie ou votre Contresort a mis fin à un sort : une surtension regagnée.",
           capacite="Surtension", rend="cap:surtension", rend_n=1),
        _T("surcharge_magique_2014", "Surcharge magique", "💥", "Magicien", "ecole d'evocation", 14, "Spécial",
           "Sort de magicien de niveau 1 à 5 qui inflige des dégâts : dégâts maximaux. La première fois sans effet "
           "secondaire ; ensuite, 2d12 nécrotiques par niveau du sort (+1d12 à chaque fois) avant un repos long.",
           capacite="Surcharge magique", uses=1, effet="surcharge_magique"),
        _T("metamorphe", "Métamorphe", "🐾", "Magicien", "transmutation", 10, "Action",
           "Métamorphose sur vous sans emplacement, en une bête de FP 1 ou moins.", uses=1, recover=SHORT),
        _T("creatures_fantasmagoriques", "Créatures fantasmagoriques", "👻", "Magicien", "illusionniste", 6,
           "Action", "Convocation de bête ou Convocation de fée sans emplacement (forme spectrale, PV de moitié ; concentration).",
           ed=2024, uses=1),
        _T("defense_superieure", "Défense supérieure", "🛡️", "Moine", "", 18, "Spécial",
           "Au début de votre tour, 1 minute : résistance à tous les dégâts sauf de force.", ed=2024, cout=KI(3),
           effet="defense_superieure", bascule=True),
        _T("ame_diamantee", "Âme diamantée : relance", "💎", "Moine", "", 14, "Spécial",
           "JS raté : relancez-le et gardez le second résultat. (Maîtrise de tous les JS.)",
           capacite="Âme diamantée", cout=KI(1), ed=2014),
        _T("survivant_discipline", "Survivant discipliné : relance", "💎", "Moine", "", 14, "Spécial",
           "JS raté : relancez-le et gardez le nouveau résultat. (Maîtrise de tous les JS.)",
           capacite="Survivant discipliné", ed=2024, cout=KI(1)),
        _T("precision_infaillible", "Précision infaillible", "🎯", "Moine", "kensei", 17, "Spécial",
           "Une fois par tour, attaque ratée avec une arme de moine : relancez-la.", par_tour=True),
        _T("arts_ombres_2024", "Arts des ombres : Ténèbres", "🌑", "Moine", "credo de l'ombre", 3, "Action",
           "Lancez Ténèbres sans composante (vous voyez dans la zone ; vous pouvez la déplacer de 18 m par une "
           "action bonus).", capacite="Arts des ombres", ed=2024, cout=KI(1), concentration=True),
        _T("maitre_occulte", "Maître de l'occulte", "🕯️", "Occultiste", "", 20, "Action",
           "1 minute d'imploration : récupérez tous vos emplacements de pacte.", uses=1, rend_pacte_tout=True, ed=2014),
        _T("maitre_malefices", "Maître des maléfices", "🗡️", "Occultiste", "lame maudite", 14, "Spécial",
           "La créature maudite par votre Malédiction meurt : transférez la malédiction à une créature visible à "
           "9 m (sans regagner de PV)."),
        _T("benediction_tenebreux_pv", "Bénédiction du ténébreux", "😈", "Occultiste", "le fielon", 1, "Spécial",
           "Vous réduisez une créature hostile à 0 PV : Cha + niveau d'occultiste PV temporaires.",
           pv_temp_des="{MOD_CHA}+{NIV}"),
        _T("magie_envoutante_occ", "Magie envoûtante", "🧚", "Occultiste", "archifee", 14, "Spécial",
           "Juste après un sort d'enchantement ou d'illusion (action + emplacement) : Foulée brumeuse sans "
           "emplacement.", ed=2024),
        _T("destrier_fidele", "Destrier fidèle", "🐴", "Paladin", "", 5, "Spécial",
           "Lancez Appel de destrier sans emplacement.", ed=2024, uses=1),
        _T("camouflage", "Camouflage", "🌿", "Rôdeur", "", 10, "Action",
           "Après 1 minute de préparation : +10 en Discrétion tant que vous restez immobile contre une surface.",
           effet="camouflage_rodeur", bascule=True, ed=2014),
        _T("marque_gratuite", "Marque du chasseur gratuite", "🎯", "Rôdeur", "", 1, "Action bonus",
           "Ennemi juré : lancez Marque du chasseur sans emplacement (concentration).", capacite="Ennemi juré",
           ed=2024, uses={1: 2, 5: 3, 9: 4, 13: 5, 17: 6}, concentration=True),
    ]


NO_TILE.update({k: "appliquée automatiquement (initiative ou repos)" for k in (
    "Restauration d’ensorceleur", "Rage persistante", "Inspiration supérieure", "Concentration parfaite",
    "Tir infaillible", "Esprit infatigable", "Maître occulte")})
NO_TILE.update({k: "même capacité qu'une tuile existante" for k in (
    "Aura des tempêtes (Désert)", "Aura des tempêtes (Mer)", "Aura des tempêtes (Toundra)", "Présence zélatrice",
    "Paroles déstabilisantes", "Lame psychique", "Bénédiction du filou", "Lien de hardiesse", "Lien étendu",
    "Révélation incarnée", "Favori des dieux", "Indomptable", "Lien avec une arme", "Esprit protégé",
    "Maître télékinésiste", "Déviation des attaques", "Frappe étourdissante", "Bras astraux", "Main guérisseuse",
    "Main meurtrissante", "Tentacule abyssal", "Action rusée", "Lames spirituelles", "Lames d’âme",
    "Convocation des fournaises", "Châtiment du paladin", "Présage", "Protection arcanique",
    "Main de la miséricorde ultime", "Pic de magie sauvage")})
NO_TILE.update({k: "règle ou bonus appliqué au jet (pas d'activation)" for k in (
    "Âme bestiale", "Rage du prédateur", "Pirouettes éblouissantes", "Brûlure des morts-vivants",
    "Illumination améliorée", "Frappe de l'éclair", "Forme lunaire", "Forme parasitaire", "Formes du cercle",
    "Apothéose arcanique", "Sorcellerie psionique", "Métamagie sanguine", "Magie divine",
    "Divination experte", "Enchantement partagé", "Concentration accrue",
    "Déluge de guérison et de mal", "Déluge de soins et meurtrissures", "Technique de la paume", "Pas fulgurant",
    "Réprimande méprisante", "Expert en infiltration", "Expertise en infiltration", "Âme radieuse",
    "Maniement des objets magiques", "Utilisation d'objets magiques", "Maîtrises sup.", "Chanson de repos (d6)",
    "Chanson de repos (d8)", "Chanson de repos (d10)", "Chanson de repos (d12)", "Source d'inspiration",
    "Sorts mineurs bonus", "Sort mineur de druide supplémentaire")})

FORMULES.update({
    "bricolage magique": "outil+etoile", "faire exploser le canon": "mousquet+explosion",
    "rage implacable": "flamme+coeur", "ame des tempetes : enflammer": "main+flamme",
    "tempete dechainee : desert": "flamme+explosion", "tempete dechainee : mer": "vague+fleche",
    "tempete dechainee : toundra": "flocon+chaine",
    "ame des tempetes : geler l'eau": "vague+flocon", "consulter les esprits": "fantome+oeil",
    "obstination fanatique": "soleil+cycle", "concentration fanatique": "soleil+cible", "rage des dieux": "ange+flamme",
    "source d'inspiration : emplacement": "note+gemme", "magie envoutante": "masque+spirale",
    "voix de l'autorite": "bulle+epee", "mille formes": "masque+cycle", "ressourcement": "feuille+gemme",
    "recuperation arcanique": "livre+cycle", "recuperation naturelle : emplacements": "feuille+cycle",
    "recuperation naturelle": "feuille+parchemin", "arpenteur des reves": "lune+portail",
    "restauration de sorcellerie": "gemme+retour", "cri de ralliement": "foule+coeur", "elan inspirant": "foule+epee",
    "frappe eclair": "epee longue+eclair", "surtension": "eclair+gemme", "surtension : sort dissipe ou contre": "eclair+gemme",
    "faveurs lunaires": "lune+gemme",
    "defense glorieuse": "bouclier+couronne", "inspiration contagieuse": "note+explosion",
    "force avant la mort": "crane+poing", "flammes cauterisantes : bruler": "flamme+eclat", "flammes cauterisantes : soigner": "flamme+soin",
    "dispersion de l'essaim": "insecte+cycle", "carapace necrotique": "armure+crane", "lien parfait": "dragon+bouclier",
    "maitre duelliste": "epee+cycle", "renaissance flamboyante": "flamme+coeur", "tentacules agrippants": "toile+main", "surcharge magique": "explosion+etoile",
    "metamorphe": "bete+cycle", "creatures fantasmagoriques": "bete+fantome", "defense superieure": "bouclier+etoile",
    "ame diamantee : relance": "diamant+cycle", "survivant discipline : relance": "diamant+retour",
    "precision infaillible": "cible+retour", "arts des ombres : tenebres": "lune+oeil_clos",
    "maitre de l'occulte": "torche+etoile", "maitre des malefices": "epee+crane",
    "benediction du tenebreux": "lune+bouclier",
    "destrier fidele": "cheval+etoile", "camouflage": "feuille+cape", "marque du chasseur gratuite": "cible+oeil",
})


# tuiles déjà écrites (core/class_tiles.py) réservées à une option choisie
CHOICE_TAGS = {"cap:tueur_colosses": ("chasseur_proie", "Tueur de colosses")}
