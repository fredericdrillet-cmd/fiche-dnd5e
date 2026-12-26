"""
Sous-classes 2024 sans équivalent 2014 (v52) : tuiles d'action et effets automatiques.

- Tuiles (format `class_tiles.T`, réservées aux fiches 2024 par le champ `ed`) : Voie de l'Arbre-Monde (Force
  vivifiante, Branches de l'Arbre, Voyage au gré de l'arbre), Collège de la Danse (Déplacement exaltant, Pirouettes
  coordonnées), Cercle de la Terre (Aval de la terre, Sanctuaire de dame Nature), Cercle des Mers (Courroux des
  mers), Credo des Éléments (Lien élémentaire, Décharge élémentaire), Sorcellerie draconique (Compagnon draconique),
  Évocateur (Surcharge magique).
- Effets (`Subclass2024Mixin`) : PV temporaires de la Vitalité de l'arbre à l'entrée en rage, choix du Cœur sauvage
  (Rage du prédateur, Aspect de faune, Puissance de la faune) et résistances de l'Ours, Protégé de dame Nature,
  Enfant des tempêtes, Avatar de bataille, dé d'inspiration aux frappes à mains nues (Danse), outils de l'Assassin,
  Frappes surprises, Héros du champ d'honneur et Survivant du Champion (début de tour, jets contre la mort).
"""
from __future__ import annotations

from .rules import norm

LONG, SHORT = "repos long", "repos court"


def _t(tid, nom, icone, classe, sc, niveau, kind, desc, **kw):
    from .class_tiles import T
    tile = T(tid, nom, icone, classe, sc, niveau, kind, desc, **kw)
    tile["ed"] = 2024
    return tile


