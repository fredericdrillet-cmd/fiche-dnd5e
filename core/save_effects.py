"""
v54 — Capacités de classe et de sous-classe qui imposent un jet de sauvegarde à une cible.

Pour chaque capacité : caractéristique du jet de la cible, caractéristique qui fixe le DD du personnage
(8 + bonus de maîtrise + modificateur), effet en cas d'échec, effet en cas de réussite, et règle des dégâts
(`succes`) quand la capacité lance des dés :
    moitie   — dégâts complets sur un échec, moitié (arrondie à l'inférieur) sur une réussite ;
    aucun    — dégâts seulement sur un échec ;
    toujours — dégâts dans tous les cas (le jet n'évite que l'effet) ;
    reussite — dégâts seulement sur une RÉUSSITE (Paume vibratoire : un échec fait tomber à 0 PV) ;
    double   — dégâts doublés sur un échec (Coup meurtrier) ;
    ""       — les dés ne dépendent pas du jet (soins d'un allié…) : seuls les effets sont affichés.

Codes de DD : FOR, DEX, CON, INT, SAG, CHA (8 + maîtrise + mod.), SORT (DD des sorts de la classe, objets
compris), MANOEUVRE (8 + maîtrise + mod. de Force ou de Dextérité, le meilleur).

Clés : identifiant de tuile ou d'action (« cap:… », « renvoi », « manoeuvre:… », « tir:… », « rune:… »),
« choix:<nom normalisé> » pour une option de Conduit divin, « coup:<clé> » pour un effet proposé au toucher.
Une clé suffixée « @2024 » remplace la clé de base sur une fiche 2024 (règle révisée).
"""
from __future__ import annotations

import re
from typing import Optional

from .rules import norm

AB = {"FOR": "Force", "DEX": "Dextérité", "CON": "Constitution", "INT": "Intelligence", "SAG": "Sagesse",
      "CHA": "Charisme"}

NONE = "aucun effet"


def S(succes: str, echec: str, reussite: str = NONE, carac: str = "", dd: str = "", des: str = "",
      type_degats: str = "") -> dict:
    out = {"succes": succes, "echec": echec, "reussite": reussite}
    if carac:
        out["carac"] = carac
    if dd:
        out["dd"] = dd
    if des:                                               # dés propres à l'option (Conduit divin, coup au toucher)
        out["des"], out["type_degats"] = des, type_degats
    return out


