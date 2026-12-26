"""
Passifs permanents de classe et de sous-classe (v53) — logique pure mélangée à Engine.

Table PASSIVES : (classe, fragment de sous-classe ("" = la classe), édition (0 = les deux), niveau, libellé,
effet). Effet : résistances, immunités, états immunisés, vitesse (bonus), vitesses de vol / nage / escalade
(mètres ou « marche »), vision dans le noir (m), compétences, outils. Ce qui dépend d'une forme ou d'une capacité
activée (rage, avatar…) reste dans les états de ces tuiles.
"""
from __future__ import annotations

from . import mechanics as M
from .rules import norm

NM = ["contondant (non magique)", "perforant (non magique)", "tranchant (non magique)"]
PASSIVES = [
    ("Barbare", "tempetes - mer", 2014, 6, "Âme des tempêtes (Mer)", {"nage": 9}),
    ("Barbare", "colosse des glaces", 2014, 6, "Sourdine glaciale", {"resistances": ["froid"]}),
    ("Clerc", "forge", 2014, 17, "Saint de la forge et du feu", {"immunites": ["feu"], "lourde": NM}),
    ("Clerc", "tempete", 2014, 17, "Né de la tempête (à l'extérieur)", {"vol": "marche"}),
    ("Moine", "ombre", 2024, 3, "Arts des ombres", {"vision_plus": 18}),
    ("Roublard", "lame d'ombre", 2014, 3, "Enfant des ténèbres", {"vision_plus": 9}),
    ("Clerc", "arcane", 2014, 1, "Initié aux arcanes", {"competences": ["Arcanes"]}),
    ("Clerc", "crepuscule", 2014, 1, "Yeux de la nuit", {"vision": 90}),
    ("Druide", "spores", 2014, 14, "Corps fongique", {"etats": ["aveugle", "assourdi", "effraye", "empoisonne"]}),
    ("Ensorceleur", "magie des ombres", 2014, 1, "Yeux de ténèbres", {"vision": 36}),
    ("Ensorceleur", "sorcellerie des tempetes", 2014, 18, "Âme du vent",
     {"immunites": ["foudre", "tonnerre"], "vol": 18}),
    ("Ensorceleur", "lignee du sang", 2014, 1, "Magie d'hématologie", {"competences": ["Médecine"]}),
    ("Guerrier", "chevalier runique", 2014, 3, "Maîtrises supplémentaires", {"outils": ["Outils de forgeron"]}),
    ("Occultiste", "archifee", 0, 10, "Charmantes défenses / Défenses captivantes", {"etats": ["charme"]}),
    ("Occultiste", "insondable", 2014, 1, "Faveur de la mer", {"nage": 12}),
    ("Paladin", "", 2014, 3, "Santé divine", {"etats": ["malade"]}),
    ("Paladin", "parjure", 2014, 15, "Résistance surnaturelle", {"resistances": NM}),
    ("Artificier", "alchimiste", 0, 3, "Maîtrise d'outils", {"outils": ["Matériel d’alchimiste"]}),
    ("Artificier", "alchimiste", 0, 15, "Maîtrise chimique", {"resistances": ["acide", "poison"], "etats": ["empoisonne"]}),
    ("Artificier", "armurier", 0, 3, "Techniques du métier", {"outils": ["Outils de forgeron"]}),
    ("Artificier", "artilleur", 0, 3, "Maîtrise d'outils", {"outils": ["Outils de menuisier"]}),
    ("Artificier", "forgeur", 0, 3, "Maîtrise d'outils", {"outils": ["Outils de forgeron"]}),
    ("Artificier", "cartomancien", 0, 3, "Jeu d'infusions", {"outils": ["Jeu de cartes"]}),
    ("Rôdeur", "artisan des pieges", 2014, 3, "Fabrication de pièges", {"outils": ["Outils de bricoleur"]}),
    ("Roublard", "assassin", 2014, 3, "Maîtrises supplémentaires", {"outils": ["Accessoires de déguisement", "Matériel d’empoisonneur"]}),
    ("Roublard", "conspirateur", 2014, 3, "Maître des intrigues", {"outils": ["Accessoires de déguisement", "Matériel de contrefaçon"]}),
    ("Roublard", "pistolero", 2014, 3, "Armurier", {"outils": ["Outils de bricoleur"]}),
    ("Roublard", "eclaireur", 2014, 9, "Mobilité supérieure", {"vitesse_bonus": 3.0}),
    ("Moine", "maitre ivre", 2014, 3, "Compétences supplémentaires", {"outils": ["Matériel de brasseur"]}),
    ("Moine", "misericorde", 0, 3, "Instruments de miséricorde", {"outils": ["Matériel d'herboriste"]}),
    ("Druide", "cercle des mers", 2024, 6, "Affinité aquatique", {"nage": "marche"}),
    ("Rôdeur", "", 2024, 6, "Nomade", {"nage": "marche", "escalade": "marche"}),
    ("Roublard", "voleur", 2024, 3, "Monte-en-l'air", {"escalade": "marche"}),
    ("Magicien", "scribes", 2014, 14, "Union avec le verbe", {"avantage_competences": ["Arcanes"]}),
    ("Moine", "dragon ascendant", 2014, 17, "Aspect ascendant", {"sens": {"vision aveugle": 3}}),
    ("Rôdeur", "", 2024, 18, "Sens bestiaux", {"sens": {"vision aveugle": 9}}),
]
COEUR = {"Panthère": {"escalade": "marche"}, "Saumon": {"nage": "marche"}}   # Aspect de faune (Cœur sauvage 2024)
BESTIAL = {"Nage": {"nage": "marche"}, "Escalade": {"escalade": "marche"}}


