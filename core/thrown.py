"""
Armes lancées (v54) — logique pure mélangée à Engine.

- Une arme de corps à corps dotée de la propriété « lancer » (dague, hachette, javeline…) a deux tuiles : « ⚔ » au
  corps à corps et « 🎯 Lancer » (attaque à distance). Une arme à distance « lancer » (fléchette, filet) est toujours
  lancée.
- L'arme lancée quitte la main : on la retire du sac (`ch.equipement`, la quantité compte l'exemplaire en main) et
  on la note dans `ch.armes_lancees`. S'il reste un exemplaire non tenu ailleurs, il est dégainé et la case reste
  équipée ; sinon la case est marquée `lancee` (tuiles grisées « à ramasser », prise et mains libres recalculées).
- « ✋ Ramasser » (gratuit) rend une arme lancée ; la fin du combat (et les repos) les ramassent toutes.
- Armes qui reviennent (jamais marquées lancées) : arme de pacte, arme magique dont la description dit qu'elle
  revient dans la main (Marteau de lancer nain…), infusion « Arme de retour ».
"""
from __future__ import annotations

import re
from typing import Optional

from .rules import norm

RETURN_RX = re.compile(r"(revient|revenir|retourne|retourner)[^.]{0,40}\bmain\b")
SLOT_KEYS = ("armes_cac", "armes_distance")


