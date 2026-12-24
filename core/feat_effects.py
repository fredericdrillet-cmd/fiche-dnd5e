"""
Effets calculés des dons (v52) — 2014 et 2024, logique pure mélangée à Engine.

Un don choisi (emplacement d'amélioration, don d'origine de l'historique 2024, don du MJ) applique ici tout ce que la
fiche sait calculer : valeurs passives (initiative, vitesse, PV, CA…), maîtrises (armures, armes, compétences,
expertise, outils, jets de sauvegarde), résistances, sorts accordés (toujours préparés, 1 lancer gratuit par repos
long), compteurs (points de chance…), tuiles d'action (Faveur de récupération, Figure de proue…), plafond de 30 des
Faveurs épiques. Ce qui demande un choix du joueur (compétences, liste de sorts, sorts, résistances) passe par
`feat_option_sets()` : un sélecteur par choix dans l'onglet Progression, compté dans les choix manquants.

Les dons sont retrouvés par leur nom de base (« Robuste (2024) » → « robuste ») et leur édition : la version 2014 et
la version 2024 d'un même don ont chacune leur entrée quand leurs effets diffèrent.
"""
from __future__ import annotations

import re
from typing import Optional

from . import rules as R
from .rules import ABILITIES, norm

DAMAGE_TYPES_BOON = ["acide", "froid", "feu", "foudre", "nécrotique", "poison", "psychique", "radiant", "tonnerre"]
INIT_LISTS_2014 = {"Barde": "Charisme", "Clerc": "Sagesse", "Druide": "Sagesse", "Ensorceleur": "Charisme",
                   "Occultiste": "Charisme", "Magicien": "Intelligence"}
INIT_LISTS_2024 = ["Clerc", "Druide", "Magicien"]
MENTAL = ["Intelligence", "Sagesse", "Charisme"]
# v58 — runes du don Façonneur de runes (Bigby) : nuage, mort, dragon, ennemi, feu, ami, givre, colline, voyage, roi,
# montagne, pierre, tempête
RUNE_SPELLS = ["Nappe de brouillard", "Blessure", "Orbe chromatique", "Déguisement", "Mains brûlantes",
               "Communication avec les animaux", "Armure d'Agathys", "Baies nourricières", "Grande foulée", "Injonction",
               "Enchevêtrement", "Sanctuaire", "Vague tonnante"]


def feat_base(name: str) -> str:
    return norm(re.sub(r"\s*\((?:2024|2014)\)\s*$", "", name or ""))


def _skills(*names):
    return {"kind": "competence", "options": list(names)}


def _power(uses, recover: str, kind: str, description: str, **extra) -> dict:
    """Pouvoir à usage limité d'un don (tuile + compteur) ; uses : nombre, « prof » ou « mod:<carac> »."""
    return dict({"uses": uses, "recover": recover, "type": kind, "description": description}, **extra)


