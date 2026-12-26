"""
Actions et capacités actives de race (encart « Actions, capacités de classe et de race » de l'onglet Combat).

Les traits de l'espèce (et de la sous-espèce) sont lus dans les données de race : un trait est une action de race
s'il se déclenche par une action, une action bonus ou une réaction, ou s'il a un nombre d'utilisations limité
(« une fois par repos long », « un nombre de fois égal à votre bonus de maîtrise par repos long »…). Les traits de
sorts innés (gérés dans l'onglet Magie) et les traits de repos (Transe…) sont exclus.

Chaque action produite a le même format qu'une action de classe (core/class_actions.py) : elle est affichée,
verrouillée et dépensée par le même code. Les compteurs sont des ressources « race:<espèce>:<trait> » : ils
disparaissent d'eux-mêmes au changement d'espèce (normalize retire les ressources inconnues) et se rechargent au
repos indiqué par le trait.
"""
from __future__ import annotations

import re
from typing import Optional

from . import art_souffles as SO
from .rules import norm

_ACTIVE = re.compile(r"par une action|action bonus|votre reaction|fois par repos|nombre de fois egal|"
                     r"revient apres un repos|utilisable \d+ fois|une fois que vous avez utilise ce trait|"
                     r"(?:ne pouvez plus|ne pourrez plus) (?:l'|le )?(?:utiliser|faire)[^.]{0,30}avant")
_SKIP_NAMES = re.compile(r"^(transe|trance|sans sommeil|repos de sentinelle|nature |amphibie|savoir astral|"
                         r"changement de saison|guerison|taille|langues?|vision|amelioration)")
_ABILITY = {"force": "Force", "dexterite": "Dextérité", "constitution": "Constitution",
            "intelligence": "Intelligence", "sagesse": "Sagesse", "charisme": "Charisme"}
_DAMAGE_TYPES = ("acide", "contondants", "feu", "force", "foudre", "froid", "necrotiques", "percants", "perforants",
                 "poison", "psychiques", "radiants", "tonnerre", "tranchants")
_DMG_TYPE_FR = {"necrotiques": "nécrotiques", "percants": "perçants"}
# v54 : traits d'espèce qui transforment le personnage — la tuile active cet effet pendant la durée (second clic : fin)
TRAIT_EFFECTS = {"forme de geant": "forme_de_geant", "forme hybride": "forme_hybride",
                 "protection chromatique": "protection_chromatique", "connaissance de la pierre": "connaissance_pierre",
                 "ame radieuse": "ame_radieuse_2014", "consomption radiante": "consomption_radiante_2014",
                 "voile necrotique": "voile_necrotique_2014",
                 "vol draconique": "vol_draconique", "vol gemme": "vol_gemme"}          # v54 : vols temporaires
# Révélation céleste (Aasimar 2024 et Multivers) : trait d'option → effet
REVELATIONS = {"Ailes célestes": "revelation_ailes", "Âme radieuse": "revelation_ailes",
               "Rayonnement intérieur": "revelation_rayonnement", "Consumation radieuse": "revelation_rayonnement",
               "Linceul nécrotique": "revelation_linceul"}
# v55 : JS imposé à la cible par un trait racial (Spores du myconide…) : DD affiché avec les dégâts
_RACE_SAVE = re.compile(r"jet de sauvegarde de (force|dexterite|constitution|intelligence|sagesse|charisme) \(dd 8 \+ "
                        r"votre bonus de maitrise \+ votre modificateur de (force|dexterite|constitution|intelligence|"
                        r"sagesse|charisme)\)")
