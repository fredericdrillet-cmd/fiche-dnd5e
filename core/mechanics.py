"""
Moteur de modificateurs : traduit les effets actifs (états, sorts, potions, traits innés) et l'équipement en
modificateurs chiffrés appliqués à la fiche — logique pure, sans Qt.

Schéma d'un modificateur (MECH[clé d'effet]) — toutes les entrées sont facultatives :
    ca: int                      bonus de CA            ca_min: int     CA minimale (Peau d'écorce)
    carac: {Force: +2}           bonus de score         carac_min: {Force: 21}  score fixé (au moins) à N
    attaque: [val]               tous les jets d'attaque
    degats: [str]                rappel des dégâts supplémentaires (affiché)
    js: {"*" | carac: [val]}     jets de sauvegarde (tous ou une caractéristique)
    tests: {"*" | carac: [val]}  tests de caractéristique (et donc compétences de cette caractéristique)
    competences: {nom: [val]}    compétence précise (Passage sans trace : Discrétion +10)
    vitesse_mult / vitesse_bonus
    resistances / immunites: [types de dégâts]      pv_max: int (Aide)
val : int (bonus fixe), « +1d4 » / « -1d4 » (dé ajouté), « avantage », « désavantage », « échec » (échec
automatique), « mod:Charisme » (modificateur de la caractéristique, minimum +1).

Les effets sans entrée MECH sont interprétés à partir de leurs « mods » génériques (core/effects.py).
Ce module enregistre aussi dans la bibliothèque les états de résistance / immunité aux 13 types de dégâts,
les effets de potions et quelques sorts manquants (Passage sans trace, Amélioration de caractéristique…).
"""
from __future__ import annotations

import re

from . import buff_spells as BS
from . import effects as FX
from .rules import ABILITIES, norm

ADV, DIS, FAIL = "avantage", "désavantage", "échec"

# ------------------------------------------------------------------------------------------------ types de dégâts
DAMAGE_TYPES = {   # clé -> (libellé, icône)
    "acide": ("acide", "🧪"), "contondant": ("contondants", "🔨"), "feu": ("feu", "🔥"), "force": ("force", "✴️"),
    "foudre": ("foudre", "⚡"), "froid": ("froid", "❄️"), "necrotique": ("nécrotiques", "💀"),
    "perforant": ("perforants", "🗡"), "poison": ("poison", "☠️"), "psychique": ("psychiques", "🧠"),
    "radiant": ("radiants", "☀️"), "tonnerre": ("tonnerre", "🔊"), "tranchant": ("tranchants", "⚔️"),
}
_TYPE_STEMS = [("acide", "acide"), ("contondant", "contondant"), ("feu", "feu"), ("force", "force"),
               ("foudre", "foudre"), ("froid", "froid"), ("necroti", "necrotique"), ("perforant", "perforant"),
               ("poison", "poison"), ("psychi", "psychique"), ("radiant", "radiant"), ("tonnerre", "tonnerre"),
               ("tranchant", "tranchant")]


def _register(key, nom, icone, categorie, source, duree, description, concentration=False, **mods):
    if key not in FX.EFFECTS:
        FX._e(key, nom, icone, categorie, source, duree, description, concentration, **mods)


for _k, (_label, _icon) in DAMAGE_TYPES.items():
    _register(f"resist_{_k}", f"Résistance ({_label})", _icon, "Bonus", "Trait, sort, objet ou potion", "Variable",
              f"Les dégâts {_label} que vous subissez sont réduits de moitié (arrondi à l'inférieur).",
              resistances=[_label])
    _register(f"immun_{_k}", f"Immunité ({_label})", "🛡", "Bonus", "Trait, sort ou objet", "Variable",
              f"Vous ne subissez aucun dégât {_label}.", notes=[f"Immunité aux dégâts {_label}"])

_register("metamorphose", "Métamorphose", "🦋", "État", "Sort de niveau 4 (Métamorphose)", "1 heure",
          "Vous êtes transformé en bête de FP inférieur ou égal à votre niveau : toutes vos caractéristiques (y "
          "compris mentales) et vos PV sont ceux de la bête ; vous ne pouvez ni parler ni lancer de sorts. À 0 PV, "
          "vous reprenez votre forme et l'excédent de dégâts s'applique à vos PV normaux.", True,
          notes=["Statistiques de la bête (y compris INT, SAG, CHA)", "Ni sorts ni parole", "Concentration du lanceur"])
_register("avantage_js_poison", "Robustesse contre le poison", "💚", "Aptitude", "Trait racial", "Permanente",
          "Vous avez l'avantage aux jets de sauvegarde contre le poison et l'état empoisonné.",
          notes=["Avantage aux JS contre le poison / l'état empoisonné"])
_register("ascendance_feerique", "Ascendance féerique", "🧚", "Aptitude", "Trait racial", "Permanente",
          "Vous avez l'avantage aux jets de sauvegarde contre l'état charmé, et la magie ne peut pas vous endormir.",
          notes=["Avantage aux JS contre l'état charmé", "Immunisé au sommeil magique"])
_register("passage_sans_trace", "Passage sans trace", "👣", "Bonus", "Sort de niveau 2 (Passage sans trace)",
          "1 heure", "Un voile d'ombres et de silence vous entoure, ainsi que vos alliés à 9 m : +10 aux tests de "
          "Dextérité (Discrétion) ; vous ne laissez aucune trace, sauf par magie.", True,
          notes=["+10 en Discrétion"])
