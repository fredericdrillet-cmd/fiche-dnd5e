"""
Souffles draconiques (v55) : une icône par élément — tête de dragon qui souffle le feu, le froid, la foudre,
l'acide, le poison… — et la teinte de la tuile selon le dragon d'origine (Rouge, Bleu, Or, Améthyste…).
Grille 64 × 64, blanc = dessin, noir = découpe. Les noms de tuiles « Souffle draconique — <type> » et
« Souffle enflammé (potion) » sont lus par core.action_icons.
"""
from __future__ import annotations

from .art_actions import lightning
from .art_armes import Cc, L, P, S, burst, star4
from .art_kit import cloud, dragon_head, place
from .art_scenes2 import _drop, _flame, _rays, _snow
from .rules import norm

# Teinte de la tuile : couleur du dragon d'origine (PHB, Fizban : chromatiques, métalliques, de gemme)
BREATH_TINTS = {
    "Noir": "#5B4F72", "Bleu": "#2F6FD0", "Vert": "#2F9A48", "Rouge": "#C0392B", "Blanc": "#9FB7CC",
    "Airain": "#B5803A", "Bronze": "#8C6A32", "Cuivre": "#B8603A", "Or": "#D4A017", "Argent": "#8E9BA8",
    "Améthyste": "#8E44AD", "Cristal": "#6FB7CF", "Émeraude": "#1E8A5A", "Saphir": "#2A52BE", "Topaze": "#D68A1C",
}
POTION_TINT = "#D35400"                                   # Potion de souffle enflammé


def _head() -> str:
    return place(dragon_head(), 20, 22, 0.55)


def _fire() -> str:
    return _flame(42, 42, 0.42) + _flame(56, 30, 0.3) + _flame(52, 54, 0.26)


def _cold() -> str:
    return _snow(44, 40, 0.42) + _snow(58, 26, 0.24) + _snow(56, 56, 0.22) + L([(36, 30), (62, 14)], 2.4)


def _lightning() -> str:
    return lightning(46, 42, 0.62) + lightning(58, 24, 0.32) + Cc(36, 32, 2.4)


def _acid() -> str:
    return _drop(42, 44, 0.3) + _drop(56, 32, 0.22) + _drop(54, 56, 0.2) + Cc(36, 34, 2.4) + Cc(62, 46, 1.8)


def _poison() -> str:
    return (place(cloud(), 46, 42, 0.62) + Cc(40, 56, 3) + Cc(52, 58, 2.2) + Cc(60, 24, 2.6) + Cc(34, 30, 2))


def _force() -> str:
    return burst(46, 42, 14, 8) + Cc(46, 42, 5)


def _radiant() -> str:
    return _rays(46, 42, 6, 18, 10, 3) + Cc(46, 42, 5)


def _psychic() -> str:
    return S("M46 42 C46 38 52 38 52 42 C52 48 42 48 42 42 C42 34 56 34 56 42 C56 52 38 52 38 42", 2.6) + \
        star4(58, 24, 4)


def _thunder() -> str:
    return (S("M36 30 C44 34 44 50 36 54", 3) + S("M44 24 C56 32 56 52 44 60", 3) + S("M52 18 C66 30 66 54 52 64", 3))


def _necrotic() -> str:
    skull = (P("M0 -12 C10 -12 14 -4 14 2 C14 8 10 10 8 12 V16 H-8 V12 C-10 10 -14 8 -14 2 C-14 -4 -10 -12 0 -12 Z")
             + Cc(-5, 1, 3.2, "#000000") + Cc(5, 1, 3.2, "#000000"))
    return '<g transform="translate(46 44) scale(0.95)">{}</g>'.format(skull) + Cc(36, 30, 2) + Cc(60, 26, 2.2)


EMISSIONS = {"feu": _fire, "froid": _cold, "foudre": _lightning, "acide": _acid, "poison": _poison,
             "force": _force, "radiant": _radiant, "psychique": _psychic, "tonnerre": _thunder,
             "nécrotique": _necrotic}


def breath_tile_name(dtype: str) -> str:
    """Nom de la tuile : « Souffle draconique — feu » (« Souffle draconique » tant que la couleur manque)."""
    return "Souffle draconique — {}".format(dtype) if dtype else "Souffle draconique"


def drawings() -> dict:
    """Dessins par nom de tuile normalisé (core.action_icons._drawn_actions)."""
    out = {norm(breath_tile_name(t)): (lambda f=f: _head() + f()) for t, f in EMISSIONS.items()}
    out[norm(breath_tile_name(""))] = lambda: _head() + _fire()
    out[norm("Souffle enflammé (potion)")] = lambda: _head() + _fire()
    return out
