"""
Armes, armures et boucliers magiques (v45) — logique pure.

Un objet magique de type « Arme » ou « Armure » (Arme +2, Armure +1, Bouclier +3, Bouclier expressif, Armure de
mithral…) est lié à un objet de BASE choisi à l'ajout (Épée à deux mains, Harnois, Bouclier…) :
    entrée de ch.objets_magiques : {"nom": "Arme +2", "base": "Épée à deux mains", "bonus": 2, "uid": "mg3",
                                    "equipe": bool, "harmonise": bool}
    nom affiché : « Épée à deux mains +2 » (objets +N) ou « Bouclier expressif (Bouclier) » (objets nommés).

Équiper l'objet le place dans la case du mannequin correspondante (main principale / secondaire / distance /
armure) ; la case garde le nom de base (statistiques du catalogue) et reçoit :
    bonus  -> +X au jet de toucher ET aux dégâts (arme), +X à la CA (armure : armure["bonus"], bouclier :
              armure["bonus_bouclier"]) — seulement si l'objet est harmonisé quand il l'exige ;
    objet  -> uid de l'objet (lien inventaire <-> case) ; affichage -> nom affiché.
Déséquiper / remplacer la case rompt le lien ; le bonus disparaît aussitôt.

Capacités activables (v45) : tout objet magique actif dont la description prévoit une action, une action bonus ou
une réaction, des charges ou un sort à lancer devient une tuile de l'onglet Combat (groupe « Objets magiques »,
origine « [Objet Magique : Nom] »). Les charges se décomptent ; elles se rechargent au repos long (« à l'aube »).
"""
from __future__ import annotations

import re
from typing import Optional

from .item_effects import CHARGES_NORM, FORCE_NORM, GEMMES, INSTRUMENTS_BARDE, LIMITES_NORM, RETIRE_NORM, added_spells, roll_dice, spell_limit
from .rules import norm

GEAR_TIER = re.compile(r"^(Arme|Armure|Bouclier|Munition) \+(\d)$")
NAMED_TIER = re.compile(r"(?<![\w,])\+([1-3])\b(?!\s*,)")
CATEGORY_WORDS = {"legere": "légère", "intermediaire": "intermédiaire", "lourde": "lourde"}
ECONOMY_PATTERNS = [
    ("Réaction", re.compile(r"\br[ée]action\b", re.I)),
    ("Action bonus", re.compile(r"action bonus", re.I)),
    ("Action", re.compile(r"(par|utiliser|d[ée]penser|prendre)\s+(une|votre)\s+action\b(?!\s*bonus)|une action pour|"
                          r"action pour (prononcer|lancer|activer|utiliser)|en utilisant une action", re.I)),
]
CHARGES = re.compile(r"(\d+)\s+charges?\b", re.I)
CHARGE_TOTAL = re.compile(r"(?:poss[èe]de|a|dispose de|contient|comporte|dot[ée]e? de|avec)\s+(\d+)\s+charges\b", re.I)


def item_charge_total(desc: str) -> int:
    """v53 — nombre de charges de l'objet : « il possède 5 charges » plutôt que la première mention (« dépenser
    2 charges pour… » qui la précède parfois)."""
    m = CHARGE_TOTAL.search(desc or "") or CHARGES.search(desc or "")
    return int(m.group(1)) if m else 0


LIST_DC = re.compile(r"sorts? suivants?[^:(]{0,60}?\((?:sauvegarde )?DD (?:de sauvegarde )?(?:des sorts )?(?:de )?(\d+)",
                     re.I)
GLOBAL_DC = re.compile(r"(?:sorts?|effets?)[^.]{0,60}?(?:ont|a|utilisent?) un DD (?:de sauvegarde )?(?:des sorts )?(?:de )?"
                       r"(\d+)|DD de sauvegarde (?:des sorts|de ces sorts|du sort) (?:de |est de |est )?(\d+)", re.I)


def item_spell_economy(desc: str, spell: str) -> str:
    """Action dépensée par CE sort : la mention la plus proche dans sa phrase. « » si la phrase n'en dit rien."""
    names = [norm(spell)] + [k for k, v in ITEM_SPELL_ALIASES.items() if v == spell]
    for sentence in re.split(r"(?<=[a-zé)])\.\s|\n|•", desc or ""):
        pos = min((i for i in (norm(sentence).find(n) for n in names) if i >= 0), default=-1)
        if pos < 0:
            continue
        hits = [(m.start() > pos, abs(m.start() - pos), kind) for kind, rx in ECONOMY_PATTERNS for m in rx.finditer(sentence)]
        if hits:
            return min(hits)[2]
    return ""


def item_spell_stats(desc: str, spell: str) -> Optional[dict]:
    """v53 — DD (et bonus d'attaque) fixes d'un sort lancé depuis un objet : « boule de feu (sauvegarde DD 15) »,
    « les sorts lancés à partir de l'anneau ont un DD de sauvegarde de 17 ». None si l'objet utilise le DD du
    personnage (« votre propre DD ») ou n'en indique aucun."""
    text = desc or ""
    dd = None
    names = [norm(spell)] + [k for k, v in ITEM_SPELL_ALIASES.items() if v == spell]   # « terreur » = Peur
    m = next((x for x in (re.search(re.escape(nm) + r"[^.;]{0,50}?\bdd (?:de sauvegarde )?(?:des sorts )?(?:de )?(\d+)",
                                    norm(text)) for nm in names) if x), None)
    lst = LIST_DC.search(text)
    if m:
        dd = int(m.group(1))
    elif lst:                                            # « l'un des sorts suivants (sauvegarde DD 18) : … »
        dd = int(lst.group(1))
    else:
        g = GLOBAL_DC.search(text)
        if g and not re.search(r"votre (?:propre )?DD", text, re.I):
            dd = int(g.group(1) or g.group(2))
    if dd is None:
        return None
    a = re.search(r"bonus d'attaque (?:de sort|avec un sort|des sorts|aux sorts) (?:de )?\+(\d+)|\+(\d+) au toucher",
                  text, re.I)
    return {"dd": dd, "attaque": int(a.group(1) or a.group(2)) if a else None, "mod": 0}
NO_TILE_TYPES = ("Potion", "Parchemin")
# v52 : recharge, destruction, charges multiples, éléments comptés (perles, haricots…)
RECHARGE = re.compile(r"(?:regagne|r[ée]cup[èe]re)\w*\s+(\d+d\d+(?:\s*\+\s*\d+)?|\d+|toutes)\s+(?:de\s+)?(?:ses\s+|les\s+)?"
                      r"charges?", re.I)
DESTROY = re.compile(r"derni[èe]re charge.{0,80}?d20.{0,40}?\b1\b,?\s*([^.]*)", re.I | re.S)
MULTI = re.compile(r"(?:1|une)\s+(?:ou plus|ou plusieurs)\s+(?:de\s+)?(?:ses\s+)?charges?", re.I)
ELEMENTS = re.compile(r"(\d+d\d+(?:\s*\+\s*\d+)?)\s+(perles?|haricots?|graines?|baies?|plumes?|fruits?|billes?)\b", re.I)
PER_ELEMENT = re.compile(r"augmente\w*\s+le niveau[^.]*pour chaque", re.I)
EXTRA_DAMAGE = re.compile(r"(\d+d\d+)\s+(?:points de )?d[ée]g[âa]ts\s+(?:de |d['’])?([a-zéèêàç]+)\s+suppl[ée]mentaires",
                          re.I)