# ------------------------------------------------------------------ tuiles (caractéristiques prises sur la tuile)
TILES = {
    # Barbare
    "cap:presence_intimidante": S("", "effrayée jusqu'à la fin de votre prochain tour (prolongeable d'un tour par "
                                      "une nouvelle action)", "aucun effet ; immunisée pendant 24 heures"),
    "cap:presence_intimidante@2024": S("", "effrayée 1 minute (nouveau JS à la fin de chacun de ses tours)",
                                       dd="FOR"),
    "cap:aura_mer": S("moitie", "dégâts de foudre complets", "moitié des dégâts"),
    "cap:ms_esprit": S("aucun", "dégâts de force", "aucun dégât"),
    "cap:ms_rayon": S("aucun", "dégâts radiants et aveuglée jusqu'au début de votre prochain tour",
                      "aucun dégât, pas aveuglée"),
    "cap:branches_arbre": S("", "téléportée dans un espace libre à 1,50 m de vous ; vitesse 0 jusqu'à la fin du "
                                "tour"),
    "cap:fureur_contagieuse": S("aucun", "au choix : elle attaque avec sa réaction une créature que vous désignez, "
                                         "ou elle subit les dégâts psychiques", "aucun effet, aucun dégât"),
    "cap:onde_choc_meteore": S("moitie", "dégâts de force et à terre", "moitié des dégâts, reste debout"),
    "cap:projection_meteoritique": S("moitie", "dégâts complets", "moitié des dégâts (la créature projetée subit "
                                                                  "les mêmes dégâts et tombe à terre)"),
    "cap:puits_gravite": S("", "attirée de 4,50 m vers vous et ne peut pas s'éloigner à plus de 4,50 m jusqu'au "
                               "début de votre prochain tour"),
    "cap:cataclysme_celeste": S("aucun", "dégâts de force et étourdie jusqu'à la fin de votre prochain tour",
                                "aucun dégât"),
    "cap:avalanche_percutante": S("", "repoussée de 1,50 m et à terre (taille G ou moins)"),
    "cap:jugement_blizzard": S("moitie", "dégâts de froid complets", "moitié des dégâts"),
    "cap:impulsion_puissante": S("", "déplacée vers un espace libre à 9 m ou moins (taille M ou moins)",
                                 "reste sur place"),
    "cap:tempete_desert": S("aucun", "dégâts de feu égaux à la moitié de votre niveau de barbare", "aucun dégât"),
    "cap:tempete_mer": S("", "à terre"),
    "cap:tempete_toundra": S("", "vitesse 0 jusqu'au début de votre prochain tour"),
    # Barde
    "cap:representation_envoutante": S("", "charmée 1 heure : elle vous idolâtre (fin si vous la blessez ou "
                                           "l'attaquez)", "aucun effet ; elle ignore que vous avez tenté de la charmer"),
    "cap:majeste_inebranlable": S("", "elle doit choisir une autre cible (ou l'attaque est perdue)",
                                  "attaque normale, mais désavantage à ses JS contre vos sorts à votre prochain tour"),
    "cap:majeste_inebranlable@2024": S("", "son attaque rate", "attaque normale"),
    "cap:mots_terreur": S("", "effrayée par vous (ou une créature choisie) pendant 1 heure",
                          "aucun effet ; elle ignore votre tentative"),
    "cap:savoir_ombres": S("", "charmée 8 heures : elle croit que vous connaissez son secret le plus honteux et "
                               "vous obéit sans se mettre en danger"),
    "cap:dissonance_cacophonique": S("moitie", "dégâts de tonnerre et désavantage à sa prochaine attaque",
                                     "moitié des dégâts, sans désavantage"),
    "cap:crescendo_destructeur": S("moitie", "dégâts de tonnerre, assourdie 1 minute, pas de réaction jusqu'au "
                                             "début de votre prochain tour", "moitié des dégâts, sans autre effet"),
    "cap:onde_choc_acoustique": S("moitie", "dégâts de tonnerre et repoussée de 3 m", "moitié des dégâts, sans recul"),
    "cap:magie_envoutante_barde": S("", "charmée ou effrayée (au choix) 1 minute (nouveau JS à la fin de chacun "
                                        "de ses tours)"),
    # Clerc
    "cap:courroux_tempete": S("moitie", "dégâts de foudre ou de tonnerre complets", "moitié des dégâts"),
    "cap:marionnette_pantin": S("", "vous la déplacez de la moitié de sa vitesse et elle perd sa réaction jusqu'au "
                                    "début de votre prochain tour"),
    "cap:transfusion_vasculaire": S("moitie", "dégâts nécrotiques complets", "moitié des dégâts"),
    # Druide
    "cap:halo_spores": S("aucun", "dégâts nécrotiques", "aucun dégât"),
    "cap:domination_spores": S("aucun", "dégâts nécrotiques du Halo", "aucun dégât"),
    "cap:esprit_feu": S("aucun", "dégâts de feu", "aucun dégât"),
    "cap:aval_terre": S("moitie", "dégâts nécrotiques complets", "moitié des dégâts"),
    "cap:courroux_mers_embruns": S("aucun", "dégâts de froid et repoussée de 4,50 m", "aucun dégât, pas repoussée"),
    "cap:courroux_mers": S("aucun", "dégâts de froid et repoussée de 4,50 m", "aucun dégât, pas repoussée"),
    "cap:emprise_lymphe": S("moitie", "dégâts nécrotiques et aucun soin jusqu'à son prochain tour",
                            "moitié des dégâts, soins possibles"),
    # Ensorceleur
    "cap:pic_decharge": S("aucun", "dégâts psychiques et étourdie 1 minute (nouveau JS à la fin de chacun de ses tours)",
                          "aucun dégât", carac="Intelligence", dd=15),
    "cap:fureur_tempete": S("toujours", "repoussée de 6 m en ligne droite", "pas repoussée"),
    "cap:presence_draconique": S("", "charmée (fascination) ou effrayée (terreur) jusqu'à la fin de l'aura"),
    "cap:distorsion_implosive": S("moitie", "dégâts de force et attirée vers l'espace que vous avez quitté",
                                  "moitié des dégâts, pas attirée"),
    "cap:ebullition_magique": S("aucun", "elle saigne 1 minute : 2d6 dégâts nécrotiques au début de chacun de ses "
                                         "tours (nouveau JS à la fin de chacun)", "aucun effet"),
    "cap:souverain_sang": S("", "paralysée, ou elle vous obéit (au choix) — 1 minute, nouveau JS à chacun de ses "
                                "tours"),
    "cap:saut_stellaire": S("moitie", "dégâts de force complets", "moitié des dégâts"),
    "cap:supernova": S("moitie", "dégâts radiants (ou de force) et aveuglée jusqu'à la fin de votre prochain tour",
                       "moitié des dégâts, pas aveuglée"),
    "cap:phenomene_pleine": S("", "aveuglée jusqu'à la fin de son prochain tour"),
    "cap:phenomene_nouvelle": S("toujours", "vitesse 0 jusqu'à la fin de son prochain tour",
                                "vitesse normale"),
    # Guerrier
    "cap:charge_feroce": S("", "à terre"),
    "cap:poussee_telekinetique": S("", "à terre, ou repoussée jusqu'à 3 m (au choix)"),
    "cap:projection_devastatrice": S("toujours", "étourdie jusqu'à la fin de votre prochain tour",
                                     "pas étourdie"),
    "cap:fracas_ossements": S("", "vitesse 0 jusqu'au début de votre prochain tour"),
    # Magicien
    "cap:regard_hypnotique": S("", "charmée jusqu'à la fin de votre prochain tour : neutralisée, vitesse 0 "
                                   "(prolongeable par une action)", "aucun effet ; immunisée 24 heures"),
    "cap:charme_instinctif": S("", "elle doit viser la créature la plus proche (autre que vous et elle)",
                               "aucun effet ; immunisée 8 heures"),
    "cap:stase_momentanee": S("", "neutralisée et vitesse 0 jusqu'à la fin de votre prochain tour (ou jusqu'à des "
                                  "dégâts)"),
    "cap:horizon_evenements": S("moitie", "dégâts de force et vitesse 0 jusqu'au début de son prochain tour",
                                "moitié des dégâts ; chaque 1,50 m vers vous lui coûte 3 m supplémentaires"),
    "cap:alteration_memorielle": S("", "oublie jusqu'à 1 + mod. de Charisme heures passées sous le charme", "se souvient de tout"),
    "cap:commandement_morts_vivants": S("", "amicale : elle vous obéit jusqu'à ce que vous réutilisiez la capacité "
                                            "(Int 8+ : avantage au JS ; Int 12+ : nouveau JS chaque heure)",
                                        "aucun effet ; plus de nouvelle tentative possible sur elle"),
    "cap:pacte_sang": S("", "1 minute : −1d4 à ses attaques ; vous regagnez BM + Int PV la première fois à chaque "
                            "tour que votre sort la blesse"),
    "cap:drain_avatar": S("moitie", "dégâts nécrotiques complets (vous regagnez la moitié des dégâts infligés)",
                          "moitié des dégâts (vous regagnez la moitié des dégâts infligés)"),
    "cap:detonation_runique": S("moitie", "dégâts de force et repoussée de 3 m", "moitié des dégâts, pas repoussée"),
    # Moine
    "cap:vague_brulante": S("moitie", "dégâts de feu complets (Mains brûlantes)", "moitié des dégâts"),
    "cap:bras_astral": S("aucun", "dégâts de force", "aucun dégât"),
    "cap:decharge_elementaire": S("moitie", "dégâts complets (type élémentaire choisi)", "moitié des dégâts"),
    "cap:paume_vibratoire_fin": S("reussite", "elle tombe à 0 point de vie", "dégâts nécrotiques"),
    "cap:paume_fremissante_fin": S("moitie", "dégâts de force complets", "moitié des dégâts"),
    "cap:eruption_solaire": S("aucun", "dégâts radiants", "aucun dégât"),
    "cap:marionnette_sanguine": S("", "vous la déplacez de 4,50 m (sans attaque d'opportunité de votre part) et "
                                      "elle perd sa réaction"),
    "cap:ebullition_sang": S("moitie", "dégâts nécrotiques et vitesse 0 jusqu'à la fin de votre prochain tour",
                             "moitié des dégâts, sans autre effet"),
    "cap:vague_tonnante_moine": S("moitie", "dégâts de tonnerre et repoussée de 3 m",
                                  "moitié des dégâts, pas repoussée"),
    "cap:decharge_conductrice": S("aucun", "dégâts de foudre", "aucun dégât"),
    "cap:forme_eclair": S("moitie", "dégâts de foudre complets", "moitié des dégâts"),
    "cap:appel_foudre_moine": S("moitie", "dégâts de foudre complets", "moitié des dégâts"),
    "cap:onde_avatar": S("moitie", "dégâts de tonnerre et repoussée de 3 m", "moitié des dégâts, pas repoussée"),
    "cap:souffle_dragon_moine": S("moitie", "dégâts complets (type choisi)", "moitié des dégâts"),
    "cap:souffle_amplifie": S("moitie", "dégâts complets (type choisi)", "moitié des dégâts"),
    "cap:presence_terrifiante_ver": S("", "effrayée 1 minute (nouveau JS à la fin de chacun de ses tours)"),
    "cap:fureur_explosive": S("aucun", "dégâts (acide, froid, feu, foudre ou poison)", "aucun dégât"),
    "cap:heure_moisson": S("", "effrayée jusqu'à la fin de votre prochain tour"),
    "cap:toucher_longue_mort": S("moitie", "dégâts nécrotiques complets", "moitié des dégâts"),
    "cap:souffle_hiver": S("moitie", "dégâts de froid complets (Cône de froid)", "moitié des dégâts"),
    "cap:etreinte_vent_nord": S("", "paralysée (Immobilisation de personne ; nouveau JS à la fin de chacun de ses "
                                    "tours)"),
    "cap:poing_quatre_tonnerres": S("moitie", "dégâts de tonnerre et repoussée de 3 m (Vague tonnante)",
                                    "moitié des dégâts, pas repoussée"),
    "cap:poing_air": S("moitie", "dégâts contondants, repoussée de 6 m et à terre",
                       "moitié des dégâts, sans autre effet"),
    "cap:flammes_phenix": S("moitie", "dégâts de feu complets (Boule de feu)", "moitié des dégâts"),
    "cap:gong_sommet": S("moitie", "dégâts de tonnerre complets (Fracassement)", "moitié des dégâts"),
    "cap:torrent_flammes": S("moitie", "dégâts de feu complets (Mur de feu)", "moitié des dégâts"),
    "cap:ruee_esprits_vent": S("", "repoussée de 4,50 m (Bourrasque)"),
    "cap:frappe_cendres": S("moitie", "dégâts de feu complets (Mains brûlantes)", "moitié des dégâts"),
    "cap:fouet_onde": S("moitie", "dégâts contondants, et à terre ou attirée de 7,50 m",
                        "moitié des dégâts, sans autre effet"),
    "cap:lien_elementaire": S("", "déplacée de 3 m vers vous ou en s'éloignant (au choix)", "reste sur place"),
    # Occultiste
    "cap:presence_feerique": S("", "charmée ou effrayée (au choix) jusqu'à la fin de votre prochain tour"),
    "cap:presence_feerique@2024": S("", "Pas provocateur : désavantage à ses attaques contre les autres créatures "
                                        "que vous jusqu'au début de votre prochain tour"),
    "cap:fuite_brumeuse@2024": S("aucun", "Pas terrifiant : dégâts psychiques", "aucun dégât", carac="Sagesse",
                                 dd="CHA"),
    "cap:garde_entropique@2024": S("", "désavantage à ses attaques contre vous et avantage à vos attaques contre "
                                       "elle pendant toute la durée du lien télépathique", carac="Sagesse", dd="CHA"),
    "cap:sombre_delire": S("", "charmée ou effrayée 1 minute (concentration) : elle ne perçoit que vous ; fin si "
                               "elle subit des dégâts"),
    "cap:defenses_captivantes": S("", "elle subit des dégâts psychiques égaux aux dégâts que vous avez subis "
                                      "(déjà réduits de moitié)", "aucun dégât"),
    "cap:traversee_enfers_2024": S("aucun", "elle disparaît, subit les dégâts psychiques (sauf fiélon) et reste "
                                            "neutralisée jusqu'à la fin de votre prochain tour", "aucun effet"),
    "cap:aura_avatar_mort": S("moitie", "dégâts nécrotiques complets", "moitié des dégâts"),
    "cap:saut_meteore": S("aucun", "dégâts de force et attirée de 3 m vers votre point de départ", "aucun effet"),
    "cap:effondrement_singulier": S("moitie", "dégâts de force, attirée de 4,50 m vers le centre et entravée "
                                              "jusqu'à la fin de votre prochain tour", "moitié des dégâts, sans autre effet"),
    "cap:effroi_toucher": S("", "effrayée jusqu'à la fin de votre prochain tour"),
    # Paladin
    "cap:rempart_mortels": S("", "bannie (renvoyée sur son plan d'origine)"),
    "cap:renouveau_braises": S("moitie", "dégâts de feu complets", "moitié des dégâts"),
    "cap:abjuration_ennemis": S("", "effrayée 1 minute ou jusqu'à des dégâts : à son tour, une seule chose — se "
                                    "déplacer, une action ou une action bonus"),
    "cap:ange_vengeur": S("", "effrayée 1 minute ou jusqu'à des dégâts ; les attaques contre elle ont l'avantage"),
    # Rôdeur
    "cap:nemesis_mages": S("", "son sort ou sa téléportation échoue et est gaspillé"),
    "cap:torsion_seduisante": S("", "charmée ou effrayée (au choix) 1 minute (nouveau JS à la fin de chacun de ses "
                                    "tours)"),
    "cap:frayeur_predatrice": S("", "effrayée jusqu'à la fin de votre prochain tour"),
    "cap:essaim": S("", "déplacée horizontalement de 4,50 m au plus (direction de votre choix) — option « repousser » "
                        "de l'essaim (sinon : +1d6 perforants, ou vous vous déplacez de 1,50 m)", "reste sur place"),
    "cap:piege_immobilisant": S("", "entravée (action et test de Force contre le DD pour se libérer)"),
    "cap:piege_aveuglant": S("", "aveuglée jusqu'à la fin de son prochain tour"),
    "cap:piege_explosif": S("moitie", "dégâts de feu complets", "moitié des dégâts"),
    "cap:souffle_drake": S("moitie", "dégâts complets (type choisi)", "moitié des dégâts"),
    # Roublard
    "cap:voleur_sort_2024": S("", "l'effet du sort est annulé contre vous et vous volez le sort (préparé 8 heures)"),
    "cap:execution_tenebreuse": S("", "les dés de l'Attaque sournoise infligent leur maximum"),
    "cap:tir_cible": S("", "bras : lâche un objet (JS de Force) — tête : désavantage à ses attaques jusqu'à la fin "
                           "de votre prochain tour (JS de Constitution)"),
    "cap:dechirer_esprit": S("", "étourdie 1 minute (nouveau JS à la fin de chacun de ses tours)"),
    # Artificier
    "cap:attraction_magnetique": S("", "attirée de 7,50 m vers vous (puis attaque des gantelets si elle arrive à "
                                       "1,50 m)"),
    "cap:canon_occulte": S("moitie", "Lance-flammes : dégâts de feu complets (la Baliste est une attaque, le "
                                     "Protecteur donne des PV temporaires)", "moitié des dégâts"),
    "cap:exploser_canon": S("moitie", "dégâts de force complets", "moitié des dégâts"),
    "cap:protocole_diversion": S("", "désavantage à sa première attaque avant le début de votre prochain tour"),
    "cap:surcharge_flash": S("", "aveuglée jusqu'à la fin de votre prochain tour"),
    "cap:surcharge_decharge": S("moitie", "dégâts de foudre et pas de réaction jusqu'au début de son prochain tour",
                                "moitié des dégâts, réaction possible"),
    "cap:champ_stase": S("", "entravée et sans réaction jusqu'à la fin de votre prochain tour"),
    "cap:grande_horloge": S("", "subit Lenteur jusqu'au début de son prochain tour"),
}