def tiles_2024() -> list[dict]:
    KI = {"ressource": "ki", "n": 1}
    INSP = {"ressource": "inspiration", "n": 1}
    FORME = {"ressource": "forme", "n": 1}
    return [
        # Occultiste — Ruse magique (aptitude de base en 2024)
        _t("ruse_magique", "Ruse magique", "🌀", "Occultiste", "", 2, "Spécial",
           "1 minute de rite : récupérez la moitié de vos emplacements de pacte (arrondie au supérieur) — appliqué "
           "automatiquement.", uses=1),
        # Roublard — Visée stable (aptitude de base en 2024)
        _t("visee_stable_2024", "Visée stable", "🎯", "Roublard", "", 3, "Action bonus",
           "Sans vous être déplacé ce tour : avantage à votre prochaine attaque ce tour-ci ; votre vitesse tombe à 0 "
           "jusqu'à la fin du tour."),
        # Barbare — Voie de l'Arbre-Monde
        _t("force_vivifiante", "Force vivifiante", "🌳", "Barbare", "arbre-monde", 3, "Spécial",
           "Au début de votre tour, en rage : une autre créature à 3 m gagne des PV temporaires (autant de d6 que "
           "votre bonus aux dégâts de rage).", degats="{RAGE_DES}d6", requiert="rage"),
        _t("branches_arbre", "Branches de l'Arbre", "🌿", "Barbare", "arbre-monde", 6, "Réaction",
           "Une créature commence son tour à 9 m, en rage : JS de Force ou elle est téléportée à 1,50 m de vous "
           "(vitesse réduite à 0 jusqu'à la fin du tour).", js="FOR", js_carac="Force", requiert="rage"),
        _t("voyage_arbre", "Voyage au gré de l'arbre", "🌲", "Barbare", "arbre-monde", 14, "Action bonus",
           "En rage : téléportation jusqu'à 18 m (une fois par rage : 45 m avec six créatures consentantes).",
           requiert="rage"),
        # Barde — Collège de la Danse
        _t("deplacement_exaltant", "Déplacement exaltant", "💃", "Barde", "danse", 6, "Réaction",
           "Un ennemi termine son tour à 1,50 m : déplacez-vous de la moitié de votre vitesse, puis un allié à 9 m "
           "aussi (sans attaque d'opportunité).", cout=INSP),
        _t("pirouettes_coordonnees", "Pirouettes coordonnées", "🎶", "Barde", "danse", 6, "Spécial",
           "En lançant l'initiative : vous et vos alliés à 9 m ajoutez le dé d'inspiration à l'initiative.",
           cout=INSP, degats="1{DE_INSP}"),
        # Druide — Cercle de la Terre
        _t("aval_terre", "Aval de la terre", "🌼", "Druide", "cercle de la terre", 3, "Action",
           "Sphère de 3 m à 18 m : JS de Constitution ou dégâts nécrotiques (moitié si réussite) ; une créature de "
           "la zone regagne autant de d6 en PV.", cout=FORME, degats={3: "2d6", 10: "3d6", 14: "4d6"},
           type_degats="nécrotique", js="SAG", js_carac="Constitution"),
        _t("sanctuaire_nature", "Sanctuaire de dame Nature", "🌳", "Druide", "cercle de la terre", 14, "Action",
           "Cube de 4,50 m à 36 m pendant 1 minute : abri partiel et résistance de Protégé de dame Nature pour vous "
           "et vos alliés.", cout=FORME),
        # Druide — Cercle des Mers
        _t("courroux_mers", "Courroux des mers", "🌊", "Druide", "cercle des mers", 3, "Action bonus",
           "Dépensez une Forme sauvage : des embruns vous entourent à 1,50 m (3 m dès le niveau 6) pendant 10 minutes. "
           "Tout de suite, une créature dans les embruns fait un JS de Constitution ou subit les dégâts de froid et est "
           "repoussée de 4,50 m (taille G ou moins). Aux tours suivants : tuile « Embruns ».", cout=FORME,
           degats="{MOD_SAG_MIN}d6", type_degats="froid", js="SAG", js_carac="Constitution", effet="courroux_mers"),
        _t("courroux_mers_embruns", "Courroux des mers : embruns", "🌊", "Druide", "cercle des mers", 3, "Action bonus",
           "Tant que les embruns vous entourent, sans rien dépenser : une créature à 1,50 m (3 m dès le niveau 6) fait un "
           "JS de Constitution ou subit les dégâts de froid et est repoussée de 4,50 m (taille G ou moins).",
           degats="{MOD_SAG_MIN}d6", type_degats="froid", js="SAG", js_carac="Constitution", requiert="courroux_mers",
           capacite="Courroux des mers"),
        # Moine — Credo des Éléments
        _t("lien_elementaire", "Lien élémentaire", "🌀", "Moine", "credo des elements", 3, "Spécial",
           "10 minutes : allonge +3 m de vos frappes à mains nues, qui infligent acide, froid, feu, foudre ou tonnerre "
           "et peuvent déplacer la cible de 3 m (JS de Force).", cout=KI, effet="lien_elementaire"),
        _t("decharge_elementaire", "Décharge élémentaire", "💥", "Moine", "credo des elements", 6, "Action",
           "Sphère de 6 m à 36 m : JS de Dextérité, trois dés d'arts martiaux (moitié si réussite).",
           cout={"ressource": "ki", "n": 2}, degats="3d{MA}", js="SAG", js_carac="Dextérité"),
        # Ensorceleur — Sorcellerie draconique
        _t("compagnon_draconique", "Compagnon draconique", "🐉", "Ensorceleur", "draconique", 18, "Action",
           "Convocation de dragon sans composante ni emplacement ; vous pouvez renoncer à la concentration (durée : "
           "1 minute).", uses=1),
        # Magicien — Évocateur
        _t("surcharge_magique", "Surcharge magique", "⚡", "Magicien", "evocateur", 14, "Spécial",
           "Sort de magicien de niveau 1 à 5 : dégâts maximum. La première fois sans contrepartie ; ensuite 2d12 "
           "nécrotiques par niveau d'emplacement (+1d12 à chaque nouvelle utilisation).", uses=1,
           effet="surcharge_magique"),
    ]


