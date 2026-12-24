"""
Dessins des mécaniques de sous-classe de niche (v53) : magie sauvage, récits, présage, égide, génie, crépuscule,
âme divine, chronurgie, graviturgie, fantôme, astre intérieur, Chevalier de l'Écho. Grille 64 × 64, blanc = dessin.
TILES : clés normalisées (core/art_finitions.CAP_FIX) ; EFFECTS : clés d'effets (core/art_etats).
"""
from __future__ import annotations

from .art_armes import L, S, burst, star4
from .art_kit import black, corner, duo, figure, ghost_figure, inside, place
from .art_motifs import MOTIFS as M
from .rules import norm


def _m(name, x=32, y=32, s=1.0):
    return place(M[name](), x, y, s)


def _pair_wings():
    w = M["aile"]()
    return place(w, 20, 32, 0.6) + '<g transform="translate(64 0) scale(-1 1)">{}</g>'.format(place(w, 20, 32, 0.6))


def _echo_pair(extra: str = ""):
    return figure(22, 34, 0.85) + ghost_figure(44, 34, 0.85) + extra


TILES = {
    "Excès de magie sauvage": lambda: _m("spirale", 32, 34, 0.86) + star4(10, 10, 5) + star4(54, 12, 4) + star4(52, 54, 5),
    "Riposte capricieuse": lambda: duo(M["spirale"](), M["retour"]()),
    "Téléportation (magie sauvage)": lambda: _m("portail", 22, 32, 0.7) + figure(46, 34, 0.7) + star4(54, 10, 4),
    "Esprit explosif (magie sauvage)": lambda: duo(M["explosion"](), M["bulle"]()),
    "Rayon de lumière (magie sauvage)": lambda: _m("soleil", 18, 18, 0.5) + L([(26, 26), (52, 52)], 5) + burst(54, 54, 6, 6),
    "Récits d'outre-tombe": lambda: duo(M["parchemin"](), M["crane"]()),
    "Raconter": lambda: corner(M["bulle"](), M["crane"]()),
    "Présage": lambda: duo(M["oeil"](), M["sablier"]()),
    "Refuge en bouteille": lambda: inside(M["fiole"](), figure(), 0.36),
    "Foulée crépusculaire": lambda: duo(M["lune"](), M["aile"]()),
    "Soins améliorés": lambda: duo(M["soin"](), M["retour"]()),
    "Ailes d'outre-monde": _pair_wings,
    "Rétablissement céleste": lambda: corner(M["coeur"](), M["soleil"]()),
    "Déphasage chronal": lambda: duo(M["sablier"](), M["retour"]()),
    "Stase momentanée": lambda: duo(M["sablier"](), M["chaine"]()),
    "Suspension arcanique": lambda: duo(M["gemme"](), M["spirale"]()),
    "Avenir convergent": lambda: duo(M["cible"](), M["sablier"]()),
    "Ajustement de densité": lambda: _m("feuille", 18, 22, 0.5) + _m("pierres", 44, 44, 0.6) + S("M14 52 L50 14", 2.4),
    "Attraction violente": lambda: duo(M["fleche"](), M["explosion"]()),
    "Horizon des événements": lambda: _m("spirale", 32, 32, 0.7) + _m("ondes", 32, 32, 1.0),
    "Bribes des défunts": lambda: duo(M["crane"](), M["gemme"]()),
    "Marche spectrale": lambda: ghost_figure(28, 34, 1.1) + _m("brume", 48, 50, 0.4),
    "Visage astral": lambda: corner(M["masque"](), M["etoile"]()),
    "Détournement d'énergie": lambda: duo(M["main"](), M["eclair"]()),
    "Astre intérieur accompli": lambda: _m("soleil", 32, 26, 0.9) + black(figure(32, 30, 0.5)),
    "Attaque depuis l'écho (Libération)": lambda: _echo_pair(place(M["epee"](), 46, 14, 0.36)),
    "Avatar d'écho": lambda: ghost_figure(26, 36, 1.0) + _m("oeil", 48, 16, 0.38),
    "Martyr de l'ombre": lambda: ghost_figure(24, 34, 1.0) + _m("bouclier", 46, 34, 0.5),
    "Récupération du potentiel": lambda: ghost_figure(26, 36, 1.0) + _m("coeur", 48, 18, 0.34),
    "Manifester l'écho": lambda: _echo_pair(star4(54, 12, 4)),
    "Manifester un nouvel écho": lambda: _echo_pair(star4(54, 12, 4) + star4(10, 12, 3)),
    "Échanger de place avec l'écho": lambda: _echo_pair(_m("cycle", 32, 12, 0.32)),
    "Écho détruit": lambda: ghost_figure(28, 36, 1.0) + burst(48, 18, 8, 8),
    "Congédier l'écho": lambda: ghost_figure(26, 36, 1.0) + _m("main", 48, 18, 0.34),
    "Souhait limité": lambda: duo(M["fiole"](), M["etoile"]()),
}

