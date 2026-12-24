"""Effets exacts des objets magiques dont le texte ne suffit pas à une tuile « Utiliser ».

EFFETS : nom officiel -> capacités de l'objet (une tuile chacune) : économie, charges, « une fois par aube », jet de
sauvegarde imposé, dégâts, attaque, visée (mètres), état sur soi, soin. Elles remplacent la tuile générique ; les tuiles
de sorts lus dans le texte restent, sauf ceux de RETIRE (mal lus). AU_TOUCHER : options de la fenêtre « Touché ! ».
DEFENSES : réactions de « On m'attaque ! ». Une valeur en tuple suit l'état de l'objet (dormant, éveillé, exalté)."""
from __future__ import annotations

import random
import re

from typing import Any, Optional

from . import effects as FX
from .rules import norm

ELEMENTS = ("acide", "feu", "foudre", "froid", "poison")
A, B, R = "Action", "Action bonus", "Réaction"
REPET = " Nouveau jet à la fin de chacun de ses tours."


def _p(cle: str, nom: str, kind: str, texte: str, **k: Any) -> dict:
    """cout (charges), max (charges au plus : dés multipliés), aube (utilisations par jour), js (carac, DD ou « sorts » /
    caractéristique, moitie|aucun), echec, degats (dés, type ou choix), attaque (bonus ou caractéristique), vise, effet,
    soin, consomme, etat (état minimal de l'objet)."""
    return dict({"cle": cle, "nom": nom, "type": kind, "texte": texte, "cout": 0}, **k)


def roll_dice(formula: str) -> int:
    """« 1d10+10 », « 3 »."""
    from . import dice as D
    dice, flat = D.parse_damage(formula)
    return flat + sum(s * sum(random.randint(1, f) for _ in range(n)) for s, n, f in dice)


def _cible(m: float, n: int = 1) -> tuple:
    return ("cible", m, n)