CONDITIONAL_HINTS = ("quand vous frappez un", "quand vous frappez une", "lorsque vous touchez un", "lorsque vous touchez "
                     "une", "fielon", "mort-vivant", "mort vivant", "ennemi jure", "tant que", "en feu", "enflamm",
                     "dragon", "geant", "si la cible", "contre ", "morte-vivante", "a la place", "de telles creatures",
                     "vous pouvez", "moins de la moitie", "pouvez infliger")   # v53 : Vorpale, Brise-crépuscule…
AFTER_HINTS = re.compile(r"^[^.,;]{0,25}?(?:\bsi\b|aux creatures qui|contre les?\b|lorsque)")   # Déluge, Hache sanglante
# v53 : noms de sorts des textes d'objets (autres traductions) -> nom du grimoire
ITEM_SPELL_ALIASES = {
    "terreur": "Peur", "phare d'espoir": "Lueur d'espoir", "rayon d'affaiblissement": "Rayon affaiblissant",
    "trait guide": "Éclair traçant", "eclair en chaine": "Chaîne d'éclairs", "cabane de leomund": "Petite hutte de Léomund",
    "chien fidele de mordenkainen": "Chien de garde de Mordenkainen", "rayon prismatique": "Rayons prismatiques",
    "connaissance des legendes": "Mythes et légendes", "suggestion de masse": "Suggestion de groupe",
    "forteresse intellectuelle": "Forteresse d'intellect", "communication avec un autre plan":
    "Contact avec un autre plan", "allie extraplanaire": "Allié planaire", "cage d'ame": "Cage des âmes",
    "fascination": "Discours captivant", "ouverture": "Déblocage", "ecorce": "Peau d'écorce", "chute amortie": "Feuille morte",
    "comprehension des langages": "Compréhension des langues", "creation de nourriture et d'eau":
    "Création de nourriture et d'eau", "creation ou destruction d'eau": "Création ou destruction d'eau"}
AS_SPELL = re.compile(r"comme (?:une?|le sort)\s+([^,.;(]{3,40}?)\s+de niveau (\d)", re.I)


SYNONYMS = {"epee": ("epee", "rapiere", "cimeterre"), "hache": ("hache", "hachette")}
GENERAL = ("toute", "toutes", "legere intermediaire ou lourde", "")


def _apos(text: str) -> str:
    return (text or "").replace("’", "'")


def _clean(prec: str) -> str:
    """« toute épée qui inflige des dégâts tranchants » -> « epee »."""
    p = _apos(prec)
    p = re.split(r"\s+(?:qui|mais|infligeant|sauf)\b", p)[0]
    p = re.sub(r"^(?:toute|toutes|tout|n'importe quelle)\s+", "", p.strip())
    return "" if p in ("toutes", "toute", "arme", "armes") else p


def _match_names(pool: list[str], prec: str) -> list[str]:
    """Noms exacts d'abord (« épée longue »), sinon familles (« épée » -> épées, rapière, cimeterre)."""
    if not prec:
        return []
    out: list[str] = []
    for phrase in re.split(r"\s+(?:et|ou)\s+(?:toute\s+|tout\s+)?|,\s*", prec):
        phrase = phrase.strip()
        if not phrase:
            continue
        exact = [n for n in pool if _apos(norm(n)) == phrase]
        if exact:
            out += exact
            continue
        inside = [n for n in pool if re.search(r"\b" + re.escape(phrase) + r"$", _apos(norm(n)))]
        if inside:                                        # « cuir clouté » -> « Armure de cuir clouté »
            out += inside
            continue
        word = phrase.split(" ")[0].rstrip("s")
        keys = SYNONYMS.get(word, (word,))
        out += [n for n in pool if any(_apos(norm(n)).startswith(k) for k in keys)]
    return list(dict.fromkeys(out))


TEXT_BONUS = re.compile(r"\+(\d) (?:(?:aux|a vos) jets d['\u2019]attaque et (?:aux jets )?de degats|"
                        r"a l['\u2019]attaque et aux (?:jets de )?degats)")
NAMED_BONUS = {"marque-page": 3, "perceur": 1, "baton de l'oublie": 3}           # « cette dague +3 », « une épée courte +1 »


def text_weapon_bonus(item: dict) -> int:
    """v53 — bonus +N d'une arme nommée, lu dans son texte (« vous gagnez un bonus de +3 aux jets d'attaque et de
    dégâts effectués avec cette arme magique ») ; 0 s'il est sous condition (« tant que la tête radiante est
    active, … ») ou s'il n'y en a pas."""
    if norm((item or {}).get("nom", "")) in NAMED_BONUS:
        return NAMED_BONUS[norm(item["nom"])]
    for sentence in re.split(r"(?<=[.!?])\s+|\n", norm((item or {}).get("description", "") or "")):
        m = TEXT_BONUS.search(sentence)
        if m and not re.search(r"\b(?:tant que (?:la|le|l')|lorsque|quand|si |contre)\b", sentence[:m.start()]):
            return int(m.group(1))
    return 0



# v54 : dégâts supplémentaires mal lus dans le texte de l'objet -> décrits à la main (une case à cocher chacun)
# v77 : objets rangés parmi les bâtons, sceptres ou merveilles, mais qui se manient aussi comme une arme : {nom: arme de base}
WIELDED = {"baton de fletrissement": "Bâton de combat", "baton des forets": "Bâton de combat", "baton de surpuissance": "Bâton de combat",
           "baton de tonnerre et de foudre": "Bâton de combat", "baton percussif": "Bâton de combat", "baton du thaumaturge": "Bâton de combat",
           "baton de l'oublie": "Bâton de combat", "baton des collines enracinees": "Bâton de combat",
           "mortier et pilon de baba yaga": "Bâton de combat", "sceptre de puissance seigneuriale": "Masse d’armes",
           "baguette d'orcus": "Masse d’armes", "epee de kas": "Épée longue"}


def wielded_base(item: Optional[dict]) -> str:
    """Arme de base d'un objet de WIELDED (« » sinon ; un objet sur mesure garde ses propres champs)."""
    if not item or item.get("perso"):
        return ""
    return WIELDED.get(norm(item.get("nom", "")).replace("\u2019", "'"), "")


