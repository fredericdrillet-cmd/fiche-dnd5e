"""
Actions et capacités spéciales de classe (encart « Actions de classe » de l'onglet Combat) — logique pure.

Les actions sont décrites dans data/Actions_Classes.json (classe, sous-classe, niveau, coût, jet, dégâts...).
Ce module :
    - calcule les nouvelles ressources à sphères (dés de supériorité, Second souffle, Sursaut d'activité,
      Conduit divin, Inspiration bardique, Sens divin) en plus de la Rage et du Ki existants ;
    - filtre les actions réellement disponibles pour le personnage (classe, niveau, sous-classe) ;
    - résout les formules ({ARTS_MARTIAUX}, {SUPERIORITE}, {SOURNOISE}, {CHATIMENT}...) ;
    - utilise une action : vérifie la ressource (verrouillage à épuisement), la dépense, applique l'état associé
      et renvoie les jets à animer (d20 d'attaque, dés de dégâts / soins / dé de ressource).
"""
from __future__ import annotations

import math
import random
import re
from typing import Optional

from . import dice as D
from . import rules as R
from .rules import norm
from .conditions import INCAPACITATING
from .channel_tiles import ChannelTilesMixin, slug as channel_slug
from .features_2024 import sub_norm_of

# clé de ressource -> (libellé, icône de sphère (OrbBar), récupération)
CLASS_RESOURCES = {
    "superiorite": ("Dés de supériorité", "superiorite", "repos court"),
    "superiorite_tech": ("Dé de supériorité (Technique supérieure)", "superiorite", "repos court"),
    "second_souffle": ("Second souffle", "souffle", "repos court"),
    "sursaut": ("Sursaut d'activité", "sursaut", "repos court"),
    "conduit": ("Conduit divin", "conduit", "repos court"),
    "inspiration": ("Inspiration bardique", "inspiration", "repos long"),
    "sens_divin": ("Sens divin", "sens", "repos long"),
    "imposition": ("Imposition des mains", "jauge", "repos long"),
    "chant_lame": ("Chant de la lame", "inspiration", "repos long"),
    "psionique": ("Dés psioniques", "psionique", "repos long"),
    # utilisations internes (sans sphères affichées) : première utilisation gratuite, récupération d'un dé
    "murmures_gratuit": ("Murmures psychiques gratuits", "ki", "repos long"),
    "voile_gratuit": ("Voile psychique gratuit", "ki", "repos long"),
    "rupture_gratuit": ("Rupture spirituelle gratuite", "ki", "repos long"),
    "psi_recup": ("Récupération psionique", "ki", "repos court"),     # réserve de PV : jauge, pas de sphères
}
SHORT_REST_KEYS = ("ki", "forme", "superiorite", "superiorite_tech", "second_souffle", "sursaut", "conduit",
                   "psi_recup")
SUPERIOR_TECHNIQUE = "Technique supérieure"


def psionic_die(rogue_level: int) -> int:
    """Lame psychique : d6 (niv. 3), d8 (5), d10 (11), d12 (17)."""
    return 6 if rogue_level < 5 else 8 if rogue_level < 11 else 10 if rogue_level < 17 else 12


def superiority(level: int) -> tuple[int, int]:
    """Maître de guerre : (nombre de dés, faces) — 4d8 au niveau 3, 5 au 7, d10 au 10, 6 au 15, d12 au 18."""
    count = 4 if level < 7 else 5 if level < 15 else 6
    sides = 8 if level < 10 else 10 if level < 18 else 12
    return count, sides


def bardic_die(level: int) -> int:
    return 6 if level < 5 else 8 if level < 10 else 10 if level < 15 else 12


def channel_divinity(cleric: int, paladin: int) -> int:
    clerc = 0 if cleric < 2 else 1 if cleric < 6 else 2 if cleric < 18 else 3
    pal = 1 if paladin >= 3 else 0
    return max(clerc, pal)


def clean_formula(text: str) -> str:
    """« 1d8++3 » / « 1d8+-1 » / « 1d8+0 » -> formule propre."""
    text = text.replace(" ", "").replace("+-", "-").replace("++", "+")
    text = re.sub(r"[+-]0(?!\d)", "", text)
    return text.strip("+")


# v55 (audit des capacités, lot 2) : capacités dont l'utilisation pose un état (sur vous et / ou des alliés)
_TOTEM = [{"nom": "Ours", "effet": "esprit_ours", "description": "PV temporaires (5 + niveau de druide), avantage aux "
           "tests et JS de Force dans l'aura."},
          {"nom": "Faucon", "effet": "esprit_faucon", "description": "Réaction : avantage à l'attaque d'une créature "
           "de l'aura ; avantage aux tests de Perception."},
          {"nom": "Licorne", "effet": "esprit_licorne", "description": "Avantage pour détecter les créatures ; vos sorts "
           "de soin soignent en plus les créatures de l'aura."}]
_FLESH = [{"nom": "Vol", "effet": "chair_vol", "description": "Vitesse de vol égale à votre vitesse au sol."},
          {"nom": "Nage", "effet": "chair_nage", "description": "Nage = 2 × vitesse au sol, respiration aquatique."},
          {"nom": "Vision", "effet": "chair_vision", "description": "Vous voyez les créatures invisibles à 18 m."},
          {"nom": "Interstices", "effet": "chair_interstices", "description": "Passage par des espaces de 2,5 cm."}]
NEEDS_ALL = {"cap:deviation_energie": ("bras_astraux", "visage_astral")}   # v69 : tous ces effets à la fois
_CHAIR = [{"nom": "Vision dans le noir", "effet": "chair_adaptable_vision", "description": "Vision dans le noir à 18 m."},
          {"nom": "Escalade et nage", "effet": "chair_adaptable_nage", "description": "Escalade et nage égales à votre vitesse, "
           "respiration aquatique."},
          {"nom": "Armes naturelles", "effet": "chair_adaptable", "description": "Griffes magiques : 1d8 + Sagesse."}]
_OEIL = [{"nom": "Vision dans le noir", "effet": "oeil_noir", "description": "18 m (36 m avec les règles 2024)."},
         {"nom": "Voir l'invisible", "effet": "oeil_invisible", "description": "Créatures et objets invisibles à 3 m (règles 2024 : "
          "sort Voir l'invisible)."},
         {"nom": "Lire toutes les langues", "effet": "troisieme_oeil", "description": "Vous lisez n'importe quelle langue."}]
_ETHER = {"nom": "Vision éthérée", "effet": "oeil_ethere", "description": "Vous voyez le plan éthéré à 18 m."}
STATE_TILES = {
    "cap:chair_adaptable": {"choix": "forme", "options_effet": _CHAIR, "effet": "chair_adaptable"},
    "cap:troisieme_oeil": {"choix": "forme", "options_effet": _OEIL + [_ETHER], "effet": "troisieme_oeil"},
    "cap:troisieme_oeil_2024": {"choix": "forme", "options_effet": _OEIL, "effet": "troisieme_oeil"},
    "cap:lumiere_pleine_lune": {"effet": "lumiere_pleine_lune", "bascule": True},
    "cap:ange_vengeur": {"effet": "ange_vengeur", "etat_rounds": 600},
    "cap:affinite_elementaire": {"etat_rounds": 600},    # type de l'ascendance (_state_tile)
    "cap:ailes_dragon": {"effet": "ailes_dragon", "bascule": True},
    "psi_bond": {"effet": "bond_psi"},
    "cap:benediction_escroc": {"effet": "benediction_escroc", "etat_cible": "allies", "etat_max": 1},
    "cap:benediction_vigilance": {"effet": "benediction_vigilance", "etat_cible": "soi_allies", "etat_max": 1},
    "cap:yeux_nuit": {"effet": "yeux_nuit", "etat_cible": "allies", "etat_rounds": 600},                 # v84
    "cap:lien_enhardissant": {"effet": "lien_enhardissant", "etat_cible": "soi_allies", "etat_rounds": 100},
    "cap:courroux_tempete": {"choix": "forme", "options_effet": [
        {"nom": "Foudre", "effet": "", "description": "2d8 dégâts de foudre."},
        {"nom": "Tonnerre", "effet": "", "description": "2d8 dégâts de tonnerre."}]},
    "cap:champion_antique": {"effet": "champion_antique"},
    "cap:souffle_drake": {"choix": "forme", "options_effet": [   # v91 : type choisi à chaque souffle
        {"nom": n, "effet": "", "description": "Dégâts {}.".format(t)} for n, t in (
            ("Acide", "d'acide"), ("Feu", "de feu"), ("Foudre", "de foudre"), ("Froid", "de froid"), ("Poison", "de poison"))]},
    "cap:nimbe_sacre": {"effet": "nimbe_sacre"}, "cap:ange_vengeur": {"effet": "ange_vengeur"},   # v90
    "cap:conquerant_invincible": {"effet": "conquerant_invincible"},
    "cap:contre_charme": {"effet": "contre_charme", "etat_cible": "aura", "etat_max": 20, "etat_rounds": 2},
    "cap:escroquerie_polyvalente": {"effet": "escroquerie_polyvalente"},
    "cap:totem_esprit": {"choix": "forme", "options_effet": _TOTEM, "effet": "esprit_ours"},
    "cap:foulee_selene": {"effet": "avantage_prochaine_attaque"},
    "cap:legende_vivante": {"effet": "legende_vivante"},
    "cap:manoeuvre_elegante": {"effet": "manoeuvre_elegante"},
    "cap:pas_ombre_moine": {"effet": "avantage_prochaine_attaque"},
    "cap:pas_ethere": {"effet": "pas_ethere"},
    "cap:presence_zelee": {"effet": "presence_zelee", "etat_cible": "allies", "etat_max": 10},
    "psi_rempart": {"effet": "abri_partiel", "etat_cible": "soi_allies", "etat_rounds": 10},
    "cap:rouages_efficacite": {"effet": "rouages_efficacite", "etat_cible": "soi_allies", "etat_max": 1},
    "cap:revelation_chair": {"choix": "forme", "options_effet": _FLESH, "effet": "chair_vol"},
    "cap:visee_stable": {"effet": "visee_stable", "etats_plus": ["avantage_prochaine_attaque"]},
    "cap:visee_stable_2024": {"effet": "visee_stable", "etats_plus": ["avantage_prochaine_attaque"]},
    "cap:bastion_loi": {"effet": "bastion_loi", "etat_cible": "soi_allies", "etat_max": 1},            # v86 : autant de d8 que de points
    "cap:ame_vent": {"effet": "ame_vent", "etat_cible": "allies"},
    "cap:graver_rune": {"effet": "rune_gravee", "etat_cible": "soi_allies", "etat_max": 1},             # v87
}
# v55 (audit, lot 3) : capacités qui lancent un sort sans emplacement (le sort est ensuite lancé par l'interface)
FREE_SPELL_TILES = {
    "cap:arpenteur_reves": ["Songe", "Scrutation", "Cercle de téléportation"],
    "cap:artiste_ombres": ["Ténèbres", "Vision dans le noir", "Passage sans trace", "Silence"],
    "cap:consulter_esprits": ["Augure", "Clairvoyance"],
    "cap:compagnon_draconique": ["Convocation de dragon"],
    "cap:tentacules_agrippants": ["Tentacules noirs d'Evard"],
    "cap:contact_protecteur": ["Contact avec un autre plan"],
    "cap:destrier_fidele": ["Appel de destrier"],
    "cap:magie_envoutante_barde": ["Foulée brumeuse"],
    "cap:magie_envoutante_occ": ["Foulée brumeuse"],
    "cap:manteau_majeste": ["Injonction"], "cap:manteau_injonction": ["Injonction"],
    "psi_maitre": ["Télékinésie"],
    "cap:metamorphe": ["Métamorphose"],
    "cap:projection_astrale_moine": ["Projection astrale"], "cap:appel_foudre_moine": None,
    "cap:restauration_alchimiste": ["Restauration partielle"],
    "cap:restauration_chimique": ["Restauration supérieure"], "cap:guerison_chimique": ["Guérison"],
    "cap:vagabond_brumes": ["Foulée brumeuse"],
    # listes calculées (_free_spells) : phase lunaire, sorts de cercle, sorts connus éligibles
    "cap:sort_lunaire": None, "cap:recuperation_naturelle": None, "cap:incarnation_loi": None,
    "cap:main_as": None, "cap:stockage_sort": None, "cap:rune_infinite": None, "cap:parchemin_lancer": None,
    "cap:tenebres_ombre": ["Ténèbres"], "cap:sorcellerie_psionique": None,   # v86 : payés en points de sorcellerie
}
ONE_ACTION = {"1 action", "action", "action ou rituel"}     # écritures 2014 et 2024 d'un sort qui prend une action
LUNAR_SPELLS = {"phase_pleine_lune": "Bouclier", "phase_nouvelle_lune": "Rayon empoisonné",
                "phase_croissant": "Couleurs dansantes"}
