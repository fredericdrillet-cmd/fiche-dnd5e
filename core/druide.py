"""v85 — audit des neuf cercles druidiques jusqu'au niveau 20 (règles 2014) : ce qui n'avait qu'un texte.

- Lune : Forme sauvage élémentaire ; Mutation : Forme monstrueuse (profils de data/bestiaire_mj.json, `monster_form`),
  Génération alchimique (résistances) ;
- Rêves : Baume de la Cour d'été à plusieurs dés, un PV temporaire par dé (`balm_temp`) ;
- Berger : Invocation loyale (quatre bêtes FP 2 ou moins, sans concentration) ;
- Astres : Présage cosmique, bonne fortune ou mauvais sort selon le dé du repos long ;
- Spores : l'Entité symbiotique cesse à la Forme sauvage suivante (Chair adaptable aussi) ;
- Fournaises : Lien amélioré (+1d8 à un sort de feu ou de soins tant que l'esprit est là), Renaissance flamboyante liée
  à l'esprit ;
- Sangsue : Lien de fluide vital selon l'emplacement, Forme parasitaire, Sanguisuga suprême.
Ce qui touche une autre créature (aura du totem, halo, flammes…) est appliqué par le site."""
from __future__ import annotations

import json
import random
import re
from functools import lru_cache
from pathlib import Path
from typing import Optional

from . import rules as R
from .class_actions import ClassActionsMixin
from .rules import norm

ELEMENTALS = ("Élémentaire de l'air", "Élémentaire de l'eau", "Élémentaire de la terre", "Élémentaire du feu")
FORM_TILES = {"cap:forme_elementaire": "lune", "cap:forme_monstrueuse": "mutation"}
FIRE_SPIRIT = "esprit_feu_sauvage"
OMENS = {"cap:presage_cosmique_fortune": "pair", "cap:presage_cosmique_sort": "impair"}
BLOOD_BOND = ("cap:lien_fluide_vital", "cap:lien_fluide_vital_soin")
SHAPES_END = ("entite_symbiotique", "chair_adaptable")