for _key, _nom, _ab in (("force_taureau", "Force du taureau", "Force"), ("grace_chat", "Grâce féline", "Dextérité"),
                        ("endurance_ours", "Endurance de l'ours", "Constitution"),
                        ("ruse_renard", "Ruse du renard", "Intelligence"),
                        ("sagesse_hibou", "Sagesse du hibou", "Sagesse"),
                        ("splendeur_aigle", "Splendeur de l'aigle", "Charisme")):
    _register(_key, _nom, "🌟", "Bonus", "Sort de niveau 2 (Amélioration de caractéristique)", "1 heure",
              f"Vous avez l'avantage aux tests de {_ab}.", True, notes=[f"Avantage aux tests de {_ab}"])
_register("lien_protection", "Lien de protection", "🔗", "Bonus", "Sort de niveau 2 (Lien de protection)", "1 heure",
          "+1 à la CA et aux jets de sauvegarde, résistance à tous les dégâts ; le lanceur subit les mêmes dégâts.",
          ca=1, js=1, resistances=["tous les dégâts"])
_register("antitoxine", "Antitoxine", "💊", "Bonus", "Équipement (Antitoxine) / potion", "1 heure",
          "Avantage aux jets de sauvegarde contre le poison pendant 1 heure.",
          notes=["Avantage aux JS contre le poison"])
_register("ivresse_magique", "Inspiration (Héroïsme)", "🦸", "Bonus", "Potion d'héroïsme", "1 heure",
          "Vous gagnez 10 PV temporaires et êtes sous l'effet du sort Bénédiction pendant 1 heure.",
          attaque="+1d4", js="+1d4")
_register("potion_vitesse", "Potion de vitesse", "⏩", "Bonus", "Potion (effet de Hâte, sans concentration)",
          "1 minute", "Effets de Hâte : vitesse doublée, +2 à la CA, avantage aux JS de Dextérité, une action "
          "supplémentaire limitée (Attaquer une fois, Foncer, Se désengager, Se cacher, Utiliser un objet).",
          ca=2, vitesse_mult=2.0, notes=["Avantage aux JS de Dextérité", "Action supplémentaire limitée"])
_register("potion_escalade", "Potion d'escalade", "🧗", "Bonus", "Potion", "1 heure",
          "Vitesse d'escalade égale à votre vitesse ; avantage aux tests de Force (Athlétisme) pour escalader.",
          notes=["Vitesse d'escalade", "Avantage en Athlétisme (escalade)"])
_register("potion_invulnerabilite", "Invulnérabilité", "💎", "Bonus", "Potion d'invulnérabilité", "1 minute",
          "Résistance à tous les dégâts pendant 1 minute.", resistances=["tous les dégâts"])
_register("potion_forme_gazeuse", "Forme gazeuse", "🌫", "Bonus", "Potion de forme gazeuse", "1 heure",
          "Vous devenez un nuage : vitesse de vol 3 m, résistance aux dégâts non magiques, avantage aux JS de "
          "Force, Dextérité et Constitution ; vous ne pouvez ni attaquer ni lancer de sorts.",
          resistances=["dégâts non magiques"])
_register("potion_clairvoyance", "Clairvoyance", "🔮", "Bonus", "Potion de clairvoyance", "10 minutes",
          "Effet du sort Clairvoyance (sans concentration).", notes=["Capteur invisible à 1,5 km"])
_register("potion_pensees", "Lecture des pensées", "💭", "Bonus", "Potion de lecture des pensées", "1 minute",
          "Effet du sort Détection des pensées (DD 13).", notes=["Lire les pensées de surface"])
_register("potion_souffle", "Souffle enflammé", "🐉", "Bonus", "Potion de souffle enflammé", "1 heure",
          "Action bonus : soufflez du feu sur une cible à 9 m (JS Dex DD 13, 4d6 feu, moitié si réussite), "
          "3 fois maximum.", notes=["3 souffles : 4d6 feu, DD 13"])
_register("potion_amitie_animale", "Amitié avec les animaux", "🐾", "Bonus", "Potion", "1 heure",
          "Vous pouvez lancer Amitié avec les animaux (DD 13) à volonté.")
_register("huile_insaisissable", "Insaisissable", "🫧", "Bonus", "Huile d'insaisissabilité", "8 heures",
          "Effet de Liberté de mouvement ; vous pouvez traverser une ouverture d'au moins 2,5 cm.")
# v54 : derniers consommables qui n'étaient décrits qu'en texte
_register("potion_forme_aqueuse", "Forme aqueuse", "💧", "Bonus", "Potion de forme aqueuse", "10 minutes",
          "Vous devenez un amas d'eau : vitesse de nage 9 m, vous pouvez traverser les espaces étroits, résistance "
          "aux dégâts non magiques, avantage aux JS de Force, Dextérité et Constitution ; vous ne pouvez ni parler, "
          "ni attaquer, ni lancer de sorts, ni activer d'objet magique.", resistances=["dégâts non magiques"],
          notes=["Vitesse de nage 9 m", "Ni parole, ni attaque, ni sort, ni objet magique"])
_register("huile_etheree", "Forme éthérée (huile)", "👻", "Bonus", "Huile éthérée", "1 heure",
          "Effets du sort Forme éthérée : vous passez dans le plan éthéré (frontière éthérée), vous voyez et "
          "entendez le plan d'origine à 18 m, mais n'y affectez rien et rien ne vous y affecte, sauf ce qui "
          "touche le plan éthéré. Vous traversez les objets et créatures du plan d'origine.",
          notes=["Plan éthéré : ni affecté ni affectant le plan d'origine", "Perception limitée à 18 m (en gris)"])