ONE_ATTACK_EFFECTS = ("avantage_prochaine_attaque", "coup_au_but")    # retiré après la prochaine attaque

_ACTIVE_RX = re.compile(r"par une action|action bonus|(votre|sa|une) reaction|depens|utilisations?\s*:|une fois par "
                        r"(repos|jour)|recuperee?s? (apres|au)|vous apprenez|vous connaissez|choisissez|incantation|"
                        r"emplacements? de sort|sorts? de|maitrise d")
SKIP_PASSIVE = re.compile(r"^(conduit divin|sorts? |incantation|magie|maitrises?|formation|style de combat)")


def is_passive(description: str) -> bool:
    return not _ACTIVE_RX.search(norm(description))


def short_text(text: str, limit: int = 140) -> str:
    """Mention courte (première phrase, début de description) affichée à côté d'un choix."""
    first = re.split(r"(?<=\.)\s", (text or "").strip(), maxsplit=1)[0]
    first = first[:1].upper() + first[1:]
    return first if len(first) <= limit else first[:limit - 1].rstrip(" ,;") + "…"


# sorts qui donnent des PV temporaires : (formule de base, PV supplémentaires par niveau d'emplacement au-delà du sort)
TEMP_HP_SPELLS = {"simulacre de vie": ("1d4+4", 5), "armure d'agathys": ("5", 5),
                  "simulacre de vie (2024)": ("2d4+4", 5), "armure d'agathys (2024)": ("5", 5)}   # v53


