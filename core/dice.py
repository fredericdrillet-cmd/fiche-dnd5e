"""
Jets de d20 (tests de caractéristique, compétences, jets de sauvegarde, attaques d'arme et de sort) — logique pure.

Un jet est décrit par un RollSpec : titre, liste de termes (« +3 (Modificateur de Force) », « +1d4 (Bénédiction) »)
et mode (normal / avantage / désavantage / échec automatique) avec ses sources. `roll_d20()` effectue le tirage ;
l'interface (ui/dice_dialog.py) se charge de l'animation et de l'application séquentielle des bonus.

Règles 5e appliquées : avantage = 2d20 on garde le plus haut, désavantage = le plus bas, les deux s'annulent ;
le code couleur critique (20 naturel vert, 1 naturel rouge) porte uniquement sur le résultat brut du d20.
"""
from __future__ import annotations

import random
import re
from dataclasses import dataclass, field


@dataclass
class Term:
    label: str              # « Modificateur de Force », « Bénédiction »...
    value: int = 0          # bonus fixe
    dice: str = ""          # dé ajouté : « +1d4 » / « -1d4 »

    def text(self) -> str:
        if self.dice:
            return "{} ({})".format(self.dice, self.label)
        return "{:+d} ({})".format(self.value, self.label)


@dataclass
class RollSpec:
    title: str
    kind: str = "test"                                   # test | competence | sauvegarde | attaque | sort
    terms: list[Term] = field(default_factory=list)
    mode: str = ""                                       # "" | avantage | désavantage | échec
    avantage: list[str] = field(default_factory=list)    # sources
    desavantage: list[str] = field(default_factory=list)
    echec: list[str] = field(default_factory=list)
    note: str = ""                                       # ex. « Dégâts en cas de réussite : 1d8+3 tranchants »
    crit_min: int = 20                                   # v52 : critique dès 19 ou 18 (Champion)
    d20_min: int = 1                                     # v52 : Talent fiable (d20 de 9 ou moins = 10)
    total_min: int = 0                                   # v52 : Puissance indomptable (total au moins la Force)
    floor_label: str = ""                                # source du plancher (affichée)
    reroll_ones: str = ""                                # v52 : Chanceux du Halfelin (relance des 1 naturels)
    luck_dice: list[int] = field(default_factory=list)   # v52 : don Chanceux 2014 (d20 déjà lancés, + 1)
    luck_label: str = "Chanceux"                       # v54 : ou « Fragment de possibilité »
    third_die: str = ""                       # v72 : Précision elfique — un d20 de plus avec l'avantage, le meilleur est gardé
    ability: str = ""                                    # v53 : caractéristique du jet (avantages sous condition)
    skill: str = ""                                      # v53 : compétence du jet
    forced_d20: int = 0                                  # v53 : Présage (dé gardé à la place du d20)
    entity: bool = False                                 # v54 : jet d'une créature (monture, familier…), pas du héros

    @property
    def flat(self) -> int:
        return sum(t.value for t in self.terms if not t.dice)

    def mode_lines(self) -> list[str]:
        out = []
        if self.avantage:
            out.append("Avantage — " + ", ".join(self.avantage))
        if self.desavantage:
            out.append("Désavantage — " + ", ".join(self.desavantage))
        if self.avantage and self.desavantage:
            out.append("Avantage et désavantage s'annulent : un seul d20.")
        if self.echec:
            out.append("Échec automatique — " + ", ".join(self.echec))
        return out


@dataclass
class RollResult:
    d20s: list[int]                  # 1 ou 2 dés lancés
    natural: int                     # dé retenu (résultat brut)
    term_values: list[int]           # valeur de chaque terme (dés de bonus lancés)
    total: int
    critical: str                    # "succes" (20 naturel) | "echec" (1 naturel) | ""
    auto_fail: bool = False
    adjust: str = ""                 # v52 : plancher appliqué (« Talent fiable : 4 → 10 »)