# tuiles qui imposent un JS sans le déclarer (caractéristique du DD, caractéristique du jet)
TILE_JS = {
    "cap:ange_vengeur": ("CHA", "Sagesse"),
    "cap:essaim": ("SAG", "Force"),
    "cap:lien_elementaire": ("SAG", "Force"),
}

# ------------------------------------------------------------------ actions et options choisies
ACTIONS = {
    "don_peur_dragon": S("", "effrayée 1 minute (nouveau JS chaque fois qu'elle subit des dégâts)", carac="Sagesse",
                         dd="CHA"),                          # v58 : don Peur du dragon
    # Clerc — Conduit divin de base
    "renvoi": S("", "renvoyée 1 minute ou jusqu'à des dégâts : elle s'éloigne de vous, sans réaction, et ne peut que "
                    "Foncer ou tenter de s'échapper (détruite si son FP ne dépasse pas le seuil de Destruction des "
                    "morts-vivants)", carac="Sagesse", dd="SORT"),
    "renvoi@2024": S("aucun", "effrayée et neutralisée 1 minute ou jusqu'à des dégâts (elle s'éloigne de vous)",
                     carac="Sagesse", dd="SORT"),
    "etincelle_divine": S("moitie", "dégâts nécrotiques ou radiants complets", "moitié des dégâts",
                          carac="Constitution", dd="SORT"),
    # Roublard 2024 — Frappe rusée / Frappes retorses (DD : Dextérité)
    "frappe_malicieuse_poison": S("", "empoisonnée 1 minute (nouveau JS à la fin de chacun de ses tours)",
                                  carac="Constitution", dd="DEX"),
    "frappe_malicieuse_croc_en_jambe": S("", "à terre (taille Grande ou moins)", carac="Dextérité", dd="DEX"),
    "frappe_malicieuse_hebetement": S("", "à son prochain tour, une seule chose : se déplacer, ou une action, ou une "
                                          "action bonus", carac="Constitution", dd="DEX"),
    "frappe_malicieuse_assommer": S("", "inconsciente 1 minute ou jusqu'à des dégâts (nouveau JS à la fin de chacun "
                                        "de ses tours)", carac="Constitution", dd="DEX"),
    "frappe_malicieuse_aveugler": S("", "aveuglée jusqu'à la fin de son prochain tour", carac="Dextérité", dd="DEX"),
    # Moine — Frappe étourdissante (tuile d'action ; DD de ki : Sagesse)
    "coup_etourdissant": S("", "étourdie jusqu'à la fin de votre prochain tour", carac="Constitution", dd="SAG"),
    "coup_etourdissant@2024": S("", "étourdie jusqu'au début de votre prochain tour",
                                "vitesse réduite de moitié et la prochaine attaque contre elle a l'avantage (jusqu'au "
                                "début de votre prochain tour)", carac="Constitution", dd="SAG"),
    # Âme acérée — Déchirer l'esprit (DD : Dextérité)
    "rupture": S("", "étourdie 1 minute (nouveau JS à la fin de chacun de ses tours)", carac="Sagesse", dd="DEX"),
    # Chevalier runique (DD : Constitution)
    "rune:rune-du-feu": S("toujours", "entravée 1 minute : 2d6 dégâts de feu au début de chacun de ses tours "
                                      "(nouveau JS à la fin de chacun)", "pas entravée", carac="Force", dd="CON"),
    "rune:rune-de-la-pierre": S("", "charmée 1 minute : neutralisée, vitesse 0 (nouveau JS à la fin de chacun de "
                                    "ses tours)", carac="Sagesse", dd="CON"),
    # Archer arcanique (DD : Intelligence)
    "tir:fleche-bannissante": S("toujours", "bannie dans la Féerie jusqu'à la fin de son prochain tour (neutralisée)", "pas bannie",
                                carac="Charisme", dd="INT"),
    "tir:fleche-charmeuse": S("toujours", "charmée par un de vos alliés à 9 m jusqu'au début de votre prochain tour",
                              "pas charmée", carac="Sagesse", dd="INT"),
    "tir:fleche-affaiblissante": S("toujours", "les dégâts de ses attaques d'arme sont réduits de moitié jusqu'au "
                                               "début de votre prochain tour", "dégâts normaux", carac="Constitution",
                                   dd="INT"),
    "tir:fleche-perforante": S("moitie", "dégâts de l'arme + dés perforants complets", "moitié des dégâts",
                               carac="Dextérité", dd="INT"),
    "tir:fleche-chercheuse": S("moitie", "dégâts de l'arme + dés de force, et vous savez où elle se trouve",
                               "moitié des dégâts, sans la localiser", carac="Dextérité", dd="INT"),
    "tir:fleche-d-ombre": S("toujours", "ne voit rien au-delà de 1,50 m jusqu'au début de votre prochain tour",
                            "vision normale", carac="Sagesse", dd="INT"),
}
for _n, _c, _e in (("attaque-menacante", "Sagesse", "effrayée jusqu'à la fin de votre prochain tour"),
                   ("attaque-repoussante", "Force", "repoussée de 4,50 m (taille Grande ou moins)"),
                   ("croc-en-jambe", "Force", "à terre (taille Grande ou moins)"),
                   ("desarmement", "Force", "lâche un objet de votre choix qu'elle tient (il tombe à ses pieds)"),
                   ("provocation", "Sagesse", "désavantage à ses attaques contre les autres que vous jusqu'à la fin "
                                              "de votre prochain tour")):
    ACTIONS["manoeuvre:" + _n] = S("toujours", _e, NONE,
                                   carac=_c, dd="MANOEUVRE")