class ClassActionsMixin(ChannelTilesMixin):
    """Mélangé à Engine : utilise class_level, mod, prof, ch, db, resource_trackers, add_effect..."""

    # ------------------------------------------------------------------ ressources à sphères
    def class_action_trackers(self) -> list[dict]:
        out = []
        ftr = self.class_level("Guerrier")
        entry = self.ch.find_class("Guerrier")
        if ftr >= 3 and entry and sub_norm_of(entry) == norm("Maître de guerre"):
            n, sides = superiority(ftr)
            n += len(self.martial_adepts())              # v58 : don Adepte martial
            out.append(self._tracker("superiorite", n, "{} dés de supériorité (d{}) — DD des manœuvres {} — "
                                     "récupérés au repos court".format(n, sides, self.maneuver_dc()),
                                     de="d{}".format(sides)))
        elif self.martial_adepts():                      # v58 : don Adepte martial sans Maître de guerre
            out.append(self._tracker("superiorite", len(self.martial_adepts()), "Dé de supériorité (d6) du don Adepte "
                                     "martial — DD des manœuvres {} — récupéré au repos court ou long".format(
                                         self.maneuver_dc()), de="d6"))
        if self.superior_technique():                     # style de combat (Tasha) : 1 dé de supériorité d6
            out.append(self._tracker("superiorite_tech", 1, "Technique supérieure : 1 dé de supériorité (d6) pour la "
                                     "manœuvre « {} » — DD {} — récupéré au repos court ou long".format(
                                         self.ch.technique_manoeuvre or "à choisir", self.maneuver_dc()), de="d6"))
        if ftr >= 1:
            out.append(self._tracker("second_souffle", 1, "Action bonus : 1d10 + {} PV — repos court".format(ftr)))
        if ftr >= 2:
            out.append(self._tracker("sursaut", 2 if ftr >= 17 else 1, "Une action supplémentaire — repos court"))
        cd = channel_divinity(self.class_level("Clerc"), self.class_level("Paladin"))
        if cd:
            out.append(self._tracker("conduit", cd, "Utilisations de Conduit divin — repos court"))
        bard = self.class_level("Barde")
        if bard:
            n = max(1, self.mod("Charisme"))
            out.append(self._tracker("inspiration", n, "Dé d'inspiration d{} — récupération au {}".format(
                bardic_die(bard), "repos court" if bard >= 5 else "repos long"),
                recover="repos court" if bard >= 5 else "repos long", de="d{}".format(bardic_die(bard))))
        rogue = self.ch.find_class("Roublard")
        if rogue and rogue["niveau"] >= 3 and sub_norm_of(rogue).startswith("lame psychique"):
            sides = psionic_die(rogue["niveau"])
            out.append(self._tracker("psionique", 2 * self.prof, "{} dés d'énergie psionique (d{}) = 2 × bonus de "
                                     "maîtrise — tous récupérés au repos long".format(2 * self.prof, sides),
                                     de="d{}".format(sides)))
            for key, lvl in (("murmures_gratuit", 3), ("voile_gratuit", 13), ("rupture_gratuit", 17)):
                if rogue["niveau"] >= lvl and not (key == "rupture_gratuit" and self.sheet_edition == 2024):
                    out.append(dict(self._tracker(key, 1, "Première utilisation gratuite par repos long"),
                                    where="interne"))
            if self.sheet_edition != 2024:               # 2024 : le dé revient tout seul au repos court
                out.append(dict(self._tracker("psi_recup", 1, "Action bonus : récupérer 1 dé (1 / repos court)"),
                                where="interne"))
        wiz = self.ch.find_class("Magicien")
        if wiz and wiz["niveau"] >= 2 and "chantelame" in sub_norm_of(wiz):
            out.append(self._tracker("chant_lame", self.prof, "Activations : bonus de maîtrise ({}) — CA + mod. d'INT, "
                                     "+3 m de vitesse, avantage en Acrobaties — repos long".format(self.prof)))
        out += self.subclass_trackers()                  # runes, Puissance des géants, dés psi, Tir arcanique
        out += self.invocation_trackers()                # manifestations occultes (v37)
        out += self.feat_trackers()                      # v52 : dons (points de chance, Faveurs épiques…)
        out += self.class_flag_trackers()                # v52 : Rage persistante, Restauration d'ensorceleur
        out += self.tasha_trackers()                     # v52 : Conscience primordiale (Tasha)
        out += self.fey_trackers()                       # v80 : Renforts féeriques
        out += self.build_trackers()                     # v53 : Arcanum mystique, Sorts de prédilection
        out += self.racial_spell_trackers()              # v53 : sorts raciaux 1 fois / repos
        out += self.gm_spell_trackers()                  # v55 : sorts du MJ 1 fois / repos
        out += self.class_tile_trackers()                # v39 : aptitudes limitées des classes et sous-classes
        if self.class_level("Paladin"):
            pool = 5 * self.class_level("Paladin")
            out.append(self._tracker("imposition", pool, "Réserve de {} PV (5 × niveau de paladin) — soigne au "
                                     "toucher ; 5 points guérissent une maladie ou un poison — repos long".format(pool)))
            out.append(self._tracker("sens_divin", max(1, 1 + self.mod("Charisme")), "Détection du bien et du mal "
                                     "(céleste, fiélon, mort-vivant à 18 m) — repos long"))
        return out

    @staticmethod
    def _tracker(key: str, total: int, info: str, recover: str = "", de: str = "") -> dict:
        label, kind, rec = CLASS_RESOURCES[key]
        return {"key": key, "label": label, "total": total, "kind": kind, "recover": recover or rec,
                "info": info, "where": "combat", "de": de}

    def superior_technique(self) -> bool:
        """Style de combat « Technique supérieure » choisi (Guerrier, Tasha)."""
        return self.style_active(SUPERIOR_TECHNIQUE)

    def superior_technique_action(self) -> Optional[dict]:
        """Action « Manœuvre (Technique supérieure) » : la manœuvre apprise, 1 dé de supériorité d6."""
        name = self.ch.technique_manoeuvre
        if not self.superior_technique() or name not in self.db.maneuvers:
            return None
        return {"id": "manoeuvre_style", "nom": "Manœuvre : " + name, "icone": "🎯", "classe": "Guerrier",
                "niveau": 1, "type": "Réaction" if norm(name) in ("riposte", "parade") else "Spécial",
                "cout": {"ressource": "superiorite_tech", "n": 1}, "jet": "degats", "degats": "1d6",
                "manoeuvre": name, "source_style": SUPERIOR_TECHNIQUE,
                "description": "Technique supérieure — {} (DD {} si la manœuvre impose un jet de sauvegarde). "
                               "Dépense le dé de supériorité (d6), lancé et ajouté selon la manœuvre.".format(
                                   self.db.maneuvers[name], self.maneuver_dc())}

    def maneuver_dc(self) -> int:
        return 8 + self.prof + max(self.mod("Force"), self.mod("Dextérité"))

    # ------------------------------------------------------------------ catalogue filtré
    def class_actions(self) -> list[dict]:
        """Actions disponibles pour ce personnage (classe, niveau, sous-classe), avec leur état d'utilisation.
        Pendant un lot (Engine.batch) la liste n'est calculée qu'une fois (appelée pour chaque aptitude de
        l'onglet Classes) ; chaque appel reçoit sa copie des actions, qu'il peut modifier sans gêner les autres."""
        cache = getattr(self, "_memo", None)
        if cache is None:
            return self._class_actions()
        hit = cache.get(("_class_actions", ()))
        if hit is None:
            hit = cache[("_class_actions", ())] = self._class_actions()
        return [dict(a) for a in hit]

    def _class_actions(self) -> list[dict]:
        out = []
        maneuvers = self.maneuver_actions()              # v39 : une tuile par manœuvre apprise
        for a in getattr(self.db, "class_actions", []):
            if self.class_level(a["classe"]) < int(a.get("niveau", 1)):
                continue
            if a.get("sous_classe"):
                entry = self.ch.find_class(a["classe"])
                if not entry or norm(a["sous_classe"]) not in (sub_norm_of(entry), norm(entry.get("sous_classe", ""))):
                    continue
            if a["id"] == "manoeuvre" and maneuvers:
                for m in maneuvers:
                    out.append(dict(m, **self.class_action_state(m)))
                continue
            if a.get("choix") == "conduit":               # v71 : une tuile par option de Conduit divin
                own = self.channel_actions(a)
                if own:
                    out += [dict(x, **self.class_action_state(x)) for x in own]
                    continue
            if a["id"] == "recup_psi" and self.sheet_edition == 2024:   # 2024 : le dé revient tout seul au repos court
                continue
            if a["id"] == "ruse":                         # Action astucieuse : Foncer / Se désengager / Se cacher
                for r in self.cunning_actions_tiles(a):
                    out.append(dict(r, **self.class_action_state(r)))
                continue
            if a["id"] == "sournoise":                    # attaque d'arme de finesse / à distance, 1 fois par tour
                a = dict(a, type="Action", attaque_arme=True, par_tour=True, icone=a.get("icone", "🗡"),
                         description="Une fois par tour : attaque avec une arme de finesse ou à distance (avantage, "
                                     "ou un allié à 1,50 m de la cible) ; si elle touche, dégâts de l'arme + {} "
                                     "d'Attaque sournoise.".format(self.sneak_attack_dice()))
            out.append(dict(a, **self.class_action_state(a)))
        if maneuvers and not self.battle_master_level():  # v58 : don Adepte martial sans Maître de guerre
            out += [dict(m, **self.class_action_state(m)) for m in maneuvers]
        for a in self.subclass_actions():                # Chevalier runique, Soldat psi, Archer arcanique
            out.append(dict(a, **self.class_action_state(a)))
        tech = self.superior_technique_action()
        if tech is not None:                             # style Technique supérieure : manœuvre apprise
            out.append(dict(tech, **self.class_action_state(tech)))
        for a in self.race_actions():                    # capacités actives de la race (Fureur des petits…)
            out.append(dict(a, **self.class_action_state(a)))
        for a in self.invocation_actions():              # manifestations occultes (Tombe de Levistus…)
            out.append(dict(a, **self.class_action_state(a)))
        for a in self.class_tile_actions():              # v39 : aptitudes actives des classes et sous-classes
            out.append(dict(a, **self.class_action_state(a)))
        for a in self.feat_actions():                    # v52 : tuiles des dons
            out.append(dict(a, **self.class_action_state(a)))
        if getattr(self, "sheet_edition", 2014) == 2024:
            out = [dict(a, **self.class_action_state(a)) for a in self._actions_2024(out)]
        return [dict(t, **self.class_action_state(t)) if t is not a else a
                for a in out for t in [self._state_tile(a)]]

    # ------------------------------------------------------------------ v55 : capacités qui posent un état
    def _free_spells(self, aid: str) -> list[str]:
        """Sorts que la capacité lance (lot 3) : liste fixe, ou calculée d'après la fiche."""
        fixed = FREE_SPELL_TILES.get(aid)
        if fixed is not None:
            return [self.db.find_spell(n)["nom"] for n in fixed if self.db.find_spell(n)]
        if aid == "cap:sort_lunaire":                    # sort de niveau 1 de la phase (toutes sans phase)
            phase = [v for k, v in LUNAR_SPELLS.items() if k in self.ch.effets_actifs]
            return phase or list(LUNAR_SPELLS.values())
        if aid == "cap:recuperation_naturelle":          # sorts de cercle de niveau 1+
            entry = self.ch.find_class("Druide")
            names = self.domain_spells(entry) if entry else []
            return [n for n in names if int((self.db.find_spell(n) or {}).get("niveau") or 0) >= 1]
        if aid == "cap:stockage_sort":                   # tout sort de la liste d'artificier, préparé ou non
            kept = str((self.ch.etat_classe or {}).get("sort_stocke") or "")
            if kept and self.resource_used(aid):         # le sort déjà utilisé reste dans l'objet jusqu'au repos long
                return [kept]
            mine = {(self.db.find_spell(n) or {}).get("nom") for n in self.known_spell_names()}
            return sorted((sp["nom"] for sp in self.db.spells.values() if int(sp.get("niveau") or 0) in (1, 2)
                           and norm(sp.get("temps", "")) in ONE_ACTION
                           and (sp["nom"] in mine or "Artificier" in (sp.get("classes") or []) and self.allowed(sp))), key=norm)
        bounds = {"cap:incarnation_loi": (1, 9, "Enchantement"), "cap:main_as": (1, 3, ""),
                  "cap:rune_infinite": (1, 6, "")}[aid]
        out = []
        for n in self.known_spell_names():
            sp = self.db.find_spell(n) or {}
            if bounds[0] <= int(sp.get("niveau") or 0) <= bounds[1] and norm(sp.get("temps", "")) in ONE_ACTION \
                    and (not bounds[2] or sp.get("ecole") == bounds[2]):
                out.append(sp["nom"])
        return out

    def _state_tile(self, a: dict) -> dict:
        """Audit des capacités (lot 2) : l'état de la capacité (STATE_TILES), ses cibles (`etat_cible` : allies =
        d'autres créatures seulement, soi_allies = vous ou d'autres, aura = vous et vos alliés ; `etat_max`) et
        sa durée en rounds (`etat_rounds`). Renvoie `a` tel quel si la capacité n'est pas concernée."""
        if a.get("id", "") in FREE_SPELL_TILES:
            spells = self._free_spells(a["id"])
            return dict(a, sorts_libres=spells, sort_emplacement=a["id"] == "cap:incarnation_loi")
        spec = STATE_TILES.get(a.get("id", ""))
        if spec is None:
            return a
        spec = dict(spec)
        if a["id"] == "cap:benediction_escroc" and self.sheet_edition == 2024:
            spec["etat_cible"] = "soi_allies"            # 2024 : vous ou une créature consentante
        if a["id"] == "psi_rempart":
            spec["etat_max"] = max(1, self.mod("Intelligence"))
        if a["id"] == "cap:yeux_nuit":
            spec["etat_max"] = max(1, self.mod("Sagesse"))
        if a["id"] == "cap:lien_enhardissant":
            spec["etat_max"] = self.prof
        if a["id"] == "cap:ange_vengeur" and self.sheet_edition == 2024:
            spec["etat_rounds"] = 100
        if a["id"] == "cap:ame_vent":
            spec["etat_max"] = 3 + self.mod("Charisme")
        if a["id"] == "cap:affinite_elementaire":
            from .engine_extras import DRACONIC
            kind = norm((DRACONIC.get(self.ch.ascendance_ensorceleur) or ("",))[0])
            if not kind:
                return a
            spec["effet"] = "resist_" + kind
        return dict(a, **spec)

    # ------------------------------------------------------------------ v52 : mécanismes 2024
    def _actions_2024(self, actions: list[dict]) -> list[dict]:
        """
        Fiche 2024 : version 2024 des actions de classe les plus jouées (Châtiment, Second souffle, Fougue, Rage,
        Points de concentration, Frappe malicieuse) ; les autres gardent leur mécanisme, avec leur nom actuel.
        """
        fighter, monk, rogue = self.class_level("Guerrier"), self.class_level("Moine"), self.class_level("Roublard")
        out = []
        for a in actions:
            aid = a.get("id", "")
            a = {k: v for k, v in a.items() if k not in ("disponible", "raison", "cout_txt", "formule")}
            if aid == "rupture":                          # v58 : tuile « Déchirer l'esprit » (2024)
                continue
            if aid == "sens_divin":                       # 2024 : option de Conduit divin
                continue
            if aid == "chatiment":
                a.update(nom="Châtiment divin (sort)", type="Action bonus", par_tour=True,
                         description="Sort Châtiment divin, toujours préparé : juste après avoir touché avec une arme "
                                     "de corps à corps ou une attaque à mains nues, par une action bonus, 2d8 dégâts "
                                     "radiants (+1d8 par niveau d'emplacement au-delà du 1er ; +1d8 contre les "
                                     "fiélons et les morts-vivants). Une fois par tour.")
                out.append(a)
                out.append(dict(a, id="chatiment_gratuit", nom="Châtiment divin (gratuit)",
                                cout={"ressource": "chatiment_gratuit", "n": 1}, degats="2d8", type_degats="radiants",
                                description="Châtiment de paladin : une fois par repos long, lancez Châtiment divin "
                                            "(niveau 1, 2d8 radiants) sans dépenser d'emplacement."))
                continue
            if aid == "second_souffle":
                extra = " Déplacement tactique : vous pouvez aussi vous déplacer de la moitié de votre vitesse sans " \
                        "provoquer d'attaque d'opportunité." if fighter >= 5 else ""
                a["description"] = ("Par une action bonus, vous regagnez 1d10 + votre niveau de guerrier points de vie. "
                                    "Utilisations : table du Guerrier ; 1 récupérée au repos court, toutes au repos "
                                    "long." + extra)
            elif aid == "imposition":                    # 2024 : par une action bonus
                a.update(type="Action bonus", description=(
                    "Par une action bonus, puisez dans votre réserve de guérison (5 × niveau de paladin) pour rendre autant "
                    "de PV que vous le souhaitez à une créature touchée, ou dépensez 5 points pour lui retirer l'état "
                    "empoisonné."))
            elif aid == "sursaut":
                a["description"] = "Une action supplémentaire pendant votre tour, sauf l'action Magie (2024)."
            elif aid == "rage":
                a["description"] = (a.get("description", "") + " 2024 : la rage dure jusqu'à la fin de votre prochain "
                                    "tour ; elle se prolonge si vous attaquez, forcez un jet de sauvegarde ou dépensez "
                                    "une action bonus (10 minutes au plus).")
            elif aid == "frappe_martiale":
                a["description"] = ("Par une action bonus, une frappe à mains nues (dé d'arts martiaux, Dextérité "
                                    "possible) — 2024 : sans condition d'action Attaquer.")
            elif aid == "deluge_coups":
                n = 3 if monk >= 10 else 2
                a.update(nom="Déluge de coups", description="1 point de concentration : {} frappes à mains nues par "
                                                            "une action bonus.".format(n))
            elif aid == "defense_patiente":
                out.append(dict(a, id="defense_patiente_libre", nom="Défense patiente (gratuite)", cout=None, effet="desengagement",
                                description="Action Se désengager par une action bonus, sans dépenser de point."))
                a.update(description="1 point de concentration : actions Se désengager et Esquiver par une action "
                                     "bonus.")
            elif aid == "pas_du_vent":
                out.append(dict(a, id="pas_du_vent_libre", nom="Pas du vent (gratuit)", cout=None, effet="foncer",
                                description="Action Foncer par une action bonus, sans dépenser de point."))
                a.update(description="1 point de concentration : actions Se désengager et Foncer par une action bonus ; "
                                     "votre distance de saut est doublée pendant ce tour.")
            elif aid == "cap:parade_projectiles":         # 2024 : Déviation d'assaut (toute attaque, pas seulement à distance)
                a.update(nom="Déviation d'assaut", description="Réaction quand une attaque vous touche (dégâts "
                         "contondants, perforants ou tranchants) : réduisez les dégâts de 1d10 + mod. de Dextérité + "
                         "niveau de moine. S'ils tombent à 0, dépensez 1 point de concentration pour renvoyer l'attaque "
                         "(2 dés d'arts martiaux + Dextérité, JS de Dextérité).")
            elif aid == "renvoi":                         # v54 : Renvoi 2024 ; Brûlure des morts-vivants (niveau 5)
                a["nom"] = "Conduit divin : Renvoi des morts-vivants"
                a["description"] = ("Chaque mort-vivant à 9 m fait un JS de Sagesse (DD de sorts) ou est effrayé et "
                                    "neutralisé 1 minute (ou jusqu'à des dégâts).")
                if self.class_level("Clerc") >= 5:
                    n = max(1, self.mod("Sagesse"))
                    a.update(jet="degats", degats="{}d8".format(n), type_degats="radiants",
                             description=a["description"] + " Brûlure des morts-vivants : chaque mort-vivant qui "
                             "rate le JS subit {}d8 dégâts radiants.".format(n))
            elif aid == "coup_etourdissant":
                a["description"] = ("1 point de concentration, une fois par tour, quand vous touchez : JS de "
                                    "Constitution, sinon la cible est étourdie jusqu'au début de votre prochain tour ; "
                                    "réussite : sa vitesse est réduite de moitié et la prochaine attaque contre elle a "
                                    "l'avantage.")
            out.append(a)
        cleric = self.class_level("Clerc")
        if cleric >= 2:                                  # v54 : Étincelle divine (Conduit divin 2024)
            n = 1 if cleric < 7 else 2 if cleric < 13 else 3 if cleric < 18 else 4
            formula = clean_formula("{}d8+{}".format(n, self.mod("Sagesse")))
            base = {"icone": "✨", "classe": "Clerc", "sous_classe": "", "niveau": 2, "type": "Action",
                    "cout": {"ressource": "conduit", "n": 1}, "jet": "degats", "degats": formula, "effet": ""}
            out.append(dict(base, id="etincelle_divine", nom="Étincelle divine (dégâts)", type_degats="radiants ou "
                            "nécrotiques", description="Conduit divin : une créature à 9 m fait un JS de Constitution "
                            "(DD de sorts) : {} dégâts nécrotiques ou radiants (au choix), moitié en cas de "
                            "réussite.".format(formula)))
            out.append(dict(base, id="etincelle_divine_soin", nom="Étincelle divine (soins)", type_degats="",
                            soin=True, description="Conduit divin : une créature à 9 m (vous compris) regagne {} "
                            "points de vie.".format(formula)))
        if rogue >= 5:
            out += self.cunning_strike_actions(rogue)
        sorc = self.class_level("Ensorceleur")
        if sorc >= 1:                                    # Sorcellerie innée (+ Sorcellerie incarnée au niveau 7)
            base = {"icone": "🔮", "classe": "Ensorceleur", "sous_classe": "", "niveau": 1, "type": "Action bonus",
                    "jet": "aucun", "degats": "", "type_degats": "", "effet": "sorcellerie_innee", "bascule": True}
            desc = ("1 minute : DD de vos sorts d'ensorceleur +1 et avantage aux jets d'attaque de vos sorts "
                    "d'ensorceleur (calculés sur la fiche).")
            out.append(dict(base, id="sorcellerie_innee", nom="Sorcellerie innée",
                            cout={"ressource": "sorcellerie_innee", "n": 1}, description=desc + " 2 par repos long."))
            if sorc >= 7:
                out.append(dict(base, id="sorcellerie_incarnee", nom="Sorcellerie innée (2 points de sorcellerie)",
                                cout={"ressource": "sorcellerie", "n": 2}, niveau=7,
                                description=desc + " Sorcellerie incarnée : activée avec 2 points de sorcellerie ; "
                                            "jusqu'à deux options de Métamagie par sort tant qu'elle dure."))
        return out

    def cunning_strike_actions(self, rogue: int) -> list[dict]:
        """Roublard 2024 : Frappe malicieuse (niveau 5) et Coups vicieux (niveau 14), payés en dés d'Attaque sournoise."""
        dc = 8 + self.prof + self.mod("Dextérité")
        options = [("Poison", 1, "JS de Constitution, sinon empoisonnée pendant 1 minute (nouveau JS à chaque tour)."),
                   ("Croc-en-jambe", 1, "Créature de taille Grande ou moins : JS de Dextérité, sinon à terre."),
                   ("Repli", 1, "Juste après l'attaque, vous vous déplacez de la moitié de votre vitesse sans provoquer "
                                "d'attaque d'opportunité.")]
        if rogue >= 14:
            options += [("Hébétement", 2, "JS de Constitution, sinon au prochain tour une seule action, une action "
                                          "bonus ou un déplacement."),
                        ("Assommer", 6, "JS de Constitution, sinon inconsciente 1 minute (ou jusqu'à des dégâts)."),
                        ("Aveugler", 3, "JS de Dextérité, sinon aveuglée jusqu'à la fin de votre prochain tour.")]
        both = " Au niveau 11, deux effets par Attaque sournoise." if rogue >= 11 else ""
        return [{"id": "frappe_malicieuse_" + norm(n).replace(" ", "_").replace("-", "_"),
                 "nom": "Frappe malicieuse : {}".format(n), "icone": "🗡", "classe": "Roublard", "sous_classe": "",
                 "niveau": 5, "type": "Spécial", "cout": None, "jet": "aucun", "degats": "", "type_degats": "",
                 "description": "En infligeant l'Attaque sournoise, retirez {}d6 de ses dégâts : {} DD {}.{}".format(
                     d, effect, dc, both), "effet": "", "des_sournoise": d} for n, d, effect in options]

    def _tracker_by_key(self) -> dict:
        return {t["key"]: t for t in self.resource_trackers()}

    def variable_cost(self, tile_id: str) -> Optional[dict]:
        """v53 : {nom, min, max, unite} d'une tuile de classe à coût variable (max borné par la ressource)."""
        a = next((x for x in self.class_actions() if "classe:" + x["id"] == tile_id), None)
        if not a or not a.get("variable"):
            return None
        v = a["variable"]
        key = (a.get("cout") or {}).get("ressource")
        tr = self._tracker_by_key().get(key) if key else None
        left = (tr["total"] or 0) - self.resource_used(key) if tr else v["max"]
        unit = {"ki": "points de concentration" if self.sheet_edition == 2024 else "points de ki",
                "sorcellerie": "points de sorcellerie"}.get(key, "points")
        return {"nom": a["nom"], "min": v.get("min", 1), "max": max(v.get("min", 1), min(v["max"], left)),
                "unite": unit}

    def _variable_apply(self, a: dict) -> dict:
        """Tuile à coût variable : coût et dés multipliés par le nombre choisi (variable_n)."""
        v = a.get("variable")
        if not v or "nom_variable" in a:                 # v85 : déjà appliqué (les dés étaient comptés deux fois)
            return a
        n = getattr(self, "variable_n", None)
        n = max(v.get("min", 1), min(v["max"], n if n is not None else v.get("min", 1)))
        a = dict(a)
        if a.get("cout", {}).get("ressource"):
            a["cout"] = dict(a["cout"], n=max(n, 0) or 0)
        if v.get("par"):
            m = re.match(r"(\d+)d(\d+)(.*)", v["par"])
            k = n - int(v.get("offset", 0))              # points au-delà du coût de base
            extra = "{}d{}{}".format(int(m.group(1)) * k, m.group(2), m.group(3)) if m and k > 0 else ""
            base = a.get("degats", "")
            a["degats"] = "+".join(x for x in (base, extra) if x)
        a["nom_variable"] = "{} ({} {})".format(a["nom"], n, "pt" + "s" * (n > 1))
        return a

    def class_action_state(self, a: dict, slot_level: int = 0) -> dict:
        """{disponible, raison, cout_txt, formule} : verrouillage si la ressource nécessaire est épuisée."""
        a = self._variable_apply(a)
        cost = a.get("cout") or {}
        ok, why, cost_txt = True, "", ""
        if a.get("trousse") and not self.healer_kit_left():   # v58 : don Soigneur
            return {"disponible": False, "raison": "Aucune trousse de soins dans le sac.",
                    "cout_txt": "1 utilisation de la trousse", "formule": ""}
        if a.get("des_de_vie") and not self._hit_die_left():
            return {"disponible": False, "raison": "Plus de dé de vie — récupérés au repos long.", "cout_txt": "1 dé de vie",
                    "formule": ""}
        free_key = cost.get("gratuit")
        free_left = bool(free_key) and self._free_left(free_key)
        if free_left:
            cost_txt = "gratuit (1re utilisation)"
        elif cost.get("ressource") == "psionique":
            n = int(cost.get("n", 1))
            tr = self._tracker_by_key().get("psionique")
            cost_txt = "{} dé{} psionique{}".format(n, "s" * (n > 1), "s" * (n > 1))
            if tr is None or tr["total"] - self.resource_used("psionique") < n:
                ok, why = False, "Dés psioniques épuisés — récupération au repos long."
        elif cost.get("ressource"):
            key, n = cost["ressource"], int(cost.get("n", 1))
            tr = self._tracker_by_key().get(key)
            label = CLASS_RESOURCES.get(key, (key,))[0] if key in CLASS_RESOURCES else \
                tr["label"] if tr else {"rage": "rage", "ki": "ki"}.get(key, key)
            unit = {"ki": ("point de concentration", "points de concentration") if self.sheet_edition == 2024 else
                    ("point de ki", "points de ki"), "rage": ("rage", "rages"),
                    "superiorite": ("dé de supériorité", "dés de supériorité"),
                    "superiorite_tech": ("dé de supériorité", "dés de supériorité"),
                    "psi_guerrier": ("dé psionique", "dés psioniques"),
                    "sorcellerie": ("point de sorcellerie", "points de sorcellerie"),
                    "inspiration": ("dé d'inspiration", "dés d'inspiration"),
                    "forme": ("Forme sauvage", "Formes sauvages")}.get(key, ("utilisation", "utilisations"))
            cost_txt = "1+ PV de la réserve" if key == "imposition" else "{} {}".format(n, unit[n > 1])
            if tr is None:
                ok, why = False, "Ressource non disponible à ce niveau."
            elif tr["total"] is not None and tr["total"] - self.resource_used(key) < n:
                ok, why = False, "{} épuisé(e)s — récupération au {}.".format(label, tr["recover"])
        elif cost.get("emplacement"):
            least = int(cost.get("min") or 0)            # v83 : « emplacement de niveau 5 ou plus »
            cost_txt = "1 emplacement de sort" + (" de niveau {}+".format(least) if least else "")
            if not any(x >= least for x in self.smite_levels()):
                ok, why = False, "Aucun emplacement de sort{} disponible.".format(" de niveau {} ou plus".format(least) if least else "")
        elif cost.get("pacte"):                          # Attaque occulte : emplacement de Pacte uniquement
            count, plvl = self.pact()
            cost_txt = "1 emplacement de Pacte (niveau {})".format(plvl) if count else "emplacement de Pacte"
            if not count or self.ch.pacte_utilises >= count:
                ok, why = False, "Plus d'emplacement de Pacte — récupération au repos court."
        if ok and self.harness_kind(a["id"]):            # pouvoir divin (Tasha) : limité par repos long, en plus du Conduit
            left = self.harness_left(a["id"])
            cost_txt = "1 Conduit divin (au plus {} par repos long)".format(self.harness_max(a["id"]))
            if not left:
                ok, why = False, "Déjà utilisé autant que possible — récupération au repos long."
            elif not self.harness_slot():
                ok, why = False, "Aucun emplacement dépensé de niveau {} ou moins à récupérer.".format(-(-self.prof // 2))
        backup = False
        if not ok and a.get("ou_cout") and str(cost.get("ressource") or "").startswith("cap:"):   # v53 : « ou en dépensant X »
            alt = self.class_action_state(dict(a, cout=a["ou_cout"], ou_cout=None, requiert_effet="", depense=None,
                                               par_tour=False, bascule=False), slot_level)
            if alt["disponible"]:
                ok, why, cost_txt, backup = True, "", alt["cout_txt"] + " (utilisations épuisées)", True
        if ok and a.get("requiert_effet") and a["requiert_effet"] not in self.active_effect_keys():
            ok, why = False, "Uniquement {}.".format("en rage" if a["requiert_effet"] == "rage" else
                                                     "pendant la Métamorphose" if a["requiert_effet"] ==
                                                     "longues_dents" else "sous l'effet requis")
        if ok and a["id"] in ((self.etat.get("chute") or {}).get("rate") or ()) and self.at_zero():
            ok, why = False, "JS déjà raté pour cette chute."
        if ok and a["id"] in ("cap:force_avant_mort", "cap:inexorable_martyr") and not self.at_zero():
            ok, why = False, "Quand des dégâts vous font tomber à 0 PV."
        if ok and a["id"] == "psi_esprit" and not {"charme", "effraye"} & set(self.active_effect_keys()):
            ok, why = False, "Seulement si vous êtes charmé ou effrayé."
        need = NEEDS_ALL.get(a["id"], ())
        if ok and not set(need) <= set(self.ch.effets_actifs):   # v69 : Corps de l'astre intérieur
            ok, why = False, "Il faut les bras et le visage astraux."
        if ok and a["id"] == "cap:implacable":           # Maître de guerre 2024 : le dé d'une manœuvre de ce tour revient
            sup = self._tracker_by_key().get("superiorite")
            if "sup_depense" not in (self.ch.tour_utilises or []) and not (
                    sup and self.resource_used("superiorite") >= sup["total"]):
                ok, why = False, "Après une manœuvre de ce tour, ou s'il ne vous reste aucun dé de supériorité."
        if ok and a["id"] == "cap:calice_soin" and not self.etat.get("calice"):
            ok, why = False, "Après un sort de soins lancé avec un emplacement."
        if ok and a.get("par_tour") and self.per_turn_used(a.get("tour_cle") or a["id"]):
            ok, why = False, "Déjà utilisée ce tour (une fois par tour)."
        if ok and a.get("attaque_arme") and not a.get("naturelle") and self.action_weapon_slot(a) is None:
            ok, why = False, ("Arme de finesse ou à distance requise (cases Main principale / Distance)."
                              if a["id"] == "sournoise" else "Arme de lancer requise en main principale.")
        extra = a.get("depense") or {}                   # v53 : dépense annexe (Supernova : 5 points en plus)
        if ok and extra.get("ressource"):
            tr = self._tracker_by_key().get(extra["ressource"])
            if tr is None or (tr["total"] or 0) - self.resource_used(extra["ressource"]) < int(extra.get("n", 1)):
                ok, why = False, "Il faut aussi {} {} disponible(s).".format(extra.get("n", 1), tr["label"] if tr
                                                                           else extra["ressource"])
            else:
                cost_txt = (cost_txt + " + " if cost_txt else "") + "{} {}".format(
                    extra.get("n", 1), tr["label"].lower())
        if ok and a.get("rend_emplacement"):
            lvl = int(a["rend_emplacement"]) - 1
            if lvl >= len(self.spell_slots()) or self.ch.emplacements_utilises[lvl] <= 0:
                ok, why = False, "Aucun emplacement de niveau {} dépensé.".format(lvl + 1)
        if ok and a.get("rend") and self.resource_used(a["rend"]) <= 0:
            ok, why = False, ("Réserve de dés psioniques déjà pleine." if "psi" in a["rend"] else
                              "Rien à récupérer : réserve déjà pleine.")
        active = bool(a.get("bascule") and any(k in self.ch.effets_actifs for k in self._action_effect_keys(a)))
        if active:                                       # capacité en cours : y mettre fin est gratuit
            ok, why, cost_txt = True, "", "—"
        if ok and not active and a.get("effet") == "rage" and self.ch.forme_type == "metamorphose":
            ok, why = False, "Impossible sous Métamorphose."
        if ok and not active and a.get("effet") == "rage" and self.sheet_edition == 2024 and self.rage_heavy_armor():
            ok, why = False, "Impossible en armure lourde (règles 2024)."   # v55 : demande utilisateur
        if ok and not active and a["id"] == "chant_lame":
            armor = self.db.armors.get(self.ch.armure.get("nom", ""), {})
            if armor.get("categorie") in ("intermédiaire", "lourde") or self.ch.armure.get("bouclier"):
                ok, why = False, "Impossible avec une armure intermédiaire ou lourde, ou un bouclier."
        if ok and not active and self.action_needs_reaction(a) and self.ch.reaction_utilisee:
            ok, why = False, "Réaction déjà utilisée ce round (nouveau round : encart Réactions)."
        return {"disponible": ok, "raison": why, "cout_txt": cost_txt, "actif": active, "secours": backup,
                "formule": self.class_action_formula(a, slot_level)}

    # ------------------------------------------------------------------ réactions liées aux capacités
    @staticmethod
    def action_needs_reaction(a: dict, choice: str = "") -> bool:
        """Capacités qui consomment la réaction du round : type « Réaction », manœuvres Riposte / Parade."""
        if a.get("type") == "Réaction":
            return True
        if a.get("id") == "manoeuvre_style":
            return norm(a.get("manoeuvre", "")) in ("riposte", "parade")
        return a.get("id") == "manoeuvre" and norm(choice) in ("riposte", "parade")

    def reaction_key_for(self, name: str) -> str:
        """Clé de l'encart Réactions correspondant à une capacité (pour la cocher automatiquement)."""
        n = norm(name)
        r = next((r for r in self.reactions() if norm(r["nom"]) == n or n in norm(r["nom"])), None)
        return r["cle"] if r else "apt:" + name

    # ------------------------------------------------------------------ Conduit divin selon serment / domaine
    def channel_options(self, class_name: str) -> list[dict]:
        """Options de Conduit divin de la sous-classe choisie : [{nom, description, court}] (niveau atteint)."""
        entry = self.ch.find_class(class_name)
        sub = self.db.subclass(class_name, entry.get("sous_classe", "")) if entry else None
        if not sub:
            return []
        if str(sub.get("edition", "")) == "2024":       # v52 : aptitudes qui dépensent le Conduit divin
            return self.channel_options_2024(class_name, entry, sub)
        out = []
        for f in sub.get("capacites", []):
            if f["niveau"] > entry["niveau"] or not norm(f["nom"]).startswith("conduit divin"):
                continue
            if not self.feature_allowed(f["nom"]):         # v52 : option de Tasha selon la règle de la table
                continue
            names = [x.strip() for x in f["nom"].split(":", 1)[-1].split("&") if x.strip()]
            desc = f["description"]
            if norm(f["nom"]) == "conduit divin":        # v54 : options listées dans le texte (Parjure, Couronne)
                from .save_effects import CHANNEL_SPLIT
                split = next((v for k, v in CHANNEL_SPLIT.items() if k in norm(sub.get("nom", ""))), None)
                if split:
                    names = list(split)
                    desc = re.sub(r"({})\.".format("|".join(re.escape(n) for n in split)), r"\1 :", desc)
            for i, name in enumerate(names):
                start = desc.find(name + " :")
                if start < 0 or len(names) == 1:
                    part = desc
                else:
                    nxt = [desc.find(n2 + " :") for n2 in names[i + 1:] if desc.find(n2 + " :") > start]
                    part = desc[start + len(name) + 2: min(nxt) if nxt else len(desc)].strip()
                out.append({"nom": name, "description": part, "court": short_text(part)})
        return out

    # ------------------------------------------------------------------ passifs de classe
    def class_passives(self) -> list[dict]:
        """Capacités passives débloquées (Rage implacable, Évasion, Aura de protection…) : [{nom, description, source}]."""
        curated = {norm(n) for names in getattr(self.db, "class_passives", {}).values() for n in names}
        action_names = {norm(a["nom"]) for a in self.class_actions()}
        best: dict[str, dict] = {}
        for e in self.ch.classes:
            for f in self.features(e):
                if not f["debloque"]:
                    continue
                n = norm(f["nom"])
                base = re.sub(r"\s*\(.*\)$", "", n)
                if base in action_names or n in action_names:
                    continue
                if base in curated or n in curated or (f["sous_classe"] and is_passive(f["description"]) and
                                                       not SKIP_PASSIVE.match(n)):
                    key = base
                    if key not in best or f["niveau"] >= best[key]["niveau"]:
                        best[key] = {"nom": f["nom"], "description": f["description"], "niveau": f["niveau"],
                                     "source": "{} niv. {}".format(f["source"], f["niveau"])}
        # styles de combat passifs choisis (Défense, Duel, Archerie…) : capacités permanentes ; seuls Protection et
        # Interception, qui consomment la réaction, restent dans l'encart Réactions
        from .engine_extras import REACTION_STYLES
        reaction_styles = {norm(r[0]) for r in REACTION_STYLES}
        for slot in self.fighting_style_slots():
            name = self.ch.styles_combat.get(slot["id"], "")
            desc = self.db.styles_by_class.get(slot["classe"], {}).get(name) and \
                self.db.style_description(slot["classe"], name)
            if slot["kind"] != "style" or not slot["debloque"] or not desc or norm(name) in reaction_styles:
                continue
            key = "style:" + norm(name)
            best.setdefault(key, {"nom": "Style de combat : " + name, "description": desc, "niveau": slot["niveau_requis"],
                                  "source": "{} niv. {}".format(slot["classe"], slot["niveau_requis"])})
        for p in self.subclass_passives():               # passifs des runes gravées
            best.setdefault("rune:" + norm(p["nom"]), p)
        for p in self.invocation_passives():             # manifestations occultes passives (v37)
            best.setdefault("manif:" + norm(p["nom"]) + norm(p["description"])[:20], p)
        return sorted(best.values(), key=lambda p: (p["niveau"], p["nom"]))

    def smite_levels(self) -> list[int]:
        """Niveaux d'emplacement encore disponibles (Châtiment divin), pacte compris."""
        slots = self.spell_slots()
        levels = [lvl for lvl in range(1, 10) if lvl - 1 < len(slots) and
                  self.ch.emplacements_utilises[lvl - 1] < slots[lvl - 1]]
        count, plvl = self.pact()
        if count and self.ch.pacte_utilises < count and plvl not in levels:
            levels.append(plvl)
        return sorted(levels)

    def class_action_formula(self, a: dict, slot_level: int = 0) -> str:
        text = a.get("degats", "")
        if not text:
            return ""
        monk = self.class_level("Moine")
        rogue = self.class_level("Roublard")
        _, sup = superiority(self.class_level("Guerrier"))
        level = slot_level or (self.smite_levels() or [1])[0]
        values = {
            "ARTS_MARTIAUX": "1d{}".format(self.martial_arts_die(monk)),
            "MOD_FINESSE": "{:+d}".format(max(self.mod("Force"), self.mod("Dextérité"))),
            "SUPERIORITE": "1d{}".format(sup if self.battle_master_level() else 6),   # v58 : don seul = d6
            "SOURNOISE": "{}d6".format(max(1, math.ceil(rogue / 2))),
            "INSPIRATION": "1d{}".format(bardic_die(self.class_level("Barde"))),
            "CHATIMENT": "{}d8".format(min(5, 1 + max(1, level))),
            "PSI": "1d{}".format(psionic_die(self.class_level("Roublard"))),
            "OCCULTE": "{}d8".format(1 + (self.pact()[1] or 1)),
        }

        def repl(m):
            key = m.group(1)
            if key.startswith("NIV_"):
                return str(self.class_level(key[4:]))
            return values.get(key, "0")
        out = clean_formula(re.sub(r"\{([A-Za-zÀ-ÿ_]+)\}", repl, text))
        if a.get("id") in ("cap:halo_spores", "cap:domination_spores") and "entite_symbiotique" in self.ch.effets_actifs:
            out = re.sub(r"^1d", "2d", out)              # v78 : Entité symbiotique — dés du Halo doublés
        return out

    # ------------------------------------------------------------------ utilisation
    def unarmed_attack_spec(self, title: str) -> "D.RollSpec":
        ab = "Force" if self.mod("Force") >= self.mod("Dextérité") else "Dextérité"
        detail = [(R.mod_label(ab), "{:+d}".format(self.mod(ab))), ("Maîtrise", "{:+d}".format(self.prof))]
        fx = self.attack_mods(False)
        reckless = ["Attaque téméraire"] if self.reckless_advantage(ab, True) else []   # v55 : Force au contact
        return D.spec_from_detail(title, "attaque", detail + fx["detail"], list(fx["avantage"]) + reckless,
                                  fx["desavantage"], fx["echec"])

    @staticmethod
    def _action_effect_keys(a: dict) -> list[str]:
        return [k for k in [a.get("effet", "")] + [o["effet"] for o in a.get("options_effet", []) or []] if k]

    def use_class_action(self, action_id: str, slot_level: int = 0, choice: str = "") -> dict:
        """
        Déclenche une action : dépense la ressource (ou l'emplacement), applique l'état associé et renvoie
        {ok, message, attaque (RollSpec|None), degats (DamageSpec|None), soin (bool)}.
        """
        if action_id in ("conduit_clerc", "conduit_paladin") and choice:   # v71 : ancienne tuile à options
            action_id, choice = channel_slug(choice), ""
        with self.batch():                               # v55 : lectures avant toute dépense, calculées une fois
            a = next((x for x in self.class_actions() if x["id"] == action_id), None)
            if a is not None:
                a = self._variable_apply(a)              # v53 : coût variable choisi dans l'interface
                state = self.class_action_state(a, slot_level)
                needs_reaction = self.action_needs_reaction(a, choice) or (
                    bool(a.get("conduit")) and a.get("type") == "Réaction")
        if a is None:
            return {"ok": False, "message": "Action indisponible.", "attaque": None, "degats": None, "soin": False}
        self.clear_new("act:" + action_id)               # v52 : badge « Nouveau » retiré à la première utilisation
        if action_id == "don_puissance":                 # v52 : bascule −5 / +10
            self.ch.attaque_puissante = not self.ch.attaque_puissante
            return {"ok": True, "message": "Attaque puissante (−5 / +10) {}.".format(
                "activée" if self.ch.attaque_puissante else "désactivée"), "attaque": None, "degats": None,
                "soin": False, "lancer_maintenant": False}
        if not state["disponible"]:
            return {"ok": False, "message": "{} : {}".format(a["nom"], state["raison"]), "attaque": None,
                    "degats": None, "soin": False}
        if state.get("actif") and a["effet"] in ("sursis_samourai", "sursis_martyr"):   # v81
            return {"ok": True, "message": self.end_reprieve(), "attaque": None, "degats": None, "soin": False,
                    "lancer_maintenant": False}
        if state.get("actif"):                           # capacité active : on y met fin, sans coût
            for k in self._action_effect_keys(a):        # v54 : forme choisie à l'activation (Révélation céleste)
                if k in self.ch.effets_actifs:
                    self.remove_effect(k)
            return {"ok": True, "message": "{} : fin de l'effet.".format(a["nom"]), "attaque": None, "degats": None,
                    "soin": False, "lancer_maintenant": False}
        if needs_reaction and self.ch.reaction_utilisee:
            return {"ok": False, "message": "Réaction déjà utilisée ce round.", "attaque": None, "degats": None,
                    "soin": False}
        own = self.zero_save(a["id"]) if self.at_zero() else None
        if own:                                          # v72 : le personnage doit d'abord réussir son JS
            kept, note = self._try_zero_save(a, own)
            if not kept:                                 # raté : rien n'est dépensé
                return {"ok": True, "message": "{} — {} : vous restez à 0 PV.".format(a["nom"], note), "attaque": None,
                        "degats": None, "soin": False, "lancer_maintenant": False}
            a = dict(a, soin_fixe=2 * self.class_level("Barbare") if a["id"] == "cap:rage_implacable" and
                     self.sheet_edition == 2024 else 1, note_js=note)
        cost = a.get("cout") or {}
        if state.get("secours"):                         # v53 : utilisations épuisées, coût de secours
            cost = a["ou_cout"]
        spent = ""
        if cost.get("gratuit") and self._free_left(cost["gratuit"]):
            self.set_resource_used(cost["gratuit"], self.resource_used(cost["gratuit"]) + 1)
            spent = "utilisation gratuite"
        elif cost.get("ressource") and not cost.get("verif_seul"):
            key = cost["ressource"]
            self.set_resource_used(key, self.resource_used(key) + int(cost.get("n", 1)))
            if key == "forme" and not self.ch.forme_active:   # v69 : Forme étoilée, Entité symbiotique… : pas une bête
                self.ch.effets_actifs = [k for k in self.ch.effets_actifs if k not in ("forme_sauvage", "entite_symbiotique")]
            if key == "ki" and int(cost.get("n", 1)) > 0 and a.get("type") in ("Action", "Spécial"):
                self.mark_per_turn("ki_action")          # v55 : ki dépensé pendant l'action (Attaque alimentée)
            spent = state["cout_txt"]
            if key == "potion_souffle" and self.resource_used(key) >= int(a.get("utilisations") or 3):
                self.remove_effect("potion_souffle")     # v55 : troisième souffle — fin de l'état et de la tuile
                self.ch.ressources_utilisees.pop(key, None)
                spent = (spent + " — " if spent else "") + "troisième souffle : l'effet de la potion prend fin"
        elif cost.get("emplacement"):
            levels = [x for x in self.smite_levels() if x >= int(cost.get("min") or 0)]
            lvl = slot_level if slot_level in levels else levels[0]
            count, plvl = self.pact()
            slots = self.spell_slots()
            regular = lvl - 1 < len(slots) and self.ch.emplacements_utilises[lvl - 1] < slots[lvl - 1]
            pact_ok = bool(count) and plvl == lvl and self.ch.pacte_utilises < count
            if regular and not (pact_ok and self.pact_slots_first()):   # v53 : réglage « Pacte d'abord »
                self.ch.emplacements_utilises[lvl - 1] += 1
            else:
                self.ch.pacte_utilises += 1
            spent = "emplacement de niveau {}".format(lvl)
            state["formule"] = self.class_action_formula(a, lvl)
        elif cost.get("pacte"):
            self.ch.pacte_utilises += 1
            spent = "emplacement de Pacte"
        if a["id"] == "cap:carapace_necrotique":         # v58 : 1d4 repos longs avant de pouvoir recommencer
            n = random.randint(1, 4)
            self.etat["carapace_repos"] = n
            spent = "indisponible pendant {} repos long{} — {}".format(n, "s" * (n > 1), self.gain_exhaustion(a["nom"]))
        if a.get("trousse"):                             # v58 : don Soigneur
            spent = self.spend_healer_kit()
        if a.get("des_de_vie"):                          # v52 : Récupération rapide (Gaillard) — un dé de vie dépensé
            die = self._hit_die_left()
            used = next(p["utilises"] for p in self.hit_dice_pool() if p["de"] == die)
            self.ch.des_vie_utilises[die] = used + 1
            spent = "1 dé de vie ({})".format(die)
        if a["id"] == "rage":                            # v52 : Vitalité de l'arbre (Arbre-Monde 2024)
            extra = self.on_rage_start()
            spent = "{} — {}".format(spent, extra) if extra and spent else (extra or spent)
            if self.ch.concentration:                    # v53 : la rage met fin à la concentration
                old = self.break_concentration()
                spent = (spent + " — " if spent else "") + "concentration sur {} rompue (rage)".format(old)
        harness = self.harness_kind(a["id"])
        if a["id"] == "cap:ennemi_jure":                 # v52 : Ennemi favori (Tasha) — concentration
            old = self.break_concentration() if self.ch.concentration not in ("", "Ennemi favori") else ""
            self.ch.concentration = "Ennemi favori"
            if old:
                spent = (spent + " — " if spent else "") + "concentration sur {} rompue".format(old)
        if a["id"] == "cap:affinite_elementaire":        # v79 : la résistance payée est posée sur la fiche (1 heure)
            from . import effects as _FX
            dtype = self.elemental_affinity_type()
            if "resist_" + dtype in _FX.EFFECTS:
                self.add_effect("resist_" + dtype)
                spent = "{} — résistance : {} (1 heure)".format(spent, dtype) if spent else "résistance : " + dtype
            else:
                spent = "{} — ancêtre dragon non choisi : notez la résistance".format(spent)
        if a["id"] == "cap:infatigable":                 # v52 : Infatigable (Tasha) — PV temporaires appliqués
            import random as _random
            dice, flat = D.parse_damage(state["formule"] or "1d8")
            n = max(1, flat + sum(sg * sum(_random.randint(1, f) for _ in range(k)) for sg, k, f in dice))
            self.apply_temp_hp(n)
            return {"ok": True, "message": "Infatigable : {} PV temporaires.".format(n), "attaque": None,
                    "degats": None, "soin": False, "lancer_maintenant": False}
        if a["id"] == "cap:ruse_magique":                # v52 : Ruse magique (Occultiste 2024)
            import math as _math
            back = min(self.ch.pacte_utilises, self.pact()[0] if self.class_level("Occultiste") >= 20 else   # Maître occulte
                       _math.ceil(self.pact()[0] / 2))
            self.ch.pacte_utilises -= back
            spent = "{} — {} emplacement(s) de pacte récupéré(s)".format(spent, back) if spent else \
                "{} emplacement(s) de pacte récupéré(s)".format(back)
            vigor = self.celestial_vigor()               # Céleste 2024 : la Ruse magique compte comme un repos
            spent = spent + " — " + vigor if vigor else spent
        if harness:                                      # v52 : pouvoir divin (Tasha) — un emplacement revient
            extra = self.harness_divine_power(harness)
            spent = "{} — {}".format(spent, extra) if spent else extra
        if a["id"] == "cap:marees_chaos" and hasattr(self, "on_tides_used"):   # v53 : excès au sort suivant
            self.on_tides_used()
        if a["id"] == "cap:avenir_convergent":           # v53 : Chronurgie — un niveau d'épuisement
            msg_exh = self.gain_exhaustion("Avenir convergent")
            spent = "{} — {}".format(spent, msg_exh) if spent else msg_exh
        if a["id"] == "cap:bribes_defunts":              # v53 : Fantôme — babiole d'âme
            spent = self.add_soul_trinket()
        if a.get("pv_temp_des"):                         # v53 : PV temporaires lancés (tuiles à la main)
            import random as _random
            dice, flat = D.parse_damage(a["pv_temp_des"])
            n = max(1, flat + sum(sg * sum(_random.randint(1, f) for _ in range(k)) for sg, k, f in dice))
            self.apply_temp_hp(n)
            spent = "{} — {} PV temporaires ({})".format(spent, n, a["pv_temp_des"]) if spent else \
                "{} PV temporaires ({})".format(n, a["pv_temp_des"])
        if a.get("concentration"):                       # v53 : capacité à concentration
            old = self.break_concentration() if self.ch.concentration not in ("", a["nom"]) else ""
            self.ch.concentration = a["nom"]
            if a.get("effet"):
                self.ch.concentration_effet = a["effet"]
            if old:
                spent = (spent + " — " if spent else "") + "concentration sur {} rompue".format(old)
        if a.get("pv_temp"):                             # Tombe de Levistus, Poussée d'adrénaline : PV temporaires
            self.apply_temp_hp(int(a["pv_temp"]))
            spent = "{} — {} PV temporaires".format(spent, a["pv_temp"]) if spent else \
                "{} PV temporaires".format(a["pv_temp"])
        if a["id"] == "cap:vengeance_aveuglante" and self.at_zero():   # v72 : pour soi ; un allié se soigne sur sa fiche
            a = dict(a, soin_fixe=self.hp_max() // 2)
        if a["id"].endswith(":endurance-implacable") and self.at_zero():
            a = dict(a, soin_fixe=1)
        if self.saves_at_zero(a["id"]) and self.at_zero() and a.get("soin_fixe"):
            self.remove_effect("a_terre")                # il reste debout, ou se relève
        if a.get("soin_fixe"):                           # v53 : Faveur de récupération (2014) — moitié des PV max
            gained = self.heal(int(a["soin_fixe"]))
            spent = "{} — +{} PV".format(spent, gained) if spent else "+{} PV".format(gained)
            if a.get("note_js"):
                spent = "{} — {}".format(a["note_js"], spent)
        if a.get("rend"):                                # Récupération psionique : un dé revient dans la réserve
            back = min(self.resource_used(a["rend"]), int(a.get("rend_n") or 1))
            self.set_resource_used(a["rend"], self.resource_used(a["rend"]) - back)
            if a.get("rend_n"):
                spent = (spent + " — " if spent else "") + "{} récupéré(s)".format(back)
        extra = a.get("depense") or {}
        if extra.get("ressource"):                       # v53 : dépense annexe
            self.set_resource_used(extra["ressource"], self.resource_used(extra["ressource"]) + int(extra.get("n", 1)))
        if a.get("rend_emplacement"):                    # v53 : un emplacement dépensé revient
            lvl = int(a["rend_emplacement"]) - 1
            self.ch.emplacements_utilises[lvl] = max(0, self.ch.emplacements_utilises[lvl] - 1)
            spent = (spent + " — " if spent else "") + "emplacement de niveau {} récupéré".format(lvl + 1)
        if a.get("rend_pacte_tout"):                     # v53 : Maître de l'occulte — tous les emplacements de pacte
            self.ch.pacte_utilises = 0
            spent = (spent + " — " if spent else "") + "emplacements de pacte récupérés"
        if a.get("rend_pacte"):                          # v53 : Moisson d'âmes — emplacement de pacte, sinon PV temp.
            if self.ch.pacte_utilises > 0:
                self.ch.pacte_utilises -= 1
                spent = (spent + " — " if spent else "") + "emplacement de pacte récupéré"
            else:
                n = self.class_level("Occultiste")
                self.apply_temp_hp(n)
                spent = (spent + " — " if spent else "") + "{} PV temporaires".format(n)
        gone = [k for k in a.get("retire", []) or [] if k in self.ch.effets_actifs]
        for k in gone:                                   # v53 : Sérénité… — états retirés
            self.remove_effect(k)
        if a.get("retire"):
            spent = (spent + " — " if spent else "") + ("fin de : " + ", ".join(gone) if gone else "aucun état à retirer")
        left = 0
        for k in a.get("exclut", []) or []:             # v53 : phases / formes exclusives
            if k in self.ch.effets_actifs and k != a.get("effet"):
                left = self.effect_rounds(k) or 0
                self.remove_effect(k)
        if left and a.get("tour_cle") and a.get("type") == "Gratuit":   # v69 : la même forme continue
            a = dict(a, etat_rounds=left)
        effect = a.get("effet", "")
        if a["id"] == "ruse" and choice:                 # Action astucieuse : Foncer / Se désengager / Se cacher
            effect = {"foncer": "foncer", "se desengager": "desengagement", "se cacher": "cache"}.get(norm(choice), effect)
        if a.get("choix") == "forme" and choice:        # v54 : forme de transformation choisie à l'activation
            effect = next((o["effet"] for o in a.get("options_effet", []) if o["nom"] == choice), effect)
        cible = a.get("etat_cible", "")                  # v55 : état posé sur d'autres créatures (le site l'écrit)
        on_self = cible != "allies" and (cible != "soi_allies" or getattr(self, "state_on_self", True) is not False)
        if effect and effect != "rage" and on_self:
            self.add_effect(effect)
            if a.get("variable") and effect in ("lame_affutee", "bastion_loi"):   # v78 : bonus = points de ki dépensés
                self.ch.etat_classe.setdefault("sort_force", {})[effect] = int((a.get("cout") or {}).get("n") or 1)
            if a.get("etat_rounds"):                     # durée propre à la capacité (Contre-charme : 2 rounds)
                self.start_effect_timer(effect, int(a["etat_rounds"]))
        if effect in ("sursis_samourai", "sursis_martyr") and self.reprieve():
            spent = (spent + " — " if spent else "") + self.start_reprieve()
        for k in a.get("etats_plus", []) or []:          # Visée stable : vitesse 0 + avantage à la prochaine attaque
            self.add_effect(k)
        if effect == "esprit_ours" and on_self:          # Esprit totem : ours — PV temporaires
            n = 5 + self.class_level("Druide")
            self.apply_temp_hp(n)
            spent = (spent + " — " if spent else "") + "{} PV temporaires".format(n)
        self.state_on_self = None
        reaction = ""
        if needs_reaction:                               # synchronisation avec l'encart Réactions
            with self.batch():                           # v55 : lecture seule, après la dépense
                reaction = self.reaction_key_for(choice if a["id"] == "manoeuvre" else a["nom"])
            self.ch.reaction_utilisee = reaction
        title = a["nom"] + (" — " + choice if choice else "")
        if a.get("par_tour") or a.get("tour_cle"):       # v39 : capacités « une fois par tour »
            self.mark_per_turn(a.get("tour_cle") or a["id"])
        if a["id"] == "cap:calice_soin":
            self.etat.pop("calice", None)
        if a["id"] == "cap:implacable":
            self.ch.tour_utilises = [k for k in self.ch.tour_utilises if k != "sup_depense"]
        if a.get("attaque_arme"):                        # v39 : attaque avec l'arme équipée + dé de la capacité
            with self.batch():                           # v55 : lectures seules, après la dépense
                attack, dmg = self.weapon_action_specs(a, state["formule"])
                save = self.action_save(a, choice)       # v54 : JS de la cible après le coup (tir arcanique…)
            if a.get("type") == "Action":
                self.ch.tour_attaques = int(self.ch.tour_attaques) + 1
                self.ch.tour_action = True
            msg = "{}{}{}.".format(a["nom"], " — {}".format(spent) if spent else "",
                                   " — réaction du round consommée" if reaction else "")
            if save and dmg is not None:
                dmg.save = save
            return {"ok": True, "message": msg, "attaque": attack, "degats": dmg, "soin": False,
                    "lancer_maintenant": False, "save": save}
        if a["id"] == "manoeuvre:attaque-avec-feinte":   # v70 : avantage maintenant, le dé s'ajoute si l'attaque touche
            self.etat["feinte"] = 1
            self.add_effect("avantage_prochaine_attaque")
            a = dict(a, jet="aucun")
        slot = None
        with self.batch():                               # v55 : lectures seules, après la dépense
            if a.get("mains_nues") and a.get("jet") == "attaque_mains_nues":
                # v55 : Longues dents (Féral) — le jet d'attaque de la ligne « Mains nues » de la fiche (même bonus,
                # mêmes effets) ; les dégâts restent ceux de la capacité (1d6 + Force perforants)
                slot = self.unarmed_slot()
                attack = self.weapon_attack_spec(slot)
                if attack is not None:
                    attack.title = "{} — attaque à mains nues".format(title)
            else:
                attack = self.unarmed_attack_spec(title) if a.get("jet") == "attaque_mains_nues" else None
            dmg = None
            if state["formule"] and a.get("jet") in ("degats", "attaque_mains_nues"):
                kind = "soins" if a.get("soin") else "de" if (a["id"] in ("manoeuvre", "manoeuvre_style", "inspiration") or
                                                             a.get("flux") or
                                                             a.get("type_degats") == "") else "degats"
                note = (self.maneuvers_note(choice) if a["id"] == "manoeuvre" else
                        self.maneuvers_note(a["manoeuvre"]) if a["id"] == "manoeuvre_style" or a.get("flux") else "")
                dmg = D.DamageSpec(title, state["formule"], a.get("type_degats", ""), note, kind)
                if "fureur_destructrice" in self.ch.effets_actifs and a["id"] != "conduit:fureur-destructrice" and any(
                        x in norm(dmg.damage_type) for x in ("foudre", "tonnerre")):   # v71 : Courroux de la tempête…
                    dmg.maximise = True
                    dmg.note = "Fureur destructrice : dégâts au maximum."
                    self.remove_effect("fureur_destructrice")
            save = self.action_save(a, choice)               # v54 : JS imposé (DD, effets d'un échec / d'une réussite)
            if save and save.get("des") and dmg is None:     # dés propres à l'option (Radiance de l'aube)
                formula = save["des"].replace("{NIV}", str(self.class_level(a.get("classe", ""))))
                dmg = D.DamageSpec(title, clean_formula(formula), save.get("type_degats", ""), "", "degats")
            if save and dmg is not None and dmg.kind not in ("soins",):
                dmg.save = save
        msg = "{}{}{}.".format(a["nom"],
                               " — {}".format(spent) if spent else " : utilisé",
                               " — réaction du round consommée" if reaction else "")
        return {"ok": True, "message": msg, "attaque": attack, "degats": dmg, "soin": bool(a.get("soin")),
                "save": save, "slot": slot,
                "lancer_maintenant": a.get("jet") != "attaque_mains_nues",
                "pv_temp_si_touche": int(a.get("pv_temp_si_touche") or 0),    # v53 : Mâchoires affamées
                "frappes": self.flurry_strikes() if a["id"] == "deluge_coups" else
                2 if a["id"] == "cap:rayons_supplementaires" else 1}

    def flurry_strikes(self) -> int:
        """v55 : frappes du Déluge de coups — deux (2014) ; 2024 : trois à partir du niveau 10 de moine."""
        return 3 if self.sheet_edition == 2024 and self.class_level("Moine") >= 10 else 2

    def class_action_preview(self, action_id: str) -> Optional["D.DamageSpec"]:
        """Dé d'une action « dépensé seulement en cas de réussite » (Savoir-faire renforcé, Frappes autoguidées) :
        lancé AVANT toute dépense ; l'interface demande ensuite si le jet réussit."""
        a = next((x for x in self.class_actions() if x["id"] == action_id), None)
        if a is None or not a["disponible"] or not a["formule"]:
            return None
        return D.DamageSpec(a["nom"], a["formule"], "", "Le dé n'est dépensé que si le jet réussit grâce à lui.", "de")

    def _free_left(self, key: str) -> bool:
        tr = self._tracker_by_key().get(key)
        return bool(tr) and tr["total"] - self.resource_used(key) > 0

    def lay_on_hands_left(self) -> int:
        tr = self._tracker_by_key().get("imposition")
        return tr["total"] - self.resource_used("imposition") if tr else 0

    def use_lay_on_hands(self, amount: int, target: str = "soi", cure: bool = False) -> dict:
        """
        Imposition des mains : puise `amount` points dans la réserve (5 × niveau de paladin).
        target « soi » -> PV rendus immédiatement (plafonnés au maximum ; seuls les points utiles sont dépensés) ;
        « allie » -> points dépensés, à reporter sur la fiche de l'allié. cure=True : 5 points, guérit une maladie
        ou neutralise un poison (pas de PV rendus).
        """
        left = self.lay_on_hands_left()
        if cure:
            amount = 5
        amount = int(amount)
        if amount <= 0:
            return {"ok": False, "message": "Choisissez un nombre de points à dépenser.", "soin": 0, "depense": 0}
        if amount > left:
            return {"ok": False, "message": "Réserve insuffisante : {} point(s) restant(s).".format(left),
                    "soin": 0, "depense": 0}
        healed = 0
        if cure:
            msg = "Imposition des mains : maladie ou poison soigné (5 points)."
            if "empoisonne" in self.ch.effets_actifs and target == "soi":
                self.remove_effect("empoisonne")
                msg = "Imposition des mains : poison neutralisé (5 points)."
        elif target == "soi":
            current = self.ch.pv_actuels if self.ch.pv_actuels >= 0 else self.hp_max()
            amount = min(amount, self.hp_max() - current)          # on ne gaspille pas la réserve
            if amount <= 0:
                return {"ok": False, "message": "Vous avez déjà tous vos PV.", "soin": 0, "depense": 0}
            healed = self.heal(amount)
            msg = "Imposition des mains : +{} PV.".format(healed)
        else:
            msg = "Imposition des mains sur un allié : {} PV rendus.".format(amount)
        self.set_resource_used("imposition", self.resource_used("imposition") + amount)
        return {"ok": True, "message": msg + " Réserve : {} / {}.".format(self.lay_on_hands_left(),
                                                                           self._tracker_by_key()["imposition"]["total"]),
                "soin": healed, "depense": amount}

    def maneuvers_note(self, name: str) -> str:
        desc = getattr(self.db, "maneuvers", {}).get(name, "")
        return "{} — DD {}".format(desc, self.maneuver_dc()) if desc else ""

    # ------------------------------------------------------------------ PV temporaires (Simulacre de vie…)
    def temp_hp_spell(self, spell_name: str) -> bool:
        spell = self.db.find_spell(spell_name)
        return bool(spell) and norm(spell["nom"]) in TEMP_HP_SPELLS

    def temp_hp_formula(self, spell_name: str, slot_level: int = 0) -> str:
        """« 1d4+4 » au niveau 1 de Simulacre de vie, +5 par niveau d'emplacement supérieur (« 1d4+14 » au 3)."""
        spell = self.db.find_spell(spell_name)
        if not spell or norm(spell["nom"]) not in TEMP_HP_SPELLS:
            return ""
        base, per = TEMP_HP_SPELLS[norm(spell["nom"])]
        extra = per * max(0, int(slot_level or spell["niveau"]) - spell["niveau"])
        groups, flat = D.parse_damage(base)
        dice = "+".join("{}d{}".format(n, f) for _, n, f in groups)
        total_flat = flat + extra
        return clean_formula("{}+{}".format(dice, total_flat) if dice else str(total_flat))

    def slot_levels_from(self, level: int) -> list[int]:
        """Niveaux d'emplacement disponibles ≥ level (pacte compris) : choix du surclassement."""
        return [lvl for lvl in self.smite_levels() if lvl >= level]

    def apply_temp_hp(self, amount: int) -> int:
        """PV temporaires : ils ne se cumulent pas — on garde la valeur la plus haute."""
        self.ch.pv_temporaires = max(int(self.ch.pv_temporaires), max(0, int(amount)))
        return self.ch.pv_temporaires

    def wears_armor(self) -> str:
        """Nom de l'armure portée (hors bouclier), « » sinon — Armure de mage est alors sans effet."""
        name = self.ch.armure.get("nom", "")
        return "" if not name or name == "Aucune armure" else name

    def heal(self, amount: int) -> int:
        """Soins (Second souffle...) : PV actuels plafonnés au maximum ; renvoie les PV réellement regagnés."""
        before = self.ch.pv_actuels if self.ch.pv_actuels >= 0 else self.hp_max()
        after = min(self.hp_max(), before + max(0, int(amount)))
        self.ch.pv_actuels = after
        if after > 0:
            self.wake_up()                               # v52 : soigné -> plus inconscient, jets remis à zéro
        return after - before

    dropped_to_zero = False                              # v52 : vient de tomber à 0 PV (message de l'interface)

    # ---- v72 : aptitudes qui se déclenchent en tombant à 0 PV ; elles restent utilisables quand tout est grisé
    AT_ZERO = ("cap:vengeance_ardente", "cap:vengeance_aveuglante", "cap:maitrise_mort", "cap:sentinelle_immortelle",
               "cap:sentinelle_immortelle_2014", "cap:force_avant_mort", "cap:renaissance_flamboyante", "cap:defier_mort",
               "cap:carapace_necrotique", "cap:inexorable_martyr", "cap:rage_implacable", "cap:force_tombe", "cap:renouveau_braises")

    def at_zero(self) -> bool:
        """À 0 PV, ni mort ni stabilisé, sans autre état qui neutralise."""
        ch = self.ch
        other = [k for k in self.active_effect_keys() if k in INCAPACITATING and k != "inconscient"]
        return ch.pv_actuels == 0 and not ch.forme_active and not ch.stabilise and not self.is_dead() and not other

    @classmethod
    def saves_at_zero(cls, action_id: str) -> bool:
        """Tuile de classe ou de race qui sert à 0 PV (Endurance implacable de l'orc et du demi-orc comprise)."""
        return action_id in cls.AT_ZERO or action_id.endswith(":endurance-implacable")

    def zero_save(self, action_id: str) -> Optional[dict]:
        """{carac, dd} du JS que fait le personnage lui-même pour rester à 1 PV, None pour les autres tuiles."""
        if action_id == "cap:rage_implacable":           # +5 à chaque utilisation, remis à 10 par un repos
            return {"carac": "Constitution", "dd": 10 + 5 * int(self.etat.get("rage_implacable", 0) or 0)}
        if action_id == "cap:force_tombe":               # 5 + les dégâts subis
            return {"carac": "Charisme", "dd": 5 + int((self.etat.get("chute") or {}).get("degats", 0) or 0)}
        return None

    zero_save_total = None                               # total déjà lancé par l'interface (site), None : tiré ici

    def _try_zero_save(self, a: dict, save: dict) -> tuple[bool, str]:
        """Lance le JS de Rage implacable / Force de la tombe : (réussi, texte). Un seul essai par chute."""
        total, self.zero_save_total = self.zero_save_total, None
        if total is None:
            total = D.roll_d20(self.prepare_d20_spec(self.save_spec(save["carac"]))).total
        if a["id"] == "cap:rage_implacable":
            self.etat["rage_implacable"] = int(self.etat.get("rage_implacable", 0) or 0) + 1
        ok = total >= save["dd"]
        if not ok:
            self.etat["chute"] = dict(self.etat.get("chute") or {}, rate=list((self.etat.get("chute") or {}).get(
                "rate") or []) + [a["id"]])
        return ok, "JS de {} : {} contre DD {}, {}".format(save["carac"], total, save["dd"], "réussi" if ok else "raté")

    def fights_at_zero(self) -> bool:
        """Rage au-delà de la mort (Zélote 14, 2014) : en rage, être à 0 PV ne rend pas inconscient."""
        if self.ch.pv_actuels == 0 and not self.is_dead() and self.reprieve():
            return True                                  # v81 : Force avant la mort, Inexorable martyr
        return self.sheet_edition == 2014 and self.ch.pv_actuels == 0 and "rage" in self.ch.effets_actifs and \
            self._sub_level("Barbare", "zelote") >= 14 and not self.is_dead()

    def reprieve(self) -> str:
        """v81 : effet du sursis à 0 PV en cours (Samouraï 18, Chevalier de sang 18), "" sinon."""
        return next((k for k in ("sursis_samourai", "sursis_martyr") if k in self.ch.effets_actifs), "")

    def start_reprieve(self) -> str:
        """Debout à 0 PV ; le samouraï joue aussitôt un tour entier (la réaction reste dépensée)."""
        self.ch.effets_actifs = [k for k in self.ch.effets_actifs if k not in ("inconscient", "a_terre")]
        self.etat.pop("sursis", None)
        if self.reprieve() != "sursis_samourai":
            return "vous restez conscient jusqu'à la fin de votre prochain tour"
        self.ch.tour_action = self.ch.tour_bonus = False
        self.ch.tour_attaques, self.ch.tour_deplacement, self.ch.tour_utilises = 0, 0.0, []
        return "jouez votre tour supplémentaire maintenant, puis recliquez sur la tuile"

    def end_reprieve(self) -> str:
        """Fin du sursis : toujours à 0 PV, on tombe inconscient (stabilisé pour le Chevalier de sang)."""
        key = self.reprieve()
        if not key:
            return ""
        self.remove_effect(key)
        self.etat.pop("sursis", None)
        if self.ch.pv_actuels > 0:
            return "Fin du sursis."
        if self.is_dead():
            return "Fin du sursis : vous êtes mort."
        self.add_effect("inconscient")
        self.add_effect("a_terre")
        if key == "sursis_martyr":
            return "Fin du sursis : vous tombez inconscient. " + self.stabilize()
        return "Fin du tour supplémentaire : vous tombez inconscient."

    def wake_up(self) -> bool:
        """Au-dessus de 0 PV : l'état Inconscient prend fin et les jets contre la mort repartent de zéro
        (À terre reste : on se relève soi-même)."""
        woke = "inconscient" in self.ch.effets_actifs
        if woke:
            self.ch.effets_actifs = [k for k in self.ch.effets_actifs if k != "inconscient"]
        if self.ch.pv_actuels > 0:
            self.ch.mort_reussites = self.ch.mort_echecs = 0
            self.ch.stabilise = False                    # v54
        return woke

    def rest_from_zero(self) -> str:
        """v52 : un repos remet un personnage à 0 PV (stabilisé) à 1 PV au moins et le réveille."""
        if self.ch.pv_actuels > 0 and "inconscient" not in self.ch.effets_actifs:
            return ""
        self.ch.pv_actuels = max(1, int(self.ch.pv_actuels))
        self.wake_up()
        return "Vous reprenez conscience avec {} PV.".format(self.ch.pv_actuels)

    # ------------------------------------------------------------------ jets de dégâts (clic sur un libellé)
    def damage_spec(self, title: str, formula: str, damage_type: str = "", note: str = "") -> Optional["D.DamageSpec"]:
        return D.DamageSpec(title, formula, damage_type, note) if D.has_dice(formula) else None

    def spell_damage_formula(self, spell_name: str, slot_level: int = 0, class_name: str = "") -> str:
        """Dégâts d'un sort : sorts mineurs à l'échelle du niveau global ; sinon formule auditée au niveau
        d'emplacement choisi (surclassement), modificateur ajouté seulement si la règle le prévoit."""
        spell = self.db.find_spell(spell_name)
        if not spell:
            return ""
        if spell["niveau"] == 0:
            st = self.cantrip_stats(spell["nom"]) or {}
            return st.get("degats") or spell.get("degats", "")
        vals = self.spell_values(spell["nom"], slot_level, class_name) or {}
        return vals.get("degats") or ""
