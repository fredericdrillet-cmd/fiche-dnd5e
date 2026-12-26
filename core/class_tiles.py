"""
Tuiles d'actions de classe et de sous-classe (v39) — Manuel des joueurs, Xanathar, Tasha.

Complète data/Actions_Classes.json (actions de base : Rage, Ki, Second souffle, Châtiment…) avec les capacités
ACTIVES de chaque classe et sous-classe du corpus : action, action bonus, réaction ou capacité « Spécial » (ajoutée à
une attaque, un jet). Chaque entrée devient une tuile cliquable de l'onglet Combat et suit le flux unifié :

    - ressource propre (« uses ») : compteur créé automatiquement, décompté à l'usage, tuile grisée à 0 ;
      total = entier, « BM » (bonus de maîtrise), « MOD:Carac » (modificateur, minimum 1), « NIV » (niveau de classe) ;
    - ressource de classe existante (« cout ») : rage, ki, points de sorcellerie, dés de supériorité, inspiration…
    - dégâts / soins (« degats », éventuellement par paliers de niveau de classe), jet de sauvegarde (« js » : DD
      calculé), attaque avec l'arme équipée (« attaque_arme ») ou arme naturelle (« naturelle »).
Les sous-classes hors corpus (homebrew / autres suppléments) ne sont pas traitées ici.
"""
from __future__ import annotations

import math
import re
from typing import Optional

from .rules import norm
from .features_2024 import sub_norm_of

LONG, SHORT = "repos long", "repos court"


def T(tid, nom, icone, classe, sc, niveau, kind, desc, uses=None, recover=LONG, degats="", type_degats="",
      cout=None, effet="", js="", js_carac="", attaque_arme=False, naturelle=None, par_tour=False, requiert="",
      soin=False, ui="", jusqua=0, **extra):
    """extra (v53) : pv_temp_des (formule lancée et appliquée), concentration (True), bascule (True : l'effet
    s'active / se termine), soin_fixe, partage (id d'une autre tuile dont les utilisations sont partagées)."""
    return dict({"id": "cap:" + tid, "nom": nom, "icone": icone, "classe": classe, "sc": sc, "niveau": niveau,
            "type": kind, "description": desc, "uses": uses, "recover": recover, "degats": degats,
            "type_degats": type_degats, "cout": cout or {}, "effet": effet, "js": js, "js_carac": js_carac,
            "attaque_arme": attaque_arme, "naturelle": naturelle, "par_tour": par_tour, "requiert_effet": requiert,
            "soin": soin, "ui": ui, "jusqua": jusqua}, **extra)


INSP = {"ressource": "inspiration", "n": 1}
KI = {"ressource": "ki", "n": 1}
SORC = {"ressource": "sorcellerie", "n": 1}
CONDUIT = {"ressource": "conduit", "n": 1}

# v69 : Forme étoilée (Cercle des Astres) — effets des constellations, et marque « constellation choisie ce tour-ci »
STARRY = ["constellation_archer", "constellation_calice", "constellation_dragon"]
STARRY_TURN = "cap:constellation"

