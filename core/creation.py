"""
Création de personnage au niveau 1 (v48, inspirée de Baldur's Gate 3) — logique pure.

1. Magie raciale au choix : un trait du type « Vous connaissez un sort mineur de votre choix de la liste du
   magicien » (Haut-elfe…) ouvre un emplacement de choix ; le sort choisi rejoint les sorts raciaux
   (`racial_spells()`), avec la mention [Sort Racial] dans l'onglet Magie et une tuile dans l'onglet Combat, quelle
   que soit la classe (un Guerrier haut-elfe lance son tour de magie racial).
2. Équipement de départ (Manuel des joueurs) :
     - paquetage de classe standard (option « a » des choix d'équipement de chaque classe) + équipement de
       l'historique et son or ;
     - OU boutique : budget = or de départ de la classe (règle « richesse de départ » : moyenne ou jet de dés)
       + or de l'historique ; l'équipement de l'historique reste offert ; le reste du budget devient la bourse.
   Le paquetage de classe équipe aussitôt armure, bouclier et armes (comme BG3).
3. Équipement de départ 2024 (v54) : la classe propose A / B (A / B / C pour le Guerrier) et l'historique A / B,
   chacun « objets + pièces » ou « pièces seules », montants fixes ; deux choix indépendants, puis boutique avec
   l'or obtenu. Les objets « de votre choix » (instrument, jeu, outils d'artisan) se choisissent dans une liste ;
   les précisions entre parenthèses sont gardées dans le nom (« Livre (prières) »).
"""
from __future__ import annotations

import random
import re
from typing import Optional

from .rules import norm
from .data_loader import split_top_level as split_top

# or de départ de la classe (PHB, « Richesse de départ par classe ») : (nombre de d4, multiplicateur)
STARTING_GOLD = {"Barbare": (2, 10), "Barde": (5, 10), "Clerc": (5, 10), "Druide": (2, 10), "Ensorceleur": (3, 10),
                 "Guerrier": (5, 10), "Magicien": (4, 10), "Moine": (5, 1), "Paladin": (5, 10), "Rôdeur": (5, 10),
                 "Roublard": (4, 10), "Occultiste": (4, 10), "Artificier": (5, 10)}

# paquetage standard (option « a » des choix du PHB) : (quantité, nom)
CLASS_KITS = {
    "Barbare": [(1, "Hache à deux mains"), (2, "Hachette"), (1, "Paquetage d’explorateur"), (4, "Javeline")],
    "Barde": [(1, "Rapière"), (1, "Paquetage de diplomate"), (1, "Instrument de musique"), (1, "Armure de cuir"),
              (1, "Dague")],
    "Clerc": [(1, "Masse d’armes"), (1, "Armure d’écailles"), (1, "Arbalète légère"), (20, "Carreaux d'arbalète"),
              (1, "Paquetage d’ecclésiastique"), (1, "Bouclier"), (1, "Symbole sacré")],
    "Druide": [(1, "Bouclier"), (1, "Cimeterre"), (1, "Armure de cuir"), (1, "Paquetage d’explorateur"),
               (1, "Focaliseur druidique")],
    "Ensorceleur": [(1, "Arbalète légère"), (20, "Carreaux d'arbalète"), (1, "Sacoche à composantes"),
                    (1, "Paquetage d’exploration souterraine"), (2, "Dague")],
    "Guerrier": [(1, "Cotte de mailles"), (1, "Épée longue"), (1, "Bouclier"), (1, "Arbalète légère"),
                 (20, "Carreaux d'arbalète"), (1, "Paquetage d’exploration souterraine")],
    "Magicien": [(1, "Bâton de combat"), (1, "Sacoche à composantes"), (1, "Paquetage d’érudit"), (1, "Grimoire")],
    "Moine": [(1, "Épée courte"), (1, "Paquetage d’exploration souterraine"), (10, "Fléchette")],
    "Paladin": [(1, "Épée longue"), (1, "Bouclier"), (5, "Javeline"), (1, "Paquetage d’ecclésiastique"),
                (1, "Cotte de mailles"), (1, "Symbole sacré")],
    "Rôdeur": [(1, "Armure d’écailles"), (2, "Épée courte"), (1, "Paquetage d’exploration souterraine"),
               (1, "Arc long"), (20, "Flèches")],
    "Roublard": [(1, "Rapière"), (1, "Arc court"), (20, "Flèches"), (1, "Paquetage de cambrioleur"),
                 (1, "Armure de cuir"), (2, "Dague"), (1, "Outils de voleur")],
    "Occultiste": [(1, "Arbalète légère"), (20, "Carreaux d'arbalète"), (1, "Sacoche à composantes"),
                   (1, "Paquetage d’érudit"), (1, "Armure de cuir"), (1, "Bâton de combat"), (2, "Dague")],
    "Artificier": [(1, "Masse d’armes"), (1, "Arbalète légère"), (20, "Carreaux d'arbalète"),
                   (1, "Armure de cuir clouté"), (1, "Outils de voleur"), (1, "Paquetage d’exploration souterraine")],
}