def roll_die_expr(expr: str, rng) -> int:
    """« +1d4 » -> +x ; « -1d6 » -> -x ; « 2d8 » -> somme."""
    m = re.fullmatch(r"([+-]?)(\d*)d(\d+)", expr.replace(" ", ""))
    if not m:
        return 0
    sign = -1 if m.group(1) == "-" else 1
    n = int(m.group(2) or 1)
    return sign * sum(rng.randint(1, int(m.group(3))) for _ in range(n))


def roll_d20(spec: RollSpec, rng=None) -> RollResult:
    rng = rng or random
    mode = spec.mode
    count = 2 if mode in ("avantage", "désavantage") else 1
    luck = list(getattr(spec, "luck_dice", []) or [])
    forced = int(getattr(spec, "forced_d20", 0) or 0)
    if forced:                                       # v53 : Présage — le d20 est remplacé par un dé gardé
        d20s, natural, luck = [forced], forced, []
    elif luck:                                         # don Chanceux 2014 : un d20 de plus, on garde le meilleur
        d20s = luck + [rng.randint(1, 20)]
        natural = max(d20s)
    else:
        if mode == "avantage" and getattr(spec, "third_die", ""):
            count = 3
        d20s = [rng.randint(1, 20) for _ in range(count)]
        natural = max(d20s) if mode == "avantage" else min(d20s) if mode == "désavantage" else d20s[0]
    lucky_note = ""
    if getattr(spec, "reroll_ones", "") and natural == 1 and not luck and not forced:   # Chanceux (halfelin)
        i = d20s.index(1) if mode != "avantage" else len(d20s) - 1 - d20s[::-1].index(1)
        d20s[i] = rng.randint(1, 20)
        natural = max(d20s) if mode == "avantage" else min(d20s) if mode == "désavantage" else d20s[0]
        lucky_note = "{} : 1 relancé → {}".format(spec.reroll_ones, d20s[i])
    values = [roll_die_expr(t.dice, rng) if t.dice else t.value for t in spec.terms]
    used = max(natural, getattr(spec, "d20_min", 1))
    total = used + sum(values)
    adjust = ""
    if used != natural:
        adjust = "{} : d20 {} → {}".format(spec.floor_label or "Plancher", natural, used)
    floor = getattr(spec, "total_min", 0)
    if floor and total < floor:
        adjust = "{} : total {} → {}".format(spec.floor_label or "Plancher", total, floor)
        total = floor
    crit = "succes" if natural >= getattr(spec, "crit_min", 20) else "echec" if natural == 1 else ""
    if len(d20s) == 3 and not luck:
        adjust = "{} : trois d20{}".format(spec.third_die, " ; " + adjust if adjust else "")
    if lucky_note:
        adjust = lucky_note + (" ; " + adjust if adjust else "")
    return RollResult(d20s, natural, values, total, crit, auto_fail=mode == "échec", adjust=adjust)


def sync_mode(spec: "RollSpec") -> "RollSpec":
    """v54 : mode recalculé d'après les sources (avantage / désavantage / échec) ajoutées après la création du jet
    (distance de la cible, instrument maîtrisé…) — sans cela le texte annonçait un désavantage et un seul d20
    était lancé. Un mode posé sans source (relance décidée par le MJ) est gardé."""
    if spec.avantage or spec.desavantage or spec.echec:
        spec.mode = mode_of(list(spec.avantage), list(spec.desavantage), list(spec.echec))
    return spec


def mode_of(avantage: list, desavantage: list, echec: list) -> str:
    if echec:
        return "échec"
    if avantage and desavantage:
        return ""
    return "avantage" if avantage else "désavantage" if desavantage else ""