EFFETS: dict[str, list[dict]] = {
    # ---- une créature
    "Baguette du jovial": [_p("rire", "Faire rire", A, "Un humanoïde visible à 9 m rit pendant 1 minute.", cout=1,
                              js=("Charisme", 10, "aucun"), echec="Rit pendant 1 minute", vise=_cible(9))],
    "Baguette du grincheux": [_p("grimace", "Faire la grimace", A, "Un humanoïde visible à 9 m garde une mine renfrognée pendant 1 minute.",
                                 cout=1, js=("Charisme", 10, "aucun"), echec="Garde une mine renfrognée pendant 1 minute", vise=_cible(9))],
    "Baguette de paralysie": [_p("rayon", "Rayon paralysant", A, "Un fin rayon bleu vers une créature visible à 18 m.", cout=1,
                                 js=("Constitution", 15, "aucun"), echec="Paralysée pendant 1 minute." + REPET, vise=_cible(18))],
    "Corde d'enchevêtrement": [_p("entraver", "Enchevêtrer", A, "La corde s'enroule autour d'une créature visible à 6 m. Elle se libère par une "
                                  "action (Force ou Dextérité DD 15).", js=("Dextérité", 15, "aucun"),
                                  echec="Entravée", vise=_cible(6))],
    "Flasque de fer": [_p("capturer", "Capturer", A, "Une créature visible à 18 m, venue d'un autre plan que celui où vous êtes. Avantage au jet "
                          "si elle a déjà été capturée.", js=("Sagesse", 17, "aucun"),
                          echec="Emprisonnée dans la flasque : retirez son jeton de la carte", vise=_cible(18)),
                       _p("liberer", "Libérer la créature", A, "La créature sort : amicale et obéissante pendant 1 heure, puis selon son "
                          "caractère. MJ : posez son jeton.")],
    "Talisman du bien ultime": [_p("fissure", "Ouvrir une fissure", A, "Une créature mauvaise visible au sol à 36 m.", cout=1, js=("Sagesse", 20, "aucun"),
                                   echec="Détruite : elle tombe dans la fissure et ne laisse aucun reste", vise=_cible(36))],
    "Talisman du mal absolu": [_p("fissure", "Ouvrir une fissure", A, "Une créature bonne visible au sol à 36 m.", cout=1, js=("Sagesse", 20, "aucun"),
                                  echec="Détruite : elle tombe dans la fissure et ne laisse aucun reste", vise=_cible(36))],
    "Gemme d'illumination": [
        _p("lumiere", "Lumière", A, "Lumière vive sur 9 m et faible sur 9 m de plus, jusqu'à une action bonus pour l'éteindre. Aucune charge."),
        _p("rayon", "Rayon aveuglant", A, "Un rayon vers une créature visible à 18 m.", cout=1, js=("Constitution", 15, "aucun"),
           echec="Aveuglée pendant 1 minute." + REPET, vise=_cible(18)),
        _p("cone", "Cône aveuglant", A, "Chaque créature dans un cône de 9 m.", cout=5, js=("Constitution", 15, "aucun"),
           echec="Aveuglée pendant 1 minute." + REPET, vise=("cone", 9))],
    "Carafe intarissable": [_p("ruisseau", "Ruisseau ou fontaine", A, "La carafe verse 4 ou 20 litres d'eau, douce ou salée."),
                            _p("geyser", "Geyser", B, "Le geyser de 9 m de long touche une créature visible à 9 m (jet s'il s'agit d'une "
                               "créature, mot « Geyser » par une action).", js=("Force", 13, "aucun"),
                               degats=("1d4", "contondant"), echec="Dégâts et jetée à terre", vise=_cible(9))],
    "Fléchette chercheuse": [_p("lancer", "Lancer la fléchette", A, "Elle cherche une cible nommée à 36 m et explose. Elle est détruite.",
                                js=("Dextérité", 16, "moitie"), degats=("1d4 + 3d4", "perforant + foudre"), vise=_cible(36), consomme=True)],
    "Ceinture de tempête": [
        _p("avatar", "Avatar de la tempête", A, "1 minute : immunité à la foudre et au tonnerre ; vos coups contondants infligent du tonnerre, les "
           "autres de la foudre.", aube=1, effet="objet_tempete"),
        _p("foudre", "Frapper de la foudre", B, "Avatar de la tempête actif : une créature visible à 9 m.", exige="objet_tempete",
           js=("Dextérité", 15, "moitie"), degats=(("3d6", "4d6", "5d6"), "foudre"), vise=_cible(9))],
    "Bouclier du cuirassé ardent": [
        _p("lave", "Activer la lave", B, "1 minute : immunité au feu, coup de bouclier et feu purificateur.", aube=1, effet="objet_ardent"),
        _p("coup", "Coup de bouclier", "Gratuit", "À la place d'une attaque de votre action Attaquer, une fois par tour, bouclier actif : une créature à 1,50 m.",
           exige="objet_ardent", js=("Force", "Force", "moitie"), degats=("3d6 + 3d6", "contondant + feu"),
           echec="Dégâts et jetée à terre", vise=_cible(1.5)),
        _p("purifier", "Feu purificateur", A, "Bouclier actif : vous ou une créature visible à 9 m. Une maladie ou un état prend fin (aveuglé, "
           "charmé, assourdi ou empoisonné) : retirez-le de la cible.", exige="objet_ardent")],
    "Heaume de perfection potentielle": [_p("rayon", "Rayon draconique", B, "Une créature visible à 27 m.", js=("Dextérité", 20, "moitie"),
                                            degats=("4d6", ("acide", "feu", "foudre", "froid", "tonnerre")), vise=_cible(27))],
    "Améthyste magnétique": [
        _p("vol", "Voler", B, "Pendant 10 minutes : vol à votre vitesse de marche, avec surplace.", cout=1, effet="objet_vol"),
        _p("poussee", "Poussée de force", A, "Une créature visible à 18 m.", cout=1, js=("Force", 18, "aucun"),
           echec="Repoussée de 6 m", vise=_cible(18))],
    "Masse de terreur de Wongo": [_p("terreur", "Attaque psionique de Wongo", A, "Porteur habité par Wongo : une créature visible à 18 m.", js=("Sagesse", 16, "aucun"),
                                     echec="Étourdie jusqu'à la fin de son prochain tour", vise=_cible(18))],
    "Fragment du Royaume lointain": [_p("murmure", "Murmures du Royaume lointain", "Gratuit", "Après une option de Métamagie sur un sort : une "
                                        "créature visible à 9 m.", js=("Charisme", "sorts", "aucun"), degats=("3d6", "psychique"),
                                        echec="Dégâts et effrayée jusqu'au début de votre prochain tour", vise=_cible(9))],
    "Couronne perdue de Besilmer": [_p("inspirer", "Inspirer", B, "Une créature visible à 18 m : une fois avant la fin de votre prochain tour, "
                                       "elle ajoute 1d6 à un test, une attaque ou un jet de sauvegarde. Dites-le au joueur.", cout=1)],
    # ---- autour de soi
    "Flûte terrifiante": [_p("melodie", "Mélodie terrifiante", A, "Chaque créature de votre choix à 9 m qui vous entend.", cout=1,
                             js=("Sagesse", 15, "aucun"), echec="Effrayée pendant 1 minute." + REPET, vise=("autour", 9))],
    "Masse terrifiante": [_p("vague", "Vague de terreur", A, "Chaque créature de votre choix à 6 m.", cout=1,
                             js=("Sagesse", 15, "aucun"), echec="Effrayée pendant 1 minute." + REPET, vise=("autour", 6))],
    "Sceptre de suzeraineté": [_p("obeir", "Imposer l'obéissance", A, "Chaque créature de votre choix visible à 36 m. L'effet cesse si vous ou "
                                  "vos compagnons lui faites du mal.", aube=1, js=("Sagesse", 15, "aucun"),
                                  echec="Charmée pendant 8 heures", vise=("autour", 36))],
    "Présence terrifiante": [_p("presence", "Présence terrifiante", B, "Chaque créature de votre choix à 36 m. Utilisations : bonus de maîtrise "
                                "par repos long.", aube="maitrise", js=("Sagesse", "Charisme", "aucun"),
                                echec="Effrayée pendant 1 minute." + REPET, vise=("autour", 36))],
    "Volonté de la Serre": [
        _p("presence", "Présence terrifiante", B, "Chaque créature de votre choix à 9 m.", aube=1, etat=1, js=("Sagesse", (13, 15, 17), "aucun"),
           echec="Effrayée pendant 1 minute." + REPET, vise=("autour", 9))] + [
        _p("souffle_" + norm(t), "Souffle : " + t, A, zone, aube=1, js=(c, (13, 15, 17), "moitie"), degats=(("3d6", "4d6", "5d6"), t), vise=v)
        for t, c, zone, v in (("acide", "Dextérité", "Ligne de 9 m.", ("ligne", 9)), ("foudre", "Dextérité", "Ligne de 9 m.", ("ligne", 9)),
                              ("feu", "Dextérité", "Cône de 4,50 m.", ("cone", 4.5)), ("froid", "Constitution", "Cône de 4,50 m.", ("cone", 4.5)),
                              ("poison", "Constitution", "Cône de 4,50 m.", ("cone", 4.5)))],
    "Robe de couleurs scintillantes d'Unkh": [_p("couleurs", "Couleurs scintillantes", A, "Jusqu'à la fin de votre prochain tour : lumière vive, et "
                                                 "les créatures qui vous voient ont le désavantage contre vous. Au départ, celles qui voient la "
                                                 "lumière font le jet.", cout=1, effet="objet_scintillant", js=("Sagesse", 15, "aucun"),
                                                 echec="Étourdie jusqu'à la fin de votre prochain tour", vise=("autour_tous", 9))],
    "Bâton de tonnerre et de foudre": [
        _p("eclair", "Éclair", A, "Ligne de 36 m.", aube=1, js=("Dextérité", 17, "moitie"), degats=("9d6", "foudre"), vise=("ligne", 36)),
        _p("coup", "Coup de tonnerre", A, "Chaque créature à 18 m de vous (sauf vous), audible à 180 m.", aube=1,
           js=("Constitution", 17, "moitie"), degats=("2d6", "tonnerre"), echec="Dégâts et assourdie pendant 1 minute", vise=("autour_tous", 18)),
        _p("fureur", "Fureur de l'orage", A, "Éclair et Coup de tonnerre dans la même action, sans dépenser leur utilisation du jour. Lancez les "
           "deux jets : ligne de 36 m (Dextérité DD 17, 9d6 foudre, moitié), puis 18 m autour de vous (Constitution DD 17, 2d6 tonnerre, "
           "moitié, assourdie 1 minute).", aube=1)],
    "Déluge": [_p("onde", "Onde de choc", A, "Frappez le sol : chaque créature de votre choix au sol à 18 m.", aube=1, js=("Constitution", 15, "aucun"),
                  echec="Étourdie pendant 1 minute." + REPET, vise=("autour", 18))],
    "Miroir des passés reflétés": [_p("passe", "Activer le miroir", A, "Le miroir flotte devant vous : chaque créature (pas artificielle) à 9 m qui s'y voit. "
                                      "Une action le désactive.", aube=1,
                                      js=("Sagesse", 15, "aucun"), echec="Paralysée." + REPET, vise=("autour_tous", 9))],
    "Poudre à éternuer": [_p("poudre", "Jeter la poudre", A, "Vous et chaque créature à 9 m qui respire. MJ : elle ne respire plus et ne peut pas "
                             "agir tant que l'effet dure ; faites aussi votre propre jet.", js=("Constitution", 15, "aucun"),
                             echec="Neutralisée." + REPET, vise=("autour_tous", 9), consomme=True,
           reste="Faites aussi votre propre jet de Constitution DD 15 : vous êtes dans le nuage.")],
    "Poussière de disparition": [_p("poussiere", "Jeter la poussière", A, "Vous et chaque créature à 3 m devenez invisibles pendant 2d4 minutes "
                                    "(jusqu'à attaquer ou lancer un sort). Posez l'état Invisible sur vos compagnons.", effet="invisible",
                                    consomme=True,
           reste="Vos compagnons à 3 m deviennent invisibles aussi : ils cochent l'état Invisible sur leur fiche.")],
    # ---- cônes, lignes, zones
    "Cor de dévastation": [_p("souffler", "Souffler dans le cor", A, "Cône de 9 m. À chaque usage, 20 % de risque d'explosion : 10d6 dégâts de feu "
                              "sur vous et le cor est détruit (lancez un d100).", js=("Constitution", 15, "moitie"),
                              degats=("5d6", "tonnerre"), echec="Dégâts et assourdie pendant 1 minute", vise=("cone", 9),
           reste="Lancez un d100 : sur 20 ou moins, le cor explose. Vous subissez 10d6 dégâts de feu et il est détruit.")],
    "Fléau de Tiamat": [_p("souffle", "Souffle de Tiamat", A, "Cône de 27 m, type de dégâts au choix.", aube=1,
                           js=("Dextérité", 18, "moitie"), degats=("14d6", ELEMENTS), vise=("cone", 27))],
    "Vase de Kyrzin": [_p("acide", "Jet d'acide", A, "Ligne de 9 m.", aube=1, js=("Dextérité", 15, "moitie"), degats=("8d8", "acide"),
                          vise=("ligne", 9)),
                       _p("amorphe", "Devenir amorphe", A, "1 minute : vous passez par une ouverture de 2,5 cm sans vous serrer.", aube=1)],
    "Baguette de peur": [_p("cone", "Cône de peur", A, "Cône de 18 m.", cout=2, js=("Sagesse", 15, "aucun"),
                            echec="Effrayée pendant 1 minute." + REPET, vise=("cone", 18))],
    "Perle de force": [_p("lancer", "Lancer la perle", A, "Jusqu'à 18 m : explosion de 3 m de rayon. Sur un échec, la cible est enfermée 1 minute dans "
                          "une sphère de force ; sur une réussite, elle est repoussée hors de la zone. La perle est détruite.", js=("Dextérité", 15, "aucun"), degats=("5d4", "force"),
                          echec="Dégâts et enfermée dans la sphère de force pendant 1 minute", vise=("zone", 18, 3), consomme=True,
           reste="Les créatures qui ont réussi leur jet sont repoussées hors de la zone : glissez leurs jetons.")],
    "Crache-tonnerre": [_p("tonnerre", "Coup de tonnerre", B, "Un point à 9 m : 3 m de rayon.", aube=1, js=("Constitution", 14, "moitie"),
                           degats=("3d6", "tonnerre"), echec="Dégâts et pas de réaction jusqu'à la fin de votre prochain tour",
                           vise=("zone", 9, 3))],
    "Sac de haricots": [_p("vider", "Vider le sac", A, "Explosion de 3 m de rayon ; le sac est ensuite vide.", js=("Dextérité", 15, "moitie"),
                           degats=("5d4", "feu"), vise=("autour_tous", 3)),
                        _p("planter", "Planter un haricot", A, "Plantez et arrosez : l'effet arrive 1 minute plus tard. MJ : table du Guide du "
                           "Maître (d100).")],
    "Forteresse instantanée de Daern": [_p("forteresse", "Déployer la forteresse", A, "Une tour carrée de 6 m de côté et 9 m de haut. Chaque créature "
                                           "à son emplacement fait le jet, puis est repoussée à côté.", js=("Dextérité", 15, "moitie"),
                                           degats=("10d10", "contondant"), vise=("cube", 9, 6),
           reste="Chaque créature de la zone est repoussée à côté de la tour : glissez les jetons.")],
    "Javeline de foudre": [_p("ligne", "Lancer l'éclair", A, "Ligne de 36 m jusqu'à la cible : jet des créatures traversées, pas de la cible. Attaquez ensuite la "
                              "cible avec la javeline : +4d6 foudre si elle touche.", aube=1, js=("Dextérité", 13, "moitie"),
                              degats=("4d6", "foudre"), vise=("ligne", 36),
           reste="Attaquez maintenant la cible au bout de la ligne avec la javeline : si vous touchez, +4d6 dégâts de foudre.")],
    "Sillage de la ruine": [_p("eclair", "Éclair", A, "Ligne de 36 m.", aube=1, etat=1, js=("Dextérité", 15, "moitie"),
                               degats=("8d6", "foudre"), vise=("ligne", 36)),
                            _p("cri", "Cri de guerre", B, "Vos alliés à 9 m qui vous entendent ont l'avantage à leurs attaques et sauvegardes jusqu'au "
                               "début de votre prochain tour : dites-le-leur.", aube=1, etat=2)],
    "Canon arcanique": [
        _p("acide", "Jet d'acide", A, "Ligne de 90 m sur 1,50 m. Il se recharge en 5 minutes.",
           js=("Dextérité", 15, "moitie"), degats=("4d10", "acide"),
           echec="Dégâts et 2d10 dégâts d'acide au début de chacun de ses tours, jusqu'à une action pour laver l'acide", vise=("ligne", 90)),
        _p("feu", "Jet de feu", A, "Ligne de 90 m sur 1,50 m.", js=("Dextérité", 15, "moitie"), degats=("6d10", "feu"), vise=("ligne", 90)),
        _p("froid", "Obus de givre", A, "Un point à 360 m : 9 m de rayon.", js=("Constitution", 15, "moitie"), degats=("4d10", "froid"),
           echec="Dégâts et vitesse réduite de 3 m pendant 1 minute." + REPET, vise=("zone", 360, 9)),
        _p("foudre", "Décharge de foudre", A, "Un point à 360 m : 6 m de rayon.", js=("Dextérité", 15, "moitie"), degats=("6d10", "foudre"),
           vise=("zone", 360, 6)),
        _p("poison", "Nuage de poison", A, "Cône de 18 m.", js=("Constitution", 15, "moitie"), degats=("4d10", "poison"),
           echec="Dégâts et empoisonnée pendant 1 minute." + REPET, vise=("cone", 18))],
    "Anneau de feu d'étoiles": [
        _p("spheres", "Boules de foudre", A, "Une à quatre sphères de foudre à 36 m ; elles frappent une créature qui s'en approche à 1,50 m "
           "(Dextérité DD 15, moitié) : 4 sphères 2d4, 3 sphères 2d6, 2 sphères 5d4, 1 sphère 4d12. Lancez ces dés à ce moment-là.", cout=2),
        _p("filantes", "Étoile filante", A, "Un cube de 4,50 m à 18 m. Jusqu'à 3 étoiles par action : pour les suivantes, « Étoile de plus ».", cout=1,
           js=("Dextérité", 15, "moitie"), degats=("5d4", "feu"), vise=("cube", 18, 4.5)),
        _p("filante_plus", "Étoile de plus", "Gratuit", "Même action : une deuxième ou une troisième étoile filante (3 au plus).", cout=1,
           js=("Dextérité", 15, "moitie"), degats=("5d4", "feu"), vise=("cube", 18, 4.5))],
    # ---- attaques
    "Anneau du bélier": [_p("belier", "Bélier spectral", A, "1 à 3 charges : attaque à distance (+7) à 18 m, 2d10 de force et 1,50 m de recul par "
                            "charge. Repoussez la cible d'une case par charge.", cout=1, max=3, attaque=7, recul=True,
                            degats=("2d10", "force"), vise=("attaque", 18))],
    "Sceptre tentacule": [_p("tentacules", "Trois tentacules", A, "Trois attaques (+9) à 4,50 m. Si les trois touchent la même cible : Constitution "
                             "DD 15 ou, pendant 1 minute, vitesse de moitié, désavantage aux sauvegardes de Dextérité et pas de réaction.",
                             attaque=9, fois=3, degats=("1d6", "contondant"), vise=("attaque", 4.5),
           reste="Si les trois tentacules ont touché la même cible : elle fait un jet de Constitution DD 15. Raté, pendant 1 minute : vitesse de moitié, désavantage aux sauvegardes de Dextérité, pas de réaction, action ou action bonus mais pas les deux.")],
    "Liens de fer de Bilarro": [_p("lancer", "Lancer les liens", A, "Attaque à distance (Dextérité et maîtrise) à 18 m : une créature de taille G ou "
                                   "moins touchée est entravée. MJ : posez l'état Entravé. Elle se libère par une action (Force DD 20).",
                                   aube=1, attaque="Dextérité", vise=("attaque", 18),
           reste="Si l'attaque a touché une créature de taille G ou moins : elle est entravée (MJ : posez l'état). Elle se libère par une action, Force DD 20.")],
    "Bâton de la vipère": [
        _p("animer", "Animer le serpent", B, "La tête du bâton devient un serpent venimeux pendant 1 minute.", effet="objet_vipere"),
        _p("morsure", "Morsure du serpent", A, "Serpent animé : attaque au corps à corps, 1d6 perforants, puis Constitution DD 15 ou 3d6 poison "
           "(second jet).", exige="objet_vipere", attaque="corps", degats=("1d6", "perforant"),
           suite={"js": ("Constitution", 15, "aucun"), "degats": ("3d6", "poison")}, vise=("attaque", 1.5))],
    # ---- téléportations
    "Voile de forêt kagonesti": [_p("pas", "Pas de la forêt", B, "Téléportation à 9 m, puis avantage à votre prochaine attaque ce tour-ci.", aube=1,
                                    effet="avantage_prochaine_attaque", vise=("teleport", 9))],
    "Diadème nimbé": [_p("pas", "Pas de brume", B, "Téléportation à 4,50 m.", vise=("teleport", 4.5)),
                      _p("nuage", "Forme de nuage", A, "1 minute : vol 18 m, résistance aux dégâts contondants, perforants et tranchants.",
                         aube=1, effet="objet_nuage")],
    "Amulette du crâne noir": [_p("transport", "Se transporter", A, "Téléportation à 30 m vers un lieu connu. Sauf mort-vivant : faites un jet de "
                                  "Constitution DD 16, ou vous êtes transformé (table de l'objet, voir le MJ).", cout=1, vise=("teleport", 30),
           reste="Sauf si vous êtes mort-vivant : faites un jet de Constitution DD 16. Raté, vous êtes transformé (table de l'objet, voir le MJ).")],
    "Rotor de retour": [_p("retour", "Code de rappel", B, "Téléportation au point de retour choisi, à 150 m au plus.", aube=1,
                           vise=("teleport", 150)),
                        _p("emprunt", "Emprunter un objet", A, "Un objet ordinaire de 50 po au plus apparaît pour 10 minutes.", aube=1)],
    "Fragment astral": [_p("pas", "Pas astral", "Gratuit", "Après une option de Métamagie sur un sort : téléportation à 9 m.",
                           vise=("teleport", 9))],
    # ---- effets sur soi
    "Anneau d'invisibilité": [_p("invisible", "Devenir invisible", A, "Jusqu'à attaquer, lancer un sort ou redevenir visible (action bonus).",
                                 effet="invisible")],
    "Cape d'invisibilité": [_p("invisible", "Rabattre la capuche", A, "Invisible tant que la capuche est mise (2 heures en tout). La retirer coûte "
                               "une action.", effet="invisible")],
    "Bottes de rapidité": [_p("talons", "Claquer des talons", B, "Vitesse doublée ; les attaques d'opportunité contre vous ont le désavantage. "
                              "10 minutes en tout par repos long.", effet="objet_bottes_rapidite")],
    "Cape de vol": [_p("ailes", "Déployer les ailes", A, "Vol 18 m pendant 1 heure ; ensuite, plus d'ailes pendant 1d12 heures.",
                       effet="objet_ailes")],
    "Armure d'invulnérabilité": [_p("immunite", "Invulnérabilité", A, "Immunité aux dégâts non magiques pendant 10 minutes.", aube=1,
                                    effet="objet_invulnerable")],
    "Écharpe platine": [
        _p("vie", "Souffle de vie", A, "Une écaille : vous ou une créature touchée regagnez 10d4 PV.", ecaille=True, soin="10d4"),
        _p("bouclier", "Bouclier de platine", A, "Une écaille devient un bouclier +1 pendant 1 heure ; son porteur est immunisé aux dégâts "
           "radiants.", ecaille=True),
        _p("marteau", "Marteau radiant", A, "Une écaille devient un marteau léger magique pendant 1 heure : 2d4 radiants, 2d4 de plus contre un "
           "dragon chromatique.", ecaille=True)],
    # ---- réactions
    "Bouclier de saphir": [_p("riposte", "Riposte de tonnerre", R, "Une créature à 1,50 m vous blesse : elle subit 2d6 dégâts de tonnerre.",
                              degats=("2d6", "tonnerre")),
                           _p("aberrations", "Sentir les aberrations", A, "Direction de toutes les aberrations à 1,5 km, jusqu'à la fin de votre "
                              "prochain tour.", aube=1)],
    "Anneau d'esquive totale": [_p("esquive", "Esquive totale", R, "Vous ratez un jet de sauvegarde de Dextérité : il est réussi. MJ : passez ce "
                                   "jet en « Réussi ».", cout=1)],
    "Scarabée de protection": [_p("echec", "Convertir l'échec", R, "Vous ratez un jet contre un sort de nécromancie ou un mort-vivant : il est réussi. "
                                  "MJ : passez ce jet en « Réussi ».", cout=1)],
    "Emblème gardien": [_p("critique", "Annuler un critique", R, "Vous ou une créature visible à 9 m subissez un coup critique : il devient un coup "
                           "normal. Pour vous : bouton de « On m'attaque ! ».", cout=1)],
    "Gants piégeurs de projectiles": [_p("attraper", "Attraper le projectile", R, "Une arme à distance vous touche : dégâts réduits de 1d10 + "
                                         "Dextérité. Bouton de « On m'attaque ! ».")],
    "Traité fulminant": [_p("fulminer", "Fulminer", R, "Une créature visible subit les dégâts de votre sort d'évocation : 2d6 dégâts de force de plus, "
                            "et à terre si elle est de taille G ou moins (MJ : posez l'état).", cout=1, degats=("2d6", "force"))],
    "Atlas des horizons infinis": [_p("esquive", "Se dérober", R, "Une attaque vous touche : téléportation à 3 m. Hors de portée, l'attaque rate. "
                                      "Glissez votre jeton.", cout=1)],
    "Instrument à message": [_p("message", "Écrire un message", A, "Un message de six mots au plus (treize pour un barde) apparaît sur une surface visible à 9 m ; il dure 24 heures, "
                                "dissipation de la magie l'efface.", cout=1)],
    "Le Sanglant Trépas": [
        _p("effroi", "Effroi du trépas", "Gratuit", "Vous venez de réduire une créature à 0 PV avec cette arme : chaque créature de votre choix à "
           "4,50 m.", aube=1, etat=1, js=("Sagesse", (15, 15, 17), "aucun"), echec="Effrayée jusqu'à la fin de votre prochain tour",
           vise=("autour", 4.5)),
        _p("riposte", "Riposte psychique", R, "Une créature vous touche au corps à corps : elle subit ces dégâts.", etat=1,
           degats=(("1d6", "1d6", "2d6"), "psychique"))],
    # ---- armes et objets à effet particulier (`arme` : attaque avec l'arme tenue, `rend` : ressource récupérée)
    "Épée dansante": [_p("danse", "Faire danser l'épée", B, "L'épée lévite, vole de 9 m et attaque une créature à 1,50 m d'elle, avec votre jet d'attaque "
                         "et vos dégâts. Aux tours suivants : même action bonus (déplacement de 9 m et attaque).", arme=True, vise=("attaque", 10.5),
           reste="L'épée reste en l'air et peut attaquer à chaque tour par une action bonus. Après sa 4e attaque, elle revient dans votre main libre "
                 "(sinon elle tombe à vos pieds) ; elle tombe aussi si vous vous éloignez de plus de 9 m d'elle.")],
    "Cimeterre de rapidité": [_p("rapide", "Attaque rapide", B, "Une attaque de plus avec ce cimeterre, à chacun de vos tours.", arme=True,
                                 vise=("attaque", 1.5))],
    "Voleuse des neuf vies": [],
    "Arme de courroux du dragon": [_p("cone" + str(m), "Libérer le souffle", A, "Cône de {} m d'énergie du souffle du dragon.".format(m), aube=1, etat=e,
                                      etat_max=x, js=("Dextérité", dc, "moitie"), degats=(d, "souffle"), vise=("cone", m))
                                   for m, e, x, dc, d in ((9, 2, 2, 16, "8d6"), (18, 3, 3, 18, "12d6"))],
    "Marteau de tonnerre": [_p("lancer", "Lancer le marteau", A, "Attaque à distance avec le marteau (portée 6 m, 18 m avec un désavantage).", cout=1, arme=True,
                               lancer=True, vise=("attaque", 18),
           reste="Au-delà de 6 m, l'attaque a un désavantage. Si elle touche : tuile « Coup de tonnerre » sur la cible."),
                            _p("tonnerre", "Coup de tonnerre", "Spécial", "Juste après un lancer du marteau qui a touché : la cible et toute autre créature à 9 m "
                               "d'elle. Sans charge : elle est payée au lancer.", js=("Constitution", 17, "aucun"),
                               echec="Étourdie jusqu'à la fin de votre prochain tour", vise=("zone", 18, 9))],
    "Boomerang de tempête": [_p("lancer", "Lancer le boomerang", A, "Attaque à distance (portée 18 m, 36 m avec un désavantage) : 1d4 contondants et 3d4 "
                                "tonnerre, puis Constitution DD 10.", attaque="Dextérité", degats=("1d4 + 3d4", "contondant + tonnerre"),
                                vise=("attaque", 36),
           reste="Au-delà de 18 m, désavantage. Si l'attaque touche : la cible fait un jet de Constitution DD 10 ou est étourdie jusqu'à la fin de son "
                 "prochain tour (MJ : posez l'état). Le tonnerre et l'étourdissement ne reviennent qu'après 1 heure dans un nœud d'air élémentaire.")],
    "Bouclier animé": [_p("animer", "Animer le bouclier", B, "Le bouclier flotte et vous protège pendant 1 minute : vos deux mains sont libres.",
                          effet="objet_bouclier_anime")],
    "Bouclier antiprojectiles": [_p("attirer", "Devenir la cible", R, "Une attaque à distance vise une créature à 1,50 m ou moins de vous : vous en devenez "
                                    "la cible. MJ : refaites viser l'attaque sur ce personnage. Le bouclier donne aussi +2 à la CA contre les attaques "
                                    "à distance.")],
    "Harnois éthéré": [_p("etheree", "Forme éthérée", A, "Vous passez dans le plan éthéré pendant 10 minutes, ou jusqu'à ce que vous retiriez l'armure ou "
                          "répétiez le mot de commande. MJ : cachez le jeton ; il traverse les murs et rien ne l'atteint depuis le plan matériel.", aube=1)],
    "Tambour de cadence": [_p("cadence", "Jouer du tambour", A, "Vous récupérez une utilisation d'Inspiration bardique.", aube=1, rend="inspiration")],
    "Bouteille fumigène": [_p("ouvrir", "Ouvrir la bouteille", A, "Fumée à visibilité nulle dans un rayon de 18 m, qui grandit de 3 m par minute (36 m au "
                              "plus) tant que la bouteille est ouverte. MJ : posez un gabarit « Nappe de brouillard » de 18 m de rayon. Refermer la bouteille "
                              "demande une action ; la fumée se disperse alors en 10 minutes.")],
    "Mortier et Pilon de Baba Yaga": [_p("matiere", "Remplir le mortier", A, "Nommez une plante, un minéral ou un fluide non magique : le mortier se remplit "
                                         "(10 po au plus). Une fois par repos court ou long.")],
    "Gantelets de pugilat draconique": [_p("runes", "Invoquer les runes", B, "Deux poings spectraux pendant 1 minute : vos frappes à mains nues portent à 9 m "
                                           "pendant votre tour.", aube=1, effet="objet_poings")],
}
# sorts nommés par le texte de l'objet mais qu'il ne lance pas
RETIRE = {"Orbe des dragons": ("Suggestion",), "Main de Vecna": ("Suggestion", "Souhait"), "Œil de Vecna": ("Souhait",), "Instrument à message": ("Dissipation de la magie",), "Poudre à éternuer": ("Restauration partielle",),
          # cités dans une malédiction, une comparaison ou la façon de détruire l'objet
          "Épée vengeresse": ("Bannissement",), "Armure de vulnérabilité": ("Délivrance des malédictions",), "Robe de vision totale": ("Lumière",),
          "Cartes merveilleuses": ("Souhait",), "Sphère d'annihilation": ("Portail",), "Épée de Kas": ("Souhait",), "Bouteille de l'éfrit": ("Souhait",),
          "Chaudron de renaissance": ("Scrutation", "Retour à la vie"), "Lanterne de lumière éternelle": ("Flamme éternelle",),
          "Lanterne fantôme": ("Dissipation du mal et du bien",), "Clé-charme": ("Alarme", "Glyphe de protection"),
          "Sacoche de butin vivante": ("Coffre secret de Léomund",), "Orbe de Murgaxor": ("Détection de la magie",),
          "Grimoire Infinitus": ("*",)}                   # un livre de sorts : on les prépare, il ne les lance pas