# tuile 2014 -> aptitude 2024 équivalente (nom différent) ; nom, texte et niveau 2024 remplacent ceux de 2014
TILE_FEATURE_2024 = {
    "cap:riposte_glorieuse": "Défense glorieuse",        # v90
    "cap:manteau_injonction": "Mante de majesté",         # v83
    "cap:capacite_inegalee": "Compétence hors-pair", "cap:ultime_misericorde": "Main de la miséricorde ultime",
    "cap:vagabond_brumes": "Vagabond brumeux", "cap:passe_passe": "Escamotage et main de mage", "cap:discours_telepathique": "Parole télépathique", "cap:distorsion_implosive": "Implosion déformante",
    "cap:transe_ordre": "Transe de l’ordre", "cap:magie_guerriere": "Magie de combat", "cap:majeste_inebranlable": "Majesté souveraine",   # v53
    "cap:manteau_inspiration": "Mante d'inspiration", "cap:manteau_majeste": "Mante de majesté",
    "cap:inspiration_combat": "Inspiration martiale", "cap:eclat_protecteur": "Illumination protectrice",
    "cap:forme_etoilee": "Forme stellaire", "cap:forme_etoilee_calice": "Forme stellaire",
    "cap:forme_etoilee_dragon": "Forme stellaire", "cap:fleche_etoilee": "Forme stellaire", "cap:calice_soin": "Forme stellaire",
    "cap:ailes_dragon": "Ailes draconiques",
    "cap:marees_chaos": "Marée du chaos", "cap:chance_alteree": "Chance forcée", "cap:lien_arme": "Arme occulte",
    "cap:moi_illusoire": "Double illusoire", "cap:main_souffrance": "Main du mal",
    "cap:pas_ombre_moine": "Foulée d'ombre", "cap:plenitude_corps": "Plénitude physique",
    "cap:presence_feerique": "Foulée des fées", "cap:fuite_brumeuse": "Échappatoire brumeuse",
    "cap:garde_entropique": "Combattant clairvoyant", "cap:ange_vengeur": "Ange de la vengeance",
    "cap:ordre_compagnon": "Compagnon primitif", "cap:frappes_terribles": "Frappes terrifiantes",
    "cap:torsion_seduisante": "Revirement envoûtant", "cap:embuscade_terrible": "Embuscade effrayante",
    "cap:tueur_colosses": "Proie du chasseur",
    # v55 : même capacité, nom 2024 différent
    "cap:couronne_lumiere": "Halo de lumière", "cap:poussee_telekinetique": "Adepte télékinésique",
    "cap:entrainement_exceptionnel": "Entraînement exceptionnel", "cap:briseur_hordes": "Proie du chasseur",
    "cap:defense_attaques_multiples": "Tactiques défensives",
}
TILES_HIDDEN_2024 = {"cap:frenesie",                     # mécanisme 2024 différent : voir subclass24_riders
                     # v55 : aptitudes 2014 absentes de la sous-classe 2024 (une tuile 2014 sans aptitude 2024
                     # correspondante ne doit pas s'afficher sur une fiche 2024 : voir test_v55_tuiles_2024)
                     "cap:obstination_fanatique", "cap:representation_envoutante", "cap:replique_amelioree",
                     "cap:ressourcement", "cap:guerison_lune", "cap:forme_elementaire", "cap:mille_formes", "cap:presence_draconique",
                     "cap:artiste_ombres", "cap:sombre_delire", "cap:tueur_geants", "cap:escroquerie_polyvalente",
                     # v58 : résistance permanente ; amélioration d'un sort ; doublon de la tuile 2024
                     "cap:affinite_elementaire", "cap:asservissement", "cap:surcharge_magique_2014",
                     # une tuile 2024 existe à côté (Paladin des anciens, Escroc arcanique)
                     "cap:sentinelle_immortelle_2014", "cap:voleur_sort"}
from .class_tiles_mains import HIDDEN_2024 as _HAND_HIDDEN  # noqa: E402
TILES_HIDDEN_2024 |= _HAND_HIDDEN

