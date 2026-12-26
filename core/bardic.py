"""
Inspiration bardique reçue (v54) — logique pure mélangée à Engine.

N'importe quelle fiche peut recevoir le dé d'inspiration d'un barde (bouton à côté du point d'inspiration, onglet
« En partie ») : on choisit la taille du dé (d6 à d12) et, si besoin, le collège du barde dont la variante change
l'usage. La fiche ne garde qu'un dé à la fois (une nouvelle inspiration remplace l'ancienne) ; il apparaît dans la
barre d'états (effet « inspiration_bardique ») avec sa durée — 10 minutes (2014) ou 1 heure (2024) — et disparaît à
la fin du compte à rebours ou quand on l'utilise. Le nom du barde n'est pas gardé (décision de l'auteur).

Utilisation (fenêtre du d20 : test, attaque, sauvegarde) : le dé est lancé APRÈS avoir vu le d20 et ajouté au total.
2014 : avant que le MJ annonce le résultat ; 2024 : quand le jet échoue (rappel affiché).

Variantes de collège reçues (Manuel des joueurs, Chaudron de Tasha, PHB 2024) :
  - Vaillance (Inspiration martiale) : le dé peut aussi s'ajouter aux dégâts d'une attaque qui touche, ou à la CA
    contre une attaque (réaction) ;
  - Éloquence (Inspiration infaillible, barde niv. 6) : si le jet échoue malgré le dé, on garde l'inspiration ;
  - Création (Note de potentiel) : test de caractéristique — le dé est lancé deux fois, on garde le meilleur ;
    attaque — la note explose : la cible et les créatures choisies à 1,50 m font un JS de Constitution (DD des sorts
    du barde) ou subissent le résultat en dégâts de tonnerre ; sauvegarde — PV temporaires = dé + modificateur de
    Charisme du barde.
"""
from __future__ import annotations

import random
from typing import Optional

EFFECT_KEY = "inspiration_bardique"
DICE = (6, 8, 10, 12)
COLLEGES = {"": "Barde (sans variante)", "vaillance": "Collège de la Vaillance",
            "eloquence": "Collège de l'Éloquence", "creation": "Collège de la Création",
            "commandants": "Collège des Commandants"}
COLLEGE_HELP = {
    "": "Le dé s'ajoute à un test, un jet d'attaque ou un jet de sauvegarde.",
    "vaillance": "Aussi : aux dégâts d'une attaque qui touche, ou à la CA contre une attaque (réaction).",
    "eloquence": "Si le jet échoue malgré le dé, l'inspiration n'est pas perdue.",
    "creation": "Note de potentiel : test — deux dés, le meilleur ; attaque — explosion de tonnerre ; "
                "sauvegarde — PV temporaires (dé + Charisme du barde).",
    "commandants": "Tant que vous gardez le dé : avantage aux JS contre charmé et effrayé.",
}
D20_KINDS = ("test", "competence", "sauvegarde", "attaque", "sort")
ROUNDS = {2014: 100, 2024: 600}                     # 10 minutes / 1 heure