RETIRE_NORM = {norm(k): {norm(s) for s in v} for k, v in RETIRE.items()}

# Sorts que la lecture du texte ne trouve pas. (nom, niveau de lancement ou 0 = niveau du sort)
AJOUTS: dict[str, tuple] = {
    "Bâton d'envoûtement": ("Injonction", "Compréhension des langues"), "Déluge": ("Localisation d'objet",),
    "Boule de cristal": ("Scrutation",), "Boule de cristal de vision véritable": ("Scrutation",), "Globe flottant": ("Lumière", "Lumière du jour"),
    "Robe aux étoiles": (("Projectile magique", 5),), "Lyre de réfection": ("Terraformage", "Passe-muraille"),
    "Cape de la chauve-souris": ("Métamorphose",), "Harnois éthéré": ("Forme éthérée",), "Hache des seigneurs nains": ("Invocation d'élémentaire",),
    "Collier de perles de prière": ("Bénédiction", ("Soins", 2), "Restauration partielle", "Restauration supérieure", "Châtiment révélateur",
                                    "Allié planaire", "Marche sur le vent"),
    "Herminette d'Annam": ("Fabrication",), "Marque-page": ("Compulsion",), "Armure de préservation": ("Lueur d'espoir",), "Sac à dos ballon": ("Lévitation",),
    "Croc-de-fer": ("Fracassement",), "Mastix, le fouet d'Érèbe": ("Cercle de mort", "Domination de monstre"), "Mante mistral": ("Tempête de neige",),
    "Aiguille de raccommodage": ("Réparation",), "Amulette sanctuaire": ("Stabilisation",), "Pierre parlante": ("Communication à distance",),
    "Bâton des collines enracinées": ("Communication avec les plantes",), "Horloge de voyage": ("Grande foulée",),
    "Roue des étoiles": ("Lumières dansantes", "Assistance", "Message", "Vol", "Lévitation"),
    "Chronique cristalline": ("Main de mage", "Piqûre mentale", "Message"), "Lanterne fantôme": ("Main de mage",)}