_register("huile_affutage", "Huile d'affûtage", "🔪", "Bonus", "Huile d'affûtage", "1 heure",
          "L'arme tranchante ou perforante enduite (ou 5 munitions) devient magique : +3 aux jets d'attaque et de "
          "dégâts (appliqué automatiquement à l'arme enduite).", notes=["+3 attaque et dégâts (arme enduite)"])
_register("potion_puissance_max", "Puissance maximale", "💥", "Bonus", "Potion de puissance maximale", "1 minute",
          "Le premier sort de dégâts de niveau 4 ou moins lancé dans la minute inflige le maximum sur chaque dé "
          "(appliqué automatiquement au prochain jet de dégâts du sort).",
          notes=["Prochain sort de dégâts (niv. 4 ou moins) : dés au maximum"])
_register("fragments_possibilite", "Fragments de possibilité", "🔮", "Bonus", "Potion de possibilités", "8 heures",
          "Dépensez un fragment lors d'un jet d'attaque, d'un test ou d'un JS pour lancer un d20 de plus et "
          "choisir lequel garder (bouton dans la fenêtre des dés), ou lors d'une attaque contre vous.",
          notes=["Un d20 de plus au choix (bouton « Fragment » des jets)"])
_register("potion_majeste_dragons", "Majesté des dragons", "🐲", "État", "Potion de majesté des dragons", "1 heure",
          "Vous êtes transformé en dragon adulte : vous utilisez ses statistiques (sauf langues, personnalité et "
          "souvenirs), sans Changement de forme, actions légendaires ni de repaire. L'équipement se fond dans la "
          "forme ou tombe au sol.", notes=["Statistiques du dragon adulte (MJ)", "Vol, souffle et immunité de l'espèce",
                                           "Ni actions légendaires ni de repaire"])

# v54 : écaille de la potion de majesté des dragons -> type de dégâts du souffle / immunité
DRAGON_KINDS = {"Rouge": "feu", "Or": "feu", "Airain": "feu", "Bleu": "foudre", "Bronze": "foudre",
                "Vert": "poison", "Noir": "acide", "Cuivre": "acide", "Blanc": "froid", "Argent": "froid",
                "Améthyste": "force", "Cristal": "radiant", "Émeraude": "psychique", "Saphir": "tonnerre",
                "Topaze": "necrotique"}
for _giant, _force in (("des collines", 21), ("des pierres", 23), ("du givre", 23), ("du feu", 25),
                       ("des nuages", 27), ("des tempêtes", 29)):
    _register("potion_force_" + norm(_giant).replace(" ", "_"), f"Force de géant {_giant}", "💪", "Bonus",
              f"Potion de force de géant {_giant}", "1 heure",
              f"Votre valeur de Force devient {_force} pendant 1 heure (sans effet si elle est déjà supérieure).",
              notes=[f"Force {_force}"])

