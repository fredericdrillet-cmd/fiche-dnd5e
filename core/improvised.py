"""
Armes improvisées (v54) — logique pure mélangée à Engine.

- Règle générale : 1d4 (contondant, perforant ou tranchant selon l'objet, choisi aux dégâts ; contondant par
  défaut), Force, sans bonus de maîtrise sauf maîtrise des armes improvisées ; lancée : portée 6 / 18 m.
- Deux tuiles toujours présentes (hors forme animale) : « 🪑 Arme improvisée » et « 🎯 Lancer un objet improvisé ».
  L'objet vient du décor : rien n'est pris dans le sac ni à ramasser. Comptent comme une attaque de l'action Attaquer.
- Bagarreur de tavernes : maîtrise des armes improvisées (2014 et 2024). 2014 : frappe à mains nues d4, et après
  un coup réussi pendant votre tour (mains nues ou arme improvisée), tentative de lutte en action bonus.
- Un objet qui ressemble à une arme compte comme cette arme : il suffit d'équiper l'arme (non géré ici).
"""
from __future__ import annotations

from typing import Optional

from .rules import norm

IMPROVISED = "Arme improvisée"
THROWN_OBJECT = "Objet improvisé"                     # nom de l'arme lancée (dessin distinct : chaise lancée)
IMPROVISED_DATA = {"categorie": "improvisee", "type": "cac", "degats": "1d4", "type_degats": "contondant",
                   "proprietes": [], "polyvalent": "", "portee": "", "botte": "", "botte_desc": "", "poids": "—",
                   "prix": "—", "origine": "Officiel"}
IMPROVISED_TYPES = ["contondant", "perforant", "tranchant"]
IMPROVISED_RANGES = (6.0, 18.0)


class ImprovisedMixin:
    """Mélangé à Engine."""

    def improvised_weapon(self, name: str) -> Optional[dict]:
        if name in (IMPROVISED, THROWN_OBJECT):
            return dict(IMPROVISED_DATA, nom=name)
        return None

    @staticmethod
    def is_improvised(slot: Optional[dict]) -> bool:
        return (slot or {}).get("nom") in (IMPROVISED, THROWN_OBJECT)

    def improvised_slot(self, thrown: bool = False) -> dict:
        return {"nom": THROWN_OBJECT if thrown else IMPROVISED, "bonus": 0, "maitrise": None}

    def improvised_proficient(self) -> bool:
        """Maîtrise des armes improvisées : Bagarreur de tavernes (2014 / 2024)."""
        return any(norm(f).startswith("bagarreur de tavernes") for f in self.chosen_feats()) or \
            any(norm(p).startswith("armes improvisees") for p in self.weapon_proficiencies())

    def tavern_grapple_available(self) -> bool:
        """Bagarreur de tavernes 2014 : après un coup réussi à mains nues ou avec une arme improvisée pendant votre
        tour, lutte possible en action bonus (si elle est encore libre)."""
        return any(norm(f) == "bagarreur de tavernes" for f in self.chosen_feats()) and \
            not self.ch.tour_bonus and not self.incapacitated()

    def tavern_grapple(self) -> dict:
        """Dépense l'action bonus : test de Force (Athlétisme) contre Athlétisme ou Acrobaties de la cible."""
        if not self.tavern_grapple_available():
            return {"ok": False, "message": "Lutte en action bonus indisponible."}
        self.spend_economy("Action bonus")
        return {"ok": True, "tests": ["Athlétisme"], "dd": 0, "commune": "saisir",
                "message": "Bagarreur de tavernes — lutte (action bonus) : test de Force (Athlétisme) contre "
                           "Athlétisme ou Acrobaties de la cible."}