TILES = [
    # ================================================================== BARBARE
    T("frenesie", "Attaque de frénésie", "😡", "Barbare", "berserker", 3, "Action bonus",
      "En rage frénétique : une attaque d'arme au corps à corps par une action bonus à chacun de vos tours (un niveau "
      "d'épuisement à la fin de la rage).", attaque_arme=True, requiert="rage"),
    T("presence_intimidante", "Présence intimidante", "😱", "Barbare", "berserker", 10, "Action",
      "Une créature à 9 m doit réussir un JS de Sagesse ou être effrayée jusqu'à la fin de votre prochain tour.",
      js="CHA", js_carac="Sagesse"),
    T("represailles", "Représailles", "↩️", "Barbare", "berserker", 14, "Réaction",
      "Quand une créature à 1,50 m vous inflige des dégâts : une attaque d'arme au corps à corps contre elle.",
      attaque_arme=True),
    T("bouclier_esprit", "Bouclier spirituel", "👻", "Barbare", "gardien ancestral", 6, "Réaction",
      "En rage, quand une autre créature à 9 m subit des dégâts : réduisez-les du résultat des dés.",
      degats={6: "2d6", 10: "3d6", 14: "4d6"}, requiert="rage"),
    T("aura_desert", "Aura de tempête : désert", "🔥", "Barbare", "desert", 3, "Action bonus",
      "En rage : chaque autre créature de votre choix dans l'aura de 3 m subit des dégâts de feu.",
      degats={3: "2", 5: "3", 10: "4", 15: "5", 20: "6"}, type_degats="feu", requiert="rage"),
    T("aura_mer", "Aura de tempête : mer", "🌊", "Barbare", "mer", 3, "Action bonus",
      "En rage : une créature de votre choix dans l'aura (3 m) fait un JS de Dextérité, foudre, moitié si réussite.",
      degats={3: "1d6", 10: "2d6", 15: "3d6", 20: "4d6"}, type_degats="foudre", js="CON", js_carac="Dextérité",
      requiert="rage"),
    T("aura_toundra", "Aura de tempête : toundra", "❄️", "Barbare", "toundra", 3, "Action bonus",
      "En rage : chaque créature de votre choix dans l'aura (3 m) gagne des PV temporaires.",
      degats={3: "2", 5: "3", 10: "4", 15: "5", 20: "6"}, requiert="rage"),
    T("presence_zelee", "Présence zélée", "📯", "Barbare", "zelote", 10, "Action bonus",
      "Jusqu'à 10 créatures à 18 m ont l'avantage aux jets d'attaque et de sauvegarde jusqu'au début de votre "
      "prochain tour.", uses=1),
    T("morsure_bete", "Forme de la bête : morsure", "🦷", "Barbare", "bete", 3, "Action",
      "En rage : attaque de morsure (Force) ; une fois par tour, si vous avez moins de la moitié de vos PV, vous "
      "regagnez des PV égaux à votre bonus de maîtrise.", naturelle=("1d8", "perforant"), requiert="rage"),
    T("griffes_bete", "Forme de la bête : griffes", "🐾", "Barbare", "bete", 3, "Action",
      "En rage : attaque de griffes (Force) ; une fois par tour, une attaque de griffes supplémentaire.",
      naturelle=("1d6", "tranchant"), requiert="rage"),
    T("queue_bete", "Forme de la bête : queue", "🦎", "Barbare", "bete", 3, "Action",
      "En rage : attaque de queue (allonge 3 m, Force) ; réaction : +1d8 à la CA contre une attaque.",
      naturelle=("1d8", "perforant"), requiert="rage"),
    T("queue_parade", "Queue : dévier le coup", "🦎", "Barbare", "bete", 3, "Réaction",
      "En rage, avec la queue pour arme naturelle : quand une créature à 3 m vous touche avec une attaque, 1d8 s'ajoute à "
      "votre CA contre cette attaque.", degats="1d8", requiert="rage"),
    T("conscience_magique", "Conscience magique", "✨", "Barbare", "magie sauvage", 3, "Action",
      "Vous percevez les sorts et objets magiques à 18 m jusqu'à la fin de votre prochain tour.", uses="BM"),
    # ================================================================== BARDE
    T("contre_charme", "Contre-charme", "🎶", "Barde", "", 6, "Action",
      "Jusqu'à la fin de votre prochain tour, vous et vos alliés à 9 m avez l'avantage aux JS contre l'état charmé ou "
      "effrayé."),
    T("mots_cinglants", "Mots cinglants", "🗯", "Barde", "savoir", 3, "Réaction",
      "Une créature à 18 m réussit une attaque, un test ou un jet de dégâts : soustrayez le dé d'inspiration.",
      cout=INSP, degats="{INSPIRATION}"),
    T("inspiration_combat", "Inspiration au combat", "⚔️", "Barde", "vaillance", 3, "Spécial",
      "Une créature inspirée ajoute le dé à ses dégâts, ou à sa CA contre une attaque (réaction).", cout=INSP,
      degats="{INSPIRATION}"),
    T("fioriture_defensive", "Fioriture défensive", "🗡", "Barde", "epees", 3, "Spécial",
      "Quand vous touchez : ajoutez le dé d'inspiration aux dégâts et à votre CA jusqu'au début de votre prochain "
      "tour.", cout=INSP, attaque_arme=True, degats="{INSPIRATION}"),
    T("fioriture_tranchante", "Fioriture tranchante", "🗡", "Barde", "epees", 3, "Spécial",
      "Quand vous touchez : le dé d'inspiration s'ajoute aux dégâts de la cible et d'une autre créature à 1,50 m.",
      cout=INSP, attaque_arme=True, degats="{INSPIRATION}"),
    T("fioriture_mobile", "Fioriture mobile", "🗡", "Barde", "epees", 3, "Spécial",
      "Quand vous touchez : ajoutez le dé aux dégâts et repoussez la cible de 1,50 m + le dé (en mètres × 0,3).",
      cout=INSP, attaque_arme=True, degats="{INSPIRATION}"),
    T("manteau_inspiration", "Manteau d'inspiration", "🎭", "Barde", "seduction", 3, "Action bonus",
      "Jusqu'à mod. de Charisme créatures à 18 m gagnent des PV temporaires et peuvent se déplacer (réaction) sans "
      "attaque d'opportunité.", cout=INSP, degats={3: "5", 5: "8", 10: "11", 15: "14"}),
    T("manteau_majeste", "Manteau de majesté", "👑", "Barde", "seduction", 6, "Action bonus",
      "Pendant 1 minute (concentration) : Injonction sans emplacement par une action bonus à chaque tour.", uses=1, effet="manteau_majeste",
      concentration=True),
    T("lames_psychiques_barde", "Lames psychiques", "🧠", "Barde", "murmures", 3, "Spécial",
      "Une fois par tour, quand vous touchez : dépensez un dé d'inspiration pour des dégâts psychiques "
      "supplémentaires.", cout=INSP, degats={3: "2d6", 5: "3d6", 10: "5d6", 15: "8d6"}, type_degats="psychique",
      par_tour=True),
    T("paroles_troublantes", "Paroles troublantes", "🗯", "Barde", "eloquence", 3, "Action bonus",
      "Une créature à 18 m soustrait le dé d'inspiration de son prochain jet de sauvegarde.", cout=INSP,
      degats="{INSPIRATION}"),
    T("representation_creation", "Représentation de la création", "🎨", "Barde", "creation", 3, "Action",
      "Créez un objet non magique (valeur ≤ 20 × niveau de barde po). (Ensuite : emplacement de niveau 2+.)", uses=1,
      ou_cout={"emplacement": True, "min": 2}),
    T("representation_animee", "Représentation animée", "🪄", "Barde", "creation", 6, "Action",
      "Animez un objet de taille Grande ou moins : il agit à votre initiative (action bonus pour le commander). "
      "(Ensuite : emplacement de niveau 3+.)", uses=1, ou_cout={"emplacement": True, "min": 3}),
    # ================================================================== CLERC
    T("intervention_divine", "Intervention divine", "🙏", "Clerc", "", 10, "Action",
      "Implorez l'aide de votre divinité : réussite si d100 ≤ niveau de clerc (automatique au niveau 20) ; 7 jours "
      "d'attente en cas de succès, un repos long sinon.", uses=1, degats="1d100"),
    T("pretre_guerre", "Prêtre de guerre", "⚔️", "Clerc", "guerre", 1, "Action bonus",
      "Après l'action Attaquer : une attaque d'arme supplémentaire.", uses="MOD:Sagesse", attaque_arme=True),
    T("eclat_protecteur", "Éclat protecteur", "💡", "Clerc", "lumiere", 1, "Réaction",
      "Un attaquant à 9 m que vous voyez a le désavantage à son jet d'attaque.", uses="MOD:Sagesse"),
    T("courroux_tempete", "Courroux de la tempête", "⛈", "Clerc", "tempete", 1, "Réaction",
      "Une créature à 1,50 m vous touche : JS de Dextérité, foudre ou tonnerre (moitié si réussite).",
      uses="MOD:Sagesse", degats="2d8", type_degats="foudre ou tonnerre", js="SAG", js_carac="Dextérité"),
    T("benediction_escroc", "Bénédiction de l'escroc", "🎭", "Clerc", "ruse", 1, "Action",
      "Une créature consentante a l'avantage aux tests de Dextérité (Discrétion) pendant 1 heure."),
    T("benediction_forge", "Bénédiction de la forge", "🔨", "Clerc", "forge", 1, "Spécial",
      "Fin d'un repos long : une arme ou une armure devient magique (+1).", uses=1),
    T("yeux_tombe", "Yeux de la tombe", "💀", "Clerc", "tombe", 1, "Action",
      "Vous savez où se trouvent les morts-vivants à 18 m jusqu'à la fin de votre prochain tour.",
      uses="MOD:Sagesse"),
    T("sentinelle_mort", "Sentinelle aux portes de la mort", "⚰️", "Clerc", "tombe", 6, "Réaction",
      "Un coup critique contre vous ou un allié à 9 m devient un coup normal.", uses="MOD:Sagesse"),
    T("lien_enhardissant", "Lien enhardissant", "🕊", "Clerc", "paix", 1, "Action",
      "Jusqu'à BM créatures consentantes à 9 m (vous compris) sont liées 10 minutes : tant qu'une autre créature liée est à "
      "9 m (18 m au niveau 17), chacune ajoute 1d4 à une attaque, un test ou un JS, une fois par tour.", uses="BM"),
    T("lien_protecteur", "Lien protecteur", "🕊", "Clerc", "paix", 6, "Réaction",
      "Une créature liée à 9 m (18 m au niveau 17) subit des dégâts : téléportez-vous à 1,50 m d'elle et subissez les dégâts "
      "à sa place (avec résistance dès le niveau 17). Toute créature liée peut le faire avec sa propre réaction."),
    # ================================================================== DRUIDE
    T("forme_sauvage", "Forme sauvage", "🐺", "Druide", "", 2, "Action",
      "Prenez la forme d'une bête (FP selon votre niveau ; action bonus pour le Cercle de la Lune).",
      cout={"ressource": "forme", "n": 1, "verif_seul": True}, ui="forme_sauvage"),
    T("guerison_lune", "Forme sauvage de combat : soins", "🌙", "Druide", "lune", 2, "Action bonus",
      "Sous forme sauvage : dépensez un emplacement pour regagner 1d8 PV par niveau d'emplacement.",
      cout={"emplacement": True}, degats="{SOINS_LUNE}", soin=True),
    T("baume_cour", "Baume de la Cour d'été", "🌸", "Druide", "reves", 2, "Action bonus",
      "Dépensez des d6 de la réserve (un par niveau de druide, au plus la moitié de votre niveau à la fois) : une créature à 36 m "
      "regagne ces PV, et 1 PV temporaire par dé.", uses="NIV", soin=True,
      variable={"min": 1, "max": {n: n // 2 for n in range(2, 21)}, "par": "1d6"}),
    T("totem_esprit", "Esprit totem", "🐻", "Druide", "berger", 2, "Action bonus",
      "Esprit de l'ours (PV temporaires 5 + niveau), du faucon (avantage par réaction) ou de la licorne (soins) "
      "pendant 1 minute.", uses=1, recover=SHORT),
    # v69 : une tuile par constellation ; l'Archer tire à l'activation, puis par sa propre tuile
    T("forme_etoilee", "Forme étoilée : Archer", "🏹", "Druide", "astres", 2, "Action bonus",
      "Attaque de sort à distance (18 m) : 1d8 + mod. de Sagesse radiants (2d8 au niveau 10). Dépensez une Forme "
      "sauvage : forme étoilée, constellation de l'Archer, 10 minutes ; une flèche tout de suite, puis une par une "
      "action bonus à chacun de vos tours.",
      cout={"ressource": "forme", "n": 1}, degats={2: "1d8+{MOD_SAG}", 10: "2d8+{MOD_SAG}"}, type_degats="radiant",
      effet="constellation_archer", exclut=STARRY, tour_cle=STARRY_TURN, capacite="Carte stellaire & Forme stellaire"),
    T("forme_etoilee_calice", "Forme étoilée : Calice", "🏆", "Druide", "astres", 2, "Action bonus",
      "Dépensez une Forme sauvage : constellation du Calice, 10 minutes. Vos sorts de soins lancés avec un emplacement "
      "rendent des PV en plus (tuile « Calice : soin »).", cout={"ressource": "forme", "n": 1},
      effet="constellation_calice", exclut=STARRY, tour_cle=STARRY_TURN, capacite="Carte stellaire & Forme stellaire"),
    T("forme_etoilee_dragon", "Forme étoilée : Dragon", "🐉", "Druide", "astres", 2, "Action bonus",
      "Dépensez une Forme sauvage : constellation du Dragon, 10 minutes. Un d20 de 9 ou moins compte 10 aux tests "
      "d'Intelligence et de Sagesse et pour garder votre concentration.", cout={"ressource": "forme", "n": 1},
      effet="constellation_dragon", exclut=STARRY, tour_cle=STARRY_TURN, capacite="Carte stellaire & Forme stellaire"),
    T("fleche_etoilee", "Flèche lumineuse (Archer)", "🏹", "Druide", "astres", 2, "Action bonus",
      "Attaque de sort à distance (18 m) : 1d8 + mod. de Sagesse radiants (2d8 au niveau 10), tant que la constellation "
      "de l'Archer brille.", degats={2: "1d8+{MOD_SAG}", 10: "2d8+{MOD_SAG}"}, type_degats="radiant",
      requiert="constellation_archer", capacite="Carte stellaire & Forme stellaire"),
    T("calice_soin", "Calice : soin", "🏆", "Druide", "astres", 2, "Spécial",
      "Après un sort de soins lancé avec un emplacement : une créature à 9 m (vous compris) regagne 1d8 + mod. de "
      "Sagesse PV (2d8 au niveau 10).", degats={2: "1d8+{MOD_SAG}", 10: "2d8+{MOD_SAG}"}, soin=True,
      requiert="constellation_calice", capacite="Carte stellaire & Forme stellaire"),
    T("halo_spores", "Halo de spores", "🍄", "Druide", "spores", 2, "Réaction",
      "Une créature entre ou commence son tour à 3 m : JS de Constitution ou dégâts nécrotiques.",
      degats={2: "1d4", 6: "1d6", 10: "1d8", 14: "1d10"}, type_degats="nécrotique", js="SAG",
      js_carac="Constitution"),
    T("entite_symbiotique", "Entité symbiotique", "🍄", "Druide", "spores", 2, "Action",
      "Dépensez une Forme sauvage : 4 PV temporaires par niveau de druide. Tant qu'il en reste (10 minutes au plus) : dés du Halo "
      "de spores doublés et +1d6 nécrotiques aux attaques d'arme au corps à corps.", cout={"ressource": "forme", "n": 1},
      effet="entite_symbiotique", bascule=True, pv_temp_des={n: str(4 * n) for n in range(2, 21)}),
    T("esprit_feu", "Convocation de l'esprit du feu sauvage", "🔥", "Druide", "fournaises", 2, "Action",
      "Dépensez une Forme sauvage : l'esprit apparaît ; les créatures à 3 m font un JS de Dextérité ou subissent 2d6 "
      "dégâts de feu.", cout={"ressource": "forme", "n": 1}, degats="2d6", type_degats="feu", js="SAG",
      js_carac="Dextérité"),
    # ================================================================== ENSORCELEUR (métamagie : option de classe)
    T("ailes_dragon", "Ailes de dragon", "🐉", "Ensorceleur", "draconique", 14, "Action bonus",
      "Des ailes vous poussent : vitesse de vol égale à votre vitesse actuelle."),
    T("marees_chaos", "Marées du chaos", "🎲", "Ensorceleur", "sauvage", 1, "Spécial",
      "Avantage à un jet d'attaque, test ou jet de sauvegarde.", uses=1),
    T("chance_alteree", "Chance altérée", "🎲", "Ensorceleur", "sauvage", 6, "Réaction",
      "Dépensez 2 points de sorcellerie : ±1d4 au jet d'une créature que vous voyez.",
      cout={"ressource": "sorcellerie", "n": 2}, degats="1d4"),
    T("faveur_dieux", "Faveur des dieux", "✝️", "Ensorceleur", "ame divine", 1, "Spécial",
      "Vous ratez un jet de sauvegarde ou une attaque : ajoutez 2d4.", uses=1, recover=SHORT, degats="2d4"),
    T("chien_presage", "Chien de mauvais augure", "🐕", "Ensorceleur", "ombres", 6, "Action bonus",
      "Dépensez 3 points de sorcellerie : un chien d'ombre poursuit une créature à 36 m (vos sorts lui imposent le "
      "désavantage au JS).", cout={"ressource": "sorcellerie", "n": 3}),
    T("fureur_tempete", "Fureur de la tempête", "⚡", "Ensorceleur", "tempetes", 14, "Réaction",
      "Une créature vous touche au corps à corps : dégâts de foudre égaux à votre niveau d'ensorceleur, JS de Force "
      "ou repoussée de 6 m.", degats="{NIV}", type_degats="foudre", js="CHA", js_carac="Force"),
    T("revelation_chair", "Révélation dans la chair", "🦑", "Ensorceleur", "aberrant", 14, "Action bonus",
      "Dépensez 1+ points de sorcellerie : vol, nage et respiration aquatique, vision des invisibles, ou passage "
      "par les interstices, pendant 10 minutes.", cout=SORC),
    T("retablir_equilibre", "Rétablir l'équilibre", "⚖️", "Ensorceleur", "mecanique", 1, "Réaction",
      "Une créature à 18 m s'apprête à jouer avec avantage ou désavantage : annulez-le.", uses="BM"),
    T("bastion_loi", "Bastion de la loi", "🛡", "Ensorceleur", "mecanique", 6, "Action",
      "Dépensez 1 à 5 points de sorcellerie : vous, ou une créature à 9 m, recevez une protection d'autant de d8 "
      "jusqu'à votre prochain repos long. À chaque dégât subi, la créature protégée lance de ces dés (dépensés) et "
      "retire le total des dégâts.", cout=SORC, variable={"min": 1, "max": "5"}),
    # ================================================================== GUERRIER
    T("inflexible", "Inflexible", "🗿", "Guerrier", "", 9, "Spécial",
      "Relancez un jet de sauvegarde raté (vous devez garder le nouveau résultat).",
      uses={9: 1, 13: 2, 17: 3}),
    T("marque_inebranlable", "Marque inébranlable", "🐎", "Guerrier", "cavalier", 3, "Action bonus",
      "Une créature marquée qui a attaqué un autre que vous : attaque d'arme au corps à corps avec avantage, + la "
      "moitié de votre niveau de guerrier en dégâts.", uses="MOD:Force", attaque_arme=True, degats="{DEMI_NIV}"),
    T("manoeuvre_protectrice", "Manœuvre d'interposition", "🛡", "Guerrier", "cavalier", 7, "Réaction",
      "Une créature à 1,50 m est attaquée : +1d8 à sa CA contre l'attaque (et résistance si elle touche).",
      uses="MOD:Constitution", degats="1d8"),
    T("esprit_combatif", "Esprit combatif", "🏯", "Guerrier", "samourai", 3, "Action bonus",
      "Avantage à vos jets d'attaque d'arme jusqu'à la fin du tour et 5 PV temporaires (10 au niveau 10, 15 au niveau 15).",
      uses=3, effet="esprit_combatif", pv_temp_des={3: "5", 10: "10", 15: "15"}),
    T("lien_arme", "Lien avec l'arme : rappel", "🗡", "Guerrier", "chevalier occulte", 3, "Action bonus",
      "Rappelez instantanément une arme liée (même plan), qui apparaît dans votre main."),
    T("magie_guerre", "Magie de guerre", "✨", "Guerrier", "chevalier occulte", 7, "Action bonus",
      "Après un sort mineur lancé par une action : une attaque d'arme (dès le niveau 18, après n'importe quel sort).",
      attaque_arme=True),
    # ================================================================== MOINE (base complétée)
    T("parade_projectiles", "Parade de projectiles", "🏹", "Moine", "", 3, "Réaction",
      "Une attaque d'arme à distance vous touche : réduisez les dégâts de 1d10 + Dex + niveau de moine ; à 0, "
      "relancez le projectile (1 point de ki).", degats="1d10+{MOD_DEX}+{NIV}"),
    T("chute_ralentie", "Chute ralentie", "🪶", "Moine", "", 4, "Réaction",
      "Réduisez les dégâts de chute de 5 × votre niveau de moine.", degats="{CINQ_NIV}"),
    T("plenitude_corps", "Plénitude du corps", "💚", "Moine", "paume", 6, "Action",
      "Vous regagnez 3 × votre niveau de moine en PV.", uses=1, degats="{TROIS_NIV}", soin=True),
    T("pas_ombre_moine", "Pas de l'ombre", "🌑", "Moine", "ombre", 6, "Action bonus",
      "Dans la pénombre ou les ténèbres : téléportation de 18 m ; avantage à la première attaque au corps à corps "
      "avant la fin du tour."),
    T("tir_kensei", "Tir du kensei", "🏹", "Moine", "kensei", 3, "Action bonus",
      "Jusqu'à la fin du tour, vos attaques à distance avec une arme de kensei infligent 1d4 dégâts "
      "supplémentaires.", effet="tir_kensei"),
    T("balancement_ivre", "Balancement éméché", "🍶", "Moine", "ivre", 6, "Réaction",
      "Une attaque au corps à corps vous rate : 1 point de ki, et elle touche à la place une autre créature à 1,50 m de vous (pas "
      "l'attaquant).",
      cout=KI),
    T("bras_astral", "Bras du moi astral", "👐", "Moine", "astre", 3, "Action bonus",
      "1 point de ki : bras spectraux 10 minutes ; les créatures à 3 m font un JS de Dextérité ou subissent 2 dés "
      "d'arts martiaux de force.", cout=KI, degats="{DEUX_ARTS_MARTIAUX}", type_degats="force", js="SAG",
      js_carac="Dextérité", effet="bras_astraux"),
    T("main_guerison", "Main de guérison", "🤲", "Moine", "misericorde", 3, "Action",
      "1 point de ki (ou à la place d'une frappe du Déluge de coups) : une créature regagne dé d'arts martiaux + "
      "Sagesse PV.", cout=KI, degats="{ARTS_MARTIAUX}+{MOD_SAG}", soin=True),
    T("main_souffrance", "Main de souffrance", "🖐", "Moine", "misericorde", 3, "Spécial",
      "Une fois par tour, frappe à mains nues qui touche : 1 point de ki pour dé d'arts martiaux + Sagesse "
      "nécrotiques.", cout=KI, degats="{ARTS_MARTIAUX}+{MOD_SAG}", type_degats="nécrotique", par_tour=True),
    # ================================================================== OCCULTISTE (patrons)
    T("presence_feerique", "Présence féerique", "🧚", "Occultiste", "archifee", 1, "Action",
      "Cube de 3 m : JS de Sagesse ou charmé / effrayé jusqu'à la fin de votre prochain tour.", uses=1,
      recover=SHORT, js="CHA", js_carac="Sagesse"),
    T("fuite_brumeuse", "Fuite brumeuse", "🌫", "Occultiste", "archifee", 6, "Réaction",
      "Vous subissez des dégâts : invisible et téléporté jusqu'à 18 m.", uses=1, recover=SHORT),
    T("chance_tenebres", "Chance du ténébreux", "😈", "Occultiste", "fielon", 6, "Spécial",
      "Ajoutez 1d10 à un test ou un jet de sauvegarde.", uses=1, recover=SHORT, degats="1d10"),
    T("garde_entropique", "Garde entropique", "🌀", "Occultiste", "grand ancien", 6, "Réaction",
      "Une créature vous attaque : désavantage ; si elle rate, avantage à votre prochaine attaque contre elle.",
      uses=1, recover=SHORT),
    T("lumiere_guerisseuse", "Lumière guérisseuse", "☀️", "Occultiste", "celeste", 1, "Action bonus",
      "Dépensez des d6 de la réserve (1 + niveau d'occultiste) : une créature à 18 m regagne ces PV (au plus mod. "
      "de Charisme dés).", uses="NIV+1", degats="1d6", soin=True),
    T("malediction_lame", "Malédiction de la Lame maudite", "🗡", "Occultiste", "lame maudite", 1, "Action bonus",
      "Maudissez une créature à 9 m pendant 1 minute : + bonus de maîtrise aux dégâts contre elle, critique sur 19-20, "
      "et vous regagnez niveau + Charisme PV si elle meurt.", uses=1, recover=SHORT, degats="{BM}"),
    T("don_elementaire", "Don élémentaire", "🧞", "Occultiste", "genie", 6, "Action bonus",
      "Vitesse de vol de 9 m pendant 10 minutes.", uses="BM", effet="vol_genie"),
    T("tentacule_profondeurs", "Tentacule des profondeurs", "🐙", "Occultiste", "insondable", 1, "Action bonus",
      "Un tentacule spectral apparaît à 18 m ou moins pour 1 minute. Tout de suite : attaque de sort au corps à corps "
      "contre une créature à 3 m de lui, dégâts de froid et vitesse −3 m jusqu'au début de votre prochain tour. Aux tours "
      "suivants : tuile « Tentacule : frapper ».",
      uses="BM", degats={1: "1d8", 10: "2d8"}, type_degats="froid", effet="tentacule_profondeurs"),
    T("tentacule_frappe", "Tentacule : frapper", "🐙", "Occultiste", "insondable", 1, "Action bonus",
      "Tant que le tentacule est là, sans rien dépenser : déplacez-le de 9 m au plus, puis attaque de sort au corps à "
      "corps contre une créature à 3 m de lui, dégâts de froid et vitesse −3 m jusqu'au début de votre prochain tour.",
      degats={1: "1d8", 10: "2d8"}, type_degats="froid", requiert="tentacule_profondeurs",
      capacite="Tentacule des profondeurs"),
    # ================================================================== PALADIN
    T("vengeur_implacable", "Vengeur implacable", "⚔️", "Paladin", "vengeance", 7, "Spécial",
      "Après une attaque d'opportunité qui touche : déplacez-vous de la moitié de votre vitesse sans attaque "
      "d'opportunité."),
    T("aura_gardien", "Aura du gardien", "🛡", "Paladin", "redemption", 7, "Réaction",
      "Une créature à 3 m subit des dégâts : vous les subissez à sa place (sans résistance)."),
    T("nimbe_sacre", "Nimbe sacré", "😇", "Paladin", "devotion", 20, "Action",
      "Pendant 1 minute : lumière vive de 9 m, 10 dégâts radiants aux ennemis qui y commencent leur tour, avantage aux "
      "JS contre les sorts des fiélons et morts-vivants.", uses=1, degats="10", type_degats="radiant"),
    T("champion_antique", "Champion antique", "🌳", "Paladin", "anciens", 20, "Action",
      "Pendant 1 minute : 10 PV regagnés au début de chaque tour, sorts de paladin en action bonus, désavantage aux JS "
      "des ennemis à 3 m contre vos sorts et Conduit divin.", uses=1),
    T("ange_vengeur", "Ange vengeur", "👼", "Paladin", "vengeance", 20, "Action",
      "Pendant 1 heure : ailes (vol 18 m) et aura de menace de 9 m (JS de Sagesse ou effrayé).", uses=1),
    T("conquerant_invincible", "Conquérant invincible", "👑", "Paladin", "conquete", 20, "Action",
      "Pendant 1 minute : résistance à tous les dégâts, une attaque supplémentaire, critiques sur 19-20.", uses=1),
    T("legende_vivante", "Légende vivante", "🏆", "Paladin", "gloire", 20, "Action bonus",
      "Pendant 1 minute : avantage aux tests de Charisme ; une fois par tour, une attaque d'arme ratée touche ; un "
      "JS raté peut être relancé (réaction). Les deux se proposent dans la fenêtre des dés.", uses=1,
      ou_cout={"emplacement": True, "min": 5}),
    T("reprimande_vigilante", "Réprimande vigilante", "👁", "Paladin", "guetteurs", 15, "Réaction",
      "Vous ou une créature à 9 m réussissez un JS d'Intelligence, Sagesse ou Charisme : la source subit des dégâts de "
      "force.", degats="2d8+{MOD_CHA}", type_degats="force"),
    # ================================================================== RÔDEUR
    T("ennemi_jure", "Ennemi juré", "🎯", "Rôdeur", "", 1, "Spécial",
      "Quand vous touchez : la créature devient votre ennemi juré (concentration, 1 minute) ; +dé aux dégâts une "
      "fois par tour.", uses="BM", degats={1: "1d4", 6: "1d6", 14: "1d8"}, par_tour=True),
    T("tueur_colosses", "Tueur de colosses", "🏹", "Rôdeur", "chasseur", 3, "Spécial",
      "Une fois par tour, contre une créature blessée : +1d8 dégâts.", degats="1d8", par_tour=True),
    T("ordre_compagnon", "Commander le compagnon", "🐾", "Rôdeur", "betes", 3, "Action bonus",
      "Votre compagnon animal effectue l'action Attaquer, Foncer, Se désengager ou Aider."),
    T("embuscade_terrible", "Embusqué redoutable", "🌑", "Rôdeur", "traqueur des tenebres", 3, "Spécial",
      "Premier tour du combat : une attaque d'arme supplémentaire, +1d8 dégâts si elle touche.", degats="1d8",
      attaque_arme=True),
    T("guerrier_planaire", "Guerrier planaire", "🌌", "Rôdeur", "horizon", 3, "Action bonus",
      "Votre prochaine attaque d'arme qui touche ce tour inflige des dégâts de force supplémentaires.",
      degats={3: "1d8", 11: "2d8"}, type_degats="force"),
    T("pas_ethere", "Pas éthéré", "👻", "Rôdeur", "horizon", 7, "Action bonus",
      "Plan éthéré jusqu'à la fin du tour (Forme éthérée).", uses=1, recover=SHORT),
    T("proie_tueur", "Proie du tueur", "🎯", "Rôdeur", "tueur de monstres", 3, "Action bonus",
      "Désignez une créature à 18 m : +1d6 dégâts la première fois que vous la touchez à chaque tour.", degats="1d6"),
    T("nemesis_mages", "Némésis des lanceurs", "🚫", "Rôdeur", "tueur de monstres", 11, "Réaction",
      "Une créature lance un sort ou se téléporte : JS de Sagesse ou l'action échoue.", uses=1, recover=SHORT,
      js="SAG", js_carac="Sagesse"),
    T("essaim", "Essaim rassemblé", "🐝", "Rôdeur", "nuees", 3, "Spécial",
      "Une fois par tour, quand vous touchez : +1d6 perforants, repousser de 4,50 m (JS de Force) ou vous déplacer "
      "de 1,50 m.", degats={3: "1d6", 11: "1d8"}, type_degats="perforant", par_tour=True),
    T("frappes_terribles", "Frappes redoutables", "🧚", "Rôdeur", "feerique", 3, "Spécial",
      "Une fois par tour et par créature, quand vous touchez avec une arme : dégâts psychiques supplémentaires.",
      degats={3: "1d4", 11: "1d6"}, type_degats="psychique"),
    T("torsion_seduisante", "Torsion envoûtante", "🌀", "Rôdeur", "feerique", 7, "Réaction",
      "Vous, ou une créature que vous voyez à 36 m, réussissez un JS contre l'état charmé ou effrayé : une autre "
      "créature à 36 m fait un JS de Sagesse ou est charmée ou effrayée (au choix) 1 minute.", js="SAG", js_carac="Sagesse"),
    # ================================================================== ROUBLARD
    T("coup_chance", "Coup de chance", "🍀", "Roublard", "", 20, "Spécial",
      "Une attaque ratée touche, ou un test raté devient un 20.", uses=1, recover=SHORT),
    T("mains_lestes", "Mains lestes", "🫳", "Roublard", "voleur", 3, "Action bonus",
      "Action astucieuse : Escamotage, outils de voleur ou Utiliser un objet."),
    T("maitre_tactique", "Maître tacticien", "🧠", "Roublard", "conspirateur", 3, "Action bonus",
      "Action Aider par une action bonus, sur une créature jusqu'à 9 m."),
    T("escarmoucheur", "Escarmoucheur", "🏃", "Roublard", "eclaireur", 3, "Réaction",
      "Un ennemi termine son tour à 1,50 m : déplacez-vous de la moitié de votre vitesse sans attaque "
      "d'opportunité."),
    T("panache", "Panache", "🎩", "Roublard", "bretteur", 9, "Action",
      "Charisme (Persuasion) contre Sagesse (Perspicacité) : un ennemi a le désavantage contre les autres que vous."),
    T("plaintes_tombe", "Lamentations sépulcrales", "👻", "Roublard", "fantome", 3, "Spécial",
      "Juste après une Attaque sournoise : une seconde créature à 9 m subit la moitié des dés d'Attaque sournoise en "
      "dégâts nécrotiques.", uses="BM", degats="{DEMI_SOURNOISE}", type_degats="nécrotique"),
    # ================================================================== MAGICIEN
    T("protection_projetee", "Protection projetée", "🛡", "Magicien", "abjuration", 6, "Réaction",
      "Une créature à 9 m subit des dégâts : votre Protection arcanique les absorbe."),
    T("regard_hypnotique", "Regard hypnotique", "😵", "Magicien", "enchantement", 2, "Action",
      "Une créature à 1,50 m : JS de Sagesse ou charmée (neutralisée, vitesse 0) jusqu'à la fin de votre prochain "
      "tour.", js="INT", js_carac="Sagesse"),
    T("charme_instinctif", "Charme instinctif", "💫", "Magicien", "enchantement", 6, "Réaction",
      "Une créature à 9 m vous attaque : JS de Sagesse ou elle vise la créature la plus proche (réussite : immunisée 24 heures).",
      js="INT", js_carac="Sagesse"),
    T("moi_illusoire", "Moi illusoire", "🪞", "Magicien", "illusion", 10, "Réaction",
      "Une créature vous attaque : un double illusoire s'interpose, l'attaque rate automatiquement.", uses=1,
      recover=SHORT),
    T("transposition", "Transposition bienveillante", "🔄", "Magicien", "invocation", 6, "Action",
      "Téléportation jusqu'à 9 m, ou échange de place avec une créature consentante.", uses=1),
    T("deviation_arcanique", "Déviation arcanique", "🛡", "Magicien", "guerre", 2, "Réaction",
      "Touché par une attaque ou JS raté : +2 à la CA ou +4 au JS (puis seulement des sorts mineurs jusqu'à la fin "
      "de votre prochain tour)."),
    T("esprit_manifeste", "Esprit manifesté", "📜", "Magicien", "scribe", 6, "Action bonus",
      "L'esprit de votre grimoire apparaît à 18 m ou moins (ou se déplace de 9 m) ; vos sorts peuvent partir de lui.",
      effet="esprit_manifeste"),
    # ================================================================== ARTIFICIER
    T("eclair_genie", "Éclair de génie", "💡", "Artificier", "", 7, "Réaction",
      "Une créature à 9 m fait un test ou un JS : ajoutez votre mod. d'Intelligence.", uses="MOD:Intelligence",
      degats="{MOD_INT}"),
    T("elixir", "Créer un élixir", "🧪", "Artificier", "alchimiste", 3, "Action",
      "Dépensez un emplacement de sort (niveau 1 ou plus) : un élixir expérimental de l'effet de votre choix "
      "(Guérison, Rapidité, Résistance, Audace, Vol, Transformation) arrive dans l'inventaire. Les élixirs gratuits "
      "sont créés à la fin du repos long.", cout={"emplacement": True}),
    T("champ_defensif", "Champ défensif", "🛡", "Artificier", "armurier", 3, "Action bonus",
      "Modèle Gardien : PV temporaires égaux à votre niveau d'artificier (appliqués).", uses="BM"),
    T("attraction_magnetique", "Attraction (Gardien parachevé)", "🧲", "Artificier", "armurier", 15, "Réaction",
      "Une créature de taille TG ou moins termine son tour à 9 m de vous : JS de Force ou elle est attirée de "
      "7,50 m au plus vers vous ; si elle arrive à 1,50 m, attaque de corps à corps (gantelets) dans la même réaction.",
      uses="BM", js="INT", js_carac="Force"),
    T("canon_occulte", "Canon occulte", "💥", "Artificier", "artilleur", 3, "Action",
      "Créez un canon (Lance-flammes 2d8 feu JS Dex, Baliste de force 2d8 force, Protecteur 1d8 + Int PV "
      "temporaires) à 1,50 m de vous — une fois par repos long, puis un emplacement de sort.", uses=1, ou_cout={"emplacement": True}, degats={3: "2d8", 9: "3d8"},
      type_degats="feu ou force", js="INT", js_carac="Dextérité"),
    T("defenseur_acier", "Commander le défenseur d'acier", "🤖", "Artificier", "forgeur", 3, "Action bonus",
      "Le défenseur d'acier effectue une action (Attaquer, Foncer, Se désengager, Esquiver, Aider)."),
    T("decharge_arcanique", "Décharge arcanique", "⚡", "Artificier", "forgeur", 9, "Spécial",
      "Quand vous ou le défenseur touchez : +2d6 force, ou une créature à 9 m regagne 2d6 PV.",
      uses="MOD:Intelligence", degats={9: "2d6", 15: "4d6"}, type_degats="force", par_tour=True),
]

from .subclass_2024 import tiles_2024  # noqa: E402
TILES += [                                       # v53 : mécaniques de sous-classe de niche (core/niche.py)
    T("exces_magie_sauvage", "Excès de magie sauvage", "🌀", "Ensorceleur", "sauvage", 1, "Spécial",
      "Le MJ vous demande un jet après un sort d'ensorceleur de niveau 1+ : d20, sur un 1, d100 sur la table Excès "
      "de magie sauvage (deux d100 au choix au niveau 14). Automatique au sort suivant après Marée du chaos."),
    # v78 : pics de la table maison — la tuile n'existe que pendant l'effet
    T("pic_saut", "Téléportation (pic)", "✨", "Ensorceleur", "sauvage", 1, "Action bonus",
      "Pic de magie sauvage : téléportez-vous de 6 m au plus dans un espace inoccupé que vous voyez.",
      requiert="pic_teleportation"),
    T("pic_decharge", "Décharge mentale (pic)", "🦑", "Ensorceleur", "sauvage", 1, "Action",
      "Pic de magie sauvage, une fois par repos long : cône de 18 m, JS d'Intelligence DD 15 ou 4d8+4 dégâts "
      "psychiques et étourdi 1 minute (nouveau JS à la fin de chacun de ses tours).", uses=1, degats="4d8+4",
      type_degats="psychique", requiert="pic_ombre_illithid"),
    # v78 : pic à viser sur la carte (site web, etat["pic_du"]) — une seule fois, gratuit
    T("pic_sort", "Pic à lancer", "🌀", "Ensorceleur", "sauvage", 1, "Gratuit", "Pic de magie sauvage : choisissez où il frappe."),
    T("pic_effroi", "Effroi (pic)", "😱", "Ensorceleur", "sauvage", 1, "Gratuit",
      "Pic de magie sauvage : une à trois créatures de votre choix à 9 m ou moins sont effrayées jusqu'au début de votre prochain tour."),
    T("pic_bond", "Téléportation du pic", "✨", "Ensorceleur", "sauvage", 1, "Gratuit",
      "Pic de magie sauvage : téléportez-vous dans un espace inoccupé que vous voyez, à 18 m ou moins."),
    T("riposte_capricieuse", "Riposte capricieuse", "🌀", "Barbare", "magie sauvage", 10, "Réaction",
      "En rage, quand vous subissez des dégâts ou ratez un JS : relancez le d8 d'Accès sauvage (le nouvel effet "
      "remplace l'ancien).", requiert="rage"),
    T("ms_teleport", "Téléportation (magie sauvage)", "✨", "Barbare", "magie sauvage", 3, "Action bonus",
      "Accès sauvage : téléportez-vous jusqu'à 9 m dans un espace inoccupé que vous voyez.", requiert="rage"),
    T("ms_esprit", "Esprit explosif (magie sauvage)", "💥", "Barbare", "magie sauvage", 3, "Action bonus",
      "Accès sauvage : un esprit apparaît à 1,50 m d'une créature à 9 m et explose à la fin du tour.",
      degats="1d6", type_degats="force", js="CON", js_carac="Dextérité", requiert="rage"),
    T("ms_rayon", "Rayon de lumière (magie sauvage)", "☀️", "Barbare", "magie sauvage", 3, "Action bonus",
      "Accès sauvage : une créature à 9 m subit 1d6 radiants et est aveuglée jusqu'au début de votre prochain tour.",
      degats="1d6", type_degats="radiant", js="CON", js_carac="Constitution", requiert="rage"),
    T("recits_outre_tombe", "Récits d'outre-tombe", "👻", "Barde", "esprits", 3, "Action bonus",
      "Dépensez une Inspiration bardique : lancez votre dé d'inspiration sur la table Récits des esprits (deux dés "
      "au niveau 14) ; le récit reste en tête jusqu'au repos.", cout=INSP),
    T("refuge_bouteille", "Refuge en bouteille", "🏺", "Occultiste", "genie", 1, "Action",
      "Vous disparaissez dans votre vaisseau (jusqu'au double de votre bonus de maîtrise en heures) ; au niveau 10, "
      "jusqu'à cinq créatures consentantes vous accompagnent (repos court de 10 minutes, + bonus de maîtrise PV par "
      "dé de vie dépensé).", uses=1),
    T("foulee_crepusculaire", "Foulée crépusculaire", "🌘", "Clerc", "crepuscule", 6, "Action bonus",
      "Dans la lumière faible ou les ténèbres : vitesse de vol égale à votre vitesse de marche pendant 1 minute.",
      uses="BM", effet="foulee_crepusculaire"),
    T("soins_ameliores", "Soins améliorés", "💗", "Ensorceleur", "ame divine", 6, "Spécial",
      "À préparer avant un sort de soins : contre 1 point de sorcellerie, ses dés faibles sont relancés. Aussi pour le sort d'un "
      "allié à 1,50 m, une fois par tour.", cout=SORC),
    T("ailes_outre_monde", "Ailes d'outre-monde", "🪽", "Ensorceleur", "ame divine", 14, "Action bonus",
      "Des ailes spectrales : vitesse de vol de 9 m jusqu'à ce que vous les congédiiez.", effet="ailes_outre_monde"),
    T("retablissement_celeste", "Rétablissement céleste", "✨", "Ensorceleur", "ame divine", 18, "Action bonus",
      "Sous la moitié de vos PV maximum : vous récupérez la moitié de votre maximum de PV.", uses=1),
    T("dephasage_chronal", "Déphasage chronal", "⏳", "Magicien", "chronurgie", 2, "Réaction",
      "Une créature à 9 m fait un jet d'attaque, un test ou un JS : elle relance le d20 et garde le nouveau résultat "
      "(bouton « Relancer » dans votre propre fenêtre de dés).", uses=2),
    T("stase_momentanee", "Stase momentanée", "⏸️", "Magicien", "chronurgie", 6, "Action",
      "Une créature de taille G ou moins à 18 m : JS de Constitution ou neutralisée, vitesse 0, jusqu'à la fin de "
      "votre prochain tour ou des dégâts.", uses="MOD:Intelligence", js="INT", js_carac="Constitution"),
    T("suspension_arcanique", "Suspension arcanique", "🔮", "Magicien", "chronurgie", 10, "Spécial",
      "Condensez un sort de niveau 4 ou moins dans une perle (1 heure) ; qui la tient le libère par une action.",
      uses=1, recover=SHORT),
    T("avenir_convergent", "Avenir convergent", "⌛", "Magicien", "chronurgie", 14, "Réaction",
      "Une créature à 18 m : son d20 donne exactement le nombre nécessaire pour réussir ou échouer. Vous subissez "
      "un niveau d'épuisement (appliqué)."),
    T("ajustement_densite", "Ajustement de densité", "⚖️", "Magicien", "graviturgie", 2, "Action",
      "Une créature ou un objet de taille G ou moins à 9 m : poids divisé par deux ou doublé pendant 1 minute "
      "(concentration)."),
    T("attraction_violente", "Attraction violente", "🌑", "Magicien", "graviturgie", 10, "Réaction",
      "Une créature à 18 m touche avec une attaque d'arme : +1d10 dégâts du type de l'arme (ou dégâts de chute "
      "augmentés).", uses="MOD:Intelligence", degats="1d10"),
    T("horizon_evenements", "Horizon des événements", "🕳️", "Magicien", "graviturgie", 14, "Action",
      "1 minute (concentration) : les créatures hostiles qui commencent leur tour à 9 m font un JS de Force ou "
      "subissent 2d10 force et vitesse 0 (moitié et −3 m par 1,50 m vers vous en cas de réussite).",
      uses=1, degats="2d10", type_degats="force", js="INT", js_carac="Force"),
    T("bribes_defunts", "Bribes des défunts", "💀", "Roublard", "fantome", 9, "Réaction",
      "Une créature meurt à 9 m : une babiole d'âme apparaît dans votre main (maximum : bonus de maîtrise)."),
    T("marche_spectrale", "Marche spectrale", "👻", "Roublard", "fantome", 13, "Action bonus",
      "Forme spectrale 10 minutes : vol de 3 m, attaques contre vous avec désavantage, traversée des créatures et "
      "objets.", uses=1, effet="marche_spectrale", bascule=True),
    T("visage_astral", "Visage astral", "🎭", "Moine", "astre", 6, "Action bonus",
      "1 point de ki : visage astral 10 minutes — vision dans les ténèbres 36 m, avantage en Intuition et "
      "Intimidation, voix portée.", cout=KI, effet="visage_astral"),
    T("deviation_energie", "Détournement d'énergie", "🌀", "Moine", "astre", 11, "Réaction",
      "Bras et visage invoqués : réduisez des dégâts d'acide, feu, force, foudre, froid ou tonnerre de 1d10 + mod. "
      "de Sagesse + niveau de moine.", degats="1d10+{MOD_SAG}+{NIV}", requiert="visage_astral"),
    T("astre_accompli", "Astre intérieur accompli", "🌟", "Moine", "astre", 17, "Action bonus",
      "5 points de ki : bras, visage et corps astraux 10 minutes ; +2 à la CA, trois attaques avec les bras.",
      cout={"ressource": "ki", "n": 5}, effet="astre_accompli", etats_plus=["bras_astraux", "visage_astral"]),
    T("liberation_incarnation", "Attaque depuis l'écho (Libération)", "👥", "Guerrier", "echo", 3, "Spécial",
      "Pendant l'action Attaquer : une attaque de corps à corps supplémentaire depuis la position de l'écho.",
      uses="MOD:Constitution", attaque_arme=True, requiert="echo_actif"),
    T("avatar_echo", "Avatar d'écho", "👁️", "Guerrier", "echo", 7, "Action",
      "Voir et entendre par votre écho jusqu'à 10 minutes (il peut s'éloigner à 300 m) ; vous êtes aveuglé et "
      "assourdi pendant ce temps.", requiert="echo_actif"),
    T("martyr_ombre", "Martyr de l'ombre", "🛡️", "Guerrier", "echo", 10, "Réaction",
      "Une attaque vise une autre créature que vous voyez : l'écho se téléporte à 1,50 m d'elle et l'attaque le "
      "vise à la place.", uses=1, recover=SHORT, requiert="echo_actif"),
    T("recuperation_potentiel", "Récupération du potentiel", "💠", "Guerrier", "echo", 15, "Spécial",
      "Votre écho est détruit après avoir subi des dégâts : 2d6 + mod. de Constitution PV temporaires (sans PV "
      "temporaires déjà).", uses="MOD:Constitution", pv_temp_des="2d6+{MOD_CON}"),
]
TILES += tiles_2024()                            # v52 : sous-classes 2024 sans équivalent 2014


def _tasha(tid, nom, icone, classe, niveau, kind, desc, feature, **kw):
    tile = T(tid, nom, icone, classe, "", niveau, kind, desc, **kw)
    tile["tasha"] = feature                          # nom de l'option dans les aptitudes de la classe
    return tile


for _tile in TILES:                              # v52 : la marque au toucher est l'option de Tasha « Ennemi favori »
    if _tile["id"] == "cap:ennemi_jure":
        _tile.update(nom="Ennemi favori", tasha="ennemi favori", effet="", description=(
            "Quand vous touchez : marquez la créature (concentration, 1 minute) ; +dé aux dégâts une fois par tour "
            "contre elle. Utilisations : bonus de maîtrise par repos long (option de Tasha)."))

TILES += [                                       # v52 : options de classe de Tasha (ajouts), fiches 2014
    _tasha("guerison_acceleree", "Guérison accélérée", "💗", "Moine", 4, "Action",
           "2 points de ki : regagnez un dé d'arts martiaux + votre bonus de maîtrise en PV.", "guerison acceleree",
           cout={"ressource": "ki", "n": 2}, degats="1d{MA}+{BM}", soin=True),
    _tasha("visee_concentree", "Visée concentrée", "🎯", "Moine", 5, "Spécial",
           "Quand vous ratez une attaque : 1 à 3 points de ki, +2 au jet par point (un clic par point).",
           "visee concentree", cout={"ressource": "ki", "n": 1}),
    _tasha("visee_stable", "Visée stable", "🎯", "Roublard", 3, "Action bonus",
           "Sans vous être déplacé ce tour : avantage à votre prochaine attaque ce tour-ci ; votre vitesse tombe à 0.",
           "visee stable"),
    _tasha("exploitation_divine", "Exploitation du pouvoir divin", "✨", "Paladin", 3, "Action bonus",
           "1 Conduit divin : récupérez un emplacement de sort dépensé de niveau au plus la moitié de votre bonus de "
           "maîtrise (arrondie au supérieur) — appliqué automatiquement.", "exploitation du pouvoir divin",
           cout={"ressource": "conduit", "n": 1}),
    _tasha("canalisation_divine", "Canalisation de puissance divine", "✨", "Clerc", 2, "Action bonus",
           "1 Conduit divin : récupérez un emplacement de sort dépensé de niveau au plus la moitié de votre bonus de "
           "maîtrise (arrondie au supérieur) — appliqué automatiquement.", "canalisation de puissance divine",
           cout={"ressource": "conduit", "n": 1}),
    _tasha("voile_nature", "Voile de la nature", "🍃", "Rôdeur", 10, "Action bonus",
           "Vous devenez invisible jusqu'au début de votre prochain tour (option de Tasha, remplace Camouflage).",
           "voile de la nature", uses="BM", effet="invisible"),
    _tasha("infatigable", "Infatigable", "💪", "Rôdeur", 10, "Action",
           "Gagnez 1d8 + modificateur de Sagesse PV temporaires (minimum 1) ; un repos court retire un niveau "
           "d'épuisement (option de Tasha).", "infatigable", uses="BM", degats="1d8+{MOD_SAG}"),
    _tasha("compagnon_sauvage", "Compagnon sauvage", "🦉", "Druide", 2, "Action",
           "1 Forme sauvage : Appel de familier sans composantes matérielles (le familier est une fée, il disparaît "
           "après la moitié de votre niveau de druide en heures).", "compagnon sauvage",
           cout={"ressource": "forme", "n": 1}),
    _tasha("guidage_magique", "Guidage magique", "🔁", "Ensorceleur", 5, "Spécial",
           "Test de caractéristique raté : 1 point de sorcellerie pour relancer le d20 (le nouveau résultat "
           "s'impose).", "guidage magique", cout={"ressource": "sorcellerie", "n": 1}),
]

# Métamagie (Ensorceleur) : option de classe choisie, une tuile par option, coût en points de sorcellerie
METAMAGIC = {
    "Sort prudent": (1, "Jusqu'à mod. de Charisme créatures réussissent automatiquement le JS du sort."),
    "Sort distant": (1, "Portée doublée (contact : 9 m)."),
    "Sort amplifié": (1, "Relancez jusqu'à mod. de Charisme dés de dégâts."),
    "Sort étendu": (1, "Durée doublée (24 heures maximum)."),
    "Sort intensifié": (3, "Une cible a le désavantage à son premier JS contre le sort."),
    "Sort accéléré": (2, "Temps d'incantation d'une action -> une action bonus."),
    "Sort discret": (1, "Ni composante verbale ni somatique."),
    "Sort jumeau": (1, "Une seconde cible (coût = niveau du sort, 1 pour un sort mineur)."),
    "Sort guidé": (2, "Relancez le d20 d'une attaque de sort ratée (Tasha)."),
    "Sort transmuté": (1, "Change le type de dégâts (acide, froid, feu, foudre, poison, tonnerre) (Tasha)."),
}


def metamagic_known(level: int) -> int:
    return 0 if level < 3 else 2 if level < 10 else 3 if level < 17 else 4


from .class_tiles_mains import tiles as _hand_tiles  # noqa: E402
TILES += _hand_tiles()                           # v53 : capacités actives restantes, écrites à la main
from .class_tiles_mains import CHOICE_TAGS as _CHOICE_TAGS  # noqa: E402
for _tile in TILES:
    if _tile["id"] in _CHOICE_TAGS:
        _tile["choix"] = _CHOICE_TAGS[_tile["id"]]

def _tier(value, level: int):
    """Valeur par paliers {niveau: valeur} : la plus haute atteinte."""
    if isinstance(value, dict):
        best = max((k for k in value if k <= level), default=None)
        return value[best] if best is not None else ""
    return value


class ClassTilesMixin:
    """Mélangé à Engine : tuiles d'aptitudes actives des classes et sous-classes (voir TILES)."""

    def _tile_level(self, t: dict) -> int:
        e = self.ch.find_class(t["classe"])
        if not e:
            return 0
        if t.get("tasha") and not self.has_tasha(t["tasha"]):      # v52 : option de Tasha (ajout) active
            return 0
        if t.get("discipline") and t["discipline"] not in self.known_disciplines():   # v53 : Quatre Éléments
            return 0
        if t.get("choix") and not self.tile_choice_ok(t):    # v53 : option choisie (Chasseur…)
            return 0
        alt = self.tile_feature_2024(t) if t.get("sc") and not t.get("ed") else {}
        if alt.get("masquer") or e["niveau"] < alt.get("niveau", t["niveau"]):   # v52 : niveau 2024 si renommée
            return 0
        if t.get("ed"):                                  # v52 : tuile d'une sous-classe 2024 (nom 2024)
            if getattr(self, "sheet_edition", 2014) != t["ed"] or t["sc"] not in norm(e.get("sous_classe", "")):
                return 0
        elif t["sc"] and t["sc"] not in sub_norm_of(e):
            return 0
        if not t["sc"] and self.feature_replaced(norm(t.get("capacite") or t["nom"])):   # option de Tasha choisie
            return 0
        return e["niveau"]

    def _sheet_tiles(self) -> list[dict]:
        """Tuiles des classes du personnage ; v58 : mécanisme 2024 (TILE_RULES_2024) d'une sous-classe 2024."""
        from .subclass_2024 import TILE_RULES_2024
        owned = {e["nom"] for e in self.ch.classes}      # vitesse : tuiles des autres classes écartées d'emblée
        out = [t for t in TILES + self.generic_feature_tiles() if t["classe"] in owned]   # v53 : tuiles génériques
        if getattr(self, "sheet_edition", 2014) != 2024:
            return out
        return [dict(t, **TILE_RULES_2024[t["id"]]) if t["id"] in TILE_RULES_2024 and self.tile_feature_2024(t)
                else t for t in out]

    def _uses_total(self, t: dict, lvl: int) -> Optional[int]:
        u = _tier(t["uses"], lvl)
        if u is None or u == "":
            return None
        if isinstance(u, int):
            return u
        if u == "BM":
            return self.prof
        if u.startswith("MOD:"):
            return max(1, self.mod(u[4:]))
        if u.startswith("MOD2:"):                        # v53 : 2 × modificateur (minimum 2)
            return max(2, 2 * self.mod(u[5:]))
        if u == "BM2":
            return 2 * self.prof
        if u.startswith("NIV"):
            return lvl + int(u[4:] or 0) if "+" in u else lvl
        return None

    def class_tile_trackers(self) -> list[dict]:
        out = []
        for t in self._sheet_tiles():
            lvl = self._tile_level(t)
            total = self._uses_total(t, lvl) if lvl else None
            alt = self.tile_feature_2024(t) if lvl else {}      # v52 : sous-classe 2024 renommée
            if alt.get("masquer") or (alt and lvl < alt["niveau"]):
                continue
            if lvl and total is not None:
                out.append({"key": t["id"], "label": alt.get("nom", t["nom"]), "total": total, "kind": "conduit",
                            "recover": _tier(t["recover"], lvl), "info": "{} utilisation{} — récupération au {}".format(
                                total, "s" * (total > 1), _tier(t["recover"], lvl)), "where": "combat", "de": ""})
        return out

    def class_tile_short_rest_keys(self) -> list[str]:
        return [t["key"] for t in self.class_tile_trackers() if t["recover"] == SHORT]

    def _tile_context(self, t: dict, lvl: int) -> dict:
        rogue = self.class_level("Roublard")
        ma = R_martial(self.class_level("Moine"))
        return {"BM": str(self.prof), "NIV": str(lvl), "DEMI_NIV": str(lvl // 2), "TROIS_NIV": str(3 * lvl),
                "CINQ_NIV": str(5 * lvl), "MOD_DEX": str(self.mod("Dextérité")),
                "MOD_SAG": str(self.mod("Sagesse")), "MOD_INT": str(self.mod("Intelligence")),
                "MOD_CHA": str(self.mod("Charisme")),
                "DEMI_SOURNOISE": "{}d6".format(max(1, math.ceil(math.ceil(rogue / 2) / 2))) if rogue else "1d6",
                "DEUX_ARTS_MARTIAUX": "2d{}".format(ma), "SOINS_LUNE": "{}d8".format(
                    max(1, (self.smite_levels() or [1])[0])),
                "MA": str(ma), "MOD_SAG_MIN": str(max(1, self.mod("Sagesse"))),     # v52 : tuiles 2024
                "MOD_FOR": str(self.mod("Force")), "MOD_CON": str(self.mod("Constitution")),   # v53
                "MOD_CON_MIN": str(max(1, self.mod("Constitution"))), "MOD_INT_MIN": str(max(1, self.mod("Intelligence"))),
                "MOD_CHA_MIN": str(max(1, self.mod("Charisme"))), "DOUBLE_NIV": str(2 * lvl),
                "RAGE_DES": str(max(1, _rage_bonus(self.class_level("Barbare")))),
                "DE_INSP": next((tr.get("de") or "d6" for tr in self.resource_trackers() if tr["key"] == "inspiration"),
                                "d6")}

    def class_tile_actions(self) -> list[dict]:
        from .subclass_2024 import TILE_RULES_2024
        out = []
        for t in self._sheet_tiles():
            lvl = self._tile_level(t)
            if not lvl:
                continue
            alt = self.tile_feature_2024(t)              # v52 : texte 2024 d'une sous-classe renommée
            if alt.get("masquer") or (alt and lvl < alt["niveau"]):
                continue
            from .armorer import MODEL_TILES               # v53 : Armurier — tuiles propres au modèle choisi
            if t["id"] in MODEL_TILES and (self.armor_model_base() != MODEL_TILES[t["id"]]
                                            or not self.arcane_armor_active()):   # v58 : armure portée
                continue
            if t["id"] in ("cap:pic_saut", "cap:pic_decharge") and t["requiert_effet"] not in self.ch.effets_actifs:
                continue                                 # v78
            if t["id"] in ("cap:pic_sort", "cap:pic_effroi", "cap:pic_bond"):
                due = self.etat.get("pic_du") or {}
                if due.get("tuile") != t["id"][4:]:
                    continue
                if due.get("des"):
                    t = dict(t, nom=due["nom"] + " (pic)", degats=due["des"], type_degats=due.get("type", ""),
                             description=due.get("texte") or t["description"])
            if t["id"] in ("cap:force_avant_mort", "cap:inexorable_martyr") and t["effet"] in self.ch.effets_actifs:
                t = dict(t, nom=t["nom"] + " : finir", type="Gratuit", description=(   # v81 : sursis en cours
                    "Finissez votre tour supplémentaire : à 0 PV, vous tombez inconscient." if t["id"] == "cap:force_avant_mort" else
                    "Mettez fin au sursis (il finit seul à la fin de votre prochain tour) : à 0 PV, inconscient et stabilisé."))
            if t["id"] == "cap:lame_sang" and "sursis_martyr" in self.ch.effets_actifs:   # v81 : ni dé de vie, ni utilisation
                t = dict(t, uses=None, des_de_vie=False)
            surge = {"cap:ms_teleport": 2, "cap:ms_esprit": 3, "cap:ms_rayon": 4}.get(t["id"])
            if surge and self.barbarian_surge() != surge:  # v53 : Accès sauvage en cours
                continue
            glow = self.starry_form() if t.get("effet") in STARRY and lvl >= 10 else ""
            if glow == t.get("effet") and glow:          # v69 : constellation déjà choisie
                continue
            if glow:                                     # v69 : Constellation scintillante — changée sans rien dépenser
                t = dict(t, nom=t["nom"].replace("Forme étoilée", "Constellation"), type="Gratuit", cout={}, degats="",
                         type_degats="", par_tour=True, description="Au début de votre tour, sous forme étoilée : cette "
                         "constellation remplace celle qui brille, sans action ni Forme sauvage. " + {
                             "constellation_archer": "Votre flèche lumineuse redevient utilisable par une action bonus.",
                             "constellation_calice": "Vos sorts de soins rendent des PV en plus.",
                             "constellation_dragon": "Un d20 de 9 ou moins compte 10 aux tests d'Intelligence et de "
                                                     "Sagesse et pour garder votre concentration ; vol de 6 m."}[t["effet"]])
                alt = dict(alt, nom=t["nom"], description=t["description"]) if alt else alt
            ctx = self._tile_context(t, lvl)
            dmg = str(_tier(t["degats"], lvl) or "")
            dmg = re.sub(r"\{([A-Z_]+)\}", lambda m: ctx.get(m.group(1), "{" + m.group(1) + "}"), dmg)
            desc = t["description"]
            if t["js"]:
                ab = {"CHA": "Charisme", "SAG": "Sagesse", "INT": "Intelligence", "CON": "Constitution",
                      "FOR": "Force", "DEX": "Dextérité"}[t["js"]]
                desc += " (DD {} : 8 + maîtrise + mod. de {})".format(8 + self.prof + self.mod(ab), ab)
            cost = dict(t["cout"]) if t["cout"] else ({"ressource": t["id"], "n": 1} if self._uses_total(t, lvl)
                                                       is not None else {})
            if t.get("partage"):                         # v53 : utilisations partagées avec une autre tuile
                cost = {"ressource": "cap:" + t["partage"], "n": 1}
            if t["id"] in ("cap:marees_chaos", "cap:exces_magie_sauvage") and self.house_surge_active():
                if t["id"] == "cap:exces_magie_sauvage":
                    continue                             # règle de la table : le d20 est lancé après chaque sort
                t = dict(t, nom="Vague de chaos", description=(
                    "Avantage à un jet d'attaque, de caractéristique ou de sauvegarde (une fois par repos long). "
                    "Ensuite, les pics de magie sauvage se déclenchent sur 1 à 10 au d20 (au lieu de 1) ; après un "
                    "pic, les chances repassent à 1 et la Vague de chaos revient."))
                desc = t["description"]
            kind = t["type"]
            if t["id"] == "cap:forme_sauvage" and ("lune" in norm((self.ch.find_class("Druide") or {}).get(
                    "sous_classe", "")) or self.sheet_edition == 2024):
                kind = "Action bonus"                    # Cercle de la Lune ; 2024 : toujours une action bonus
            a = {"id": t["id"], "nom": t["nom"], "icone": t["icone"], "classe": t["classe"], "sous_classe": "",
                 "niveau": t["niveau"], "type": kind, "cout": cost,
                 "jet": t.get("jet") or ("degats" if dmg else "aucun"),       # attaque à mains nues : jet d'attaque d'abord
                 "degats": dmg, "type_degats": t["type_degats"], "description": desc, "effet": t["effet"],
                 "soin": t["soin"], "par_tour": t["par_tour"], "attaque_arme": t["attaque_arme"],
                 "requiert_effet": t["requiert_effet"], "ui": t["ui"], "origine_cap": True}
            if t["js"]:                                  # v54 : JS imposé (DD et effets : core/save_effects.py)
                a["js"], a["js_carac"] = t["js"], t["js_carac"]
            if isinstance(t.get("soin_fixe"), str):      # v53 : « {NIV} », « {TROIS_NIV}+1 »
                a["soin_fixe"] = sum(int(x or 0) for x in re.sub(r"\{([A-Z_]+)\}", lambda m: ctx.get(
                    m.group(1), "0"), t["soin_fixe"]).split("+"))
            for k in ("concentration", "bascule", "pv_temp", "jet", "ou_cout", "depense", "exclut", "etats_plus", "tour_cle",
                      "rend", "rend_emplacement", "des_de_vie", "retire", "soin_fixe"):   # v53 : à la main
                if t.get(k) and k not in a:
                    a[k] = t[k]
            if t.get("variable"):                        # v53 : coût variable {min, max, par (dés par point)}
                v = dict(t["variable"])
                if v["max"] in ("KI_DISC", "KI_TEMPETE"):   # ki maximal par discipline élémentaire / sort
                    v["max"] = self.discipline_ki_max() if v["max"] == "KI_DISC" else max(
                        2, {3: 2, 5: 3, 9: 4, 13: 5, 17: 6}[max(k for k in (3, 5, 9, 13, 17) if k <= lvl)])
                v["max"] = int(re.sub(r"\{([A-Z_]+)\}", lambda m: ctx.get(m.group(1), "1"), str(_tier(v["max"], lvl))))
                a["variable"] = v
                if v.get("par") and a["jet"] == "aucun":
                    a["jet"] = "degats"                  # dés uniquement par point dépensé (Toucher de la Longue Mort)
            if t.get("rend_n"):
                a["rend_n"] = int(re.sub(r"\{([A-Z_]+)\}", lambda m: ctx.get(m.group(1), "1"), str(t["rend_n"])))
            if t.get("pv_temp_des"):
                a["pv_temp_des"] = re.sub(r"\{([A-Z_]+)\}", lambda m: ctx.get(m.group(1), "0"), str(_tier(
                    t["pv_temp_des"], lvl)))
            if t["naturelle"]:
                a["naturelle"] = t["naturelle"]
                a["attaque_arme"] = True
            if t["id"] == "cap:champ_defensif":            # v53 : PV temporaires = niveau d'artificier, appliqués
                a["pv_temp"] = self.class_level("Artificier")
            if t.get("pv_temp_niveau"):                  # v58 : Tentacules agrippants
                a["pv_temp"] = lvl
            if t.get("soin_moitie"):                     # v53 : moitié du maximum de PV (Vengeance ardente…)
                a["soin_fixe"] = self.hp_max() // 2
            if t.get("rend_pacte"):
                a["rend_pacte"] = True
            if t.get("rend_pacte_tout"):
                a["rend_pacte_tout"] = True
            if t["id"] == "cap:retablissement_celeste":    # v53 : moitié du maximum de PV
                a["soin_fixe"] = self.hp_max() // 2
            if t["id"] == "cap:bribes_defunts":
                a["nom"] = "Bribes des défunts ({} / {})".format(self.soul_trinkets(), self.prof)
            if alt:
                a.update(nom=alt["nom"], description=TILE_RULES_2024.get(t["id"], {}).get("description",
                                                                                          alt["description"]) + (
                    " (DD {})".format(desc.rsplit("(DD ", 1)[1].split(" ")[0]) if "(DD " in desc else ""),
                    niveau=alt["niveau"])
            out.append(a)
        out += self.metamagic_actions()
        return out

    def starry_form(self) -> str:
        """v69 : constellation qui brille (effet), ou ''."""
        return next((k for k in STARRY if k in (self.ch.effets_actifs or [])), "")

    # ------------------------------------------------------------------ Métamagie
    def metamagic_table(self) -> dict:
        """Options de Métamagie de l'édition de la fiche {nom: (coût, description)}."""
        view = getattr(self.db, "metamagic_2024", None)
        table = view() if (view and self.sheet_edition == 2024) else None
        return table or METAMAGIC

    def metamagic_known_count(self, lvl: int) -> int:
        if self.sheet_edition == 2024:                   # 2024 : 2 au niveau 2, 4 au niveau 10, 6 au niveau 17
            return 0 if lvl < 2 else 2 if lvl < 10 else 4 if lvl < 17 else 6
        return metamagic_known(lvl)

    def metamagic_total(self) -> int:
        """Options connues : Ensorceleur + 2 par don Adepte de métamagie (v58)."""
        return self.metamagic_known_count(self.class_level("Ensorceleur")) + 2 * len(self.feat_flag("metamagie"))

    def metamagic_option_set(self) -> Optional[dict]:
        total = self.metamagic_total()
        if total == 0:
            return None
        src = ["Ensorceleur"] * bool(self.class_level("Ensorceleur")) + self.feat_flag("metamagie")
        return {"key": "metamagie", "label": "Options de métamagie ({})".format(" + ".join(src)), "total": total,
                "options": {n: "{} point{} de sorcellerie — {}".format(c, "s" * (c > 1), d)
                            for n, (c, d) in self.metamagic_table().items()},
                "chosen": list((self.ch.options_classe or {}).get("metamagie", []))}

    def chosen_metamagic(self) -> list[str]:
        table = self.metamagic_table()
        return [n for n in (self.ch.options_classe or {}).get("metamagie", []) if n in table] \
            if self.metamagic_total() else []

    def metamagic_actions(self) -> list[dict]:
        out = []
        names = self.chosen_metamagic()
        if hasattr(self, "surge_metamagic_names") and self.class_level("Ensorceleur"):
            names = self.surge_metamagic_names(names)     # v54 : pics de magie sauvage n° 95 et « accès »
        for name in names:
            cost, desc = self.metamagic_table()[name]
            note = ""
            if hasattr(self, "surge_metamagic_cost"):     # v54 : pics n° 64 / 95 / 96 — coût réellement baissé
                cost, note = self.surge_metamagic_cost(name, cost)
            if note:
                desc = "{} Coût : {} ({}).".format(desc, cost, note)
            out.append({"id": "meta:" + norm(name).replace(" ", "_"), "nom": "Métamagie : " + name, "icone": "🔮",
                        "classe": "Ensorceleur", "sous_classe": "", "niveau": 3, "type": "Spécial",
                        "cout": {"ressource": "sorcellerie", "n": cost}, "jet": "aucun", "degats": "",
                        "type_degats": "", "description": desc + " À utiliser en lançant le sort.", "effet": ""})
        return out


def R_martial(level: int) -> int:
    from . import rules as R
    return R.martial_arts_die(level) if level else 4


def _rage_bonus(level: int) -> int:
    from .rules import rage_damage
    return rage_damage(level) if level else 0