# ------------------------------------------------------------------------------------------------ modificateurs
_ALL_DEX = {"Dextérité": [ADV]}
MECH: dict[str, dict] = {
    # --- états
    "aveugle": {"attaque": [DIS]},
    "effraye": {"attaque": [DIS], "tests": {"*": [DIS]}},
    "empoisonne": {"attaque": [DIS], "tests": {"*": [DIS]}},
    "entrave": {"attaque": [DIS], "js": {"Dextérité": [DIS]}, "vitesse_mult": 0.0},
    "etourdi": {"js": {"Force": [FAIL], "Dextérité": [FAIL]}, "vitesse_mult": 0.0},
    "inconscient": {"js": {"Force": [FAIL], "Dextérité": [FAIL]}, "vitesse_mult": 0.0},
    "paralyse": {"js": {"Force": [FAIL], "Dextérité": [FAIL]}, "vitesse_mult": 0.0},
    "petrifie": {"js": {"Force": [FAIL], "Dextérité": [FAIL]}, "vitesse_mult": 0.0,
                 "resistances": ["tous les dégâts"], "immunites": ["poison"]},
    "epuisement_1": {"tests": {"*": [DIS]}},
    "epuisement_2": {"tests": {"*": [DIS]}, "vitesse_mult": 0.5},
    "epuisement_3": {"tests": {"*": [DIS]}, "vitesse_mult": 0.5, "attaque": [DIS], "js": {"*": [DIS]}},
    "epuisement_4": {"tests": {"*": [DIS]}, "vitesse_mult": 0.5, "attaque": [DIS], "js": {"*": [DIS]},
                     "pv_max_moitie": True},
    "epuisement_5": {"tests": {"*": [DIS]}, "vitesse_mult": 0.0, "attaque": [DIS], "js": {"*": [DIS]},
                     "pv_max_moitie": True},
    # v52 : niveau 6 (mort) — les effets des niveaux 1 à 5 restent (PV maximum toujours divisés par deux)
    "epuisement_6": {"tests": {"*": [DIS]}, "vitesse_mult": 0.0, "attaque": [DIS], "js": {"*": [DIS]},
                     "pv_max_moitie": True},
    "alcoolise": {"tests": {"Dextérité": [DIS], "Sagesse": [DIS]}},
    "malade": {"tests": {"Force": [DIS], "Constitution": [DIS]}},
    "hebete": {"js": {"Dextérité": [DIS]}},
    "affaibli": {"tests": {"Force": [DIS]}, "attaque": [DIS]},
    "peur": {"attaque": [DIS], "tests": {"*": [DIS]}},
    "gele": {"attaque": [DIS], "js": {"Dextérité": [DIS]}, "vitesse_mult": 0.0},
    "toile": {"attaque": [DIS], "js": {"Dextérité": [DIS]}, "vitesse_mult": 0.0},
    "enchevetrement": {"attaque": [DIS], "js": {"Dextérité": [DIS]}, "vitesse_mult": 0.0},
    "immobilisation_personne": {"js": {"Force": [FAIL], "Dextérité": [FAIL]}, "vitesse_mult": 0.0},
    "sommeil": {"js": {"Force": [FAIL], "Dextérité": [FAIL]}, "vitesse_mult": 0.0},
    "malefice_cible": {"tests": {"Force": [DIS]}},
    "rapetissement": {"tests": {"Force": [DIS]}, "js": {"Force": [DIS]}},
    # --- bonus de sorts et d'aptitudes
    "agrandissement": {"tests": {"Force": [ADV]}, "js": {"Force": [ADV]}},
    "benediction": {"attaque": ["+1d4"], "js": {"*": ["+1d4"]}},
    "fleau": {"attaque": ["-1d4"], "js": {"*": ["-1d4"]}},
    "resistance": {"js": {"*": ["+1d4"]}},
    "assistance": {"tests": {"*": ["+1d4"]}},
    "lien_enhardissant": {"notes": True},   # une fois par tour : core/clerc.py ajoute le d4
    "hate": {"ca": 2, "vitesse_mult": 2.0, "js": _ALL_DEX},
    "potion_vitesse": {"ca": 2, "vitesse_mult": 2.0, "js": _ALL_DEX},
    "lenteur": {"ca": -2, "vitesse_mult": 0.5, "js": {"Dextérité": [-2]}},
    "abri_partiel": {"ca": 2, "js": {"Dextérité": [2]}},
    "abri_important": {"ca": 5, "js": {"Dextérité": [5]}},
    "esquive": {"js": _ALL_DEX},
    "defense_patiente": {"js": _ALL_DEX},
    "rage": {"tests": {"Force": [ADV]}, "js": {"Force": [ADV]},
             "resistances": ["contondants", "perforants", "tranchants"]},
    "chant_lame": {"competences": {"Acrobaties": [ADV]}, "vitesse_bonus": 3.0},
    # v55 : capacités de classe posant un état (audit des capacités, lot 2)
    "benediction_escroc": {"competences": {"Discrétion": [ADV]}},
    "benediction_vigilance": {"initiative": [ADV]},
    "legende_vivante": {"tests": {"Charisme": [ADV]}},
    "manoeuvre_elegante": {"competences": {"Acrobaties": [ADV], "Athlétisme": [ADV]}},
    "esprit_ours": {"tests": {"Force": [ADV]}, "js": {"Force": [ADV]}},
    "esprit_faucon": {"competences": {"Perception": [ADV]}},
    "conquerant_invincible": {"resistances": ["tous les dégâts"]},
    "camouflage_rodeur": {"competences": {"Discrétion": [10]}},
    "corps_vide": {"attaque": [ADV], "resistances": ["acide", "contondant", "feu", "foudre", "froid", "nécrotique", "perforant",
                                                     "poison", "psychique", "radiant", "tonnerre", "tranchant"]},   # pas la force
    "linceul_ombre": {"attaque": [ADV]},   # invisibles
    "lumiere_pleine_lune": {"competences": {"Investigation": [ADV], "Perception": [ADV]}},
    "phenomene_croissant": {"resistances": ["tous les dégâts"]},
    "emissaire_paix": {"competences": {"Persuasion": [5]}},
    "athlete_exception": {"competences": {"Acrobaties": [ADV], "Athlétisme": [ADV]}},
    "champion_exalte": {"js": {"Sagesse": [ADV]}},
    "volonte_guetteur": {"js": {"Intelligence": [ADV], "Sagesse": [ADV], "Charisme": [ADV]}},
    "passage_sans_trace": {"competences": {"Discrétion": [10]}},
    "forme_de_geant": {"tests": {"Force": [ADV]}, "vitesse_bonus": 3.0},              # v54 : transformations
    "puissance_geants": {"tests": {"Force": [ADV]}, "js": {"Force": [ADV]}},         # v58 : Chevalier runique
    "rune_givre": {"tests": {"Force": [2], "Constitution": [2]}, "js": {"Force": [2], "Constitution": [2]}},
    "rune_colline": {"resistances": ["contondants", "perforants", "tranchants"]},
    "forme_hybride": {"competences": {"Tromperie": [ADV], "Persuasion": [ADV]}},
    "peau_de_bete": {"ca": 1},
    "pas_rapides": {"vitesse_bonus": 3.0},
    "chasse_sauvage": {"tests": {"Sagesse": [ADV]}},
    "force_taureau": {"tests": {"Force": [ADV]}},
    "grace_chat": {"tests": {"Dextérité": [ADV]}},
    "endurance_ours": {"tests": {"Constitution": [ADV]}},
    "ruse_renard": {"tests": {"Intelligence": [ADV]}},
    "sagesse_hibou": {"tests": {"Sagesse": [ADV]}},
    "splendeur_aigle": {"tests": {"Charisme": [ADV]}},
    "lien_protection": {"ca": 1, "js": {"*": [1]}, "resistances": ["tous les dégâts"]},
    "arme_sacree": {"attaque": ["mod:Charisme"]},
    "aide": {"pv_max": 5},
    "protection_divine": {"ca": 1},
    "defense_carapace": {"ca": 4, "vitesse_mult": 0.0, "js": {"Force": [ADV], "Constitution": [ADV], "Dextérité": [DIS]}},
    "ivresse_magique": {"attaque": ["+1d4"], "js": {"*": ["+1d4"]}},
    "potion_escalade": {"competences": {"Athlétisme": [ADV]}},
    "pic_bras": {"competences": {"Escamotage": [ADV]}},
    "magie_galvanisante": {"attaque": ["+1d3"], "tests": {"*": ["+1d3"]}},   # v53 : Barbare (Magie sauvage)          # v53 : Pics de magie sauvage
    "pic_oeil": {"competences": {"Perception": [ADV]}},
    "pic_yeux_peints": {"competences": {"Perception": [DIS]}},
    "potion_forme_gazeuse": {"js": {"Force": [ADV], "Dextérité": [ADV], "Constitution": [ADV]}},
    "potion_forme_aqueuse": {"js": {"Force": [ADV], "Dextérité": [ADV], "Constitution": [ADV]},
                             "resistances": ["dégâts non magiques"]},
    "potion_invulnerabilite": {"resistances": ["tous les dégâts"]},
    "peau_ecorce": {"ca_min": 16},
    "invisible": {"attaque": [ADV]}, "invisibilite_sort": {"attaque": [ADV]}, "invisibilite_sup": {"attaque": [ADV]},
    "cache": {"attaque": [ADV]}, "voeu_inimitie": {"attaque": [ADV]},
    # v55 : Attaque téméraire — avantage seulement au corps à corps avec la Force (Engine.reckless_advantage)
    "attaque_temeraire": {},
    "aura_protection": {},            # déjà appliquée automatiquement aux JS du paladin (évite un double compte)
}
for _giant, _force in (("des collines", 21), ("des pierres", 23), ("du givre", 23), ("du feu", 25),
                       ("des nuages", 27), ("des tempêtes", 29)):
    MECH["potion_force_" + norm(_giant).replace(" ", "_")] = {"carac_min": {"Force": _force}}