def spec_from_detail(title: str, kind: str, detail: list, avantage=(), desavantage=(), echec=(),
                     note: str = "") -> RollSpec:
    """Construit un RollSpec à partir d'un détail de calcul [(source, « +3 » | « +1d4 »)] du moteur."""
    terms = []
    for label, val in detail:
        val = str(val).replace(" ", "")
        if re.fullmatch(r"[+-]?\d*d\d+", val):
            terms.append(Term(label, 0, val if val[0] in "+-" else "+" + val))
        else:
            try:
                n = int(val)
            except ValueError:
                continue
            if n or label.startswith("Modificateur"):       # le modificateur est affiché même à +0
                terms.append(Term(label, n))
    return RollSpec(title, kind, terms, mode_of(list(avantage), list(desavantage), list(echec)),
                    list(avantage), list(desavantage), list(echec), note)


# ================================================================================================ jets de dégâts
DIE_SIDES = (4, 6, 8, 10, 12, 20, 100)
_DMG_TOKEN = re.compile(r"([+-]?)(\d*)[dD](\d+)|([+-]?)(\d+)")


@dataclass
class DamageSpec:
    """Jet de dégâts (ou de soins / dé de ressource) : « 2d6+3 », type, détail des bonus fixes."""
    title: str
    formula: str
    damage_type: str = ""
    note: str = ""
    kind: str = "degats"                      # degats | soins | de (dé de supériorité, d'inspiration...)
    flat_labels: list[tuple[str, int]] = field(default_factory=list)   # provenance du bonus fixe (affichage)
    options: list[tuple[str, str]] = field(default_factory=list)       # v39 : bonus conditionnels (source, dés)
    parts: list[tuple[str, str]] = field(default_factory=list)         # v52 : [(morceau de formule, type)] dans l'ordre
    calcul: str = ""                          # v46 : détail lisible « 1d8 - 1 (Mod. FOR) + 3 (…) = 1d8 + 2 »
    save: dict = field(default_factory=dict)  # v54 : sort à JS de la cible {dd, carac, succes: moitie|aucun|toujours|texte}
    type_choices: list = field(default_factory=list)   # v54 : types au choix (arme improvisée), demandés aux dégâts
    maximise: bool = False                    # v54 : chaque dé au maximum (Potion de puissance maximale, Pic)
    de_min: int = 1                           # v83 : un dé plus bas compte cette valeur (Fréquence résonnante)


def save_banner(save: dict) -> str:
    """v54 : « DD 15 — jet de sauvegarde de Dextérité » (à annoncer au MJ), vide si pas de JS."""
    if not save or not save.get("carac"):
        return ""
    txt = ("DD {} — jet de sauvegarde de {}".format(save["dd"], save["carac"]) if save.get("dd") else
           "Jet de sauvegarde de {}".format(save["carac"]))
    if save.get("calcul"):                               # capacité de classe : d'où vient le DD
        txt += " (DD : {})".format(save["calcul"])
    if save.get("source") and save.get("calcul"):
        txt = "{} : {}".format(save["source"], txt)
    return txt


def save_info_text(save: dict, total: Optional[int] = None) -> str:
    """v54 : texte de la fenêtre d'un JS imposé sans dés à lancer (DD, effets d'un échec / d'une réussite)."""
    lines = [save_banner(save), ""]
    lines += ["{} : {}".format(k, v) for k, v in save_outcomes(save, total)]
    return "\n".join(lines).strip()


def _adds(text: str) -> bool:
    """Texte d'effet qui apporte quelque chose au nombre de dégâts (pas « dégâts de feu complets »…)."""
    n = text.lower()
    if not n:
        return False
    plain = n.startswith(("dégâts", "moitié des dégâts", "aucun dégât")) and not any(
        w in n for w in (" et ", ",", ";", " : ", "vous ", "elle ", "doubl"))
    return not plain