# v54 — équipement de départ 2014, ligne par ligne (Manuel des joueurs) : [ligne = [option = [(qté, objet)]]].
# « @guerre », « @guerre_cac », « @courante », « @courante_cac », « @instrument » : objet à choisir dans une liste.
_EXPLO, _SOUT = "Paquetage d’explorateur", "Paquetage d’exploration souterraine"
_XBOW = [(1, "Arbalète légère"), (20, "Carreaux d'arbalète")]
KIT_CHOICES_2014 = {
    "Barbare": [[[(1, "Hache à deux mains")], [(1, "@guerre_cac")]], [[(2, "Hachette")], [(1, "@courante")]],
                [[(1, _EXPLO), (4, "Javeline")]]],
    "Barde": [[[(1, "Rapière")], [(1, "Épée longue")], [(1, "@courante")]],
              [[(1, "Paquetage de diplomate")], [(1, "Paquetage d’artiste")]], [[(1, "Luth")], [(1, "@instrument")]],
              [[(1, "Armure de cuir"), (1, "Dague")]]],
    "Clerc": [[[(1, "Masse d’armes")], [(1, "Marteau de guerre")]],
              [[(1, "Armure d’écailles")], [(1, "Armure de cuir")], [(1, "Cotte de mailles")]],
              [_XBOW, [(1, "@courante")]], [[(1, "Paquetage d’ecclésiastique")], [(1, _EXPLO)]],
              [[(1, "Bouclier"), (1, "Symbole sacré")]]],
    "Druide": [[[(1, "Bouclier")], [(1, "@courante")]], [[(1, "Cimeterre")], [(1, "@courante_cac")]],
               [[(1, "Armure de cuir"), (1, _EXPLO), (1, "Focaliseur druidique")]]],
    "Guerrier": [[[(1, "Cotte de mailles")], [(1, "Armure de cuir"), (1, "Arc long"), (20, "Flèches")]],
                 [[(1, "@guerre"), (1, "Bouclier")], [(1, "@guerre"), (1, "@guerre")]],
                 [_XBOW, [(2, "Hachette")]], [[(1, _SOUT)], [(1, _EXPLO)]]],
    "Moine": [[[(1, "Épée courte")], [(1, "@courante")]], [[(1, _SOUT)], [(1, _EXPLO)]], [[(10, "Fléchette")]]],
    "Paladin": [[[(1, "@guerre"), (1, "Bouclier")], [(1, "@guerre"), (1, "@guerre")]],
                [[(5, "Javeline")], [(1, "@courante_cac")]], [[(1, "Paquetage d’ecclésiastique")], [(1, _EXPLO)]],
                [[(1, "Cotte de mailles"), (1, "Symbole sacré")]]],
    "Rôdeur": [[[(1, "Armure d’écailles")], [(1, "Armure de cuir")]],
               [[(2, "Épée courte")], [(1, "@courante_cac"), (1, "@courante_cac")]], [[(1, _SOUT)], [(1, _EXPLO)]],
               [[(1, "Arc long"), (1, "Carquois"), (20, "Flèches")]]],
    "Roublard": [[[(1, "Rapière")], [(1, "Épée courte")]],
                 [[(1, "Arc court"), (1, "Carquois"), (20, "Flèches")], [(1, "Épée courte")]],
                 [[(1, "Paquetage de cambrioleur")], [(1, _SOUT)], [(1, _EXPLO)]],
                 [[(1, "Armure de cuir"), (2, "Dague"), (1, "Outils de voleur")]]],
    "Ensorceleur": [[_XBOW, [(1, "@courante")]], [[(1, "Sacoche à composantes")], [(1, "Focaliseur arcanique")]],
                    [[(1, _SOUT)], [(1, _EXPLO)]], [[(2, "Dague")]]],
    "Occultiste": [[_XBOW, [(1, "@courante")]], [[(1, "Sacoche à composantes")], [(1, "Focaliseur arcanique")]],
                   [[(1, "Paquetage d’érudit")], [(1, _SOUT)]],
                   [[(1, "Armure de cuir"), (1, "@courante"), (2, "Dague")]]],
    "Magicien": [[[(1, "Bâton de combat")], [(1, "Dague")]],
                 [[(1, "Sacoche à composantes")], [(1, "Focaliseur arcanique")]],
                 [[(1, "Paquetage d’érudit")], [(1, _EXPLO)]], [[(1, "Grimoire")]]],
    "Artificier": [[[(1, "@courante"), (1, "@courante")] + _XBOW],
                   [[(1, "Armure de cuir clouté")], [(1, "Armure d’écailles")]],
                   [[(1, "Outils de voleur"), (1, _SOUT)]]],
}
KIT_GENERIC_LABELS = {"guerre": "arme de guerre", "guerre_cac": "arme de guerre de corps à corps",
                      "courante": "arme courante", "courante_cac": "arme courante de corps à corps",
                      "instrument": "instrument de musique"}
