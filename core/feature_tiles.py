"""
Tuiles génériques des capacités actives (v53) — logique pure mélangée à Engine.

Toute capacité de classe ou de sous-classe débloquée qui s'active (action, action bonus, réaction, dépense de ki,
de points de sorcellerie, d'Inspiration bardique, de Conduit divin, de Forme sauvage, ou un nombre d'utilisations)
et qui n'a encore aucune tuile reçoit une tuile lue dans son texte :
  - type d'action, coût (ressource, emplacement de sort), utilisations (bonus de maîtrise, modificateur, une fois)
    et récupération (repos court ou long) ;
  - dés (dégâts ou soins) et type de dégâts, jet de sauvegarde avec son DD ;
  - vol : un effet « Vol » est activé (vitesse de vol affichée).
Les tuiles déjà écrites à la main (core/class_tiles.py, class_actions…) restent prioritaires : une capacité dont le
nom recoupe une tuile existante n'est pas dupliquée.
"""
from __future__ import annotations

import re

from .rules import norm

ACTIVE = re.compile(r"par une action|action bonus|votre reaction|par une reaction|utiliser votre reaction|"
                    r"depensez|depenser (?:\d|un|une|deux)|nombre de fois egal|une fois par (?:repos|jour|tour)|"
                    r"avant d'avoir termine un repos|recuperez toutes les utilisations")
# capacités gérées par un système dédié (sorts, ressources, attaques, choix) : jamais de tuile générique
SYSTEM = re.compile(r"^(source de magie|metamagie|style de combat|invocations occultes|manifestations|pacte divin|"
                    r"attaque supplementaire|sorts?\b|incantation|conduit divin|forme sauvage|rage\b|inspiration "
                    r"bardique|second souffle|sursaut d'activite|\bki\b|deluge de coups|defense patiente|pas du "
                    r"vent|action rusee|action astucieuse|restauration arcanique|recuperation arcanique|sorts de "
                    r"predilection|maitrise des sorts|attaque sournoise|chatiment divin|imposition des mains|"
                    r"maitrises?\b(?! de la mort)|expertise|ennemi jure|explorateur|competences?|amelioration|options? de|"
                    r"frappe etourdissante|yo perfectionne|ame diamantee|reflexes|esquive totale|evasion|"
                    r"marees? du chaos|faveur|recuperation|magie divine|infusion|bricolage|outil|plan|"
                    r"souffle$|ascendance|les bons outils|eclair de genie|ame de l'artifice|"
                    # systèmes dédiés v53 (core/armorer, elixirs, niche…) : tuiles dynamiques ou dialogues
                    r"armure arcanique|modele d'armure|armure parachevee|elixir experimental|liberation de "
                    r"l'incarnation|manifestation d'un echo|legion a soi seul|presage$|presage superieur|torrent arcanique|tir "
                    r"arcanique|souhait limite|lamentations sepulcrales|recits\b)")
STOP = {"action", "actions", "attaque", "attaques", "capacite", "bonus", "votre", "option", "tasha", "niveau",
        "superieur", "superieure", "ameliore", "amelioree", "improved", "divine", "divin", "sacree", "sacre",
        "magique", "magie", "arcanique", "eclair"}
CAST = {"Ensorceleur": "Charisme", "Barde": "Charisme", "Paladin": "Charisme", "Occultiste": "Charisme",
        "Clerc": "Sagesse", "Druide": "Sagesse", "Rôdeur": "Sagesse", "Moine": "Sagesse",
        "Magicien": "Intelligence", "Artificier": "Intelligence", "Guerrier": "Intelligence",
        "Roublard": "Intelligence", "Barbare": "Constitution"}
ABILITIES = {"force": "Force", "dexterite": "Dextérité", "constitution": "Constitution",
             "intelligence": "Intelligence", "sagesse": "Sagesse", "charisme": "Charisme"}