def _profile(m: dict) -> dict:
    """Monstre du bestiaire du MJ, au format des bêtes (`Database.beasts`) : la transformation est la même."""
    acts = []
    for a in m.get("actions") or []:
        if a.get("toucher") is None or not a.get("degats"):
            if norm(a["nom"]).startswith("attaques multiples"):
                acts.append("Attaques multiples. " + (a.get("texte") or ""))
            continue
        spot = re.search(r"port[ée]e (\d+(?:,\d+)?(?:/\d+)? m)", a.get("portee") or "") if "allonge" not in (a.get("portee") or "") else \
            re.search(r"allonge (\d+(?:,\d+)? m)", a["portee"])
        acts.append("{}. {:+d}, {}, {} {}".format(a["nom"], int(a["toucher"]), spot.group(1) if spot else "1,5 m", a["degats"],
                                                 a.get("type") or "").strip())
    speed = m.get("vitesse") or ""
    kinds = lambda key: [x.strip() for x in re.split(r"[;,]| et ", re.sub(r"d'attaques non magiques.*", "", m.get(key) or "")) if x.strip()]
    plain = lambda key, rows: [x + " (non magique)" if norm(x).startswith(("contond", "perfor", "tranch")) and
                               "non magiques" in (m.get(key) or "") else x for x in rows]
    return {"nom": m["nom"], "type": "{} de taille {}".format(m.get("type") or "", m.get("taille") or "M"), "taille": m.get("taille") or "M",
            "ca": str(m.get("ca") or 10), "pv": "{} ({})".format(m.get("pv_moy") or 1, m.get("pv") or ""), "vitesse": speed,
            "vol": bool(re.search(r"\bvol\b", speed)), "nage": bool(re.search(r"\bnage\b", speed)), "fp": R.parse_cr(str(m.get("fp") or 0)),
            "fp_txt": str(m.get("fp") or 0), "px": int(m.get("xp") or 0),
            "carac": {k: [v, "{:+d}".format((int(v) - 10) // 2)] for k, v in zip(("FOR", "DEX", "CON", "INT", "SAG", "CHA"), m["stats"])},
            "competences": m.get("competences") or "", "sens": m.get("sens") or "", "langues": m.get("langues") or "",
            "traits": ["{}. {}".format(*t) for t in m.get("traits") or []], "actions": acts, "nuee": False,
            "resistances": plain("resistances", kinds("resistances")), "immunites": plain("immunites", kinds("immunites")),
            "immunites_etats": m.get("immunites_etats") or "", "monstre": norm(m.get("type") or "").split(" ")[0]}


@lru_cache(maxsize=1)
def _forms() -> dict:
    """Élémentaires, aberrations et créatures monstrueuses de FP 6 ou moins : {nom: profil}."""
    path = Path(__file__).resolve().parent.parent / "data" / "bestiaire_mj.json"
    try:
        rows = json.loads(path.read_text(encoding="utf-8"))["bestiaire_mj"]["monstres"]
    except (OSError, ValueError, KeyError):
        return {}
    out = {}
    for m in rows:
        kind = norm(m.get("type") or "")
        if m["nom"] in ELEMENTALS or kind.startswith(("aberration", "monstruosite")) and R.parse_cr(str(m.get("fp") or 0)) <= 6:
            out[m["nom"]] = _profile(m)
    return out


def monster_form(name: str) -> Optional[dict]:
    return _forms().get(name)


class DruideMixin:
    """Mélangé à Engine, en premier."""

    AT_ZERO = ClassActionsMixin.AT_ZERO + ("cap:invocation_loyale",)

    def circle(self, frag: str, lvl: int = 1) -> int:
        """Niveau de druide si le cercle porte `frag` et que l'aptitude de niveau `lvl` est acquise, sinon 0."""
        n = self._sub_level("Druide", frag)
        return n if n >= lvl else 0

    # ------------------------------------------------------------------ formes
    def form_creature(self, name: str) -> Optional[dict]:
        return super().form_creature(name) or (monster_form(name) if name else None)

    def special_forms(self, tile: str) -> list[dict]:
        """Formes ouvertes par la tuile : les quatre élémentaires, ou les monstres de FP ≤ niveau / 3."""
        if tile == "cap:forme_elementaire":
            return [f for f in (monster_form(n) for n in ELEMENTALS) if f]
        top = self.circle("mutation", 14) // 3
        return sorted((f for f in _forms().values() if f["monstre"] != "elementaire" and f["fp"] <= top), key=lambda f: (-f["fp"], norm(f["nom"])))

    def _shape_ends(self) -> None:
        for k in SHAPES_END:                             # Symbiote et Chair adaptable : jusqu'à la Forme sauvage suivante
            if k in self.ch.effets_actifs:
                self.remove_effect(k)

    def _take_special(self, name: str) -> str:
        ch = self.ch
        ch.etat_classe.pop("metamorphose_par", None)
        ch.forme_active, ch.forme_type, ch.forme_pv = name, "sauvage", self.beast_hp_max(name)
        self.add_effect("forme_sauvage")
        self._shape_ends()
        f = self.form_creature(name)
        return "Vous devenez : {} (CA {}, {} PV, vitesse {}).".format(name, self.beast_ac(f), ch.forme_pv, f["vitesse"])

    def condition_immunities(self) -> dict[str, str]:
        out = super().condition_immunities()
        form = self.wild_form() or {}
        for word in re.split(r"[,;]", form.get("immunites_etats") or ""):
            key = {"a terre": "a_terre", "paralyse": "paralyse", "petrifie": "petrifie"}.get(norm(word).strip(), norm(word).strip().replace(" ", "_"))
            if key:
                out.setdefault(key, form["nom"])
        return out

    def niche_modifiers(self) -> list[tuple[str, dict]]:
        out = super().niche_modifiers()
        form = self.wild_form() or {}
        if form.get("monstre") and (form["resistances"] or form["immunites"]):
            out.append((form["nom"], {"resistances": form["resistances"], "immunites": form["immunites"]}))
        if self.circle("mutation", 10):
            out.append(("Génération alchimique", {"resistances": ["acide", "poison"],
                                                 "notes": ["Avantage aux JS contre l'état empoisonné"]}))
        return out

    # ------------------------------------------------------------------ esprit du feu sauvage
    def fire_spirit(self) -> Optional[dict]:
        """L'esprit du feu sauvage présent (ménagerie), None s'il n'est pas là ou à 0 PV."""
        return next((m for m in self.ch.menagerie if m.get("id") == FIRE_SPIRIT and m.get("statut", "Actif") == "Actif"
                     and m.get("pv") != 0), None)

    def spell_resolution(self, name: str, slot_level: int = 0, class_name: str = ""):
        out = super().spell_resolution(name, slot_level, class_name)
        if not out or not self.circle("fournaises", 6) or not self.fire_spirit():
            return out
        why, hot = "Lien amélioré : +1d8", lambda s: s is not None and (norm(s.damage_type).startswith("feu") or any(
            norm(k).startswith("feu") for _f, k in s.parts or []))

        def more(s, kind=""):
            if s.parts:
                s.parts = list(s.parts) + [("1d8", kind)]
            s.formula = R.add_dice(s.formula, "1d8") if not s.parts else s.formula + "+1d8"
            s.note = " ; ".join(x for x in (s.note, why) if x)
        if hot(out.get("rayon_degats")):                  # Rayon ardent : un seul jet de dégâts, le premier rayon
            import copy
            first = out.get("rayon_premier") or copy.copy(out["rayon_degats"])
            more(first, "feu")
            out["rayon_premier"] = first
        elif hot(out.get("degats")) and not out.get("tirs"):
            more(out["degats"], "feu")
        if out.get("soins") is not None:
            more(out["soins"])
        return out

    # ------------------------------------------------------------------ repos, présage
    def subclass_after_rest(self, long: bool) -> None:
        super().subclass_after_rest(long)
        if long and self.circle("astres", 6):
            self.etat["presage"] = random.choice(("pair", "impair"))
        self.etat.pop("loyale", None)

    # ------------------------------------------------------------------ tuiles
    def _class_actions(self) -> list[dict]:
        out = super()._class_actions()
        if not self.class_level("Druide"):
            return out
        for a in out:
            aid = a["id"]
            if aid in FORM_TILES:
                a.update(choix="forme", options_effet=[{"nom": f["nom"], "effet": "forme_sauvage", "description": "FP {} — CA {}, {} PV, {}".format(
                    f["fp_txt"], self.beast_ac(f), self.beast_hp_max(f["nom"]), f["vitesse"])} for f in self.special_forms(aid)])
                if self.ch.forme_active and a.get("disponible"):
                    a.update(disponible=False, raison="Vous êtes déjà transformé : reprenez d'abord votre forme.")
            elif aid in OMENS and self.etat.get("presage") in ("pair", "impair") and self.etat["presage"] != OMENS[aid]:
                a.update(disponible=False, raison="Le dé du repos long a donné {} jusqu'au prochain repos long.".format(
                    "« Bonne fortune »" if self.etat["presage"] == "pair" else "« Mauvais sort »"))
            elif aid == "cap:renaissance_flamboyante" and a.get("disponible") and not self.fire_spirit():
                a.update(disponible=False, raison="Votre esprit du feu sauvage n'est pas là.")
            elif aid == "cap:sanguisuga_emplacement":
                used = [n for n in (3, 2, 1) if self.ch.emplacements_utilises[n - 1] > 0]
                if used:
                    a["rend_emplacement"] = used[0]
                elif a.get("disponible"):
                    a.update(disponible=False, raison="Aucun emplacement de niveau 3 ou moins à récupérer.")
        return out

    def _variable_apply(self, a: dict) -> dict:
        got = super()._variable_apply(a)
        if a.get("id") in BLOOD_BOND and a.get("cout"):   # une utilisation, quel que soit l'emplacement
            got["cout"] = dict(a["cout"])
        return got

    def use_class_action(self, action_id: str, slot_level: int = 0, choice: str = "") -> dict:
        no = lambda text: {"ok": False, "message": text, "attaque": None, "degats": None, "soin": False}
        if action_id in FORM_TILES and choice not in [f["nom"] for f in self.special_forms(action_id)]:
            return no("Choisissez d'abord la forme.")
        n = int(getattr(self, "variable_n", None) or 1)
        if action_id in BLOOD_BOND:
            n = max(1, min(5, n))
            now = self.ch.pv_actuels if self.ch.pv_actuels >= 0 else self.hp_max()
            if now <= 3 * n:
                return no("Il vous faut plus de {} PV pour ce sacrifice.".format(3 * n))
        res = super().use_class_action(action_id, slot_level, "" if action_id in FORM_TILES else choice)
        if not res.get("ok"):
            return res
        if action_id in FORM_TILES:
            res["message"] += " " + self._take_special(choice)
        elif action_id in BLOOD_BOND:
            self.ch.pv_actuels = (self.ch.pv_actuels if self.ch.pv_actuels >= 0 else self.hp_max()) - 3 * n
            res["message"] += " Vous perdez {} PV (sacrifice, non réductible).".format(3 * n)
        elif action_id == "cap:baume_cour" and res.get("degats") is not None:
            res["pv_temp_cible"] = self.balm_temp()
            res["degats"].note = "La cible gagne aussi {} PV temporaire{}.".format(res["pv_temp_cible"], "s" * (res["pv_temp_cible"] > 1))
        elif action_id == "cap:renaissance_flamboyante":
            ghost = self.fire_spirit()
            if ghost:
                self.menagerie_remove(ghost["uid"])
                res["message"] += " Votre esprit du feu sauvage s'éteint."
        elif action_id == "cap:invocation_loyale":
            self.etat["loyale"] = 1
        return res

    def pace(self) -> float:
        """Vitesse du tour. Sous forme animale, la meilleure de la bête : vol de l'aigle ou de l'élémentaire de l'air, nage du requin."""
        self._best_pace = self.wild_form() is not None
        try:
            return self.speed()
        finally:
            self._best_pace = False

    def balm_temp(self) -> int:
        """Baume de la Cour d'été : un PV temporaire par dé dépensé."""
        lvl = self.circle("reves", 2)
        return max(1, min(max(1, lvl // 2), int(getattr(self, "variable_n", None) or 1))) if lvl else 0

    # ------------------------------------------------------------------ Invocation loyale
    def summon_options(self, spell_name: str, level: int = 0) -> list[dict]:
        if not self.etat.get("loyale") or norm(spell_name) != "invocation d'animaux":
            return super().summon_options(spell_name, level)
        return [dict(o, nombre=4) for o in super().summon_options(spell_name, 9) if R.parse_cr(str(o.get("fp") or 0)) <= 2]

    def summon_cast(self, spell_name: str, level: int, entity_id: str, count: int = 1, brief: bool = False) -> list[dict]:
        loyal = self.etat.get("loyale") and norm(spell_name) == "invocation d'animaux"
        keep = self.ch.concentration
        out = super().summon_cast(spell_name, 9 if loyal else level, entity_id, min(4, count) if loyal else count, brief)
        if loyal:                                         # une heure, sans concentration
            self.etat.pop("loyale", None)
            for m in out:
                m["concentration"] = False
            self.ch.concentration = keep
        return out

    # ------------------------------------------------------------------ Forme parasitaire
    def on_hit_options(self, slot, *args, **kw) -> list[dict]:
        out = super().on_hit_options(slot, *args, **kw)
        lvl = self.circle("sangsue", 6)
        if lvl and slot is None and self.ch.forme_active and self.ch.forme_type == "sauvage" and not self.per_turn_used("parasitaire"):
            out.append({"key": "parasitaire", "label": "Forme parasitaire (nécrotique) — PV temporaires égaux à ces dégâts ; pas sur un "
                        "mort-vivant ni une créature artificielle", "dice": "1d8" if lvl >= 14 else "1d6", "cout": "une fois par tour",
                        "action": "", "niveau": 0, "tour": "parasitaire", "temp": True,
                        "coche": not norm(getattr(self, "hit_type", "") or "").startswith(("mort-vivant", "artificiel"))})
        return out