KIT_GENERIC_DEFAULT = {"guerre": "Épée longue", "guerre_cac": "Épée longue", "courante": "Masse d’armes",
                       "courante_cac": "Masse d’armes", "instrument": "Luth"}

COIN_RATES = {"po": 1.0, "pa": 0.1, "pc": 0.01, "pp": 10.0, "pe": 0.5}
RACIAL_CHOICE = re.compile(r"(?:sort mineur|tour de magie)s? (?:de votre choix|au choix) (?:de|dans) la liste "
                           r"(?:des sorts )?du (\w+)")
# v80 : « un sort mineur au choix parmi *A*, *B* ou *C* » (Elfe astral : Feu astral) — un seul est connu
RACIAL_AMONG = re.compile(r"sort mineur (?:de votre choix|au choix) parmi ((?:\*[^*]+\*(?:, | ou | et )?)+)", re.I)
LIST_NAMES = {"magicien": "Magicien", "clerc": "Clerc", "druide": "Druide", "barde": "Barde",
              "ensorceleur": "Ensorceleur", "occultiste": "Occultiste", "sorcier": "Occultiste"}


def parse_price(text: str) -> float:
    """« 15 po » -> 15.0 ; « 2 pa » -> 0.2 ; « 5 pc » -> 0.05 ; « — » -> 0."""
    m = re.search(r"([\d\s]+(?:[.,]\d+)?)\s*(po|pa|pc|pp|pe)\b", norm(text or ""))
    if not m:
        return 0.0
    return float(m.group(1).replace(" ", "").replace(",", ".")) * COIN_RATES[m.group(2)]


