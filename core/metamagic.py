"""
Métamagie (v78) : une option s'« arme », le prochain sort qui s'y prête l'applique et les points partent à ce moment-là.
État : etat_classe["metamagie_prete"] = {genre: complément} (options armées), etat_classe["metamagie_sort"] = {"sort": nom,
"genres": {...}} (le sort en cours de résolution). Rien n'est armé dans l'exe : ses tuiles dépensent les points tout de suite.
"""
from __future__ import annotations

import re

from . import rules as R
from .durations import parse_rounds
from .rules import norm

KINDS = {"sort_prudent": "prudent", "sort_prevenant": "prudent", "sort_distant": "distant", "sort_ample": "distant",
         "sort_amplifie": "renforce", "sort_renforce": "renforce", "sort_etendu": "etendu", "sort_intensifie": "intensifie",
         "sort_accelere": "accelere", "sort_discret": "discret", "sort_subtil": "discret", "sort_jumeau": "jumeau",
         "sort_transmute": "transmute"}                  # Sort guidé / chercheur : après un jet raté (AFTER_ROLL)
ELEMENTS = ("acide", "froid", "feu", "foudre", "poison", "tonnerre")
_NUM = {"deux": 2, "trois": 3, "quatre": 4, "cinq": 5, "six": 6, "huit": 8, "dix": 10, "douze": 12}
_NO_TARGETS = ("creation de nourriture et d'eau", "corde enchantee", "animation des morts")   # « quinze humanoïdes » nourris, corde où l'on se cache
ANY_NUMBER = 20
_ANY = re.compile(r"nombre quelconque de creatures|(?:chaque|les|toutes les) creatures? (?:de votre choix )?(?:que vous pouvez voir )?"
                  r"(?:et )?(?:qui se (?:trouvent|trouve) )?a portee")
PRET, COURS = "metamagie_prete", "metamagie_sort"


def kind_of(tile: str) -> str:
    """Genre d'une tuile « classe:meta:sort_prudent » (ou « meta:… »), "" sinon."""
    return KINDS.get(tile.split("meta:", 1)[1], "") if "meta:" in tile else ""


def spell_targets(spell: dict, level: int = 0) -> int:
    """Créatures qu'un sort visé peut prendre, lu dans son texte : « jusqu'à trois créatures », « une créature
    supplémentaire par niveau d'emplacement au-delà »."""
    if not spell or R.spell_key(spell["nom"]) in _NO_TARGETS:
        return 1
    text = norm(spell.get("description_complete") or spell.get("description") or "").replace("’", "'")
    if _ANY.search(text):                                 # Parole divine, Compulsion, Mot de radiance : autant qu'on veut
        return ANY_NUMBER
    m = re.search(r"(?:jusqu'a|(vous et )?un maximum de) (\w+) (?:creatures|humanoides|betes|cibles)", text)
    n = _NUM.get(m.group(2), 1) + bool(m.group(1)) if m else 1
    if n == 1:                                            # Hurlement psychique, Lien d'essence, Aspersion d'acide 2014
        m = re.search(r"(?:de|ou|^|\. ?) ?(deux|dix) creatures (?:de votre choix|que vous voyez a portee|a portee)", text)
        n = _NUM[m.group(1)] if m else 1
    m = re.search(r"jusqu'a (\w+) autres cibles", text)   # Chaîne d'éclairs : la première, et trois autres
    n = 1 + _NUM.get(m.group(1), 0) if m else n
    more = re.search(r"(?:(?:creature|cible|humanoide|bete) supplementaire[^.]{0,40}|eclair supplementaire [^.]{0,90})niveau", text)
    base = int(spell.get("niveau") or 0)
    return n + (max(0, int(level or 0) - base) if more and base else 0)