# Niveau, DD et attaque écrits en toutes lettres.
FORCE_NORM = {(norm("Bracelet bienfaisant de Bigby"), norm("Main de Bigby")): {"niveau": 9, "stats": {"dd": 21, "attaque": 13, "mod": 0}},
              (norm("Marque-page"), norm("Porte dimensionnelle")): {"type": "Action bonus"},
              (norm("Marque-page"), norm("Compulsion")): {"type": "Action bonus", "stats": {"dd": 15, "attaque": None, "mod": 0}},
              (norm("Ephixis, arc de Nylea"), norm("Mur d'épines")): {"stats": {"dd": 18, "attaque": None, "mod": 0}},
              (norm("Ephixis, arc de Nylea"), norm("Tempête de grêle")): {"stats": {"dd": 18, "attaque": None, "mod": 0}},
              (norm("Collier de perles de prière"), "*"): {"type": "Action bonus"}}
AJOUTS_NORM = {norm(k): [(s, 0) if isinstance(s, str) else s for s in v] for k, v in AJOUTS.items()}

# Usage limité, revenu au repos long (« à l'aube », « au crépuscule »). « chacun » : chaque sort une fois ; « commun » : une fois pour tous ;
# un nombre : autant de fois par jour ; « N jours » : attente en jours ; « libre » : à volonté ; « consomme » : l'objet disparaît.
LIMITES: dict[str, object] = {
    "Diadème de destruction": "chacun", "Heaume de télépathie": {"Suggestion": "chacun"}, "Éventail enchanté": "chacun",
    "Brasero de contrôle des élémentaires du feu": "chacun", "Encensoir de contrôle des élémentaires de l'air": "chacun",
    "Jatte de contrôle des élémentaires de l'eau": "chacun", "Pierre de contrôle des élémentaires de la terre": "chacun",
    "Cape du prestidigitateur": "chacun", "Cape de l'arachnide": "chacun", "Boule de cristal de télépathie": {"Suggestion": "chacun"},
    "Boule de cristal (légendaire)": {"Suggestion": "chacun"}, "Boule de cristal (version légendaire)": {"Suggestion": "chacun"},
    "Déluge": "chacun", "Noir rasoir": "chacun", "Hache des seigneurs nains": {"Téléportation": "3 jours", "Invocation d'élémentaire": "chacun"},
    "Les Chapitres interdits": "chacun", "Épée de Kas": "chacun", "Akmon, marteau de Purphoros": "chacun",
    "Bracelet bienfaisant de Bigby": {"Main de Bigby": "chacun"}, "Lame des miroirs brisés": "chacun", "Marque-page": "chacun", "Ephixis, arc de Nylea": "chacun",
    "Couronne de la hargne": "chacun", "Visière de Danoth": "chacun", "Dekella, le Bident de Thassa": "chacun", "Noyade": "chacun",
    "Brise-crépuscule": "chacun", "Engrenage lointain": "chacun", "Lunettes du chercheur": "chacun", "Lunettes de lecture d'objet": "chacun",
    "Grovelthrash": "chacun", "Harpe d'abondance mordorée": {"Festin des héros": "1d10+10 jours", "Apaisement des émotions": 5},
    "Peau du gardien sauvage": "chacun", "Clé de l'infiltrateur": "chacun", "Tarokka des Âmes de Luba": "chacun",
    "Destructeur resplendissant": {"Rayon de soleil": "chacun"},
    "Lyre de réfection": {"Fabrication": "chacun", "Terraformage": "chacun", "Passe-muraille": "chacun"}, "Charme de mascarade": "chacun",
    "Abaque de l'occultant": "chacun", "Portée psionique": "chacun", "Accordéon du noceur": "chacun", "Rancœur soyeuse": "chacun",
    "Lyre au chant de sirène": "chacun", "Bâton des collines enracinées": "commun", "Cuirasse du brisepierre": "chacun",
    "Ceinture de tempête": "chacun", "Le Sanglant Trépas": "chacun", "Horloge de voyage": {"Téléportation": "chacun"}, "Frappe-amadou": "chacun",
    "Annihilateur topaze": "chacun", "Poumons ventilateurs": "chacun", "Linceul de vermine": "chacun", "Kit de vote (kit clandestin)": "chacun",
    "Bottes du bourlingueur": "chacun", "Jarre à murmures": "commun", "Girouette": "chacun", "Armure du zéphyr": "chacun",
    "Globe flottant": {"Lumière du jour": "chacun"}, "Cape de la chauve-souris": "chacun", "Harnois éthéré": "chacun", "Herminette d'Annam": "chacun",
    "Armure de préservation": "chacun", "Mastix, le fouet d'Érèbe": "chacun", "Mante mistral": "chacun",
    "Roue des étoiles": {"Vol": "commun", "Lévitation": "commun"},
    "Chronique cristalline": {"Main de mage": "libre", "Piqûre mentale": "libre", "Message": "libre"},
    "Croc-de-fer": {"Domination de monstre": "chacun"},
    "Gemme élémentaire": "consomme", "Cierge d'invocation": "consomme", "Poussière de réincarnation": "consomme"}