RIDER_OVERRIDES = {
    # vide : dés déjà proposés, avec leur coût, dans la fenêtre « Touché ! » (core/item_effects.AU_TOUCHER)
    **{n: [] for n in ("Bâton de flétrissement", "Bâton de surpuissance", "Bâton de tonnerre et de foudre", "Bâton percussif",
                       "Mortier et Pilon de Baba Yaga", "Sceptre de puissance seigneuriale")},
    "Baguette d'Orcus": [{"des": "2d12", "type": "nécrotiques"}],
    "Bâton de l'Oublié": [{"des": "3d6", "type": "nécrotiques"}],
    "Épée de Kas": [{"des": "2d10", "type": "tranchants", "condition": "cible", "note": "contre un mort-vivant"}],
    "Tueuse de dragons": [{"des": "3d6", "type": "", "condition": "cible", "note": "contre un dragon"}],
    "Tueuse de cadavres": [{"des": "1d8", "type": "", "condition": "cible", "note": "contre un mort-vivant"}],
    "Arme axiomatique": [{"des": "1d6", "type": "", "condition": "cible", "note": "contre une créature d'alignement chaotique"}],
    "Marteau de lancer nain": [{"des": "1d8", "type": "contondants", "condition": "cible", "note": "arme lancée — cible qui n'est pas un géant"},
                               {"des": "2d8", "type": "contondants", "condition": "cible",
                                "note": "arme lancée contre un géant — à la place du 1d8"}],
    "Déluge": [{"des": "1d8", "type": "contondants", "condition": "cible",
                "note": "arme lancée — cible qui n'est pas un géant"},
               {"des": "2d8", "type": "contondants", "condition": "cible",
                "note": "arme lancée contre un géant — à la place du 1d8"}],
}

# v54 : objets dont l'effet se tire sur une table d100 de leur description (une seule tuile, plus de sort au choix)
TABLE_ITEMS = {"Baguette des merveilles": {"dd": 15}, "Corne d'I'jin (baguette de prodiges)": {"dd": 15}}

