"""
Ménagerie : familiers, compagnons de classe et invocations (data/Familiers_Invocations.json) — logique pure.

    - formules de mise à l'échelle (« 14 + BM », « 5 + (5 * class_level) », « 1d8 + 4 + spell_level »…)
      évaluées de façon sûre (aucun eval Python : petit interpréteur d'expressions) ;
    - fiche calculée d'une entité : CA, PV max, vitesses, caractéristiques, sauvegardes, compétences, attaques
      (bonus au toucher, dégâts, DD) ajustées au bonus de maîtrise, au niveau de classe, à la caractéristique
      d'incantation du personnage ou au niveau du sort de convocation ;
    - inclusion automatique (Esprit du feu sauvage du Cercle des Fournaises) et conseils contextuels
      (Maître des bêtes, Forgeur d'armes, Artilleur, Lame maudite, Pacte de la chaîne).
"""
from __future__ import annotations

import ast
import math
import operator
import re
import uuid
from typing import Optional

from . import dice as D
from . import rules as R
from .rules import norm
from .features_2024 import sub_norm_of

TYPE_LABELS = {"familiar": "Familiers", "class_companion": "Compagnons de classe", "summons": "Invocations",
               "mount": "Montures"}
AB_KEYS = {"str": "Force", "dex": "Dextérité", "con": "Constitution", "int": "Intelligence", "wis": "Sagesse",
           "cha": "Charisme"}
SPEED_LABELS = {"walk": "Marche", "fly": "Vol", "swim": "Nage", "climb": "Escalade", "burrow": "Creusement",
                "hover": "Vol stationnaire"}
SIZE_LABELS = {"TP": "Très petite", "P": "Petite", "M": "Moyenne", "G": "Grande", "TG": "Très grande",
               "Gig": "Gigantesque"}
STATUSES = ["Actif", "Congédié", "À 0 PV", "Inconscient"]

# ------------------------------------------------------------------------------------------------ formules
_OPS = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul, ast.Div: operator.truediv,
        ast.FloorDiv: operator.floordiv, ast.USub: operator.neg, ast.UAdd: operator.pos}
_FUNCS = {"floor": math.floor, "ceil": math.ceil, "max": max, "min": min}


def _eval_node(node, ctx: dict):
    if isinstance(node, ast.Expression):
        return _eval_node(node.body, ctx)
    if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
        return node.value
    if isinstance(node, ast.Name):
        if node.id in ctx:
            return ctx[node.id]
        raise ValueError(node.id)
    if isinstance(node, ast.BinOp) and type(node.op) in _OPS:
        return _OPS[type(node.op)](_eval_node(node.left, ctx), _eval_node(node.right, ctx))
    if isinstance(node, ast.UnaryOp) and type(node.op) in _OPS:
        return _OPS[type(node.op)](_eval_node(node.operand, ctx))
    if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id in _FUNCS:
        return _FUNCS[node.func.id](*[_eval_node(a, ctx) for a in node.args])
    raise ValueError("expression non autorisée")


def eval_formula(expr, ctx: dict) -> Optional[int]:
    """« 14 + BM » -> 16 ; None si la formule n'est pas calculable (texte libre, dés…)."""
    if expr is None:
        return None
    if isinstance(expr, (int, float)):
        return int(expr)
    text = str(expr).strip()
    for candidate in (text, re.sub(r"\s+\([^()]*\)\s*$", "", text)):   # 2e essai sans note finale « (Lien primal) »
        try:
            return int(math.floor(_eval_node(ast.parse(candidate, mode="eval"), ctx)))
        except (ValueError, SyntaxError, TypeError, ZeroDivisionError, KeyError):
            continue
    return None


_DICE = re.compile(r"(\d*)d(\d+)")


def eval_dice(expr: str, ctx: dict) -> tuple[str, int, str]:
    """« 1d8 + 4 + spell_level (+1d6 force) » -> ('1d8', 4 + niveau, '+1d6 force') : dés, bonus fixe, note."""
    text = str(expr or "")
    note = ""
    m = re.search(r"\s+\(([^()]*)\)\s*$", text)       # « (+1d6 force) » : dégâts annexes, gardés en note
    if m:
        words = re.findall(r"[A-Za-zÀ-ÿ_]+", m.group(1))
        if _DICE.search(m.group(1)) or any(w not in ctx and w not in _FUNCS for w in words):
            note, text = m.group(1).strip(), text[:m.start()]
    dice = [x.group(0) for x in _DICE.finditer(text)]
    flat_expr = _DICE.sub("0", text).strip() or "0"
    flat = eval_formula(flat_expr, ctx)
    return "+".join(dice), (flat or 0), note


def split_damage(text: str) -> tuple[str, int]:
    """« 1d6+2 » -> ('1d6', 2) ; « 1 » -> ('', 1)."""
    groups, flat = D.parse_damage(text or "")
    dice = "+".join("{}d{}".format(n, s) if sign > 0 else "-{}d{}".format(n, s) for sign, n, s in groups)
    return dice, flat


def join_damage(dice: str, flat: int) -> str:
    if not dice:
        return str(max(0, flat))
    return dice + ("{:+d}".format(flat) if flat else "")


# ------------------------------------------------------------------------------------------------ sorts de convocation
# v54 : nom du sort dans la base -> nom de la source dans Familiers_Invocations.json (traductions différentes)
SUMMON_ALIASES = {"convocation de rejeton d'ombre": "convocation d'engeance de l'ombre",
                  "convocation d'artificiel": "convocation de creature artificielle",
                  "invocation d'etres sylvestres": "invocation d'etres des bois"}
# 2024 : ces sorts n'appellent plus de créatures (esprit ou zone d'effet décrits par le sort)
NO_CREATURE_2024 = {"invocation d'animaux", "invocation d'elementaires mineurs", "invocation d'etres des bois",
                    "invocation de fee", "invocation d'elementaire", "invocation de celeste"}
# sorts dont la version 2024 appelle une autre créature (sources marquées "edition": 2024)
EDITION_2024_ONLY = {"appel de destrier", "convocation de dragon", "animation d'objets"}   # v54 : Esprit draconique 2024
# tuiles de classe qui lancent un sort de convocation (Compagnon sauvage : Appel de familier, forme féerique)
FEATURE_SUMMONS = {"cap:invocation_loyale": "Invocation d'animaux",
                   "cap:compagnon_sauvage": "Appel de familier", "cap:compagnon_sauvage_druide": "Appel de familier",
                   "cap:compagnon_sauvage_druide_sort": "Appel de familier"}
# créatures par facteur de puissance (Invocation d'animaux, d'élémentaires mineurs, d'êtres des bois — 2014)
# v66 : Animation d'objets — ce que compte un objet de cette taille (2014 : sur 10, +2 par niveau ; 2024 : sur le
# modificateur d'incantation)
_OBJECTS = {"objet_anime_tp": 1, "objet_anime_p": 1, "objet_anime_m": 2, "objet_anime_g": 4, "objet_anime_tg": 8,
            "objet_anime_2024_m": 1, "objet_anime_2024_g": 2, "objet_anime_2024_tg": 3}
_BY_CR = {"0": 8, "1/8": 8, "1/4": 8, "1/2": 4, "1": 2, "2": 1}
_SCALE = {"invocation d'animaux": (3, {5: 2, 7: 3, 9: 4}), "invocation d'elementaires mineurs": (4, {6: 2, 8: 3}),
          "invocation d'etres des bois": (4, {6: 2, 8: 3}), "convocation de demons mineurs": (3, {6: 2, 8: 3})}


def spell_base(name: str) -> str:
    """« Invocation d'animaux (2024) » -> « invocation d'animaux » (normalisé, alias appliqué)."""
    base = norm(re.sub(r"\s*\(.*\)\s*$", "", name or ""))
    return SUMMON_ALIASES.get(base, base)