for _k, (_label, _icon) in DAMAGE_TYPES.items():
    MECH[f"resist_{_k}"] = {"resistances": [_label]}
    MECH[f"immun_{_k}"] = {"immunites": [_label]}


for _key, _nom, _icone, _spell, _niv, _duree, _conc, _text, _mods, _m in BS.SPELLS:   # v61 : core/buff_spells.py
    _register(_key, _nom, _icone, "Bonus", "Sort de niveau {} ({})".format(_niv, _spell), _duree, _text, _conc, **_mods)
    if _m:
        MECH[_key] = _m
_register("clignotement_ether", "Plan Éthéré (Clignotement)", "👻", "Bonus", "Clignotement", "Jusqu'au début de votre prochain tour",
          "Vous êtes dans le plan Éthéré : rien ne vous y atteint, et vous ne pouvez agir que sur ce qui s'y trouve.",
          notes=["Hors d'atteinte jusqu'à votre prochain tour"])
_register("celerite_alliee", "Aura de célérité d'un allié", "🏃", "Bonus", "Paladin allié (Serment de Gloire)", "Jusqu'à la fin du tour",
          "Vous avez commencé votre tour près du paladin : +3 m de vitesse jusqu'à la fin du tour.")
_register("zephyr_elan", "Frappe du zéphyr (élan)", "🌪️", "Bonus", "Frappe du zéphyr", "Jusqu'à la fin du tour",
          "Votre vitesse au sol augmente de 9 m jusqu'à la fin de ce tour.", vitesse=9)
_register("esprit_combatif", "Esprit combatif", "🏯", "Bonus", "Guerrier (Samouraï) niv. 3", "Jusqu'à la fin du tour",
          "Avantage à vos jets d'attaque avec une arme jusqu'à la fin du tour.", notes=["Avantage aux attaques d'arme ce tour-ci"])
MECH["celerite_alliee"] = {"vitesse_bonus": 3.0}
MECH["esprit_combatif"] = {"attaque": [ADV]}
TURN_ONLY = ("esprit_combatif", "celerite_alliee", "zephyr_elan")   # finis avec le tour (end_turn)
MECH["zephyr_elan"] = {"vitesse_bonus": 9.0}
for _key in FX.EFFECTS:                                  # v62 : sur l'arme (weapon_stats), pas sur les attaques de sort
    if BS.is_weapon_buff(_key):
        MECH[_key] = {}
_register("danse_irresistible", "Danse irrésistible", "🕺", "Malus", "Sort de niveau 6 (Danse irrésistible d'Otto)", "1 minute",
          "Vous dansez sur place : vitesse 0, désavantage aux jets d'attaque et aux jets de sauvegarde de Dextérité, et les "
          "attaques contre vous ont l'avantage. Une action et un JS de Sagesse réussi y mettent fin.", True,
          vitesse_mult=0.0, attaque=DIS, notes=["Désavantage aux JS de Dextérité", "Attaques contre vous : avantage",
                                                "Action : JS de Sagesse pour s'arrêter"])
