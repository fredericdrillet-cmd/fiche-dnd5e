"""
Corrections des fiches de sorts au chargement (v53) — les fichiers de data/ ne sont pas réécrits.

Le texte complet du sort fait foi quand un champ structuré manque :
- « test » A / AC retiré quand le texte ne demande pas d'attaque de sort (Bénédiction, Invisibilité, châtiments :
  « jet d'attaque » d'une autre créature ou de l'arme) ;
- « test » : jet de sauvegarde imposé (« la cible doit réussir un jet de sauvegarde de Sagesse ») quand le sort
  n'a ni jet ni attaque de sort marqués ; « js_succes » = moitié si le texte le dit ;
- dégâts principaux de quelques sorts dont les dés n'étaient pas renseignés (liste vérifiée à la main : les dés
  cités par les autres sorts sont accessoires — statistiques d'une créature, accident de téléportation…).
"""
from __future__ import annotations

import re

from .rules import norm

ABB = {"force": "For", "dexterite": "Dex", "constitution": "Con", "intelligence": "Int", "sagesse": "Sag",
       "charisme": "Cha"}
IMPOSED = re.compile(r"(?:(?:doit|doivent|peut|peuvent)\s+(?:d'abord\s+|chacune\s+|chacun\s+)?(?:reussir|faire|effectuer|tenter)|a effectuer|"
                     r"(?:echoue|reussit) a|qui reussit|(?:effectue|effectuent|fait|font)(?:\s+ensuite)?)\s+un\s+jet de sauvegarde (?:de |d')"
                     r"(force|dexterite|constitution|intelligence|sagesse|charisme)")
DAMAGE = {                                   # nom normalisé : (dés, type)
    "toile d'araignee": ("2d4", "feu"), "malediction": ("1d8", "nécrotique"),
    "mur de vent": ("3d8", "contondant"), "controle de l'eau": ("2d8", "contondant"),
    "interdiction": ("5d10", "radiant"), "symbole": ("10d10", "nécrotique"),
    "tremblement de terre": ("5d6", "contondant"), "tempete vengeresse": ("2d6", "tonnerre"),
    "force fantasmagorique": ("1d6", "psychique"),
}


SPELL_ATTACK = re.compile(r"attaques? de sort|attaques? (?:a distance|au corps a corps|de corps a corps) (?:avec un|de) "
                          r"sort|jet d'attaque de sort")


def fix_spell(sp: dict) -> None:
    if sp.get("hors_corpus"):
        return
    d = norm(sp.get("description_complete") or sp.get("description") or "")
    base = re.split(r"aux niveaux superieurs|a des niveaux superieurs|amelioration de tour de magie", d)[0]
    key = norm(sp.get("nom", "")).replace(" (2024)", "")
    if not sp.get("degats") and key in DAMAGE and sp.get("edition", 2014) != 2024:
        sp["degats"], sp["type_degats"] = DAMAGE[key]
    full = norm((sp.get("description_complete") or "") + " " + (sp.get("description") or ""))
    if sp.get("test") in ("A", "AC") and not sp.get("attaque_sort") and not SPELL_ATTACK.search(full):
        sp["test"] = ""                                  # « jet d'attaque » d'un tiers : pas une attaque de sort
    if not sp.get("test") and not sp.get("sans_js") and not SPELL_ATTACK.search(base):
        m = IMPOSED.search(base)
        if m:
            sp["test"] = ABB[m.group(1)]
            if sp.get("degats") and "moitie" in base and "reussite" in base and not sp.get("js_succes"):
                sp["js_succes"] = "moitie"


def fix_all(spells) -> int:
    n = 0
    for sp in spells:
        before = (sp.get("test"), sp.get("degats"))
        fix_spell(sp)
        n += (sp.get("test"), sp.get("degats")) != before
    return n