class MetamagicMixin:
    """Mélangé à Engine."""

    def metamagic_armed(self) -> dict:
        return dict((self.ch.etat_classe or {}).get(PRET) or {})

    def metamagic_running(self, spell_name: str) -> dict:
        """Options appliquées au sort en cours de résolution ({} pour un autre sort)."""
        cur = (self.ch.etat_classe or {}).get(COURS) or {}
        return dict(cur.get("genres") or {}) if norm(cur.get("sort") or "") == norm(spell_name or "-") else {}

    def metamagic_max(self) -> int:
        """Options par sort : une (deux avec Sorcellerie incarnée, 2024 niveau 7, pendant Sorcellerie innée)."""
        return 2 if self.sheet_edition == 2024 and self.class_level("Ensorceleur") >= 7 and \
            "sorcellerie_innee" in self.ch.effets_actifs else 1

    def metamagic_action(self, kind: str) -> dict:
        return next((a for a in self.metamagic_actions() if kind_of(a["id"]) == kind), {})

    def arm_metamagic(self, kind: str, extra="") -> str:
        """Arme l'option, ou la range si elle l'est déjà ; renvoie le message. ValueError : points insuffisants."""
        a, armed = self.metamagic_action(kind), self.metamagic_armed()
        if not a:
            raise ValueError("Vous ne connaissez pas cette option de métamagie.")
        name = a["nom"].split(" : ")[-1]
        if kind in armed and (kind != "transmute" or not extra or armed[kind] == extra):
            armed.pop(kind)
            msg = "{} : rangé, aucun point dépensé.".format(name)
        else:
            others = [k for k in armed if k != "renforce" and k != kind]
            for k in others[:max(0, len(others) - self.metamagic_max() + 1)] if kind != "renforce" else []:
                armed.pop(k)                              # une seule option par sort (sauf Sort renforcé)
            armed[kind] = extra or 1
            cost = sum(int((self.metamagic_action(k).get("cout") or {}).get("n") or 0) for k in armed)
            if cost > self.sorcery_points()[0]:
                raise ValueError("{} : pas assez de points de sorcellerie.".format(name))
            msg = "{} : prêt. Il s'appliquera au prochain sort qui s'y prête{}.".format(
                name, " ({})".format(extra) if extra else "")
        self.ch.etat_classe[PRET] = armed
        if not armed:
            self.ch.etat_classe.pop(PRET, None)
        return msg

    def metamagic_refusal(self, kind: str, spell: dict, level: int = 0, zone: bool = False) -> str:
        """Pourquoi l'option ne s'applique pas à ce sort ; "" si elle s'applique."""
        from .turn import spell_economy
        reach = norm(str(spell.get("portee") or ""))
        text = norm(spell.get("description_complete") or spell.get("description") or "")
        if kind in ("prudent", "intensifie") and "jet de sauvegarde" not in text and "jets de sauvegarde" not in text:
            return "ce sort ne demande aucun jet de sauvegarde"
        if kind == "distant" and not reach.startswith("contact") and self.spell_range_m(spell) < 1.5:
            return "ce sort n'a pas de portée à doubler"
        if kind == "renforce" and not spell.get("degats"):
            return "ce sort n'inflige pas de dégâts"
        if kind == "etendu" and (parse_rounds(spell.get("duree") or "") or 0) < 10:
            return "ce sort dure moins de 1 minute"
        if kind == "accelere" and spell_economy(spell) != "Action":
            return "ce sort ne se lance pas en une action"
        if kind == "transmute" and not any(e in norm(str(spell.get("type_degats") or "")) for e in ELEMENTS):
            return "ses dégâts ne sont pas d'un type transmutable"
        if kind == "jumeau":
            if self.sheet_edition == 2024:
                return "" if re.search(r"(?:creature|cible|humanoide|bete) supplementaire", text) else \
                    "il ne vise pas une créature de plus à un niveau supérieur"
            res = self.spell_resolution(spell["nom"], level) or {}
            if zone or "projectile" in norm(spell["nom"]) or reach.startswith(("personnel", "soi")) or spell_targets(spell, level) > 1 or \
                    self.buff_target_count(spell["nom"], level) > 1 or int(res.get("rayons") or 1) > 1:
                return "il doit viser une seule créature, et pas seulement vous"
        return ""

    def metamagic_for(self, spell: dict, level: int = 0, zone: bool = False) -> dict:
        """Options armées que ce sort appliquerait."""
        return {k: v for k, v in self.metamagic_armed().items() if not self.metamagic_refusal(k, spell, level, zone)}

    def begin_metamagic(self, spell: dict, level: int = 0, zone: bool = False) -> list[str]:
        """Au lancement : dépense les points des options qui s'appliquent et les attache au sort. ValueError : pas
        assez de points."""
        self.ch.etat_classe.pop(COURS, None)
        armed = self.metamagic_armed()
        if not armed:
            return []
        used, out = self.metamagic_for(spell, level, zone), []
        for k in used:
            a = self.metamagic_action(k)
            if not a:
                continue
            name = a["nom"].split(" : ")[-1]
            cost = int((a.get("cout") or {}).get("n") or 0)
            if k == "jumeau" and self.sheet_edition != 2024 and cost:   # coût = niveau du sort, 1 pour un sort mineur
                cost += max(1, int(level or spell.get("niveau") or 0)) - 1
            if cost > self.sorcery_points()[0]:
                raise ValueError("{} : il faut {} points de sorcellerie.".format(name, cost))
            res = self.use_class_action(a["id"])
            if not res.get("ok"):
                raise ValueError(res.get("message") or name + " : indisponible.")
            extra = cost - int((a.get("cout") or {}).get("n") or 0)
            if extra > 0:
                self.set_resource_used("sorcellerie", self.resource_used("sorcellerie") + extra)
            out.append("🔮 {} : {} point{} de sorcellerie.".format(name, cost, "s" * (cost > 1)))
        for k in armed:
            if k not in used:
                out.append("🔮 {} : sans effet sur {} ({}), gardé pour le prochain sort.".format(
                    (self.metamagic_action(k).get("nom") or k).split(" : ")[-1], spell["nom"],
                    self.metamagic_refusal(k, spell, level, zone)))
        left = {k: v for k, v in armed.items() if k not in used}
        self.ch.etat_classe[PRET] = left
        if not left:
            self.ch.etat_classe.pop(PRET, None)
        if used:
            self.ch.etat_classe[COURS] = {"sort": spell["nom"], "genres": used}
        if "etendu" in used and spell.get("concentration") and self.sheet_edition == 2024:
            self.ch.etat_classe["conc_etendue"] = spell["nom"]
        return out

    def spell_rounds(self, spell: dict) -> int:
        """Durée d'un sort en rounds, doublée par Sort étendu (24 heures au plus)."""
        n = parse_rounds((spell or {}).get("duree") or "") or 0
        if (spell or {}).get("nom") == "Coup au but":     # v78 : sert au prochain tour, à la fin duquel il s'arrête
            n = 2
        return max(n, min(2 * n, 14400)) if n and "etendu" in self.metamagic_running((spell or {}).get("nom") or "") else n
