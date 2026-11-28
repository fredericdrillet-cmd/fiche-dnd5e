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
    if sp.get("test") in ("A", "AC") and not SPELL_ATTACK.search(full):
        sp["test"] = ""                                  # « jet d'attaque » d'un tiers : pas une attaque de sort
    if not sp.get("test") and not SPELL_ATTACK.search(base):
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
