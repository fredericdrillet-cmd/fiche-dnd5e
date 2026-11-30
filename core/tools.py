"""
Outils (v53) — maîtrises d'outils, tests d'outil et fabrication ; logique pure mélangée à Engine.

Sources des maîtrises : classe de départ (Roublard : outils de voleur ; Druide : matériel d'herboriste ; Artificier :
outils de voleur et de bricoleur + un outil d'artisan au choix ; Barde : instruments de musique ; Moine : un outil
d'artisan ou un instrument au choix), multiclassage, historique, dons / sous-classe (granted_tools) et outils ajoutés
à la main dans l'inventaire (ch.outils).

Chaque outil maîtrisé décrit dans la base (data « outils ») devient une tuile « Utiliser un objet » (action) de
l'onglet En partie : test de caractéristique de l'outil (modificateur + bonus de maîtrise, avantages des effets
actifs) pour une utilisation prévue (« crocheter une serrure (DD 15) ») ou un autre test, et fabrication d'un objet
de la liste de l'outil (règle 2024 : matières premières à la moitié du prix, un jour de 8 heures par tranche de
10 po du prix).
"""
from __future__ import annotations

import math
import re
from typing import Optional

from .rules import norm

CLASS_TOOLS = {"Roublard": ["Outils de voleur"], "Druide": ["Matériel d’herboriste"],
               "Artificier": ["Outils de voleur", "Outils de bricoleur"], "Barde": ["Instrument de musique"]}
CLASS_TOOL_CHOICES = {"Artificier": ("artisan", "Outil d'artisan (Artificier)"),
                      "Moine": ("artisan_instrument", "Outil d'artisan ou instrument de musique (Moine)")}


def _key(name: str) -> str:
    return re.sub(r"[’']", "'", norm(name or "")).strip()