MECH["danse_irresistible"] = {"attaque": [DIS], "js": {"Dextérité": [DIS]}, "vitesse_mult": 0.0}
_register("discours_motivant", "Discours motivant", "📣", "Bonus", "Discours (sort de niveau 3)", "1 heure",
          "Avantage aux jets de sauvegarde de Sagesse tant qu'il vous reste des PV temporaires du sort. Si une attaque vous "
          "touche, vous avez l'avantage à votre prochain jet d'attaque (à cocher).", False,
          notes=["Avantage aux JS de Sagesse"])
MECH["discours_motivant"] = {"js": {"Sagesse": [ADV]}}
for _key in ("potion_forme_gazeuse", "potion_forme_aqueuse"):   # « dégâts non magiques » ne correspondait à aucun type
    MECH[_key]["resistances"] = list(BS.NON_MAGIC)
FX.EFFECTS["potion_forme_gazeuse"]["mods"]["vol"] = 3
FX.EFFECTS["potion_forme_aqueuse"]["mods"]["nage"] = 9


def _generic(key: str) -> dict:
    """Interprétation des « mods » génériques d'un effet sans entrée MECH."""
    m = FX.EFFECTS.get(key, {}).get("mods") or {}
    out: dict = {}
    for k in ("ca", "vitesse_mult", "vitesse_bonus"):
        if k in m:
            out[k] = m[k]
    if m.get("attaque") not in (None, "", 0):
        out["attaque"] = [m["attaque"]]
    if m.get("js") not in (None, "", 0):
        out["js"] = {"*": [m["js"]]}
    if m.get("tests") not in (None, "", 0):
        out["tests"] = {"*": [m["tests"]]}
    if m.get("resistances"):
        out["resistances"] = list(m["resistances"])
    if m.get("immunites"):                               # v53 : immunités aux dégâts des formes (avatars…)
        out["immunites"] = list(m["immunites"])
    return out


def mech(key: str) -> dict:
    return MECH[key] if key in MECH else _generic(key)


# ------------------------------------------------------------------------------------------------ potions
POTION_RULES = [   # (fragment de nom normalisé, action) — l'ordre compte
    # v54 : consommables autrefois narratifs
    ("forme aqueuse", ("effet", "potion_forme_aqueuse")), ("huile etheree", ("effet", "huile_etheree")),
    ("affutage", ("affutage", None)), ("puissance maximale", ("effet", "potion_puissance_max")),
    ("possibilites", ("possibilites", None)), ("majeste des dragons", ("dragon", None)),
    ("jouvence", ("jouvence", None)), ("longevite", ("jouvence", None)),
    ("manuel d'exercices physiques", ("livre", "Force")), ("manuel de vitalite", ("livre", "Constitution")),
    ("manuel de vivacite", ("livre", "Dextérité")), ("traite d'autorite et d'influence", ("livre", "Charisme")),
    ("traite de comprehension", ("livre", "Sagesse")), ("traite de perspicacite", ("livre", "Intelligence")),
    ("guerison supreme", ("soin", "10d4+20")), ("guerison superieure", ("soin", "8d4+8")),
    ("guerison majeure", ("soin", "4d4+4")), ("guerison", ("soin", "2d4+2")),
    # v53 : noms « Potion de soins … » (traduction 2024, objets saisis à la main)
    ("soins suprem", ("soin", "10d4+20")), ("soins superieur", ("soin", "8d4+8")), ("soins major", ("soin", "4d4+4")),
    ("soins majeur", ("soin", "4d4+4")), ("potion de soins", ("soin", "2d4+2")),
    ("force de geant", ("force", None)), ("vitesse", ("effet", "potion_vitesse")),
    ("vitalite", ("purge", ["empoisonne", "malade", "epuisement_1", "epuisement_2", "epuisement_3", "epuisement_4",
                            "epuisement_5"])),
    ("antitox", ("antidote", None)), ("antidote", ("antidote", None)),
    ("sante", ("purge", ["empoisonne", "malade", "aveugle", "assourdi", "paralyse"])),
    ("heroisme", ("heroisme", None)), ("agrandissement", ("effet", "agrandissement")),
    ("croissance", ("effet", "agrandissement")), ("diminution", ("effet", "rapetissement")),
    ("invisibilite", ("effet", "invisibilite_sort")), ("vol", ("effet", "vol")),
    ("respiration aquatique", ("effet", "respiration_aquatique")), ("escalade", ("effet", "potion_escalade")),
    ("invulnerabilite", ("effet", "potion_invulnerabilite")), ("forme gazeuse", ("effet", "potion_forme_gazeuse")),
    ("clairvoyance", ("effet", "potion_clairvoyance")), ("lecture des pensees", ("effet", "potion_pensees")),
    ("souffle enflamme", ("effet", "potion_souffle")), ("amitie avec les animaux", ("effet", "potion_amitie_animale")),
    ("insaisissabilite", ("effet", "huile_insaisissable")), ("resistance", ("resistance", None)),
    ("poison", ("poison", None)), ("amour", ("effet", "charme")),
]


def is_consumable(name: str) -> bool:
    n = norm(name)
    return n.startswith(("potion", "philtre", "elixir", "huile", "antitox")) or "antidote" in n or \
        n.startswith(BOOKS)                                # v54 : manuels et traités (+2 à une caractéristique)


BOOKS = ("manuel d'exercices physiques", "manuel de vitalite", "manuel de vivacite",
         "traite d'autorite et d'influence", "traite de comprehension", "traite de perspicacite")


def potion_action(name: str):
    n = norm(name)
    for frag, action in POTION_RULES:
        if frag in n:
            return action
    return ("narratif", None)


