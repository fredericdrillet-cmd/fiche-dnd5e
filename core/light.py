"""
Sources de lumière (v52, règle de survie) — logique pure mélangée à Engine.

Allumer une bougie, une torche ou une lanterne retire l'objet (ou une flasque d'huile pour une lanterne) de
l'inventaire et pose un effet décompté en rounds (1 heure = 600 rounds, 6 heures par flasque). Sans lumière,
`light_status()` rappelle la vision dans le noir.
"""
from __future__ import annotations

from .durations import ROUNDS_PER_MINUTE
from typing import Optional

from .rules import norm

HOUR = 60 * ROUNDS_PER_MINUTE
# clé d'effet, nom, objet consommé, objet requis (lanterne), lumière vive, lumière faible en plus, heures
LIGHT_SOURCES = [
    ("lumiere_bougie", "Bougie", "bougie", "", "1,50 m", "1,50 m", 1),
    ("lumiere_torche", "Torche", "torche", "", "6 m", "6 m", 1),
    ("lumiere_lanterne", "Lanterne à capote", "huile", "lanterne a capote", "9 m", "9 m", 6),
    ("lumiere_sourde", "Lanterne sourde", "huile", "lanterne sourde", "cône de 18 m", "18 m", 6),
]


# v56 (carte tactique) : objet du sac → source allumée en emplacement rapide (nom normalisé, début)
LIGHT_ITEMS = [("torche", "lumiere_torche"), ("bougie", "lumiere_bougie"),
               ("lanterne a capote", "lumiere_lanterne"), ("lanterne sourde", "lumiere_sourde")]


def light_key_for_item(name: str) -> str:
    """Clé de la source qu'allume cet objet (« » : pas une source de lumière)."""
    n = norm(name or "")
    return next((k for word, k in LIGHT_ITEMS if n.startswith(word)), "")


class LightMixin:
    """Mélangé à Engine."""

    def _inventory_item(self, word: str):
        return next((i for i in self.ch.equipement if norm(i.get("nom", "")).startswith(word)
                     and int(i.get("qte", 1) or 0) > 0), None)

    def light_options(self) -> list[dict]:
        out = []
        for key, name, fuel, needs, bright, dim, hours in LIGHT_SOURCES:
            item = self._inventory_item(fuel)
            holder = self._inventory_item(needs) if needs else True
            why = "" if (item and holder) else ("Pas de {} dans l'inventaire.".format(name.lower()) if not needs
                                                 and not item else "Il faut la lanterne." if not holder
                                                 else "Plus d'huile pour la lanterne.")
            out.append({"key": key, "nom": name, "vive": bright, "faible": dim, "heures": hours,
                        "stock": int(item.get("qte", 1)) if item else 0, "possible": not why, "raison": why})
        return out

    def light_source(self, key: str) -> str:
        opt = next((o for o in self.light_options() if o["key"] == key), None)
        if opt is None or not opt["possible"]:
            return opt["raison"] if opt else "Source de lumière inconnue."
        fuel = next(s[2] for s in LIGHT_SOURCES if s[0] == key)
        item = self._inventory_item(fuel)
        item["qte"] = int(item.get("qte", 1)) - 1
        self.ch.effets_actifs = [k for k in self.ch.effets_actifs if k != key]
        self.add_effect(key)
        self.start_effect_timer(key, opt["heures"] * HOUR)
        return "{} allumée : lumière vive {}, faible {} de plus, {} h ({} restante(s)).".format(
            opt["nom"], opt["vive"], opt["faible"], opt["heures"], item["qte"])

    def active_light(self) -> list[str]:
        return [k for k in self.active_effect_keys() if k.startswith("lumiere_")]

    def light_status(self) -> str:
        lights = self.active_light()
        if lights:
            return "Éclairé : " + ", ".join("{} ({})".format(next(s[1] for s in LIGHT_SOURCES if s[0] == k),
                                                            self.effect_rounds_text(k) or "allumée") for k in lights)
        dv = self.darkvision()
        if dv["portee"]:
            return "Aucune lumière : vision dans le noir {:g} m (lumière faible jusqu'à cette distance, pas de " \
                   "couleurs).".format(dv["portee"])
        return "Aucune lumière et pas de vision dans le noir : vous êtes aveuglé dans les ténèbres."

    # ------------------------------------------------------------------ v56 : emplacement rapide, poser au sol
    def toggle_light(self, key: str) -> tuple[bool, str]:
        """Emplacement rapide : allume la source (objet consommé) ou l'éteint si elle brûle déjà (rien n'est rendu)."""
        name = next((s[1] for s in LIGHT_SOURCES if s[0] == key), "")
        if not name:
            return False, "Source de lumière inconnue."
        if key in self.active_light():
            self.remove_effect(key)
            return True, "{} éteinte.".format(name)
        opt = next(o for o in self.light_options() if o["key"] == key)
        if not opt["possible"]:
            return False, opt["raison"]
        return True, self.light_source(key)

    def drop_light(self, key: str) -> Optional[dict]:
        """Poser au sol une source allumée : elle quitte le personnage et garde le temps qui lui reste.
        {key, nom, vive, faible, rounds} ou None si elle n'est pas allumée."""
        if key not in self.active_light():
            return None
        src = next(s for s in LIGHT_SOURCES if s[0] == key)
        rounds = self.ch.effets_rounds.get(key)
        self.remove_effect(key)
        self.ch.effets_rounds.pop(key, None)
        self.ch.effets_rounds_max.pop(key, None)
        return {"key": key, "nom": src[1], "vive": src[4], "faible": src[5], "rounds": rounds}

    def pick_up_light(self, key: str, rounds: Optional[int]) -> str:
        """Ramasser une source posée au sol : elle brûle encore le temps qui lui restait."""
        src = next((s for s in LIGHT_SOURCES if s[0] == key), None)
        if src is None:
            return ""
        self.ch.effets_actifs = [k for k in self.ch.effets_actifs if k != key]
        self.add_effect(key)
        self.start_effect_timer(key, rounds if rounds else src[6] * HOUR)
        return "{} ramassée ({}).".format(src[1], self.effect_rounds_text(key) or "allumée")