# ------------------------------------------------------------------ registre
# clé : (nom de base, édition) ; édition None = les deux éditions.
# champs : init (int | "prof"), vitesse (m), pv_niveau, pv_max, pp (perception passive), carac (liste des
# caractéristiques au choix si les données n'en donnent pas), js_carac (maîtrise du JS de la carac. choisie),
# armures / armes (maîtrises), outils (fixes), choix (liste de choix), sorts (fixes), tracker, actions,
# maitrise_armes (+n bottes d'arme), cap30, concentration, reaction, mains_nues (dé), lourde_maitrise,
# dex_inter (Dex max des armures intermédiaires), vision_veritable, vision_aveugle, mort_avantage, dernier_rempart,
# competences_toutes.
REG: dict[tuple, dict] = {
    # --- dons d'origine 2024 et dons 2014 au même effet
    ("vigilant", None): {"init": "prof"},
    ("alerte", 2014): {"init": 5},
    ("robuste", None): {"pv_niveau": 2},
    ("mobile", None): {"vitesse": 3},
    ("observateur", 2014): {"pp": 5},
    ("chanceux", 2014): {"tracker": ("chance", "Points de chance", 3, "repos long",
                                     "Dépensez un point : lancez un d20 de plus et choisissez le résultat")},
    ("chanceux", 2024): {"tracker": ("chance", "Points de chance", "prof", "repos long",
                                     "Dépensez un point : avantage à un test de d20, ou désavantage à une attaque "
                                     "contre vous")},
    ("doue", None): {"choix": [{"id": "maitrises", "label": "compétences ou outils", "n": 3, "kind": "comp_outil"}]},
    ("initie a la magie", 2014): {"init_magie": 2014},
    ("initie a la magie", 2024): {"init_magie": 2024},
    ("bagarreur de tavernes", 2014): {"mains_nues": 4},         # v54 : frappe à mains nues d4
    ("bagarreur de tavernes", 2024): {"mains_nues": 4},
    ("faconneur", 2024): {"choix": [{"id": "outils", "label": "outils d'artisan", "n": 3, "kind": "outil_artisan"}]},
    ("musicien", 2024): {"choix": [{"id": "instruments", "label": "instruments de musique", "n": 3,
                                    "kind": "instrument"}]},
    # --- dons généraux
    ("resilient", None): {"carac": list(ABILITIES), "js_carac": True},
    ("resistant", None): {"js_carac": True},
    ("observateur", 2024): {"choix": [dict(_skills("Perspicacité", "Investigation", "Perception"), id="competence",
                                           label="compétence (maîtrise, ou expertise si déjà maîtrisée)", n=1,
                                           mode="pe")]},
    ("esprit affute", 2024): {"choix": [dict(_skills("Arcanes", "Histoire", "Investigation", "Nature", "Religion"),
                                             id="competence", label="compétence (maîtrise, ou expertise si déjà "
                                                                    "maîtrisée)", n=1, mode="pe")]},
    ("discret", 2024): {"vision_aveugle": 3},
    ("expert", 2024): {"choix": [{"id": "competence", "label": "compétence maîtrisée", "n": 1, "kind": "competence"},
                                 {"id": "expertise", "label": "expertise", "n": 1, "kind": "competence",
                                  "mode": "expertise"}]},
    ("formation aux armes de guerre", None): {"armes": ["Armes de guerre"]},
    ("protection legere", None): {"armures": ["Armures légères"]},
    ("protection intermediaire", None): {"armures": ["Armures intermédiaires", "Boucliers"]},
    ("protection lourde", None): {"armures": ["Armures lourdes"]},
    ("maitre des armures intermediaires", None): {"dex_inter": 3},
    ("maitre d'armes", 2024): {"maitrise_armes": 1},
    ("mage de guerre", None): {"concentration": True},
    ("lanceur de sorts", 2014): {"concentration": True},           # War Caster 2014 (nom des données)
    ("gaillard", 2024): {"mort_avantage": True, "actions": ["recuperation_rapide"]},
    ("cogneur lourd", 2024): {"lourde_maitrise": True},
    ("chef cuisinier", None): {"outils": ["Ustensiles de cuisinier"]},
    ("empoisonneur", None): {"outils": ["Matériel d’empoisonneur"]},
    ("figure de proue", None): {"actions": ["performance"], "tracker": (
        "figure_proue", "Figure de proue", 1, "repos court", "PV temporaires après un repos court ou long")},
    ("duelliste defensif", None): {"reaction": ("🤺", "Une attaque au corps à corps vous touche alors que vous maniez "
                                                "une arme de finesse.", "Ajoutez votre bonus de maîtrise à votre CA "
                                                "contre cette attaque (et les suivantes du round en 2024).")},
    ("telekinesiste", None): {"sorts": [("Main de mage", "À volonté")]},
    ("telepathe", None): {"sorts": [("Détection des pensées", "libre")]},
    ("affinite feerique", 2024): {"sorts": [("Foulée brumeuse", "libre")],
                                  "choix": [{"id": "sort", "label": "sort de niveau 1 (divination ou enchantement)",
                                             "n": 1, "kind": "sort", "niveau": 1,
                                             "ecoles": ["Divination", "Enchantement"]}]},
    ("emissaire des fees", 2014): {"sorts": [("Foulée brumeuse", "libre")],
                                   "choix": [{"id": "sort", "label": "sort de niveau 1 (divination ou enchantement)",
                                              "n": 1, "kind": "sort", "niveau": 1,
                                              "ecoles": ["Divination", "Enchantement"]}]},
    ("affame de magie", 2014): {"sorts": [("Foulée brumeuse", "libre")],
                                "choix": [{"id": "sort", "label": "sort de niveau 1 (divination ou enchantement)",
                                           "n": 1, "kind": "sort", "niveau": 1,
                                           "ecoles": ["Divination", "Enchantement"]}]},   # v58 : Fey Touched (Tasha)
    # --- v58 (vérification des règles) : dons de 2014 dont les effets n'étaient pas calculés
    ("prodigieusement doue", 2014): {"choix": [      # Skill Expert
        {"id": "competence", "label": "compétence maîtrisée", "n": 1, "kind": "competence"},
        {"id": "expertise", "label": "expertise", "n": 1, "kind": "competence", "mode": "expertise"}]},
    ("artisan des arcanes", 2014): {"carac_sorts": "Intelligence", "choix": [      # Artificer Initiate
        {"id": "mineur", "label": "tour de magie d'artificier", "n": 1, "kind": "sort", "niveau": 0,
         "liste": "Artificier"},
        {"id": "sort1", "label": "sort de niveau 1 d'artificier", "n": 1, "kind": "sort", "niveau": 1,
         "liste": "Artificier"},
        {"id": "outil", "label": "outils d'artisan", "n": 1, "kind": "outil_artisan"}]},
    ("marque aberrante", 2014): {"carac_sorts": "Constitution", "choix": [      # Aberrant Dragonmark
        {"id": "mineur", "label": "tour de magie d'ensorceleur", "n": 1, "kind": "sort", "niveau": 0,
         "liste": "Ensorceleur"},
        {"id": "sort1", "label": "sort de niveau 1 d'ensorceleur", "n": 1, "kind": "sort", "niveau": 1,
         "liste": "Ensorceleur", "usage": "libre court"}]},
    ("faconneur de runes", 2014): {"carac_sorts": "choix", "sorts": [("Compréhension des langues", "libre")], "choix": [
        {"id": "carac", "label": "caractéristique d'incantation", "n": 1, "kind": "liste", "options": MENTAL},
        {"id": "runes", "label": "runes connues (sort de la rune)", "n": "demi_prof", "kind": "sort", "niveau": 1,
         "noms": [norm(x) for x in RUNE_SPELLS]}]},
    ("percheur", 2014): {"carac_sorts": "liste", "choix": [      # Spell Sniper
        {"id": "liste", "label": "liste de sorts", "n": 1, "kind": "liste", "options": list(INIT_LISTS_2014)},
        {"id": "mineur", "label": "tour de magie avec jet d'attaque", "n": 1, "kind": "sort", "niveau": 0,
         "liste_de": "liste", "attaque": True}]},
    ("ritualiste", 2014): {"carac_sorts": "liste", "choix": [      # Ritual Caster
        {"id": "liste", "label": "liste de sorts", "n": 1, "kind": "liste", "options": list(INIT_LISTS_2014)},
        {"id": "rituels", "label": "rituels de niveau 1 du livre", "n": 2, "kind": "sort", "niveau": 1,
         "liste_de": "liste", "rituel": True, "usage": "Rituel (livre de rituels)"}]},
    ("maitre d'armes", 2014): {"choix": [{"id": "armes", "label": "armes maîtrisées", "n": 4, "kind": "arme"}]},
    ("amateur d'armes a feu", 2014): {"armes": ["Pistolet", "Mousquet"]},
    ("maitre des poisons", 2014): {"outils": ["Matériel d’empoisonneur"]},      # Poisoner
    ("cuir de dragon", 2014): {"mains_nues": 4},      # la CA 13 + Dex est lue dans le texte (core/passives.py)
    ("initie au combat", 2014): {"style": 1},
    ("adepte martial", 2014): {"manoeuvres": 2},
    ("adepte de metamagie", 2014): {"metamagie": 2},
    ("vigueur naine", 2014): {"actions": ["vigueur_naine"]},
    ("peur du dragon", 2014): {"actions": ["peur_dragon"]},
    ("soigneur", None): {"actions": ["soigneur"]},
    ("faveur des ombres", 2024): {"sorts": [("Invisibilité", "libre")],
                                  "choix": [{"id": "sort", "label": "sort de niveau 1 (illusion ou nécromancie)",
                                             "n": 1, "kind": "sort", "niveau": 1, "ecoles": ["Illusion", "Nécromancie"]}]},
    ("adepte des ombres", 2014): {"sorts": [("Invisibilité", "libre")],
                                  "choix": [{"id": "sort", "label": "sort de niveau 1 (illusion ou nécromancie)",
                                             "n": 1, "kind": "sort", "niveau": 1, "ecoles": ["Illusion", "Nécromancie"]}]},
    ("haute magie drow", 2014): {"sorts": [("Détection de la magie", "À volonté"), ("Lévitation", "libre"),
                                           ("Dissipation de la magie", "libre")], "carac_sorts": "Charisme"},
    ("teleportation feerique", 2014): {"sorts": [("Foulée brumeuse", "libre court")], "carac_sorts": "Intelligence"},
    # --- Faveurs épiques (2024) : +1 jusqu'à 30, puis l'effet propre
    ("faveur de competence", 2024): {"competences_toutes": True,
                                     "choix": [{"id": "expertise", "label": "expertise", "n": 1, "kind": "competence",
                                                "mode": "expertise"}]},
    ("faveur de recuperation", 2024): {"dernier_rempart": True, "actions": ["vitalite"],
                                       "tracker": ("vitalite", "Récupérer la vitalité (d10)", 10, "repos long",
                                                   "Réserve de dix d10 : par une action bonus, lancez-en et regagnez "
                                                   "autant de PV")},
    ("faveur de resistance aux energies", 2024): {"choix": [{"id": "resistances", "label": "résistances", "n": 2,
                                                             "kind": "liste", "options": DAMAGE_TYPES_BOON}]},
    ("faveur de vigueur", 2024): {"pv_max": 40},
    ("faveur de haute magie", 2014): {"emplacement_9": True},
    ("arme de nyx", 2014): {"pouvoir": {"uses": 1, "recover": "repos long", "type": "Action bonus", "effet": "arme_de_nyx",
                                        "description": "Pendant 1 minute, l'arme que vous tenez inflige 1d8 dégâts "
                                        "radiants supplémentaires quand elle touche (nécrotiques pour Érébos, foudre "
                                        "pour Kéranos, feu pour Purphoros). Une fois par repos long."}},
    ("faveur de memoire des sorts", 2024): {"memoire_sorts": True},
    ("faveur de vitesse", 2024): {"vitesse": 9},
    ("faveur de vision veritable", 2024): {"vision_veritable": 18},
    ("faveur du destin", 2024): {"actions": ["destin"], "tracker": (
        "faveur_destin", "Faveur du destin", 1, "repos court", "2d4 en bonus ou en malus à un test de d20 — revient à "
        "l'initiative ou au repos court ou long")},
    # --- v54 : dons officiels 2014 sans effet calculé jusque-là (textes officiels, RAPPORT_v54 §14)
    ("trapu mais agile", 2014): {"vitesse": 1.5, "choix": [dict(_skills("Acrobaties", "Athlétisme"), id="competence",
                                                                 label="compétence maîtrisée", n=1)]},
    ("constitution infernale", 2014): {"mods": {"resistances": ["froid", "poison"]},
                                       "note_js": "Avantage aux JS contre le poison"},
    ("prodige", 2014): {"choix": [{"id": "competence", "label": "compétence maîtrisée", "n": 1, "kind": "competence"},
                                  {"id": "outil", "label": "outil maîtrisé", "n": 1, "kind": "outil"},
                                  {"id": "expertise", "label": "expertise (compétence maîtrisée)", "n": 1,
                                   "kind": "competence", "mode": "pe"}]},
    ("deuxieme chance", 2014): {"pouvoir": _power(1, "repos court", "Réaction", "Quand une créature que vous voyez "
                                                  "vous touche : elle refait son jet d'attaque. Revient à l'initiative "
                                                  "ou au repos court ou long.")},
    ("effacement", 2014): {"pouvoir": _power(1, "repos court", "Réaction", "Juste après avoir subi des dégâts : "
                                             "invisible jusqu'à la fin de votre prochain tour (ou jusqu'à ce que vous "
                                             "attaquiez, infligiez des dégâts ou imposiez un JS).",
                                             effet="invisibilite_sort", etat_rounds=2)},
    ("devot de keranos", 2014): {"pouvoir": _power("mod:Intelligence", "repos long", "Spécial", "Une fois par tour, quand "
                                                   "vous touchez avec une arme : 1d6 dégâts de foudre supplémentaires.",
                                                   degats="1d6", type_degats="foudre")},
    ("tueur de mages", 2024): {"pouvoir": _power(1, "repos court", "Spécial", "Esprit gardé : vous venez de rater un JS "
                                                 "d'Intelligence, de Sagesse ou de Charisme : il est réussi à la place "
                                                 "(dites-le au MJ).")},
    ("fureur orc", 2014): {"pouvoir": _power(1, "repos court", "Spécial", "Quand une attaque d'arme courante ou de "
                                             "guerre touche : relancez un dé de dégâts de l'arme et ajoutez-le. Après "
                                             "Acharnement : attaque d'arme par une réaction.")},
    ("magie des elfes sylvestres", 2014): {"sorts": [("Grande foulée", "libre"), ("Passage sans trace", "libre")],
                                           "carac_sorts": "Sagesse",
                                           "choix": [{"id": "mineur", "label": "tour de magie de druide", "n": 1,
                                                      "kind": "sort", "niveau": 0, "liste": "Druide"}]},
    ("magie svirfneblin", 2014): {"sorts": [("Antidétection", "À volonté"), ("Cécité/Surdité", "libre"),
                                            ("Flou", "libre"), ("Déguisement", "libre")],
                                  "carac_sorts": "Intelligence"},
    ("don des dragons metalliques", 2014): {
        "sorts": [("Soins", "libre")], "carac_sorts": "choix",
        "choix": [{"id": "carac", "label": "caractéristique d'incantation", "n": 1, "kind": "liste", "options": MENTAL}],
        "pouvoir": _power("prof", "repos long", "Réaction", "Ailes protectrices : vous ou une créature à 1,50 m êtes "
                          "touché par une attaque — bonus à la CA égal à votre bonus de maîtrise contre ce jet.")},
    ("don des dragons chromatiques", 2014): {"pouvoirs": [
        _power(1, "repos long", "Action bonus", "Imprégnation chromatique : pendant 1 minute, une arme courante ou de "
               "guerre inflige 1d4 dégâts supplémentaires (acide, froid, feu, foudre ou poison)."),
        _power("prof", "repos long", "Réaction", "Résistance réactive : résistance contre une occurrence de dégâts "
               "d'acide, de froid, de feu, de foudre ou de poison.", nom="Résistance réactive")]},
    ("don des dragons diamantins", 2014): {"pouvoir": _power(
        "prof", "repos long", "Réaction", "Représailles télékinésiques : la créature à 3 m qui vous a blessé fait un JS "
        "de Force — 2d8 dégâts de force et repoussée de 3 m (moitié et pas repoussée sur une réussite).", js=True,
        jet="degats", degats="2d8", type_degats="force", save=("Force", "moitie", "repoussée de 3 m"))},
    ("adresse du geant des pierres", 2014): {"vision_noir_plus": 18, "pouvoir": _power(
        "prof", "repos long", "Action bonus", "Lancer de pierre : attaque de sort à distance (18 m), 1d10 dégâts de "
        "force, puis JS de Force ou la cible tombe à terre.", jet="degats", degats="1d10")},
    ("braises du geant du feu", 2014): {"mods": {"resistances": ["feu"]}, "pouvoir": _power(
        "prof", "repos long", "Spécial", "Ignition incandescente : à la place d'une attaque, sphère de 4,50 m — JS de "
        "Dextérité, 1d8 + maîtrise dégâts de feu et aveuglé (moitié sur une réussite). Une fois par tour.", js=True,
        jet="degats", degats="1d8+PROF", type_degats="feu",
        save=("Dextérité", "moitie", "aveuglée jusqu'au début de votre prochain tour"))},
    ("fureur du geant du givre", 2014): {"mods": {"resistances": ["froid"]}, "pouvoir": _power(
        "prof", "repos long", "Réaction", "Riposte glaciale : la créature à 9 m qui vous a touché fait un JS de "
        "Constitution — 1d8 + maîtrise dégâts de froid et vitesse 0 jusqu'à la fin de son prochain tour.", js=True,
        jet="degats", degats="1d8+PROF", type_degats="froid",
        save=("Constitution", "aucun", "vitesse 0 jusqu'à la fin de son prochain tour"))},
    ("ame du geant des tempetes", 2014): {"pouvoir": _power(
        "prof", "repos long", "Action bonus", "Aura de maelström (3 m, jusqu'au début de votre prochain tour) : "
        "résistance foudre et tonnerre, désavantage aux attaques contre vous, JS de Force ou vitesse réduite de "
        "moitié pour qui commence son tour dans l'aura.", js=True, effet="aura_maelstrom", etat_rounds=1,
        save=("Force", "aucun", "vitesse réduite de moitié jusqu'au début de son prochain tour"))},
    ("ruse du geant des nuages", 2014): {"pouvoir": _power(
        "prof", "repos long", "Réaction", "Fuite nuageuse : touché par une attaque, résistance à ses dégâts puis "
        "téléportation jusqu'à 9 m.")},
    ("chevalier de l'epee", 2014): {"pouvoir": _power(
        "prof", "repos long", "Spécial", "Frappe démoralisante, une fois par tour, quand vous touchez avec une arme : JS "
        "de Sagesse ou effrayée jusqu'à la fin de votre prochain tour ; réussite : désavantage à sa prochaine attaque.",
        js=True, save=("Sagesse", "aucun", "effrayée jusqu'à la fin de votre prochain tour"))},
    ("chevalier de la couronne", 2014): {"pouvoir": _power(
        "prof", "repos long", "Action bonus", "Ralliement autoritaire : un allié à 9 m fait une attaque d'arme par sa "
        "réaction, +1d8 aux dégâts s'il touche.")},
    ("chevalier de la rose", 2014): {"pouvoir": _power(
        "prof", "repos long", "Action bonus", "Ralliement stimulant : une créature à 9 m (vous compris) gagne 1d8 + "
        "maîtrise + mod. de la caractéristique augmentée PV temporaires.", degats="1d8+PROF+MOD")},
    ("initie de strixhaven", 2014): {
        "carac_sorts": "choix",
        "table": {"id": "college", "label": "collège de Strixhaven", "options": {
            "Lorehold": {"mineurs": ["Lumière", "Flamme sacrée", "Thaumaturgie"],
                         "sort1": ["Compréhension des langues", "Identification"]},
            "Prismari": {"mineurs": ["Trait de feu", "Prestidigitation", "Poigne électrique"],
                         "sort1": ["Orbe chromatique", "Vague tonnante"]},
            "Quandrix": {"mineurs": ["Druidisme", "Assistance", "Main de mage"],
                         "sort1": ["Enchevêtrement", "Éclair traçant"]},
            "Silverquill": {"mineurs": ["Flamme sacrée", "Thaumaturgie", "Moquerie cruelle"],
                            "sort1": ["Murmures dissonants", "Barbes argentées"]},
            "Witherbloom": {"mineurs": ["Contact glacial", "Druidisme", "Stabilisation"],
                            "sort1": ["Soins", "Blessure"]}}},
        "table_choix": [{"id": "mineurs", "label": "tours de magie", "n": 2, "kind": "sort", "niveau": 0},
                        {"id": "sort1", "label": "sort de niveau 1", "n": 1, "kind": "sort", "niveau": 1}],
        "choix": [{"id": "carac", "label": "caractéristique d'incantation", "n": 1, "kind": "liste", "options": MENTAL}]},
    ("initie de la haute sorcellerie", 2014): {
        "carac_sorts": "choix",
        "table": {"id": "lune", "label": "lune de Krynn", "options": {
            "Nuitari": {"sort1": ["Murmures dissonants", "Simulacre de vie", "Maléfice", "Rayon empoisonné"]},
            "Lunitari": {"sort1": ["Couleurs dansantes", "Déguisement", "Feuille morte", "Grande foulée"]},
            "Solinari": {"sort1": ["Compréhension des langues", "Détection du mal et du bien",
                                   "Protection contre le mal et le bien", "Bouclier"]}}},
        "table_choix": [{"id": "sort1", "label": "sorts de niveau 1", "n": 2, "kind": "sort", "niveau": 1}],
        "choix": [{"id": "mineur", "label": "tour de magie de magicien", "n": 1, "kind": "sort", "niveau": 0,
                   "liste": "Magicien"},
                  {"id": "carac", "label": "caractéristique d'incantation", "n": 1, "kind": "liste", "options": MENTAL}]},
    ("adepte des robes blanches", 2014): {"carac_sorts": "don:initie de la haute sorcellerie", "choix": [
        {"id": "sort2", "label": "sort de niveau 2 (abjuration ou divination)", "n": 1, "kind": "sort", "niveau": 2,
         "ecoles": ["Abjuration", "Divination"]}]},
    ("adepte des robes noires", 2014): {"carac_sorts": "don:initie de la haute sorcellerie", "choix": [
        {"id": "sort2", "label": "sort de niveau 2 (enchantement ou nécromancie)", "n": 1, "kind": "sort",
         "niveau": 2, "ecoles": ["Enchantement", "Nécromancie"]}]},
    ("adepte des robes rouges", 2014): {"carac_sorts": "don:initie de la haute sorcellerie", "choix": [
        {"id": "sort2", "label": "sort de niveau 2 (illusion ou transmutation)", "n": 1, "kind": "sort", "niveau": 2,
         "ecoles": ["Illusion", "Transmutation"]}],
        "pouvoir": _power("prof", "repos long", "Spécial", "Équilibre magique : un 9 ou moins au d20 d'une attaque ou "
                          "d'un test de caractéristique devient un 10.")},
    ("favorise des dieux", 2014): {"sorts": [("Augure", "libre")], "choix": [
        {"id": "mineur", "label": "tour de magie de clerc", "n": 1, "kind": "sort", "niveau": 0, "liste": "Clerc"},
        {"id": "liste", "label": "liste selon l'alignement (mauvais : occultiste, bon : clerc, neutre : druide)",
         "n": 1, "kind": "liste", "options": ["Clerc", "Druide", "Occultiste"]},
        {"id": "sort1", "label": "sort de niveau 1 de cette liste", "n": 1, "kind": "sort", "niveau": 1,
         "liste_de": "liste"}]},
    ("magie rituelle", 2024): {"choix": [{"id": "rituels", "label": "sorts de rituel de niveau 1 (toujours préparés)",
                                          "n": "prof", "kind": "sort", "niveau": 1, "rituel": True,
                                          "usage": "Toujours préparé"}],
                               "pouvoir": _power(1, "repos long", "Spécial", "Rituel rapide : lancez un sort de "
                                                 "rituel préparé avec son temps normal, sans emplacement.")},
}