# v54 : capacités de classe qui font apparaître une créature (tuile « cap:<id> ») :
# entité, choix éventuel, nombre maximal (0 = illimité), fin au repos long, tour de jeu, PV fixés, nom
FEATURE_CREATURES = {
    "cap:invoquer_drake": {"entite": "compagnon_drake", "choix": ("Acide", "Feu", "Foudre", "Froid", "Poison"),
                           "question": "Essence draconique du drake ?", "max": 1, "nom": "Drake ({})"},
    "cap:spectre_maudit": {"entite": "spectre_maudit", "max": 1, "fin": "repos long",
                           "tour": "Sa propre initiative ; obéit à vos ordres verbaux (sans action)"},
    "cap:chien_presage": {"entite": "loup_sanguinaire", "max": 1, "nom": "Chien de mauvais augure",
                          "pv_temp": ("Ensorceleur", 2),
                          "tour": "Agit à votre tour ; ne se déplace et n'attaque que vers sa cible"},
    "cap:representation_animee": {"entite": "objet_dansant", "max": 1},
    "cap:animation_fongique": {"entite": "zombi", "max": 0, "pv_max": 1, "nom": "Zombi fongique",
                               "tour": "Agit juste après vous ; seulement l'action Attaquer"},
    "cap:esprit_feu": {"entite": "esprit_feu_sauvage", "max": 1, "des": True},
}
NO_COMMAND = {"spectre_maudit"}                          # compagnon de classe qui obéit sans coûter d'action
# Maître des bêtes 2014 (PHB) : aptitudes du compagnon selon le niveau de rôdeur
RANGER_2014_FEATURES = (
    (7, "Entraînement exceptionnel : quand vous ne lui ordonnez pas d'attaquer, vous pouvez utiliser votre action "
        "bonus pour lui faire prendre l'action Foncer, Se désengager ou Aider ; ses attaques comptent comme magiques."),
    (11, "Fureur bestiale : lorsque vous lui ordonnez d'Attaquer, il effectue deux attaques (ou l'action Attaques "
         "multiples s'il en a une)."),
    (15, "Partage des sorts : un sort qui vous cible peut aussi cibler votre compagnon s'il se trouve à 9 m ou moins."),
)
PERMANENT_SUMMONS = {"appel de destrier", "appel de destrier superieur", "capacite:invoquer_drake"}
THRALL_SPELLS = {"animation des morts", "creation de mort-vivant"}


def summon_count(base: str, ent: dict, level: int, thralls: bool = False, mod: int = 0) -> int:
    """Nombre de créatures appelées par un emplacement de ce niveau (« jusqu'à »)."""
    eid = ent.get("id", "")
    if base == "animation des morts":
        return 1 + 2 * max(0, level - 3) + (1 if thralls else 0)   # Serviteurs morts-vivants : une cible de plus
    if base == "creation de mort-vivant":
        if eid == "goule":
            return max(3, level - 3)
        if eid in ("bleme", "necrophage"):
            return 2 if level < 9 else 3
        if eid == "momie":
            return 2
    if base == "animation d'objets":                      # 0 : trop grand pour ce lanceur
        return (max(1, mod) if "2024" in eid else 10 + 2 * max(0, level - 5)) // _OBJECTS.get(eid, 1)
    if base == "serviteur miniature":
        return 1 + 2 * max(0, level - 3)
    if base in _SCALE:
        lvl0, mult = _SCALE[base]
        k = max([1] + [m for lv, m in mult.items() if level >= lv])
        return _BY_CR.get(str(ent.get("cr")), 1) * k
    return 1


# ------------------------------------------------------------------------------------------------ moteur

# v54 : actions d'un familier (Appel de familier), qui agit normalement à sa propre initiative ; v63 (règle de la table,
# demande de l'utilisateur) : il peut aussi attaquer — chaque bouton rappelle l'effet de l'action
FAMILIAR_ACTIONS = [
    {"nom": "Aider", "icone": "🤝", "type": "Action",
     "effet": "Un allié à 1,50 m de la cible du familier a l'avantage à sa prochaine attaque contre elle (avant le "
              "début du prochain tour du familier) ; ou l'avantage au prochain test de caractéristique d'un allié."},
    {"nom": "Se cacher", "icone": "🫥", "type": "Action",
     "effet": "Test de Dextérité (Discrétion) du familier (bouton « Tests et compétences ») contre la Sagesse "
              "(Perception) passive des ennemis."},
    {"nom": "Chercher", "icone": "🔍", "type": "Action",
     "effet": "Test de Sagesse (Perception) ou d'Intelligence (Investigation) du familier ; vous pouvez voir et "
              "entendre par ses sens (votre action, jusqu'au début de votre prochain tour)."},
    {"nom": "Interagir / utiliser un objet", "icone": "✋", "type": "Action",
     "effet": "Manipuler un petit objet à sa mesure (ouvrir, saisir, déplacer, actionner) ; une interaction simple "
              "est gratuite pendant son déplacement."},
    {"nom": "Esquiver", "icone": "🛡", "type": "Action",
     "effet": "Jusqu'à son prochain tour, les attaques contre lui ont un désavantage et il a l'avantage aux JS de "
              "Dextérité."},
    {"nom": "Se désengager", "icone": "↩", "type": "Action",
     "effet": "Son déplacement ne provoque pas d'attaque d'opportunité ce tour-ci."},
    {"nom": "Foncer", "icone": "💨", "type": "Action",
     "effet": "Déplacement supplémentaire égal à sa vitesse ce tour-ci."},
    {"nom": "Transmettre un sort de contact", "icone": "✨", "type": "Réaction",
     "effet": "Quand vous lancez un sort de contact, le familier à 30 m ou moins le transmet avec sa réaction, "
              "comme s'il était le lanceur ; jet d'attaque éventuel avec vos modificateurs."},
]