# noms trop proches d'une tuile existante mais capacités distinctes : toujours une tuile
FORCE = {"apparence majestueuse", "main de l'ultime misericorde", "forme monstrueuse", "ange de la vengeance", "souffle du dragon", "souffle du drake"}
DAMAGE = ["acide", "contondants?", "feu", "force", "foudre", "froid", "necrotiques?", "perforants?", "poison",
          "psychiques?", "radiants?", "tonnerre", "tranchants?"]


def _stems(text: str) -> set[str]:
    return {w[:5] for w in re.findall(r"[a-z]{5,}", norm(text)) if w not in STOP}


def _first_stem(text: str) -> str:
    return next((w[:6] for w in re.findall(r"[a-z]{4,}", norm(text)) if w not in STOP), "")


def _split_parts(name: str, desc: str) -> list[tuple[str, str]]:
    """« Bras astraux & Visage astral » : une partie par nom, avec son extrait de texte (« Nom : … »)."""
    names = [x.strip() for x in re.split(r"&|,", name) if x.strip()]
    if len(names) <= 1:
        return [(name, desc)]
    out = []
    for i, n in enumerate(names):
        start = desc.find(n + " :")
        if start < 0:
            out.append((n, desc))
            continue
        ends = [desc.find(m + " :") for m in names if desc.find(m + " :") > start]
        out.append((n, desc[start + len(n) + 2: min(ends) if ends else len(desc)].strip()))
    return out


def _slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", norm(text)).strip("_")[:40]