# v72 : cases de dons sans compteur : (nom de base, édition) -> [tuile] ; `save` = (JS, réussite, échec), DD 8 + maîtrise +
# caractéristique augmentée par le don ; `si` = condition lue par Engine
TILES: dict[tuple, list] = {
    ("telekinesiste", None): [
        {"id": "don_telekinesie", "nom": "Poussée télékinésique", "icone": "🧠", "type": "Action bonus",
         "save": ("Force", "aucun", "repoussée de 1,50 m"),
         "description": "Une créature que vous voyez à 9 m : JS de Force — échec : déplacée de 1,50 m, vers vous ou à l'opposé."}],
    ("expert de la charge", 2014): [
        {"id": "don_charge", "nom": "Attaque après Foncer (3 m en ligne droite)", "icone": "🐂", "type": "Action bonus",
         "attaque_arme": True, "degats": "5",
         "description": "Après l'action Foncer et au moins 3 m en ligne droite : une attaque d'arme au corps à corps, +5 aux "
                        "dégâts si elle touche."},
        {"id": "don_charge_courte", "nom": "Attaque après Foncer", "icone": "🐂", "type": "Action bonus", "attaque_arme": True,
         "description": "Après l'action Foncer, sans 3 m en ligne droite : une attaque d'arme au corps à corps."}],
    ("expert de la charge", 2024): [
        {"id": "don_charge_2024", "nom": "Attaque de charge : +1d8", "icone": "🐂", "type": "Spécial", "degats": "1d8",
         "description": "Une fois par tour, quand vous touchez au corps à corps après 3 m en ligne droite vers la cible : +1d8 "
                        "dégâts (ou repoussez-la)."},
        {"id": "don_charge_pousse", "nom": "Attaque de charge : repousser", "icone": "🐂", "type": "Spécial",
         "description": "Au lieu du +1d8, une fois par tour, quand vous touchez au corps à corps après 3 m en ligne droite vers "
                        "la cible : elle est repoussée de 3 m (une taille de plus que vous au maximum)."}],
    ("bagarreur de tavernes", 2014): [
        {"id": "don_empoigne", "nom": "Empoigner après un coup", "icone": "🤼", "type": "Action bonus",
         "description": "Après avoir touché à mains nues ou avec une arme improvisée : faites un test d'Athlétisme contre "
                        "l'Athlétisme ou l'Acrobaties de la cible ; si vous l'emportez, elle est agrippée (dites-le au MJ)."}],
    ("bagarreur de tavernes", 2024): [
        {"id": "don_bagarreur_pousse", "nom": "Bagarreur : repousser", "icone": "👊", "type": "Spécial",
         "description": "Une fois par tour, quand vous touchez à mains nues dans l'action Attaquer : la cible est repoussée de "
                        "1,50 m."}],
    ("faveur de l'esprit nocturne", None): [
        {"id": "don_esprit_nocturne", "nom": "Fusion avec les ombres", "icone": "🌑", "type": "Action bonus",
         "effet": "invisibilite_sort", "description": "En lumière faible ou dans l'obscurité : invisible jusqu'à votre prochaine "
                                                      "action, action bonus ou réaction."}],
    ("faveur de vitesse", 2024): [
        {"id": "don_evasion", "nom": "Artiste de l'évasion", "icone": "💨", "type": "Action bonus", "effet": "desengagement",
         "description": "Se désengager par une action bonus ; met aussi fin à l'état agrippé sur vous."}],
    ("empoisonneur", 2024): [
        {"id": "don_poison", "nom": "Poison du don (après avoir touché)", "icone": "☠", "type": "Spécial", "degats": "2d8",
         "type_degats": "poison", "save": ("Constitution", "aucun", "empoisonnée jusqu'à la fin de votre prochain tour"),
         "description": "Votre arme enduite (une dose, action bonus, 1 minute) vient de blesser une créature : JS de Constitution "
                        "— échec : 2d8 dégâts de poison et empoisonnée jusqu'à la fin de votre prochain tour. Retirez la dose "
                        "de votre sac."}],
    ("maitre des poisons", 2014): [
        {"id": "don_poison", "nom": "Poison du don (après avoir touché)", "icone": "☠", "type": "Spécial", "degats": "2d8",
         "type_degats": "poison", "dd": 14,
         "save": ("Constitution", "aucun", "empoisonnée jusqu'à la fin de votre prochain tour"),
         "description": "Votre arme enduite (une dose, action bonus, 1 minute) vient de toucher une créature : JS de Constitution "
                        "DD 14 — échec : 2d8 dégâts de poison et empoisonnée jusqu'à la fin de votre prochain tour. Retirez la "
                        "dose de votre sac."}],
    ("disciple d'erebos", 2014): [
        {"id": "don_erebos", "nom": "Énergie des Enfers", "icone": "💀", "type": "Réaction", "pv_temp": "niveau",
         "description": "Une créature meurt à 3 m ou moins de vous : PV temporaires égaux à votre niveau."}],
}