LIMITES_NORM = {norm(k): v if not isinstance(v, dict) else {norm(s): x for s, x in v.items()} for k, v in LIMITES.items()}
# Charges que le texte écrit autrement (« trois utilisations », « six étoiles »).
CHARGES_NORM = {norm("Robe aux étoiles"): 6, norm("Charme de Botte-de-paille"): 3}
# Heaume scintillant : une gemme détruite par sort ; le nombre de chaque gemme est tiré au premier usage.
GEMMES = {"Lumière du jour": ("opales", "4d10"), "Boule de feu": ("opales de feu", "3d10"), "Rayons prismatiques": ("diamants", "1d10"),
          "Mur de feu": ("rubis", "2d10")}
INSTRUMENTS_BARDE = re.compile(r"[Ss]orts (?:de|propres [àa]) cet instrument\s*:\s*([^.]+)")
SORTS_BARDE = ("Vol", "Invisibilité", "Lévitation", "Protection contre le mal et le bien")


def added_spells(item: dict) -> list[tuple]:
    """[(sort, niveau ou 0)] que l'objet lance en plus de ceux lus dans son texte."""
    m = INSTRUMENTS_BARDE.search(item.get("description", "") or "")
    if m:
        own = [(re.sub(r"\(.*?\)", "", part).strip(), int((re.search(r"niveau (\d)", part) or [0, 0])[1]))
               for part in re.split(r",(?![^(]*\))|;", m.group(1).split("ainsi que")[0])]
        return [x for x in own if x[0]] + [(s, 0) for s in SORTS_BARDE]
    return AJOUTS_NORM.get(norm(item.get("nom", "")), [])


def spell_limit(item: dict, spell: str) -> dict:
    """Champs de la tuile : aube + usage (fois par jour), jours, consomme. {} : à volonté."""
    if INSTRUMENTS_BARDE.search(item.get("description", "") or ""):
        rule: object = "chacun"
    else:
        rule = LIMITES_NORM.get(norm(item.get("nom", "")))
        rule = rule.get(norm(spell)) if isinstance(rule, dict) else rule
    if rule in (None, "libre"):
        return {}
    if rule == "consomme":
        return {"consomme": True}
    if isinstance(rule, str) and rule.endswith(" jours"):
        return {"jours": rule[:-6]}
    return {"aube": rule if isinstance(rule, int) else 1, "usage": "sorts" if rule == "commun" else "sort:" + norm(spell)}
EFFETS["Main de Vecna"] = [
    _p("gelee", "Toucher : os en gelée", A, "Attaque au corps à corps, à 1,50 m. Touchée, une créature qui a un squelette fait un jet de Constitution DD 18 : raté, elle "
       "tombe à 0 PV. (Œil et Main ensemble.)", attaque="toucher", vise=("attaque", 1.5), vecna=True,
       suite={"js": ("Constitution", 18, "aucun"), "echec": "Tombe à 0 PV", "chute": {"sauf": ["vase", "plante", "elementaire"]}}),
    _p("souhait", "Souhait", A, "Lance le sort Souhait. Une fois tous les 30 jours. (Œil et Main ensemble.)", vecna=True, sort="Souhait", jours=30)]