def split_coins(po: float) -> dict:
    """15,37 po -> {po: 15, pa: 3, pc: 7}."""
    total_pc = int(round(po * 100))
    return {"po": total_pc // 100, "pa": (total_pc % 100) // 10, "pc": total_pc % 10}


# v54 — noms des textes d'équipement 2024 -> objets de la bibliothèque (clé : texte normalisé, sans quantité)
STARTING_ALIASES_2024 = {
    "grande hache": "Hache à deux mains", "sac d'exploration souterraine": "Sac d'explorateur de donjon",
    "sac de fouille-donjon": "Sac d'explorateur de donjon", "sac d'artiste": "Sac de saltimbanque",
    "fleches": "Flèches", "carreaux": "Carreaux d'arbalète", "lance": "Lance", "faucille": "Serpe",
    "materiel de calligraphie": "Matériel de calligraphe", "outils de navigateur": "Instruments de navigateur",
    "kit de guerisseur": "Trousse de soins", "kit d'herboriste": "Matériel d’herboriste",
    "lanterne a capote": "Lanterne à capote", "vetements raffines": "Vêtements de luxe", "grimoire": "Grimoire",
    "lampe": "Lampe", "huile": "Huile",
}
CHOICE_LETTERS = re.compile(r"\(([A-C])\)\s*")


def _choice_kind(text: str) -> str:
    """Catégorie d'un objet « au choix » : instrument, jeu, artisan, artisan_ou_instrument ; « » sinon."""
    t = norm(text)
    if "outils d'artisan" in t:
        return "artisan_ou_instrument" if "instrument" in t else "artisan"
    if t.startswith("jeu") and ("choix" in t or "identique" in t):
        return "jeu"
    if t.startswith("instrument de musique") and ("choix" in t or "identique" in t):
        return "instrument"
    return ""


class CreationMixin:
    """Mélangé à Engine."""

    # ------------------------------------------------------------------ magie raciale au choix
    def racial_choice_slots(self) -> list[dict]:
        """Traits raciaux « sort mineur de votre choix de la liste du X » : [{cle, liste, source, choix}]."""
        out = []
        for cap in self.race_capacities():
            key = cap.get("nom", "") or "Sort mineur"
            among = RACIAL_AMONG.search(cap.get("description", ""))
            if among:
                names = re.findall(r"\*([^*]+)\*", among.group(1))
                out.append({"cle": key, "liste": "", "parmi": names, "source": key, "choix": (self.ch.sorts_raciaux or {}).get(key, "")})
                continue
            m = RACIAL_CHOICE.search(norm(cap.get("description", "")))
            if not m:
                continue
            out.append({"cle": key, "liste": LIST_NAMES.get(m.group(1), m.group(1).capitalize()), "source": key,
                        "choix": (self.ch.sorts_raciaux or {}).get(key, "")})
        return out

    def racial_choice_options(self, key: str) -> list[dict]:
        slot = next((s for s in self.racial_choice_slots() if s["cle"] == key), None)
        if slot is None:
            return []
        if slot.get("parmi"):
            return [s for s in (self.db.find_spell_fuzzy(n) for n in slot["parmi"]) if s]
        return sorted((s for s in self.db.spells_for_class(slot["liste"]) if s["niveau"] == 0),
                      key=lambda s: norm(s["nom"]))

    def set_racial_choice(self, key: str, name: str) -> bool:
        if name and not any(s["nom"] == name for s in self.racial_choice_options(key)):
            return False
        if not any(s["cle"] == key for s in self.racial_choice_slots()):
            return False
        self.ch.sorts_raciaux = dict(self.ch.sorts_raciaux or {})
        if name:
            self.ch.sorts_raciaux[key] = name
        else:
            self.ch.sorts_raciaux.pop(key, None)
        self.normalize()
        return True

    def chosen_racial_spells(self) -> list[dict]:
        """Sorts raciaux CHOISIS (Haut-elfe…), au format de racial_spells()."""
        from . import rules as R
        out = []
        ab, ab_choice = self.racial_spell_ability()
        for slot in self.racial_choice_slots():
            spell = self.db.find_spell(slot["choix"]) if slot["choix"] else None
            if not spell:
                continue
            m = self.mod("Intelligence") if slot["liste"] == "Magicien" else self.mod(ab)
            out.append({"nom": spell["nom"], "sort": spell, "niveau": spell["niveau"], "niveau_requis": 1,
                        "debloque": True, "usage": "À volonté", "carac": "Intelligence" if slot["liste"] ==
                        "Magicien" else ab, "carac_choix": bool(slot.get("parmi")) and ab_choice, "dc": R.spell_save_dc(self.prof, m),
                        "attaque": R.spell_attack_bonus(self.prof, m), "source": slot["source"], "au_choix": True,
                        "choisi": True})
        return out

    def racial_choices_missing(self) -> int:
        return sum(1 for s in self.racial_choice_slots() if not s["choix"])

    # ------------------------------------------------------------------ or de départ
    def starting_gold(self, class_name: str = "") -> dict:
        """{formule, moyenne} de la richesse de départ de la classe (PHB)."""
        cls = class_name or (self.ch.classes[0]["nom"] if self.ch.classes else "")
        n, mult = STARTING_GOLD.get(cls, (4, 10))
        return {"formule": "{}d4{}".format(n, " × {}".format(mult) if mult > 1 else "") + " po",
                "moyenne": int(n * 2.5 * mult), "des": n, "mult": mult}

    def roll_starting_gold(self, class_name: str = "", rng: Optional[random.Random] = None) -> int:
        g = self.starting_gold(class_name)
        rng = rng or random.Random()
        return sum(rng.randint(1, 4) for _ in range(g["des"])) * g["mult"]

    def background_gold(self) -> int:
        """Or de l'historique ; à défaut, la bourse décrite dans l'équipement (« bourse contenant 20 po », v54)."""
        bg = self.db.backgrounds.get(self.ch.historique) or {}
        try:
            gold = int(bg.get("or", 0) or 0)
        except (TypeError, ValueError):
            gold = 0
        if not gold and str(bg.get("edition", "")) != "2024":
            m = re.search(r"bourse[^,.;]*?contenant[^,.;]*?(\d+)\s*po\b", norm(bg.get("inventaire_historique", "")))
            gold = int(m.group(1)) if m else 0
        return gold

    # ------------------------------------------------------------------ paquetage standard
    def resolve_item(self, name: str) -> str:
        """Nom du catalogue correspondant (apostrophes et accents tolérés), sinon le nom donné."""
        if name in self.db.catalog:
            return name
        key = norm(name.replace("’", "'"))
        return next((n for n in self.db.catalog if norm(n.replace("’", "'")) == key), name)

    def class_kit(self, class_name: str = "", options: Optional[dict] = None,
                  picks: Optional[dict] = None) -> list[tuple[int, str]]:
        """Paquetage de classe 2014 : option choisie de chaque ligne (`options` {ligne: option}, (a) par défaut) et
        objets génériques choisis (`picks` {« ligne:option:rang »: nom}, défaut : KIT_GENERIC_DEFAULT)."""
        cls = class_name or (self.ch.classes[0]["nom"] if self.ch.classes else "")
        lines = KIT_CHOICES_2014.get(cls)
        if not lines:
            return [(q, self.resolve_item(n)) for q, n in CLASS_KITS.get(cls, [])]
        out: list[tuple[int, str]] = []
        for i, line in enumerate(lines):
            j = int((options or {}).get(i, 0) or 0)
            j = j if 0 <= j < len(line) else 0
            for k, (q, name) in enumerate(line[j]):
                if name.startswith("@"):
                    kind = name[1:]
                    name = (picks or {}).get("{}:{}:{}".format(i, j, k)) or KIT_GENERIC_DEFAULT[kind]
                name = self.resolve_item(name)
                prev = next((n for n, (qq, nn) in enumerate(out) if nn == name), None)
                if prev is None:
                    out.append((q, name))
                else:
                    out[prev] = (out[prev][0] + q, name)
        return out

    def kit_lines(self, class_name: str = "") -> list[dict]:
        """Lignes du paquetage 2014 : [{options: [libellé], generiques: [[(clé, type, libellé)] par option]}]."""
        cls = class_name or (self.ch.classes[0]["nom"] if self.ch.classes else "")
        out = []
        for i, line in enumerate(KIT_CHOICES_2014.get(cls, [])):
            labels, gens = [], []
            for j, opt in enumerate(line):
                labels.append("({}) {}".format("abc"[j], ", ".join(
                    "{}{}".format("{} ".format(q) if q > 1 else "", "une " + KIT_GENERIC_LABELS[n[1:]] + " au choix"
                                  if n.startswith("@") else n) for q, n in opt)) if len(line) > 1 else
                              ", ".join("{}{}".format("{} ".format(q) if q > 1 else "",
                                                       KIT_GENERIC_LABELS[n[1:]] + " au choix" if n.startswith("@")
                                                       else n) for q, n in opt))
                gens.append([("{}:{}:{}".format(i, j, k), n[1:], KIT_GENERIC_LABELS[n[1:]])
                             for k, (_q, n) in enumerate(opt) if n.startswith("@")])
            out.append({"options": labels, "generiques": gens})
        return out

    def kit_generic_options(self, kind: str) -> list[str]:
        """Objets proposés pour « une arme de guerre », « une arme courante de corps à corps », « un instrument »."""
        if kind == "instrument":
            from .tools import INSTRUMENTS
            return list(INSTRUMENTS)
        cat = "guerre" if kind.startswith("guerre") else "courante"
        return sorted((n for n, w in self.db.weapons.items() if w.get("categorie") == cat
                       and (not kind.endswith("_cac") or w.get("type") == "cac")
                       and str(w.get("edition", 2014)) != "2024" and n in self.db.catalog), key=norm)

    def background_items(self) -> list[tuple[int, str]]:
        """Équipement de l'historique 2014 : « une bourse contenant 15 po » devient une Bourse (les pièces vont dans
        la bourse du personnage, voir background_gold) ; les fragments « 10 po » sont écartés (v54)."""
        bg = self.db.backgrounds.get(self.ch.historique)
        out = []
        for q, n, _ in self.db.parse_item_list(bg.get("inventaire_historique", "")) if bg else []:
            key = norm(n)
            if re.fullmatch(r"(et )?(\d+ )?po", key) or re.search(r"^\d+\s*po\b", key):
                continue
            if re.search(r"\bbourse\b.*\bcontenant\b.*\d+\s*po\b", key):
                n, q = "Bourse", 1
            out.append((q, n))
        return out

    def give_common_clothes(self) -> None:
        """v54 : tout personnage commence avec des vêtements courants et la tenue de son historique (ajoutés s'ils
        manquent)."""
        from .clothing_rp import background_clothes
        if not any(norm(e["nom"]).startswith("vetements courants") for e in self.ch.equipement):
            self.add_item("Vêtements courants")
        outfit = background_clothes(self.ch.historique)
        if outfit and not any(e["nom"] == outfit for e in self.ch.equipement):
            self.add_item(outfit)

    def auto_equip(self) -> list[str]:
        """Équipe armure, bouclier, armes et vêtements de l'inventaire dans les cases vides (premier de chaque
        type ; v54 : la tenue de l'historique est portée, sinon les vêtements courants)."""
        from .clothing_rp import background_clothes
        ch, db, done = self.ch, self.db, []
        names = [e["nom"] for e in ch.equipement]
        if not getattr(ch, "vetements", ""):
            outfit = background_clothes(ch.historique)
            clothes = outfit if outfit in names else next(
                (n for n in names if norm(n).startswith("vetements courants")), "")
            if clothes:
                ch.vetements = clothes
                done.append(clothes)
        if ch.armure.get("nom", "Aucune armure") in ("", "Aucune armure"):
            armor = next((n for n in names if n in db.armors and n != "Aucune armure"), "")
            if armor:
                ch.armure["nom"] = armor
                done.append(armor)
        if not ch.armure.get("bouclier"):
            shield = next((n for n in names if n in getattr(db, "shields", {})), "")
            if shield:
                ch.armure["bouclier"], ch.armure["bouclier_nom"] = True, shield
                done.append(shield)
        melee = [n for n in names if db.weapons.get(n, {}).get("type") == "cac"]
        ranged = [n for n in names if db.weapons.get(n, {}).get("type") == "distance"]
        if melee and not ch.armes_cac[0].get("nom"):
            ch.armes_cac[0] = {"nom": melee[0], "bonus": 0, "maitrise": None}
            done.append(melee[0])
        if ranged and not ch.armes_distance[0].get("nom"):
            ch.armes_distance[0] = {"nom": ranged[0], "bonus": 0, "maitrise": None}
            done.append(ranged[0])
        return done

    # ------------------------------------------------------------------ boutique
    def shop_items(self, category: str = "", text: str = "") -> list[dict]:
        """Catalogue achetable : [{nom, categorie, prix (po), prix_txt, poids_txt, description}] (prix > 0)."""
        t = norm(text or "")
        out = []
        for n, it in self.db.catalog.items():
            price = parse_price(it.get("prix", ""))
            if price <= 0 or (category and it.get("categorie") != category) or (t and t not in norm(n)):
                continue
            out.append({"nom": n, "categorie": it.get("categorie", ""), "prix": price, "prix_txt": it.get("prix", ""),
                        "poids_txt": it.get("poids_txt", ""), "description": it.get("description", "")})
        return sorted(out, key=lambda x: (x["categorie"], norm(x["nom"])))

    def cart_total(self, cart: dict) -> float:
        prices = {i["nom"]: i["prix"] for i in self.shop_items()}
        return round(sum(prices.get(n, 0.0) * q for n, q in cart.items()), 2)

    # ------------------------------------------------------------------ équipement de départ 2024 (v54)
    def starting_text_2024(self, kind: str) -> str:
        """Texte « Choisissez A ou B : (A) … ; ou (B) … » de la classe (kind « classe ») ou de l'historique."""
        if kind == "classe":
            if self.sheet_edition != 2024 or not self.ch.classes:
                return ""
            text = (self.db.classes.get(self.ch.classes[0]["nom"]) or {}).get("equipement_depart", "") or ""
        else:
            bg = self.db.backgrounds.get(self.ch.historique) or {}
            text = bg.get("inventaire_historique", "") or "" if str(bg.get("edition", "")) == "2024" else ""
        return text if CHOICE_LETTERS.search(text or "") else ""

    def uses_2024_equipment(self) -> bool:
        return bool(self.starting_text_2024("classe") or self.starting_text_2024("historique"))

    def _starting_item(self, raw: str) -> dict:
        raw = raw.strip(" .;")
        qty, rest = 1, raw
        m = re.match(r"(\d+)\s+(.*)", raw)
        if m:
            qty, rest = int(m.group(1)), m.group(2)
        else:
            rest = re.sub(r"^(un|une|des)\s+", "", rest, flags=re.I)
        kind = _choice_kind(rest)
        if kind:
            return {"qte": qty, "nom": "", "choix": self.starting_choices(kind), "texte": rest[:1].upper() + rest[1:]}
        prec = re.search(r"\s*\(([^)]*)\)\s*$", rest)
        base = rest[:prec.start()] if prec else rest
        detail = prec.group(1) if prec else ""
        m = re.match(r"(\d+)\s+(?:feuilles?|fioles?|flasques?)", detail)   # « parchemin (10 feuilles) »
        if m:
            qty, detail = qty * int(m.group(1)), ""
        name = STARTING_ALIASES_2024.get(norm(base).strip())
        if not name:
            q, name, found = self.db.match_item(base)
            name = self.resolve_item(name)
        if detail:
            name = "{} ({})".format(name, detail)
        return {"qte": qty, "nom": name, "choix": [], "texte": rest}

    def starting_choices(self, kind: str) -> list[str]:
        """Objets proposés pour un objet « au choix » ; l'outil maîtrisé de la catégorie en tête."""
        from .build_choices import ARTISAN_TOOLS
        from .tools import GAMES, INSTRUMENTS
        pool = {"artisan": list(ARTISAN_TOOLS), "jeu": list(GAMES), "instrument": list(INSTRUMENTS),
                "artisan_ou_instrument": list(ARTISAN_TOOLS) + list(INSTRUMENTS)}.get(kind, [])
        known = {norm(t) for t in self.tool_proficiencies()}
        return sorted(pool, key=lambda n: (norm(n) not in known, norm(n)))

    def starting_options_2024(self, kind: str) -> dict[str, dict]:
        """{lettre: {objets: [{qte, nom, choix, texte}], or: po}} de la classe ou de l'historique (2024)."""
        text = self.starting_text_2024(kind)
        if not text:
            return {}
        body = text.split(":", 1)[1] if ":" in text.split("(", 1)[0] else text
        parts = CHOICE_LETTERS.split(body)
        out = {}
        for i in range(1, len(parts) - 1, 2):
            chunk = re.sub(r"[;,]?\s*(ou)?\s*$", "", parts[i + 1].strip()).strip(" ;.")
            gold = 0
            m = re.search(r"(?:^|,|\bet)\s*(\d+)\s*po$", chunk)
            if m:
                gold, chunk = int(m.group(1)), chunk[:m.start()].strip(" ,")
            items = [self._starting_item(p) for c in split_top(chunk) for p in re.split(r"\s+et\s+", c)
                     if p.strip(" .")] if chunk else []
            out[parts[i]] = {"objets": items, "or": gold}
        return out

    def starting_option_label(self, kind: str, letter: str) -> str:
        opt = self.starting_options_2024(kind).get(letter)
        if not opt:
            return ""
        names = ["{}{}".format("{} ".format(it["qte"]) if it["qte"] > 1 else "", it["nom"] or it["texte"])
                 for it in opt["objets"]]
        return "({}) {}".format(letter, ", ".join(names + ["{} po".format(opt["or"])]) if names else
                                "{} po".format(opt["or"]))

    def starting_choice_slots(self, class_opt: str, bg_opt: str) -> list[dict]:
        """Objets « au choix » des options retenues : [{cle, label, options}]."""
        out = []
        for kind, letter in (("classe", class_opt), ("historique", bg_opt)):
            opt = self.starting_options_2024(kind).get(letter) or {}
            for i, it in enumerate(opt.get("objets", [])):
                if it["choix"]:
                    out.append({"cle": "{}:{}:{}".format(kind, letter, i), "label": it["texte"],
                                "options": it["choix"]})
        return out

    def starting_gold_2024(self, class_opt: str, bg_opt: str) -> int:
        return sum(int((self.starting_options_2024(k).get(o) or {}).get("or", 0))
                   for k, o in (("classe", class_opt), ("historique", bg_opt)))

    def apply_starting_equipment_2024(self, class_opt: str, bg_opt: str, cart: Optional[dict] = None,
                                      picks: Optional[dict] = None) -> dict:
        """Équipement 2024 : objets des options choisies + or des options − achats. Renvoie comme
        apply_starting_equipment."""
        ch, picks = self.ch, dict(picks or {})
        ch.equipement = []
        added = []
        for kind, letter in (("classe", class_opt), ("historique", bg_opt)):
            opt = self.starting_options_2024(kind).get(letter) or {}
            for i, it in enumerate(opt.get("objets", [])):
                name = it["nom"]
                if it["choix"]:
                    name = picks.get("{}:{}:{}".format(kind, letter, i)) or it["choix"][0]
                self.add_item(name, it["qte"])
                added.append(name)
        cart = {n: int(q) for n, q in (cart or {}).items() if int(q) > 0}
        spent = self.cart_total(cart)
        budget = self.starting_gold_2024(class_opt, bg_opt)
        if spent > budget + 1e-6:
            raise ValueError("Achats ({:.2f} po) supérieurs au budget ({} po).".format(spent, budget))
        for n, q in cart.items():
            self.add_item(n, q)
            added.append(n)
        ch.pieces = split_coins(budget - spent)
        self.give_common_clothes()                       # v54 : vêtements courants, portés
        equipped = self.auto_equip()
        self.normalize()
        return {"ajouts": added, "equipes": equipped, "bourse": dict(ch.pieces), "depense": spent}

    def add_background_equipment_2024(self, letter: str, picks: Optional[dict] = None) -> list[str]:
        """Bouton « Équipement de l'historique » (fiche 2024) : ajoute l'option A ou B (objets et pièces)."""
        opt = self.starting_options_2024("historique").get(letter)
        if not opt:
            return []
        added = []
        for i, it in enumerate(opt["objets"]):
            name = it["nom"] or (picks or {}).get("historique:{}:{}".format(letter, i)) or it["choix"][0]
            self.add_item(name, it["qte"])
            added.append(name)
        self.ch.pieces["po"] = int(self.ch.pieces.get("po", 0) or 0) + int(opt["or"])
        return added

    # ------------------------------------------------------------------ validation de l'équipement
    def apply_starting_equipment(self, mode: str, class_gold: int = 0, cart: Optional[dict] = None,
                                 kit_options: Optional[dict] = None, kit_picks: Optional[dict] = None) -> dict:
        """mode « paquetage » : paquetage de classe + équipement et or de l'historique.
        mode « boutique » : équipement de l'historique + achats ; bourse = budget − achats.
        Renvoie {ajouts, equipes, bourse, depense}."""
        ch = self.ch
        ch.equipement = []
        ch.pieces = {"po": 0, "pa": 0, "pc": 0}
        added = []
        for q, n in self.background_items():
            self.add_item(n, q)
            added.append(n)
        spent = 0.0
        if mode == "boutique":
            cart = {n: int(q) for n, q in (cart or {}).items() if int(q) > 0}
            spent = self.cart_total(cart)
            budget = int(class_gold) + self.background_gold()
            if spent > budget + 1e-6:
                raise ValueError("Achats ({:.2f} po) supérieurs au budget ({} po).".format(spent, budget))
            for n, q in cart.items():
                self.add_item(n, q)
                added.append(n)
            ch.pieces = split_coins(budget - spent)
        else:
            for q, n in self.class_kit(options=kit_options, picks=kit_picks):
                self.add_item(n, q)
                added.append(n)
            ch.pieces = {"po": self.background_gold(), "pa": 0, "pc": 0}
        self.give_common_clothes()                       # v54 : vêtements courants, portés
        equipped = self.auto_equip()
        self.normalize()
        return {"ajouts": added, "equipes": equipped, "bourse": dict(ch.pieces), "depense": spent}
