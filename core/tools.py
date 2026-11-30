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
               "Artificier": ["Outils de voleur", "Outils de bricoleur"]}
CLASS_TOOL_CHOICES = {"Artificier": ("artisan", "Outil d'artisan (Artificier)", 1),
                      "Moine": ("artisan_instrument", "Outil d'artisan ou instrument de musique (Moine)", 1),
                      "Barde": ("instrument", "Instruments de musique (Barde : trois au choix)", 3)}
GENERIC_INSTRUMENT = "Instrument de musique"
# v53 : instruments de musique (Manuel des joueurs + quelques classiques) — prix, poids, mains, son
INSTRUMENTS = {
    "Chalemie": ("2 po", "0,5 kg", 2, "Anche nasillarde qui porte loin."),
    "Cor": ("3 po", "1 kg", 1, "Puissant : s'entend à des centaines de mètres ; idéal pour sonner la charge."),
    "Cornemuse": ("30 po", "3 kg", 2, "Bourdon continu, très sonore."),
    "Flûte": ("2 po", "0,5 kg", 2, "Douce et légère, facile à transporter."),
    "Flûte de pan": ("12 po", "1 kg", 2, "Tuyaux de roseau, sonorité champêtre."),
    "Luth": ("35 po", "1 kg", 2, "L'instrument des ménestrels par excellence."),
    "Lyre": ("30 po", "1 kg", 2, "Cordes pincées, sonorité antique."),
    "Petite harpe": ("25 po", "1,5 kg", 2, "Harpe de voyage, aux accords limpides."),
    "Tambour": ("6 po", "1,5 kg", 1, "Rythme martial ; se joue d'une main avec une baguette."),
    "Tympanon": ("25 po", "5 kg", 2, "Cordes frappées, lourd : se pose pour jouer."),
    "Viole": ("30 po", "0,5 kg", 2, "Archet et cordes, voix chaude."),
    "Violon": ("30 po", "0,5 kg", 2, "Archet vif, mélodies entraînantes."),
    "Mandoline": ("20 po", "1 kg", 2, "Cordes doublées, trémolos brillants."),
    "Ocarina": ("1 po", "0,25 kg", 2, "Petite flûte en terre cuite, se glisse dans une poche."),
    "Tambourin": ("2 po", "0,5 kg", 1, "Cymbalettes et peau, se secoue d'une main."),
    "Clochettes": ("3 po", "0,5 kg", 1, "Carillon de main, tintement clair."),
}
INSTRUMENT_USES = [{"label": "Jouer un air connu", "dd": 10}, {"label": "Improviser une chanson", "dd": 15}]


def is_instrument(name: str) -> bool:
    k = _key(name)
    return k == _key(GENERIC_INSTRUMENT) or any(_key(n) == k for n in INSTRUMENTS)


def instrument_data(name: str) -> Optional[dict]:
    hit = next((n for n in INSTRUMENTS if _key(n) == _key(name)), None)
    if not hit:
        return None
    prix, poids, mains, desc = INSTRUMENTS[hit]
    return {"nom": hit, "categorie": "Instrument de musique", "caracteristique": "Charisme", "prix": prix,
            "poids": poids, "mains": mains, "description": desc,
            "utilisation": "jouer un air connu (DD 10), improviser une chanson (DD 15)", "artisanat": None}


def instrument_equipment() -> dict:
    """Entrées du catalogue d'équipement pour les instruments (ajoutées au chargement, données non modifiées)."""
    return {n: {"nom": n, "prix": v[0], "poids": v[1], "categorie": "Équipement", "instrument": True,
                "description": "Instrument de musique ({} main{}). {}".format(v[2], "s" * (v[2] > 1), v[3])}
            for n, v in INSTRUMENTS.items()}


def _key(name: str) -> str:
    return re.sub(r"[’']", "'", norm(name or "")).strip()