class ThrownMixin:
    """Mélangé à Engine."""

    # ------------------------------------------------------------------ propriétés
    def throwable(self, slot: Optional[dict]) -> bool:
        """Arme qu'on peut lancer (propriété « lancer » de l'arme ou de l'objet magique, portée lisible). v54 : une
        arme à distance sans « lancer » (arc, arbalète, fronde) tire des munitions et reste en main."""
        w = self.db.weapons.get((slot or {}).get("nom", "")) or {}
        if w.get("type") == "distance" and not any(norm(p).startswith("lancer") for p in w.get("proprietes", [])):
            return False
        return self.slot_ranges(slot)[0] > 0

    def slot_ranges(self, slot: Optional[dict]) -> tuple[float, float]:
        """Portées de lancer / de tir de la case : celles de l'arme, sinon celles que donne l'objet magique
        (« propriété lancer avec une portée normale de 6 mètres et une portée longue de 18 mètres »)."""
        if self.is_improvised(slot):                     # v54 : objet improvisé lancé
            from .improvised import IMPROVISED_RANGES
            return IMPROVISED_RANGES
        if (slot or {}).get("nom") == "Lame d'ombres":    # v78 : arme créée par le sort
            return 6.0, 18.0
        name = (slot or {}).get("nom", "")
        w = self.db.weapons.get(name) or self.model_weapon(name) or {}
        rng = self.weapon_ranges(w)
        if w.get("type") == "distance" or any(norm(p).startswith("lancer") for p in w.get("proprietes", [])):
            return rng
        entry = self._magic_entry(slot)
        item = self.magic_item(entry.get("nom", "")) or {} if entry else {}
        m = re.search(r"propriete lancer[^.]*?portee normale de ([\d,]+) m[^.]*?portee longue de ([\d,]+) m",
                      norm(item.get("description", "")))
        if m:
            return float(m.group(1).replace(",", ".")), float(m.group(2).replace(",", "."))
        return 0.0, 0.0

    def always_thrown(self, slot: Optional[dict]) -> bool:
        """Arme à distance « lancer » (fléchette, filet) : chaque attaque est un lancer."""
        w = self.db.weapons.get((slot or {}).get("nom", "")) or {}
        return w.get("type") == "distance" and self.throwable(slot)

    def _magic_entry(self, slot: Optional[dict]) -> Optional[dict]:
        uid = (slot or {}).get("objet")
        return next((e for e in self.ch.objets_magiques if uid and e.get("uid") == uid), None) if uid else None

    def returns_to_hand(self, slot: Optional[dict]) -> str:
        """Raison pour laquelle l'arme revient d'elle-même (« » sinon)."""
        if self.pact_entry_for_slot(slot):
            return "arme de pacte"
        entry = self._magic_entry(slot)
        if not entry:
            return ""
        infusion = norm((entry.get("infusion") or {}).get("nom", ""))
        if infusion.startswith("arme de retour"):
            return "infusion Arme de retour"
        item = self.magic_item(entry.get("nom", "")) or {}
        if RETURN_RX.search(norm(item.get("description", ""))):
            return item.get("nom") or entry.get("nom", "")
        return ""

    def is_thrown_away(self, slot: Optional[dict]) -> bool:
        return bool((slot or {}).get("lancee"))

    def _held_slots(self, name: str) -> list[dict]:
        """Cases (non magiques, non lancées) qui tiennent une arme de ce nom."""
        return [s for key in SLOT_KEYS for s in getattr(self.ch, key)
                if s.get("nom") == name and not s.get("objet") and not s.get("lancee")]

    def _bag_item(self, name: str) -> Optional[dict]:
        return next((e for e in self.ch.equipement if e.get("nom") == name), None)

    def thrown_stock(self, slot: Optional[dict]) -> int:
        """Exemplaires disponibles pour lancer (en main compris) : 1 pour une arme magique."""
        if not slot or not slot.get("nom") or slot.get("lancee"):
            return 0
        if slot.get("objet"):
            return 1
        item = self._bag_item(slot["nom"])
        return max(1, int(item.get("qte", 1) or 0)) if item is not None else 1

    # ------------------------------------------------------------------ lancer / ramasser
    def throw_weapon(self, slot: Optional[dict]) -> str:
        """L'arme vient d'être lancée : elle quitte la main (sauf arme qui revient). Renvoie le message."""
        if not slot or not slot.get("nom") or not self.throwable(slot) or self.is_improvised(slot):
            return ""                                     # objet improvisé : pris dans le décor, rien à ramasser
        if slot["nom"] == "Lame d'ombres":
            return self.throw_shadow()
        label = slot.get("affichage") or slot["nom"]
        back = self.returns_to_hand(slot)
        if back:
            return "{} revient dans votre main ({}).".format(label, back)
        self.ch.armes_lancees = list(getattr(self.ch, "armes_lancees", None) or [])
        if slot.get("objet"):                             # arme magique : un seul exemplaire
            self.ch.armes_lancees.append({"nom": slot["nom"], "objet": slot["objet"], "affichage": label})
            slot["lancee"] = True
            return "🎯 {} lancée — à ramasser.".format(label)
        held = len(self._held_slots(slot["nom"]))
        item = self._bag_item(slot["nom"])
        left = int(item.get("qte", 1) or 0) - 1 if item is not None else 0
        if item is not None:
            item["qte"] = max(0, left)
        self.ch.armes_lancees.append({"nom": slot["nom"], "affichage": label})
        if left >= held:                                  # un autre exemplaire est dégainé
            return "🎯 {} lancée — vous en dégainez une autre ({} restante{}).".format(
                label, left, "s" * (left > 1))
        slot["lancee"] = True
        return "🎯 {} lancée — à ramasser.".format(label)

    def thrown_groups(self) -> list[dict]:
        """Armes au sol, regroupées : [{nom, affichage, n, objet}]."""
        out: dict[tuple, dict] = {}
        for e in getattr(self.ch, "armes_lancees", None) or []:
            k = (e.get("nom", ""), e.get("objet", ""))
            g = out.setdefault(k, {"nom": k[0], "objet": k[1], "affichage": e.get("affichage") or k[0], "n": 0})
            g["n"] += 1
        return list(out.values())

    def pick_up_thrown(self, name: str, objet: str = "") -> str:
        """Ramasse un exemplaire : il revient dans le sac (et dans la main restée vide)."""
        lst = list(getattr(self.ch, "armes_lancees", None) or [])
        i = next((k for k, e in enumerate(lst) if e.get("nom") == name and (e.get("objet") or "") == (objet or "")),
                 None)
        if i is None:
            return ""
        entry = lst.pop(i)
        self.ch.armes_lancees = lst
        self._restore_thrown(entry, 1)
        return "✋ {} ramassée.".format(entry.get("affichage") or name)

    def _restore_thrown(self, entry: dict, n: int) -> None:
        name, uid = entry.get("nom", ""), entry.get("objet") or ""
        if not uid:
            item = self._bag_item(name)
            if item is not None:
                item["qte"] = int(item.get("qte", 0) or 0) + n
            else:
                self.ch.equipement.append({"nom": name, "qte": n})
        for key in SLOT_KEYS:                            # la main restée vide la reprend
            for s in getattr(self.ch, key):
                if n and s.get("lancee") and s.get("nom") == name and (s.get("objet") or "") == uid:
                    s.pop("lancee", None)
                    n -= 1

    def recover_thrown(self) -> list[str]:
        """Fin du combat / repos : toutes les armes lancées sont ramassées. Lignes du bilan."""
        lines = []
        for g in self.thrown_groups():
            self._restore_thrown({"nom": g["nom"], "objet": g["objet"]}, g["n"])
            lines.append("{} ×{} ramassée{}".format(g["affichage"], g["n"], "s" * (g["n"] > 1)))
        self.ch.armes_lancees = []
        for key in SLOT_KEYS:                            # sécurité : plus aucune case « lancée »
            for s in getattr(self.ch, key):
                s.pop("lancee", None)
        return lines

    # ------------------------------------------------------------------ tuile « 🎯 Lancer »
    def _throw_tile(self, out: list, slot: dict, st: dict, tid: str, ref: dict, stock_txt: str, unprof: bool,
                    ok: bool, why: str, kind: str, count_txt: str, hand: str) -> None:
        from .rules import fmt_bonus
        normal, long_ = self.slot_ranges(slot)
        spec = self.weapon_damage_spec(slot, offhand=bool(ref.get("main_secondaire")))
        if spec is not None:
            self.apply_thrown(spec, slot)
        dmg = spec.formula if spec is not None else st["degats"]
        out.append({"id": tid, "nom": ("⚠ " if unprof else "") + "Lancer — " + st.get("affichage", st["nom"]) + stock_txt
                                     + hand,
                    "icone": "🎯", "type": kind,
                    "origine": "arme lancée ({:g} / {:g} m){}".format(normal, long_, count_txt),
                    "description": "Attaque à distance : jet de toucher {} ; si l'attaque touche : {} {}.\nL'arme quitte "
                                   "votre main (sauf arme qui revient) : l'exemplaire suivant du sac est dégainé, sinon "
                                   "elle reste au sol jusqu'à ce que vous la ramassiez (tuile « ✋ Ramasser », ou à la "
                                   "fin du combat).".format(fmt_bonus(st["attaque"]), dmg, st["type_degats"]),
                    "disponible": ok, "raison": why, "cout": "", "ref": dict(ref, lancer=True)})

    def _mark_thrown_res(self, res: dict, slot: dict) -> None:
        """Résultat de tuile d'une attaque lancée : dégâts ajustés (style, rage), note, slot pour la distance."""
        res["lancer"], res["slot"] = True, slot
        if res.get("degats") is not None:
            self.apply_thrown(res["degats"], slot)
        spec = res.get("attaque")
        if spec is not None:
            spec.note = (spec.note + " — " if spec.note else "") + "Arme lancée."
            if "Attaque téméraire" in spec.avantage:      # v55 : un lancer est une attaque à distance
                from . import dice as D
                spec.avantage = [x for x in spec.avantage if x != "Attaque téméraire"]
                spec.mode = D.mode_of(spec.avantage, spec.desavantage, spec.echec)