# v58 : mécanisme 2024 différent de la tuile 2014 (type d'action, utilisations, dés, coût, texte)
_SHORT = {"recover": SHORT}
TILE_RULES_2024 = {
    "cap:presence_intimidante": dict(type="Action bonus", js="FOR", uses=1, ou_cout={"ressource": "rage", "n": 1}),
    "cap:manteau_inspiration": dict(degats="1{DE_INSP}", description=(
        "Lancez un dé d'Inspiration bardique : jusqu'à mod. de Charisme autres créatures à 18 m gagnent des PV "
        "temporaires égaux à DEUX FOIS le résultat du dé et peuvent se déplacer (réaction) sans attaque "
        "d'opportunité.")),
    "cap:pretre_guerre": dict(_SHORT),
    "cap:eclat_protecteur": dict(recover={1: LONG, 6: SHORT}),
    "cap:couronne_lumiere": dict(uses="MOD:Sagesse"),
    "cap:eclair_tracant_carte": dict(uses="MOD:Sagesse"),
    "cap:presage_cosmique_fortune": dict(uses="MOD:Sagesse"),
    "cap:ailes_dragon": dict(uses=1, ou_cout={"ressource": "sorcellerie", "n": 3}),
    "cap:chance_alteree": dict(cout={"ressource": "sorcellerie", "n": 1}),
    "cap:retablir_equilibre": dict(uses="MOD:Charisme"),
    "cap:plenitude_corps": dict(type="Action bonus", uses="MOD:Sagesse", degats="1d{MA}+{MOD_SAG}"),
    "cap:presence_feerique": dict(type="Action bonus", uses="MOD:Charisme", recover=LONG),
    "cap:fuite_brumeuse": dict(uses=None, partage="presence_feerique", ou_cout={"emplacement": True}),
    "cap:chance_tenebres": dict(uses="MOD:Charisme", recover=LONG),
    "cap:nimbe_sacre": dict(type="Action bonus", degats="{MOD_CHA}+{BM}", ou_cout={"emplacement": True}),
    "cap:champion_antique": dict(type="Action bonus", ou_cout={"emplacement": True}),
    "cap:ange_vengeur": dict(type="Action bonus", ou_cout={"emplacement": True}),
    "cap:embuscade_terrible": dict(uses="MOD:Sagesse", degats={3: "2d6", 11: "2d8"}, type_degats="psychique",
                                   attaque_arme=False, par_tour=True, description=(
        "Frappe terrifiante : une fois par tour, quand vous touchez une créature avec une arme, dégâts psychiques "
        "supplémentaires. (Premier tour du combat : vitesse +3 m.)")),
    "cap:garde_entropique": dict(type="Spécial", ou_cout={"pacte": True}, js="CHA", js_carac="Sagesse"),
    "cap:magie_guerre": dict(type="Spécial", attaque_arme=False, par_tour=True),
}
# Règle courte de la tuile 2024 : le livre ouvre souvent par une phrase d'ambiance, qui ne dit ni quoi faire ni à
# quelle portée (et la carte y lit la visée).
TEXTS_2024 = {
    "rage_implacable": "En rage, vous tombez à 0 PV sans mourir : JS de Constitution DD 10 (+5 à chaque nouvelle utilisation, "
                       "remis à 10 au repos) — en cas de réussite, vos PV remontent à 2 × votre niveau de barbare.",
    "ailes_dragon": "Des ailes vous poussent pendant 1 heure (ou jusqu'à ce que vous les renvoyiez) : vol de 18 m.",
    "ange_vengeur": "10 minutes : vol de 18 m (stationnaire) ; un ennemi qui commence son tour dans votre Aura de protection "
                    "fait un JS de Sagesse ou est effrayé 1 minute ou jusqu'à des dégâts (avantage aux attaques contre lui).",
    "champion_antique": "1 minute : 10 PV regagnés au début de chacun de vos tours ; vos sorts d'une action peuvent se lancer "
                        "par une action bonus ; dans votre Aura de protection, vos ennemis ont le désavantage aux JS contre "
                        "vos sorts et votre Conduit divin.",
    "chance_alteree": "Juste après le d20 d'une autre créature que vous voyez : lancez 1d4 et ajoutez-le ou retirez-le de son jet.",
    "chance_tenebres": "Après le jet d'un test de caractéristique ou de sauvegarde, avant son effet : ajoutez 1d10 (une fois par "
                       "jet).",
    "couronne_lumiere": "1 minute (vous pouvez l'éteindre) : lumière vive sur 18 m, faible sur 9 m de plus ; vos ennemis dans la "
                        "lumière vive ont le désavantage aux JS contre votre Éclat de l'aube et vos sorts de feu ou radiants.",
    "defense_attaques_multiples": "Une créature vous touche : elle a le désavantage à ses autres attaques contre vous jusqu'à "
                                  "la fin du tour.",
    "entrainement_exceptionnel": "Quand vous donnez un ordre à votre bête par une action bonus, elle peut aussi Foncer, Se "
                                 "désengager, Esquiver ou Aider par sa propre action bonus. Ses attaques infligent, au choix, "
                                 "des dégâts de force.",
    "fuite_brumeuse": "Vous subissez des dégâts : Foulée brumeuse (9 m), avec un effet au choix. Disparition : invisible "
                      "jusqu'au début de votre prochain tour, une attaque, des dégâts ou un sort. Terrifiant : les créatures à "
                      "1,50 m du départ ou de l'arrivée font un JS de Sagesse ou subissent 2d10 psychiques.",
    "garde_entropique": "En liant une créature par votre Esprit éveillé : elle fait un JS de Sagesse ou, tant que dure le lien, "
                        "elle a le désavantage à ses attaques contre vous et vous avez l'avantage contre elle.",
    "legende_vivante": "10 minutes : avantage aux tests de Charisme ; une fois par tour, une attaque d'arme ratée touche quand "
                       "même ; JS raté : relancez-le par une réaction.",
    "manteau_majeste": "Injonction sans emplacement, tout de suite puis par une action bonus à chaque tour, pendant 1 minute "
                       "(concentration). Une créature charmée par vous rate d'office son JS.",
    "marees_chaos": "Avant de lancer un d20 (attaque, test, JS) : avantage. Revient après un repos long, ou dès que vous lancez "
                    "un sort d'ensorceleur avec un emplacement (lancez alors sur la table de magie sauvage).",
    "moi_illusoire": "Une attaque vous touche : un double illusoire s'interpose et l'attaque rate d'office.",
    "nimbe_sacre": "10 minutes : lumière du soleil dans votre Aura de protection ; un ennemi qui y commence son tour subit mod. "
                   "de Charisme + bonus de maîtrise dégâts radiants ; avantage à vos JS contre fiélons et morts-vivants.",
    "ordre_compagnon": "Votre bête agit pendant votre tour : ordonnez-lui sa Frappe ou une autre action (sans ordre, elle "
                       "Esquive). Vous pouvez aussi donner cet ordre en sacrifiant une attaque de l'action Attaquer.",
    "plenitude_corps": "Lancez votre dé d'arts martiaux : vous regagnez le résultat + mod. de Sagesse PV (minimum 1).",
    "vengeur_implacable": "Votre attaque d'opportunité touche : la vitesse de la cible tombe à 0 jusqu'à la fin du tour, puis "
                          "déplacez-vous de la moitié de votre vitesse sans attaque d'opportunité.",
    "capacite_inegalee": "Test de caractéristique ou jet d'attaque raté : ajoutez un dé d'inspiration bardique (il n'est pas "
                         "dépensé si le jet rate quand même).",
    "benediction_escroc": "Vous ou une créature consentante à 9 m : avantage aux tests de Dextérité (Discrétion) jusqu'à votre "
                          "prochain repos long ou une nouvelle bénédiction.",
    "presence_feerique": "Foulée brumeuse sans emplacement (téléportation de 9 m), avec un effet au choix. Rafraîchissant : "
                         "vous ou une créature à 3 m gagnez 1d10 PV temporaires. Provocateur : les créatures à 1,50 m du "
                         "départ font un JS de Sagesse ou ont le désavantage contre les autres que vous jusqu'à votre "
                         "prochain tour.",
    "presence_intimidante": "Les créatures de votre choix à 9 m : JS de Sagesse ou effrayées 1 minute (nouveau JS à la fin de "
                            "chacun de leurs tours).",
    "pretre_guerre": "Une attaque avec une arme ou une frappe à mains nues.",
    "magie_guerre": "Action Attaquer : remplacez une de vos attaques par un sort mineur de magicien d'une action.",
    "majeste_inebranlable": "1 minute : la première attaque qui vous touche à chaque tour, l'attaquant fait un JS de Charisme "
                            "ou son attaque rate.",
}
for _k, _d in TEXTS_2024.items():
    TILE_RULES_2024["cap:" + _k] = dict(TILE_RULES_2024.get("cap:" + _k, {}), description=_d)
