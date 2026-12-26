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
import functools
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
# v55 (demande utilisateur) : aucun DD imposé aux utilisations d'outils — le MJ le fixe selon la situation
INSTRUMENT_USES = [{"label": "Jouer un air connu", "dd": 0}, {"label": "Improviser une chanson", "dd": 0}]
GENERIC_GAME = "Boîte de jeux"
# v53 : jeux (boîte de jeux au choix) — prix, poids, description
GAMES = {
    "Jeu de dés": ("1 pa", "—", "Dés d'os ou d'ivoire, pour les tavernes et les bivouacs."),
    "Jeu de cartes": ("5 pa", "—", "Paquet de cartes à jouer."),
    "Échecs des dragons": ("1 po", "250 g", "Plateau et pièces sculptées : un jeu de stratégie."),
    "Jeu des trois dragons": ("1 po", "—", "Le célèbre jeu de cartes et de mises des Royaumes."),
    "Osselets": ("1 pc", "—", "Petits os à lancer et rattraper."),
}
GAME_USES = [{"label": "Déterminer si quelqu'un triche", "dd": 0}, {"label": "Gagner la partie", "dd": 0}]
# v53 : véhicules (maîtrises d'historique : Soldat, Marin…)
VEHICLES = {
    "Véhicules terrestres": ("Dextérité", "manœuvrer un attelage ou un chariot en terrain difficile, "
                                          "éviter un obstacle soudain"),
    "Véhicules aquatiques": ("Sagesse", "manœuvrer un navire par gros temps, tracer une route sûre"),
}


_DD_TEXT = re.compile(r"\s*\(DD\s*\d+\)")


def strip_dd(text: str) -> str:
    """v55 (demande utilisateur) : retire les « (DD 15) » des utilisations d'outils — le MJ fixe le DD."""
    return _DD_TEXT.sub("", text or "")


def is_game(name: str) -> bool:
    k = _key(name)
    return k == _key(GENERIC_GAME) or any(_key(n) == k for n in GAMES)


def game_data(name: str) -> Optional[dict]:
    hit = next((n for n in GAMES if _key(n) == _key(name)), None)
    if not hit:
        return None
    prix, poids, desc = GAMES[hit]
    return {"nom": hit, "categorie": "Boîte de jeux", "caracteristique": "Sagesse", "prix": prix, "poids": poids,
            "description": desc, "utilisation": "déterminer si quelqu'un triche, gagner la partie",
            "artisanat": None}


def vehicle_tools() -> list[dict]:
    """Véhicules, ajoutés à la liste des outils au chargement (données non modifiées)."""
    return [{"nom": n, "categorie": "Véhicules", "caracteristique": ab, "prix": "—", "poids": "—",
             "utilisation": uses, "artisanat": None} for n, (ab, uses) in VEHICLES.items()]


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
            "utilisation": "jouer un air connu, improviser une chanson", "artisanat": None}


def instrument_equipment() -> dict:
    """Entrées du catalogue d'équipement pour les instruments et les jeux (ajoutées au chargement)."""
    out = {n: {"nom": n, "prix": v[0], "poids": v[1], "categorie": "Équipement", "instrument": True,
               "description": "Instrument de musique ({} main{}). {}".format(v[2], "s" * (v[2] > 1), v[3])}
           for n, v in INSTRUMENTS.items()}
    out.update({n: {"nom": n, "prix": v[0], "poids": v[1], "categorie": "Équipement", "jeu": True,
                    "description": "Boîte de jeux. {}".format(v[2])} for n, v in GAMES.items()})
    return out


def _key(name: str) -> str:
    return _key_cached(name) if isinstance(name, str) else re.sub(r"[’']", "'", norm(name or "")).strip()


@functools.lru_cache(maxsize=1 << 14)
def _key_cached(name: str) -> str:                        # web : ≈ 4 000 appels par calcul de fiche (tool_data)
    return re.sub(r"[’']", "'", norm(name or "")).strip()