EFFETS["Œil de Vecna"] = [_p("rayons", "Vision aux rayons X", A, "Vous voyez à travers la matière jusqu'à 9 m, comme avec l'Anneau de vision aux rayons X. Sans la "
                             "Main : s'en servir à nouveau avant un repos long demande un jet de Constitution DD 15, sinon un niveau d'épuisement. "
                             "Une action bonus y met fin.")]
for _n in (1, 2, 3):
    EFFETS["Sceptre du gardien des pactes +{}".format(_n)] = [_p("pacte", "Récupérer un emplacement de pacte", A, "Vous récupérez un emplacement de sort "
                                                                 "d'occultiste. Une fois par repos long.", aube=1, rend="pacte")]
EFFETS_NORM = {norm(k): v for k, v in EFFETS.items()}

# « Touché ! » : `avec` arme = l'arme magique tenue, bâton = l'objet équipé et un bâton en main, tout = n'importe quelle attaque
AU_TOUCHER: dict[str, dict] = {
    "Manteau du chasseur": {"avec": "tout", "nom": "cible déjà blessée", "des": "1d10", "type": "nécrotique", "charges": 1},
    "Bâton percussif": {"avec": "baton", "nom": "force", "des": "1d6", "type": "force", "charges": 1, "max": 3},
    "Bâton de surpuissance": {"avec": "baton", "nom": "Frappe surpuissante", "des": "1d6", "type": "force", "charges": 1},
    "Bâton de flétrissement": {"avec": "baton", "nom": "flétrir", "des": "2d10", "type": "nécrotique", "charges": 1,
                               "js": ("Constitution", 15), "echec": "Désavantage pendant 1 heure aux tests et sauvegardes de Force et de "
                                                                    "Constitution"},
    "Bâton de tonnerre et de foudre": {"avec": "baton", "nom": "Foudre", "des": "2d6", "type": "foudre", "aube": "touche_foudre"},
    "Bâton des collines enracinées": {"avec": "baton", "nom": "lianes, premier coup du tour", "tour": True, "js": ("Force", 12),
                                      "echec": "Entravée jusqu'au début de votre prochain tour"},
    "Lame de cristal": {"avec": "arme", "nom": "regagner autant de PV que les dégâts radiants", "charges": 1,
                       "consigne": "Regagnez autant de PV que le dé de dégâts radiants de l'épée (1d8) vient d'infliger : bouton « Soins »."},
    "Tueuse de géants": {"avec": "arme", "nom": "contre un géant", "js": ("Force", 15), "echec": "Jetée à terre"},
    "Fouet d'immolation": {"avec": "arme", "nom": "rune du feu (réaction)", "des": "1d6", "type": "feu", "aube": "rune"},
}
AU_TOUCHER_2: dict[str, dict] = {
    "Bâton de tonnerre et de foudre": {"avec": "baton", "nom": "Tonnerre", "aube": "touche_tonnerre", "js": ("Constitution", 17),
                                       "echec": "Étourdie jusqu'à la fin de votre prochain tour"},
}
# `crit` : 20 naturel seulement ; `etat` : état minimal de l'objet ; `moitie` : les dés sont ceux du jet de sauvegarde ratés
# (moitié si réussi) ; `chute` : la cible tombe à 0 PV sur un échec, si elle remplit les conditions ; `continu` : dégâts à chaque tour
_POISON = {"avec": "arme", "groupe": "objet_poison"}
AU_TOUCHER_3: list[tuple[str, dict]] = [
    ("Fouet des ombres", dict(_POISON, nom="Venin de serpent", js=("Constitution", (13, 15, 17)), js_degats=("3d6", "poison"), moitie=True,
                              echec="3d6 dégâts de poison (moitié si réussi)")),
    ("Fouet des ombres", dict(_POISON, nom="Yeux morts", aube="yeux_morts", js=("Constitution", (13, 15, 17)),
                              echec="Empoisonnée et aveuglée pendant 1 heure")),
    ("Fouet des ombres", dict(_POISON, nom="Sang de goule", etat=1, aube="sang_goule", js=("Constitution", (13, 15, 17)),
                              echec="Empoisonnée et paralysée pendant 1 minute." + REPET)),
    ("Fouet des ombres", dict(_POISON, nom="Larmes de cockatrice", etat=2, aube="larmes", js=("Constitution", (13, 15, 17)),
                              echec="Entravée jusqu'à la fin de son prochain tour",
                              consigne="Si le jet est raté, la cible refait un jet de Constitution DD 17 à la fin de son prochain tour : raté, elle est "
                                       "pétrifiée 24 heures (MJ : posez l'état).")),
    ("Épée mordante", {"avec": "arme", "nom": "Blessure profonde : 1d4 nécrotique au début de chacun de ses tours, jusqu'à un jet de Constitution DD 15",
                       "tour": True, "coche": True,
                       "continu": {"n": "Blessure profonde", "i": "🩸", "f": "1d4", "ty": "nécrotique", "q": "debut", "js": "apres", "c": "Constitution",
                                   "dd": 15, "st": "soigner", "tc": "Médecine", "td": 15, "cum": True}}),
    ("Voleuse des neuf vies", {"avec": "arme", "crit": True, "coche": True, "nom": "vol de vie, cible à moins de 100 PV", "js": ("Constitution", 15),
                               "echec": "Tuée sur le coup", "chute": {"max": 99, "sauf": ["mort-vivant", "artificiel"]},
                               "consigne": "Si la cible meurt de ce jet, l'épée perd 1 de ses 1d8 + 1 charges (à noter avec le MJ). Sans charge, ce pouvoir "
                                           "n'existe plus."}),
    ("Masse d'anéantissement", {"avec": "arme", "coche": True, "nom": "détruire un fiélon ou un mort-vivant à 25 PV ou moins", "js": ("Sagesse", 15),
                                "echec": "Détruite ; réussi : effrayée jusqu'à la fin de votre prochain tour",
                                "chute": {"max": 25, "types": ["fielon", "mort-vivant"], "peur": True}}),
    ("Marteau de tonnerre", {"avec": "arme", "crit": True, "coche": True, "nom": "Fléau des géants, contre un géant", "js": ("Constitution", 17),
                             "echec": "Meurt", "chute": {"types": ["geant"]}}),
    ("Fendeur d'orcs", {"avec": "arme", "crit": True, "coche": True, "nom": "contre un orc", "js": ("Constitution", 17), "echec": "Tombe à 0 PV",
                        "chute": {"types": ["orc"]}}),
    ("Arme de courroux du dragon", {"avec": "arme", "crit": True, "coche": True, "nom": "20 naturel : 5 dégâts autour de la cible",
                                    "consigne": "Chaque créature de votre choix à 1,50 m ou moins de la cible subit 5 dégâts du type du souffle : le MJ les "
                                                "retire sur leurs jetons."}),
    ("Mortier et Pilon de Baba Yaga", {"avec": "baton", "nom": "force du pilon", "des": "1d8", "type": "force", "charges": 1, "max": 3}),
    ("Sceptre de puissance seigneuriale", {"avec": "arme", "nom": "Drain de vie", "aube": "touche_drain", "js": ("Constitution", 17),
                                           "js_degats": ("4d6", "nécrotique"), "echec": "4d6 dégâts nécrotiques",
                                           "consigne": "Si le jet est raté, regagnez la moitié des dégâts nécrotiques : bouton « Soins »."}),
    ("Sceptre de puissance seigneuriale", {"avec": "arme", "nom": "Paralyser", "aube": "touche_paralysie", "js": ("Force", 17),
                                           "echec": "Paralysée pendant 1 minute." + REPET}),
    ("Main de Vecna", {"avec": "tout", "melee": True, "nom": "attaque de cette main", "des": "2d8", "type": "froid", "coche": True}),
    ("Gantelets de pugilat draconique", {"avec": "mains", "nom": "force", "des": "1d6", "type": "force", "coche": True}),
] + [("Fléau de Tiamat", {"avec": "arme", "nom": "souffle", "des": "5d4", "type": t, "groupe": "objet_charges"})
     for t in ELEMENTS]
_HIT = [(norm(k), k, v) for d in (AU_TOUCHER, AU_TOUCHER_2) for k, v in d.items()] + [(norm(k), k, v) for k, v in AU_TOUCHER_3]