# v54 : « js_succes » absent sur un sort de niveau 1+ à JS : la valeur par défaut « moitié » serait fausse pour ces
# sorts (le jet évite l'effet, pas les dégâts, ou les dégâts ne dépendent pas du jet). Appliqué en fin de fusion
# des éditions (core/edition_import.py), les sorts 2024 compris.
SAVE_RULES = {
    "Force fantasmagorique": "aucun",          # JS d'Intelligence réussi : l'illusion n'a aucun effet
    "Malédiction": "aucun",                    # JS de Sagesse réussi : pas de malédiction (ni 1d8 nécrotiques)
    "Toile d'araignée": "pas entravée ; les 2d4 de feu (toile qui brûle) ne dépendent pas du jet",
    "Vide vorace": "pas attirée ; les 5d10 de force (entrer ou commencer son tour dans la sphère) "
                   "ne dépendent pas du jet",
    "Châtiment du ban (2024)": "toujours",     # dégâts de l'attaque ; le JS de Charisme n'évite que le bannissement
}


# v57 (vérification des règles demandée par l'utilisateur) : valeurs contraires au texte officiel du sort. Appliquées
# d'office en fin de fusion ; une valeur None retire la clé.
NO_SAVE = {"test": "", "js_succes": None, "sans_js": True}                # le JS cité n'est pas imposé à la cible au lancement
ALWAYS = {"js_succes": "toujours"}                       # le JS n'évite que l'effet, jamais les dégâts
HALF = {"js_succes": "moitie"}
SUMMONED = {"test": "", "degats": "", "type_degats": "", "js_succes": None}
CORRECTIONS = {
    # sorts de soutien : « avantage aux jets de sauvegarde de… », la cible n'en fait aucun
    "Hâte": NO_SAVE, "Hâte (2024)": NO_SAVE, "Lueur d'espoir": NO_SAVE, "Lueur d'espoir (2024)": NO_SAVE,
    "Protection contre le poison": NO_SAVE, "Protection contre le poison (2024)": NO_SAVE,
    "Cercle de pouvoir": NO_SAVE, "Cercle de pouvoir (2024)": NO_SAVE,
    "Sanctuaire": NO_SAVE, "Sanctuaire (2024)": NO_SAVE,        # JS de ceux qui attaquent la créature protégée
    "Aura sacrée": NO_SAVE, "Aura sacrée (2024)": NO_SAVE,      # JS du fiélon ou mort-vivant qui la touche
    "Arme sacrée": NO_SAVE, "Fontaine de lune": NO_SAVE,        # JS au renvoi de l'arme / en réaction, plus tard
    "Foulée d'Ashardalon": NO_SAVE,
    "Danse irrésistible d'Otto": NO_SAVE,                       # 2014 : pas de JS initial (JS de Sagesse par une action)
    "Rayon affaiblissant": {"test": "A", "js_succes": "aucun"},  # 2014 : attaque de sort à distance
    "Contagion": {"test": "AC", "js_succes": "aucun"},           # 2014 : attaque de sort au corps à corps
    # châtiments 2024 : dégâts supplémentaires de l'attaque, comme en 2014
    "Châtiment calcinant (2024)": ALWAYS, "Châtiment courroucé (2024)": ALWAYS,
    "Châtiment tonitruant (2024)": ALWAYS, "Châtiment aveuglant (2024)": ALWAYS, "Châtiment de stupeur": ALWAYS,
    "Métal brûlant (2024)": ALWAYS, "Voracité de Hadar (2024)": ALWAYS,
    "Vague tonnante (2024)": HALF, "Grêle d'épines (2024)": HALF, "Glyphe de protection (2024)": HALF,
    "Assassin imaginaire (2024)": HALF, "Sphère de vitriol (2024)": HALF,
    "Symbole (2024)": HALF, "Mur prismatique (2024)": {"test": "Dex", "js_succes": "moitie"},
    "Flèche de foudre (2024)": {"test": "Arme", "js_succes": "aucun"},   # l'attaque d'arme ; l'éclaboussure a son JS
    "Tempête vengeresse": {"js_succes": "aucun"}, "Tempête vengeresse (2024)": {"js_succes": "aucun"},
    "Rupture de la réalité": {"js_succes": "aucun"},
    "Ossements de la Terre": {"js_succes": "aucun"},            # soulevée ; 6d6 seulement contre un plafond
    "Tremblement de terre": {"test": "Dex"},                    # Con : seulement ceux qui se concentrent
    "Châtiment courroucé": {"sup": None, "sup_pas": None},      # 2014 : rien aux niveaux supérieurs
    "Onde pulsée": {"sup": "1d6", "sup_pas": 1},
    "Projectile magique de Jim": {"projectiles": 3, "sup_projectiles": 1, "rayons": False},
    # v66 : l'attaque et les dés lus dans le texte sont ceux de la créature appelée, pas du sort
    "Convocation de dragon": SUMMONED,
    "Appel de destrier (2024)": SUMMONED, "Convocation de bête (2024)": SUMMONED, "Convocation de céleste (2024)": SUMMONED,
    "Convocation d'élémentaire (2024)": SUMMONED, "Convocation de fiélon (2024)": SUMMONED,
    "Convocation de mort-vivant (2024)": SUMMONED, "Convocation de démon majeur": NO_SAVE,   # JS à la fin des tours du démon
    "Animation d'objets (2024)": dict(SUMMONED, sup_texte="Dégâts du Coup : +1d4 (taille M ou moins), +1d6 (G) ou +1d12 (TG) "
                                                          "par niveau au-delà du 5e"),
    "Invocation d'élémentaire (2024)": {"degats": "8d8", "type_degats": "au choix", "sup": "2d8", "sup_pas": 1},
    "Invocation de céleste (2024)": {"sup": "1d12", "sup_pas": 1},
    # deux types de dégâts en même temps (rules.second_damage) ; `sup2` : le second type augmente aussi
    "Colonne de flamme (2024)": {"type_degats": "feu (+5d6 radiant)", "sup2": "1d6"},
    "Tempête de grêle (2024)": {"type_degats": "contondant (+4d6 froid)"},
    "Vague destructrice (2024)": {"type_degats": "tonnerre (+5d6 radiant ou nécrotique)"},
    "Nuée de météores (2024)": {"type_degats": "feu (+20d6 contondant)"},
    "Tempête radieuse de Jallarzi": {"type_degats": "radiant (+2d10 tonnerre)", "sup2": "1d10"},
    "Épée de Mordenkainen (2024)": {"degats": "4d12", "mod": True},
    # type au choix ou tiré au sort, comme en 2014 (un seul type était gardé)
    "Rayons prismatiques (2024)": {"type_degats": "selon la couleur", "js_succes": "moitie"},
    "Esprits gardiens (2024)": {"type_degats": "radiant ou nécrotique"},
    "Bouclier de feu (2024)": {"type_degats": "feu ou froid"},
}