class ClassPassivesMixin:
    """Mélangé à Engine."""

    def class_passive_entries(self) -> list[tuple[str, dict]]:
        ed = getattr(self, "sheet_edition", 2014)
        out = []
        for cls, frag, edition, lvl, label, fx in PASSIVES:
            e = self.ch.find_class(cls)
            if not e or e["niveau"] < lvl or edition not in (0, ed):
                continue
            if frag and frag not in norm(self.active_subclass(e)):
                continue
            out.append((label, fx))
        barb = self.ch.find_class("Barbare")
        beast = bool(barb) and barb["niveau"] >= 6 and "bete" in norm(self.active_subclass(barb)) and ed != 2024
        for pick in ((self.ch.options_classe or {}).get("ame_bestiale", [])[:1] if beast else []):
            if pick in BESTIAL:                          # Âme bestiale (Voie de la Bête) — choix lu directement
                out.append(("Âme bestiale : " + pick, BESTIAL[pick]))
        if ed == 2024 and barb and barb["niveau"] >= 6 and "coeur sauvage" in norm(self.active_subclass(barb)):
            for pick in (self.ch.options_classe or {}).get("coeur_sauvage_aspect", [])[:1]:
                if pick in COEUR:
                    out.append(("Aspect de faune : " + pick, COEUR[pick]))
        pal = self.ch.find_class("Paladin")
        if ed != 2024 and pal and pal["niveau"] >= 20 and "redemption" in norm(self.active_subclass(pal)) and \
                "paix_rompue" not in self.ch.effets_actifs:
            out.append(("Émissaire de la rédemption (sauf créature que vous avez attaquée)", {"resistances": ["tous les dégâts"]}))
        return out

    def reflects_harm(self) -> bool:
        """Émissaire de la rédemption (Paladin 20) en vigueur : la moitié des dégâts subis revient à leur auteur."""
        return any(label.startswith("Émissaire de la rédemption") for label, _fx in self.class_passive_entries())

    def class_passive_modifiers(self) -> list[tuple[str, dict]]:
        out = []
        heavy = (self.db.armors.get(self.ch.armure.get("nom", "")) or {}).get("categorie") == "lourde"
        for label, fx in self.class_passive_entries():
            m = {k: fx[k] for k in ("resistances", "immunites", "vitesse_bonus") if k in fx}
            if fx.get("avantage_competences"):
                m["competences"] = {sk: [M.ADV] for sk in fx["avantage_competences"]}
            if fx.get("lourde") and heavy:
                m["resistances"] = list(m.get("resistances", [])) + list(fx["lourde"])
            if m:
                out.append((label, m))
        return out

    def class_passive_conditions(self) -> dict[str, str]:
        out = {st: label for label, fx in self.class_passive_entries() for st in fx.get("etats", [])}
        from .effects import EFFECTS
        for k in self.ch.effets_actifs:                  # états actifs qui immunisent (Avatar de sang, Forme d'effroi)
            for st in (EFFECTS.get(k, {}).get("mods") or {}).get("etats", []):
                out.setdefault(st, EFFECTS[k]["nom"])
        return out

    def class_passive_speeds(self) -> dict[str, object]:
        out: dict[str, object] = {}
        for _label, fx in self.class_passive_entries():
            for k in ("vol", "nage", "escalade"):
                if k in fx:
                    out[k] = fx[k]
        return out

    def class_passive_darkvision(self) -> tuple[float, str]:
        best = max(((float(fx["vision"]), label) for label, fx in self.class_passive_entries() if fx.get("vision")),
                   default=(0.0, ""))
        return best

    def class_passive_skills(self) -> set[str]:
        return {s for _l, fx in self.class_passive_entries() for s in fx.get("competences", [])}

    def class_passive_tools(self) -> list[str]:
        return [t for _l, fx in self.class_passive_entries() for t in fx.get("outils", [])]

    def class_passive_senses(self) -> list[str]:
        return ["{} {:g} m ({})".format(k.capitalize(), v, label).replace(".", ",")
                for label, fx in self.class_passive_entries() for k, v in (fx.get("sens") or {}).items()]