class MagicGearMixin:
    """Mélangé à Engine."""

    # ------------------------------------------------------------------ nature de l'objet
    def magic_gear_kind(self, name_or_item) -> str:
        """« arme », « armure », « bouclier » ou « » (objet non lié à une arme / armure de base)."""
        item = self.magic_item(name_or_item) if isinstance(name_or_item, str) else name_or_item
        if not item:
            return ""
        kind, prec, n = norm(item.get("type", "")), norm(item.get("precision", "")), norm(item.get("nom", ""))
        if kind == "baton" and item.get("baton_arme"):     # v55 : bâton sur mesure = bâton de combat magique
            return "arme"
        if wielded_base(item):
            return "arme"
        if kind == "arme":
            if "munition" in prec or n.startswith("munition") or self.is_ammo_item(item):
                return ""
            return "arme"
        if kind == "armure":
            return "bouclier" if ("bouclier" in prec or n.startswith("bouclier")) else "armure"
        return ""

    def magic_gear_tier(self, item: dict, entry: Optional[dict] = None) -> int:
        """Bonus +X de l'objet : palier du nom (« Arme +2 »), bonus choisi (+1, +2 ou +3) ou bonus de CA indiqué."""
        if item.get("bonus_fixe"):                       # v52 : arme sur mesure
            return int(item["bonus_fixe"])
        m = GEAR_TIER.match(item.get("nom", ""))
        if m:
            return int(m.group(2))
        if item.get("variable") and entry:
            return int(entry.get("bonus") or 1)
        named = NAMED_TIER.search(item.get("nom", ""))    # v54 : « Reszur (dague +1) », « Bouclier +1 à pignon »
        if named and not item.get("variable"):
            return int(named.group(1))
        if self.magic_gear_kind(item) in ("armure", "bouclier"):
            if item.get("ca"):
                return int(item["ca"])                    # sinon le texte (Armure vivante), sauf « à la CA contre… »
            m = re.search(r"beneficiez d['\u2019]un bonus de \+(\d) a la (?:ca|classe d['\u2019]armure)\b(?! contre)",
                          norm(item.get("description", "") or ""))
            return int(m.group(1)) if m else 0
        return text_weapon_bonus(item)                   # v53 : Épée vorpale, Vengeresse sacrée… (+N du texte)

    def magic_base_options(self, name: str) -> list[str]:
        """Objets de base compatibles avec la précision du catalogue (« toute épée », « harnois », « intermédiaire ou
        lourde mais pas de peau »…) ; liste complète si la précision est générale ou non reconnue."""
        item = self.magic_item(name)
        kind = self.magic_gear_kind(item)
        if kind == "bouclier":
            return sorted(getattr(self.db, "shields", {}) or {"Bouclier": {}}, key=norm) or ["Bouclier"]
        if wielded_base(item):
            return [wielded_base(item)]
        prec = _clean(norm((item or {}).get("precision", "")))
        if kind == "arme" and norm(name).startswith("boomerang de tempete"):
            return ["Javeline"]                           # « toute créature maîtrisant le javelot maîtrise cette arme »
        if kind == "arme":
            pool = [n for n in self.db.weapons if n != "Mains nues"]
            hits = _match_names(pool, prec)
            if "tranchant" in norm((item or {}).get("precision", "")):
                hits = [n for n in hits if "tranch" in norm(self.db.weapons[n].get("type_degats", ""))]
            return sorted(hits or pool, key=norm)
        if kind == "armure":
            pool = [n for n in self.db.armors if n != "Aucune armure"]
            cats = {label for w, label in CATEGORY_WORDS.items() if w in prec}
            hits = [n for n in pool if self.db.armors[n].get("categorie") in cats] if cats else _match_names(pool, prec)
            excl = re.search(r"(?:sauf|pas de|pas d')\s*([a-z]+)", norm((item or {}).get("precision", "")))
            if excl:
                hits = [n for n in (hits or pool) if excl.group(1).rstrip("x") not in norm(n)]
            return sorted(hits or pool, key=norm)
        return []

    @staticmethod
    def _gear_display(item_name: str, base: str, tier: int) -> str:
        if GEAR_TIER.match(item_name) or "+1, +2 ou +3" in item_name:
            return "{} +{}".format(base, tier)
        return "{} ({})".format(item_name, base)

    def magic_display_name(self, entry: dict) -> str:
        """Nom affiché d'une entrée d'objet magique : « Épée à deux mains +2 », « Bouclier +2 »…"""
        name = entry.get("nom", "")
        state = self.evolution_state(entry)              # v54 : objet qui évolue — état affiché
        if entry.get("base"):
            item = self.entry_item(entry) or {"nom": name}
            return self._gear_display(name, entry["base"], self.magic_gear_tier(item, entry)) + (
                " · " + state if state else "") + (" · " + entry["resistance_choisie"] if entry.get("resistance_choisie") else "")
        name = name.replace("+1, +2 ou +3", "+{}".format(entry["bonus"])) if entry.get("bonus") else name
        detail = entry.get("resistance_choisie") or entry.get("palier") or entry.get("sort_tatouage") or state
        return name + (" ({})".format(detail) if detail else "")

    # ------------------------------------------------------------------ ajout
    def _new_uid(self) -> str:
        nums = [int(e["uid"][2:]) for e in self.ch.objets_magiques if str(e.get("uid", "")).startswith("mg")
                and e["uid"][2:].isdigit()]
        return "mg{}".format(max(nums, default=0) + 1)

    def add_magic_gear(self, name: str, base: str, bonus: int = 0) -> str:
        """Ajoute une arme / armure / un bouclier magique sur l'objet de base choisi. Renvoie le nom affiché."""
        item = self.magic_item(name)
        if not item or not self.magic_gear_kind(item) or base not in self.magic_base_options(name):
            return ""
        entry = {"nom": name, "base": base, "bonus": max(1, min(3, bonus)) if item.get("variable") else 0,
                 "uid": self._new_uid(), "equipe": False, "harmonise": False}
        self.ch.objets_magiques.append(entry)
        return self.magic_display_name(entry)

    def adopt_wielded(self) -> None:
        """Bâton des forêts, Épée de Kas… ajoutés avant de compter comme des armes : ils en deviennent une, prise en main quand elle est
        libre ou tient déjà la même arme ordinaire. Sinon l'objet reste simplement porté, jusqu'à ce qu'on l'équipe de nouveau."""
        for e in self.ch.objets_magiques:
            base = "" if e.get("base") else wielded_base(self.magic_item(e.get("nom", "")))
            main = self.ch.armes_cac[0] if self.ch.armes_cac else {}
            if not base or e.get("equipe") and (main.get("objet") or main.get("nom") not in ("", base)):
                continue
            e.update(base=base, uid=self._new_uid(), emplacement="main_principale" if e.get("equipe") else "")
            if e.get("equipe"):
                self._bind_slot("main_principale", e)

    # ------------------------------------------------------------------ équipement
    def gear_entry(self, uid: str) -> Optional[dict]:
        return next((e for e in self.ch.objets_magiques if e.get("uid") == uid and e.get("base")), None)

    def gear_effective_bonus(self, entry: dict) -> int:
        """Bonus appliqué : 0 si l'objet exige une harmonisation qui n'est pas faite."""
        item = self.entry_item(entry)
        if item.get("lien") and not entry.get("harmonise"):
            return 0
        return self.magic_gear_tier(item, entry)

    def gear_default_slot(self, entry: dict) -> str:
        kind = self.magic_gear_kind(entry.get("nom", ""))
        if kind == "armure":
            return "armure"
        if kind == "bouclier":
            return "main_secondaire"
        w = self.db.weapons.get(entry.get("base", ""), {})
        return "distance" if w.get("type") == "distance" else "main_principale"

    def equip_magic_gear(self, idx: int, slot: str = "") -> str:
        """Place l'arme / l'armure magique n° idx dans sa case ; bonus appliqué aussitôt. Renvoie le message."""
        if not 0 <= idx < len(self.ch.objets_magiques):
            return ""
        entry = self.ch.objets_magiques[idx]
        if not entry.get("base"):
            return ""
        slot = slot or self.gear_default_slot(entry)
        blocked = self.attune_blocked(idx, slot)         # v53 : objet lié = un emplacement d'harmonisation
        if blocked:
            return blocked
        msg = self.equip_slot(slot, {"nom": entry["base"], "kind": "objet"})
        if msg.startswith("Main secondaire indisponible"):
            return msg
        self._attune_now(entry)
        self._bind_slot(slot, entry)
        self.sync_magic_gear()
        return msg.replace(entry["base"], self.magic_display_name(entry), 1)

    def unequip_magic_gear(self, idx: int) -> None:
        if not 0 <= idx < len(self.ch.objets_magiques):
            return
        uid = self.ch.objets_magiques[idx].get("uid")
        for slot, holder in self._gear_slots():
            if holder.get(self._uid_key(slot)) == uid:
                self.unequip_slot(slot)
        self.sync_magic_gear()

    @staticmethod
    def _uid_key(slot: str) -> str:
        return "bouclier_objet" if slot == "main_secondaire_bouclier" else "objet"

    def _gear_slots(self) -> list[tuple[str, dict]]:
        """(case, dictionnaire porteur) : armes, armure, bouclier (clés propres au bouclier)."""
        ch = self.ch
        out = [("main_principale", ch.armes_cac[0])]
        if len(ch.armes_cac) > 1:
            out.append(("main_secondaire", ch.armes_cac[1]))
        out.append(("distance", ch.armes_distance[0]))
        out.append(("armure", ch.armure))
        out.append(("main_secondaire_bouclier", ch.armure))
        return out

    def _bind_slot(self, slot: str, entry: dict) -> None:
        ch = self.ch
        bonus, label = self.gear_effective_bonus(entry), self.magic_display_name(entry)
        if self.magic_gear_kind(entry["nom"]) == "bouclier":
            ch.armure.update(bouclier=True, bouclier_nom=entry["base"], bonus_bouclier=bonus,
                             bouclier_objet=entry["uid"], bouclier_affichage=label)
        elif slot == "armure":
            ch.armure.update(nom=entry["base"], bonus=bonus, objet=entry["uid"], affichage=label)
        else:
            holder = {"main_principale": ch.armes_cac[0], "distance": ch.armes_distance[0]}.get(slot)
            if holder is None and slot == "main_secondaire" and len(ch.armes_cac) > 1:
                holder = ch.armes_cac[1]
            if holder is not None:
                holder.update(nom=entry["base"], bonus=bonus, objet=entry["uid"], affichage=label)

    # ------------------------------------------------------------------ v53 : effets de l'arme sur un 20 naturel
    def _slot_magic(self, slot: Optional[dict]) -> tuple[Optional[dict], dict]:
        """(entrée, objet du catalogue) de l'arme magique tenue dans la case — (None, {}) si non harmonisée."""
        entry = self.gear_entry((slot or {}).get("objet", "")) if slot else None
        if entry is None:
            return None, {}
        item = self.entry_item(entry)
        if item.get("lien") and not entry.get("harmonise"):
            return None, {}
        return entry, item

    def item_crit_min(self, slot: Optional[dict]) -> int:
        """Critique dès 19 avec l'arme tenue (Lamelune, Épée de Kas, Ephixis…), 20 sinon."""
        _, item = self._slot_magic(slot)
        n = norm(item.get("description", "") or "")
        return 19 if re.search(r"(?:coup critique|plage de coup critique)[^.]{0,40}19 ou (?:un )?20|"
                               r"critique sur un (?:jet de d20 de )?19 ou", n) else 20

    def item_crit_options(self, slot: Optional[dict]) -> list[dict]:
        """Bonus d'un 20 naturel avec l'arme tenue, cochés d'office dans la fenêtre « touche ? » : dégâts fixes
        (Épée acérée +14, Arme vicieuse +7, Masse destructrice +7) et PV temporaires (Épée voleuse de vie : +10
        nécrotiques et autant de PV temporaires ; Cri du faucheur : 10 PV temporaires). Une condition sur la cible
        (« pas un artificiel ni un mort-vivant ») est rappelée : décochez si elle n'est pas remplie."""
        entry, item = self._slot_magic(slot)
        if entry is None:
            return []
        name, out = self.magic_display_name(entry), []
        w = self.db.weapons.get((slot or {}).get("nom", ""), {})
        for sentence in re.split(r"(?<=[.!?])\s+", item.get("description", "") or ""):
            n = norm(sentence)
            if not re.search(r"(?:obtenez|faites) (?:un|de nouveau un) 20", n) or "de nouveau" in n or \
                    "jet d'attaque" not in n:
                continue
            if re.search(r"contre un (?:geant|orc)|qui possede", n):  # Marteau de tonnerre, Fendeur d'orcs, Vorpale
                continue
            dmg = re.search(r"(\d+) degats (?:(\w+) )?supplementaires(?: du type (?:correspondant a|de) l'arme)?", n)
            temp = re.search(r"vous gagnez (\d+) points de vie temporaires", n)
            steal = "points de vie temporaires egal aux degats supplementaires" in norm(item.get("description", ""))
            cond = re.search(r"a condition qu'elle ne soit pas ([^.]+)", n)
            label = "{} — 20 naturel".format(name)
            if dmg:
                orig = re.search(r"\d+ d[ée]g[âa]ts ([^\W\d_]+) suppl", sentence)
                kind = orig.group(1) if orig and dmg.group(2) else (w.get("type_degats", "") or "").lower()
                amount = int(dmg.group(1))
                pv = amount if steal else 0
                text = "{} : {} dégâts {}{}".format(label, amount, kind, " et autant de PV temporaires" if pv else "")
                if cond:
                    text += " (si la cible n'est pas {})".format(cond.group(1).strip())
                out.append({"key": "crit:{}".format(len(out)), "label": text, "dice": str(amount), "cout": "",
                            "action": "", "niveau": 0, "coche": True, "pv_temp": pv})
            elif temp:
                out.append({"key": "crit:{}".format(len(out)), "label": "{} : {} PV temporaires".format(
                    label, temp.group(1)), "dice": "", "cout": "", "action": "", "niveau": 0, "coche": True,
                    "pv_temp": int(temp.group(1))})
        return out

    # ------------------------------------------------------------------ v52 : dégâts supplémentaires des armes
    def item_damage_riders(self, slot: dict) -> tuple[list, list]:
        """Dégâts supplémentaires de l'arme magique tenue : ([(libellé, dés, type)] toujours appliqués,
        [(libellé, dés, type)] à cocher avant le jet — créature visée, arme activée…).
        Armes sur mesure : champ `degats_sup` ; armes officielles : « 2d6 dégâts de feu supplémentaires »."""
        always, conditional = self.pact_damage_riders(slot) if slot else ([], [])   # v53 : Buveuse de vie
        entry = self.gear_entry((slot or {}).get("objet", "")) if slot else None
        if entry is None:
            return always, conditional
        item = self.entry_item(entry)
        if item.get("lien") and not entry.get("harmonise"):
            return always, conditional                    # pas harmonisée : aucun pouvoir
        name = self.magic_display_name(entry)
        from .item_passives import BREATH_ARMS, is_breath_arm
        if is_breath_arm(item):                           # v77 : souffle du dragon choisi à l'ajout, dés selon l'état
            steps = BREATH_ARMS[norm(item["nom"]).replace("\u2019", "'")]
            dice, kind = steps[min(max(self.evolution_index(entry), 0), len(steps) - 1)], entry.get("resistance_choisie") or ""
            if dice:
                always.append(("{} : +{} {}".format(name, dice, kind or "(type du souffle)"), dice, kind))
            return always, conditional
        extra = item.get("degats_sup") or RIDER_OVERRIDES.get(item.get("nom", ""))   # v54 : textes à corriger
        for d in extra or []:
            dice, dtype = str(d.get("des", "")).strip(), str(d.get("type", "")).strip()
            if not re.fullmatch(r"\d*d\d+(?:\s*\+\s*\d+)?", dice):
                continue
            cond = d.get("condition", "toujours")
            label = "{} : +{} {}".format(name, dice, dtype).strip()
            if cond != "toujours":
                label += " ({})".format(d.get("note") or ("créature visée" if cond == "cible" else "arme activée"))
            (always if cond == "toujours" else conditional).append((label, dice, dtype))
        if extra or item.get("nom", "") in RIDER_OVERRIDES:
            return always, conditional
        desc = item.get("description", "") or ""
        for sentence in re.split(r"(?<=[.!?])\s+", desc):
            for m in EXTRA_DAMAGE.finditer(sentence):
                dice = m.group(1)
                from . import dice as D
                dtype = D.damage_type_in(m.group(2)) or m.group(2)
                n = norm(sentence[:m.start()])
                after = bool(AFTER_HINTS.search(norm(sentence[m.end():])))
                table = bool(re.match(r"\s*\d+\s*[-–]\s*\d+\s", sentence))   # ligne d'une table de propriétés
                cond = any(h in n for h in CONDITIONAL_HINTS) or after or table
                label = "{} : +{} {}".format(name, dice, dtype)
                if cond:
                    hint = re.sub(r"\s+", " ", sentence[m.end():] if after else sentence[:m.start()]).strip(" ,.")
                    if table:
                        hint = "propriété aléatoire " + hint.split()[0]
                    label += " ({})".format(hint[:70] + ("…" if len(hint) > 70 else ""))
                (conditional if cond else always).append((label, dice, dtype))
        return always, conditional

    def sync_magic_gear(self) -> None:
        """Cohérence cases <-> objets : lien rompu si l'objet a disparu ou si la case a changé d'objet ; bonus et
        nom affiché recalculés (harmonisation) ; « équipé » des objets liés = présent dans une case."""
        ch = self.ch
        for e in ch.objets_magiques:                      # anciennes sauvegardes : uid manquant
            if e.get("base") and not e.get("uid"):
                e["uid"] = self._new_uid()
        worn: dict[str, str] = {}
        for slot, holder in self._gear_slots():
            key = self._uid_key(slot)
            uid = holder.get(key)
            if not uid:
                continue
            entry = self.gear_entry(uid)
            base_key = "bouclier_nom" if key == "bouclier_objet" else "nom"
            still = entry is not None and holder.get(base_key) == entry["base"] and \
                (key != "bouclier_objet" or holder.get("bouclier"))
            if not still:
                holder.pop(key, None)
                if key == "bouclier_objet":
                    holder.pop("bouclier_affichage", None)
                    holder["bonus_bouclier"] = 0
                else:
                    holder.pop("affichage", None)
                    holder["bonus"] = 0
                continue
            bonus = self.gear_effective_bonus(entry)
            if key == "bouclier_objet":
                holder["bonus_bouclier"], holder["bouclier_affichage"] = bonus, self.magic_display_name(entry)
            else:
                holder["bonus"], holder["affichage"] = bonus, self.magic_display_name(entry)
            worn[uid] = "main_secondaire" if key == "bouclier_objet" else slot
        for e in ch.objets_magiques:
            if e.get("base"):
                e["equipe"] = e.get("uid") in worn
                e["emplacement"] = worn.get(e.get("uid"), "")

    def release_magic_gear(self, idx: int) -> None:
        """Avant de retirer un objet lié : sa case est vidée."""
        if 0 <= idx < len(self.ch.objets_magiques) and self.ch.objets_magiques[idx].get("base"):
            self.unequip_magic_gear(idx)

    def gear_candidates(self, slot: str) -> list[dict]:
        """Armes / armures magiques de l'inventaire pour une case du mannequin (choix « magique_arme »)."""
        out = []
        for i, e in enumerate(self.ch.objets_magiques):
            if not e.get("base"):
                continue
            kind = self.magic_gear_kind(e["nom"])
            w = self.db.weapons.get(e["base"], {})
            ok = (slot == "armure" and kind == "armure") or (slot == "main_secondaire" and kind == "bouclier") or \
                (kind == "arme" and ((slot == "main_principale" and w.get("type") == "cac") or
                                     (slot == "distance" and w.get("type") == "distance") or
                                     (slot == "main_secondaire" and w.get("type") == "cac" and
                                      any(norm(p) == "legere" for p in w.get("proprietes", [])))))
            if ok:
                out.append({"nom": self.magic_display_name(e), "kind": "magique_arme", "index": i,
                            "equipe": e.get("emplacement") == slot or (slot == "main_secondaire" and
                                                                      e.get("emplacement") == "main_secondaire")})
        return out

    # ------------------------------------------------------------------ capacités activables (tuiles)
    def magic_item_powers(self) -> list[dict]:
        """Capacités activables des objets actifs : [{id, entree, objet, nom, type, sort, charges, cout, description}]."""
        out = []
        for i, e in enumerate(self.ch.objets_magiques):
            item = self.entry_item(e)
            if not item or item.get("type") in NO_TILE_TYPES or self.is_ammo_item(item):
                continue
            if not e.get("equipe") or (item.get("lien") and not e.get("harmonise")):
                continue
            if e.get("detruit") or e.get("epuise"):      # v52 : objet détruit ou épuisé : plus de tuile
                continue
            desc = item.get("description", "") or ""
            special = self.tattoo_powers(i, e, self.magic_display_name(e), desc)   # v53 : tatouages, règles exactes
            if special is not None:
                out += special
                continue
            hits = [(m.start(), k) for k, rx in ECONOMY_PATTERNS for m in [rx.search(desc)] if m]
            economy = min(hits)[1] if hits else ""         # la première mention de l'économie d'action
            charges = CHARGES_NORM.get(norm(item.get("nom", ""))) or item_charge_total(desc)   # v53 : « possède 5 charges » avant « dépenser 2 charges »
            rules = self.item_rules(item)
            if rules["elements"] and e.get("elements") is not None:   # v52 : perles… comptées comme des charges
                charges = int(e["elements"])
            spells = self._item_spells(desc)
            lost = RETIRE_NORM.get(norm(item.get("nom", "")))   # v77 : sorts cités mais pas lancés par l'objet
            if lost:
                spells = [sp for sp in spells if norm(sp["nom"]) not in lost and "*" not in lost]
            for name, level in added_spells(item):       # v77 : instruments de barde et sorts que la lecture ne voit pas
                sp = self.db.find_spell(ITEM_SPELL_ALIASES.get(norm(name)) or name)
                if sp and sp["nom"] not in {x["nom"] for x in spells}:
                    spells.append(dict(sp, item_niveau=level) if level else sp)
            if item.get("sort_perso"):                   # v52 : objet sur mesure — sort choisi dans la liste
                sp = self.db.find_spell(item["sort_perso"])
                spells = [sp] if sp else []
                charges = int(item.get("charges") or 0)
                economy = ""
            label = self.magic_display_name(e)
            key = e.get("uid") or "i{}".format(i)
            exact = self.exact_item_powers(i, e, item, label, charges, rules)   # v77 : effets exacts (item_effects.py)
            if exact is not None:
                out += exact
            if not (economy or charges or spells):
                continue
            kind = economy or "Action"
            extra = {"multi": rules["multi"], "elements": rules["elements"][1] if rules["elements"] else "",
                     "destruction": rules["destroy"]}
            if item.get("nom") in TABLE_ITEMS:            # v54 : effet tiré au hasard (Baguette des merveilles)
                out.append(dict({"id": "objet:{}:table".format(key), "entree": i, "objet": label,
                                 "nom": "{} — d100".format(label), "type": kind, "sort": "", "charges": charges,
                                 "cout": 1 if charges else 0, "description": desc, "table": True}, **extra))
                continue
            if not spells and exact is None:              # objet à sorts : une tuile par sort suffit
                out.append(dict({"id": "objet:{}:effet".format(key), "entree": i, "objet": label,
                                 "nom": "Utiliser — " + label, "type": kind, "sort": "", "charges": charges,
                                 "cout": 1 if charges else 0, "description": desc}, **extra))
            for sp in spells:
                cost = (1 if charges else 0) if item.get("sort_perso") else \
                    (self._spell_charge_cost(desc, sp["nom"]) if charges else 0)
                limit = {} if item.get("sort_perso") else spell_limit(item, sp["nom"])
                rule = LIMITES_NORM.get(norm(item.get("nom", "")))
                if isinstance(rule, dict) and rule.get(norm(sp["nom"])):   # une fois par jour ou à volonté : pas de charge
                    cost = 0
                if norm(item.get("nom", "")) == "heaume scintillant" and sp["nom"] in GEMMES:
                    limit["gemme"] = GEMMES[sp["nom"]]
                if norm(item.get("nom", "")) == "collier de perles de priere":   # une perle par sort, rendue à l'aube
                    limit.update(multi=False, elements="")
                out.append(dict({"id": "objet:{}:sort:{}".format(key, sp["nom"]), "entree": i, "objet": label,
                                 "nom": "{} — {}".format(sp["nom"], label), "type": item_spell_economy(desc, sp["nom"]) or self._spell_economy_label(sp), "sort": sp["nom"],
                                 "niveau": int(sp.get("item_niveau") or sp.get("niveau") or 0),
                                 "charges": charges if cost else 0, "cout": cost, "description": desc,
                                 "stats": item_spell_stats(desc, sp["nom"])}, **dict(extra, **dict(self._spell_scaling(desc, sp["nom"]), **limit),
                                     **FORCE_NORM.get((norm(item.get("nom", "")), norm(sp["nom"])), {}),
                                     **FORCE_NORM.get((norm(item.get("nom", "")), "*"), {}),
                                     **({"type": "Action"} if INSTRUMENTS_BARDE.search(desc) else {}))))
        return out

    def _item_spells(self, desc: str) -> list[dict]:
        """Sorts lancés par l'objet : « lancer le sort boule de feu », « l'un des sorts suivants : a (1 charge), b… »."""
        found, seen = [], set()

        def add(text: str, all_names: bool = False) -> None:
            """Plus long nom de sort reconnu en tête ; `all_names` : continue sur la suite (« a et b »,
            « détection du mal et du bien » reste un seul sort)."""
            words = re.sub(r"\(.*?\)", "", text).strip(" .;:•-").split()
            while words:
                for n in range(min(7, len(words)), 0, -1):
                    cand = " ".join(words[:n]).strip(" .;:•-")
                    alias = ITEM_SPELL_ALIASES.get(norm(cand))
                    sp = self.db.find_spell(alias or cand) if len(cand) >= 4 else None
                    if sp:
                        if sp["nom"] not in seen:
                            seen.add(sp["nom"])
                            found.append(sp)
                        words = words[n:]
                        break
                else:
                    if not all_names:
                        return
                    words = words[1:]
                if not all_names:
                    return
                while words and norm(words[0]) in ("et", "ou", "de", "le", "la"):
                    words = words[1:]
        for m in re.finditer(r"sorts? suivants?[^:]*:\s*([^.]+)", desc, re.I):
            for part in re.split(r",|;|•|\n", re.sub(r"\([^)]*\)", "", m.group(1))):   # « a ou b » : add()
                add(part, True)
        for m in re.finditer(r"(?:le sort|lancer|lancez)\s+(?:le sort\s+)?([^,.;(]{3,60})", desc, re.I):
            add(m.group(1))
        for m in AS_SPELL.finditer(desc):                 # v52 : « explose comme une boule de feu de niveau 3 »
            before = len(found)
            add(m.group(1))
            if len(found) > before:
                found[-1] = dict(found[-1], item_niveau=int(m.group(2)))
        return found[:40]

    @staticmethod
    def _spell_charge_cost(desc: str, spell: str) -> int:
        if re.search(r"sans (?:utiliser|d[ée]penser)(?: de| aucune) charges? *:[^.]*?" + re.escape(spell) + r"|" + re.escape(spell) +
                     r"[^.,;:()]{0,40}? sans (?:utiliser|d[ée]penser)(?: de| aucune) charge", desc, re.I):
            return 0                                      # « … depuis l'orbe sans utiliser de charge »
        m = re.search(re.escape(spell) + r"[^.;,()]{0,40}?\([^()]*?(\d+)\s+(?:de\s+)?charges?", desc, re.I)
        if m:
            return int(m.group(1))
        m = re.search(r"d[ée]penser?\s+(?:de\s+)?(\d+)\s+(?:ou plus\s+|ou plusieurs\s+)?(?:de\s+)?(?:ses\s+)?charges?",
                      desc, re.I)
        return int(m.group(1)) if m else 1

    @staticmethod
    def _spell_scaling(desc: str, spell: str) -> dict:
        """Coût écrit à côté du sort : fixe (« mur de feu (4 charges) »), donc sans surclassement, ou « 1 charge par niveau d'emplacement,
        jusqu'au niveau 4 ». {} si le texte n'en écrit pas (baguettes : une charge de plus = un niveau de plus)."""
        m = re.search(re.escape(spell) + r"[^.;,()]{0,40}?\(([^()]*?\d+\s+(?:de\s+)?charges?[^()]*)\)", desc, re.I)
        if not m:
            return {}
        if not re.search(r"par niveau|ou plus", norm(m.group(1))):
            level = re.search(r"niveau (\d)", norm(m.group(1)))   # « boule de feu (emplacement de sort niveau 5, 5 charges) »
            return dict({"multi": False}, **({"niveau": int(level.group(1))} if level else {}))
        top = re.search(r"jusqu'au niveau (\d)", norm(m.group(1)).replace("\u2019", "'"))
        return {"max": int(top.group(1))} if top else {}

    @staticmethod
    def _spell_economy_label(spell: dict) -> str:
        t = norm(spell.get("temps", ""))
        return "Réaction" if "reaction" in t else "Action bonus" if "bonus" in t else "Action"

    def item_charges_left(self, entry: dict, total: int) -> int:
        return max(0, int(total) - int(entry.get("charges_utilisees", 0)))

    # ------------------------------------------------------------------ v52 : règles de charges de l'objet
    def item_rules(self, item: dict) -> dict:
        """{recharge: formule | "toutes" | None, destroy, multi, elements: (formule, nom) | None}."""
        desc = (item or {}).get("description", "") or ""
        m = RECHARGE.search(desc) or re.search(r"(\d+d\d+) étoiles prélevées réapparaissent", desc)
        el = ELEMENTS.search(desc)
        elements = (el.group(1).replace(" ", ""), el.group(2).lower()) if el and not CHARGES.search(desc) else None
        d = DESTROY.search(desc)
        consequence = d.group(1).strip() if d else ""
        no_recharge = not m and not re.search(r"aube|repos (?:long|court)|recharg|r[ée]cup[èe]r|regagn|chaque jour|"
                                              r"par jour|minuit|cr[ée]puscule|coucher du soleil", desc, re.I)
        return {"recharge": (m.group(1).replace(" ", "") if m else None), "destroy": bool(d),
                "sans_recharge": no_recharge,             # v53 : Gemme d'illumination, Scarabée, talismans
                "consequence": consequence,
                "detruit": bool(d) and bool(re.search(r"d[ée]trui|perdu|cendre|poussi[èe]re|non magique", consequence)),
                "multi": bool(MULTI.search(desc)) or bool(elements and PER_ELEMENT.search(desc)),
                "elements": elements}

    def item_count_choice(self, power_id: str) -> Optional[dict]:
        """Nombre de charges / d'éléments à demander avant d'utiliser la tuile : {min, max, nom} ; None sinon."""
        p = next((x for x in self.magic_item_powers() if x["id"] == power_id), None)
        if p is None or not p.get("charges") or not (p.get("multi") or p.get("elements")):
            return None
        left = self.item_charges_left(self.ch.objets_magiques[p["entree"]], p["charges"])
        if left < max(1, p["cout"]):
            return None
        top = min(left, p["max"]) if p.get("max") else left
        return {"min": max(1, p["cout"]), "max": top, "nom": p.get("elements") or "charges", "objet": p["objet"]}

    def set_item_elements(self, index: int, count: int) -> None:
        entry = self.ch.objets_magiques[index]
        entry["elements"] = max(0, int(count))
        entry.pop("charges_utilisees", None)
        entry.pop("epuise", None)

    @staticmethod
    def item_table_rows(desc: str) -> list[tuple[int, int, str]]:
        """Table d100 d'une description : lignes « 01-05 » / « 98-00 » suivies de leur texte -> [(min, max, texte)]."""
        rows, lines = [], [x.strip() for x in (desc or "").splitlines()]
        for i, line in enumerate(lines[:-1]):
            m = re.fullmatch(r"(\d{2,3})(?:\s*[-–]\s*(\d{2,3}))?", line)
            if m:
                lo = int(m.group(1)) or 100
                hi = int(m.group(2)) if m.group(2) else lo
                hi = 100 if hi == 0 else hi
                rows.append((lo, hi, lines[i + 1]))
        return rows

    def item_table_roll(self, desc: str, rng=None, roll: int = 0) -> dict:
        """Tire le d100 (ou applique `roll`) : {d100, texte, sort} — `sort` si la ligne fait lancer un sort."""
        import random as _r
        roll = int(roll) or (rng or _r).randint(1, 100)
        text = next((t for lo, hi, t in self.item_table_rows(desc) if lo <= roll <= hi), "voir la table de l'objet")
        m = re.match(r"vous lancez le sort ([^.]+?)(?: sur [^.]*)?\.", text, re.I)
        sp = self.db.find_spell(m.group(1).strip()) if m else None
        return {"d100": roll, "texte": text, "sort": sp["nom"] if sp else ""}

    def use_item_power(self, power_id: str, count: int = 0, rng=None) -> dict:
        """Décompte les charges de la capacité ; renvoie {ok, message, sort, niveau, description, objet, destruction}.
        `count` : charges (baguette qui surclasse) ou éléments (perles) dépensés, au moins le coût de base."""
        p = next((x for x in self.magic_item_powers() if x["id"] == power_id), None)
        if p is None:
            return {"ok": False, "message": "Capacité d'objet indisponible."}
        entry = self.ch.objets_magiques[p["entree"]]
        spent = max(int(count or 0), p["cout"]) if (p.get("multi") or p.get("elements")) else p["cout"]
        if p.get("max"):
            spent = min(spent, p["max"])
        why = self.item_power_refusal(p)
        if why:
            return {"ok": False, "message": "{} — {}".format(p["nom"], why)}
        level = p.get("niveau", 0)
        if p["cout"]:
            left = self.item_charges_left(entry, p["charges"])
            if left < spent:
                return {"ok": False, "message": "{} : plus assez de {} ({} / {}).".format(
                    p["objet"], p.get("elements") or "charges", left, p["charges"])}
            entry["charges_utilisees"] = int(entry.get("charges_utilisees", 0)) + spent
            if p.get("multi") and level:
                level += spent - p["cout"]
        left = self.item_charges_left(entry, p["charges"]) if p["charges"] else None
        word = p.get("elements") or "charges"
        msg = "[Objet Magique : {}] {}{}{}.".format(p["objet"], p["sort"] or (p.get("regle") or {}).get("nom") or "capacité utilisée",
                                                    " (niveau {})".format(level) if p["sort"] and spent > 1 else "",
                                                    " — {} : {} / {}".format(word, left, p["charges"])
                                                    if left is not None else "")
        destroy = False
        if left == 0 and p.get("elements"):
            entry["epuise"] = True
            msg += " L'objet est épuisé."
        elif left == 0 and p.get("destruction"):
            destroy = True
            msg += " Dernière charge : lancez le d20 (sur un 1, l'objet est détruit)."
        if p.get("gemme"):                               # Heaume scintillant : la gemme est détruite
            name = p["gemme"][0]
            gems = dict(entry.get("gemmes") or {n: roll_dice(f) for n, f in GEMMES.values()})
            gems[name] = max(0, gems[name] - 1)
            entry["gemmes"] = gems
            msg += " Une gemme est détruite, il reste : {} {}.".format(gems[name], name)
        if left == 0 and p["objet"] and norm(entry.get("nom", "")) == norm("Charme de Botte-de-paille"):
            p["consomme"] = True
        price = self.vecna_price(entry, p)
        msg += price
        extra = {}
        if p.get("aube"):                                # v77 : utilisations par jour (« plus avant l'aube »)
            self.spend_item_use(entry, p["usage"])
        if p.get("rend"):
            msg += self.give_back(p["rend"])
        if p.get("regle"):
            extra["regle"] = self.spent_rule(p, spent)
        if p.get("table"):                               # v54 : d100 sur la table de l'objet
            row = self.item_table_roll(p["description"], rng)
            msg += " d100 = {} : {}".format(row["d100"], row["texte"])
            extra["table"] = row
            if row.get("sort"):
                sp = self.db.find_spell(row["sort"]) or {}
                extra.update(stats={"dd": TABLE_ITEMS.get(self.magic_item(entry.get("nom", "")).get("nom", ""), {})
                                    .get("dd", 15)})
                return dict({"ok": True, "message": msg, "sort": sp.get("nom", row["sort"]),
                             "niveau": int(sp.get("niveau") or 0), "description": p["description"],
                             "objet": p["objet"], "destruction": destroy, "entree": p["entree"]}, **extra)
        if p.get("effet"):                               # v53 : état appliqué (Maillet occulte, forme fantomatique)
            self.add_effect(p["effet"])
            msg += " État « {} » actif.".format(__import__("core.effects", fromlist=["EFFECTS"]).EFFECTS.get(
                p["effet"], {}).get("nom", p["effet"]))
        if p.get("degats"):                              # v53 : dégâts de la capacité (Vrilles agrippantes)
            extra.update(degats=p["degats"], type_degats=p.get("type_degats", ""), dd=p.get("dd", ""))
        if p.get("stats"):                               # v53 : sort à DD / attaque fixes (Tatouage sortilège)
            extra["stats"] = p["stats"]
        if p.get("consomme"):                            # le tatouage disparaît une fois le sort lancé
            self.remove_magic_item(p["entree"])
            msg += " L'objet disparaît."
        if price:
            extra["rappel"] = price
        return dict({"ok": True, "message": msg, "sort": p["sort"], "niveau": level, "description": p["description"],
                     "objet": p["objet"], "destruction": destroy, "entree": p["entree"]}, **extra)

    def resolve_item_destruction(self, index: int, roll: int) -> str:
        entry = self.ch.objets_magiques[index]
        name = self.magic_display_name(entry)
        rules = self.item_rules(self.entry_item(entry))
        if int(roll) == 1:
            if not rules.get("detruit"):                 # « se transforme en… » : le MJ applique le texte
                return "d20 = 1 : {} — {}.".format(name, rules.get("consequence") or "voir la description")
            entry["detruit"] = True
            entry["equipe"] = False
            return "d20 = 1 : {} est détruit ({}).".format(name, rules.get("consequence", "")).replace(" ()", "")
        return "d20 = {} : {} tient bon.".format(roll, name)

    def item_state_label(self, entry: dict) -> str:
        return "💥 Détruit" if entry.get("detruit") else "Épuisé" if entry.get("epuise") else ""

    def pending_recharges(self) -> list[tuple[int, str, str]]:
        """Objets à recharger au repos long avec une formule de dés : [(indice, nom, formule)]."""
        out = []
        for i, e in enumerate(self.ch.objets_magiques):
            if not int(e.get("charges_utilisees", 0)) or e.get("detruit") or e.get("elements") is not None:
                continue
            formula = self.item_rules(self.entry_item(e))["recharge"]
            if formula and "d" in formula:
                out.append((i, self.magic_display_name(e), formula))
        return out

    def recharge_magic_items(self, rolls: Optional[dict] = None, rng=None) -> list[str]:
        """Repos long (« à l'aube ») : formule de recharge de l'objet (dés), sinon toutes les charges.
        Les objets à éléments comptés (perles) ne se rechargent pas. `rolls` : {indice: total} lancés par l'interface."""
        import random as _random
        from . import dice as D
        rng = rng or _random
        rolls = rolls or {}
        msgs = []
        for i, e in enumerate(self.ch.objets_magiques):
            e.pop("usages", None)                        # v77 : « une fois par aube »
            if e.get("attente"):                         # Souhait de Vecna : 30 jours, un par repos long
                e["attente"] = int(e["attente"]) - 1
                if e["attente"] <= 0:
                    e.pop("attente")
            if norm(e.get("nom", "")) == "collier de perles de priere":
                e.pop("charges_utilisees", None)         # chaque perle resservira « à la prochaine aube »
            used = int(e.get("charges_utilisees", 0))
            if not used or e.get("detruit") or e.get("elements") is not None:
                continue
            rules = self.item_rules(self.entry_item(e))
            formula = rules["recharge"]
            if rules.get("sans_recharge"):
                continue                                  # charges perdues pour de bon (le texte n'en rend pas)
            if formula and "d" in formula:
                if i in rolls:
                    gain = int(rolls[i])
                else:
                    dice, flat = D.parse_damage(formula)
                    gain = flat + sum(s * sum(rng.randint(1, f) for _ in range(n)) for s, n, f in dice)
                e["charges_utilisees"] = max(0, used - gain)
                msgs.append("{} : +{} charge(s) ({})".format(self.magic_display_name(e), min(gain, used), formula))
            elif formula and formula.isdigit():
                e["charges_utilisees"] = max(0, used - int(formula))
            else:
                e.pop("charges_utilisees", None)
            if not e.get("charges_utilisees"):
                e.pop("charges_utilisees", None)
        return msgs