class BardicInspirationMixin:
    """Mélangé à Engine."""

    # ------------------------------------------------------------------ état
    def bardic_held(self) -> Optional[dict]:
        """Inspiration bardique reçue et toujours valable : {"de": 8, "college": "", "cha": 0} ou None."""
        data = getattr(self.ch, "inspiration_bardique", None) or {}
        if not data.get("de"):
            return None
        if EFFECT_KEY not in self.ch.effets_actifs:          # effet retiré (fin de durée, bouton de la barre)
            self.ch.inspiration_bardique = {}
            return None
        return data

    def bardic_label(self) -> str:
        held = self.bardic_held()
        if not held:
            return ""
        college = held.get("college", "")
        return "d{}{}".format(held["de"], " · " + COLLEGES[college].replace("Collège de l'", "").replace(
            "Collège de la ", "").replace("Collège des ", "") if college in COLLEGES and college else "")

    def bardic_rounds(self) -> int:
        return ROUNDS[2024 if self.sheet_edition == 2024 else 2014]

    # ------------------------------------------------------------------ recevoir / perdre
    def receive_bardic(self, die: int, college: str = "", cha: int = 0) -> str:
        if die not in DICE:
            return "Dé d'inspiration inconnu : d{}.".format(die)
        college = college if college in COLLEGES else ""
        replaced = self.bardic_held() is not None
        self.ch.inspiration_bardique = {"de": int(die), "college": college, "cha": int(cha or 0)}
        if EFFECT_KEY not in self.ch.effets_actifs:
            self.ch.effets_actifs.append(EFFECT_KEY)
        self.start_effect_timer(EFFECT_KEY, self.bardic_rounds())
        return "Inspiration bardique reçue : d{}{}{} — {}.".format(
            die, " ({})".format(COLLEGES[college]) if college else "",
            " (remplace la précédente)" if replaced else "",
            "1 heure" if self.sheet_edition == 2024 else "10 minutes")

    def drop_bardic(self) -> None:
        self.ch.inspiration_bardique = {}
        self.ch.effets_actifs = [k for k in self.ch.effets_actifs if k != EFFECT_KEY]
        self.ch.effets_rounds.pop(EFFECT_KEY, None)
        self.ch.effets_rounds_max.pop(EFFECT_KEY, None)

    def on_bardic_effect_removed(self) -> None:
        """Appelé par remove_effect : retirer l'icône de la barre d'états fait perdre le dé."""
        self.ch.inspiration_bardique = {}

    # ------------------------------------------------------------------ utiliser
    def bardic_available_for(self, kind: str) -> bool:
        held = self.bardic_held()
        if not held:
            return False
        if kind in D20_KINDS:
            return True
        return kind == "degats" and held.get("college") == "vaillance"

    def use_bardic(self, kind: str, rng: Optional[random.Random] = None) -> dict:
        """Lance le dé d'inspiration pour un jet de type `kind` et consomme l'inspiration.
        Renvoie {"bonus": valeur à ajouter au total, "rolls": [dés], "text": libellé, "note": rappel/effet,
        "eloquence": True si l'inspiration peut être gardée en cas d'échec}."""
        held = self.bardic_held()
        if not held or not self.bardic_available_for(kind):
            return {"bonus": 0, "rolls": [], "text": "", "note": "", "eloquence": False}
        rng = rng or random.Random()
        die, college = held["de"], held.get("college", "")
        rolls = [rng.randint(1, die)]
        note = ""
        if college == "creation" and kind in ("test", "competence"):
            rolls.append(rng.randint(1, die))
            note = "Note de potentiel : deux dés ({}), le meilleur est gardé.".format(" et ".join(map(str, rolls)))
        value = max(rolls)
        bonus = value
        if college == "creation" and kind in ("attaque", "sort"):
            note = ("Note de potentiel : la note explose — la cible et chaque créature choisie à 1,50 m d'elle font "
                    "un JS de Constitution (DD des sorts du barde) ou subissent {} dégâts de tonnerre.".format(value))
        elif college == "creation" and kind == "sauvegarde":
            temp = value + int(held.get("cha", 0) or 0)
            self.apply_temp_hp(temp)
            note = "Note de potentiel : {} PV temporaires (dé {} + Charisme du barde).".format(temp, value)
        elif kind == "degats":
            note = "Inspiration martiale (Vaillance) : dé ajouté aux dégâts de l'attaque qui touche."
        if self.sheet_edition == 2024 and kind in D20_KINDS and not note:
            note = "Règle 2024 : à utiliser quand le jet de d20 échoue."
        self._bardic_last = dict(held)
        self.drop_bardic()
        return {"bonus": bonus, "rolls": rolls, "note": note,
                "text": "Inspiration bardique +{} (d{}{})".format(bonus, die, "×2" if len(rolls) > 1 else ""),
                "eloquence": college == "eloquence" and kind in D20_KINDS}

    def keep_bardic_after_fail(self) -> str:
        """Éloquence : le jet a échoué malgré le dé — l'inspiration revient (avec le temps qui restait)."""
        last = getattr(self, "_bardic_last", None)
        if not last or last.get("college") != "eloquence":
            return ""
        self._bardic_last = None
        self.ch.inspiration_bardique = dict(last)
        if EFFECT_KEY not in self.ch.effets_actifs:
            self.ch.effets_actifs.append(EFFECT_KEY)
        self.start_effect_timer(EFFECT_KEY, self.bardic_rounds())
        return "Inspiration infaillible (Éloquence) : le jet a échoué, vous gardez votre dé d'inspiration."

    def use_bardic_ac(self, rng: Optional[random.Random] = None) -> str:
        """Vaillance : réaction contre une attaque — le dé s'ajoute à la CA contre cette attaque."""
        held = self.bardic_held()
        if not held or held.get("college") != "vaillance":
            return ""
        value = (rng or random.Random()).randint(1, held["de"])
        self.drop_bardic()
        ac = self.armor_class()[0]
        return "Inspiration martiale (Vaillance) : +{} à la CA contre cette attaque (CA {} → {}).".format(
            value, ac, ac + value)