def spec_for(name: str, edition: int) -> dict:
    base = feat_base(name)
    return REG.get((base, edition)) or REG.get((base, None)) or {}


class FeatEffectsMixin:
    """Mélangé à Engine : utilise chosen_feats, db, ch, prof, mod, total_level, casters…"""

    # ------------------------------------------------------------------ accès
    def _feat_edition(self, name: str) -> int:
        f = self.db.feats.get(name) or {}
        return 2024 if str(f.get("edition", "")) == "2024" else 2014

    def feat_specs(self) -> list[tuple[str, dict]]:
        out, seen = [], set()
        for name in self.chosen_feats():
            if name in seen:
                continue
            seen.add(name)
            f = self.db.feats.get(name) or {}
            spec = dict(spec_for(name, self._feat_edition(name)))
            if not spec and f.get("mj_seulement"):        # v53 : don du MJ — effets lus dans son texte
                spec = self._gm_spec(name, f)
            if f.get("categorie") == "Faveur épique":
                spec["cap30"] = True
            out.append((name, spec))
        return out

    def _gm_spec(self, name: str, feat: dict) -> dict:
        cache = self.db.__dict__.setdefault("_gm_feat_specs", {})
        if name not in cache:
            spells = {norm(n): n for n in self.db.spells if "(2024)" not in n}
            cache[name] = gm_feat_spec(feat, spells, [s["nom"] for s in self.db.skills])
        return cache[name]

    def _gm_uses(self, value) -> int:
        if value == "prof":                              # v54 : « un nombre de fois égal à votre bonus de maîtrise »
            return self.prof
        if isinstance(value, str) and value.startswith("mod:"):
            return max(1, self.mod(value[4:]))
        return int(value or 1)

    def feat_ability_cap(self, ab: str) -> int:
        """v53 : plafond relevé par un don (Bénédiction de santé : Constitution jusqu'à 22)."""
        caps = [int(spec.get("plafond", {}).get(ab, 0)) for _, spec in self.feat_specs()]
        caps += [22 for name, spec in self.feat_specs() if spec.get("champion") and
                 self.feat_choice(name, "carac")[:1] == [ab]]
        return max(caps or [0])

    def feat_passive(self, key: str) -> int:
        total = 0
        for _, spec in self.feat_specs():
            v = spec.get(key)
            if v == "prof":
                total += self.prof
            elif isinstance(v, (int, float)) and not isinstance(v, bool):
                total += v
        return total

    def feat_flag(self, key: str) -> list[str]:
        return [n for n, spec in self.feat_specs() if spec.get(key)]

    @staticmethod
    def feat_slug(name: str) -> str:
        return re.sub(r"[^a-z0-9]+", "_", norm(name)).strip("_")

    def feat_choice(self, feat: str, cid: str) -> list[str]:
        return list((self.ch.options_classe or {}).get("don:{}:{}".format(self.feat_slug(feat), cid), []))

    def feat_ability_options(self, name: str) -> list[str]:
        f = self.db.feats.get(name) or {}
        return spec_for(name, self._feat_edition(name)).get("carac") or list(f.get("carac_choix") or [])

    # ------------------------------------------------------------------ choix du joueur
    def _base_skill_profs(self) -> set[str]:
        return {n for n, st in self.ch.competences.items() if st.get("maitrise")} | self.invocation_skills()

    def _choice_options(self, feat: str, c: dict) -> dict[str, str]:
        kind = c.get("kind")
        # v54 : une nouvelle maîtrise ne peut pas être une compétence déjà maîtrisée (historique, classe…) — sauf
        # ce que ce choix a déjà retenu ; les choix d'expertise (« mode ») gardent toutes les compétences
        owned = set() if c.get("mode") else self._base_skill_profs()   # les choix du don ne sont pas des cases
        if kind == "competence":
            names = c.get("options") or [s["nom"] for s in self.db.skills]
            return {n: "" for n in names if n not in owned}
        if kind == "comp_outil":
            return {**{s["nom"]: "Compétence" for s in self.db.skills if s["nom"] not in owned},
                    **{t["nom"]: "Outil" for t in self.db.tools}}
        if kind == "outil":
            return {t["nom"]: t.get("categorie", "") for t in self.db.tools}
        if kind == "outil_artisan":
            return {t["nom"]: "" for t in self.db.tools if norm(t.get("categorie", "")).startswith("outils d'artisan")}
        if kind == "instrument":
            names = [t["nom"] for t in self.db.tools if "instrument" in norm(t["nom"]) and "navigateur" not in norm(t["nom"])]
            names += [i["nom"] for i in getattr(self.db, "instruments", []) or []]
            return {n: "" for n in dict.fromkeys(names)} or {"Instrument de musique": ""}
        if kind == "arme":                               # v58 : Maître d'armes (2014)
            return {n: w.get("categorie", "") for n, w in self.db.weapons.items() if n != "Mains nues"}
        if kind == "liste":
            return {n: "" for n in c["options"]}
        if kind == "sort":
            out = {}
            for s in self.db.spells.values():
                if int(s.get("niveau") or 0) != c["niveau"]:
                    continue
                if c.get("ecoles") and s.get("ecole") not in c["ecoles"]:
                    continue
                if c.get("liste") and c["liste"] not in s.get("classes", []):
                    continue
                if c.get("noms") is not None and norm(s["nom"]) not in c["noms"]:
                    continue
                if c.get("rituel") and not s.get("rituel"):
                    continue
                if c.get("attaque") and s.get("test") != "A":     # v58 : tour de magie avec jet d'attaque
                    continue
                if not self._spell_allowed(s):
                    continue
                out[s["nom"]] = "{} — {}".format(s.get("ecole", ""), (s.get("description") or "")[:200])
            return dict(sorted(out.items(), key=lambda kv: norm(kv[0])))
        return {}

    def _spell_allowed(self, spell: dict) -> bool:
        allowed = getattr(self, "allowed", None)
        return allowed(spell) if allowed else True

    def _feat_choices(self, name: str, spec: dict) -> list[dict]:
        """Choix du don, y compris ceux d'Initié à la magie (liste, caractéristique, tours de magie, sort)."""
        choices = []
        for c in spec.get("choix", []):
            c = dict(c)
            if c["n"] == "prof":                         # Magie rituelle : autant que le bonus de maîtrise
                c["n"] = self.prof
            elif c["n"] == "demi_prof":                  # v58 : Façonneur de runes
                c["n"] = self.prof // 2
            if c.get("liste_de"):                        # Favorisé des dieux : liste choisie dans un autre choix
                picked = self.feat_choice(name, c["liste_de"])
                if not picked:
                    continue
                c["liste"] = picked[0]
                c["label"] += " ({})".format(picked[0])
            choices.append(c)
        table = spec.get("table")
        if table:                                        # v54 : collège de Strixhaven, lune de Krynn
            choices.insert(0, {"id": table["id"], "label": table["label"], "n": 1, "kind": "liste",
                               "options": list(table["options"])})
            picked = self.feat_choice(name, table["id"])
            row = table["options"].get(picked[0]) if picked else None
            if row:
                for c in spec.get("table_choix", []):
                    if c["id"] in row:
                        choices.append(dict(c, label="{} ({})".format(c["label"], picked[0]),
                                            noms=[norm(n) for n in row[c["id"]]]))
        mode = spec.get("init_magie")
        if mode:
            lists = INIT_LISTS_2024 if mode == 2024 else list(INIT_LISTS_2014)
            fixed = self.origin_feat_list(name) if hasattr(self, "origin_feat_list") else ""
            if not fixed:                                # v54 : sinon liste imposée par l'historique (Acolyte…)
                choices.append({"id": "liste", "label": "liste de sorts", "n": 1, "kind": "liste", "options": lists})
            if mode == 2024:
                choices.append({"id": "carac", "label": "caractéristique d'incantation", "n": 1, "kind": "liste",
                                "options": MENTAL})
            picked = [fixed] if fixed else self.feat_choice(name, "liste")
            if picked:
                choices.append({"id": "mineurs", "label": "tours de magie ({})".format(picked[0]), "n": 2,
                                "kind": "sort", "niveau": 0, "liste": picked[0]})
                choices.append({"id": "sort1", "label": "sort de niveau 1 ({})".format(picked[0]), "n": 1,
                                "kind": "sort", "niveau": 1, "liste": picked[0]})
        return choices

    def feat_option_sets(self) -> list[dict]:
        out = []
        for name, spec in self.feat_specs():
            for c in self._feat_choices(name, spec):
                key = "don:{}:{}".format(self.feat_slug(name), c["id"])
                opts = self._choice_options(name, c)
                if not opts:
                    continue
                out.append({"key": key, "label": "{} : {}".format(name, c["label"]), "total": c["n"],
                            "options": opts, "chosen": list((self.ch.options_classe or {}).get(key, []))[:c["n"]],
                            "don": name})
        return out

    # ------------------------------------------------------------------ maîtrises
    def feat_skill_grants(self) -> tuple[set[str], set[str]]:
        """(compétences maîtrisées, compétences en expertise) accordées par les dons."""
        skills = {s["nom"] for s in self.db.skills}
        base = self._base_skill_profs()
        prof, exp = set(), set()
        for name, spec in self.feat_specs():
            if spec.get("competences_toutes"):
                prof |= skills
            for c in self._feat_choices(name, spec):
                if c.get("kind") not in ("competence", "comp_outil"):
                    continue
                for pick in self.feat_choice(name, c["id"]):
                    if pick not in skills:
                        continue
                    if c.get("mode") == "expertise":
                        exp.add(pick)
                    elif c.get("mode") == "pe" and (pick in base or pick in prof):
                        exp.add(pick)
                    else:
                        prof.add(pick)
        return prof, exp

    def feat_tools(self) -> list[str]:
        skills = {s["nom"] for s in self.db.skills}
        out = []
        for name, spec in self.feat_specs():
            out += spec.get("outils", [])
            for c in self._feat_choices(name, spec):
                if c.get("kind") in ("comp_outil", "outil", "outil_artisan", "instrument"):
                    out += [p for p in self.feat_choice(name, c["id"]) if p not in skills]
        return list(dict.fromkeys(out))

    def granted_tools(self) -> list[str]:
        """Outils accordés par les dons et la sous-classe (Assassin 2024)."""
        from .rules import MULTICLASS_TOOLS
        multi = [t for e in self.ch.classes[1:] for t in MULTICLASS_TOOLS.get(e["nom"], [])]   # v53 : multiclasse
        dup = self.duplicate_choice("outils") if hasattr(self, "duplicate_choice") else []   # v54 : doublon
        return list(dict.fromkeys(self.feat_tools() + self.subclass24_tools() + self.build_tool_grants()
                                   + self.class_passive_tools() + multi + dup))

    def power_attack_feat(self, weapon: dict) -> str:
        """Don qui permet −5 / +10 avec cette arme (2014) : Tireur d'élite (à distance), Briseur d'armes lourdes
        (arme lourde de corps à corps) ; "" sinon."""
        props = {norm(p) for p in weapon.get("proprietes", [])}
        for f in self.chosen_feats():
            if self._feat_edition(f) != 2014:
                continue
            b = feat_base(f)
            if b == "tireur d'elite" and weapon.get("type") == "distance":
                return f
            if b == "briseur d'armes lourdes" and weapon.get("type") == "cac" and "lourde" in props:
                return f
        return ""

    def has_power_attack(self) -> bool:
        return any(feat_base(f) in ("tireur d'elite", "briseur d'armes lourdes") and self._feat_edition(f) == 2014
                   for f in self.chosen_feats())

    def feat_proficiency_sources(self) -> list[dict]:
        out = []
        for name, spec in self.feat_specs():
            picked = [p for c in self._feat_choices(name, spec) if c.get("kind") == "arme"
                      for p in self.feat_choice(name, c["id"])]
            if picked:                                   # v58 : Maître d'armes (2014)
                out.append({"source": "Don : {}".format(name), "classe": "", "don": name, "armures": [],
                            "armes": picked, "mode": "don"})
            if spec.get("armures") or spec.get("armes"):
                out.append({"source": "Don : {}".format(name), "classe": "", "don": name,
                            "armures": list(spec.get("armures", [])), "armes": list(spec.get("armes", [])),
                            "mode": "don"})
        return out

    def feat_saves(self) -> set[str]:
        """Maîtrises de JS accordées par Résilient / Résistant (caractéristique choisie avec le don)."""
        out = set()
        valid = {s["id"] for s in self.asi_slots()}
        for sid, c in self.ch.ameliorations.items():
            if sid in valid and c.get("mode") == "don" and spec_for(c.get("don", ""), self._feat_edition(
                    c.get("don", ""))).get("js_carac"):
                ab = self.feat_choice_ability(c)
                if ab:
                    out.add(ab)
        return out

    # ------------------------------------------------------------------ modificateurs (CA, résistances, JS…)
    def feat_modifiers(self) -> list[tuple[str, dict]]:
        out = []
        for name, spec in self.feat_specs():
            m = {}
            if spec.get("pv_max"):
                m["pv_max"] = spec["pv_max"]
            for k, v in (spec.get("mods") or {}).items():  # v53 : dons du MJ (CA, JS, carac., résistances…)
                m[k] = v
            if spec.get("champion"):                     # Champions de Theros : +2 à la caractéristique choisie
                picked = self.feat_choice(name, "carac")
                if picked:
                    m.setdefault("carac", {})[picked[0]] = 2
            for c in self._feat_choices(name, spec):
                if c["id"] == "resistances":
                    m["resistances"] = self.feat_choice(name, "resistances")
            if m:
                out.append(("Don : " + name, m))
        return out

    # ------------------------------------------------------------------ Faveurs épiques : plafond 30
    def epic_boon_bonus(self) -> dict[str, int]:
        out = {ab: 0 for ab in ABILITIES}
        valid = {s["id"] for s in self.asi_slots()}
        for sid, c in self.ch.ameliorations.items():
            if sid in valid and c.get("mode") == "don" and (self.db.feats.get(c.get("don", "")) or {}).get(
                    "categorie") == "Faveur épique":
                ab = self.feat_choice_ability(c)
                if ab in out:
                    out[ab] += 1
        return out

    # ------------------------------------------------------------------ sorts accordés
    def _feat_spell_ability(self, name: str, spec: dict) -> str:
        mode = spec.get("init_magie")
        if mode == 2014:
            lst = self.feat_choice(name, "liste")
            return INIT_LISTS_2014.get(lst[0], "Intelligence") if lst else "Intelligence"
        if mode == 2024:
            ab = self.feat_choice(name, "carac")
            return ab[0] if ab else "Intelligence"
        src = spec.get("carac_sorts") or ""
        if src == "liste":                               # v58 : Percheur, Ritualiste (selon la classe choisie)
            lst = self.feat_choice(name, "liste")
            return INIT_LISTS_2014.get(lst[0], "Intelligence") if lst else "Intelligence"
        if src == "choix" or src.startswith("don:"):     # v54 : caractéristique choisie (ici ou dans un autre don)
            owner = name if src == "choix" else next((f for f in self.chosen_feats() if feat_base(f) == src[4:]), "")
            ab = self.feat_choice(owner, "carac") if owner else []
            return ab[0] if ab else max(MENTAL, key=self.mod)
        if src:
            return src
        for c in self.ch.ameliorations.values():          # caractéristique augmentée par le don
            if c.get("mode") == "don" and c.get("don") == name:
                ab = self.feat_choice_ability(c)
                if ab in MENTAL:
                    return ab
        opts = [a for a in self.feat_ability_options(name) if a in MENTAL]
        return max(opts or MENTAL, key=self.mod)

    def feat_spells(self) -> list[dict]:
        """[{nom, sort, niveau, usage, source, cle, emplacement, carac, dc, attaque}] des sorts accordés par les dons."""
        out = []
        for name, spec in self.feat_specs():
            grants = list(spec.get("sorts", []))
            for c in self._feat_choices(name, spec):
                if c.get("kind") == "sort":
                    for pick in self.feat_choice(name, c["id"])[:c["n"]]:
                        grants.append((pick, c.get("usage") or ("À volonté" if c["niveau"] == 0 else "libre")))
            if not grants:
                continue
            ab = self._feat_spell_ability(name, spec)
            m = self.mod(ab)
            for spell_name, usage in grants:
                spell = self._edition_spell(spell_name)
                if not spell:
                    continue
                key = ""
                text = usage
                if usage == "libre jamais":                  # v53 : charme — utilisations comptées en tout
                    key = "don_mj_" + self.feat_slug(name)
                    total = self._gm_uses(spec.get("sorts_utilisations") or 1)
                    left = max(0, total - self.resource_used(key))
                    out.append({"nom": spell["nom"], "niveau": spell["niveau"], "usage": "{} / {} restant(s)"
                                .format(left, total), "source": "Don : " + name, "sort": spell, "categorie": "Dons",
                                "emplacement": True, "limite": "1", "cle": "", "cible": "", "carac": ab,
                                "dc": R.spell_save_dc(self.prof, m), "attaque": R.spell_attack_bonus(self.prof, m),
                                "recover": spec.get("sorts_recup") or "jamais", "cle_charme": key})
                    continue
                if usage.startswith("libre"):
                    key = "don:{}:{}".format(self.feat_slug(name), self.feat_slug(spell["nom"]))
                    period = "repos court" if usage.endswith("court") else "repos long"
                    left = max(0, 1 - self.resource_used(key))
                    text = "1 fois sans emplacement / {} — {} / 1 restant ; aussi avec vos emplacements".format(
                        period, left)
                out.append({"nom": spell["nom"], "niveau": spell["niveau"], "usage": text, "source": "Don : " + name,
                            "sort": spell, "categorie": "Dons", "emplacement": bool(key), "limite": "1" if key else "",
                            "cle": key, "cible": "", "carac": ab, "dc": R.spell_save_dc(self.prof, m),
                            "attaque": R.spell_attack_bonus(self.prof, m),
                            "recover": "repos court" if usage.endswith("court") else "repos long"})
        return out

    def _edition_spell(self, name: str) -> Optional[dict]:
        """Fiche du sort dans l'édition de la fiche (« Foulée brumeuse (2024) » sur une fiche 2024)."""
        if getattr(self, "sheet_edition", 2014) == 2024 and not name.endswith("(2024)"):
            spell = self.db.find_spell(name + " (2024)")
            if spell:
                return spell
        return self.db.find_spell(name)

    def feat_spell(self, spell_name: str) -> Optional[dict]:
        return next((s for s in self.feat_spells() if s["nom"] == spell_name), None)

    # ------------------------------------------------------------------ compteurs et tuiles
    def feat_trackers(self) -> list[dict]:
        out = []
        for name, spec in self.feat_specs():
            tr = spec.get("tracker")
            if tr:
                key, label, total, recover, info = tr
                total = self.prof if total == "prof" else int(total)
                out.append({"key": "don_" + key, "label": label, "total": total, "kind": "sursaut",
                            "recover": recover, "where": "combat", "de": "d10" if key == "vitalite" else "",
                            "info": "{} — {} (don {})".format(info, recover, name)})
            for key, label, pw in self._feat_powers(name, spec):   # v53 : pouvoir d'un don (1 / repos, charme…)
                out.append({"key": key, "label": label, "total": self._gm_uses(pw["uses"]),
                            "kind": "sursaut", "recover": pw["recover"], "where": "combat", "de": "",
                            "info": "{} — {}".format(pw["description"][:200], "ne revient pas" if pw["recover"] ==
                                                     "jamais" else pw["recover"])})
            if spec.get("sorts_utilisations"):           # charme / dévot : N lancers
                rec = spec.get("sorts_recup") or "jamais"
                out.append({"key": "don_mj_" + self.feat_slug(name), "label": name,
                            "total": self._gm_uses(spec["sorts_utilisations"]), "kind": "sursaut", "recover": rec,
                            "where": "combat", "de": "", "info": "Lancers du sort accordé ({})".format(
                                "ne reviennent pas" if rec == "jamais" else rec)})
            if spec.get("dernier_rempart"):
                out.append({"key": "don_dernier_rempart", "label": "Dernier rempart", "total": 1, "kind": "sursaut",
                            "recover": "repos long", "where": "combat", "de": "",
                            "info": "Appliqué automatiquement quand vous tombez à 0 PV : 1 PV puis la moitié de vos "
                                    "PV maximum — repos long"})
        for s in self.feat_spells():
            if s["cle"]:
                out.append({"key": s["cle"], "label": "{} ({})".format(s["nom"], s["source"]), "total": 1,
                            "kind": "sursaut", "recover": s["recover"], "where": "interne", "de": "",
                            "info": s["usage"]})
        return out

    def _feat_powers(self, name: str, spec: dict) -> list[tuple[str, str, dict]]:
        """[(clé du compteur, libellé, pouvoir)] : « pouvoir » (un seul) ou « pouvoirs » (plusieurs, v54)."""
        slug = "don_mj_" + self.feat_slug(name)
        out = [(slug, name, spec["pouvoir"])] if spec.get("pouvoir") else []
        for i, pw in enumerate(spec.get("pouvoirs", [])):
            out.append((slug if i == 0 and not out else "{}_{}".format(slug, i + 1),
                        "{} : {}".format(name, pw["nom"]) if pw.get("nom") else name, pw))
        return out

    def feat_raised_ability(self, name: str) -> str:
        """Caractéristique augmentée par le don (emplacement d'amélioration), "" sinon."""
        for c in self.ch.ameliorations.values():
            if c.get("mode") == "don" and c.get("don") == name:
                ab = self.feat_choice_ability(c)
                if ab in ABILITIES:
                    return ab
        return ""

    def _feat_dc_ability(self, name: str) -> str:
        return self.feat_raised_ability(name) or max(self.feat_ability_options(name) or MENTAL, key=self.mod)

    def _feat_save(self, pw: dict, ab: str, source: str) -> dict:
        carac, ok, fail = pw["save"]
        return {"carac": carac, "dd": 8 + self.prof + self.mod(ab), "succes": ok, "echec": fail, "reussite": "",
                "source": source}

    def feat_short_rest_keys(self) -> list[str]:
        return [t["key"] for t in self.feat_trackers() if t["recover"] == "repos court"]

    def feat_actions(self) -> list[dict]:
        out = []
        base = {"classe": "Don", "sous_classe": "", "niveau": 1, "jet": "aucun", "degats": "", "type_degats": ""}
        bases = {feat_base(f): f for f in self.chosen_feats()}
        if self.has_power_attack():                      # v52 : dons de combat
            on = self.ch.attaque_puissante
            out.append(dict(base, id="don_puissance", nom="Attaque puissante (−5 / +10) : " + ("activée" if on
                            else "désactivée"), icone="💪", type="Gratuit", cout=None, bascule=True,
                            description="Avant d'attaquer : −5 au toucher et +10 aux dégâts avec une arme à distance "
                            "(Tireur d'élite) ou une arme lourde de corps à corps (Briseur d'armes lourdes). Un clic "
                            "active ou désactive (aussi sur la ligne de l'arme)."))
        polearm = next((f for b, f in bases.items() if b in ("maitre des armes d'hast", "maitre d'hast")), "")
        if polearm:
            out.append(dict(base, id="don_pommeau", nom="Attaque du talon (arme d'hast)", icone="🔱",
                            type="Action bonus", cout=None, attaque_arme=True, flux="pommeau",
                            description="Après l'action Attaquer avec une coutille, une hallebarde, un bâton{} : "
                            "attaque avec l'autre bout, 1d4 dégâts contondants.".format(
                                " ou une lance" if self._feat_edition(polearm) == 2024 else "")))
        if "expert en arbaletes" in bases:
            out.append(dict(base, id="don_arbalete", nom="Arbalète de poing (Expert en arbalètes)", icone="🏹",
                            type="Action bonus", cout=None, attaque_arme=True,
                            description="Après une attaque avec une arme à une main : attaque avec une arbalète de "
                            "poing chargée ; pas de désavantage au contact."))
        cleave = next((f for b, f in bases.items() if b in ("briseur d'armes lourdes", "cogneur lourd")), "")
        if cleave:
            out.append(dict(base, id="don_fauchage", nom="Attaque bonus après un critique ou un ennemi à 0 PV",
                            icone="🪓", type="Action bonus", cout=None, attaque_arme=True,
                            description="Juste après un coup critique au corps à corps ou une créature réduite à 0 PV : "
                            "une attaque d'arme de corps à corps ({}).".format(cleave)))
        if "maitre des boucliers" in bases:
            ed = self._feat_edition(bases["maitre des boucliers"])
            out.append(dict(base, id="don_bouclier", nom="Coup de bouclier", icone="🛡", type="Action bonus" if
                            ed == 2014 else "Spécial", cout=None,
                            description="2014 : après l'action Attaquer, bousculez une créature à 1,50 m avec votre "
                            "bouclier (test d'Athlétisme opposé)." if ed == 2014 else "2024 : une fois par tour, "
                            "quand vous touchez au corps à corps : JS de Force DD {} ou la cible est repoussée de "
                            "1,50 m ou tombe à terre.".format(8 + self.prof + self.mod("Force"))))
            if ed == 2024:                               # v72 : deux cases au toucher, à terre ou repoussée
                tile = out.pop()
                for suffix, what, fail in (("", "à terre", "à terre"), ("_pousse", "repousser", "repoussée de 1,50 m")):
                    out.append(dict(tile, id="don_bouclier" + suffix, nom="Coup de bouclier : " + what, js_race={
                        "carac": "Force", "dd": 8 + self.prof + self.mod("Force"), "succes": "aucun", "echec": fail,
                        "reussite": "", "source": "Coup de bouclier"}))
        for name, spec in self.feat_specs():
            for key, label, pw in self._feat_powers(name, spec):    # v53 : tuile du pouvoir d'un don
                extra = {}
                if pw.get("soin_moitie"):
                    extra = {"soin_fixe": self.hp_max() // 2, "soin": True}
                if pw.get("pv_temp"):
                    extra["pv_temp"] = pw["pv_temp"]
                if pw.get("effet"):
                    extra["effet"] = pw["effet"]
                    if pw.get("etat_rounds"):
                        extra["etat_rounds"] = pw["etat_rounds"]
                desc, ab = pw["description"], self._feat_dc_ability(name)
                if pw.get("js"):                             # v54 : DD = 8 + maîtrise + carac. augmentée par le don
                    desc += " DD {} ({}).".format(8 + self.prof + self.mod(ab), ab)
                if pw.get("save"):                           # v72 : JS et effet appliqués à la cible
                    extra["js_race"] = self._feat_save(pw, ab, label)
                dice = pw.get("degats", "").replace("+PROF", "{:+d}".format(self.prof))
                if "+MOD" in dice:
                    dice = R.add_flat(dice.replace("+MOD", ""), self.mod(ab))
                    desc += " Soit {}.".format(dice)
                out.append(dict(base, id=key, nom=label, icone="✨", type=pw["type"],
                                cout={"ressource": key, "n": 1}, jet=pw.get("jet", "aucun"),
                                degats=dice, description=desc, **dict(extra, type_degats=pw.get("type_degats", ""))))
            fbase, ed = feat_base(name), self._feat_edition(name)
            for t in TILES.get((fbase, ed)) or TILES.get((fbase, None)) or []:   # v72 : cases sans compteur
                ab = self._feat_dc_ability(name)
                t = dict(t)
                save, dc = t.pop("save", None), t.pop("dd", 0)
                if save:
                    t["js_race"] = dict(self._feat_save({"save": save}, ab, t["nom"]), **({"dd": dc} if dc else {}))
                    t["description"] += "" if dc else " DD {} ({}).".format(8 + self.prof + self.mod(ab), ab)
                    t["jet"] = "degats" if t.get("degats") else "aucun"
                if t.get("pv_temp") == "niveau":
                    t["pv_temp"] = self.total_level
                if t["id"] == "don_esprit_nocturne" and ed == 2014:
                    t["type"] = "Action"
                out.append(dict(base, cout=None, **t) if "jet" not in t else dict(base, **dict(t, cout=None)))
            for aid in spec.get("actions", []):
                if aid == "vitalite":
                    out.append(dict(base, id="don_vitalite", nom="Récupérer la vitalité", icone="💗",
                                    type="Action bonus", cout={"ressource": "don_vitalite", "n": 1}, jet="degats",
                                    degats="1d10", soin=True, description="Faveur de récupération : dépensez un d10 "
                                    "de la réserve et regagnez autant de PV (un clic par dé)."))
                elif aid == "destin":
                    out.append(dict(base, id="don_destin", nom="Améliorer le destin", icone="🎲", type="Spécial",
                                    cout={"ressource": "don_faveur_destin", "n": 1}, jet="degats", degats="2d4",
                                    description="Lancez 2d4 et ajoutez ou retranchez le total à un test de d20 "
                                    "(vous ou une créature à 18 m)."))
                elif aid == "performance":
                    ab = max(("Sagesse", "Charisme") if self._feat_edition(name) == 2024 else ("Charisme",),
                             key=self.mod)
                    amount = self.total_level + self.mod(ab)
                    out.append(dict(base, id="don_performance", nom="Performance stimulante", icone="📣",
                                    type="Spécial", cout={"ressource": "don_figure_proue", "n": 1},
                                    pv_temp=max(0, amount), degats=str(max(0, amount)), description="Après un repos court ou long : jusqu'à six "
                                    "alliés (vous compris) gagnent {} PV temporaires (niveau + mod. de {}) ; les "
                                    "vôtres sont appliqués.".format(amount, ab)))
                elif aid == "vigueur_naine":             # v58 : Dwarven Fortitude (Xanathar)
                    die = self._hit_die_formula()
                    out.append(dict(base, id="don_vigueur_naine", nom="Vigueur naine", icone="💗", type="Spécial",
                                    cout=None, des_de_vie=True, soin=True, jet="degats",
                                    degats=R.add_flat(die, self.mod("Constitution")) if die else "",
                                    description="Quand vous choisissez l'action Esquiver en combat : dépensez un dé de "
                                    "vie et regagnez le résultat + mod. de Constitution (au moins 1 PV)."))
                elif aid == "peur_dragon":               # v58 : Dragon Fear (Xanathar)
                    if self.has_breath():
                        out.append(dict(base, id="don_peur_dragon", nom="Peur du dragon", icone="🐉", type="Action",
                                        cout={"ressource": "souffle", "n": 1}, description="Au lieu de cracher, vous "
                                        "rugissez : chaque créature de votre choix à 9 m ou moins fait un JS de Sagesse "
                                        "DD {} (8 + maîtrise + Charisme) ou est effrayée 1 minute ; chaque fois qu'elle "
                                        "subit des dégâts, elle refait le JS. Dépense une utilisation du souffle."
                                        .format(8 + self.prof + self.mod("Charisme"))))
                elif aid == "soigneur":                  # v58 : Healer — dépense une utilisation de la trousse
                    old = self._feat_edition(name) == 2014
                    die = "1d6" if old else self._hit_die_formula() or "1d8"
                    flat = 4 + self.total_level if old else self.prof
                    out.append(dict(base, id="don_soigneur", nom="Soigner avec la trousse", icone="🩹", type="Action",
                                    cout=None, trousse=True, soin=True, jet="degats", degats=R.add_flat(die, flat),
                                    description="1 utilisation de la trousse de soins : une créature regagne 1d6 + 4 + "
                                    "son nombre de dés de vie (votre niveau est utilisé). Une fois par repos court ou "
                                    "long et par créature." if old else "1 utilisation de la trousse de soins : une "
                                    "créature à 1,50 m dépense un de ses dés de vie (le vôtre est utilisé pour le jet) "
                                    "et regagne le résultat + votre bonus de maîtrise ; relancez les 1."))
                elif aid == "recuperation_rapide":
                    out.append(dict(base, id="don_recuperation_rapide", nom="Récupération rapide", icone="💗",
                                    type="Action bonus", cout=None, des_de_vie=True, soin=True, jet="degats",
                                    degats=self._hit_die_formula(),
                                    description="Gaillard : dépensez un dé de vie et regagnez le résultat en PV."))
        return out

    def _hit_die_left(self) -> str:
        """Plus grand dé de vie encore disponible ("" si tous sont dépensés)."""
        return next((p["de"] for p in self.hit_dice_pool() if p["restants"] > 0), "")

    def _hit_die_formula(self) -> str:
        die = self._hit_die_left()
        return "1" + die if die else ""


# ---------------------------------------------------------------------------------------------- dons du MJ (v53)
_NUM = {"une": 1, "un": 1, "deux": 2, "trois": 3, "quatre": 4, "cinq": 5, "six": 6, "sept": 7, "dix": 10}
_ABILITY_WORDS = {"force": "Force", "dexterite": "Dextérité", "constitution": "Constitution",
                  "intelligence": "Intelligence", "sagesse": "Sagesse", "charisme": "Charisme"}


def gm_feat_spec(feat: dict, spell_names: dict, skill_names: list[str]) -> dict:
    """v53 — effets d'un don accordé par le MJ (faveurs épiques 2014, bénédictions, charmes, dons de Theros et de
    Ravenloft) lus dans son texte : caractéristiques (+N, plafond), PV maximum, vitesse, CA et JS, résistances et
    immunités, avantages, vision véritable, maîtrise de toutes les compétences, sorts accordés, et un « pouvoir »
    (tuile + compteur) pour ce qui s'utilise une fois par repos, par aube ou un nombre fixe de fois."""
    desc = (feat or {}).get("description", "") or ""
    n = norm(desc)
    spec: dict = {}
    mods: dict = {}
    from .item_passives import damage_types_in
    for w, ab in _ABILITY_WORDS.items():
        m = re.search(r"valeur de " + w + r" augmente de (\d+)(?:, jusqu'a un maximum de (\d+))?", n)
        if m:
            mods.setdefault("carac", {})[ab] = int(m.group(1))
            if m.group(2):
                spec.setdefault("plafond", {})[ab] = int(m.group(2))
    m = re.search(r"maximum de points de vie augmente de (\d+)", n)
    if m:
        spec["pv_max"] = int(m.group(1))
    m = re.search(r"vitesse de marche augmente de (\d+(?:[.,]\d+)?) m", n)
    if m:
        spec["vitesse"] = float(m.group(1).replace(",", "."))
    m = re.search(r"vision (?:lucide|veritable) jusqu'a une portee de (\d+)", n)
    if m:
        spec["vision_veritable"] = int(m.group(1))
    if "maitrise de toutes les competences" in n:
        spec["competences_toutes"] = True
    m = re.search(r"^vous gagnez un bonus de \+(\d) a la ca et aux jets de sauvegarde", n)
    if m:
        mods["ca"] = int(m.group(1))
        mods["js"] = {"*": [int(m.group(1))]}
    if re.search(r"^vous avez l'avantage aux jets de sauvegarde contre les sorts", n):
        mods.setdefault("js", {})["sorts"] = ["avantage"]
        spec["note_js"] = "Avantage aux JS contre les sorts et effets magiques"
    m = re.search(r"avantage aux jets de sauvegarde de (\w+)", n)
    if m and m.group(1) in _ABILITY_WORDS:
        mods.setdefault("js", {})[_ABILITY_WORDS[m.group(1)]] = ["avantage"]
    for mt in re.finditer(r"(?:bonus de \+(\d+)|l'avantage) aux jets de \w+ \(([^)]+)\)", desc, re.I):
        skill = next((s for s in skill_names if norm(s) == norm(mt.group(2))), "")
        if skill and not re.search(r"qui reposent|lorsque|quand", norm(desc[mt.end():mt.end() + 40])):
            mods.setdefault("competences", {})[skill] = [int(mt.group(1)) if mt.group(1) else "avantage"]
    for mt in re.finditer(r"immunise contre (?:les )?degats (?:de |d')([^.]+)", n):
        mods.setdefault("immunites", []).extend(damage_types_in(mt.group(1)))
    if "immunise contre toutes les maladies et tous les poisons" in n:
        mods.setdefault("immunites", []).append("poison")
        mods.setdefault("etats_immunises", []).append("empoisonne")
    if re.search(r"^vous avez la resistance aux degats contondants, perforants et tranchants", n):
        mods.setdefault("resistances", []).append("contondant, perforant et tranchant (armes non magiques)")
    else:
        for mt in re.finditer(r"vous avez (?:aussi |egalement )?la resistance aux degats ([^.;]{0,40})", n):
            before = n[max(0, mt.start() - 60):mt.start()]
            if not re.search(r"pendant|lorsque|quand|jusqu'a", before):    # passif (pas l'effet d'un pouvoir)
                mods.setdefault("resistances", []).extend(damage_types_in(mt.group(1)))
    # Champions de Theros : +2 à une caractéristique au choix, maximum relevé de 2
    m = re.search(r"augmenter votre valeur de (\w+) ou de (\w+) de 2 et augmenter egalement votre maximum", n)
    if m and m.group(1) in _ABILITY_WORDS and m.group(2) in _ABILITY_WORDS:
        opts = [_ABILITY_WORDS[m.group(1)], _ABILITY_WORDS[m.group(2)]]
        spec["choix"] = [{"id": "carac", "label": "caractéristique (+2, maximum 22)", "n": 1, "kind": "liste",
                          "options": opts}]
        spec["champion"] = True
    m = re.search(r"(?:la |le )?(force|dexterite|constitution|intelligence|sagesse|charisme) est votre caracteristique "
                  r"d'incantation", n)
    if m:
        spec["carac_sorts"] = _ABILITY_WORDS[m.group(1)]
    if mods:
        spec["mods"] = mods
    # sorts : « lancer le sort X … à volonté » ; « une fois … repos court / long »
    for mt in re.finditer(r"(?:lancer|lancez)(?: le sort)? ([a-zà-ÿœ'’ -]{3,40}?)(?: \(|,|\.| a volonte| à volonté| par une"
                          r"| sans| en vous| grâce| grace)", desc, re.I):
        key = norm(mt.group(1).replace("’", "'")).strip()
        sp = spell_names.get(key) or spell_names.get(re.sub(r"^frappe ", "chatiment ", key))   # « frappe courroucée »
        if sp and sp not in [s for s, _u in spec.get("sorts", [])]:
            usage = "À volonté" if "volonte" in norm(desc[mt.end() - 12:mt.end() + 30]) else \
                "libre court" if "repos court" in n else "libre"
            spec.setdefault("sorts", []).append((sp, usage))
    # pouvoir à usage limité (tuile + compteur)
    uses, recover = 0, ""
    m = re.search(r"ne pouvez plus (?:l'|la |le )?(?:utiliser|refaire|faire)[^.]*?avant (?:d'avoir termine un |la fin d'un |"
                  r"de terminer un )?(repos court|repos long|l'aube|que 7 jours|le prochain coucher|le prochain "
                  r"crepuscule)", n)
    if m:
        uses, recover = 1, {"repos court": "repos court"}.get(m.group(1), "repos long")
    m = re.search(r"nombre de fois egal a votre modificateur de (\w+)", n)
    if m and m.group(1) in _ABILITY_WORDS:              # « autant de fois que votre modificateur de Sagesse »
        uses, recover = "mod:" + _ABILITY_WORDS[m.group(1)], "repos long"
    m2 = re.search(r"une fois utilise (\w+) fois", n) or re.search(r"possede (\d+) charges", n)
    if m2:
        uses, recover = (int(m2.group(1)) if m2.group(1).isdigit() else _NUM.get(m2.group(1), 1)), "jamais"
    elif "le charme vous quitte" in n and not uses:
        uses, recover = 1, "jamais"
    if uses and not spec.get("sorts"):
        kind = "Réaction" if "votre reaction" in n else "Action bonus" if "action bonus" in n else \
            "Action" if re.search(r"par une action|utiliser une action|une action pour", n) else "Spécial"
        power = {"uses": uses, "recover": recover, "type": kind, "description": desc[:400]}
        if "d10" in n and ("ajouter" in n or "bonus ou malus" in n):
            power.update(jet="degats", degats="1d10")
        if re.search(r"\+1 a (?:la|votre) ca pendant 1 minute", n):   # v72 : Bénédiction de protection, Dévot de Karametra
            power["effet"] = "protection_divine"
        if "+20" in n:
            power["note"] = "+20 au jet d'attaque à distance"
        if "moitie de votre maximum de points de vie" in n:
            power["soin_moitie"] = True
        if "potion d'heroisme" in n:
            power["pv_temp"] = 10
        spec["pouvoir"] = power
    elif uses and spec.get("sorts"):                     # sorts à utilisations comptées (charme, dévot…)
        spec["sorts"] = [(s, "libre jamais") for s, _u in spec["sorts"]]
        spec["sorts_utilisations"] = uses
        spec["sorts_recup"] = recover
    return spec