# règle inchangée en 2024 : le texte court de la tuile 2014 reste
SAME_2024 = {"cap:" + _k for _k in (
    "manteau_injonction",
    "distorsion_implosive", "eclair_tracant_carte", "lumiere_guerisseuse", "main_guerison", "main_souffrance",
    "pas_ombre_moine", "ultime_misericorde", "vagabond_brumes", "bastion_loi", "cavalcade_mecanique", "defense_glorieuse",
    "discours_telepathique", "eclat_protecteur", "frappes_terribles", "inspiration_combat", "lien_arme", "mains_lestes",
    "mots_cinglants", "passe_passe", "poussee_telekinetique", "presage_cosmique_fortune", "presage_cosmique_sort",
    "legende_sauvegarde", "legende_touche", "presence_zelee", "protection_projetee", "riposte_glorieuse", "realite_illusoire", "represailles", "retablir_equilibre", "revelation_chair",
    "torsion_seduisante", "transe_ordre", "tueur_colosses", "briseur_hordes")}
# l'aptitude 2024 donne plusieurs tuiles, ou porte un nom qui ne dit pas ce que fait la tuile : la tuile garde le sien
OWN_NAME_2024 = {"cap:manteau_injonction", "cap:eclair_tracant_carte", "cap:tueur_colosses", "cap:briseur_hordes", "cap:defense_attaques_multiples",
                 "cap:poussee_telekinetique", "cap:presage_cosmique_fortune", "cap:presage_cosmique_sort", "cap:legende_sauvegarde",
                 "cap:legende_touche", "cap:riposte_glorieuse"}