# options de Conduit divin (nom normalisé)
CHOICES = {
    # Clerc
    "radiance de l'aube": S("moitie", "dégâts radiants complets", "moitié des dégâts", carac="Constitution",
                            dd="SORT", des="2d10+{NIV}", type_degats="radiant"),
    "charme des animaux et des plantes": S("", "charmée 1 minute ou jusqu'à des dégâts (bêtes et plantes)",
                                           carac="Sagesse", dd="SORT"),
    "lecture des pensees": S("", "vous lisez ses pensées de surface 1 minute et pouvez lui lancer Suggestion sans "
                                 "emplacement (sans JS)", "aucun effet ; pas de nouvelle tentative avant un repos",
                             carac="Sagesse", dd="SORT"),
    "exigence de l'ordre": S("", "charmée jusqu'à la fin de votre prochain tour ou jusqu'à des dégâts ; elle peut "
                                 "lâcher ce qu'elle tient", carac="Sagesse", dd="SORT"),
    "malediction sanguine": S("", "vitesse 0 et désavantage à ses attaques jusqu'à la fin de son prochain tour",
                              "vitesse réduite de moitié jusqu'à la fin de son prochain tour", carac="Constitution",
                              dd="SORT"),
    "abjuration arcanique": S("", "renvoyée 1 minute ou jusqu'à des dégâts (bannie 1 minute dès le niveau 5 si son "
                                  "FP le permet)", carac="Sagesse", dd="SORT"),
    # Paladin
    "renvoi des impies": S("", "fiélons et morts-vivants : renvoyés 1 minute ou jusqu'à des dégâts",
                           carac="Sagesse", dd="SORT"),
    "renvoi de l'impie": S("", "fiélons et morts-vivants : renvoyés 1 minute ou jusqu'à des dégâts",
                           carac="Sagesse", dd="SORT"),
    "courroux de la nature": S("", "entravée (nouveau JS à la fin de chacun de ses tours)",
                               carac="Force ou Dextérité (au choix de la cible)", dd="SORT"),
    "courroux de la nature@2024": S("", "entravée 1 minute (nouveau JS à la fin de chacun de ses tours)",
                                    carac="Force", dd="SORT"),
    "renvoi des infideles": S("", "fées et fiélons : renvoyés 1 minute ou jusqu'à des dégâts, forme véritable "
                                  "révélée", carac="Sagesse", dd="SORT"),
    "condamnation de l'ennemi": S("", "effrayée 1 minute ou jusqu'à des dégâts, vitesse 0 (fiélons et "
                                      "morts-vivants : désavantage au JS)",
                                  "vitesse réduite de moitié 1 minute ou jusqu'à des dégâts", carac="Sagesse",
                                  dd="SORT"),
    "presence conquerante": S("", "effrayée 1 minute (nouveau JS à la fin de chacun de ses tours)",
                              carac="Sagesse", dd="SORT"),
    "abjuration de l'extraplanaire": S("", "renvoyée 1 minute ou jusqu'à des dégâts (aberrations, célestes, "
                                           "élémentaires, fées, fiélons)", carac="Sagesse", dd="SORT"),
    "lien hematologique": S("", "liée à vous 1 minute : une fois par tour, quand vous subissez des dégâts, elle "
                                "subit la moitié en dégâts nécrotiques (max. votre niveau de paladin)",
                            carac="Constitution", dd="SORT"),
    "cendres aveuglantes": S("", "aveuglée jusqu'à la fin de votre prochain tour", carac="Constitution", dd="SORT"),
    "reprimander la violence": S("", "dégâts radiants égaux aux dégâts qu'elle vient d'infliger",
                                 "moitié de ces dégâts (arrondie à l'inférieur)", carac="Sagesse", dd="SORT"),
    "controle des morts-vivants": S("", "elle obéit à vos ordres 24 heures (immunisée si son FP est au moins égal à "
                                        "votre niveau de paladin)", carac="Sagesse", dd="SORT"),
    "aspect terrifiant": S("", "effrayée 1 minute ; si elle finit son tour à plus de 9 m de vous, nouveau JS",
                           carac="Sagesse", dd="SORT"),
    "defi du champion": S("", "ne peut pas s'éloigner volontairement à plus de 9 m de vous", carac="Sagesse",
                          dd="SORT"),
}