# ------------------------------------------------------------------------------------------------ traits innés
_RES_RX = re.compile(r"r[ée]sistan(?:ce|t)e?s?\s+(?:aux|au|à|a)\s+(?:d[ée]g[âa]ts\s+)?([^.;]*?)(?:,\s+(?:et\s+)?(?:l'|la\s|vous|mais)|[.;]|$)",
                     re.I)
_IMM_RX = re.compile(r"immunis[ée]e?s?\s+(?:contre|aux?)(?:(?!r[ée]sistan|avez|,)[^.;])*?d[ée]g[âa]ts\s+([^,.;]*)",
                     re.I)
_IMM_POISON_RX = re.compile(r"immunis[ée]e?s?\s+(?:contre|aux?)\s+(?:les\s+maladies\s+(?:et|ainsi que)\s+)?(?:le|au|les)?\s*poisons?",
                            re.I)
_FEY_RX = re.compile(r"avantage aux jets de sauvegarde (?:contre|pour (?:éviter|eviter)[^.]*?) (?:le charme|l'[ée]tat "
                     r"charm)|avantage contre le charme", re.I)
_POISON_SAVE_RX = re.compile(r"avantage aux jets de sauvegarde contre (?:le poison|l'[ée]tat empoisonn)", re.I)


def damage_types_in(text: str) -> list[str]:
    n = norm(text)
    if "type de degats" in n or "au choix" in n or "sauf" in n or "tous les" in n or "votre element" in n:
        return []
    return [key for stem, key in _TYPE_STEMS if re.search(r"\b" + stem, n)]


def innate_from_text(text: str) -> list[str]:
    """Clés d'effets permanents décrits par un trait (résistances, immunités, robustesse au poison)."""
    out = []
    for m in _RES_RX.finditer(text):
        out += [f"resist_{t}" for t in damage_types_in(m.group(1))]
    for m in _IMM_RX.finditer(text):
        out += [f"immun_{t}" for t in damage_types_in(m.group(1))]
    if _IMM_POISON_RX.search(text):
        out.append("immun_poison")
    if _POISON_SAVE_RX.search(text):
        out.append("avantage_js_poison")
    if _FEY_RX.search(text) and re.search(r"endormir|sommeil", text, re.I):
        out.append("ascendance_feerique")               # Ascendance féerique (elfes, demi-elfes)
    return list(dict.fromkeys(out))


# ------------------------------------------------------------------------------------------------ calculs
def value_of(val, mods: dict) -> tuple[int, str]:
    """(bonus numérique, dé éventuel) d'une valeur de modificateur."""
    if isinstance(val, bool):
        return 0, ""
    if isinstance(val, int):
        return val, ""
    if isinstance(val, str) and val.startswith("mod:"):
        return max(1, int(mods.get(val[4:], 0))), ""
    if isinstance(val, str) and re.fullmatch(r"[+-]\d+d\d+", val.replace(" ", "")):
        return 0, val.replace(" ", "")
    return 0, ""


def collect(entries: list[tuple[str, list]], mods: dict) -> dict:
    """
    Agrège des valeurs [(source, [val...])] : {bonus, des, avantage, desavantage, echec, detail}
    detail : [(libellé, texte de la valeur)] pour les infobulles « style Pathfinder ».
    """
    res = {"bonus": 0, "des": [], "avantage": [], "desavantage": [], "echec": [], "detail": []}
    for source, values in entries:
        for v in values:
            if v == ADV:
                res["avantage"].append(source)
            elif v == DIS:
                res["desavantage"].append(source)
            elif v == FAIL:
                res["echec"].append(source)
            else:
                n, dice = value_of(v, mods)
                if n:
                    res["bonus"] += n
                    res["detail"].append((source, "{:+d}".format(n)))
                if dice:
                    res["des"].append(dice)
                    res["detail"].append((source, dice))
    return res


def adv_state(res: dict) -> str:
    """« avantage », « désavantage », « échec » ou '' (avantage et désavantage s'annulent — PHB)."""
    if res["echec"]:
        return FAIL
    if res["avantage"] and res["desavantage"]:
        return ""
    return ADV if res["avantage"] else DIS if res["desavantage"] else ""


ABILITY_SET = set(ABILITIES)


def mech_lines(key: str) -> list[str]:
    """Impact mécanique lisible d'un effet (affiché dans les infobulles de la barre d'états)."""
    m, out = mech(key), []
    if m.get("ca"):
        out.append("CA {:+d}".format(m["ca"]))
    if m.get("ca_min"):
        out.append("CA minimale {}".format(m["ca_min"]))
    for ab, v in m.get("carac", {}).items():
        out.append("{} {:+d}".format(ab, v))
    for ab, v in m.get("carac_min", {}).items():
        out.append("{} portée à {}".format(ab, v))
    if "vitesse_mult" in m:
        out.append("Vitesse 0" if m["vitesse_mult"] == 0 else "Vitesse ×{:g}".format(m["vitesse_mult"]))
    if m.get("vitesse_bonus"):
        out.append("Vitesse {:+g} m".format(m["vitesse_bonus"]))

    def fmt(vals):
        return ", ".join("{:+d}".format(v) if isinstance(v, int) else
                         ("+ mod. " + v[4:]) if str(v).startswith("mod:") else str(v) for v in vals)
    if m.get("attaque"):
        out.append("Jets d'attaque : " + fmt(m["attaque"]))
    for label, field in (("Jets de sauvegarde", "js"), ("Tests", "tests")):
        for ab, vals in m.get(field, {}).items():
            out.append("{}{} : {}".format(label, "" if ab == "*" else " de " + ab, fmt(vals)))
    for skill, vals in m.get("competences", {}).items():
        out.append("{} : {}".format(skill, fmt(vals)))
    if m.get("resistances"):
        out.append("Résistance : " + ", ".join(m["resistances"]))
    if m.get("immunites"):
        out.append("Immunité : " + ", ".join(m["immunites"]))
    if m.get("pv_max"):
        out.append("PV max {:+d}".format(m["pv_max"]))
    if m.get("pv_max_moitie"):
        out.append("PV max divisés par deux")
    return out