_ETATS = {
    "objet_tempete": ("Avatar de la tempête (ceinture)", "⛈️", "1 minute", "Immunité à la foudre et au tonnerre ; vos coups infligent du tonnerre "
                      "(contondant) ou de la foudre (perforant, tranchant).", {"immunites": ["foudre", "tonnerre"]}),
    "objet_ardent": ("Bouclier ardent", "🔥", "1 minute", "Immunité au feu ; coup de bouclier et feu purificateur disponibles.", {"immunites": ["feu"]}),
    "objet_vipere": ("Serpent animé", "🐍", "1 minute", "La tête du bâton mord (allonge 1,50 m). CA 15, 20 PV : à 0, le bâton est détruit.",
                     {"notes": ["Morsure du serpent disponible"]}),
    "objet_scintillant": ("Robe scintillante", "🌈", "Jusqu'à la fin de votre prochain tour", "Les créatures qui vous voient ont le désavantage "
                          "contre vous.", {"notes": ["Attaques contre vous : désavantage"]}),
    "objet_bottes_rapidite": ("Bottes de rapidité", "👢", "10 minutes", "Vitesse de marche doublée ; attaques d'opportunité contre vous avec "
                              "désavantage.", {"vitesse_mult": 2.0, "notes": ["Attaques d'opportunité contre vous : désavantage"]}),
    "objet_vol": ("Vol (objet magique)", "🪽", "10 minutes", "Vitesse de vol égale à votre vitesse de marche.", {"vol": "marche"}),
    "objet_ailes": ("Ailes de la cape", "🪽", "1 heure", "Vitesse de vol de 18 m.", {"vol": 18.0}),
    "objet_nuage": ("Forme de nuage", "☁️", "1 minute", "Vol 18 m ; résistance aux dégâts contondants, perforants et tranchants.",
                    {"vol": 18.0, "resistances": ["contondant", "perforant", "tranchant"]}),
    "objet_bouclier_anime": ("Bouclier animé", "🛡️", "1 minute", "Le bouclier flotte et protège sans occuper de main ; s'arrête par une action "
                             "bonus.", {"notes": ["Vos deux mains sont libres"]}),
    "objet_poings": ("Poings spectraux", "👊", "1 minute", "Vos frappes à mains nues portent à 9 m pendant votre tour. Attaque d'opportunité à mains "
                     "nues réussie : jet de Force (DD 8 + maîtrise + Force) ou à terre.", {"notes": ["Mains nues : allonge 9 m pendant votre tour"]}),
    "objet_invulnerable": ("Armure d'invulnérabilité", "💎", "10 minutes", "Immunité aux dégâts non magiques.",
                           {"immunites": ["contondants non magiques", "perforants non magiques", "tranchants non magiques"]}),
}
for _k, (_n, _i, _d, _t, _m) in _ETATS.items():
    FX.EFFECTS[_k] = {"nom": _n, "icone": _i, "categorie": "Bonus", "source": "Objet magique", "duree": _d, "concentration": False,
                      "description": _t, "mods": _m}


def _at(value: Any, index: int) -> Any:
    return value[min(max(index, 0), len(value) - 1)] if isinstance(value, tuple) else value


def times(formula: str, n: int) -> str:
    """« 2d10 » × 3 -> « 6d10 »."""
    count, sides = formula.split("d", 1)
    return "{}d{}".format(int(count or 1) * n, sides)