def apply_corrections(db) -> None:
    for name, fix in CORRECTIONS.items():
        spell = db.spells.get(name)
        for k, v in fix.items() if spell is not None else ():
            if v is None:
                spell.pop(k, None)
            else:
                spell[k] = v


_MORE_TARGETS = re.compile(r"(?:cibler?|affecter) une (?:creature|bete)(?: consentante)? (?:supplementaire|de plus)")


def apply_more_targets(db) -> None:
    """« Vous pouvez cibler une créature supplémentaire par niveau d'emplacement » : dit dans la fenêtre du sort même
    quand aucune donnée ne le portait (Cécité/Surdité, Amélioration de caractéristique, Grande foulée…)."""
    for spell in db.spells.values():
        lvl = int(spell.get("niveau") or 0)
        if lvl and not spell.get("sup_texte") and not spell.get("sup") and \
                _MORE_TARGETS.search(norm(spell.get("description_complete") or spell.get("description") or "")):
            spell["sup_texte"] = "Une cible supplémentaire par niveau au-delà du {}{}".format(lvl, "er" if lvl == 1 else "e")


def apply_save_rules(db) -> list[str]:
    """Pose `js_succes` sur les sorts de SAVE_RULES qui n'en ont pas ; renvoie les sorts modifiés."""
    done = []
    apply_corrections(db)
    apply_more_targets(db)
    for name, rule in SAVE_RULES.items():
        spell = db.spells.get(name)
        if spell is not None and not spell.get("js_succes"):
            spell["js_succes"] = rule
            done.append(name)
    ice = db.spells.get("Couteau de glace (2024)")       # surclassement : +1d6 à l'explosion, pas aux dégâts perforants
    if ice is not None and ice.pop("sup", None):
        done.append("Couteau de glace (2024)")
    return done