# options de Conduit divin regroupées sous un seul nom dans les données : (sous-classe, noms des options)
CHANNEL_SPLIT = {
    "parjure": ("Contrôle des morts-vivants", "Aspect terrifiant"),
    "serment de la couronne": ("Défi du champion", "Renverser le cours du combat"),
}

# ------------------------------------------------------------------ effets proposés au toucher (clé on_hit)
ON_HIT = {
    "frappe_etourdissante": S("", "étourdie jusqu'à la fin de votre prochain tour", carac="Constitution", dd="SAG"),
    "frappe_etourdissante@2024": S("", "étourdie jusqu'au début de votre prochain tour",
                                   "vitesse réduite de moitié et la prochaine attaque contre elle a l'avantage "
                                   "(jusqu'au début de votre prochain tour)", carac="Constitution", dd="SAG"),
    "paume_renverser": S("", "à terre", carac="Dextérité", dd="SAG"),
    "paume_repousser": S("", "repoussée jusqu'à 4,50 m de vous", carac="Force", dd="SAG"),
    "coup_meurtrier": S("", "les dégâts de l'attaque sont doublés (doublez le total lancé)", "dégâts normaux",
                        carac="Constitution", dd="DEX"),
    "peur_de_masse": S("", "la cible et chaque créature à 3 m d'elle : effrayées jusqu'au début de votre prochain "
                           "tour", carac="Sagesse", dd="SORT"),
}


