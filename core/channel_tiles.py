"""v71 — une tuile par option de Conduit divin (domaines du clerc, serments du paladin).

Une tuile unique « Conduit divin (domaine) » demandait l'option dans une liste : ni dés, ni type d'action, ni visée ne
pouvaient lui être attachés, et une réaction ou un bonus au toucher coûtait une action. Chaque option devient une action
`conduit:<option>`, lue ici ; l'ancien identifiant (`conduit_clerc`, `conduit_paladin`) avec un choix reste accepté."""
from __future__ import annotations

import re

from .rules import norm

# option -> type d'action, dés (« {NIV} » : niveau de la classe, « {SAG} » / « {CHA} » : modificateur), type de dégâts,
# état posé sur soi ; `touche` : case de « L'attaque touche-t-elle ? » ; `apres_jet` : bouton de la fenêtre du d20
OPTIONS: dict[str, dict] = {
    "radiance de l'aube": {"type": "Action", "degats": "2d10+{NIV}", "type_degats": "radiants"},
    "preservation de la vie": {"type": "Action"},
    "baume de la paix": {"type": "Action", "degats": "2d6+{SAG}", "soin": True},
    "renverser le cours du combat": {"type": "Action bonus", "degats": "1d6+{CHA}", "soin": True},
    "toucher de la mort": {"type": "Spécial", "degats": "{MORT}", "type_degats": "nécrotiques", "touche": "cac"},
    "lame de sacrifice": {"type": "Spécial", "degats": "2d8+{NIV}", "type_degats": "nécrotiques", "touche": "cac",
                          "perte": "2d6"},
    "fureur destructrice": {"type": "Spécial", "effet": "fureur_destructrice"},
    "linceul d'ombre": {"type": "Action", "effet": "invisible", "rounds": 2},
    "arme sacree": {"type": "Action", "effet": "arme_sacree"},
    "sanctuaire du crepuscule": {"type": "Action", "effet": "sanctuaire_crepuscule"},
    "voeu d'hostilite": {"type": "Action bonus", "effet": "voeu_inimitie"},
    "voeu d'inimitie": {"type": "Action bonus", "effet": "voeu_inimitie"},
    "benediction du dieu de la guerre": {"type": "Réaction", "type_2024": "Action bonus"},   # 2024 : lance un sort (action bonus)
    "reprimander la violence": {"type": "Réaction"},
    "frappe guidee": {"type": "Spécial"},
    "benediction de l'artisan": {"type": "Spécial"},
    "chatiment exaltant": {"type": "Action bonus"},
    "emissaire de paix": {"type": "Action bonus", "effet": "emissaire_paix"},
    "athlete d'exception": {"type": "Action bonus", "effet": "athlete_exception"},
    "volonte du guetteur": {"type": "Action", "effet": "volonte_guetteur", "etat_cible": "aura"},   # vous, et Cha alliés
    "flamme purificatrice": {"type": "Action bonus", "effet": "flamme_purificatrice_feu", "choix": "forme", "options_effet": [
        {"nom": "Feu", "effet": "flamme_purificatrice_feu", "description": "Votre arme inflige des dégâts de feu."},
        {"nom": "Radiants", "effet": "flamme_purificatrice_radiants", "description": "Votre arme inflige des dégâts radiants."}]},
}


def key_of(name: str) -> str:
    return norm(name).replace("’", "'").replace("œ", "oe")


def slug(name: str) -> str:
    return "conduit:" + re.sub(r"[^a-z0-9]+", "-", key_of(name)).strip("-")


def kind_of(description: str) -> str:
    """Type d'action annoncé par le texte de l'option."""
    d = norm(description)
    found = [(m.start(), kind) for rx, kind in ((r"action bonus", "Action bonus"), (r"\b(?:votre|une) reaction", "Réaction"),
                                                (r"\bpar une action\b(?! bonus)|\bune action magie", "Action"))
             for m in [re.search(rx, d)] if m]
    return min(found)[1] if found else "Action"


class ChannelTilesMixin:
    def channel_actions(self, base: dict) -> list[dict]:
        """Les tuiles qui remplacent `base` (conduit_clerc, conduit_paladin) ; [] si la sous-classe n'en donne aucune."""
        out = []
        cls = base["classe"]
        for o in self.channel_options(cls):
            row = OPTIONS.get(key_of(o["nom"]), {})
            dice = row.get("degats", "")
            lvl = self.class_level(cls)
            for mark, value in (("{NIV}", lvl), ("{SAG}", self.mod("Sagesse")), ("{CHA}", self.mod("Charisme")),
                                ("{MORT}", 5 + 2 * lvl)):
                dice = dice.replace(mark, str(value))
            from .class_actions import clean_formula
            entry = next((e for e in self.ch.classes if e["nom"] == cls), {})
            out.append({"id": slug(o["nom"]), "nom": o["nom"], "icone": base.get("icone", "🔆"), "classe": cls,
                        "sous_classe": self.active_subclass(entry) if entry else "", "niveau": base.get("niveau", 2),
                        "type": "Spécial" if row.get("effet") == "voeu_inimitie" and getattr(
                            self, "sheet_edition", 2014) == 2024          # 2024 : pendant l'action Attaquer
                        else self.sheet_edition == 2024 and row.get("type_2024") or row.get("type") or kind_of(o["description"]), "cout": dict(base.get("cout") or {}),
                        "jet": "degats" if dice else "aucun", "degats": clean_formula(dice) if dice else "",
                        "type_degats": row.get("type_degats", ""), "effet": row.get("effet", ""),
                        "conduit": o["nom"], "description": "Conduit divin : " + o["description"],
                        **({"soin": True} if row.get("soin") else {}),
                        **({"etat_rounds": row["rounds"]} if row.get("rounds") else {}),
                        **({"etat_rounds": 600} if row.get("effet") == "athlete_exception" and self.sheet_edition == 2024 else {}),
                        **({"etat_cible": row["etat_cible"], "etat_max": 1 + max(1, self.mod("Charisme"))} if row.get("etat_cible") else {}),
                        **{k: row[k] for k in ("choix", "options_effet") if row.get(k)}})
        return out

    def channel_riders(self, slot, acts: dict) -> list[dict]:
        """Toucher de la mort, Lame de sacrifice : cases au toucher d'une attaque de corps à corps."""
        out = []
        for a in acts.values():
            row = OPTIONS.get(key_of(a.get("conduit") or ""), {})
            if not row.get("touche") or not a.get("disponible") or not self.rider_weapon_fits(row["touche"], slot):
                continue
            cost = "1 Conduit divin" + (" et {} PV".format(row["perte"]) if row.get("perte") else "")
            out.append({"key": a["id"], "label": a["nom"] + " (nécrotiques)", "dice": a.get("formule") or "", "type": "nécrotique",
                        "cout": cost, "action": a["id"], "niveau": 0, **({"perte": row["perte"]} if row.get("perte") else {})})
        return out