TERRAIN_RESIST = {"Aride": "feu", "Polaire": "froid", "Tempérée": "foudre", "Tropicale": "poison"}
BEAR_RESIST = ["acide", "contondant", "feu", "foudre", "froid", "perforant", "poison", "tonnerre", "tranchant"]
WILD_HEART = [
    ("coeur_sauvage_rage", 3, "Rage du prédateur (en entrant en rage)", {
        "Ours": "En rage : résistance à tous les dégâts sauf force, nécrotiques, psychiques et radiants.",
        "Aigle": "En entrant en rage : Se désengager et Foncer ; en rage, les deux par une action bonus.",
        "Loup": "En rage : vos alliés ont l'avantage aux attaques contre les ennemis à 1,50 m de vous."}),
    ("coeur_sauvage_aspect", 6, "Aspect de faune (après un repos long)", {
        "Chouette": "Vision dans le noir 18 m (ou +18 m).",
        "Panthère": "Vitesse d'escalade égale à votre vitesse.",
        "Saumon": "Vitesse de nage égale à votre vitesse."}),
    ("coeur_sauvage_puissance", 14, "Puissance de la faune (en entrant en rage)", {
        "Faucon": "En rage, sans armure : vitesse de vol égale à votre vitesse.",
        "Lion": "En rage : les ennemis à 1,50 m ont le désavantage aux attaques contre d'autres cibles que vous.",
        "Bélier": "En rage : une créature de taille G ou moins touchée au corps à corps tombe à terre."}),
]