def lookup(table: dict, key: str, edition: int) -> Optional[dict]:
    if edition == 2024 and key + "@2024" in table:
        return dict(table[key], **{k: v for k, v in table[key + "@2024"].items()}) if key in table \
            else dict(table[key + "@2024"])
    return dict(table[key]) if key in table else None


def choice_key(name: str) -> str:
    return norm(name).replace("’", "'")


def _slug(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", norm(name)).strip("-")


class SaveEffectsMixin:
    """v54 — JS imposés par les capacités : {dd, carac, succes, echec, reussite, source} pour l'interface."""

    def save_dc_for(self, code: str, class_name: str = "") -> int:
        if code == "MANOEUVRE":
            return self.maneuver_dc()
        if code == "SORT":
            c = self.caster(class_name) if class_name else None
            if c is None:
                c = next(iter(self.casters()), None)
            if c is not None:
                return int(c["dc"])
            return 8 + self.prof + max(self.mod(a) for a in ("Intelligence", "Sagesse", "Charisme"))
        return 8 + self.prof + self.mod(AB.get(code, code))

    def _build_save(self, entry: Optional[dict], code: str, carac: str, class_name: str, source: str) -> Optional[dict]:
        if not entry:
            return None
        code = entry.get("dd") or code
        carac = entry.get("carac") or carac
        if not code or not carac:
            return None
        if isinstance(code, int):                        # v78 : DD fixe (pic de magie sauvage)
            return {"dd": code, "carac": carac, "succes": entry.get("succes", ""), "echec": entry.get("echec", ""),
                    "reussite": entry.get("reussite", NONE), "calcul": "DD fixe", "source": source,
                    "des": entry.get("des", ""), "type_degats": entry.get("type_degats", "")}
        ab = AB.get(code)
        how = ("8 + maîtrise + mod. de Force ou de Dextérité" if code == "MANOEUVRE" else
               "DD des sorts" if code == "SORT" else "8 + maîtrise + mod. de {}".format(ab))
        return {"dd": self.save_dc_for(code, class_name), "carac": carac, "succes": entry.get("succes", ""),
                "echec": entry.get("echec", ""), "reussite": entry.get("reussite", NONE), "calcul": how,
                "source": source, "des": entry.get("des", ""), "type_degats": entry.get("type_degats", "")}

    def action_save(self, a: dict, choice: str = "") -> Optional[dict]:
        """JS imposé par une action (tuile, manœuvre, tir, rune, Conduit divin choisi…), ou None."""
        if not a:
            return None
        if a.get("souffle") or a.get("js_race"):         # v55 : souffle draconique / de la potion, trait racial
            return dict(a.get("souffle") or a["js_race"])
        ed = getattr(self, "sheet_edition", 2014)
        aid = a.get("id", "")
        cls = a.get("classe", "")
        if a.get("conduit") or a.get("choix") == "conduit" and choice:   # v71 : une tuile par option
            name = a.get("conduit") or choice
            return self._build_save(lookup(CHOICES, choice_key(name), ed), "", "", cls, name)
        if aid == "manoeuvre" and choice:
            aid = "manoeuvre:" + _slug(choice)
        elif aid == "manoeuvre_style" or (aid.startswith("manoeuvre:") and a.get("manoeuvre")):
            aid = "manoeuvre:" + _slug(a.get("manoeuvre", ""))
        if aid.startswith("cap:"):
            code, carac = a.get("js", ""), a.get("js_carac", "")
            if not code and aid in TILE_JS:
                code, carac = TILE_JS[aid]
            return self._build_save(lookup(TILES, aid, ed), code, carac, cls, a.get("nom", ""))
        return self._build_save(lookup(ACTIONS, aid, ed), "", "", cls, a.get("nom", ""))

    def on_hit_save(self, key: str, class_name: str = "") -> Optional[dict]:
        return self._build_save(lookup(ON_HIT, key, getattr(self, "sheet_edition", 2014)), "", "", class_name, "")