# v72 : JS imposé par un trait sans dés : (JS de la cible, caractéristiques du DD — la meilleure —, effet d'un échec)
_SCARED = "effrayée jusqu'à la fin de votre prochain tour"
RACE_SAVES = {
    "rugissement intimidant": ("Sagesse", ("Constitution",), _SCARED),
    "voile necrotique": ("Charisme", ("Charisme",), _SCARED),
    "cornes martelantes": ("Force", ("Force",), "repoussée de 3 m"),
    "provocation": ("Sagesse", ("Intelligence", "Sagesse", "Charisme"),
                    "désavantage aux attaques contre les autres que vous jusqu'au début de votre prochain tour"),
}
# v72 : traits à deux options, une tuile chacune sur les mêmes utilisations : (suffixe, nom, JS, effet d'un échec)
TWO_WAYS = {
    "spores pacifiantes ou toxiques": (
        ("", "Spores toxiques", "Constitution", "empoisonnée jusqu'à la fin de votre prochain tour",
         "Une créature à 3 m : JS de Constitution — échec : {} dégâts de poison et empoisonnée jusqu'à la fin de votre prochain "
         "tour."),
        (":pacifiantes", "Spores pacifiantes", "Constitution", "pas de réaction jusqu'à la fin de votre prochain tour",
         "Une créature à 3 m : JS de Constitution — échec : pas de réaction jusqu'à la fin de votre prochain tour.")),
    "arme de souffle metallique": (
        ("", "Souffle affaiblissant", "Constitution", "neutralisée jusqu'au début de votre prochain tour",
         "Remplace une des attaques de l'action Attaquer. Cône de 4,50 m : JS de Constitution — échec : neutralisée jusqu'au "
         "début de votre prochain tour."),
        (":repulsif", "Souffle répulsif", "Force", "repoussée de 6 m et à terre",
         "Remplace une des attaques de l'action Attaquer. Cône de 4,50 m : JS de Force — échec : repoussée de 6 m et à terre.")),
}
# v72 : attaque avec l'arme naturelle d'un autre trait : le jet à mains nues de la fiche, les dégâts de ce trait
NATURAL_ATTACK = {"machoires affamees": "morsure", "ruee cornue": "cornes", "charge": "sabots"}
_ICONS = {"Action": "✋", "Action bonus": "⚡", "Réaction": "🛡", "Spécial": "✦"}


def _slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", norm(text)).strip("-")


def is_spell_trait(description: str) -> bool:
    """Sorts innés (« Sorts : *Thaumaturgie*… ») : gérés dans l'onglet Magie, pas dans les actions."""
    d = norm(description)
    return bool(re.search(r"\*[^*]+\*", description)) and ("sort" in d or "tour de magie" in d)


def is_race_action(name: str, description: str) -> bool:
    n, d = norm(name), norm(description)
    if _SKIP_NAMES.match(n) or is_spell_trait(description):
        return False
    return bool(_ACTIVE.search(d))


def action_type(description: str) -> str:
    d = norm(description)
    found = []                                           # le premier déclencheur cité l'emporte
    for kind, rx in (("Réaction", r"votre reaction|utiliser une reaction"),
                     ("Action bonus", r"(par|comme|utiliser) une action bonus"),
                     ("Action", r"par une action(?! bonus)|utiliser votre action\b(?! bonus)")):
        m = re.search(rx, d)
        if m:
            found.append((m.start(), kind))
    return min(found)[1] if found else "Spécial"


def uses_of(description: str, prof: int, mod=None) -> Optional[int]:
    """Nombre d'utilisations entre deux repos (None = à volonté). `mod` : fonction caractéristique → modificateur."""
    d = norm(description)
    if "nombre de fois egal a votre bonus de maitrise" in d:
        return prof
    m = re.search(r"nombre de fois egal a votre modificateur de (\w+)", d)
    if m and mod is not None:                            # v53 : Crachat d'acide (Constitution, minimum 1)
        return max(1, mod(_ABILITY.get(m.group(1), "Constitution")))
    m = re.search(r"(\d+|une|deux|trois) fois par repos", d) or re.search(r"utilisable (\d+) fois", d)
    if m:
        return {"une": 1, "deux": 2, "trois": 3}.get(m.group(1)) or int(m.group(1))
    if "revient apres un repos" in d or re.search(r"(?:ne pouvez plus|ne pourrez plus|ne peut plus)[^.]{0,40}"
                                                       r"(?:avant|jusqu'a)[^.]{0,40}repos", d):
        return 1                                         # « Une fois utilisé, … plus avant un repos long »
    return None