# v54 : maîtrises d'outils « au choix » des espèces — (début du nom normalisé, total, catégories, outils nommés)
RACE_TOOL_CHOICES = (
    ("nain des collines", 1, (), ("Outils de forgeron", "Matériel de brasseur", "Outils de maçon")),
    ("nain des montagnes", 1, (), ("Outils de forgeron", "Matériel de brasseur", "Outils de maçon")),
    ("nain (marque de garde)", 1, (), ("Outils de forgeron", "Matériel de brasseur", "Outils de maçon")),
    ("humain (marque de la fabrication)", 1, ("artisan",), ()),
    ("satyre", 1, ("instrument",), ()),
    ("autognome", 2, ("tout",), ()),
    ("forgelier", 1, ("artisan",), ()),
    ("vedalken", 1, ("tout",), ()),
)
CHOICE_WORDS = ("au choix", "choisissez", "un type", "un ensemble", "deux ", " ou ", "un instrument", "un jeu",
                "votre choix", "de maison", "parmi")
GENERIC_NAMES = ("outil d'artisan", "outils d'artisan", "instrument de musique", "un type d'outils", "type de jeu")


def _vehicle(n: str) -> str:
    if "vehicule" not in n:
        return ""
    return "Véhicules aquatiques" if re.search(r"marin|aquatique|navire", n) else "Véhicules terrestres"


def parse_tool_text(text: str) -> list[tuple]:
    """v54 — texte de maîtrise d'outils (historique) découpé en éléments :
    ("fixe", nom) ou ("choix", total, catégories, noms proposés, libellé). Catégories : artisan, instrument, jeu,
    vehicule, tout."""
    text = re.sub(r"\s*\(voir chapitre \d+\)", "", text or "").strip().rstrip(".")
    if not text or text in ("-", "—"):
        return []
    text = re.sub(r"^au choix\s*,\s*", "", text, flags=re.I)   # « Au choix, un jeu ou un instrument »
    n_all = _key(text)
    if re.match(r"(deux|un|une|choisissez-en deux)\b.*\b(au choix )?parmi\b", n_all) or \
            n_all.startswith(("choisissez-en deux", "deux au choix", "un au choix parmi")):
        parts = [text]                                   # « Deux au choix parmi a, b et c » : un seul choix
    else:
        parts = [p.strip() for p in re.split(r",", text) if p.strip()]
    out = []
    for part in parts:
        n = _key(part)
        if n.startswith(("probablement", "de preference")):   # commentaire, pas un outil
            continue
        if n.startswith("le jeu du caillou"):
            out.append(("fixe", part.strip()))
            continue
        choice = any(w in " " + n + " " for w in CHOICE_WORDS) or n in GENERIC_NAMES or \
            n.startswith(("un type", "un ", "une ")) or n in ("instrument de musique", "outil d'artisan",
                                                             "outils d'artisan", "un jeu")
        if not choice:
            veh = _vehicle(n)
            out.append(("fixe", veh or part.strip()))
            continue
        total = 2 if re.match(r"(deux|choisissez-en deux)\b", n) else 1
        cats = set()
        if "artisan" in n:
            cats.add("artisan")
        if "instrument" in n and "navigation" not in n:
            cats.add("instrument")
        if re.search(r"\bjeux?\b", n):
            cats.add("jeu")
        if "de maison" in n or re.search(r"un type d'outils?$", n):
            cats.add("tout")
        named = []
        head = ""
        for bit in re.split(r",|\bou\b|\bet\b|:|\bparmi\b", part):
            bit = re.sub(r"^\s*(des|de la|du|les)\s+", "", bit)
            b = _key(bit).strip(" .")
            if b.startswith("choisissez"):
                continue
            m = re.match(r"(materiel|outils?|accessoires|kit|instruments?)\s+d", b)
            if m:
                head = bit.strip().split()[0]
            elif b.startswith("d'") and head:                # « matériel d'herboriste, d'empoisonneur »
                bit = "{} {}".format(head, bit.strip())
                b = _key(bit)
            veh = _vehicle(b)
            if veh:
                named.append(veh)
            elif b and not re.search(r"artisan|instrument de musique|\bjeux?\b|au choix|^deux|^un au|type d'outil",
                                     b):
                named.append(bit.strip(" ."))
        if not cats and not named:
            cats.add("tout")
        out.append(("choix", total, sorted(cats), named, part.strip()))
    return out


COIN_COPPER = {"pp": 1000, "po": 100, "pe": 50, "pa": 10, "pc": 1}   # v54 : valeur des pièces en pc