def save_outcomes(save: dict, total: Optional[int] = None) -> list[tuple[str, str]]:
    """v54 : dégâts et effets selon le JS de la cible : [("Échec", "28 dégâts — à terre"), ("Réussite", ...)].
    Réussite « moitié » : arrondie à l'inférieur (28 -> 14, 27 -> 13). Sans total (capacité sans dés), seulement
    les effets. Règles : moitie, aucun, toujours, reussite (dégâts seulement sur une réussite), double, "" (les
    dés ne dépendent pas du jet), ou un texte libre."""
    if not save or not save.get("carac"):
        return []
    fail_fx, ok_fx = save.get("echec", ""), save.get("reussite", "")
    rule = save.get("succes", "moitie")
    if total is None or rule == "":
        if not fail_fx:
            return []
        return [("Échec", fail_fx), ("Réussite", ok_fx or "aucun effet")]
    word = "dégâts"
    full = "{} {}".format(total, word)
    fail = full
    if rule == "moitie":
        ok = "{} {} (moitié, arrondie à l'inférieur)".format(total // 2, word)
    elif rule == "aucun":
        ok = "aucun dégât"
    elif rule == "toujours":
        ok = "{} (dégâts complets ; le jet n'évite que l'effet)".format(full)
    elif rule == "reussite":
        fail, ok = "", full
    elif rule == "double":
        fail, ok = "{} {} (doublés)".format(2 * total, word), full
    else:
        ok = str(rule)

    def join(num: str, fx: str) -> str:
        if not _adds(fx) or (fx.lower() == "aucun effet" and num):
            return num or fx
        return "{} — {}".format(num, fx) if num else fx
    return [("Échec", join(fail, fail_fx)), ("Réussite", join(ok, ok_fx))]


def flat_breakdown(labels: list, total: int) -> str:
    """v46 : « -1 (Mod. FOR) + 3 (Objet magique : Épée longue +3) = +2 » (bonus fixe expliqué)."""
    shown = [(lab, v) for lab, v in labels if v]
    if not shown:
        return "{:+d}".format(total)
    first, rest = shown[0], shown[1:]
    txt = "{:+d} ({})".format(first[1], first[0]) + "".join(
        " {} {} ({})".format("-" if v < 0 else "+", abs(v), lab) for lab, v in rest)
    return txt if len(shown) == 1 and shown[0][1] == total else "{} = {:+d}".format(txt, total)


@dataclass
class DamageResult:
    dice: list[tuple[int, int, int]]          # (faces, valeur, signe)
    flat: int
    total: int

    @property
    def dice_sum(self) -> int:
        return sum(sign * v for _, v, sign in self.dice)


def parse_damage(formula: str) -> tuple[list[tuple[int, int, int]], int]:
    """« 2d6 + 1d4 - 1 » -> ([(signe, nombre, faces)...], bonus fixe). Le texte non chiffré est ignoré.
    Multiplicateur en tête (rayons, projectiles) : « 3 × 1d10+3 » ou « 5 × (1d4+1) +2 » -> 3d10+9, 5d4+7."""
    text = (formula or "").replace(" ", "").replace("−", "-")
    mult = (re.match(r"^(\d+)[×x\*]\(([^()]*)\)((?:[+-]\d+)?)$", text) or
            re.match(r"^(\d+)[×x\*]([^()]*)()$", text))
    if mult and "d" in mult.group(2):
        n = int(mult.group(1))
        inner, inner_flat = parse_damage(mult.group(2))
        extra = int(mult.group(3) or 0)
        return [(sg, k * n, f) for sg, k, f in inner], inner_flat * n + extra
    groups, flat = [], 0
    for m in _DMG_TOKEN.finditer(text):
        if m.group(3):
            sign = -1 if m.group(1) == "-" else 1
            groups.append((sign, int(m.group(2) or 1), int(m.group(3))))
        else:
            # un nombre isolé collé à une lettre (« 36m », « niv5 ») n'est pas un bonus de dégâts
            end = m.end()
            if end < len(text) and text[end].isalpha() and text[end].lower() != "d":
                continue
            flat += (-1 if m.group(4) == "-" else 1) * int(m.group(5))
    return groups, flat


def critical_formula(formula: str) -> str:
    """Coup critique : nombre de dés doublé, bonus fixe inchangé (« 1d8+3 » -> « 2d8+3 »)."""
    return re.sub(r"(\d*)d(\d+)", lambda m: "{}d{}".format(2 * int(m.group(1) or 1), m.group(2)), formula or "")


DAMAGE_WORDS = {"acide": "acide", "contondant": "contondants", "feu": "feu", "foudre": "foudre", "force": "force",
                "froid": "froid", "necrotique": "nécrotiques", "perforant": "perforants", "poison": "poison",
                "psychique": "psychiques", "radiant": "radiants", "tonnerre": "tonnerre", "tranchant": "tranchants"}


def damage_type_in(text: str) -> str:
    """Type de dégâts cité dans un texte (« 2d6 feu », « Frappe divine (radiants) ») ; '' sinon."""
    import unicodedata
    t = "".join(c for c in unicodedata.normalize("NFD", (text or "").lower()) if unicodedata.category(c) != "Mn")
    found = [(m.start(), label) for word, label in DAMAGE_WORDS.items()
             for m in [re.search(r"\b{}s?\b".format(word), t)] if m]
    return min(found)[1] if found else ""                # le premier cité (« radiants ou nécrotiques »)


def dealt_type(text: str) -> str:
    """v60 : type des dégâts infligés d'après une description (« 1d8 dégâts supplémentaires de tonnerre ») ; ''."""
    m = re.search(r"d[ée]g[âa]ts?\s+(?:suppl[ée]mentaires?\s+)?((?:de |d')?[^\W\d_]+)", text or "")
    while m:
        kind = damage_type_in(m.group(1))
        if kind:
            return kind
        m = re.compile(m.re.pattern).search(text, m.end())
    return ""


def typed_totals(parts: list, result) -> list[tuple[str, int]]:
    """v52 : total de chaque type de dégâts, en suivant l'ordre des morceaux de formule et des dés tirés."""
    values = list(getattr(result, "dice", []) or [])
    out: dict[str, int] = {}
    pos = 0
    for piece, dtype in parts:
        groups, flat = parse_damage(piece)
        n = sum(count for _s, count, _f in groups)
        total = flat + sum(sign * v for _f, v, sign in values[pos:pos + n])
        pos += n
        key = dtype or "autres"
        out[key] = out.get(key, 0) + total
    return [(k, max(0, v)) for k, v in out.items()]


def typed_text(parts: list, result) -> str:
    totals = typed_totals(parts, result)
    return " + ".join("{} {}".format(v, k) for k, v in totals) if len(totals) > 1 else ""


def has_dice(formula: str) -> bool:
    return bool(parse_damage(formula)[0])


def free_formula(text: str) -> str:
    """v52 — jet libre : « d20+5 », « 2D6 + 3 », « d% » -> formule normalisée (« 1d20+5 ») ; '' si aucun dé."""
    t = (text or "").strip().lower().replace(" ", "").replace("−", "-").replace("d%", "d100")
    if not re.fullmatch(r"[0-9d+\-]+", t):
        return ""
    groups, flat = parse_damage(t)
    if not groups or sum(n for _, n, _ in groups) > 100:
        return ""
    parts = ["{}{}d{}".format("-" if s < 0 else "+", n, f) for s, n, f in groups]
    out = "".join(parts).lstrip("+")
    return out + ("{:+d}".format(flat) if flat else "")


def roll_damage(spec: DamageSpec, rng=None) -> DamageResult:
    rng = rng or random
    groups, flat = parse_damage(spec.formula)
    dice = []
    for sign, count, sides in groups:
        for _ in range(count):
            dice.append((sides, sides if spec.maximise else max(spec.de_min, rng.randint(1, sides)), sign))
    total = sum(sign * v for _, v, sign in dice) + flat
    return DamageResult(dice, flat, max(0, total) if spec.kind != "de" else total)
