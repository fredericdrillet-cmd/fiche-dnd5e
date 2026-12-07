"""
v54 — Dragons adultes (Monster Manual, SRD) pour la Potion de majesté des dragons.

Même format que les bêtes du bestiaire (`Database.beasts`) pour réutiliser la transformation de Métamorphose
(6 caractéristiques, PV tampon, attaques du statblock), avec en plus les jets de sauvegarde maîtrisés du dragon
(`jets_sauvegarde`, bonus totaux) et ses immunités. Les dragons de gemme (Fizban) n'ont pas de profil ici : la
potion pose alors seulement l'état et l'immunité au type de dégâts du souffle.

Ce module n'écrit rien dans data/ : les profils sont des constantes.
"""
from __future__ import annotations


def _carac(f, d, c, i, s, ch):
    return {k: [v, "{:+d}".format((v - 10) // 2)] for k, v in zip(("FOR", "DEX", "CON", "INT", "SAG", "CHA"),
                                                                      (f, d, c, i, s, ch))}


def _dragon(couleur, type_, ca, pv, vitesse, fp, px, carac, saves, competences, immun, sens, langues, traits,
            morsure, prof_mod, souffle, presence_dd, extra_actions=()):
    """`morsure` : (dés, type de l'ajout ou '', dé de l'ajout) ; `prof_mod` : bonus au toucher et modificateur."""
    hit, mod = prof_mod
    bite = "Morsure. {:+d}, 3 m, 2d10+{} perforants".format(hit, mod)
    if morsure:
        bite += " + {} {}".format(*morsure)
    nom = "Dragon {} adulte".format(couleur)
    return nom, {
        "nom": nom, "type": "Dragon ({}) de taille TG".format(type_), "taille": "TG", "ca": str(ca), "pv": pv,
        "vitesse": vitesse, "vol": True, "nage": "nage" in vitesse, "fp": float(fp), "fp_txt": str(fp), "px": px,
        "carac": carac, "jets_sauvegarde": saves, "competences": competences, "immunites": [immun],
        "sens": sens, "langues": langues,
        "traits": ["Résistance légendaire (3/jour). Un JS raté peut devenir une réussite."] + list(traits) +
                  ["Présence terrifiante. Créatures choisies à 36 m : JS de Sagesse DD {} ou effrayées 1 minute."
                   .format(presence_dd), souffle],
        "actions": ["Attaques multiples. Présence terrifiante puis trois attaques : une morsure et deux griffes.",
                    bite, "Griffes. {:+d}, 1,50 m, 2d6+{} tranchants".format(hit, mod),
                    "Queue. {:+d}, 4,50 m, 2d8+{} contondants".format(hit, mod)] + list(extra_actions),
        "nuee": False, "dragon": True, "souffle": souffle,
    }


_AMPHIBIE = "Amphibie. Le dragon peut respirer l'air et l'eau."
_SENS = "vision aveugle 18 m, vision dans le noir 36 m, Perception passive {}"

DRAGONS = dict([
    _dragon("rouge", "chromatique", 19, "256 (19d12 + 133)", "12 m, escalade 12 m, vol 24 m", 17, 18000,
            _carac(27, 10, 25, 16, 13, 21), {"Dextérité": 6, "Constitution": 13, "Sagesse": 7, "Charisme": 11},
            "Discrétion +6, Perception +13", "feu", _SENS.format(23), "commun, draconique", [],
            ("2d6", "feu"), (14, 8), "Souffle de feu (recharge 5-6). Cône de 18 m : JS de Dextérité DD 21, "
            "18d6 feu (moitié si réussite).", 19),
    _dragon("noir", "chromatique", 19, "195 (17d12 + 85)", "12 m, nage 12 m, vol 24 m", 14, 11500,
            _carac(23, 14, 21, 14, 13, 17), {"Dextérité": 7, "Constitution": 10, "Sagesse": 6, "Charisme": 8},
            "Discrétion +7, Perception +11", "acide", _SENS.format(21), "commun, draconique", [_AMPHIBIE],
            ("1d8", "acide"), (11, 6), "Souffle d'acide (recharge 5-6). Ligne de 18 m sur 1,50 m : JS de Dextérité "
            "DD 18, 12d8 acide (moitié si réussite).", 16),
    _dragon("bleu", "chromatique", 19, "225 (18d12 + 108)", "12 m, creusement 9 m, vol 24 m", 16, 15000,
            _carac(25, 10, 23, 16, 15, 19), {"Dextérité": 5, "Constitution": 11, "Sagesse": 7, "Charisme": 9},
            "Discrétion +5, Perception +12", "foudre", _SENS.format(22), "commun, draconique", [],
            ("1d10", "foudre"), (12, 7), "Souffle de foudre (recharge 5-6). Ligne de 27 m sur 1,50 m : JS de "
            "Dextérité DD 19, 12d10 foudre (moitié si réussite).", 17),
    _dragon("vert", "chromatique", 19, "207 (18d12 + 90)", "12 m, nage 12 m, vol 24 m", 15, 13000,
            _carac(23, 12, 21, 18, 15, 17), {"Dextérité": 6, "Constitution": 10, "Sagesse": 7, "Charisme": 8},
            "Discrétion +6, Intuition +7, Perception +12, Persuasion +8, Tromperie +8", "poison", _SENS.format(22),
            "commun, draconique", [_AMPHIBIE, "Immunité à l'état empoisonné."],
            ("2d6", "poison"), (11, 6), "Souffle empoisonné (recharge 5-6). Cône de 18 m : JS de Constitution "
            "DD 18, 16d6 poison (moitié si réussite).", 16),
    _dragon("blanc", "chromatique", 18, "200 (16d12 + 96)", "12 m, creusement 9 m, nage 12 m, vol 24 m", 13, 10000,
            _carac(22, 10, 22, 8, 12, 12), {"Dextérité": 5, "Constitution": 11, "Sagesse": 6, "Charisme": 6},
            "Discrétion +5, Perception +11", "froid", _SENS.format(21), "commun, draconique",
            ["Marche sur la glace. Déplacement sur la glace sans test, pas de terrain difficile (glace, neige)."],
            ("1d8", "froid"), (11, 6), "Souffle de froid (recharge 5-6). Cône de 18 m : JS de Constitution DD 19, "
            "12d8 froid (moitié si réussite).", 14),
    _dragon("d'airain", "métallique", 18, "172 (15d12 + 75)", "12 m, creusement 9 m, vol 24 m", 13, 10000,
            _carac(23, 10, 21, 14, 13, 17), {"Dextérité": 5, "Constitution": 10, "Sagesse": 6, "Charisme": 8},
            "Discrétion +5, Histoire +7, Perception +11, Persuasion +8", "feu", _SENS.format(21),
            "commun, draconique", [], None, (11, 6), "Souffles (recharge 5-6). Feu : ligne de 18 m sur 1,50 m, JS de "
            "Dextérité DD 18, 13d6 feu (moitié si réussite) ; ou Sommeil : cône de 18 m, JS de Constitution DD 18 "
            "ou inconscient 10 minutes.", 16),
    _dragon("de bronze", "métallique", 19, "212 (17d12 + 102)", "12 m, nage 12 m, vol 24 m", 15, 13000,
            _carac(25, 10, 23, 16, 15, 19), {"Dextérité": 5, "Constitution": 11, "Sagesse": 7, "Charisme": 9},
            "Discrétion +5, Intuition +7, Perception +12", "foudre", _SENS.format(22), "commun, draconique",
            [_AMPHIBIE], None, (12, 7), "Souffles (recharge 5-6). Foudre : ligne de 27 m sur 1,50 m, JS de "
            "Dextérité DD 19, 12d10 foudre (moitié si réussite) ; ou Répulsion : cône de 9 m, JS de Force DD 19 ou "
            "repoussé de 18 m.", 17),
    _dragon("de cuivre", "métallique", 18, "184 (16d12 + 80)", "12 m, escalade 12 m, vol 24 m", 14, 11500,
            _carac(23, 12, 21, 18, 15, 17), {"Dextérité": 6, "Constitution": 10, "Sagesse": 7, "Charisme": 8},
            "Discrétion +6, Perception +12, Tromperie +8", "acide", _SENS.format(22), "commun, draconique", [],
            None, (11, 6), "Souffles (recharge 5-6). Acide : ligne de 18 m sur 1,50 m, JS de Dextérité DD 18, "
            "12d8 acide (moitié si réussite) ; ou Ralentissement : cône de 18 m, JS de Constitution DD 18 ou "
            "ralenti 1 minute.", 16),
    _dragon("d'or", "métallique", 19, "256 (19d12 + 133)", "12 m, nage 12 m, vol 24 m", 17, 18000,
            _carac(27, 14, 25, 16, 15, 24), {"Dextérité": 8, "Constitution": 13, "Sagesse": 8, "Charisme": 13},
            "Discrétion +8, Intuition +8, Perception +14, Persuasion +13", "feu", _SENS.format(24),
            "commun, draconique", [_AMPHIBIE], None, (14, 8), "Souffles (recharge 5-6). Feu : cône de 18 m, JS de "
            "Dextérité DD 21, 12d10 feu (moitié si réussite) ; ou Affaiblissement : cône de 18 m, JS de Force DD 21 "
            "ou désavantage aux jets de Force 1 minute.", 21),
    _dragon("d'argent", "métallique", 19, "243 (18d12 + 126)", "12 m, vol 24 m", 16, 15000,
            _carac(27, 10, 25, 16, 13, 21), {"Dextérité": 5, "Constitution": 12, "Sagesse": 6, "Charisme": 10},
            "Arcanes +8, Discrétion +5, Histoire +8, Perception +11", "froid", _SENS.format(21),
            "commun, draconique", [], None, (13, 8), "Souffles (recharge 5-6). Froid : cône de 18 m, JS de "
            "Constitution DD 20, 13d8 froid (moitié si réussite) ; ou Paralysie : cône de 18 m, JS de Constitution "
            "DD 20 ou paralysé 1 minute.", 18),
])

# couleur de l'écaille (M.DRAGON_KINDS) -> profil
BY_COLOUR = {"Rouge": "Dragon rouge adulte", "Noir": "Dragon noir adulte", "Bleu": "Dragon bleu adulte",
             "Vert": "Dragon vert adulte", "Blanc": "Dragon blanc adulte", "Airain": "Dragon d'airain adulte",
             "Bronze": "Dragon de bronze adulte", "Cuivre": "Dragon de cuivre adulte", "Or": "Dragon d'or adulte",
             "Argent": "Dragon d'argent adulte"}