class ItemEffectsMixin:
    """Mélangé à Engine."""

    def _item_dc(self, dc: Any) -> int:
        if dc == "sorts":
            return self.save_dc_for("SORT")
        return 8 + self.prof + self.mod(dc) if isinstance(dc, str) else int(dc)

    def item_uses_left(self, entry: dict, total: int, key: str) -> int:
        return max(0, int(total) - int((entry.get("usages") or {}).get(key, 0)))

    def spend_item_use(self, entry: dict, key: str) -> None:
        uses = dict(entry.get("usages") or {})
        uses[key] = int(uses.get(key, 0)) + 1
        entry["usages"] = uses

    def exact_item_powers(self, i: int, e: dict, item: dict, label: str, charges: int, rules: dict) -> Optional[list[dict]]:
        """Capacités de la table (None : objet absent, lecture générique du texte)."""
        rows = EFFETS_NORM.get(norm(item.get("nom", "")))
        if rows is None:
            return None
        key, stage, out = e.get("uid") or "i{}".format(i), self.evolution_index(e), []
        for p in rows:
            if p.get("etat") and stage < p["etat"] or p.get("etat_max") and stage > p["etat_max"] or p.get("arme") and self.held_item_slot(e) is None or \
                    p.get("vecna") and not self.vecna_pair():
                continue
            row = {"id": "objet:{}:{}".format(key, p["cle"]), "entree": i, "objet": label, "nom": "{} — {}".format(p["nom"], label),
                   "type": p["type"], "sort": p.get("sort", ""), "niveau": 9 if p.get("sort") else 0, "jours": p.get("jours", 0), "charges": charges if p["cout"] else 0, "cout": p["cout"],
                   "multi": bool(p.get("max")), "max": p.get("max", 0), "elements": "", "destruction": rules["destroy"],
                   "effet": p.get("effet", ""), "consomme": bool(p.get("consomme")), "exige": p.get("exige", ""), "cle": p["cle"],
                   "rend": p.get("rend", "")}
            if p.get("aube") or p.get("ecaille"):         # l'écharpe partage ses trois écailles
                row.update(aube=self.prof if p.get("aube") == "maitrise" else p.get("aube") or 3,
                           usage="ecailles" if p.get("ecaille") else p["cle"])
            rule: dict = {"nom": p["nom"], "vise": p.get("vise"), "fois": p.get("fois", 1), "soin": p.get("soin", ""),
                          "reste": p.get("reste", ""), "effet": bool(p.get("effet")), "recul": bool(p.get("recul"))}
            if p.get("arme"):                             # attaque complète avec l'arme tenue
                rule.update(arme=e.get("uid"), lancer=bool(p.get("lancer")))
            text = p["texte"]
            if p.get("degats"):
                kind = p["degats"][1] if p["degats"][1] != "souffle" else e.get("resistance_choisie") or "force"
                rule.update(degats=_at(p["degats"][0], stage), type_degats="" if isinstance(kind, tuple) else kind,
                            choix=list(kind) if isinstance(kind, tuple) else [])
            if p.get("attaque"):
                atk = p["attaque"]
                rule["attaque"] = max(self.prof + max(self.mod("Force"), self.mod("Dextérité")), self.save_dc_for("SORT") - 8) \
                    if atk == "toucher" else atk if isinstance(atk, int) else self.prof + (max(self.mod("Force"), self.mod("Dextérité"))
                                                                                if atk == "corps" else self.mod(atk))
            if p.get("js"):
                rule["js"] = self._item_save(p["js"], stage, p.get("echec", ""), rule, item)
                text += " Jet de {} DD {}{}.".format(rule["js"]["carac"], rule["js"]["dd"], self._item_save_words(rule))
            elif rule.get("degats") and rule["degats"] not in text:
                text += " {} {}.".format(rule["degats"], rule["type_degats"]).replace("  ", " ")
            if p.get("suite"):
                more = p["suite"].get("degats")
                extra = {"degats": more[0], "type_degats": more[1]} if more else {}
                rule["suite"] = dict(extra, js=self._item_save(p["suite"]["js"], stage, p["suite"].get("echec", ""), extra, item))
                if p["suite"].get("chute"):
                    rule["suite"]["js"]["chute"] = dict(p["suite"]["chute"])
            out.append(dict(row, regle=rule, description=text))
        return out

    def _item_save(self, js: tuple, stage: int, fail: str, rule: dict, item: dict) -> dict:
        return {"carac": js[0], "dd": self._item_dc(_at(js[1], stage)), "succes": js[2],
                "echec": fail or ("Dégâts" if rule.get("degats") else ""), "reussite": "", "source": item.get("nom", "")}

    @staticmethod
    def _item_save_words(rule: dict) -> str:
        words = " : {}".format(" ".join(x for x in (rule.get("degats", ""), rule.get("type_degats") or "(type au choix)") if x)) \
            if rule.get("degats") else ""
        fail = rule["js"]["echec"].rstrip(".")
        if fail and fail != "Dégâts":
            words += " ; échec : " + fail[0].lower() + fail[1:]
        return words + (" ; moitié des dégâts si réussi" if rule["js"]["succes"] == "moitie" else "")

    def item_power_refusal(self, p: dict) -> str:
        """Raison qui empêche la capacité (utilisée aujourd'hui, objet pas encore activé), « » sinon."""
        entry = self.ch.objets_magiques[p["entree"]]
        if p.get("aube") and self.item_uses_left(entry, p["aube"], p["usage"]) < 1:
            return "Déjà utilisé : revient au repos long (à l'aube)."
        gem = p.get("gemme") and (entry.get("gemmes") or {}).get(p["gemme"][0])
        if gem == 0:
            return "Plus de {} sur le heaume.".format(p["gemme"][0])
        if p.get("jours") and entry.get("attente"):
            return "Encore {} jour{} (repos longs) à attendre.".format(entry["attente"], "s" * (int(entry["attente"]) > 1))
        if p.get("exige") and p["exige"] not in self.ch.effets_actifs:
            return "Activez d'abord : {}.".format(FX.EFFECTS[p["exige"]]["nom"])
        if norm(entry.get("nom", "")).startswith("marteau de tonnerre") and not self.thunder_hammer():
            return "Portez aussi un ceinturon de force de géant et les gantelets de puissance d'ogre."
        if p.get("rend") == "pacte" and (not self.pact()[0] or self.ch.pacte_utilises < 1):
            return "Aucun emplacement de pacte à récupérer."
        if p.get("rend") == "inspiration" and self.resource_used("inspiration") < 1:
            return "Aucune Inspiration bardique à récupérer."
        return ""

    def give_back(self, what: str) -> str:
        """Tambour de cadence, Sceptre du gardien des pactes : une utilisation récupérée."""
        if what == "pacte":
            self.ch.pacte_utilises = max(0, self.ch.pacte_utilises - 1)
            return " Un emplacement de pacte récupéré."
        self.set_resource_used("inspiration", max(0, self.resource_used("inspiration") - 1))
        return " Une Inspiration bardique récupérée."

    def wears_magic(self, start: str) -> bool:
        """Objet porté (harmonisé s'il le faut) dont le nom normalisé commence par `start`."""
        return any(norm(e.get("nom", "")).startswith(start) and e.get("equipe") and not e.get("detruit") and
                   (e.get("harmonise") or not self.needs_attunement(e)) for e in self.ch.objets_magiques)

    # ------------------------------------------------------------------ Œil et Main de Vecna
    def vecna_pair(self) -> bool:
        return self.wears_magic("main de vecna") and self.wears_magic(norm("Œil de Vecna"))

    def split_vecna(self) -> None:
        """L'ancien objet double devient la Main et l'Œil (à la fin, l'ordre du sac ne bouge pas), chacun avec ses 8 charges."""
        for e in list(self.ch.objets_magiques):
            if norm(e.get("nom", "")) == norm("Oeil et Main de Vecna"):
                eye = dict(e, nom="Œil de Vecna")
                eye.pop("charges_utilisees", None)
                e["nom"] = "Main de Vecna"
                self.ch.objets_magiques.append(eye)

    def vecna_price(self, entry: dict, p: dict) -> str:
        """Ce que coûte un sort de l'Œil (5 % : Vecna prend le corps) ou de la Main (suggestion sur le porteur)."""
        if p.get("jours"):
            entry["attente"] = roll_dice(str(p["jours"]))
        name = norm(entry.get("nom", ""))
        if not p.get("cout") or not p.get("sort"):
            return ""
        if name == "main de vecna":
            return " ⚠ La Main lance Suggestion sur vous : jet de Sagesse DD 18, raté, vous commettez l'acte mauvais que le MJ vous souffle."
        if name == norm("Œil de Vecna"):
            d = random.randint(1, 100)
            return " d100 = {} : {}".format(d, "☠ Vecna dévore votre âme et prend votre corps, le personnage passe au MJ." if d <= 5 else
                                             "Vecna ne se manifeste pas (5 ou moins l'aurait fait).")
        return ""

    def vecna_turn_start(self) -> list[str]:
        if not self.vecna_pair() or self.ch.pv_actuels < 1:
            return []
        got = self.heal(random.randint(1, 10))
        return ["Œil et Main de Vecna : +{} PV".format(got)] if got else []

    def thunder_hammer(self) -> str:
        """Fléau des géants (Marteau de tonnerre) : +4 en Force, tant qu'on porte aussi un ceinturon de force de géant et les gantelets
        de puissance d'ogre ; sans eux, le marteau n'a que son +1."""
        worn = [norm(e.get("nom", "")) for e in self.ch.objets_magiques if e.get("equipe") and not e.get("detruit")]
        parts = ("marteau de tonnerre", "ceinturon de force de", "gantelets de puissance d'ogre")
        return "Marteau de tonnerre : Force +4" if all(any(w.startswith(p) for w in worn) for p in parts) else ""

    def held_item_slot(self, entry: dict) -> Optional[dict]:
        """Case d'arme qui tient cet objet."""
        uid = entry.get("uid")
        return next((s for s in self.ch.armes_cac + self.ch.armes_distance if uid and s.get("objet") == uid), None)

    def item_type_choices(self, power_id: str) -> list[str]:
        """Types de dégâts au choix de cette capacité."""
        p = next((x for x in self.magic_item_powers() if x["id"] == power_id), None) if power_id.startswith("objet:") else None
        return list(((p or {}).get("regle") or {}).get("choix") or [])

    def spent_rule(self, p: dict, spent: int) -> dict:
        """Règle de la capacité pour ce qui vient d'être dépensé : dés par charge, type choisi."""
        rule = dict(p["regle"])
        if p.get("max") and rule.get("degats"):
            rule["degats"] = times(rule["degats"], spent)
        if rule.get("recul"):                             # Anneau du bélier : 1,50 m par charge
            rule["pousse"] = spent
        choice, self.tile_choice = getattr(self, "tile_choice", None), None
        if rule.get("choix"):
            rule["type_degats"] = choice if choice in rule["choix"] else rule["choix"][0]
        return rule

    @staticmethod
    def item_damage_spec(title: str, rule: dict) -> Any:
        """Dégâts de la règle ; « contondant + feu » : un morceau de formule par type."""
        from . import dice as D
        kinds, pieces = rule.get("type_degats", "").split(" + "), rule["degats"].split(" + ")
        return D.DamageSpec(title, rule["degats"], kinds[0], save=dict(rule.get("js") or {}),
                            parts=list(zip(pieces, kinds)) if len(kinds) > 1 else [])

    # ------------------------------------------------------------------ « Touché ! »
    def item_on_hit(self, slot: Optional[dict], crit: bool = False) -> list[dict]:
        if not slot:
            return []
        held, _item = self._slot_magic(slot)
        staff, out = norm(slot.get("nom", "")).startswith("baton"), []
        for i, e in enumerate(self.ch.objets_magiques):
            item = self.entry_item(e) if e.get("equipe") and not e.get("detruit") else None
            if not item or (item.get("lien") and not e.get("harmonise")):
                continue
            name, label = norm(item.get("nom", "")), self.magic_display_name(e)
            for n, (known, _k, o) in enumerate(_HIT):
                if known != name or (o["avec"] == "arme" and e is not held) or \
                        (o["avec"] == "baton" and not staff and e is not held) or (o["avec"] == "mains" and slot.get("nom") != "Mains nues") or \
                        o.get("melee") and self.is_ranged_attack(slot) or o.get("crit") and not crit or o.get("etat") and self.evolution_index(e) < o["etat"] or \
                        name == "marteau de tonnerre" and not self.thunder_hammer():
                    continue
                total = item_total(item) if o.get("charges") else 0
                left = self.item_charges_left(e, total)
                if o.get("charges") and left < 1 or o.get("aube") and self.item_uses_left(e, 1, o["aube"]) < 1:
                    continue
                turn = "objet_touche:{}".format(n) if o.get("tour") else ""
                if turn and self.per_turn_used(turn):
                    continue
                for c in range(1, min(left, o.get("max", 1)) + 1 if o.get("charges") else 2):
                    dice = times(o["des"], c) if o.get("des") else ""
                    row = {"key": "objet:{}:{}:{}".format(i, n, c), "label": "{} — {}{}{}".format(
                        label, o["nom"], " : {} {}".format(dice, o["type"]) if o.get("des") else "",
                        " ; JS de {} DD {}, sinon {}".format(o["js"][0], self._stage_dc(o, e), o["echec"][0].lower() + o["echec"][1:])
                        if o.get("js") else ""),
                        "dice": dice, "type": o.get("type", ""), "action": "", "niveau": 0,
                        "cout": "{} charge{} ({} / {})".format(c, "s" * (c > 1), left, total) if o.get("charges") else
                                "1 fois par tour" if turn else "1 fois par jour" if o.get("aube") else ""}
                    if o.get("charges"):
                        row.update(charge_objet=i, charge_total=total, charge_n=c)
                    if o.get("max"):
                        row["groupe"] = "objet_charges"
                    if o.get("aube"):
                        row["usage_objet"] = (i, o["aube"])
                    if turn:
                        row["tour"] = turn
                    for k in ("consigne", "coche", "groupe", "continu"):
                        if o.get(k):
                            row[k] = o[k]
                    if o.get("js"):
                        row["save"] = {"carac": o["js"][0], "dd": self._stage_dc(o, e), "succes": "moitie" if o.get("moitie") else "aucun",
                                       "echec": o["echec"], "reussite": "", "source": label}
                        if o.get("js_degats"):
                            row["save"].update(des=o["js_degats"][0], type=o["js_degats"][1], moitie=bool(o.get("moitie")))
                        if o.get("chute"):
                            row["save"]["chute"] = dict(o["chute"])
                    out.append(row)
        return out

    def _stage_dc(self, o: dict, entry: dict) -> int:
        return int(_at(o["js"][1], max(0, self.evolution_index(entry))))

    # ------------------------------------------------------------------ « On m'attaque ! »
    def item_defenses(self, stage: str, melee: Optional[bool]) -> list[dict]:
        out = []
        for p in self.magic_item_powers():
            kind = {("critique", "attaque"): ("Emblème gardien", "normal", 0),
                    ("attraper", "degats"): ("Gants piégeurs", "reduction", "1d10{:+d}".format(self.mod("Dextérité")))}.get(
                        (p.get("cle", ""), stage))
            if kind is None or (p["cle"] == "attraper" and melee) or \
                    p["cout"] and self.item_charges_left(self.ch.objets_magiques[p["entree"]], p["charges"]) < p["cout"]:
                continue
            what = "le critique devient un coup normal, 1 charge" if kind[1] == "normal" else "arme à distance : −1d10 − Dextérité aux dégâts"
            out.append({"key": p["id"], "label": "{} ({})".format(kind[0], what), "effet": kind[1], "valeur": kind[2], "cout": "réaction",
                        "action": "", "objet": p["id"]})
        return out


def item_total(item: dict) -> int:
    from .magic_gear import item_charge_total
    return item_charge_total(item.get("description", "") or "")