def recovery_of(description: str) -> str:
    d = norm(description)
    return "repos court" if "repos court" in d else "repos long"


def min_level(description: str) -> int:
    """Niveau de personnage requis : « À partir du niveau 3 », « Lorsque vous atteignez le niveau 3 de
    personnage », « À partir du niveau de personnage 5 » (v53 : formulations 2024)."""
    d = norm(description)
    m = re.search(r"(?:a partir du niveau|^niveau|^au niveau|atteignez le niveau)(?: de personnage)? (\d+)", d)
    return int(m.group(1)) if m else 1



class RaceActionsMixin:
    """Mélangé à Engine : utilise ch, db, prof, mod, total_level, race_capacities, breath_weapon."""

    def _race_trait_list(self) -> list[dict]:
        race = self.db.races.get(self.ch.race) or {}
        out = [dict(c, _src=self.ch.race) for c in race.get("capacites", [])]
        sub = self.subrace() or {}
        out += [dict(c, _src=sub.get("nom", "")) for c in sub.get("capacites", [])]
        kept = self.race_choice_traits(out)              # v53 : options d'espèce choisies (Goliath, lignées…)
        return [dict(c, _src=c.get("_src", self.ch.race)) for c in kept]

    def _race_formula(self, description: str) -> tuple[str, str, bool]:
        """(formule résolue, type de dégâts, soin ?) d'un trait : « 1d12 + votre modificateur de Constitution »,
        « dégâts égaux à votre bonus de maîtrise », « points de vie égal à votre niveau »…"""
        d = norm(description)
        heal = bool(re.search(r"(rend|rendez|regagne|regagnez|recupere|recuperez)[^.]{0,40}points de vie", d))
        dtype = ""
        m = re.search(r"degats(?: de)? (" + "|".join(_DAMAGE_TYPES) + r")", d) or \
            re.search(r"\d+d\d+[^.]{0,60}?(" + "|".join(_DAMAGE_TYPES) + r")", d)
        if m:
            dtype = _DMG_TYPE_FR.get(m.group(1), m.group(1))
        m = re.search(r"(\d+d\d+)(\s*\+\s*votre (modificateur de (\w+)|bonus de maitrise|niveau))?", d)
        if m:
            flat = 0
            if m.group(4):
                flat = self.mod(_ABILITY.get(m.group(4), "Force"))
            elif re.search(r"ajoutez votre modificateur de constitution au resultat", d):   # v72 : Endurance de la pierre
                flat = self.mod("Constitution")
            elif m.group(3) == "bonus de maitrise":
                flat = self.prof
            elif m.group(3) == "niveau":
                flat = self.total_level
            return (m.group(1) + ("{:+d}".format(flat) if flat else "")), dtype, heal
        m = re.search(r"nombre de d(\d+) egal a votre bonus de maitrise", d)
        if m:                                            # v58 : Mains guérisseuses (2024, Multivers) — maîtrise × d4
            return "{}d{}".format(self.prof, m.group(1)), dtype, heal
        m = re.search(r"(?:degats|points de vie|pv)[^.]{0,50}?eg(?:al|ale|aux|ales) a votre (bonus de maitrise|niveau)", d)
        if m:
            return str(self.prof if m.group(1) == "bonus de maitrise" else self.total_level), dtype, heal
        return "", dtype, heal

    def _race_temp_hp(self, description: str, on_hit: bool = False) -> int:
        """PV temporaires gagnés sans condition à l'utilisation d'un trait : « un nombre de points de vie
        temporaires égal à votre bonus de maîtrise » (Orc), « égaux à 2 × votre bonus de maîtrise » (Féral).
        Un gain conditionnel (« si elle touche » : Mâchoires affamées) reste à appliquer à la main."""
        d = norm(description)
        m = re.search(r"(?:points de vie|pv) temporaires eg(?:al|ale|aux|ales) a (?:(\d+) [x×] )?votre "
                      r"(bonus de maitrise|niveau)", d)
        if not m or bool(re.search(r"si (?:elle|l'attaque|vous) touche", d[:m.start()])) != on_hit:
            return 0                                     # on_hit : seulement le gain conditionné au toucher
        return int(m.group(1) or 1) * (self.prof if m.group(2) == "bonus de maitrise" else self.total_level)

    def race_actions(self) -> list[dict]:
        """Actions de race au format des actions de classe (sans l'état d'utilisation)."""
        out = []
        breath = self.breath_weapon() if hasattr(self, "breath_weapon") else None
        breath_2024 = breath is not None and self.breath_2024()
        for c in self._race_trait_list():
            name, desc = c.get("nom", ""), c.get("description", "")
            is_breath = breath is not None and "souffle" in norm(name) and "infini" not in norm(name) and \
                "metallique" not in norm(name)           # v53 : 2e souffle du drakéide métallique : action à part
            if breath_2024 and "ascendance" in norm(name) and "arme de souffle." in norm(desc):
                is_breath = True                         # v55 : Drakéide 2024, souffle dans l'Ascendance draconique
            if is_breath and any(a["id"] == "souffle" for a in out):
                continue                                 # v55 : une seule tuile de souffle par personnage
            if norm(name) == "ascendance gigante" and self.race_choice("ascendance_gigante"):
                continue                                 # v72 : seule l'option choisie a sa tuile (et ses utilisations)
            second = "souffle metallique" in norm(name)  # v53 : 2e souffle (Fizban), 1 / repos long, niveau 5
            if not is_breath and not second and not is_race_action(name, desc):
                continue
            lvl = min_level(desc)
            kind = action_type(desc)
            if is_breath:                                # v55 : une seule tuile « Souffle draconique — <type> »,
                key, uses = "souffle", int(breath.get("utilisations") or 1)   # dès le niveau 1, une action
                formula, dtype, heal = breath["degats"], breath["type"], False
                lvl, kind = 1, "Action"
                name = SO.breath_tile_name(dtype)
                desc = "{}{} — {}, JS de {} DD {} (8 + Constitution + maîtrise), {} {} (moitié en cas de réussite)."\
                    .format("Remplace une des attaques de l'action Attaque. " if breath.get("fizban") else "",
                            "Souffle de votre ascendance draconique ({})".format(breath["couleur"]) if breath["couleur"]
                            else "Choisissez la couleur du dragon ancestral (assistant de niveau)",
                            breath["zone"] or "zone selon la couleur", breath["js"], breath["dd"], breath["degats"],
                            breath["type"])
            else:
                key = "race:{}:{}".format(_slug(c["_src"] or self.ch.race), _slug(name))
                uses = 1 if second else uses_of(desc, self.prof, self.mod)
                formula, dtype, heal = self._race_formula(desc)
            jet = "degats" if formula and ("d" in formula or heal) else "aucun"     # bonus fixe : affiché seulement
            temp = self._race_temp_hp(desc)              # v53 : Poussée d'adrénaline, Métamorphose… PV temp. appliqués
            temp_hit = self._race_temp_hp(desc, on_hit=True)   # v53 : « si elle touche » (Mâchoires affamées)
            extra = {}
            if norm(self.ch.race) == "feral" and norm(name) == "metamorphose":   # v54 : forme active (effet)
                extra = {"effet": self.feral_effect(), "bascule": True}
                if extra["effet"] == "peau_de_bete":     # Peau de bête : 1d6 PV temporaires de plus, lancés
                    extra.update(pv_temp_des="1d6+{}".format(temp), pv_temp=0)
            elif norm(name) in TRAIT_EFFECTS:
                extra = {"effet": TRAIT_EFFECTS[norm(name)], "bascule": True}
            elif norm(name) == "revelation celeste":
                extra = self._revelation_extra()
            if norm(name) == "forme de metamorphose : longues dents":
                extra = {"requiert_effet": "longues_dents",   # v54 : morsure seulement pendant la métamorphose
                         "mains_nues": True}     # v55 : jet d'attaque à mains nues (une arme peut rester équipée)
                jet = "attaque_mains_nues" if jet == "degats" else jet
            natural = next((v for k, v in NATURAL_ATTACK.items() if norm(name).startswith(k)), "")
            if natural:                                  # v55 : attaque spéciale avec la Morsure (Homme-lézard) :
                bite = next((t for t in self._race_trait_list()      # le jet à mains nues de la fiche, les dégâts de
                             if norm(t.get("nom", "")) == natural), None)   # la Morsure, PV temp. si elle touche
                formula, dtype, _heal = self._race_formula(bite.get("description", "")) if bite else ("", "", False)
                if not formula:
                    formula, dtype = "1d6{:+d}".format(self.mod("Force")), "tranchant"
                extra = dict(extra, mains_nues=True)
                jet = "attaque_mains_nues"
            if norm(name) == "don feerique":             # v55 : l'action Aider (action bonus) dès le niveau 1 ;
                lvl, jet, formula = 1, "aucun", ""        # les options (Hospitalité…) au niveau 3
                extra = {"aide_feerique": True, "options_aide": self.fey_gift_options()}
            if is_breath:                                # v55 : JS de la cible affiché avec les dégâts, teinte
                extra = dict(extra, souffle={"carac": breath["js"], "dd": breath["dd"], "succes": "moitie",
                                             "echec": "", "reussite": "", "source": name},
                             teinte=SO.BREATH_TINTS.get(breath["couleur"], ""))
            elif norm(name) in RACE_SAVES or extra.get("effet") == "revelation_linceul":
                carac, mods, fail = RACE_SAVES.get(norm(name)) or RACE_SAVES["voile necrotique"]
                extra = dict(extra, js_race={"carac": carac, "dd": 8 + self.prof + max(self.mod(m) for m in mods),
                                             "succes": "aucun", "echec": fail, "reussite": "", "source": name})
            elif norm(name) == "pas invisible":          # v72 : Firbolg — un tour, rompu en attaquant
                extra = {"effet": "invisibilite_sort", "etat_rounds": 1}
            elif norm(name) == "defense de carapace":    # Tortle
                extra = {"effet": "defense_carapace", "bascule": True}
                if "defense_carapace" in self.ch.effets_actifs:   # en sortir : une action bonus
                    extra.update(type="Action bonus", nom="Sortir de la carapace", description=desc)
            elif norm(name) == "benediction de la reine corbeau" and self.total_level >= 3:   # Shadar-kai
                extra = {"effet": "benediction_corbeau", "etat_rounds": 1}
            elif jet == "degats" and not heal and _RACE_SAVE.search(norm(desc)):
                m = _RACE_SAVE.search(norm(desc))
                half = "moitie" in norm(desc)
                extra = dict(extra, js_race={"carac": _ABILITY[m.group(1)],
                                             "dd": 8 + self.prof + self.mod(_ABILITY[m.group(2)]),
                                             "succes": "moitie" if half else "aucun", "echec": "", "reussite": "",
                                             "source": name})
            out.append(dict({"id": key, "nom": name, "icone": "🐉" if is_breath else _ICONS[kind],
                        "classe": "", "race": c["_src"] or self.ch.race, "niveau": lvl, "type": kind,
                        "cout": {"ressource": key, "n": 1} if uses else {}, "jet": jet, "degats": formula,
                        "type_degats": dtype, "soin": heal, "description": desc, "origine": "race",
                        "ressource_race": key if uses else "", "utilisations": uses or 0, "pv_temp": temp,
                        "pv_temp_si_touche": temp_hit,
                        # v55 : sans utilisations comptées (Longues dents…), rien à récupérer
                        "recuperation": (breath.get("recuperation") or "repos court") if is_breath else
                        recovery_of(desc) if uses else ""},
                            **extra))
            if norm(name) in TWO_WAYS:                   # v72 : une tuile par option, mêmes utilisations
                out += self._two_ways(out.pop(), TWO_WAYS[norm(name)])
            if norm(name) == "fuite agile":              # v72 : Se désengager / Se cacher, comme l'Action astucieuse
                base = out.pop()
                if self.class_level("Roublard") < 2:
                    out += [dict(t, nom=t["nom"].replace("Action astucieuse", name),
                                 description=t["description"].replace("Action astucieuse du roublard", name))
                            for t in self.cunning_actions_tiles(base) if t["effet"] != "foncer"]
        if "potion_souffle" in self.ch.effets_actifs:    # v55 : Potion de souffle enflammé — 3 souffles, puis
            out.append({"id": "potion_souffle", "nom": "Souffle enflammé (potion)", "icone": "🐉",   # l'état finit
                        "classe": "", "race": "Potion de souffle enflammé", "niveau": 1, "type": "Action bonus",
                        "cout": {"ressource": "potion_souffle", "n": 1}, "jet": "degats", "degats": "4d6",
                        "type_degats": "feu", "soin": False, "origine": "race",
                        "description": "Potion de souffle enflammé : soufflez du feu sur une cible à 9 m — JS de "
                                       "Dextérité DD 13, 4d6 feu (moitié en cas de réussite). 3 souffles au plus, "
                                       "pendant 1 heure : l'état prend fin au troisième.",
                        "ressource_race": "potion_souffle", "utilisations": 3, "pv_temp": 0, "pv_temp_si_touche": 0,
                        "recuperation": "fin de l'effet", "teinte": SO.POTION_TINT,
                        "souffle": {"carac": "Dextérité", "dd": 13, "succes": "moitie", "echec": "", "reussite": "",
                                    "source": "Souffle enflammé (potion)"}})
        level = self.total_level
        return [a for a in out if level >= a["niveau"]]

    def _two_ways(self, base: dict, ways: tuple) -> list[dict]:
        """Trait à deux options : une tuile par option, qui dépense la même ressource (un seul compteur)."""
        out, lvl = [], self.total_level
        dice = "{}d6".format(1 + (lvl >= 6) + (lvl >= 11) + (lvl >= 16))
        for suffix, name, carac, fail, text in ways:
            hurts = "{}" in text
            save = {"carac": carac, "dd": 8 + self.prof + self.mod("Constitution"), "succes": "aucun", "echec": fail,
                    "reussite": "", "source": base["nom"]}
            out.append(dict(base, id=base["id"] + suffix, nom=name, description=text.format(dice), js_race=save,
                            jet="degats" if hurts else "aucun", degats=dice if hurts else "",
                            type_degats="poison" if hurts else "",
                            type="Action" if "Attaquer" in text else base["type"],
                            ressource_race=base["ressource_race"] if not suffix else ""))
        return out

    def _revelation_extra(self) -> dict:
        """Révélation céleste : forme choisie une fois (Multivers) ou à chaque transformation (2024)."""
        names = [c.get("nom", "") for c in (self.db.races.get(self.ch.race) or {}).get("capacites", [])]
        opts = [{"nom": n, "effet": REVELATIONS[n], "description": next(
            (c.get("description", "") for c in (self.db.races.get(self.ch.race) or {}).get("capacites", [])
             if c.get("nom") == n), "")} for n in names if n in REVELATIONS]
        fixed = self.race_choice("revelation") if hasattr(self, "race_choice") else []
        if fixed:                                        # Multivers : choix définitif (onglet Race)
            return {"effet": REVELATIONS[fixed[0]], "bascule": True}
        return {"effet": opts[0]["effet"] if opts else "", "bascule": True, "choix": "forme", "options_effet": opts}

    def race_action_trackers(self) -> list[dict]:
        """Compteurs à sphères des actions de race limitées (le souffle draconique garde sa clé « souffle »)."""
        out = []
        for a in self.race_actions():
            if not a["ressource_race"]:
                continue
            out.append({"key": a["ressource_race"], "label": a["nom"], "total": a["utilisations"],
                        "kind": "souffle" if a["ressource_race"] == "souffle" else "inspiration",
                        "recover": a["recuperation"], "where": "combat", "de": "", "race": True,
                        "info": "Capacité de race ({}) — {} utilisation{} — récupération au {}".format(
                            a["race"], a["utilisations"], "s" * (a["utilisations"] > 1), a["recuperation"])})
        return out

    def has_race_actions(self) -> bool:
        return bool(self.race_actions())

    # v55 : Chance du nombre (Hobgobelin) / Sauver la face (2014) — bonus ajouté APRÈS avoir vu un jet raté
    NUMBERS_LUCK = {"chance du nombre": 3, "sauver la face": 5}      # nom normalisé -> bonus maximal
    NUMBERS_LUCK_KINDS = ("test", "competence", "sauvegarde", "attaque", "sort")

    def after_roll_tile(self, a: dict) -> bool:
        """La tuile d'un trait qui s'utilise dans la fenêtre de dés l'explique seulement (rien n'est dépensé)."""
        if a.get("id") == "cap:eclair_genie":            # v82 : aussi pour le jet d'une créature à 9 m, la tuile reste
            return False
        if a.get("id") in getattr(self, "AFTER_ROLL", {}) or a.get("id") == "cap:dephasage_chronal":
            return True                                  # v55 : relances de classe (fenêtre de dés)
        return norm(a.get("nom", "")) in self.NUMBERS_LUCK and a.get("origine") == "race"

    def numbers_luck(self, kind: str = "") -> Optional[dict]:
        """Trait « Chance du nombre » utilisable sur ce type de jet : {key, nom, max, reste}, sinon None."""
        if kind and kind not in self.NUMBERS_LUCK_KINDS:
            return None
        for a in self.race_actions():
            if not self.after_roll_tile(a) or not a["ressource_race"]:
                continue
            left = a["utilisations"] - self.resource_used(a["ressource_race"])
            if left > 0:
                return {"key": a["ressource_race"], "nom": a["nom"], "max": self.NUMBERS_LUCK[norm(a["nom"])],
                        "reste": left}
        return None

    def use_numbers_luck(self, allies: int, kind: str = "") -> dict:
        """Dépense une utilisation : bonus = nombre d'alliés vus à 9 m ou moins (plafonné). {bonus, text} ;
        bonus 0 et rien de dépensé si le trait est indisponible ou sans allié."""
        luck = self.numbers_luck(kind)
        try:
            n = int(allies)
        except (TypeError, ValueError):
            n = 0
        if luck is None or n < 1:
            return {"bonus": 0, "text": ""}
        bonus = min(n, luck["max"])
        self.set_resource_used(luck["key"], self.resource_used(luck["key"]) + 1)
        return {"bonus": bonus, "text": "{} +{} ({} allié{} à 9 m ou moins)".format(
            luck["nom"], bonus, n, "s" * (n > 1))}

    def fey_gift_options(self) -> list[dict]:
        """v55 : Don féerique (Hobgobelin) — options d'une Aide à partir du niveau 3."""
        if self.total_level < 3:
            return []
        return [{"cle": "hospitalite", "nom": "Hospitalité",
                 "texte": "Vous et la créature aidée gagnez 1d6 + {} PV temporaires.".format(self.prof),
                 "pv_temp": "1d6+{}".format(self.prof)},
                {"cle": "passage", "nom": "Passage",
                 "texte": "Vous et la créature aidée gagnez +3 m de vitesse jusqu'au début de votre prochain tour."},
                {"cle": "rancune", "nom": "Rancune",
                 "texte": "La cible de l'Aide a le désavantage à son prochain jet d'attaque avant le début de "
                          "votre prochain tour."}]

    def race_reactions(self) -> list[dict]:
        """Réactions raciales (Endurance de pierre, Esquive hadozi, Gambade heureuse…) pour l'encart Réactions."""
        return [{"cle": "race:" + a["nom"], "nom": a["nom"], "icone": "🛡", "source": "Race : " + a["race"],
                 "declencheur": "Voir la description du trait.", "effet": a["description"]}
                for a in self.race_actions() if a["type"] == "Réaction"]