def weak_blow(ent: dict) -> dict:
    """v63 (demande de l'utilisateur : « que toutes les créatures convoquées puissent attaquer, même si les dégâts sont
    faibles ») : attaque d'une créature dont la fiche n'en a aucune (crapaud, hippocampe, lutin, drone…)."""
    st = ent.get("stats") or {}
    hit = 2 + max((int(st.get(k) or 10) - 10) // 2 for k in ("str", "dex"))
    return {"name": "Coup", "description": "Attaque d'arme au corps à corps : {:+d} au toucher, allonge 1,5 m, une cible. "
            "Touché : 1 dégât contondant.".format(hit), "activation": "action", "uses": None, "attack_type": "melee",
            "attack_bonus": hit, "range": "1.5m", "damage_dice": "1", "damage_type": "Contondant",
            "extra_damage_dice": "", "extra_damage_type": "", "save": None}


def is_familiar(inst: dict, ent: dict) -> bool:
    """Vrai familier (Appel de familier, ou ajouté à la main) ; un quasit de Convocation de démons mineurs n'en est pas un."""
    return ent.get("entity_type") == "familiar" and (inst.get("sort") or "appel de familier") == "appel de familier"


class CompanionsMixin:
    """Mélangé à Engine : ménagerie du personnage (ch.menagerie) et fiches calculées des entités."""

    # ---------------------------------------------------------------- catalogue
    def entity(self, entity_id: str) -> Optional[dict]:
        return getattr(self.db, "entities", {}).get(entity_id)

    def entities_of_type(self, entity_type: str) -> list[dict]:
        return sorted((e for e in getattr(self.db, "entities", {}).values() if e["entity_type"] == entity_type),
                      key=lambda e: norm(e["name"]))

    # ---------------------------------------------------------------- ménagerie
    def menagerie_add(self, entity_id: str, name: str = "", auto: bool = False) -> Optional[dict]:
        ent = self.entity(entity_id)
        if ent is None:
            return None
        inst = {"uid": uuid.uuid4().hex[:10], "id": entity_id, "nom": name or ent["name"], "pv": None,
                "pv_temp": 0, "statut": "Actif", "niveau_sort": None, "auto": bool(auto)}
        scaling = ent.get("scaling") or {}
        if scaling.get("spell_level_min"):
            inst["niveau_sort"] = int(scaling["spell_level_min"])
        self.ch.menagerie.append(inst)
        with self.batch():                               # v55 : lecture seule, après l'ajout
            inst["pv"] = self.entity_sheet(inst)["pv_max"]
        return inst

    # ---------------------------------------------------------------- v54 : créatures appelées par un sort
    def mighty_summoner(self) -> bool:
        """Druide du Cercle du Berger niveau 6 (2014) : bêtes et fées convoquées renforcées."""
        e = self.ch.find_class("Druide")
        return bool(e and e["niveau"] >= 6 and "berger" in norm(e.get("sous_classe", "")))

    def undead_thralls_level(self) -> int:
        """Niveau de magicien si Serviteurs morts-vivants s'applique (École de la Nécromancie 2014, niveau 6+)."""
        e = self.ch.find_class("Magicien")
        if not e or e["niveau"] < 6 or self.sheet_edition == 2024 or "necromancie" not in norm(e.get("sous_classe", "")):
            return 0
        return e["niveau"]

    def summon_options(self, spell_name: str, level: int = 0) -> list[dict]:
        """Créatures que le sort fait apparaître : [{id, nom, nombre, note}] (vide si le sort n'en appelle pas)."""
        ents = getattr(self.db, "entities", {}) or {}
        spell = self.db.find_spell(spell_name) or {}
        is_2024 = str(spell.get("edition", "")) == "2024" or (spell_name or "").rstrip().endswith("(2024)")
        base = spell_base(spell.get("nom") or spell_name)
        level = int(level or spell.get("niveau") or 0)
        if is_2024 and base in NO_CREATURE_2024:
            return []
        chain = norm(getattr(self.ch, "pacte", "") or "") == norm("Pacte de la chaîne")
        out = []
        for e in ents.values():
            for src in (e.get("summon_info") or {}).get("sources", []):
                if src.get("kind") != "spell" or spell_base(src["name"]) != base:
                    continue
                if (int(src.get("edition") or 2014) == 2024) != (is_2024 and base in EDITION_2024_ONLY):
                    continue                              # Appel de destrier 2024 : destrier d'outre-monde seul
                if level and int(src.get("level_min") or 0) > level:
                    continue
                tag = norm(src["name"])
                if "pacte de la chaine" in tag and not chain:
                    continue
                note = "accord du MJ" if "variante" in tag else "Pacte de la chaîne" if "pacte" in tag else ""
                count = summon_count(base, e, level, base == "animation des morts" and bool(self.undead_thralls_level()),
                                     self.mod(self._caster_ability()))
                if count:
                    out.append({"id": e["id"], "nom": e["name"], "nombre": count, "note": note, "fp": e.get("cr")})
                break
        return sorted(out, key=lambda o: (o["note"] != "", norm(o["nom"])))

    def summon_cast(self, spell_name: str, level: int, entity_id: str, count: int = 1, brief: bool = False) -> list[dict]:
        """Ajoute les créatures appelées à la ménagerie (onglet Familiers / Invocations). Un nouvel Appel de
        familier remplace l'ancien familier ; un sort de concentration relancé remplace ses créatures.
        `brief` (v80) : lancé sans concentration — la créature reste 1 minute (10 rounds)."""
        spell = self.db.find_spell(spell_name) or {}
        base = spell_base(spell.get("nom") or spell_name)
        conc = bool(spell.get("concentration")) or "concentration" in norm(str(spell.get("duree", "")))
        conc = conc and not brief
        if conc or base.startswith("appel de familier") or base == "appel de destrier":
            self.ch.menagerie = [m for m in self.ch.menagerie if m.get("sort") != base]
        ent = self.entity(entity_id) or {}
        out = []
        count = max(1, int(count))
        for i in range(count):
            inst = self.menagerie_add(entity_id, "{} {}".format(ent.get("name", ""), i + 1) if count > 1 else "")
            if inst is None:
                break
            inst.update(sort=base, sort_nom=spell.get("nom") or spell_name, concentration=conc)
            if brief:
                inst["tours"] = 10
            if inst.get("niveau_sort") is not None and level:
                inst["niveau_sort"] = max(int(inst["niveau_sort"]), int(level))
            inst["pv"] = self.entity_sheet(inst)["pv_max"]    # fiche du sort (pas celle d'un compagnon de même id)
            out.append(inst)
        return out

    def dismiss_concentration_summons(self, spell_name: str) -> list[str]:
        """Concentration rompue : les créatures du sort disparaissent. Renvoie leurs noms."""
        base = spell_base(spell_name)
        gone = [m["nom"] for m in self.ch.menagerie if m.get("concentration") and m.get("sort") == base]
        if gone:
            self.ch.menagerie = [m for m in self.ch.menagerie
                                 if not (m.get("concentration") and m.get("sort") == base)]
        return gone

    def tick_summons(self, rounds: int = 1) -> list[str]:
        """v80 — créatures appelées pour 1 minute : `rounds` rounds passent ; noms de celles qui disparaissent."""
        gone = []
        for m in list(self.ch.menagerie):
            if m.get("tours"):
                m["tours"] = int(m["tours"]) - int(rounds)
                if m["tours"] <= 0:
                    gone.append(m["nom"])
                    self.ch.menagerie = [x for x in self.ch.menagerie if x is not m]
        return gone

    def menagerie_remove(self, uid: str) -> None:
        self.ch.menagerie = [m for m in self.ch.menagerie if m.get("uid") != uid]

    def menagerie_get(self, uid: str) -> Optional[dict]:
        return next((m for m in self.ch.menagerie if m.get("uid") == uid), None)

    def menagerie_sync(self) -> None:
        """Inclusion automatique (Esprit du feu sauvage) ; retrait des entrées automatiques devenues caduques
        (changement de classe / sous-classe). Entrées inconnues du fichier JSON : retirées."""
        ents = getattr(self.db, "entities", {})
        if not ents:
            return
        self.ch.menagerie = [m for m in self.ch.menagerie if m.get("id") in ents]
        self._adopt_ranger_companion()
        wanted = {eid for eid, ok in self.auto_entities().items() if ok}
        self.ch.menagerie = [m for m in self.ch.menagerie if not m.get("auto") or m["id"] in wanted]
        have = {m["id"] for m in self.ch.menagerie if not m.get("sort")}   # une créature convoquée ne compte pas
        for eid in sorted(wanted - have):
            self.menagerie_add(eid, auto=True)
        kept = [m for m in self.ch.menagerie if not m.get("sort")]
        with self._same_state_batch():                   # v55 : lecture seule — modificateurs calculés une fois
            tops = [self.entity_sheet(m)["pv_max"] for m in kept]
        for m, top in zip(kept, tops):                   # v54 : PV max qui suivent le niveau (montée de niveau)
            known = m.get("pv_max_connu")
            if known is not None and known != top and m.get("pv") is not None:
                m["pv"] = max(0, min(top, int(m["pv"]) + top - int(known)))
            m["pv_max_connu"] = top

    PRIMAL_2024 = {"Bête de la terre": "esprit_terre", "Bête de la mer": "esprit_mer", "Bête du ciel": "esprit_ciel"}

    def primal_companion_2024(self) -> str:
        """2024 : identifiant du compagnon primitif choisi (Maître des bêtes niveau 3+), "" sinon."""
        e = self.ch.find_class("Rôdeur")
        if self.sheet_edition != 2024 or not e or e["niveau"] < 3 or "maitre des betes" not in norm(
                e.get("sous_classe", "")):
            return ""
        picked = (self.ch.options_classe or {}).get("compagnon_primitif", [])
        return self.PRIMAL_2024.get(picked[0], "") if picked else ""

    def primal_option_set(self) -> Optional[dict]:
        e = self.ch.find_class("Rôdeur")
        if self.sheet_edition != 2024 or not e or e["niveau"] < 3 or "maitre des betes" not in norm(
                e.get("sous_classe", "")):
            return None
        return {"key": "compagnon_primitif", "label": "Compagnon primitif (Maître des bêtes 2024)", "total": 1,
                "options": {"Bête de la terre": "Terrestre : 12 m, escalade ; Charge (à terre).",
                            "Bête de la mer": "Aquatique : nage 18 m, respiration aquatique ; Étreinte (agrippé).",
                            "Bête du ciel": "Volante : vol 18 m ; Survol (pas d'attaque d'opportunité)."},
                "chosen": list((self.ch.options_classe or {}).get("compagnon_primitif", []))[:1]}

    # ---------------------------------------------------------------- v54 : compagnon du rôdeur (Maître des bêtes 2014)
    RANGER_KEY = "compagnon_rodeur"
    BEAST_SIZES = ("TP", "P", "M")

    def _beast_master_2014(self) -> int:
        e = self.ch.find_class("Rôdeur")
        if self.sheet_edition == 2024 or not e or e["niveau"] < 3 or "maitre des betes" not in norm(
                e.get("sous_classe", "")):
            return 0
        return e["niveau"]

    def ranger_beasts_2014(self) -> dict[str, str]:
        """{libellé: id} des compagnons possibles : bête de FP 1/4 ou moins, de taille moyenne ou inférieure
        (PHB) ; bêtes primitives si les options de Tasha s'appliquent."""
        out = {}
        if self.rule_active("options_tasha"):
            for label, eid in self.PRIMAL_2024.items():
                if self.entity(eid):
                    out["{} (compagnon primal, Tasha)".format(label)] = eid
        beasts = sorted((e for e in getattr(self.db, "entities", {}).values()
                         if norm(e.get("type", "")).startswith("bete") and str(e.get("cr")) in ("0", "1/8", "1/4")
                         and e.get("size") in self.BEAST_SIZES and e.get("category") != "pact_chain"),
                        key=lambda e: norm(e["name"]))
        for e in beasts:
            out.setdefault("{} (FP {})".format(e["name"], e["cr"]), e["id"])
        return out

    def ranger_companion_2014(self) -> str:
        """Identifiant du compagnon choisi par le Maître des bêtes 2014 (niveau 3+), "" sinon."""
        if not self._beast_master_2014():
            return ""
        picked = (self.ch.options_classe or {}).get(self.RANGER_KEY, [])
        return self.ranger_beasts_2014().get(picked[0], "") if picked else ""

    def is_ranger_companion(self, inst: dict) -> bool:
        """Instance du compagnon PHB 2014 (bête ordinaire renforcée par le niveau de rôdeur)."""
        eid = self.ranger_companion_2014()
        return bool(eid) and inst.get("id") == eid and not inst.get("sort") and eid not in self.PRIMAL_2024.values()

    def _adopt_ranger_companion(self) -> None:
        """Ancienne fiche 2014 : une seule bête possible déjà ajoutée à la main devient le compagnon choisi."""
        if not self._beast_master_2014() or (self.ch.options_classe or {}).get(self.RANGER_KEY):
            return
        by_id = {eid: label for label, eid in self.ranger_beasts_2014().items()}
        found = {m["id"] for m in self.ch.menagerie if not m.get("sort") and m.get("id") in by_id}
        if len(found) == 1:
            self.ch.options_classe = dict(self.ch.options_classe or {})
            self.ch.options_classe[self.RANGER_KEY] = [by_id[found.pop()]]

    def ranger_option_set(self) -> Optional[dict]:
        if not self._beast_master_2014():
            return None
        beasts = self.ranger_beasts_2014()
        opts = {}
        for label, eid in beasts.items():
            e = self.entity(eid) or {}
            if eid in self.PRIMAL_2024.values():
                opts[label] = "Suit votre niveau de rôdeur : CA 13 + BM, PV 5 + 5 × niveau, attaque au modificateur " \
                              "des sorts. Remplace le Compagnon du rôdeur (option de Tasha)."
            else:
                atk = ", ".join("{} {}".format(a["name"], a.get("damage_dice", "")) for a in e.get("actions") or []
                                if a.get("attack_type") not in (None, "none"))
                opts[label] = "CA {} · PV {} · {}{}".format(e.get("ac"), e.get("hp_base"), atk or "aucune attaque",
                                                           " — renforcé par votre niveau de rôdeur.")
        return {"key": self.RANGER_KEY, "label": "Compagnon du rôdeur (Maître des bêtes 2014)", "total": 1,
                "options": opts, "chosen": list((self.ch.options_classe or {}).get(self.RANGER_KEY, []))[:1]}

    def auto_entities(self) -> dict[str, bool]:
        """Entités ajoutées d'office : {id: condition remplie}."""
        art = self.ch.find_class("Artificier")
        smith = bool(art and art["niveau"] >= 3 and "forgeur d'armes" in sub_norm_of(art))
        drone = bool(art and art["niveau"] >= 3 and "automaturge" in sub_norm_of(art))
        # v54 : défenseur d'acier et drone d'office ; l'esprit du feu sauvage vient de sa tuile (1 heure)
        out = {"esprit_feu_sauvage": False, "defenseur_acier": smith, "drone_automaturge": drone,
               "drone_automaturge_2": drone and art["niveau"] >= 9}            # Réseau maillé : 2e drone
        primal = self.primal_companion_2024()                 # v52 : compagnon primitif 2024 choisi
        for eid in self.PRIMAL_2024.values():
            out[eid] = eid == primal
        ranger = self.ranger_companion_2014()             # v54 : compagnon du rôdeur 2014 choisi
        if ranger:
            out[ranger] = True
        return out

    def companion_hints(self) -> list[dict]:
        """Conseils contextuels : [{niveau: 'warning'|'info', texte, recommandes: [ids]}]."""
        out = []
        have = {m["id"] for m in self.ch.menagerie}

        def sub_of(cls: str) -> tuple[int, str]:
            e = self.ch.find_class(cls)
            return (e["niveau"], sub_norm_of(e)) if e else (0, "")

        rules = []
        lvl, sub = sub_of("Rôdeur")
        if lvl >= 3 and "maitre des betes" in sub and self.sheet_edition == 2024:
            rules.append(("Rôdeur (Maître des bêtes)", ["esprit_terre", "esprit_mer", "esprit_ciel"]))
        # v54 : défenseur d'acier ajouté d'office ; canon occulte créé par sa tuile (En partie)
        # v54 : drake, spectre maudit, chien, objet dansant, zombi fongique, esprit du feu : créés par leur tuile
        if self._beast_master_2014() and not self.ranger_companion_2014():
            out.append({"niveau": "warning", "recommandes": [],
                        "texte": "Rôdeur (Maître des bêtes) : choisissez votre compagnon dans l'onglet Classes "
                                 "(« Compléter les choix… », Compagnon du rôdeur) ; il est ensuite ajouté ici et suit votre niveau de rôdeur."})
        for label, ids in rules:
            ids = [i for i in ids if self.entity(i)]
            if ids and not have & set(ids):
                out.append({"niveau": "warning", "recommandes": ids,
                            "texte": "{} : votre classe / sous-classe vous permet de lier un compagnon spécifique. "
                                     "Veuillez le sélectionner parmi les compagnons recommandés : {}.".format(
                                         label, ", ".join(self.entity(i)["name"] for i in ids))})
        lvl, sub = sub_of("Guerrier")
        mounts = [e["id"] for e in getattr(self.db, "entities", {}).values() if e.get("entity_type") == "mount"]
        if lvl >= 3 and "cavalier" in sub and mounts and not have & set(mounts):
            ids = [i for i in ("cheval_guerre", "cheval_selle", "poney") if i in mounts] or mounts
            out.append({"niveau": "info", "recommandes": ids,
                        "texte": "Guerrier (Cavalier) : Né en selle — ajoutez votre monture à la ménagerie (cheval de "
                                 "guerre, cheval de selle, poney pour une créature de taille Petite…)."})
        if norm(self.ch.pacte) == norm("Pacte de la chaîne"):
            ids = [e["id"] for e in getattr(self.db, "entities", {}).values() if e.get("category") == "pact_chain"]
            if ids and not have & set(ids):
                out.append({"niveau": "info", "recommandes": ids,
                            "texte": "Pacte de la chaîne : votre Appel de familier peut prendre l'une des formes "
                                     "supérieures — {}. Ce familier peut attaquer à la place d'une de vos attaques."
                                     .format(", ".join(self.entity(i)["name"] for i in ids))})
        return out

    def recommended_entities(self) -> set[str]:
        ids = {i for h in self.companion_hints() for i in h["recommandes"]}
        return ids | {eid for eid, ok in self.auto_entities().items() if ok}

    # ---------------------------------------------------------------- contexte de mise à l'échelle
    def _caster_ability(self) -> str:
        casters = self.casters()
        if casters:
            return casters[0]["carac"]
        return max(("Intelligence", "Sagesse", "Charisme"), key=self.mod)

    def scaling_context(self, ent: dict, inst: Optional[dict] = None) -> tuple[dict, dict]:
        """(contexte actuel, contexte de référence du fichier) pour les formules de l'entité."""
        sc = ent.get("scaling") or {}
        ref = dict(sc.get("reference") or {})
        if "spell_attack_bonus" in ref:
            ref.setdefault("spell_attack_modifier", ref["spell_attack_bonus"])
        attr = sc.get("scaling_attribute", "")
        ab = AB_KEYS.get(attr) or self._caster_ability()
        mod = self.mod(ab)
        bm = self.prof
        level = self.class_level(sc["class"]) if sc.get("class") else self.total_level
        cur = {"BM": bm, "class_level": max(1, level), "ability_mod": mod,
               "spell_attack_modifier": bm + mod, "spell_save_dc": 8 + bm + mod}
        for key, name in AB_KEYS.items():
            cur["mod_" + key] = self.mod(name)
        if sc.get("spell_level_min"):
            lvl = int((inst or {}).get("niveau_sort") or sc["spell_level_min"])
            cur["spell_level"] = max(int(sc["spell_level_min"]), min(9, lvl))
        ref.setdefault("BM", 2)
        ref.setdefault("ability_mod", 0)
        for key in AB_KEYS:
            ref.setdefault("mod_" + key, ref.get("ability_mod", 0))
        if "spell_level" not in ref and "spell_level" in cur:
            ref["spell_level"] = int(sc["spell_level_min"])
        ref.setdefault("class_level", cur["class_level"])
        return cur, ref

    # ---------------------------------------------------------------- fiche calculée
    def entity_sheet(self, inst: dict) -> dict:
        ent = self.entity(inst.get("id", "")) or {}
        sc = ent.get("scaling") or {}
        scaled = bool(sc)
        cur, ref = self.scaling_context(ent, inst) if scaled else ({}, {})
        ac = eval_formula(sc.get("ac_formula"), cur) if scaled else None
        hp = eval_formula(sc.get("hp_formula"), cur) if scaled else None
        hp_max = hp if hp else int(ent.get("hp_base") or 1)
        stats = {AB_KEYS[k]: int(v) for k, v in (ent.get("stats") or {}).items() if k in AB_KEYS}
        mods = {ab: R.ability_modifier(v) for ab, v in stats.items()}
        bm_delta = (cur.get("BM", 0) - ref.get("BM", 0)) if scaled and sc.get("class") else 0
        primal = bool(sc.get("checks_and_saves_formula"))
        # sauvegardes
        saves = {}
        for k, name in AB_KEYS.items():
            if name not in mods:
                continue
            if sc.get("saves_formula", {}).get(k) is not None:
                saves[name] = eval_formula(sc["saves_formula"][k], cur)
            elif primal:
                saves[name] = mods[name] + cur.get("BM", 0)
            elif k in (ent.get("saves") or {}):
                saves[name] = int(ent["saves"][k]) + bm_delta
            else:
                saves[name] = mods[name]
        # compétences
        skills = {}
        for name, val in (ent.get("skills") or {}).items():
            skills[name] = int(val) + bm_delta
        for name, f in (sc.get("skills_formula") or {}).items():
            v = eval_formula(f, cur)
            if v is not None:
                skills[name] = v
        checks = {ab: m + (cur.get("BM", 0) if primal else 0) for ab, m in mods.items()}
        # actions (attaques, DD)
        dmg_delta, dice_of_formula = 0, ""
        if scaled and isinstance(sc.get("damage_formula"), str):
            dice_of_formula, cur_flat, _n = eval_dice(sc["damage_formula"], cur)
            _d, ref_flat, _n = eval_dice(sc["damage_formula"], ref)
            dmg_delta = cur_flat - ref_flat
        dc = eval_formula(sc.get("save_dc_formula"), cur) if scaled and sc.get("save_dc_formula") else None
        attack = eval_formula(sc.get("attack_bonus_formula"), cur) if scaled and sc.get("attack_bonus_formula") else None
        actions = []
        for a in ent.get("actions") or []:
            row = dict(a)
            if a.get("attack_type") not in (None, "none") and a.get("attack_bonus") is not None:
                row["attack_bonus"] = attack if attack is not None else a["attack_bonus"]
            if a.get("damage_dice") and (a.get("attack_type") not in (None, "none") or dice_of_formula
                                         and split_damage(str(a["damage_dice"]))[0] == dice_of_formula):
                dice, flat = split_damage(str(a["damage_dice"]))
                if sc.get("dice_per_level"):              # v66 : objet animé 2024, un dé de plus par niveau
                    n, die = dice.split("d")
                    dice = "{}d{}".format(int(n) + cur["spell_level"] - int(sc["spell_level_min"]), die)
                row["damage_dice"] = join_damage(dice, flat + dmg_delta)
            elif a.get("damage_dice") and "spell_level" in cur and norm(a.get("damage_type") or "") == "soins":
                dice, flat = split_damage(str(a["damage_dice"]))   # v67 : Toucher guérisseur, 2d8 + niveau du sort
                row["damage_dice"] = join_damage(dice, flat + cur["spell_level"] - ref["spell_level"])
            if a.get("save"):
                row["save"] = dict(a["save"], dc=dc if dc is not None else a["save"].get("dc"))
            actions.append(row)
        if not any(a.get("attack_type") not in (None, "none") or a.get("damage_dice") for a in actions):
            actions.append(weak_blow(ent))
        size = ent.get("size", "")
        for lvl, s in sorted((sc.get("size_by_level") or {}).items(), key=lambda kv: int(kv[0])):
            if cur.get("class_level", 0) >= int(lvl):
                size = s
        level_feats = [{"name": "Niveau {}".format(lvl), "description": txt}
                       for lvl, txt in sorted((sc.get("level_features") or {}).items(), key=lambda kv: int(kv[0]))
                       if cur.get("class_level", 0) >= int(lvl)]
        temp = eval_formula(sc.get("temp_hp_formula"), cur) if scaled and sc.get("temp_hp_formula") else 0
        pp = eval_formula(sc.get("passive_perception_formula"), cur) if scaled and sc.get("passive_perception_formula") \
            else ent.get("passive_perception")
        multi = eval_formula(sc.get("attacks_per_multiattack"), cur) if scaled and sc.get("attacks_per_multiattack") \
            else None
        if scaled and self.sheet_edition == 2024 and inst.get("id") in self.PRIMAL_2024.values():
            # v52 : compagnon primitif 2024 — CA 13 + Sagesse, dégâts + Sagesse (au lieu du bonus de maîtrise)
            ac = 13 + cur.get("ability_mod", 0)
            if isinstance(sc.get("damage_formula"), str):
                dice, flat, _n = eval_dice(sc["damage_formula"].replace("BM", "ability_mod"), cur)
                for row in actions:
                    if row.get("attack_type") not in (None, "none") and row.get("damage_dice"):
                        row["damage_dice"] = join_damage(dice, flat)
            if cur.get("class_level", 0) >= 11:
                multi = 2                                     # Fureur bestiale : deux Frappes de la bête
        ac_note = ent.get("ac_note", "")
        if not scaled and self.is_ranger_companion(inst):
            # v54 : Compagnon du rôdeur (PHB 2014) — bonus de maîtrise à la CA, aux attaques, aux dégâts, aux
            # sauvegardes et compétences maîtrisées ; PV max = max(normal, 4 × niveau de rôdeur)
            bm, rlvl = self.prof, self._beast_master_2014()
            ac = int(ent.get("ac") or 10) + bm
            ac_note = "{} + BM".format(ent.get("ac_note") or "CA de base").strip()
            hp_max = max(hp_max, 4 * rlvl)
            for row in actions:
                if row.get("attack_type") not in (None, "none"):
                    row["attack_bonus"] = int(row.get("attack_bonus") or 0) + bm
                    if row.get("damage_dice"):
                        dice, flat = split_damage(str(row["damage_dice"]))
                        row["damage_dice"] = join_damage(dice, flat + bm)
            for k, name in AB_KEYS.items():
                if k in (ent.get("saves") or {}):
                    saves[name] = int(ent["saves"][k]) + bm
            skills = {n: int(v) + bm for n, v in (ent.get("skills") or {}).items()}
            cur = dict(cur, BM=bm, class_level=rlvl)
            level_feats.append({"name": "Compagnon du rôdeur (niveau {})".format(rlvl), "description":
                                "+{0} (bonus de maîtrise) à la CA, aux jets d'attaque et de dégâts, aux sauvegardes "
                                "et compétences maîtrisées ; PV max = le plus élevé entre ses PV normaux ({1}) et "
                                "4 × niveau de rôdeur ({2}). Il agit à votre initiative, se déplace seul et ne prend "
                                "que l'action Esquiver tant que vous ne lui ordonnez rien (votre action : Attaquer, "
                                "Foncer, Se désengager ou Aider).".format(bm, int(ent.get("hp_base") or 1), 4 * rlvl)})
            for lvl, txt in RANGER_2014_FEATURES:
                if rlvl >= lvl:
                    level_feats.append({"name": "Niveau {}".format(lvl), "description": txt})
            if rlvl >= 11:
                multi = 2
        if scaled and isinstance(sc.get("repair_formula"), str):   # v54 : Réparation (défenseur d'acier) + BM
            rdice, rflat, _n = eval_dice(sc["repair_formula"], cur)
            for row in actions:
                if norm(row.get("name", "")).startswith("reparation") and rdice:
                    row["damage_dice"] = join_damage(rdice, rflat)
        if inst.get("canon_type"):                         # v54 : canon occulte — seul le type choisi
            explosive = self.class_level("Artificier") >= 9  # Canon explosif : +1d8
            kept = []
            for row in actions:
                if row.get("name") != inst["canon_type"]:
                    continue
                if row["name"] == "Protecteur":
                    row["damage_dice"] = join_damage("1d8", max(1, self.mod("Intelligence")))
                elif explosive and row.get("damage_dice"):
                    row["damage_dice"] = "3d8"
                    row["description"] = str(row.get("description", "")).replace("2d8", "3d8")
                kept.append(row)
            actions = kept
        fspec = FEATURE_CREATURES.get(inst.get("capacite", ""), {})
        if fspec.get("pv_max"):                           # v54 : zombi fongique — 1 PV
            hp_max = int(fspec["pv_max"])
        if inst.get("id") == "compagnon_drake" and inst.get("choix"):   # v54 : essence draconique du drake
            rlvl = cur.get("class_level", 0)
            extra = "2d6" if rlvl >= 15 else "1d6" if rlvl >= 7 else ""
            for row in actions:
                if row.get("attack_type") not in (None, "none") and extra:
                    row["extra_damage_dice"], row["extra_damage_type"] = extra, inst["choix"]
            level_feats.append({"name": "Essence draconique : {}".format(inst["choix"]),
                                "description": "Résistance aux dégâts de ce type ; dégâts d'essence de la Morsure "
                                               "(niveau 7 : +1d6, niveau 15 : +2d6)."})
        mighty = self.mighty_summoner() if inst.get("sort") and not inst.get("capacite") else False
        if mighty and norm(ent.get("type", "")).startswith(("bete", "fee")):
            hd = sum(int(n) for n in re.findall(r"(\d+)d\d+", str(ent.get("hp_formula", "")).split("+")[0])[:1])
            if hd:                                        # v54 : Puissant invocateur (Druide du Berger 6)
                hp_max += 2 * hd
                level_feats.append({"name": "Puissant invocateur", "description": "+2 PV par dé de vie (+{}) ; "
                                    "ses armes naturelles comptent comme magiques.".format(2 * hd)})
        if inst.get("moitie_pv"):                         # v54 : Créatures fantasmagoriques (Illusionniste 2024)
            hp_max = max(1, hp_max // 2)
            level_feats.append({"name": "Créature fantasmagorique", "description": "Forme spectrale : PV maximum "
                                "réduits de moitié (sort lancé sans emplacement)."})
        thralls = self.undead_thralls_level() if inst.get("sort") in THRALL_SPELLS else 0
        if thralls:                                       # v54 : Serviteurs morts-vivants (Nécromancien 2014)
            hp_max += thralls
            for row in actions:
                if row.get("attack_type") not in (None, "none") and row.get("damage_dice"):
                    dice, flat = split_damage(str(row["damage_dice"]))
                    row["damage_dice"] = join_damage(dice, flat + self.prof)
            level_feats.append({"name": "Serviteurs morts-vivants", "description": "PV max +{} (niveau de magicien) "
                                "et +{} (bonus de maîtrise) aux dégâts de ses attaques d'arme.".format(
                                    thralls, self.prof)})
        return {"entite": ent, "nom": inst.get("nom") or ent.get("name", "?"),
                "ca": ac if ac is not None else ent.get("ac"), "ca_note": ac_note,
                "pv_max": hp_max, "pv_temp_sort": temp or 0, "taille": SIZE_LABELS.get(size, size),
                "vitesses": {SPEED_LABELS.get(k, k): v for k, v in (ent.get("speed") or {}).items()},
                "stats": stats, "mods": mods, "tests": checks, "sauvegardes": saves, "competences": skills,
                "actions": actions, "reactions": ent.get("reactions") or [],
                "traits": list(ent.get("traits") or []) + level_feats, "dd": dc,
                "perception_passive": pp, "attaques_multiples": multi, "contexte": cur,
                "niveau_sort_min": int(sc["spell_level_min"]) if sc.get("spell_level_min") else None}

    # ---------------------------------------------------------------- v54 : bloc « Créatures » de l'onglet En partie
    def creature_rows(self) -> list[dict]:
        """Créatures actives de la ménagerie, regroupées (8 loups d'un même sort = une rangée) :
        [{cle, nom, nombre, origine, tour, ca, membres: [{uid, nom, pv, pv_max, pv_temp}], attaques: [...], uid}].
        Liste vide sans créature active : l'onglet En partie ne change pas."""
        rows, by_key = [], {}
        chain = norm(getattr(self.ch, "pacte", "") or "") == norm("Pacte de la chaîne")
        for inst in self.ch.menagerie:
            if inst.get("statut", "Actif") == "Congédié":   # rangée : tout sauf les créatures congédiées
                continue
            ent = self.entity(inst.get("id", "")) or {}
            if not ent:
                continue
            key = "{}|{}".format(inst["id"], inst["sort"]) if inst.get("sort") else inst["uid"]
            sh = self.entity_sheet(inst)
            member = {"uid": inst["uid"], "nom": sh["nom"], "pv": int(inst.get("pv") if inst.get("pv") is not None
                                                                     else sh["pv_max"]),
                      "pv_max": sh["pv_max"], "pv_temp": int(inst.get("pv_temp") or 0),
                      "statut": inst.get("statut", "Actif")}
            if key in by_key:
                by_key[key]["membres"].append(member)
                continue
            phb = self.is_ranger_companion(inst)
            cost = self.command_cost(inst, ent)
            commanded = bool(cost)
            fspec = FEATURE_CREATURES.get(inst.get("capacite", ""), {})
            if fspec.get("tour"):
                turn = fspec["tour"]
            elif commanded:
                turn = "Sur votre ordre ({})".format("votre action" if phb else "action bonus")
            elif inst.get("sort") and (ent.get("scaling") or {}).get("spell_level_min"):
                turn = "Agit juste après vous"
            elif is_familiar(inst, ent) and chain:
                turn = "Sa propre initiative ; Pacte de la chaîne : attaque aussi à la place d'une de vos attaques (sa réaction)"
            elif is_familiar(inst, ent):
                turn = "Sa propre initiative ; peut attaquer (règle de la table), aider, transmettre un sort de contact"
            elif ent.get("entity_type") == "mount":
                turn = "Monture : agit à votre initiative si vous la contrôlez"
            else:
                turn = "Sa propre initiative"
            attacks = []
            for i, a in enumerate(sh["actions"]):
                if a.get("attack_type") in (None, "none") and not a.get("save") and not a.get("damage_dice"):
                    continue                              # Protecteur, Réparation : dés à lancer aussi
                attacks.append({"index": i, "nom": a["name"], "bonus": a.get("attack_bonus")
                                if a.get("attack_type") not in (None, "none") else None,
                                "degats": self.creature_dice(a)[0], "type": self.creature_dice(a)[1],
                                "save": a.get("save"), "description": a.get("description", ""),
                                "tuile": "compagnon:{}:{}".format(inst["uid"], i)
                                if commanded and a.get("attack_type") not in (None, "none") else ""})
            actions = []
            if is_familiar(inst, ent):                    # Aider, se cacher, interagir, sort de contact…
                actions = [dict(a) for a in FAMILIAR_ACTIONS]
            ride = inst.get("monte", "")
            if ride == "Contrôlée":
                turn, attacks = "En selle, contrôlée : agit à votre initiative (Foncer, Se désengager, Esquiver)", []
            elif ride:
                turn = "En selle, indépendante : sa propre initiative, garde ses actions"
            row = {"monture": ride, "chevauchable": self.is_rideable(inst), "cout": cost,
                   "cle": key, "uid": inst["uid"], "nom": fspec["nom"] if fspec.get("max") == 0 else ent.get("name", sh["nom"])
                   if inst.get("sort") and not inst.get("canon_type") and not inst.get("capacite") else sh["nom"],
                   "origine": inst.get("sort_nom") or TYPE_LABELS.get(ent.get("entity_type"), ""), "tour": turn,
                   "ca": sh["ca"], "membres": [member], "attaques": attacks, "actions": actions, "ordre": commanded,
                   "multi": sh.get("attaques_multiples")}
            by_key[key] = row
            rows.append(row)
        for r in rows:
            r["nombre"] = len(r["membres"])
        return rows

    def feature_creature_create(self, aid: str, choice: str = "") -> tuple[Optional[dict], str]:
        """Tuile d'une capacité de classe (FEATURE_CREATURES) : la créature rejoint le bloc Créatures. Au-delà du
        nombre maximal, la plus ancienne disparaît. Renvoie (instance, message)."""
        spec = FEATURE_CREATURES.get(aid)
        if not spec or not self.entity(spec["entite"]):
            return None, ""
        key = "capacite:" + aid[len("cap:"):]
        mine = [m for m in self.ch.menagerie if m.get("sort") == key]
        gone = ""
        while spec.get("max") and len(mine) >= spec["max"]:
            old = mine.pop(0)
            self.menagerie_remove(old["uid"])
            gone = " ({} disparaît)".format(old.get("nom", ""))
        name = spec.get("nom", "")
        if "{}" in name:
            name = name.format(choice)
        elif spec.get("max") == 0 and name:
            name = "{} {}".format(name, len(mine) + 1)
        inst = self.menagerie_add(spec["entite"], name)
        if inst is None:
            return None, ""
        inst.update(sort=key, sort_nom=self._feature_label(aid), capacite=aid)
        if choice:
            inst["choix"] = choice
        if spec.get("fin"):
            inst["fin"] = spec["fin"]
        with self.batch():                               # v55 : lecture seule, après l'ajout
            sh = self.entity_sheet(inst)
        inst["pv"] = sh["pv_max"]
        if spec.get("pv_temp"):
            cls, div = spec["pv_temp"]
            inst["pv_temp"] = self.class_level(cls) // div
        elif sh.get("pv_temp_sort"):
            inst["pv_temp"] = sh["pv_temp_sort"]
        return inst, "{} apparaît{}.".format(inst["nom"], gone)

    def _feature_label(self, aid: str) -> str:
        tid = aid[len("cap:"):]
        try:
            from .class_tiles import TILES
            for t in TILES:
                if t.get("id") in (tid, aid):
                    return t.get("nom", tid)
        except Exception:                                 # registre indisponible : identifiant lisible
            pass
        return tid.replace("_", " ").capitalize()

    def is_temporary_creature(self, inst: dict) -> bool:
        """Créature qui dure moins de 24 heures : créatures des sorts de convocation et des capacités, sauf
        familier, destriers, drake (jusqu'à 0 PV) et morts-vivants animés (contrôle de 24 heures)."""
        key = inst.get("sort") or ""
        if inst.get("fin") == "repos long":
            return True
        if not key or key in PERMANENT_SUMMONS or key.startswith("appel de familier"):
            return False
        return key not in THRALL_SPELLS

    def temporary_creatures(self) -> list[dict]:
        return [m for m in self.ch.menagerie if self.is_temporary_creature(m)]

    def menagerie_long_rest(self) -> dict:
        """Repos long : les créatures temporaires disparaissent ; rappel pour les morts-vivants animés."""
        gone = [m["nom"] for m in self.temporary_creatures()]
        self.ch.menagerie = [m for m in self.ch.menagerie if not self.is_temporary_creature(m)]
        undead = [m["nom"] for m in self.ch.menagerie if m.get("sort") in THRALL_SPELLS]
        self.last_rest_creatures = {"desinvoquees": gone, "morts_vivants": undead}
        return self.last_rest_creatures

    def dismiss_creatures(self, uids: list) -> list[str]:
        names = [m["nom"] for m in self.ch.menagerie if m.get("uid") in uids]
        self.ch.menagerie = [m for m in self.ch.menagerie if m.get("uid") not in uids]
        return names

    # ---------------------------------------------------------------- v54 : combat monté
    def is_rideable(self, inst: dict) -> bool:
        """Montures, créatures d'Appel de destrier (supérieur), drake du rôdeur à partir du niveau 7."""
        ent = self.entity(inst.get("id", "")) or {}
        if ent.get("entity_type") == "mount" or (inst.get("sort") or "").startswith("appel de destrier"):
            return True
        return inst.get("id") == "compagnon_drake" and self.class_level("Rôdeur") >= 7

    def mounted(self) -> Optional[dict]:
        return next((m for m in self.ch.menagerie if m.get("monte")), None)

    def mount_cost(self) -> float:
        """Monter ou descendre : moitié de votre vitesse (1,5 m pour le Cavalier, Né en selle)."""
        if self.cavalier_level() >= 3:
            return 1.5
        return self.speed() / 2

    def cavalier_level(self) -> int:
        e = self.ch.find_class("Guerrier")
        return e["niveau"] if e and "cavalier" in norm(e.get("sous_classe", "")) else 0

    def mount_toggle(self, uid: str, mode: str = "Contrôlée") -> str:
        """En selle (une seule monture à la fois) ou descendre ; le déplacement du tour est dépensé."""
        inst = self.menagerie_get(uid)
        if inst is None or not self.is_rideable(inst):
            return ""
        was = inst.get("monte")
        for m in self.ch.menagerie:
            m.pop("monte", None)
        self.ch.tour_deplacement = float(self.ch.tour_deplacement) + self.mount_cost()
        if was:
            return "Vous descendez de {}.".format(inst["nom"])
        inst["monte"] = mode if mode in ("Contrôlée", "Indépendante") else "Contrôlée"
        return "En selle sur {} ({}).".format(inst["nom"], inst["monte"].lower())

    def mount_speed(self) -> Optional[float]:
        inst = self.mounted()
        if inst is None:
            return None
        txt = str((self.entity(inst["id"]) or {}).get("speed", {}).get("walk", ""))
        m = re.search(r"[\d.,]+", txt)
        return float(m.group(0).replace(",", ".")) if m else None

    def mount_reminders(self) -> list[str]:
        out = []
        if self.cavalier_level() >= 3:
            out.append("Né en selle : avantage aux JS pour ne pas tomber ; monter ou descendre ne coûte que 1,5 m.")
        feats = {norm(f) for f in self.chosen_feats()}
        if feats & {norm("Combattant monté"), norm("Combattant monté (2024)")}:
            out.append("Combattant monté : avantage aux attaques de corps à corps contre une créature non montée "
                       "plus petite que votre monture ; vous pouvez détourner sur vous une attaque visant la "
                       "monture ; JS de Dextérité de la monture : aucun dégât si réussi, moitié si raté.")
        return out

    def command_cost(self, inst: dict, ent: dict) -> str:
        """Coût d'un ordre donné à la créature : "Action", "Action bonus" ou "" (pas d'ordre payant)."""
        if self.is_ranger_companion(inst):
            return "Action"
        if ent.get("entity_type") == "class_companion" and ent.get("id") not in NO_COMMAND:
            return "Action bonus"
        return ""

    CANNON_TYPES = ("Lance-flammes", "Baliste de force", "Protecteur")

    def cannon_max(self) -> int:
        """Canons occultes simultanés : 1, 2 au niveau 15 (Position fortifiée) ; 0 sans Artilleur niveau 3."""
        e = self.ch.find_class("Artificier")
        if not e or e["niveau"] < 3 or "artilleur" not in sub_norm_of(e):
            return 0
        return 2 if e["niveau"] >= 15 else 1

    def cannon_create(self, kind: str) -> tuple[Optional[dict], str]:
        """Tuile Canon occulte : le canon (type choisi) rejoint les créatures ; au-delà du maximum, le plus ancien
        disparaît. Renvoie (instance, message)."""
        if kind not in self.CANNON_TYPES or not self.cannon_max():
            return None, ""
        mine = [m for m in self.ch.menagerie if m.get("id") == "canon_occulte"]
        gone = ""
        while len(mine) >= self.cannon_max():
            old = mine.pop(0)
            self.menagerie_remove(old["uid"])
            gone = " ({} disparaît)".format(old.get("nom", "ancien canon"))
        inst = self.menagerie_add("canon_occulte", "Canon occulte — {}".format(kind))
        if inst is None:
            return None, ""
        inst.update(sort="canon occulte:" + norm(kind), sort_nom="Canon occulte (1 heure)", canon_type=kind)
        inst["pv"] = self.entity_sheet(inst)["pv_max"]
        return inst, "Canon occulte — {} créé{}.".format(kind, gone)

    def cannon_pairs(self) -> list[str]:
        """Position fortifiée (niveau 15) : deux canons par la même action, le second contre un emplacement de sort."""
        if self.cannon_max() < 2 or not self.smite_levels():
            return []
        t = self.CANNON_TYPES
        return ["{} + {}".format(a, b) for i, a in enumerate(t) for b in t[i:]]

    def cannon_create_pair(self, pair: str) -> str:
        """« Lance-flammes + Protecteur » : les deux canons ; le plus petit emplacement disponible paie le second."""
        if pair not in self.cannon_pairs():
            return ""
        lvl, slots = self.smite_levels()[0], self.spell_slots()
        if lvl - 1 < len(slots) and self.ch.emplacements_utilises[lvl - 1] < slots[lvl - 1]:
            self.ch.emplacements_utilises[lvl - 1] += 1
        else:
            self.ch.pacte_utilises += 1
        msgs = [self.cannon_create(k)[1] for k in pair.split(" + ")]
        return "{} Second canon : emplacement de niveau {}.".format(" ".join(msgs), lvl)

    def creature_set_hp(self, uid: str, value: int) -> str:
        """PV d'une créature ; une créature appelée par un sort disparaît à 0 PV. Renvoie un message (ou "")."""
        inst = self.menagerie_get(uid)
        if inst is None:
            return ""
        top = self.entity_sheet(inst)["pv_max"]
        inst["pv"] = max(0, min(top, int(value)))
        if inst["pv"] == 0 and inst.get("sort"):
            self.menagerie_remove(uid)
            return "{} tombe à 0 PV et disparaît.".format(inst.get("nom", "La créature"))
        if inst["pv"] == 0 and inst.get("statut", "Actif") == "Actif":     # comme l'onglet Familiers
            inst["statut"] = "À 0 PV"
        elif inst["pv"] > 0 and inst.get("statut") == "À 0 PV":           # soigné : de nouveau actif
            inst["statut"] = "Actif"
        return "{} : 0 PV.".format(inst.get("nom", "")) if inst["pv"] == 0 else ""

    def creature_damage(self, uid: str, amount: int) -> str:
        """Dégâts subis : PV temporaires d'abord."""
        inst = self.menagerie_get(uid)
        if inst is None or amount <= 0:
            return ""
        if inst.get("id") == "monture_fantome":           # v66 : le sort finit au premier dégât
            self.menagerie_remove(uid)
            return "{} subit des dégâts et s'estompe : le cavalier a 1 minute pour mettre pied à terre.".format(inst.get("nom", ""))
        tmp = int(inst.get("pv_temp") or 0)
        absorbed = min(tmp, amount)
        inst["pv_temp"] = tmp - absorbed
        cur = int(inst.get("pv") if inst.get("pv") is not None else self.entity_sheet(inst)["pv_max"])
        return self.creature_set_hp(uid, cur - (amount - absorbed))

    def creature_group_saves(self, uids: list, ability: str, rng=None) -> list[tuple[str, int, int]]:
        """Sauvegarde d'un groupe en un clic : [(nom, d20, total)] pour chaque créature."""
        out = []
        for uid in uids:
            inst = self.menagerie_get(uid)
            if inst is None:
                continue
            spec = self.entity_check_spec(inst, ability, save=True)
            r = D.roll_d20(spec, rng)
            out.append((inst.get("nom", ""), r.natural, r.total))
        return out

    SAVE_CODES = {"FOR": "Force", "DEX": "Dextérité", "CON": "Constitution", "INT": "Intelligence", "SAG": "Sagesse",
                  "WIS": "Sagesse", "CHA": "Charisme", "STR": "Force"}

    def creature_action_save(self, action: dict) -> dict:
        """JS imposé par une action de créature, au format des fenêtres de dés (dd, carac, effets)."""
        sv = action.get("save") or {}
        if not sv.get("ability"):
            return {}
        carac = self.SAVE_CODES.get(str(sv["ability"]).upper()[:3], str(sv["ability"]))
        return {"dd": sv.get("dc"), "carac": carac, "succes": "", "echec": "", "reussite": sv.get("on_success") or "",
                "source": action.get("name", "")}

    def creature_damage_spec(self, inst: dict, action: dict, crit: bool = False) -> "D.DamageSpec":
        """v60 — dégâts d'une attaque de créature, second type compris (« 2d6+3 contondants plus 3d6 nécrotiques »).
        Un supplément soumis à un jet de sauvegarde (poison d'une morsure) n'y est pas : creature_extra."""
        dice, kind = str(action.get("damage_dice") or ""), (action.get("damage_type") or "").lower()
        parts = [(dice, kind)]
        extra = self.creature_extra(action)
        if extra and not extra["js"]:
            parts.append((extra["degats"], extra["type"]))
        if crit:
            parts = [(D.critical_formula(f), t) for f, t in parts]
        spec = D.DamageSpec("{} — {}{}".format(self.entity_sheet(inst)["nom"], action["name"],
                                               " (critique)" if crit else ""), "+".join(f for f, _t in parts), kind)
        spec.parts = parts if len(parts) > 1 else []
        return spec

    @staticmethod
    def creature_extra(action: dict) -> dict:
        """v60 — dégâts en plus d'une attaque de créature : {degats, type, js: « JS de Constitution DD 11 » ou "",
        moitie}, {} sinon."""
        dice = str(action.get("extra_damage_dice") or "")
        if not dice:
            return {}
        text = action.get("description") or ""
        m = re.search(r"jet de sauvegarde de (\w+) DD (\d+)", text)
        cut = text.find("(" + dice + ")") if m else -1
        js = "JS de {} DD {}".format(*m.groups()) if m and (cut < 0 or cut > m.start()) else ""
        return {"degats": dice, "type": (action.get("extra_damage_type") or "").lower(), "js": js,
                "moitie": bool(js) and "moitié" in text}

    @classmethod
    def creature_dice(cls, action: dict) -> tuple[str, str]:
        """v60 — dés et types affichés d'une attaque de créature : (« 2d6+3+3d6 », « contondant et nécrotique »)."""
        dice, kind = str(action.get("damage_dice") or ""), (action.get("damage_type") or "").lower()
        extra = cls.creature_extra(action)
        if not dice or not extra or extra["js"]:
            return dice, kind
        return "{}+{}".format(dice, extra["degats"]), " et ".join(x for x in (kind, extra["type"]) if x)

    def creature_group_attack(self, uids: list, index: int, target_ac: int, rng=None) -> dict:
        """Toutes les créatures d'un groupe attaquent la même cible : un résultat groupé (toucher, dégâts)."""
        lines, hits, total = [], 0, 0
        for uid in uids:
            inst = self.menagerie_get(uid)
            if inst is None:
                continue
            sh = self.entity_sheet(inst)
            if index >= len(sh["actions"]):
                continue
            act = sh["actions"][index]
            r = D.roll_d20(self.entity_attack_spec(inst, act), rng)
            crit = r.critical == "succes"
            hit = crit or (r.critical != "echec" and r.total >= int(target_ac))
            line = "{} : d20 {} → {} — {}".format(sh["nom"], r.natural, r.total,
                                                 "critique !" if crit else "touché" if hit else "raté")
            if hit and act.get("damage_dice"):
                spec = self.creature_damage_spec(inst, act, crit)
                dmg = D.roll_damage(spec, rng)
                split = D.typed_text(spec.parts, dmg)
                line += ", {} dégâts{}".format(dmg.total, " ({})".format(split) if split else "")
                total += dmg.total
                extra = self.creature_extra(act)
                if extra and extra["js"]:                 # poison : à ajouter selon le JS de la cible
                    more = D.roll_damage(D.DamageSpec(act["name"], D.critical_formula(extra["degats"]) if crit
                                                      else extra["degats"], extra["type"]), rng)
                    line += " + {} {} si {} raté{}".format(more.total, extra["type"], extra["js"],
                                                           ", moitié si réussi" if extra["moitie"] else "")
            hits += int(hit)
            lines.append(line)
        return {"lignes": lines, "touches": hits, "degats": total}

    # ---------------------------------------------------------------- jets
    def entity_check_spec(self, inst: dict, ability: str, save: bool = False) -> "D.RollSpec":
        sh = self.entity_sheet(inst)
        bonus = sh["sauvegardes" if save else "tests"].get(ability, 0)
        kind = "Jet de sauvegarde" if save else "Test"
        spec = D.spec_from_detail("{} — {} de {}".format(sh["nom"], kind, ability), "sauvegarde" if save else "test",
                                  [("Modificateur ({})".format(ability), "{:+d}".format(bonus))])
        spec.entity = True                               # v54 : pas les bonus du héros
        return spec

    def entity_skill_spec(self, inst: dict, skill: str) -> "D.RollSpec":
        sh = self.entity_sheet(inst)
        spec = D.spec_from_detail("{} — {}".format(sh["nom"], skill), "competence",
                                  [("Modificateur ({})".format(skill), "{:+d}".format(sh["competences"].get(skill, 0)))])
        spec.entity = True                               # v54 : pas les bonus du héros
        return spec

    def entity_attack_spec(self, inst: dict, action: dict) -> "D.RollSpec":
        sh = self.entity_sheet(inst)
        note = "Dégâts : {} {}".format(action.get("damage_dice", ""), action.get("damage_type", "")).strip()
        spec = D.spec_from_detail("{} — {}".format(sh["nom"], action["name"]), "attaque",
                                  [("Bonus d'attaque", "{:+d}".format(int(action.get("attack_bonus") or 0)))],
                                  note=note)
        spec.entity = True                               # v54 : pas les bonus du héros
        return spec


dice_text = CompanionsMixin.creature_dice                        # v60 : pour l'export de la fiche