class Subclass2024Mixin:
    """Mélangé à Engine : utilise class_level, ch, sheet_edition, mod, prof, active_effect_keys…"""

    def _sub24(self, cls: str, frag: str, lvl: int = 3) -> int:
        if getattr(self, "sheet_edition", 2014) != 2024:
            return 0
        e = self.ch.find_class(cls)
        return e["niveau"] if e and e["niveau"] >= lvl and frag in norm(e.get("sous_classe", "")) else 0

    def _opt(self, key: str) -> str:
        picked = (self.ch.options_classe or {}).get(key, [])
        return picked[0] if picked else ""

    # ------------------------------------------------------------------ choix
    def subclass24_option_sets(self) -> list[dict]:
        out = []
        for key, lvl, label, options in WILD_HEART:
            if self._sub24("Barbare", "coeur sauvage", lvl):
                out.append({"key": key, "label": label, "total": 1, "options": dict(options),
                            "chosen": list((self.ch.options_classe or {}).get(key, []))[:1]})
        return out

    # ------------------------------------------------------------------ modificateurs
    def subclass24_modifiers(self) -> list[tuple[str, dict]]:
        out = []
        raging = "rage" in self.active_effect_keys()
        if raging and self._sub24("Barbare", "coeur sauvage") and self._opt("coeur_sauvage_rage") == "Ours":
            out.append(("Rage du prédateur : Ours", {"resistances": list(BEAR_RESIST)}))
        e = self.ch.find_class("Druide")
        if self._sub24("Druide", "cercle de la terre", 10):
            terrain = self.land_terrain(e)
            if terrain in TERRAIN_RESIST:
                out.append(("Protégé de dame Nature", {"resistances": [TERRAIN_RESIST[terrain]]}))
        if self._sub24("Druide", "cercle des mers", 10) and "courroux_mers" in self.active_effect_keys():
            out.append(("Enfant des tempêtes", {"resistances": ["froid", "foudre", "tonnerre"]}))
        if self._sub24("Ensorceleur", "draconique", 6) and self.elemental_affinity_type():   # v58
            out.append(("Affinité élémentaire", {"resistances": [self.elemental_affinity_type()]}))
        if self._sub24("Clerc", "domaine de la guerre", 17):
            out.append(("Avatar de bataille", {"resistances": ["contondant", "perforant", "tranchant"]}))
        return out

    def elemental_affinity_type(self) -> str:
        """v58 : type de l'Affinité élémentaire — choisi en 2024, celui de l'ancêtre dragon en 2014."""
        from .engine_extras import DRACONIC
        if self._sub24("Ensorceleur", "draconique", 6):
            return norm(self._opt("affinite_draconique"))
        return norm(DRACONIC.get(self.ch.ascendance_ensorceleur, ("",))[0])

    def subclass_after_rest(self, long: bool) -> None:
        """v58 : réserves qui ne se remplissent pas simplement — Surtension (une au repos long ; une au repos court
        s'il n'en reste aucune) et Carapace nécrotique (1d4 repos longs)."""
        self.etat.pop("rage_implacable", None)           # v72 : le DD revient à 10
        self.etat.pop("chute", None)
        if long:
            self.etat.pop("pouvoir_divin", None)
        elif self.exhaustion_level() and any(a["id"] in ("cap:infatigable", "cap:infatigable_2024") for a in self.class_actions()):
            self.set_exhaustion(self.exhaustion_level() - 1)   # Infatigable (rôdeur 10) : un niveau par repos court
        tr = next((t for t in self.class_tile_trackers() if t["key"] == "cap:surtension"), None)
        if tr and (long or self.resource_used(tr["key"]) >= tr["total"]):
            self.set_resource_used(tr["key"], tr["total"] - 1)
        wait = int(self.etat.get("carapace_repos", 0) or 0)
        if long and wait:
            self.etat["carapace_repos"] = wait - 1
            if wait > 1:
                self.set_resource_used("cap:carapace_necrotique", 1)

    def subclass24_darkvision(self) -> float:
        return 18.0 if self._sub24("Barbare", "coeur sauvage", 6) and self._opt("coeur_sauvage_aspect") == "Chouette" \
            else 0.0

    def subclass24_unarmed_die(self) -> int:
        """Collège de la Danse : dé d'inspiration bardique aux frappes à mains nues (sans armure ni bouclier)."""
        if not self._sub24("Barde", "danse") or self.ch.armure.get("bouclier"):
            return 0
        armor = self.db.armors.get(self.ch.armure.get("nom", ""), {})
        if armor.get("categorie", "aucune") != "aucune":
            return 0
        tr = next((t for t in self.resource_trackers() if t["key"] == "inspiration"), None)
        de = (tr or {}).get("de", "") or "d6"
        try:
            return int(str(de).lstrip("d"))
        except ValueError:
            return 6

    def subclass24_tools(self) -> list[str]:
        return ["Accessoires de déguisement", "Matériel d’empoisonneur"] if self._sub24("Roublard", "assassin") else []

    def subclass24_riders(self) -> list[tuple[str, str]]:
        out = []
        n = self._sub24("Roublard", "assassin")
        if n:
            out.append(("Frappes surprises (1er round, cible qui n'a pas joué, avec l'Attaque sournoise)", str(n)))
        if self._sub24("Barbare", "berserker") and "rage" in self.active_effect_keys():
            bonus = max(1, self.rage_damage_bonus())
            out.append(("Frénésie (Attaque téméraire, première cible touchée ce tour)", "{}d6".format(bonus)))
        return out

    # ------------------------------------------------------------------ déclencheurs
    def on_rage_start(self) -> str:
        msgs = []
        lvl = self._sub24("Barbare", "arbre-monde")
        if lvl:
            self.apply_temp_hp(lvl)
            msgs.append("Vitalité de l'arbre : {} PV temporaires".format(lvl))
        if "rage" not in self.ch.effets_actifs:          # la rage est ajoutée par l'action : on l'anticipe
            self.ch.effets_actifs.append("rage")
        frost = self.class_level("Barbare") if "colosse des glaces" in norm(
            (self.ch.find_class("Barbare") or {}).get("sous_classe", "")) and self.class_level("Barbare") >= 3 else 0
        if frost:                                        # v53 : Armure de givre éternel
            self.apply_temp_hp(frost)
            msgs.append("Armure de givre éternel : {} PV temporaires".format(frost))
        if "geant" in norm((self.ch.find_class("Barbare") or {}).get("sous_classe", "")) and \
                self.class_level("Barbare") >= 6:
            msgs.append("Fendoir élémentaire : choisissez le type de dégâts de votre arme")
        if self.class_level("Barbare") >= 7 and (self.has_tasha("bond instinctif") or self.sheet_edition == 2024):
            msgs.append("Bond instinctif : déplacez-vous jusqu'à la moitié de votre vitesse")
        if hasattr(self, "wild_barbarian_level") and self.wild_barbarian_level() >= 3:
            self.wild_surge_due = True                    # v53 : Accès sauvage — l'interface lance le d8
            msgs.append("Accès sauvage : lancez le d8 de magie sauvage")
        gone = self.purge_immune_conditions()            # Rage aveugle (Berserker, 2014 et 2024)
        if gone:
            msgs.append("Rage aveugle : fin de " + ", ".join(gone))
        return " — ".join(msgs)

    def subclass24_turn_start(self) -> list[str]:
        """Début de tour (nouveau round) : Héros du champ d'honneur, Ralliement héroïque (Champion 2024)."""
        msgs = []
        if self._sub24("Guerrier", "champion", 10) and not self.ch.inspiration:
            self.ch.inspiration = True
            msgs.append("Héros du champ d'honneur : Inspiration héroïque")
        old = getattr(self, "sheet_edition", 2014) != 2024 and self._sub_level("Guerrier", "champion") >= 18   # v81 : Survivant
        if old or self._sub24("Guerrier", "champion", 18):
            hp = self.ch.pv_actuels if self.ch.pv_actuels >= 0 else self.hp_max()
            if 1 <= hp <= self.hp_max() // 2:
                gained = self.heal(5 + self.mod("Constitution"))
                if gained:
                    msgs.append("{} : +{} PV".format("Survivant" if old else "Ralliement héroïque", gained))
        return msgs

    def death_save_crit_min(self) -> int:
        return 18 if self._sub24("Guerrier", "champion", 18) else 20

    def tile_feature_2024(self, tile: dict) -> dict:
        """Aptitude 2024 d'une tuile 2014 sur une fiche 2024 (sous-classe renommée) : {nom, description, niveau}."""
        if getattr(self, "sheet_edition", 2014) != 2024 or tile.get("ed") or not tile.get("sc"):
            return {}
        e = self.ch.find_class(tile["classe"])
        sub = self.db.subclass(tile["classe"], (e or {}).get("sous_classe", "")) if e else None
        if not sub or str(sub.get("edition", "")) != "2024":
            return {}
        if tile["id"] in TILES_HIDDEN_2024:
            return {"masquer": True}
        target = norm(TILE_FEATURE_2024.get(tile["id"], tile["nom"])).replace("’", "'")
        feats = sub.get("capacites", [])
        f = next((x for x in feats if norm(x["nom"]).replace("’", "'") == target), None) or \
            next((x for x in feats if target in norm(x["nom"]).replace("’", "'")
                  or norm(x["nom"]).replace("’", "'") in target), None)
        if not f:
            return {}
        if target == "forme stellaire":                  # v69 : une tuile par constellation, chacune garde son nom
            return {"nom": tile["nom"], "description": tile["description"], "niveau": int(f["niveau"])}
        from .class_actions import short_text
        return {"nom": tile["nom"] if tile["id"] in OWN_NAME_2024 else f["nom"], "niveau": int(f["niveau"]),
                "description": tile["description"] if tile["id"] in SAME_2024 else short_text(f["description"], 320)}

    def channel_options_2024(self, class_name: str, entry: dict, sub: dict) -> list[dict]:
        """Options de Conduit divin d'une sous-classe 2024 : aptitudes qui dépensent « une utilisation de votre
        Conduit divin » (Préservation de la vie, Radiance de l'aube, Frappe guidée, Arme sacrée…)."""
        from .class_actions import short_text
        out = []
        for f in sub.get("capacites", []):
            d = norm(f.get("description", ""))
            if f["niveau"] > entry["niveau"] or "conduit divin" not in d or "utilisation" not in d:
                continue
            out.append({"nom": f["nom"], "description": f["description"], "court": short_text(f["description"])})
        return out