class ToolsMixin:
    """Mélangé à Engine."""

    # ------------------------------------------------------------------ catalogue
    def tool_data(self, name: str) -> Optional[dict]:
        k = _key(name)
        for t in self.db.tools:
            if _key(t["nom"]) == k:
                return t
        for t in self.db.tools:                          # « Outils de voleurs », « matériel d'herboriste »…
            tk = _key(t["nom"])
            if k and (k in tk or tk in k):
                return t
        return None

    def class_tool_option_sets(self) -> list[dict]:
        """Choix d'outil de la classe de départ (Artificier, Moine)."""
        if not self.ch.classes:
            return []
        first = self.ch.classes[0]["nom"]
        rule = CLASS_TOOL_CHOICES.get(first)
        if not rule:
            return []
        kind, label = rule
        opts = {t["nom"]: "{} — {}".format(t.get("caracteristique", ""), t.get("utilisation", ""))
                for t in self.db.tools if t.get("categorie") == "Outils d'artisan" or
                (kind == "artisan_instrument" and _key(t["nom"]) == _key("Instrument de musique"))}
        key = "outil:classe"
        chosen = [c for c in (self.ch.options_classe or {}).get(key, []) if c in opts][:1]
        return [{"key": key, "label": label, "total": 1, "options": opts, "chosen": chosen}]

    def class_tools(self) -> list[str]:
        """Outils maîtrisés grâce aux classes (départ : liste complète ; multiclassage : rules.MULTICLASS_TOOLS)."""
        from .rules import MULTICLASS_TOOLS
        out = []
        for i, e in enumerate(self.ch.classes):
            out += CLASS_TOOLS.get(e["nom"], []) if i == 0 else MULTICLASS_TOOLS.get(e["nom"], [])
        for s in self.class_tool_option_sets():
            out += s["chosen"]
        return out

    def tool_proficiencies(self) -> list[str]:
        """Tous les outils maîtrisés (noms du catalogue quand ils y sont), sans doublon."""
        bg = (self.db.backgrounds.get(self.ch.historique) or {}).get("outil_maitrise", "") or ""
        raw = list(self.class_tools()) + [x.strip() for x in re.split(r",| et ", bg) if x.strip() and
                                          x.strip() not in ("-", "—")]
        raw += list(self.granted_tools()) + list(self.ch.outils or [])
        out, seen = [], set()
        for name in raw:
            t = self.tool_data(name)
            label = t["nom"] if t else name
            if _key(label) not in seen:
                seen.add(_key(label))
                out.append(label)
        return out

    # ------------------------------------------------------------------ tests
    def tool_uses(self, name: str) -> list[dict]:
        """Utilisations prévues de l'outil : [{label, dd}] (« crocheter une serrure (DD 15) »)."""
        t = self.tool_data(name) or {}
        out = []
        for part in re.split(r",\s*(?![^()]*\))", t.get("utilisation", "") or ""):
            m = re.search(r"\(DD\s*(\d+)\)", part)
            label = re.sub(r"\s*\(DD\s*\d+\)", "", part).strip()
            if label:
                out.append({"label": label[0].upper() + label[1:], "dd": int(m.group(1)) if m else 0})
        return out

    def tool_check_detail(self, name: str) -> dict:
        """{carac, bonus, detail, avantage, desavantage, echec, maitrise} du test d'outil."""
        t = self.tool_data(name) or {}
        ab = t.get("caracteristique") or "Dextérité"
        prof = _key(name) in {_key(x) for x in self.tool_proficiencies()}
        fx = self.check_mods(ab)
        from . import rules as R
        detail = [(R.mod_label(ab), "{:+d}".format(self.mod(ab)))]
        if prof:
            detail.append(("Maîtrise : {}".format(t.get("nom", name)), "{:+d}".format(self.prof)))
        elif self.has_feature("touche-a-tout"):
            detail.append(("Touche-à-tout", "{:+d}".format(self.prof // 2)))
        return {"carac": ab, "maitrise": prof, "bonus": self.mod(ab) + (self.prof if prof else 0) + fx["bonus"],
                "detail": detail + fx["detail"], "avantage": fx["avantage"], "desavantage": fx["desavantage"],
                "echec": fx["echec"]}

    def tool_check_spec(self, name: str, use: str = "", dd: int = 0):
        from . import dice as D
        d = self.tool_check_detail(name)
        title = "{} ({}){}".format(name, d["carac"], " — " + use if use else "")
        spec = D.spec_from_detail(title, "test", d["detail"], d["avantage"], d["desavantage"], d["echec"],
                                  note="DD {}".format(dd) if dd else "")
        spec.ability = d["carac"]
        if dd:
            spec.title += " — DD {}".format(dd)
        return self._apply_floors(spec, d["carac"], "test")

    # ------------------------------------------------------------------ fabrication
    def tool_craftables(self, name: str) -> list[str]:
        return [c for c in (self.tool_data(name) or {}).get("artisanat") or [] if c]

    def craft_info(self, tool: str, item: str) -> dict:
        """Coût et durée de fabrication (2024) : {objet, prix_po, matieres_po, jours, connu}."""
        eq = getattr(self.db, "equipment", {}) or {}
        hit = next((v for k, v in eq.items() if _key(k) == _key(item)), None)
        price = 0.0
        if hit and hit.get("prix"):
            m = re.match(r"\s*([\d.,]+)\s*(po|pa|pc)", hit["prix"])
            if m:
                price = float(m.group(1).replace(",", ".")) * {"po": 1, "pa": 0.1, "pc": 0.01}[m.group(2)]
        name = hit["nom"] if hit else item[0].upper() + item[1:]
        if _key(item).startswith("potion de guerison"):  # 2024 : matériel d'herboriste — 1 jour, 25 po
            return {"objet": name, "prix_po": price, "matieres_po": 25.0, "jours": 1, "connu": True}
        return {"objet": name, "prix_po": price, "matieres_po": price / 2, "jours": max(1, math.ceil(price / 10)),
                "connu": hit is not None and price > 0}

    def craft_item(self, tool: str, item: str) -> str:
        """Ajoute l'objet fabriqué à l'inventaire (les matières premières et le temps sont rappelés)."""
        if _key(tool) not in {_key(x) for x in self.tool_proficiencies()}:
            return "Il faut maîtriser {} pour fabriquer cet objet.".format(tool)
        info = self.craft_info(tool, item)
        self.add_item(info["objet"])
        if not info["connu"]:
            return "Fabriqué avec {} : {} (coût et durée : voir le MJ — règles de fabrication).".format(
                tool, info["objet"])
        return "Fabriqué avec {} : {} ({:g} po de matières premières, {} jour{} de travail de 8 heures).".format(
            tool, info["objet"], info["matieres_po"], info["jours"], "s" * (info["jours"] > 1))

    def craft_text(self, tool: str, item: str) -> str:
        info = self.craft_info(tool, item)
        if not info["connu"]:
            return "{} : coût et durée à voir avec le MJ.".format(info["objet"])
        return "{} : {:g} po de matières premières (prix {:g} po), {} jour{} de travail de 8 heures.".format(
            info["objet"], info["matieres_po"], info["prix_po"], info["jours"], "s" * (info["jours"] > 1))

    # ------------------------------------------------------------------ tuiles
    def tool_tiles(self) -> list[dict]:
        from . import rules as R
        out = []
        for i, name in enumerate(self.tool_proficiencies()):
            t = self.tool_data(name)
            if not t:
                continue
            d = self.tool_check_detail(name)
            uses = "; ".join("{}{}".format(u["label"], " (DD {})".format(u["dd"]) if u["dd"] else "")
                             for u in self.tool_uses(name))
            craft = self.tool_craftables(name)
            out.append({"id": "outil:{}".format(i), "nom": name, "icone": "🔧", "type": "Action",
                        "origine": "Outils (test de {} {})".format(d["carac"], R.fmt_bonus(d["bonus"])),
                        "description": "Test de {} {} (maîtrise comprise).\nUtilisations : {}.{}".format(
                            d["carac"], R.fmt_bonus(d["bonus"]), uses or "—",
                            "\nFabrication (hors combat) : " + ", ".join(craft) if craft else ""),
                        "outil": name})
        return out