class ToolsMixin:
    """Mélangé à Engine."""

    # ------------------------------------------------------------------ catalogue
    def tool_data(self, name: str) -> Optional[dict]:
        inst = instrument_data(name) or game_data(name)  # v53 : instrument / jeu précis (Luth, Jeu de dés…)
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
        """Choix d'outil de la classe de départ (Artificier, Moine), de l'historique et de l'espèce."""
        if not self.ch.classes:
            return self.origin_tool_option_sets()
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
        out += self.origin_tool_option_sets()             # v54 : historique et espèce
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

    def _background_tool_items(self) -> list[tuple]:
        bg = (self.db.backgrounds.get(self.ch.historique) or {}).get("outil_maitrise", "") or ""
        return parse_tool_text(bg)

    def _raw_tool_sources(self) -> list[str]:
        """Outils de l'historique (sans les choix), des dons / sous-classes et ajoutés à la main."""
        out = []
        for item in self._background_tool_items():
            if item[0] == "fixe":
                for x in re.split(r"\s+et\s+(?=[A-ZÀ-Ü]|outils|matériel|accessoires|kit)", item[1]):
                    out.append(x.strip())
        return out + list(self.granted_tools()) + self.trance_picks()[1] + list(self.ch.outils or [])

    def tool_choice_options(self, cats, named=()) -> dict:
        """Outils proposés pour un choix : catégories (artisan, instrument, jeu, tout) et outils nommés."""
        opts: dict = {}
        tools = list(self.db.tools)
        for name in named:
            t = self.tool_data(name)
            veh = _vehicle(_key(name))
            label = veh or (t["nom"] if t else name)
            opts[label] = (t or {}).get("utilisation", "") or ""
        if "artisan" in cats or "tout" in cats:
            for t in tools:
                if "tout" in cats or t.get("categorie") == "Outils d'artisan":
                    opts.setdefault(t["nom"], t.get("utilisation", "") or "")
        if "instrument" in cats or "tout" in cats:
            for n, v in INSTRUMENTS.items():
                opts.setdefault(n, "{} — {}".format(v[0], v[3]))
        if "jeu" in cats or "tout" in cats:
            for n, v in GAMES.items():
                opts.setdefault(n, "{} — {}".format(v[0], v[2]))
        return opts

    def origin_tool_option_sets(self) -> list[dict]:
        """v54 — maîtrises d'outils au choix de l'historique (« un type d'outils d'artisan », « deux au choix
        parmi… ») et de l'espèce (Nain : forgeron, brasseur ou maçon ; Satyre : un instrument…)."""
        out = []
        chosen_all = self.ch.options_classe or {}
        idx = 0
        first_game = True
        for item in self._background_tool_items():
            if item[0] != "choix":
                continue
            _k, total, cats, named, label = item
            if cats == ["jeu"] and not named and total == 1 and first_game:
                key, first_game = "outil:jeu", False          # clé historique (sauvegardes v53)
            else:
                key = "outil:historique:{}".format(idx)
                idx += 1
            opts = self.tool_choice_options(cats, named)
            out.append({"key": key, "label": "Historique : {}".format(label), "total": total, "options": opts,
                        "chosen": [c for c in chosen_all.get(key, []) if c in opts][:total]})
        if first_game and _key(GENERIC_GAME) in {_key(x) for x in self._raw_tool_sources()}:   # v53 : « Boîte de
            opts = self.tool_choice_options(["jeu"])                               # jeux » ajoutée : jeu précis
            out.append({"key": "outil:jeu", "label": "Boîte de jeux : jeu maîtrisé", "total": 1, "options": opts,
                        "chosen": [c for c in chosen_all.get("outil:jeu", []) if c in opts][:1]})
        race = _key(self.ch.race or "")
        for start, total, cats, named in RACE_TOOL_CHOICES:
            if race.startswith(start):
                key = "outil:espece"
                opts = self.tool_choice_options(cats, named)
                out.append({"key": key, "label": "Espèce : outil{} au choix".format("s" * (total > 1)),
                            "total": total, "options": opts,
                            "chosen": [c for c in chosen_all.get(key, []) if c in opts][:total]})
                break
        return out

    def tool_choices_missing(self) -> int:
        return sum(s["total"] - len(s["chosen"]) for s in self.class_tool_option_sets())

    def tool_proficiencies(self) -> list[str]:
        """Tous les outils maîtrisés (noms du catalogue quand ils y sont), sans doublon."""
        raw = list(self.class_tools()) + self._raw_tool_sources()
        if any(is_game(x) and _key(x) != _key(GENERIC_GAME) for x in raw):   # jeu précis choisi : l'entrée
            raw = [x for x in raw if _key(x) != _key(GENERIC_GAME)]          # générique disparaît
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
        """Utilisations prévues de l'outil : [{label, dd}] ; v55 : dd toujours 0, le MJ fixe le DD."""
        t = self.tool_data(name) or {}
        out = []
        for part in re.split(r",\s*(?![^()]*\))", t.get("utilisation", "") or ""):
            m = re.search(r"\(DD\s*(\d+)\)", part)
            label = re.sub(r"\s*\(DD\s*\d+\)", "", part).strip()
            if label:
                out.append({"label": label[0].upper() + label[1:], "dd": 0})   # v55 : DD fixé par le MJ
        return out

    def tool_check_detail(self, name: str) -> dict:
        """{carac, bonus, detail, avantage, desavantage, echec, maitrise} du test d'outil."""
        t = self.tool_data(name) or {}
        ab = t.get("caracteristique") or "Dextérité"
        prof = _key(name) in {_key(x) for x in self.tool_proficiencies()}
        fx = self.check_mods(ab)
        from . import rules as R
        detail = [(R.mod_label(ab), "{:+d}".format(self.mod(ab)))]
        exp = prof and self.tool_expertise(name)
        if prof:
            detail.append(("{} : {}".format("Expertise" if exp else "Maîtrise", t.get("nom", name)),
                           "{:+d}".format(self.prof * (2 if exp else 1))))
        elif self.has_feature("touche-a-tout"):
            detail.append(("Touche-à-tout", "{:+d}".format(self.prof // 2)))
        return {"carac": ab, "maitrise": prof, "expertise": bool(exp),
                "bonus": self.mod(ab) + (self.prof * (2 if exp else 1) if prof else 0) + fx["bonus"],
                "detail": detail + fx["detail"], "avantage": fx["avantage"], "desavantage": fx["desavantage"],
                "echec": fx["echec"]}

    def tool_check_spec(self, name: str, use: str = "", dd: int = 0):
        from . import dice as D
        d = self.tool_check_detail(name)
        title = "{} ({}){}".format(name, d["carac"], " — " + use if use else "")
        spec = D.spec_from_detail(title, "test", d["detail"], d["avantage"], d["desavantage"], d["echec"],
                                  note="DD {}".format(dd) if dd else "")
        spec.ability = d["carac"]
        spec.tool = name                                  # v54 : outil + compétence (règle 2024, avantage)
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

    def purse_copper(self) -> int:
        p = self.ch.pieces or {}
        return sum(int(p.get(k, 0) or 0) * v for k, v in COIN_COPPER.items())

    def pay_copper(self, amount: int) -> bool:
        """v54 : paie `amount` pc avec la bourse (rendu de monnaie en po / pa / pc) ; False si elle ne suffit pas."""
        total = self.purse_copper()
        if amount > total:
            return False
        left = total - int(amount)
        p = self.ch.pieces
        for k in COIN_COPPER:                            # les pièces rares (pp, pe) sont converties en po
            if k not in ("po", "pa", "pc"):
                p[k] = 0
        p["po"], rest = divmod(left, 100)
        p["pa"], p["pc"] = divmod(rest, 10)
        return True

    def craft_item(self, tool: str, item: str, pay: bool = False, spend_time: bool = False) -> str:
        """Ajoute l'objet fabriqué à l'inventaire. v54 : `pay` déduit les matières premières de la bourse,
        `spend_time` avance l'horloge de jeu (8 heures par jour de travail)."""
        if _key(tool) not in {_key(x) for x in self.tool_proficiencies()}:
            return "Il faut maîtriser {} pour fabriquer cet objet.".format(tool)
        info = self.craft_info(tool, item)
        if not info["connu"]:
            self.add_item(info["objet"])
            return "Fabriqué avec {} : {} (coût et durée : voir le MJ — règles de fabrication).".format(
                tool, info["objet"])
        cost = int(round(info["matieres_po"] * 100))
        extra = []
        if pay:
            if not self.pay_copper(cost):
                return "Pas assez d'argent : il faut {:g} po de matières premières.".format(info["matieres_po"])
            extra.append("{:g} po payées".format(info["matieres_po"]))
        if spend_time:
            self.advance_time(info["jours"] * 8 * 60)
            extra.append("horloge avancée de {} × 8 heures".format(info["jours"]))
        self.add_item(info["objet"])
        return "Fabriqué avec {} : {} ({:g} po de matières premières, {} jour{} de travail de 8 heures){}.".format(
            tool, info["objet"], info["matieres_po"], info["jours"], "s" * (info["jours"] > 1),
            " — " + ", ".join(extra) if extra else "")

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
                "description": "Jet de Charisme (Représentation) avec {} : jouer un air connu, improviser "
                               "ou autre test.{}{}".format(
                                   name, " " + data.get("description", "") if data.get("description") else "",
                                   "\nMaîtrisé : " + ("avantage (Représentation maîtrisée aussi)." if spec.avantage
                                                       else "+ bonus de maîtrise.") if self.instrument_proficient(name)
                                   else "\nInstrument non maîtrisé."),
                "disponible": ok, "raison": why}

    # ------------------------------------------------------------------ expertise et tableau des outils (v53)
    def tool_expertise_options(self) -> list[str]:
        """Outils pour lesquels une expertise peut être choisie : outils de voleur (Roublard 2014, Expertise)."""
        e = self.ch.find_class("Roublard")
        if e and self.class_edition(e) != 2024 and self.class_level("Roublard") >= 1:
            return ["Outils de voleur"]
        return []

    def artificer_tool_expertise(self) -> bool:
        """Artificier 6 (2014, Expertise des outils) : maîtrise doublée pour tous les outils maîtrisés."""
        e = self.ch.find_class("Artificier")
        return bool(e) and self.class_level("Artificier") >= 6

    def tool_expertise(self, name: str) -> bool:
        if self.artificer_tool_expertise() or "Rune du feu" in self.known_runes():   # v58 : passif de la rune
            return True
        return _key(name) in {_key(x) for x in (getattr(self.ch, "outils_expertise", None) or [])}

    def set_tool_expertise(self, name: str, on: bool) -> str:
        """Coche / décoche l'expertise d'un outil (selon les règles : outils de voleur du Roublard 2014)."""
        cur = [x for x in (getattr(self.ch, "outils_expertise", None) or []) if _key(x) != _key(name)]
        if on:
            if _key(name) not in {_key(x) for x in self.tool_expertise_options()}:
                return "Expertise impossible pour {} (outils de voleur du Roublard seulement).".format(name)
            if _key(name) not in {_key(x) for x in self.tool_proficiencies()}:
                return "Maîtrisez d'abord {}.".format(name)
            if self.expertise_missing() <= 0:
                return "Plus d'expertise disponible."
            cur.append(name)
        self.ch.outils_expertise = cur
        return ""

    def tool_rows(self) -> list[dict]:
        """Lignes de la section « Outils et véhicules » : outils maîtrisés avec bonus et source."""
        from . import rules as R
        origin = {}
        for s in self.origin_tool_option_sets():          # v54 : choix de l'historique / de l'espèce
            for c in s["chosen"]:
                origin[_key(c)] = "Espèce" if s["key"] == "outil:espece" else "Historique"
        cls = {_key(x) for x in self.class_tools()} - set(origin)
        manual = {_key(x) for x in (self.ch.outils or [])}
        out = []
        for name in self.tool_proficiencies():
            t = self.tool_data(name) or {}
            d = self.tool_check_detail(name)
            src = "Classe" if _key(name) in cls else origin.get(_key(name)) or (
                "Ajouté" if _key(name) in manual else "Historique / don")
            out.append({"nom": name, "carac": d["carac"], "bonus": d["bonus"], "texte": R.fmt_bonus(d["bonus"]),
                        "expertise": d.get("expertise", False), "source": src,
                        "expertise_possible": _key(name) in {_key(x) for x in self.tool_expertise_options()},
                        "retirable": _key(name) in manual, "connu": bool(t)})
        return out

    def sync_game_item(self) -> None:
        """Le jeu choisi (Boîte de jeux) rejoint l'inventaire une fois."""
        pick = (self.ch.options_classe or {}).get("outil:jeu") or []
        if not pick:
            return
        given = (self.ch.etat_classe or {}).get("jeu_donne")
        if given != pick[0]:
            if not any(_key(e["nom"]) == _key(pick[0]) for e in self.ch.equipement):
                self.add_item(pick[0])
            self.ch.etat_classe = dict(self.ch.etat_classe or {}, jeu_donne=pick[0])