EFFECTS = {
    "ms_regeneration": lambda: duo(M["coeur"](), M["spirale"]()),
    "ms_bouclier": lambda: duo(M["bouclier"](), M["spirale"]()),
    "ms_resistance": lambda: duo(M["bouclier"](), M["etoile"]()),
    # v53 : Pics de magie sauvage (table maison)
    "pic_vision_noir": lambda: duo(M["oeil"](), M["lune"]()),
    "pic_bras": lambda: duo(M["main"](), M["spirale"]()),
    "pic_lumiere": lambda: duo(M["soleil"](), M["spirale"]()),
    "pic_regen_aleatoire": lambda: duo(M["coeur"](), M["explosion"]()),
    "pic_resistance_choix": lambda: duo(M["bouclier"](), M["eclair"]()),
    "pic_degats_sup": lambda: duo(M["explosion"](), M["spirale"]()),
    "pic_yeux_peints": lambda: duo(M["oeil"](), M["masque"]()),
    "pic_degats_max": lambda: duo(M["explosion"](), M["etoile"]()),
    "pic_oeil": lambda: duo(M["oeil"](), M["etoile"]()),
    "pic_teleportation": lambda: duo(M["retour"](), M["spirale"]()),
    "pic_intangible": lambda: duo(M["bulle"](), M["spirale"]()),
    "pic_metamagie_acces": lambda: duo(M["parchemin"](), M["etoile"]()),
    "pic_metamagie_un": lambda: duo(M["parchemin"](), M["spirale"]()),
    "pic_metamagie_toutes": lambda: duo(M["parchemin"](), M["gemme"]()),
    "pic_ombre_illithid": lambda: duo(M["crane"](), M["spirale"]()),
    "pic_flottement": lambda: duo(M["aile"](), M["spirale"]()),
    "magie_galvanisante": lambda: duo(M["etoile"](), M["main"]()),
    "sanctuaire_crepuscule": lambda: duo(M["lune"](), M["bouclier"]()),
    "foulee_crepusculaire": lambda: duo(M["lune"](), M["aile"]()),
    "vol_genie": lambda: duo(M["vent"](), M["aile"]()),
    "ailes_outre_monde": _pair_wings,
    "densite_legere": lambda: _m("feuille", 32, 32, 0.9),
    "densite_lourde": lambda: _m("pierres", 32, 32, 0.9),
    "marche_spectrale": lambda: ghost_figure(28, 34, 1.1) + _m("brume", 48, 50, 0.4),
    "constellation_archer": lambda: duo(M["fleche"](), M["etoile"]()),
    "constellation_calice": lambda: duo(M["fiole"](), M["etoile"]()),
    "constellation_dragon": lambda: duo(M["aile"](), M["etoile"]()),
    "bras_astraux": lambda: duo(M["main"](), M["etoile"]()),
    "visage_astral": lambda: corner(M["masque"](), M["etoile"]()),
    "astre_accompli": lambda: _m("soleil", 32, 26, 0.9) + black(figure(32, 30, 0.5)),
    "echo_actif": lambda: _echo_pair(),
    "vol_capacite": _pair_wings,
    "fureur_destructrice": lambda: duo(M["eclair"](), M["crane"]()),
    "surcharge_magique": lambda: duo(M["etoile"](), M["spirale"]()),
}

CAP_KEYS = {norm(k): v for k, v in TILES.items()}


def _hand_effects():                                    # v53 : états des tuiles écrites à la main
    from .art_capacites import build
    from .class_tiles_mains import EFFECT_FORMULES
    return {k: (lambda f=f: build(f)) for k, f in EFFECT_FORMULES.items()}


EFFECTS.update(_hand_effects())