class ToolsMixin:
    """Mélangé à Engine."""

    # ------------------------------------------------------------------ catalogue
    def tool_data(self, name: str) -> Optional[dict]:
        inst = instrument_data(name)                     # v53 : instrument précis (Luth, Flûte…)
        if inst:
            return inst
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
        out = []
        inst_opts = {n: "{} — {}".format(v[0], v[3]) for n, v in INSTRUMENTS.items()}
        rule = CLASS_TOOL_CHOICES.get(first)
        if rule:
            kind, label, total = rule
            opts = {} if kind == "instrument" else {
                t["nom"]: "{} — {}".format(t.get("caracteristique", ""), t.get("utilisation", ""))
                for t in self.db.tools if t.get("categorie") == "Outils d'artisan"}
            if kind in ("instrument", "artisan_instrument"):
                opts.update(inst_opts)
            key = "outil:classe"
            chosen = [c for c in (self.ch.options_classe or {}).get(key, []) if c in opts][:total]
            out.append({"key": key, "label": label, "total": total, "options": opts, "chosen": chosen})
        if any(e["nom"] == "Barde" for e in self.ch.classes[1:]):   # multiclassage Barde : un instrument
            key = "outil:multiclasse_barde"
            chosen = [c for c in (self.ch.options_classe or {}).get(key, []) if c in inst_opts][:1]
            out.append({"key": key, "label": "Instrument de musique (multiclassage Barde)", "total": 1,
                        "options": inst_opts, "chosen": chosen})
        return out

    def class_tools(self) -> list[str]:
        """Outils maîtrisés grâce aux classes (départ : liste complète ; multiclassage : rules.MULTICLASS_TOOLS)."""
        from .rules import MULTICLASS_TOOLS
        out = []
        for i, e in enumerate(self.ch.classes):
            out += CLASS_TOOLS.get(e["nom"], []) if i == 0 else [
                t for t in MULTICLASS_TOOLS.get(e["nom"], []) if not is_instrument(t)]   # instrument : au choix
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
            if not t or is_instrument(name):              # instruments : tuile « Jouer d'un instrument »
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

    # ------------------------------------------------------------------ instruments (v53)
    def instrument_proficient(self, name: str) -> bool:
        """Maîtrise de cet instrument (ou d'« un instrument de musique » sans précision)."""
        profs = {_key(x) for x in self.tool_proficiencies()}
        return _key(name) in profs or _key(GENERIC_INSTRUMENT) in profs

    def equipped_instrument(self) -> str:
        name = getattr(self.ch, "instrument", "") or ""
        owned = {_key(e["nom"]) for e in self.ch.equipement if int(e.get("qte", 1) or 0) > 0}
        return name if name and _key(name) in owned else ""

    def instrument_hands_free(self) -> tuple[bool, str]:
        """Mains libres pour jouer : un instrument à deux mains demande les deux (ni arme ni bouclier tenus)."""
        name = self.equipped_instrument()
        data = instrument_data(name) or {"mains": 2}
        ch = self.ch
        main = bool(ch.armes_cac and ch.armes_cac[0].get("nom"))
        off = bool(ch.armure.get("bouclier")) or bool(len(ch.armes_cac) > 1 and ch.armes_cac[1].get("nom"))
        two_handed_weapon = main and self.two_handed_main()
        busy = (int(main) + int(off) + int(two_handed_weapon))
        if busy + int(data["mains"]) > 2:
            held = [x for x, on in (("arme en main principale", main), ("bouclier / arme en main secondaire", off))
                    if on]
            return False, "Mains occupées ({}) : rangez-les pour jouer de cet instrument ({} main{}).".format(
                ", ".join(held), data["mains"], "s" * (data["mains"] > 1))
        return True, ""

    def instrument_check_spec(self, use: str = "", dd: int = 0):
        """Jet de Charisme (Représentation) en jouant de l'instrument équipé : maîtrise de l'instrument -> + bonus de
        maîtrise, ou avantage si vous maîtrisez aussi Représentation (règle 2024 / Xanathar)."""
        name = self.equipped_instrument()
        spec = self.skill_spec("Représentation")
        from . import dice as D
        row = next(r for r in self.skill_rows() if r["nom"] == "Représentation")
        notes = []
        if name and self.instrument_proficient(name):
            if row["maitrise"]:
                spec.avantage = list(spec.avantage) + ["Maîtrise de l'instrument ({}) et de Représentation".format(name)]
                notes.append("avantage : instrument et Représentation maîtrisés")
            else:
                spec.terms.append(D.Term("Maîtrise de l'instrument ({})".format(name), self.prof))
                notes.append("+ maîtrise de l'instrument")
        elif name:
            notes.append("instrument non maîtrisé : pas de bonus d'instrument")
        spec.title = "Jouer — {}{}{}".format(name or "instrument", " — " + use if use else "",
                                             " — DD {}".format(dd) if dd else "")
        if notes:
            spec.note = (spec.note + " — " if spec.note else "") + " ; ".join(notes)
        return spec

    def instrument_tile(self) -> Optional[dict]:
        name = self.equipped_instrument()
        if not name:
            return None
        ok, why = True, ""                                # choix de table : on passe des armes à l'instrument
        spec = self.instrument_check_spec()             # à la volée, comme entre corps à corps et distance
        bonus = sum(t.value for t in spec.terms if not t.dice)
        from . import rules as R
        data = instrument_data(name) or {}
        return {"id": "instrument:jouer", "nom": "Jouer d'un instrument — " + name, "icone": "🎵", "type": "Action",
                "origine": "Instrument (Représentation {}{})".format(R.fmt_bonus(bonus),
                                                                     ", avantage" if spec.avantage else ""),
                "description": "Jet de Charisme (Représentation) avec {} : jouer un air connu (DD 10), improviser "
                               "(DD 15) ou autre test.{}{}".format(
                                   name, " " + data.get("description", "") if data.get("description") else "",
                                   "\nMaîtrisé : " + ("avantage (Représentation maîtrisée aussi)." if spec.avantage
                                                       else "+ bonus de maîtrise.") if self.instrument_proficient(name)
                                   else "\nInstrument non maîtrisé."),
                "disponible": ok, "raison": why}