# ------------------------------------------------------------------------------------------------ objets équipés
ITEM_MECH = [   # (fragment de nom normalisé, modificateur) — objets équipés (et harmonisés si nécessaire)
    ("ceinturon de force de geant des collines", {"carac_min": {"Force": 21}}),
    ("ceinturon de force de geant des pierres", {"carac_min": {"Force": 23}}),
    ("ceinturon de force de geant du givre", {"carac_min": {"Force": 23}}),
    ("ceinturon de force de geant du feu", {"carac_min": {"Force": 25}}),
    ("ceinturon de force de geant des nuages", {"carac_min": {"Force": 27}}),
    ("ceinturon de force de geant des tempetes", {"carac_min": {"Force": 29}}),
    ("ceinturon de force de geant (givre ou pierres)", {"carac_min": {"Force": 23}}),
    ("gantelets de puissance d'ogre", {"carac_min": {"Force": 19}}),
    ("bandeau d'intelligence", {"carac_min": {"Intelligence": 19}}),
    ("amulette de sante", {"carac_min": {"Constitution": 19}}),
    ("amulette de bonne sante", {"carac_min": {"Constitution": 19}}),
    ("ceinturon des nains", {"carac": {"Constitution": 2}}),     # non-nain : poison, vision (item_passives)
    ("hache des seigneurs nains", {"carac": {"Constitution": 2}}),   # « fonctionne comme un ceinturon des nains »
    ("oeuf de gruog petrifie", {"resistances": ["poison"]}),     # lanceur de sorts harmonisé (condition du lien)
    ("bottes elfiques", {"competences": {"Discrétion": [ADV]}}),
    ("cape elfique", {"competences": {"Discrétion": [ADV]}}),
    ("pierre de ioun (force)", {"carac": {"Force": 2}}),
    ("pierre de ioun (agilite)", {"carac": {"Dextérité": 2}}),
    ("pierre de ioun (vigueur)", {"carac": {"Constitution": 2}}),
    ("pierre de ioun (intellect)", {"carac": {"Intelligence": 2}}),
    ("pierre de ioun (intuition)", {"carac": {"Sagesse": 2}}),
    ("pierre de ioun (dirigeant)", {"carac": {"Charisme": 2}}),
    ("pierre de ioun (commandement)", {"carac": {"Charisme": 2}}),
    ("main de vecna", {"carac_min": {"Force": 20}}),
]


def item_mech(name: str) -> dict:
    n = norm(name)
    return next((m for frag, m in ITEM_MECH if n.startswith(frag)), {})


# ------------------------------------------------------------------------------------------------ sorts -> effets
SPELL_ALIASES = {"armure_mage": "Armure de mage", "agrandissement": "Agrandissement/Rapetissement",
                 "rapetissement": "Agrandissement/Rapetissement",
                 "vision_veritable": "Vision suprême"}
PERSONAL_BUFFS = {"passage sans trace", "gourdin magique", "coup au but"}           # sorts de zone centrés sur le lanceur : appliqués d'office
# Nombre de créatures qu'un sort de buff peut viser : {nom normalisé: (base, niveau d'emplacement au-delà duquel
# chaque niveau ajoute une cible (0 = jamais), même règle en 2024 seulement)}. Absent : une seule créature.
BUFF_TARGETS = {
    "aide": (3, 0, 0),
    "benediction": (3, 1, 1),
    "heroisme": (1, 1, 1),
    "grande foulee": (1, 1, 1),
    "amelioration de caracteristique": (1, 2, 2),
    "invisibilite": (1, 2, 2),
    "vol": (1, 3, 3),
    "respiration aquatique": (10, 0, 0),
    "feuille morte": (5, 0, 0),
    "saut": (1, 0, 1),
    "pattes d'araignee": (1, 0, 2),
    "liberte de mouvement": (1, 0, 4),
    **BS.TARGETS,
}


def spell_buffs(db) -> dict:
    """{nom normalisé du sort: [clés d'effets bénéfiques (catégories Bonus / Aura)]} pour la bibliothèque."""
    out: dict = {}
    for key, e in FX.EFFECTS.items():
        if e["categorie"] not in ("Bonus", "Aura") and key not in SPELL_ALIASES:   # v53 : Rapetissement (sur soi)
            continue
        if key in BS.REPLACED:
            continue
        name = SPELL_ALIASES.get(key)
        if not name:
            m = re.match(r"(?:Sort de niveau \d+|Tour de magie) \((.+)\)", e.get("source", ""))
            name = m.group(1) if m else ""
        spell = db.find_spell(name) if name else None
        if spell:
            from .rules import spell_key
            out.setdefault(spell_key(spell["nom"]), []).append(key)   # v53 : même clé pour « … (2024) »
    return out