class FeatureTilesMixin:
    """Mélangé à Engine."""

    def generic_feature_tiles(self) -> list[dict]:
        if getattr(self, "_building_generic", False):
            return []
        key = (tuple((e["nom"], e["niveau"], e.get("sous_classe", "")) for e in self.ch.classes),
               self.sheet_edition, tuple(sorted((self.ch.options_classe or {}).get("tasha", []) or [])))
        cache = getattr(self, "_generic_cache", None)
        if cache and cache[0] == key:
            return cache[1]
        self._building_generic = True
        try:
            covered_names = [a["nom"] for a in self.class_actions()] + [r["nom"] for r in self.reactions()]
        finally:
            self._building_generic = False
        covered = set()
        for n in covered_names:
            covered |= _stems(n)
        covered_norm = {norm(n) for n in covered_names}
        out: list[dict] = []
        from .class_tiles import T, LONG, SHORT, TILES
        hand = {(t["classe"], _first_stem(t["nom"])) for t in TILES if self._tile_level(t)}
        from .class_tiles_mains import NO_TILE
        done = {norm(t.get("capacite", "")) for t in TILES if t.get("capacite") and self._tile_level(t)} | {
            norm(k) for k in NO_TILE}
        from .subclass_2024 import TILE_FEATURE_2024
        done |= {norm(v).replace("’", "'") for v in TILE_FEATURE_2024.values()}
        for e in self.ch.classes:
            for f in self.features(e):
                if not f.get("debloque") or not self.feature_allowed(f["nom"]):
                    continue
                for name, text in _split_parts(f["nom"], f.get("description", "") or ""):
                    n, d = norm(name).replace("’", "'"), norm(text)
                    if SYSTEM.match(n) or not ACTIVE.search(d) or n in covered_norm or n in done \
                            or norm(f["nom"]) in done:
                        continue
                    stems = _stems(name)
                    first = _first_stem(name)
                    if first and (e["nom"], first) in hand and n not in FORCE:
                        continue                          # « Plénitude physique » = tuile « Plénitude du corps »
                    if stems and stems <= covered and n not in FORCE:          # tous les mots du nom déjà couverts
                        continue
                    kind = ("Réaction" if re.search(r"votre reaction|par une reaction|utiliser votre reaction", d)
                            else "Action bonus" if "action bonus" in d
                            else "Action" if re.search(r"par une action|utiliser une action|par l'action", d)
                            else "Spécial")
                    cost: dict = {}
                    m = re.search(r"depense[rz]? (\d+|un|une|deux|trois|quatre|cinq|six) points? de (ki|sorcellerie)", d)
                    if m:
                        num = {"un": 1, "une": 1, "deux": 2, "trois": 3, "quatre": 4, "cinq": 5, "six": 6}.get(m.group(1))
                        cost = {"ressource": "ki" if m.group(2) == "ki" else "sorcellerie",
                                "n": int(num or m.group(1))}
                    elif re.search(r"(?:depensez|depenser) (?:une|1) utilisations? (?:de votre |d')inspiration", d):
                        cost = {"ressource": "inspiration", "n": 1}
                    elif re.search(r"(?:depensez|depenser) (?:une|1) utilisations? de (?:votre )?conduit divin", d):
                        cost = {"ressource": "conduit", "n": 1}
                    elif re.search(r"(?:depensez|depenser) (?:une|1|deux|2) utilisations? de (?:votre )?forme sauvage", d):
                        cost = {"ressource": "forme", "n": 2 if re.search(r"(?:deux|2) utilisations? de (?:votre )?"
                                                                          r"forme sauvage", d) else 1}
                    elif re.search(r"depensez? un emplacement de sort", d):
                        cost = {"emplacement": True}
                    uses = None
                    recover = SHORT if re.search(r"repos court", d) else LONG
                    if not cost:
                        mu = re.search(r"nombre de fois egal a (?:votre )?(bonus de maitrise|modificateur de (\w+))", d)
                        if mu:
                            uses = "BM" if mu.group(1).startswith("bonus") else "MOD:" + ABILITIES.get(
                                mu.group(2) or "", "Charisme")
                        elif re.search(r"une fois par repos|ne pouvez plus (?:l'|le |la )?(?:utiliser|faire)[^.]*"
                                       r"repos|avant d'avoir termine un repos|une seule fois", d):
                            uses = 1
                        elif re.search(r"\b(deux|2) fois\b", d) and "repos" in d:
                            uses = 2
                    dmg = re.search(r"(\d+d\d+)(?:\s*\+\s*votre modificateur de \w+)?", d)
                    dtype = next((t.rstrip("s?") for t in DAMAGE if re.search(r"degats (?:de |d')?" + t, d)), "")
                    heal = bool(re.search(r"(regagne|recupere|rend)[^.]{0,40}points de vie", d))
                    js = re.search(r"(?:jet de sauvegarde|\bjs) (?:de |d')(force|dexterite|constitution|intelligence|sagesse|"
                                   r"charisme)", d)
                    js_ab = ""
                    if js:
                        mdd = re.search(r"dd[^.]{0,40}?modificateur de (\w+)", d)
                        js_ab = ABILITIES.get(mdd.group(1) if mdd else "", CAST.get(e["nom"], "Sagesse"))
                    effet = "vol_capacite" if re.search(r"vitesse de vol", d) and kind != "Réaction" else ""
                    js_code = {"Force": "FOR", "Dextérité": "DEX", "Constitution": "CON", "Intelligence": "INT",
                               "Sagesse": "SAG", "Charisme": "CHA"}.get(js_ab, "")
                    icon = {"Réaction": "↩️", "Action bonus": "⚡", "Action": "✋"}.get(kind, "✦")
                    t = T("gen_" + _slug(name), name, icon, e["nom"], norm(self.active_subclass(e))
                          if f.get("sous_classe") else "", f["niveau"], kind, text[:420],
                          uses=uses, recover=recover, degats=dmg.group(1) if dmg else "",
                          type_degats=dtype, cout=cost, effet=effet, js=js_code,
                          js_carac=ABILITIES.get(js.group(1), "") if js else "", soin=heal and not dtype)
                    if kind == "Spécial" and uses is None and not cost and not dmg and not js and not heal:
                        continue                          # déclencheur passif sans coût ni dé : rien à activer
                    t["generique"] = True
                    t["texte_complet"] = text
                    out.append(t)
                    covered |= stems
        self._generic_cache = (key, out)
        return out
