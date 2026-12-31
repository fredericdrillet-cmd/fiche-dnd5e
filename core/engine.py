"""
Moteur de règles : calcule toutes les valeurs dérivées d'un `Character` à partir de la
base de données (`Database`) et expose les « commandes » métier (changer de niveau, ajouter une
classe, repos...). Aucune dépendance à l'interface graphique : ce module est entièrement testable.
"""
from __future__ import annotations

import functools
import marshal
import math
import random
import re
from contextlib import contextmanager
from typing import Optional

from . import editions as E
from . import house_rules as HR
from . import rules as R
from .character import Character
from .data_loader import Database
from .rules import ABILITIES, norm

# francisation (v25) : « Lame psychique / Soulknife » -> « Lame psychique », langues…
NAME_MIGRATIONS = {
    "Lame psychique / Soulknife": "Lame psychique", "Bretteur (Swashbuckler)": "Bretteur",
    "Conspirateur (Mastermind)": "Conspirateur", "Éclaireur (Scout)": "Éclaireur",
    "Enquêteur (Inquisitive)": "Enquêteur", "Fantôme (Phantom)": "Fantôme",
    "Cercle des Fournaises (Wildfire)": "Cercle des Fournaises", "Guerrier Psi (Soldat psi)": "Soldat psi",
    "La Lame maudite (Magelame)": "La Lame maudite", "Profonde Parler (Deep Speech)": "Profond",
    "Commun des Profondeurs (Undercommon)": "Commun des profondeurs",
}

# espèces retirées du référentiel (doublons) : anciennes sauvegardes converties au chargement
RACE_RENAMED = {"Elfe sylvestre": ("Elfe", "Elfe des bois"), "Harengon": ("Conil", ""), "Mort-vivant": ("Revenant", ""),
                "Enfant de la lune": ("Féral", "")}


RESOURCE_LABELS_2024 = {
    "rages": "Rages / repos long", "degats_de_rage": "Dégâts de rage", "maitrise_des_armes": "Bottes d'arme maîtrisées",
    "second_souffle": "Second souffle (utilisations)", "arts_martiaux": "Dé d'arts martiaux",
    "points_de_concentration": "Points de concentration", "deplacement_sans_armure": "Déplacement sans armure",
    "conduit_divin": "Conduit divin (utilisations)", "formes_sauvages": "Formes sauvages (utilisations)",
    "points_de_sorcellerie": "Points de sorcellerie", "invocations": "Manifestations occultes",
    "emplacements_de_pacte": "Emplacements de pacte", "niveau_emplacements": "Niveau des emplacements de pacte",
    "attaque_sournoise": "Attaque sournoise", "de_d_inspiration": "Dé d'inspiration bardique",
    "ennemi_favori": "Ennemi juré (utilisations de Marque du chasseur)"}


def _fmt_cell(value) -> str:
    return str(value)


def memo(fn):
    """
    Mémorise le résultat d'une méthode pendant un lot de rafraîchissement (`Engine.batch()`).
    En dehors d'un lot, la méthode est simplement exécutée : aucun risque de valeur périmée.
    """
    name = fn.__name__

    @functools.wraps(fn)
    def wrapper(self, *args):
        cache = self._memo
        if cache is None:
            return fn(self, *args)
        try:
            key = (name, args)
            hash(key)
        except TypeError:                     # argument non hachable (dict de classe) : identité de l'objet
            key = (name, tuple(id(a) for a in args))
            cache.setdefault("_vivants", []).append(args)   # gardé en vie : son identité ne peut pas être réattribuée
        if key in cache:
            return cache[key]
        value = fn(self, *args)
        cache[key] = value
        return value
    return wrapper


GRANT_TRAIT = re.compile(r"sort|magie|incantation|heritage infernal|langue du diable|feu astral|changement de saison")
GRANT_START = ("sort", "tour de magie", "tours de magie", "connait", "lancement", "acces", "donne acces",
               "vous connaissez")
GRANT_EXCLUDE = ("fonctionnent sur vous", "immunite", "avantage aux js")


from . import mechanics as M  # noqa: E402
from . import effects as FX  # noqa: E402
from .engine_extras import ExtrasMixin  # noqa: E402
from .class_actions import SHORT_REST_KEYS, ClassActionsMixin  # noqa: E402
from .companions import CompanionsMixin
from .race_actions import RaceActionsMixin
from .missing import MissingChoicesMixin
from .levelup import LevelUpMixin
from .turn import TurnMixin
from .equipment import EquipmentMixin
from .subclass_features import SubclassFeaturesMixin  # noqa: E402
from .invocations import InvocationsMixin  # noqa: E402
from .combat_flow import CombatFlowMixin, MasteryFlowMixin, OnHitMixin  # noqa: E402
from .class_tiles import ClassTilesMixin  # noqa: E402
from .save_effects import SaveEffectsMixin  # noqa: E402
from .proficiencies import ProficiencyMixin  # noqa: E402
from .spell_swap import SpellSwapMixin  # noqa: E402
from .magic_gear import MagicGearMixin  # noqa: E402
from .pact_weapon import PactWeaponMixin, PACT_ITEM, PACT_ITEM_DATA  # noqa: E402
from .bardic import BardicInspirationMixin  # noqa: E402
from .evolving import EvolvingItemsMixin  # noqa: E402
from .tools import ToolsMixin  # noqa: E402
from .sorcery import SorceryMixin  # noqa: E402
from .slot_recovery import SlotRecoveryMixin  # noqa: E402
from .ranged import RangedMixin  # noqa: E402
from .initiative import InitiativeMixin  # noqa: E402
from .creation import CreationMixin, RACIAL_AMONG  # noqa: E402
from .class_guide import ClassGuideMixin  # noqa: E402
from .feat_effects import FeatEffectsMixin, feat_base  # noqa: E402
from .class_auto import ClassAutoMixin  # noqa: E402
from .subclass_2024 import Subclass2024Mixin  # noqa: E402
from .turn_reminders import TurnRemindersMixin  # noqa: E402
from .defense import DefenseMixin  # noqa: E402
from .novelty import NoveltyMixin  # noqa: E402
from .remember import RememberMixin  # noqa: E402
from .exhaustion import ExhaustionMixin  # noqa: E402
from .durations import DurationsMixin  # noqa: E402
from .conditions import ConditionsMixin  # noqa: E402
from .luck import LuckMixin  # noqa: E402
from .combat_end import CombatEndMixin  # noqa: E402
from .rituals import RitualsMixin  # noqa: E402
from .thrown import ThrownMixin  # noqa: E402
from .improvised import ImprovisedMixin  # noqa: E402
from .environment import EnvironmentMixin  # noqa: E402
from .components import ComponentsMixin  # noqa: E402
from .search import SearchMixin  # noqa: E402
from .counterspell import CounterspellMixin  # noqa: E402
from .light import LightMixin  # noqa: E402
from .journal import JournalMixin  # noqa: E402
from .item_passives import ItemPassivesMixin  # noqa: E402
from .situational import SituationalMixin  # noqa: E402
from .automation import AutomationMixin  # noqa: E402
from .passives import PassivesMixin  # noqa: E402
from .armorer import ArmorerMixin  # noqa: E402
from .attack_boons import AttackBoonsMixin  # noqa: E402
from .vampire_bite import VampireBiteMixin  # noqa: E402
from .infusions import InfusionsMixin  # noqa: E402
from .elixirs import ElixirsMixin  # noqa: E402
from .niche import NicheMixin  # noqa: E402
from .wild_surge import WildSurgeMixin  # noqa: E402
from .feature_tiles import FeatureTilesMixin  # noqa: E402
from .disciplines import DisciplinesMixin  # noqa: E402
from .barbare import BarbareMixin
from .barde import BardeMixin
from .clerc import ClercMixin
from .druide import DruideMixin
from .ensorceleur import EnsorceleurMixin
from .build_choices import BuildChoicesMixin  # noqa: E402
from .race_choices import RaceChoicesMixin  # noqa: E402
from .class_passives import ClassPassivesMixin  # noqa: E402
from .features_2024 import FeatPrereq2024Mixin, Features2024Mixin, is_prereq_2024  # noqa: E402


def pretty_formula(formula: str) -> str:
    """« 1d8+2 » -> « 1d8 + 2 » ; « 2d6-1 » -> « 2d6 - 1 »."""
    return re.sub(r"\s*([+-])\s*", r" \1 ", formula or "").strip()


def damage_calc(die: str, terms: list, result: str) -> str:
    """v46 — calcul détaillé des dégâts : « 1d8 - 1 (Mod. FOR) + 3 (Objet magique : Épée longue +3) = 1d8 + 2 »."""
    shown = [(label, v) for label, v in terms if v or label.startswith("Mod.")]
    if not shown:
        return pretty_formula(result or die)
    parts = "".join(" {} {} ({})".format("-" if v < 0 else "+", abs(v), label) for label, v in shown)
    return "{}{} = {}".format(pretty_formula(die), parts, pretty_formula(result))


from .quick_slots import QuickSlotsMixin  # noqa: E402
from .magicien import MagicienMixin  # noqa: E402
from .moine import MoineMixin
from .occultiste import OccultisteMixin  # noqa: E402
from .paladin import PaladinMixin  # noqa: E402
from .rodeur import RodeurMixin  # noqa: E402
from .roublard import RoublardMixin  # noqa: E402
from .artificier import ArtificierMixin  # noqa: E402
from .metamagic import MetamagicMixin  # noqa: E402
from .item_effects import ItemEffectsMixin  # noqa: E402
from .tattoos import SpellItemBonusMixin, TattoosMixin  # noqa: E402

def _m(v) -> str:
    return R.fmt_meters(float(v)) + " m"


def _m_plus(v) -> str:
    return ("+" if float(v) >= 0 else "−") + R.fmt_meters(abs(float(v))) + " m"


# v57 (vérification des règles) : armes dont les dés ou les propriétés changent dans le Manuel 2024 (la base est en 2014)
WEAPONS_CHANGED_2024 = {
    "Trident": {"degats": "1d8", "polyvalent": "1d10"},
    "Pic de guerre": {"polyvalent": "1d10", "proprietes": ["Polyvalente"]},
    "Lance d’arçon": {"degats": "1d10", "proprietes": ["Allonge", "Deux mains", "Lourde"]},
}


class Engine(ArtificierMixin, RoublardMixin, RodeurMixin, PaladinMixin, OccultisteMixin, MoineMixin, MagicienMixin, EnsorceleurMixin, DruideMixin, ClercMixin, BardeMixin, BarbareMixin, MetamagicMixin, ExtrasMixin, ClassActionsMixin, CompanionsMixin, RaceActionsMixin, MissingChoicesMixin,
             LevelUpMixin, TurnMixin, EquipmentMixin, SubclassFeaturesMixin, InvocationsMixin,
             CombatFlowMixin, ClassTilesMixin, ProficiencyMixin, SpellSwapMixin,
             MagicGearMixin, PactWeaponMixin, BardicInspirationMixin, EvolvingItemsMixin, ToolsMixin, SorceryMixin, SlotRecoveryMixin, RangedMixin, InitiativeMixin, CreationMixin, ClassGuideMixin, Features2024Mixin,
             FeatPrereq2024Mixin, FeatEffectsMixin, ClassAutoMixin, Subclass2024Mixin,
             TurnRemindersMixin, OnHitMixin, DefenseMixin, NoveltyMixin,
             RememberMixin, MasteryFlowMixin, ExhaustionMixin, QuickSlotsMixin, TattoosMixin, ItemEffectsMixin,
             SpellItemBonusMixin,
             DurationsMixin, ConditionsMixin, LuckMixin, CombatEndMixin, RitualsMixin, ThrownMixin, ImprovisedMixin,
             EnvironmentMixin, ComponentsMixin, SearchMixin, CounterspellMixin,
             LightMixin, JournalMixin, ItemPassivesMixin, SituationalMixin,
             AutomationMixin, PassivesMixin, ArmorerMixin, AttackBoonsMixin, VampireBiteMixin,
             InfusionsMixin, ElixirsMixin, NicheMixin, WildSurgeMixin, FeatureTilesMixin, DisciplinesMixin, BuildChoicesMixin, RaceChoicesMixin, ClassPassivesMixin, SaveEffectsMixin):
    def __init__(self, db: Database, char: Character):
        self.ch = char
        self.db = db
        self._memo: Optional[dict] = None
        self._lot_garde: Optional[tuple] = None           # normalize : (empreinte, calculs) du dernier lot

    # Champs volumineux que `normalize` ne modifie jamais : inutiles à l'empreinte
    _HORS_EMPREINTE = frozenset(("portrait", "montees_niveau", "journal", "historique_jets"))

    def _state_mark(self) -> Optional[bytes]:
        """Empreinte exacte (contenu complet, pas un hachage) de la fiche ; None si elle n'est pas sérialisable."""
        try:
            return marshal.dumps([(k, v) for k, v in vars(self.ch).items() if k not in self._HORS_EMPREINTE], 2)
        except ValueError:
            return None

    @contextmanager
    def _same_state_batch(self):
        """Lot de lecture de `normalize` : reprend les calculs du lot précédent si la fiche est restée identique entre
        les deux (empreinte comparée), repart de zéro au moindre changement."""
        if self._memo is not None:
            yield
            return
        mark, kept = self._state_mark(), self._lot_garde
        self._memo = kept[1] if kept is not None and mark is not None and kept[0] == mark else {}
        try:
            yield
        finally:
            self._lot_garde = (mark, self._memo)
            self._memo = None

    @contextmanager
    def batch(self):
        """
        Lot de rafraîchissement : les calculs dérivés (caractéristiques, aptitudes, CA, sorts...) sont calculés une
        seule fois puis réutilisés. Le personnage ne doit pas être modifié pendant le lot.
        """
        if self._memo is not None:
            yield
            return
        self._memo = {}
        try:
            yield
        finally:
            self._memo = None

    # ==================================================================================
    # Création / normalisation
    # ==================================================================================
    @staticmethod
    def new_character(db: Database) -> Character:
        ch = Character()
        first = "Guerrier" if "Guerrier" in db.classes else (db.class_names() or [""])[0]
        ch.classes = [{"nom": first, "niveau": 1, "sous_classe": "", "pv_jets": [], "edition": E.DEFAULT_EDITION}]
        races = db.race_names()
        ch.race = "Humain" if "Humain" in db.races else (races[0] if races else "")
        bgs = db.background_names()
        ch.historique = bgs[0] if bgs else ""
        eng = Engine(db, ch)
        eng.normalize()
        eng.apply_default_saves()
        eng.apply_background()
        return ch

    def normalize(self) -> None:
        """Garantit la cohérence de la structure après un chargement ou une modification."""
        self._lot_garde = None
        try:
            self._normalize()
        finally:
            self._lot_garde = None                       # rien n'est gardé après : la fiche peut changer

    def _normalize(self) -> None:
        if self._memo is not None:
            self._memo.clear()
        ch = self.ch
        ch.pv_mode = "moyenne"
        ch.edition_mode = E.normalize_mode(ch.edition_mode)            # v52 : éditions
        if ch.edition_mode == E.MODE_2024 and self.class_level("Occultiste"):   # 2024 : pacte = manifestation choisie
            from .data_loader import PACTS
            ch.pacte = next((n for n in ch.manifestations if n in PACTS), "")
        sheet = {E.MODE_2024: 2024, E.MODE_2014: 2014}.get(ch.edition_mode)   # une édition par fiche (hors libre)
        for entry in ch.classes:
            entry["edition"] = sheet or E.item_edition(entry)
        self._migrate_background_choice()                # v54 : Hanté — compétences fixes devenues au choix
        if "Halphen" in ch.langues_liste:                 # coquille corrigée (v34) : langue des halfelins
            ch.langues_liste = ["Halfelin" if x == "Halphen" else x for x in ch.langues_liste]
        if ch.race in RACE_RENAMED and ch.race not in self.db.races:      # espèce retirée (doublon) -> remplaçante
            ch.race, sub = RACE_RENAMED[ch.race]
            ch.sous_race = sub or ch.sous_race
        for slot in self.asi_slots():                   # emplacements « don uniquement » (Humain variant, MJ)
            if slot.get("don_seul"):
                c = ch.ameliorations.setdefault(slot["id"], {"mode": "don", "don": "", "don_carac": ""})
                c["mode"] = "don"
                if slot.get("mj"):
                    c["don"] = slot["id"][3:]
        for e in ch.classes:                             # francisation : anciens noms VF/VO des sous-classes
            if e.get("sous_classe") in NAME_MIGRATIONS:
                e["sous_classe"] = NAME_MIGRATIONS[e["sous_classe"]]
        if any(x in NAME_MIGRATIONS for x in ch.langues_liste):
            ch.langues_liste = [NAME_MIGRATIONS.get(x, x) for x in ch.langues_liste]
        if ch.forme_active and not ch.forme_type:
            ch.forme_type = "sauvage"
        if ch.forme_active and self.form_creature(ch.forme_active) and ch.forme_pv <= 0 and not self.wild_shape_2024():
            ch.forme_pv = self.beast_hp_max(ch.forme_active)       # anciennes sauvegardes
        for name in self.db.skill_names:
            ch.competences.setdefault(name, {"maitrise": False, "expertise": False})
        for name in list(ch.competences):
            if not ch.competences[name].get("maitrise"):
                ch.competences[name]["expertise"] = False
        for ab in ABILITIES:
            ch.sauvegardes.setdefault(ab, False)
        ch.armure.setdefault("bouclier_nom", "")
        # Point Buy : une sauvegarde modifiée à la main ne doit jamais fausser le total de points
        ch.scores_achat = R.point_buy_normalize({ab: ch.scores_achat.get(ab, 8) for ab in ABILITIES})
        # styles de combat : on retire les choix devenus invalides (emplacement disparu, style non autorisé)
        valid = {sl["id"]: sl for sl in self.fighting_style_slots()}
        for sid in list(ch.styles_combat):
            name = ch.styles_combat[sid]
            ok = sid in valid and (name in self.model_names() if valid[sid]["kind"] == "modele"
                                   else name in self.db.styles_by_class.get(valid[sid]["classe"], {}))
            if not ok:
                del ch.styles_combat[sid]
        self.sanitize_class_options()                    # runes / options de tir : sous-classe et niveau
        self.ensure_granted_cantrips()                   # Arnaqueur arcanique : Main de mage d'office
        # style « Technique supérieure » remplacé : la manœuvre apprise disparaît (le dé suit, voir ci-dessous)
        if ch.technique_manoeuvre and (not self.superior_technique() or ch.technique_manoeuvre not in self.db.maneuvers):
            ch.technique_manoeuvre = ""
        # ressources de classe : jamais plus de dépenses que le total (rage, ki, sorcellerie)
        with self._same_state_batch():                   # v55 : lecture seule, calculée une fois (très coûteuse sinon)
            totals = {t["key"]: t["total"] for t in self.resource_trackers()}
            if self.has_breath():                                       # souffle : 1 / repos court (Fizban :
                totals["souffle"] = int((self.breath_weapon() or {}).get("utilisations") or 1)   # bonus de maîtrise)
        for key in list(ch.ressources_utilisees):
            if key == "morsure:bonus" and ch.race == "Dhampir":        # v63 : bonus en attente (Morsure vampirique)
                continue
            if key.startswith("wa:"):                                   # v53 : action d'arme utilisée (1 / repos)
                ch.ressources_utilisees[key] = min(1, int(ch.ressources_utilisees[key]))
                continue
            if key not in totals:
                del ch.ressources_utilisees[key]
            elif totals[key] is None:
                ch.ressources_utilisees[key] = 0                       # ressource illimitée
            else:
                ch.ressources_utilisees[key] = max(0, min(int(ch.ressources_utilisees[key]), totals[key]))
        # objets magiques : anciens objets « +1, +2 ou +3 » -> palier séparé (« Bouclier +2 »)
        for entry in ch.objets_magiques:
            if entry.get("nom") not in self.db.magic_items and "+1, +2 ou +3" in entry.get("nom", ""):
                tier = entry["nom"].replace("+1, +2 ou +3", "+{}".format(entry.get("bonus") or 1))
                if tier in self.db.magic_items:
                    entry["nom"], entry["bonus"] = tier, 0
        if ch.forme_active and (not self.form_creature(ch.forme_active) or
                                (ch.forme_type == "sauvage" and self.class_level("Druide") < 2)):
            ch.forme_active, ch.forme_type, ch.forme_pv = "", "", 0
        # objets magiques : structure, harmonisation limitée aux objets qui l'exigent et au maximum autorisé
        from .edition_import import REMOVED_MAGIC_ITEMS     # v54 : objets retirés du catalogue
        ch.objets_magiques = [e for e in ch.objets_magiques if e.get("nom") not in REMOVED_MAGIC_ITEMS]
        for entry in ch.objets_magiques:
            entry.setdefault("bonus", 0)
            entry.setdefault("equipe", True)
            entry.setdefault("harmonise", False)
            item = self.magic_item(entry["nom"])
            if not item or not item["lien"]:
                entry["harmonise"] = False
        self.purge_natural_attacks()                     # v41 : « Mains nues » n'est pas un objet d'inventaire
        self.split_vecna()
        self.adopt_wielded()                             # v77 : bâtons magiques… maniés comme des armes
        self.sync_equipment_slots()                      # v31 : une case du mannequin par objet porté
        self.sync_magic_gear()                           # v45 : armes / armures magiques liées aux cases
        if self.sync_attunement():                       # v53 : objet lié équipé = harmonisé
            self.sync_magic_gear()
        self.sync_quick_slots()                          # v53 : emplacements rapides (potions, parchemins)
        over = self.attuned_count() - self.attunement_limit()
        for entry in reversed(ch.objets_magiques):
            if over <= 0:
                break
            if entry["harmonise"]:
                entry["harmonise"] = False
                over -= 1
        self.migrate_manifestations()                    # v37 : « Etreinte de Hadar » -> « Étreinte de Hadar »
        ch.manifestations = [m for i, m in enumerate(ch.manifestations)
                             if m in self.db.manifestations and m not in ch.manifestations[:i]]
        self.sanitize_ritual_book()                      # v37 : Livre des secrets anciens (rituels valides)
        if ch.armure.get("nom") not in self.db.armors:
            ch.armure["nom"] = "Aucune armure"
        for c in ch.classes:
            c["niveau"] = max(1, min(R.MAX_LEVEL, int(c["niveau"])))
        while ch.niveau_total > R.MAX_LEVEL and ch.classes:
            big = max(ch.classes, key=lambda c: c["niveau"])
            big["niveau"] -= 1
        with self._same_state_batch():                   # vitesse : lecture seule, avant les écritures qui suivent
            hp, slots, (n, _) = self.hp_max(), self.spell_slots(), self.pact()
        if ch.pv_actuels < 0 or ch.pv_actuels > hp:
            ch.pv_actuels = hp
        for i in range(9):
            ch.emplacements_utilises[i] = max(0, min(ch.emplacements_utilises[i], slots[i]))
        ch.pacte_utilises = max(0, min(ch.pacte_utilises, n))
        if not isinstance(ch.menagerie, list):
            ch.menagerie = []
        self.menagerie_sync()                            # Esprit du feu sauvage d'office, entrées caduques retirées
        self.sync_game_item()                            # v53 : jeu choisi (Boîte de jeux) dans le sac
        with self._same_state_batch():                   # v55 : lecture seule — modificateurs calculés une fois
            tops = [self.entity_sheet(m)["pv_max"] for m in ch.menagerie]
        for m, top in zip(ch.menagerie, tops):           # PV des entités : bornés par leur maximum (mise à l'échelle)
            m["pv"] = top if m.get("pv") is None else max(0, min(int(m["pv"]), top))

    # ==================================================================================
    # Niveau, expérience, classes
    # ==================================================================================
    @property
    def total_level(self) -> int:
        return max(1, self.ch.niveau_total)

    @property
    def prof(self) -> int:
        return R.proficiency_bonus(self.total_level)

    def level_from_xp(self) -> int:
        xp = self.ch.experience
        return max(i + 1 for i, t in enumerate(R.XP_THRESHOLDS) if xp >= t)

    def class_level(self, name: str) -> int:
        c = self.ch.find_class(name)
        return c["niveau"] if c else 0

    def active_subclass(self, entry: dict) -> str:
        """Sous-classe effective (vide si le niveau requis n'est pas atteint)."""
        need = self.subclass_level(entry["nom"])
        return entry.get("sous_classe", "") if entry["niveau"] >= need else ""

    # ---- commandes -------------------------------------------------------------------
    def _level_up_heal(self, total_before: int) -> None:
        """Après une montée de niveau, les PV actuels se calent sur les nouveaux PV maximums (aucun calcul manuel)."""
        if self.ch.niveau_total > total_before:
            if self.ch.pv_mode == "jets":
                self.ensure_hp_rolls()
            self.ch.pv_actuels = self.hp_max()

    def set_class_level(self, idx: int, level: int) -> None:
        before = self.ch.niveau_total
        others = before - self.ch.classes[idx]["niveau"]
        self.ch.classes[idx]["niveau"] = max(1, min(level, R.MAX_LEVEL - others))
        self.normalize()
        self._level_up_heal(before)

    def set_total_level(self, target: int, active_idx: int = 0) -> None:
        """Modifie le niveau global en ajustant d'abord la classe active, puis les autres."""
        cls = self.ch.classes
        before = self.ch.niveau_total
        target = max(len(cls), min(R.MAX_LEVEL, target))
        delta = target - before
        order = [active_idx] + [i for i in range(len(cls) - 1, -1, -1) if i != active_idx]
        for i in order:
            if delta == 0:
                break
            if delta > 0:
                cls[i]["niveau"] += delta
                delta = 0
            else:
                take = min(-delta, cls[i]["niveau"] - 1)
                cls[i]["niveau"] -= take
                delta += take
        self.normalize()
        self._level_up_heal(before)

    def add_class(self, name: str) -> bool:
        if name not in self.db.classes or self.ch.find_class(name) or self.ch.niveau_total >= R.MAX_LEVEL:
            return False
        before = self.ch.niveau_total
        self.ch.multiclassage = True                   # ajouter une classe = multiclassage (l'interface le verrouille)
        self.ch.classes.append({"nom": name, "niveau": 1, "sous_classe": "", "pv_jets": []})
        self.normalize()
        self._level_up_heal(before)
        return True

    def remove_class(self, idx: int) -> bool:
        if len(self.ch.classes) <= 1 or not 0 <= idx < len(self.ch.classes):
            return False
        removed = self.ch.classes.pop(idx)
        self.purge_class(removed["nom"])
        self.normalize()
        return True

    def change_class(self, idx: int, name: str) -> bool:
        """Remplace la classe située à l'index `idx` (sous-classe, tirages de PV et sorts réinitialisés)."""
        if name not in self.db.classes or self.ch.find_class(name) or not 0 <= idx < len(self.ch.classes):
            return False
        old = self.ch.classes[idx]["nom"]
        self.ch.classes[idx].update({"nom": name, "sous_classe": "", "pv_jets": []})
        self.purge_class(old)
        if idx == 0:
            self.apply_default_saves()
        self.normalize()
        return True

    def purge_class(self, old: str) -> None:
        """
        Retire les spécificités d'une classe quittée (changement ou retrait) pour éviter toute superposition :
        sorts et concentration de cette classe, états de classe (Rage, Chant de la lame…), ressources dépensées,
        forme sauvage, manifestations et pacte (Occultiste), ascendance (Ensorceleur), emplacements dépensés,
        sorts mineurs de combat devenus inaccessibles, réaction du round.
        """
        ch = self.ch
        lost = {s["nom"] for s in ch.sorts.pop(old, [])}
        if ch.concentration and ch.concentration in lost:
            self.break_concentration()
        key = norm(old)
        class_fx = {k for k, e in FX.EFFECTS.items() if key in norm(e.get("source", ""))}
        ch.effets_actifs = [k for k in ch.effets_actifs if k not in class_fx]
        ch.effets_retires = [k for k in ch.effets_retires if k not in class_fx]
        ch.emplacements_utilises = [0] * 9          # la table d'emplacements change : on repart d'une table neuve
        ch.pacte_utilises = 0
        ch.reaction_utilisee = ""
        if old == "Druide" and ch.forme_type == "sauvage":
            ch.forme_active, ch.forme_type, ch.forme_pv = "", "", 0
        if old == "Occultiste":
            ch.manifestations, ch.pacte = [], ""
        if old == "Ensorceleur":
            ch.ascendance_ensorceleur = ""
        self.normalize()                             # ressources et styles devenus invalides : retirés ici
        keep = set(self.available_cantrips())
        for c in ch.sorts_mineurs:
            if c.get("nom") and c["nom"] not in keep:
                c["nom"] = ""

    def set_multiclass(self, enabled: bool) -> list[str]:
        """Active / désactive l'option Multiclassage. Désactivée : seule la classe principale est conservée
        (les classes secondaires et leurs capacités sont retirées). Renvoie les classes retirées."""
        self.ch.multiclassage = bool(enabled)
        removed = []
        if not enabled:
            while len(self.ch.classes) > 1:
                removed.append(self.ch.classes[-1]["nom"])
                self.remove_class(len(self.ch.classes) - 1)
        self.normalize()
        return removed

    # ==================================================================================
    # Caractéristiques
    # ==================================================================================
    def base_score(self, ab: str) -> int:
        ch = self.ch
        if ch.methode == "achat":
            return ch.scores_achat.get(ab, 8)
        if ch.methode == "manuel":
            return ch.scores_manuel.get(ab, 10)
        idx = ch.des_affectation.get(ab, -1)
        if 0 <= idx < len(ch.des_tirages):
            return ch.des_tirages[idx]["total"]
        return 10

    def buy_step(self, ability: str, delta: int) -> bool:
        """Point Buy : monte/baisse une valeur d'un cran. Retourne False si le mouvement est interdit."""
        new = R.point_buy_step(self.ch.scores_achat, ability, delta)
        if new == self.ch.scores_achat:
            return False
        self.ch.scores_achat = new
        return True

    def reset_scores(self) -> None:
        """Réinitialise la méthode active : Point Buy -> 8 partout (27 points restants), saisie manuelle -> 10 partout."""
        if self.ch.methode == "manuel":
            self.ch.scores_manuel = {ab: 10 for ab in ABILITIES}
        else:
            self.ch.scores_achat = {ab: R.POINT_BUY_MIN for ab in ABILITIES}

    @memo
    def race_rule(self) -> dict:
        """
        Règle de bonus de caractéristiques de la race (champ « caracteristiques » de Races.json) :
        {'fixe': {carac: bonus}, 'libres': [bonus...], 'alternative': [..] ou [], 'libre_regle': bool}.
        """
        ch = self.ch
        bg_abilities = self.background_abilities()
        if bg_abilities:                                  # 2024 : bonus de l'historique, sur ses 3 caractéristiques
            return {"fixe": {}, "libres": [1, 1, 1] if ch.bonus_alt else [2, 1], "alternative": [1, 1, 1],
                    "libre_regle": True, "choix": bg_abilities, "origine": "historique"}
        info = self.db.race_ability_rule(ch.race)
        if ch.regle_libre or not info:
            return {"fixe": {}, "libres": [1, 1, 1] if ch.bonus_alt else [2, 1], "alternative": [1, 1, 1],
                    "libre_regle": True}
        libres = list(info["alternative"]) if ch.bonus_alt and info["alternative"] else list(info["libres"])
        return {"fixe": dict(info["fixe"]), "libres": libres, "alternative": list(info["alternative"]),
                "libre_regle": False}

    def _acquis(self) -> dict:
        acq = self.ch.race_acquis if isinstance(self.ch.race_acquis, dict) else {}
        for k in ("langues", "langues_texte", "competences"):
            acq.setdefault(k, [])
        self.ch.race_acquis = acq
        return acq

    def apply_race_languages(self) -> None:
        """Ajoute les langues de la race (Races.json) : celles de Langues.json sont cochées, les autres notées.
        Seules les langues réellement ajoutées sont mémorisées (retirées si l'on change de race)."""
        known = {norm(n): n for n in self.db.language_names()}
        acq = self._acquis()
        extras = []
        langs = list(self.db.race_languages(self.ch.race)) + list((self.subrace() or {}).get("langues", []))
        for lang in langs:
            key = norm(lang)
            if key in known:
                if known[key] not in self.ch.langues_liste:
                    self.ch.langues_liste.append(known[key])
                    acq["langues"].append(known[key])
            elif lang and "choix" not in key and lang not in self.ch.langues:
                extras.append(lang)
                acq["langues_texte"].append(lang)
        if extras:
            self.ch.langues = (self.ch.langues + ("; " if self.ch.langues else "") + "; ".join(extras)).strip()

    def purge_race_grants(self) -> dict:
        """
        Retire ce que l'ancienne race avait accordé : langues (sauf le Commun, langue de base) et compétences
        maîtrisées grâce à elle (sauf si l'historique les donne aussi). Sauvegardes anciennes sans suivi : on
        se fonde sur les données de la race quittée.
        """
        ch, acq = self.ch, self._acquis()
        langs, texts, skills = list(acq["langues"]), list(acq["langues_texte"]), list(acq["competences"])
        if not (langs or texts or skills) and ch.race:    # fiche sans suivi : on relit l'ancienne race
            known = {norm(n): n for n in self.db.language_names()}
            langs = [known[norm(x)] for x in self.db.race_languages(ch.race) if norm(x) in known]
            skills = self._race_skill_names()
        langs = [x for x in langs if norm(x) != "commun"]
        ch.langues_liste = [x for x in ch.langues_liste if x not in langs]
        if texts:
            parts = [p.strip() for p in ch.langues.split(";") if p.strip() and p.strip() not in texts]
            ch.langues = "; ".join(parts)
        background = set(ch.competences_historique)
        removed = []
        for sk in skills:
            if sk in background:
                continue
            entry = ch.competences.get(sk)
            if entry and entry.get("maitrise"):
                entry["maitrise"] = False
                entry["expertise"] = False
                removed.append(sk)
        ch.race_acquis = {"langues": [], "langues_texte": [], "competences": []}
        return {"langues": langs + texts, "competences": removed}

    def change_race(self, race: str) -> dict:
        """Changement de race : retrait des acquis de l'ancienne, remise à zéro des bonus, acquis de la nouvelle."""
        removed = self.purge_race_grants()
        ch = self.ch
        ch.race, ch.sous_race = race, ""
        ch.bonus_libres, ch.bonus_alt, ch.regle_libre = [], False, False
        self.normalize()
        self.apply_race_languages()
        self.apply_race_skills()
        self.normalize()
        return removed

    def subrace(self) -> Optional[dict]:
        for s in self.db.subraces_of(self.ch.race):
            if s["nom"] == self.ch.sous_race:
                return s
        return None

    @memo
    def race_bonus(self) -> dict[str, int]:
        out = {ab: 0 for ab in ABILITIES}
        rule = self.race_rule()
        for ab, v in rule["fixe"].items():
            if ab in out:
                out[ab] += v
        sub = self.subrace()
        if sub and not rule["libre_regle"]:
            for ab, v in sub.get("bonus", {}).items():
                if ab in out:
                    out[ab] += v
        used = set()
        allowed = set(rule.get("choix") or ABILITIES)
        for i, v in enumerate(rule["libres"]):          # bonus libres : caractéristiques toutes différentes
            pick = self.ch.bonus_libres[i] if i < len(self.ch.bonus_libres) else ""
            if pick in out and pick not in used and pick in allowed:
                out[pick] += v
                used.add(pick)
        return out

    @memo
    def asi_slots(self) -> list[dict]:
        """Emplacements d'amélioration de caractéristiques débloqués (un par capacité de classe)."""
        slots = []
        for e in self.ch.classes:
            cls = self.db.classes.get(e["nom"], {})
            for f in cls.get("capacites_classe", []):
                if R.is_asi_feature(f["nom"]) and f["niveau"] <= e["niveau"]:
                    slots.append({"id": f"{e['nom']}|{f['niveau']}", "classe": e["nom"], "niveau": f["niveau"],
                                  "label": f"{e['nom']} — niveau {f['niveau']}"})
        if self.race_grants_feat():                      # Humain variant : un don au niveau 1
            slots.insert(0, {"id": "race|don", "classe": "Race", "niveau": 1, "don_seul": True,
                             "label": "{} — don de départ".format(self.ch.race)})
        for name in self.ch.dons_mj:                     # dons accordés par le MJ, hors progression
            slots.append({"id": "mj|" + name, "classe": "MJ", "niveau": 0, "don_seul": True, "mj": True,
                          "label": "📜 Don accordé par le MJ"})
        return slots

    def race_grants_feat(self) -> bool:
        """Espèce qui accorde un don au choix (trait « Don » : Humain variant)."""
        return any(norm(c.get("nom", "")) == "don" for c in self.race_capacities())

    def add_gm_feat(self, name: str) -> bool:
        """Don accordé par le MJ : emplacement supplémentaire, don déjà choisi (bonus appliqués automatiquement)."""
        if name not in self.db.feats or name in self.ch.dons_mj:
            return False
        self.ch.dons_mj.append(name)
        self.ch.ameliorations["mj|" + name] = {"mode": "don", "don": name, "don_carac": "", "a1": "", "a2": ""}
        self.normalize()
        return True

    def remove_gm_feat(self, name: str) -> None:
        self.ch.dons_mj = [n for n in self.ch.dons_mj if n != name]
        self.ch.ameliorations.pop("mj|" + name, None)
        self.normalize()

    @memo
    def chosen_feats(self) -> list[str]:
        ids = {s["id"] for s in self.asi_slots()}
        origin = self.origin_feat()
        out = [origin] if origin else []                  # 2024 : don d'origine accordé par l'historique
        for sid, choice in self.ch.ameliorations.items():
            if sid in ids and choice.get("mode") == "don" and choice.get("don") in self.db.feats:
                out.append(choice["don"])
        return out

    FEAT_KEYS = {"initiative": "init", "vitesse": "vitesse", "pv_par_niveau": "pv_niveau",
                 "perception_passive": "pp"}

    def feat_effect(self, key: str) -> int:
        """Bonus d'un don : champ « effets » des données, sinon effet du registre (core/feat_effects.py)."""
        total = 0
        specs = dict(self.feat_specs())
        for f in dict.fromkeys(self.chosen_feats()):
            v = self.db.feats[f].get("effets", {}).get(key, 0)
            if not v:
                v = specs.get(f, {}).get(self.FEAT_KEYS.get(key, key), 0)
                v = self.prof if v == "prof" else v
            total += int(v or 0)
        return total

    def feat_choice_ability(self, choice: dict) -> str:
        """Caractéristique augmentée de +1 par un don (choix unique automatique, sinon choix du joueur)."""
        feat = self.db.feats.get(choice.get("don", ""))
        opts = self.feat_ability_options(choice.get("don", "")) if feat else []      # v52 : Résilient (2024)…
        if not opts:
            return ""
        if len(opts) == 1:
            return opts[0]
        return choice.get("don_carac", "") if choice.get("don_carac") in opts else opts[0]

    @memo
    def asi_bonus(self) -> dict[str, int]:
        out = {ab: 0 for ab in ABILITIES}
        valid = {s["id"] for s in self.asi_slots()}
        for sid, c in self.ch.ameliorations.items():
            if sid not in valid:
                continue
            mode = c.get("mode")
            if mode == "plus2" and c.get("a1") in out:
                out[c["a1"]] += 2
            elif mode == "plus1x2":
                for key in ("a1", "a2"):
                    if c.get(key) in out:
                        out[c[key]] += 1
            elif mode == "don":
                ab = self.feat_choice_ability(c)
                if ab in out:
                    out[ab] += 1
        return out

    def resilient_saves(self) -> set[str]:
        """Maîtrises de jets de sauvegarde accordées par les dons « Résistant / Résilient »."""
        out = self.feat_saves()                           # v52 : registre des dons (2014 et 2024)
        return out

    def _norm_names(self) -> tuple[dict, tuple]:
        """Noms des dons (forme normalisée -> premier nom) et des races normalisés, gardés sur la base tant que ses
        listes ne changent pas (feat_status est appelé pour chaque don du catalogue à chaque écran)."""
        db = self.db
        key = (id(db.feats), len(db.feats), id(db.races), len(db.races))
        got = db.__dict__.get("_norm_names")
        if got is None or got[0] != key:
            feats: dict[str, str] = {}
            for other in db.feats:
                feats.setdefault(norm(other), other)
            got = (key, feats, tuple(norm(rn) for rn in db.races))
            db.__dict__["_norm_names"] = got
        return got[1], got[2]

    def feat_status(self, name: str) -> tuple[str, str]:
        """
        Évalue le prérequis d'un don. Retourne (état, message) avec état « ok », « ko » (non rempli)
        ou « ? » (formulation non reconnue : à vérifier à la main).
        """
        feat = self.db.feats.get(name)
        text = (feat or {}).get("prerequis", "")
        n = norm(text)
        if not feat or n in ("", "aucun", "aucune"):
            return "ok", ""
        if is_prereq_2024(text):                         # v52 : « Niveau 4+, Force 13+ », Faveurs épiques (19+)…
            return self.feat_status_2024(text)
        ch = self.ch
        if "13 ou plus" in n or re.search(r"de \d+ ou plus", n):
            need = int(re.search(r"(\d+) ou plus", n).group(1))
            abs_ = [ab for ab in ABILITIES if norm(ab) in n]
            ok = any(self.score(ab) >= need for ab in abs_)
            return ("ok", "") if ok else ("ko", text)
        if "armures intermediaires" in n:
            return ("ok", "") if R.armor_proficient("intermédiaire", self.armor_proficiencies()) else ("ko", text)
        if "armures lourdes" in n:
            return ("ok", "") if R.armor_proficient("lourde", self.armor_proficiencies()) else ("ko", text)
        m = re.search(r"outils de (\w+)", n)
        if m:
            owned = " ".join(norm(t) for t in ch.outils) + " " + norm(
                self.db.backgrounds.get(ch.historique, {}).get("outil_maitrise", "") or "")
            return ("ok", "") if m.group(1) in owned else ("ko", text)
        if "lancer" in n and "sort" in n:
            return ("ok", "") if (self.casters() or self.pact()[0]) else ("ko", text)
        feats_n, races_n = self._norm_names()
        other = feats_n.get(n)
        if other is not None:
            return ("ok", "") if other in self.chosen_feats() else ("ko", text)
        race = norm(ch.race)
        small = ("halfelin", "gnome", "kobold", "gobelin")
        if "petite" in n and (race.startswith("nain") or any(race.startswith(x) for x in small)):
            return "ok", ""
        names = [norm(x) for x in re.split(r",| ou ", re.sub(r"\(.*?\)", "", text)) if x.strip()]
        known_races = [r for r in names if any(rn.startswith(r) or r.startswith(rn) for rn in races_n)]
        if known_races:
            return ("ok", "") if any(race.startswith(r) or r.startswith(race) for r in known_races) else ("ko", text)
        return "?", text

    @memo
    def score_parts(self, ab: str, own: bool = False) -> dict[str, int]:
        """Valeur d'une caractéristique et sa composition ; `own` : celle du personnage, même transformé."""
        ch = self.ch
        beast = None if own else self.wild_form()
        mental_too = self.ch.forme_type == "metamorphose"               # Métamorphose : les 6 caractéristiques
        if beast is not None and (mental_too or ab in ("Force", "Dextérité", "Constitution")):
            score = beast["carac"][R.ABBR[ab].upper()][0]                       # de la bête
            return {"base": score, "race": 0, "asi": 0, "divers": 0, "total": score, "champion": 0,
                    "sans_effets": score, "effets": 0, "effets_sources": [], "forme": beast["nom"],
                    "forme_type": self.ch.forme_type}
        base = self.base_score(ab)
        race = self.race_bonus()[ab]
        asi = self.asi_bonus()[ab]
        champion, cap = self.class_score_bonus(ab)       # Champion primitif, Corps et esprit (2024)
        cap = max(cap, self.feat_ability_cap(ab))         # v53 : Bénédiction de santé / compréhension (22)
        boon = self.epic_boon_bonus()[ab]                 # v52 : Faveur épique, +1 jusqu'à 30
        raw = min(base + race + asi - boon + champion, cap)
        if boon:
            raw = min(raw + boon, 30)
            cap = max(cap, raw)
        total = raw + ch.bonus_divers.get(ab, 0)
        fx_bonus, fx_floor, fx_src = self.ability_effects(ab)      # potions de force de géant, sorts...
        effective = max(min(total + fx_bonus, max(cap, total)), fx_floor)
        hammer = self.thunder_hammer() if ab == "Force" else ""   # v77 : +4, au-delà de 20 mais pas de 30
        if ab == "Sagesse" and self.wears_magic("orbe du voile"):   # +2, maximum relevé d'autant
            up = min(effective + 2, max(cap + 2, effective))
            effective, fx_src = up, list(fx_src) + ["Orbe du Voile"] if up > effective else fx_src
        if hammer and effective < 30:
            effective, fx_src = min(30, effective + 4), list(fx_src) + [hammer]
        return {"base": base, "race": race, "asi": asi, "divers": ch.bonus_divers.get(ab, 0),
                "total": effective, "champion": champion, "sans_effets": total,
                "effets": effective - total, "effets_sources": fx_src}

    def score(self, ab: str) -> int:
        return self.score_parts(ab)["total"]

    def mod(self, ab: str) -> int:
        return R.ability_modifier(self.score(ab))

    def mods(self) -> dict[str, int]:
        return {ab: self.mod(ab) for ab in ABILITIES}

    # ==================================================================================
    # Classes : aptitudes, ressources, maîtrises
    # ==================================================================================
    @memo
    def features(self, entry: dict) -> list[dict]:
        """Toutes les aptitudes (classe + sous-classe choisie) avec leur état de déblocage."""
        cls = self.db.classes.get(entry["nom"], {})
        out = []
        for f in cls.get("capacites_classe", []):
            out.append({"niveau": f["niveau"], "nom": f["nom"], "description": f["description"],
                        "source": entry["nom"], "sous_classe": False, "debloque": f["niveau"] <= entry["niveau"]})
        sub = self.db.subclass(entry["nom"], entry.get("sous_classe", ""))
        if sub:
            for f in sub["capacites"]:
                out.append({"niveau": f["niveau"], "nom": f["nom"], "description": f["description"],
                            "source": sub["nom"], "sous_classe": True, "debloque": f["niveau"] <= entry["niveau"]})
        out.sort(key=lambda f: (f["niveau"], f["sous_classe"], f["nom"]))
        return out

    @memo
    def unlocked_feature_names(self) -> list[str]:
        names = []
        for e in self.ch.classes:
            names += [norm(f["nom"]) for f in self.features(e) if f["debloque"]]
        return [n for n in names if not self.feature_replaced(n)]          # v52 : remplacées par Tasha

    @memo
    def has_feature(self, fragment: str) -> bool:
        frag = norm(fragment)
        return any(frag in n for n in self.unlocked_feature_names())

    def resources(self, entry: dict) -> list[tuple[str, str]]:
        row = self.table_row(entry["nom"], entry["niveau"])
        if row:                                              # 2024 : ressources lues dans la table de progression
            return [(RESOURCE_LABELS_2024.get(k, k.replace("_", " ").capitalize()), _fmt_cell(v))
                    for k, v in row.items() if k not in ("niveau", "bonus_de_maitrise", "capacites", "emplacements",
                                                         "sorts_prepares", "tours_de_magie") and v not in (None, "", "—", 0)]
        return R.class_resources(entry["nom"], entry["niveau"], self.mods(), self.prof)

    def first_class(self) -> str:
        return self.ch.classes[0]["nom"] if self.ch.classes else ""

    def _mc_profs(self, entry: dict) -> tuple[list, list]:
        """Maîtrises gagnées en ajoutant cette classe (multiclassage), selon l'édition de la classe (v53 : 2024)."""
        if self.class_edition(entry) == 2024 and entry["nom"] in R.MULTICLASS_PROFS_2024:
            return R.MULTICLASS_PROFS_2024[entry["nom"]]
        return R.MULTICLASS_PROFS.get(entry["nom"], ([], []))

    def armor_proficiencies(self) -> list[str]:
        return list(self._armor_profs())                 # v55 : copie (la valeur est mémorisée pendant un lot)

    @memo
    def _armor_profs(self) -> list[str]:
        out = []
        for i, e in enumerate(self.ch.classes):
            out += self.db.start_info(e["nom"])["armures"] if i == 0 else self._mc_profs(e)[0]
        sub = self.subrace()
        if sub and "montagnes" in norm(sub["nom"]):
            out += ["Armures légères", "Armures intermédiaires"]
        return self._clean_profs(out + self.extra_armor_profs())   # v43 : sous-classes (Domaine de la Guerre…)

    @staticmethod
    def _clean_profs(items: list[str]) -> list[str]:
        """v54 : maîtrises sans doublon (multiclassage) et sans « Aucune » dès qu'une autre classe en apporte."""
        out = list(dict.fromkeys(x for x in items if x))
        rest = [x for x in out if norm(x) not in ("aucune", "aucun", "-")]
        return rest if rest else out

    def weapon_proficiencies(self) -> list[str]:
        return list(self._weapon_profs())                # v55 : copie (la valeur est mémorisée pendant un lot)

    @memo
    def _weapon_profs(self) -> list[str]:
        out = []
        for i, e in enumerate(self.ch.classes):
            out += self.db.start_info(e["nom"])["armes"] if i == 0 else self._mc_profs(e)[1]
        return self._clean_profs(out + self.racial_weapon_proficiencies() + self.extra_weapon_profs() +
                                 self.trance_picks()[1] + self.kensei_weapons() +   # v53 : armes de kensei maîtrisées
                                 (["Armes courantes", "Armes de guerre"] if "transformation_tenser" in self.ch.effets_actifs else []))

    # ==================================================================================
    # Compétences et sauvegardes
    # ==================================================================================
    def default_saves(self) -> list[str]:
        return self.db.start_info(self.first_class())["sauvegardes"] if self.ch.classes else []

    def apply_default_saves(self) -> None:
        defaults = set(self.default_saves())
        for ab in ABILITIES:
            self.ch.sauvegardes[ab] = ab in defaults

    @memo
    def save_rows(self) -> list[dict]:
        rows = []
        aura = self.own_save_aura()
        res = self.resilient_saves() | self.auto_save_profs() | self.subclass_save_profs()   # v52 : Esprit fuyant…
        items = self.magic_item_bonuses()["js"]
        polymorph = self.ch.forme_type == "metamorphose" and bool(self.ch.forme_active)
        form_saves = self.form_saves() if polymorph else {}   # v54 : JS maîtrisés du dragon (statblock)
        for ab in ABILITIES:
            prof = (self.ch.sauvegardes.get(ab, False) or ab in res or ab in ("Force", "Constitution") and
                    "transformation_tenser" in self.ch.effets_actifs) and not polymorph
            fx = self.save_mods(ab)
            value = self.mod(ab) + (self.prof if prof else 0) + aura + items + fx["bonus"]
            detail = [(R.mod_label(ab), "{:+d}".format(self.mod(ab)))]
            if prof:
                detail.append(("Maîtrise", "{:+d}".format(self.prof)))
            if ab in form_saves and form_saves[ab] > self.mod(ab):
                prof = True
                value += form_saves[ab] - self.mod(ab)
                detail.append(("Maîtrise ({})".format(self.ch.forme_active), "{:+d}".format(
                    form_saves[ab] - self.mod(ab))))
            if aura:
                detail.append(("Aura de protection", "{:+d}".format(aura)))
            if items:
                detail.append(("Objets magiques", "{:+d}".format(items)))
            if ab == "Constitution" and self.concentration_advantage():
                detail.append(("Esprit occulte : avantage pour maintenir la concentration", "▲"))
            rows.append({"carac": ab, "maitrise": prof, "bonus": value, "auto": ab in res, "des": fx["des"],
                         "etat": M.adv_state(fx), "avantage": fx["avantage"], "desavantage": fx["desavantage"],
                         "echec": fx["echec"], "detail": detail + fx["detail"]})
        return rows

    @memo
    def skill_rows(self) -> list[dict]:
        jack = self.has_feature("touche-a-tout")
        remarkable = self.has_feature("athlete remarquable")
        beast_skills = self.beast_skills()
        envoy = self._sub_level("Guerrier", "dragon pourpre") >= 7   # v81 : Émissaire royal (maîtrise doublée)
        courtier = self._sub_level("Guerrier", "samourai") >= 7 and self.sheet_edition != 2024   # Courtisan élégant
        feat_prof, feat_exp = self.feat_skill_grants()   # v52 : Doué, Expert, Observateur, Faveur de compétence…
        granted_skills = self.invocation_skills() | feat_prof | self.class_skill_grants() | self.subclass_skill_grants() | \
            self.build_skill_grants() | self.race_skill_grants() | set(self.trance_picks()[0]) | \
            self.class_passive_skills()                  # v53 : choix de sous-classe, d'espèce ; passifs
        rows = []
        for s in self.db.skills:
            name, ab = s["nom"], s["carac"]
            st = self.ch.competences.get(name, {})
            prof = bool(st.get("maitrise")) or name in granted_skills     # Présence captivante (manifestation)
            exp = (bool(st.get("expertise")) or name in feat_exp or name == "Persuasion" and envoy or
                   M.BS.skill_key(name) in self.ch.effets_actifs) and prof   # v62 : Amélioration de compétences
            half, up = False, False
            if not prof:
                if jack:
                    half = True
                elif remarkable and ab in ("Force", "Dextérité", "Constitution"):
                    half, up = True, True
            if self.ch.forme_type == "metamorphose" and self.ch.forme_active:   # maîtrises de la bête seulement
                prof = exp = half = up = False
            base = R.skill_bonus(self.mod(ab), self.prof, prof, exp, half, up)
            beast_bonus = beast_skills.get(norm(name))
            use_beast = beast_bonus is not None and (beast_bonus > base or self.ch.forme_type == "metamorphose")
            if use_beast:
                base = beast_bonus
            fx = self.check_mods(ab, name)
            detail = [(R.mod_label(ab), "{:+d}".format(self.mod(ab)))]
            if use_beast:
                detail = [("Compétence de la bête ({})".format(self.ch.forme_active), "{:+d}".format(base))]
            elif base != self.mod(ab):
                detail.append(("Expertise" if exp else "Maîtrise" if prof else "Demi-maîtrise",
                               "{:+d}".format(base - self.mod(ab))))
            if courtier and name == "Persuasion" and self.ch.forme_type != "metamorphose":
                base += self.mod("Sagesse")
                detail.append(("Courtisan élégant (Sagesse)", "{:+d}".format(self.mod("Sagesse"))))
            rows.append({"nom": name, "carac": ab, "maitrise": prof, "expertise": exp, "bonus": base + fx["bonus"],
                         "historique": name in self.ch.competences_historique, "des": fx["des"],
                         "etat": M.adv_state(fx), "avantage": fx["avantage"], "desavantage": fx["desavantage"],
                         "echec": fx["echec"], "detail": detail + fx["detail"]})
        return rows

    def skill_bonus(self, name: str) -> int:
        return next((r["bonus"] for r in self.skill_rows() if r["nom"] == name), 0)

    def passive_perception(self) -> int:
        """10 + Perception (+5 avec avantage, -5 avec désavantage — PHB)."""
        return self.passive_skill("Perception") + self.feat_effect("perception_passive")

    def passive_skill(self, skill: str) -> int:
        """v53 : valeur passive d'une compétence (Perception, Investigation, Perspicacité) — 10 + bonus ± 5."""
        row = next((r for r in self.skill_rows() if r["nom"] == skill), {"bonus": 0, "etat": ""})
        adv = 5 if row["etat"] == "avantage" else -5 if row["etat"] in ("désavantage", "échec") else 0
        return 10 + row["bonus"] + adv

    def jump_distances(self) -> dict:
        """v53 : saut en longueur (Force en × 30 cm, moitié sans élan) et en hauteur (90 cm + mod. de Force × 30 cm)."""
        force, mod = self.score("Force"), self.mod("Force")
        long_ = force * 0.3
        high = max(0.0, 0.9 + mod * 0.3)
        return {"longueur": long_, "longueur_sur_place": long_ / 2, "hauteur": high, "hauteur_sur_place": high / 2}

    def class_skill_status(self) -> dict:
        """Compétences de classe : liste de choix, nombre autorisé, nombre coché (hors historique)."""
        info = self.db.start_info(self.first_class()) if self.ch.classes else {"competences": [], "nb_competences": 0}
        fixed = set(self.ch.competences_historique) | set(self._acquis().get("competences", [])) | \
            self.other_skill_grants()                    # v53 : espèce ; v54 : dons, choix d'espèce, aptitudes
        picked = [n for n, st in self.ch.competences.items() if st.get("maitrise") and n not in fixed]
        return {"options": info["competences"], "nombre": info["nb_competences"], "choisies": picked}

    def other_skill_grants(self) -> set[str]:
        """v54 : compétences maîtrisées par une autre source que les cases cochées (dons, choix d'espèce ou
        d'historique, aptitudes de classe, manifestations) : les recocher ne compte pas comme un choix."""
        return self.feat_skill_grants()[0] | self.race_skill_grants() | self.class_skill_grants() | \
            self.subclass_skill_grants() | self.build_skill_grants() | self.invocation_skills()

    def off_list_skills(self) -> list[str]:
        """v52 : compétences maîtrisées hors de la liste de la classe (l'historique ne compte pas ; les choix libres
        de l'espèce — Demi-elfe, Humain variant… — en autorisent autant)."""
        st = self.class_skill_status()
        off = [n for n in st["choisies"] if n not in st["options"]]
        for _cls, n, opts in self.multiclass_skill_picks():   # v53 : compétence de la classe ajoutée
            for sk in [x for x in off if x in opts][:n]:
                off.remove(sk)
        free = int(self.race_skill_picks() or 0)
        return off[free:] if len(off) > free else []

    def skill_choice_errors(self) -> list[str]:
        """Messages d'erreur des compétences de classe (création, montée de niveau)."""
        st, out = self.class_skill_status(), []
        cls = self.first_class()
        for n in self.off_list_skills():
            out.append("{} ne fait pas partie des compétences de {}.".format(n, cls))
        extra = len(st["choisies"]) - st["nombre"] - (int(self.race_skill_picks() or 0)
                                                      if hasattr(self, "race_skill_picks") else 0) - \
            sum(n for _, n, _o in self.multiclass_skill_picks())
        if extra > 0:
            out.append("Trop de compétences cochées : {} de trop.".format(extra))
        return out

    def _migrate_background_choice(self) -> None:
        """Ancienne fiche dont l'historique donnait des compétences fixes devenues au choix (Hanté : Arcanes et
        Survie) : ces compétences deviennent le choix, rien n'est perdu."""
        ch = self.ch
        bg = self.db.backgrounds.get(ch.historique) or {}
        c, key = bg.get("competences_choix"), "historique:competences"
        if not c or (ch.options_classe or {}).get(key):
            return
        fixed = {bg.get("competence_1"), bg.get("competence_2")}
        old = [s for s in ch.competences_historique if s in c["options"] and s not in fixed][:c["n"]]
        if old:
            ch.options_classe = dict(ch.options_classe or {}, **{key: old})
            ch.competences_historique = [s for s in ch.competences_historique if s not in old]
            for s in old:                                # accordées par le choix, plus par une case cochée
                ch.competences[s] = {"maitrise": False, "expertise": bool(ch.competences.get(s, {}).get("expertise"))}

    def apply_background(self) -> None:
        """Applique les compétences de l'historique (et retire celles de l'ancien historique)."""
        bg = self.db.backgrounds.get(self.ch.historique)
        new = []
        if bg:
            for key in ("competence_1", "competence_2"):
                if bg.get(key):
                    new.append(self.db.canonical_skill(bg[key]))
        for s in self.ch.competences_historique:
            if s not in new and s in self.ch.competences:
                self.ch.competences[s] = {"maitrise": False, "expertise": False}
        for s in new:
            self.ch.competences.setdefault(s, {"maitrise": False, "expertise": False})["maitrise"] = True
        self.ch.competences_historique = new

    # ==================================================================================
    # Race
    # ==================================================================================
    def race_traits(self) -> list[dict]:
        race = self.db.races.get(self.ch.race)
        out = [{"nom": c["nom"], "description": c["description"]} for c in (race or {}).get("capacites", [])]
        sub = self.subrace()
        if sub and sub.get("capacites"):                 # sous-espèce décrite trait par trait (Haut-elfe…)
            out += [{"nom": "{} ({})".format(c["nom"], sub["nom"]), "description": c["description"]}
                    for c in sub["capacites"]]
        elif sub:
            out.append({"nom": f"Sous-race : {sub['nom']}", "description": sub.get("description", "")})
        return out

    def race_capacities(self) -> list[dict]:
        """Traits bruts de l'espèce + ceux de la sous-espèce choisie (sorts, effets innés, maîtrises)."""
        race = self.db.races.get(self.ch.race) or {}
        sub = self.subrace() or {}
        caps = self.race_choice_traits(list(race.get("capacites", [])) + list(sub.get("capacites", [])))
        return [self._italic_cantrips(c) for c in caps]   # v53 : lignées 2024, sorts mineurs sans italique

    def _italic_cantrips(self, cap: dict) -> dict:
        """« Vous connaissez le tour de magie Lumière » (sans italique) : le sort est repéré et mis en italique pour
        être lu comme un sort racial."""
        desc = cap.get("description", "") or ""
        alias = {"vision de l'invisible": "Voir l'invisible"}
        late = re.search(r"(?:pouvez aussi|pouvez egalement) lancer (?:une fois )?(?:le sort )?([^*.;]+?) "
                         r"(?:grace a|avec ce trait|avec lui)", norm(desc))
        if late and "*" not in late.group(1):            # « À partir du niveau 3, vous pouvez aussi lancer X »
            raw = late.group(1).strip()
            spell = self.db.find_spell_fuzzy(alias.get(raw, raw))
            if spell:
                i = norm(desc).find(raw)
                desc = desc[:i] + "*{}*".format(spell["nom"]) + desc[i + len(raw):]
                cap = dict(cap, description=desc)
        m = re.search(r"[Vv]ous connaissez (?:le|les) (?:tours? de magie|sorts? mineurs?) ([^.;(]+)", desc)
        if not m or "*" in m.group(1):
            return cap
        names = [x.strip() for x in re.split(r",| et ", m.group(1)) if x.strip()]
        found = [n for n in names if self.db.find_spell_fuzzy(n)]
        if not found:
            return cap
        text = desc[:m.start(1)] + " et ".join("*{}*".format(n) for n in found) + desc[m.end(1):]
        return dict(cap, description=text)

    def racial_weapon_proficiencies(self) -> list[str]:
        """Maîtrises d'armes raciales (« Entraînement aux armes elfiques / drow », « Maîtrise d'armes ») :
        chaque arme citée dans le trait devient une maîtrise."""
        out = []
        for c in self.race_capacities():
            n = norm(c.get("nom", ""))
            if ("armes" in n or "combat" in n) and ("entrainement" in n or "maitrise" in n):
                text = re.sub(r"^.*?(maitrise|maitrisez)\s+", "", norm(c["description"]))
                for item in re.split(r",|;|\bet\b", text):
                    item = re.sub(r"^\s*((de|des|du|la|le|les)\s+|[ld]')+", "", item).strip(" .")
                    if not item:
                        continue
                    parts = [x.strip() for x in item.split("/")]       # « épées courtes/longues »
                    head = parts[0].split()[0] if parts[0].split() else ""
                    out += [parts[0]] + [x if " " in x or not head else "{} {}".format(head, x) for x in parts[1:]]
        return out

    def _race_skill_names(self) -> list[str]:
        """Compétences acquises d'office par les traits de l'espèce (« Sens aiguisés » : Perception) — v52 : même
        lecture que les compétences au choix (core.missing.race_skill_rule)."""
        from .missing import race_skill_rule
        out = []
        for c in self.race_capacities():
            out += race_skill_rule(c.get("description", ""), self.db.skill_names)[1]
        return list(dict.fromkeys(out))

    def apply_race_skills(self) -> list[str]:
        """Compétences raciales explicites cochées au choix de l'espèce (mémorisées pour un retrait ultérieur)."""
        added = []
        acq = self._acquis()
        for skill in self._race_skill_names():
            entry = self.ch.competences.setdefault(skill, {"maitrise": False, "expertise": False})
            if not entry.get("maitrise"):
                entry["maitrise"] = True
                added.append(skill)
                acq["competences"].append(skill)
        return added

    def speed(self) -> float:
        """Vitesse de marche en mètres."""
        return self.speed_terms()[0]

    def speed_terms(self) -> tuple[float, list[tuple[str, str]]]:
        """v53 — vitesse de marche et son détail : (total, [(source, « +3 m » / « 9 m » / « ×2 »)])."""
        terms: list[tuple[str, str]] = []
        base = float(self.db.speeds.get(self.ch.race, 9))
        terms.append(("Espèce : " + (self.ch.race or "—"), _m(base)))
        sub = self.subrace()
        if sub and "vitesse" in sub:
            base = float(sub["vitesse"])
            terms.append(("Sous-espèce : " + sub.get("nom", ""), _m(base)))
        specs = dict(self.feat_specs())
        for f in dict.fromkeys(self.chosen_feats()):     # même calcul que feat_effect("vitesse"), don par don
            v = self.db.feats[f].get("effets", {}).get("vitesse", 0) or \
                specs.get(f, {}).get(self.FEAT_KEYS.get("vitesse", "vitesse"), 0)
            v = self.prof if v == "prof" else float(v or 0)
            if v:
                base += v
                terms.append(("Don : " + f, _m_plus(v)))
        armor = self.db.armors.get(self.ch.armure.get("nom", ""), {})
        heavy = armor.get("categorie") == "lourde"
        if self.class_level("Barbare") >= 5 and not heavy:
            base += 3
            terms.append(("Barbare : Déplacement rapide", "+3 m"))
        cls = self.class_speed_bonus(armor.get("categorie", "aucune"))      # v52 : Nomade (Rôdeur 2024)
        if cls:
            base += cls
            terms.append(("Capacité de classe (Nomade / Vagabond)", _m_plus(cls)))
        if self.armor_model_base() == "Infiltré" and self.arcane_armor_active():
            base += 1.5                                      # Pas motorisés (armure arcanique « Infiltré »)
            terms.append(("Armure arcanique : Pas motorisés", "+1,5 m"))
        monk = self.class_level("Moine")
        if monk >= 2 and armor.get("categorie", "aucune") == "aucune" and not self.ch.armure.get("bouclier"):
            v = 3 if monk < 6 else 4.5 if monk < 10 else 6 if monk < 14 else 7.5 if monk < 18 else 9
            base += v
            terms.append(("Moine : Mouvement sans armure", _m_plus(v)))
        floor = self.passive_speed_min()                     # v53 : Bottes de sept lieues (9 m au moins)
        if floor > base:
            base = floor
            src = next((lab for lab, sp in self.passive_entries() if sp.get("vitesse_min", 0) == floor), "")
            terms.append((src.split(" : ", 1)[-1] + " (minimum)", _m(floor)))
        beast = self.wild_form()
        if beast is not None:                                # Forme sauvage : vitesse de marche de la bête
            pace = [float(x.replace(",", ".")) for x in re.findall(r"(\d+(?:[,.]\d+)?)\s*m\b", beast["vitesse"])]
            base = (max(pace) if getattr(self, "_best_pace", False) else pace[0]) if pace else base
            terms.append(("Forme sauvage : " + beast.get("nom", ""), _m(base)))
        fx = self.effect_mods()                              # effets actifs (Hâte ×2, Entravé 0, Grande foulée +3 m...)
        for label, m in self.modifier_sources():
            if m.get("vitesse_bonus"):
                terms.append((label, _m_plus(float(m["vitesse_bonus"]))))
            if "vitesse_mult" in m and float(m["vitesse_mult"]) != 1:
                terms.append((label, "×{:g}".format(float(m["vitesse_mult"]))))
        total = max(0.0, (base + fx["vitesse_bonus"]) * fx["vitesse_mult"])
        enc = self.encumbrance()                             # v54 : surcharge (toujours appliquée)
        if enc["etat"] == "surcharge":
            cap = 0.0 if enc["poids"] > 2 * enc["capacite"] else 1.5
            if total > cap:
                total = cap
                terms.append(("Surcharge ({} kg pour {} kg de capacité)".format(
                    R.fmt_meters(round(enc["poids"], 1)), R.fmt_meters(enc["capacite"])), _m(cap)))
        return total, terms

    def speed_text(self) -> str:
        """Vitesse en mètres ET en cases de 1,50 m : « 9 m (6 cases) »."""
        return R.fmt_speed(self.speed())

    def shield_bonus(self) -> int:
        a = self.ch.armure
        if not a.get("bouclier"):
            return 0
        sh = self.db.shields.get(a.get("bouclier_nom", "")) or self.db.shield
        return int(sh.get("bonus_ca", 2)) + int(a.get("bonus_bouclier", 0))

    # ==================================================================================
    # Points de vie
    # ==================================================================================
    def _hp_bonus_per_level(self, entry: dict) -> int:
        bonus = self.feat_effect("pv_par_niveau")
        sub = self.subrace()
        if sub:
            bonus += int(sub.get("pv_par_niveau", 0))
        race = self.db.races.get(self.ch.race, {})
        if any("+1 pv par niveau" in norm(c.get("description", "")) or norm(c.get("nom", "")) == "tenacite naine"
               for c in race.get("capacites", [])):
            bonus += 1                                      # « Ténacité naine » : nain des collines, v58 nain 2024
        if entry["nom"] == "Ensorceleur" and "draconique" in norm(self.active_subclass(entry)):
            bonus += 1
        return bonus

    @staticmethod
    def _roll_index(class_idx: int, level: int) -> int:
        return level - 2 if class_idx == 0 else level - 1

    @memo
    def hp_breakdown(self) -> list[dict]:
        # PV du personnage, mis de côté pendant une transformation : jamais comptés avec la Constitution de la bête
        con = R.ability_modifier(self.score_parts("Constitution", True)["total"])
        out = []
        for ci, e in enumerate(self.ch.classes):
            sides = R.die_sides(self.db.start_info(e["nom"])["de_vie"])
            extra = self._hp_bonus_per_level(e)
            total = 0
            for lvl in range(1, e["niveau"] + 1):
                if ci == 0 and lvl == 1:
                    gained = sides
                elif self.ch.pv_mode == "jets":
                    ri = self._roll_index(ci, lvl)
                    gained = e["pv_jets"][ri] if 0 <= ri < len(e["pv_jets"]) else R.average_die(sides)
                else:
                    gained = R.average_die(sides)
                total += max(1, gained + con + extra)
            out.append({"classe": e["nom"], "niveau": e["niveau"], "de": f"d{sides}", "pv": total})
        return out

    def hp_max(self) -> int:
        if not self.ch.classes:
            return 1
        fx = self.effect_mods()
        hp = max(1, sum(b["pv"] for b in self.hp_breakdown()) + self.ch.pv_divers + fx["pv_max"])   # Aide : +5
        return max(1, hp // 2) if fx["pv_moitie"] else hp                                        # Épuisement 4+

    def hit_dice(self) -> dict[str, int]:
        dice: dict[str, int] = {}
        for e in self.ch.classes:
            d = self.db.start_info(e["nom"])["de_vie"]
            dice[d] = dice.get(d, 0) + e["niveau"]
        return dice

    def roll_hp(self, rng: Optional[random.Random] = None) -> None:
        """Tire les dés de vie de tous les niveaux (hors premier niveau du personnage)."""
        rng = rng or random
        for ci, e in enumerate(self.ch.classes):
            sides = R.die_sides(self.db.start_info(e["nom"])["de_vie"])
            count = e["niveau"] - (1 if ci == 0 else 0)
            e["pv_jets"] = [rng.randint(1, sides) for _ in range(max(0, count))]
        self.ch.pv_mode = "jets"
        self.normalize()

    def ensure_hp_rolls(self, rng: Optional[random.Random] = None) -> None:
        """Complète les tirages manquants (quand le niveau augmente en mode « jets »)."""
        rng = rng or random
        for ci, e in enumerate(self.ch.classes):
            sides = R.die_sides(self.db.start_info(e["nom"])["de_vie"])
            need = max(0, e["niveau"] - (1 if ci == 0 else 0))
            while len(e["pv_jets"]) < need:
                e["pv_jets"].append(rng.randint(1, sides))

    # ==================================================================================
    # Combat
    # ==================================================================================
    def initiative(self) -> int:
        """v45 : Dextérité, dons (Alerte), effets actifs et aptitudes de classe (voir initiative_detail)."""
        return self.initiative_detail()["total"]

    # ---- Classe d'armure : valeur ET formule lisible ----------------------------------
    @staticmethod
    def _signed_sum(values: list[int]) -> str:
        """[10, -1, 2] -> '10 - 1 + 2'."""
        out = str(values[0])
        for v in values[1:]:
            out += f" - {abs(v)}" if v < 0 else f" + {v}"
        return out

    @memo
    def armor_class_detail(self) -> dict:
        """
        Calcule la CA et la décompose. Retourne :
          valeur   : CA finale
          formule  : « 12 + Dex (max 2) + 2 (bouclier) »   (règle appliquée, symbolique)
          chiffres : « 12 + 2 + 2 = 16 »                    (même calcul avec les valeurs du personnage)
          note     : origine du calcul sans armure (« Défense sans armure (barbare) »...) ou chaîne vide
          variable : False si la CA ne dépend d'aucune caractéristique (ex. harnois : « CA = 18 »)
        """
        beast = self.wild_form()
        if beast is not None:                                         # Forme sauvage : CA de la bête
            ca = self.beast_ac(beast)
            # v53 : les effets actifs s'appliquent à la bête (Bouclier de la foi, Bouclier, Hâte, Chant de la lame,
            # Peau d'écorce : CA 16 au moins) ; l'équipement fondu dans la forme ne compte pas
            terms = [("CA de la bête ({})".format(beast["nom"]), ca)]
            fx = {"ca": 0, "ca_min": 0}
            for k in self.active_effect_keys():                       # effets actifs seulement (pas les objets
                m = self.condition_mech(k) or {}                       # fondus, ni les traits de l'espèce)
                fx["ca"] += int(m.get("ca", 0))
                fx["ca_min"] = max(fx["ca_min"], int(m.get("ca_min", 0)))
            if fx["ca"]:
                terms.append(("{} (effets actifs)".format(fx["ca"]), fx["ca"]))
            if self.bladesong_active():
                bonus = max(1, self.mod("Intelligence"))
                terms.append(("{} (Chant de la lame, Int)".format(bonus), bonus))
            values = [v for _, v in terms]
            note = self.form_label()                     # v54 : Forme sauvage, Métamorphose, Majesté des dragons
            if fx["ca_min"] and sum(values) < fx["ca_min"]:
                terms, values = [(str(fx["ca_min"]), fx["ca_min"])], [fx["ca_min"]]
                note = note + " — CA minimale {} (effet actif)".format(fx["ca_min"])
            total = sum(values)
            return {"valeur": total, "formule": " + ".join(t for t, _ in terms),
                    "chiffres": "{} = {}".format(self._signed_sum(values), total), "note": note,
                    "variable": len(terms) > 1, "termes": list(terms)}
        a = self.ch.armure
        armor = self.db.armors.get(a.get("nom", "Aucune armure"))
        dex = self.mod("Dextérité")
        worn = armor is not None and armor["categorie"] != "aucune"
        ab = lambda name: R.ABBR[name].capitalize()  # noqa: E731  (« Dex », « Con », « Sag »...)
        note = ""
        if worn:
            base = armor["ca_base"]
            dm = armor.get("dex_max")
            if dm and armor.get("categorie") == "intermédiaire" and self.feat_flag("dex_inter"):
                dm = 3                                    # don Maître des armures intermédiaires
            if dm is None:
                terms = [(str(base), base), ("Dex", dex)]
            elif dm == 0:
                terms = [(str(base), base)]                       # armure lourde : pas de bonus de Dextérité
            else:
                terms = [(str(base), base), (f"Dex (max {dm})", min(dex, dm))]
        else:
            options = {"": [("10", 10), ("Dex", dex)]}
            # v53 : Défense sans armure ne s'obtient qu'une fois — celle de la première classe qui la donne
            ud = next((e["nom"] for e in self.ch.classes if e["nom"] in ("Barbare", "Moine")), "")
            if self.class_level("Barbare") and ud == "Barbare":
                options["Défense sans armure (barbare)"] = [("10", 10), ("Dex", dex), ("Con", self.mod("Constitution"))]
            options.update(self.subclass_unarmored())    # v52 : Pirouettes éblouissantes (Collège de la Danse)
            options.update(self.tattoo_unarmored())      # v53 : Tatouage barrière (bouclier permis)
            options.update(self.natural_armor_options())  # v53 : armure naturelle (Homme-lézard, Tortle…)
            if self.class_level("Moine") and ud == "Moine" and not a.get("bouclier"):
                options["Défense sans armure (moine)"] = [("10", 10), ("Dex", dex), ("Sag", self.mod("Sagesse"))]
            for e in self.ch.classes:
                if e["nom"] == "Ensorceleur" and "draconique" in norm(self.active_subclass(e)):
                    if self.class_edition(e) >= 2024:     # v54 : 2024 « Résistance draconique » : 10 + Dex + Cha
                        options["Résistance draconique"] = [("10", 10), ("Dex", dex), ("Cha", self.mod("Charisme"))]
                    else:
                        options["Résilience draconique"] = [("13", 13), ("Dex", dex)]
                if (e["nom"] == "Guerrier" and e["niveau"] >= 10 and "pancratiaste" in norm(self.active_subclass(e))
                        and not a.get("bouclier")):
                    options["Garde de pugiliste"] = [("10", 10), ("Dex", dex), ("Con", self.mod("Constitution"))]
            if "armure_mage" in self.active_effect_keys():             # effet actif « Armure du mage »
                options["Armure du mage"] = [("13", 13), ("Dex", dex)]
                pic = int((self.ch.etat_classe or {}).get("armure_mage_pic", 0) or 0)
                if pic:                                   # v53 : Pic de magie sauvage n° 75 (+1, +1 / 3 niveaux)
                    options["Armure du mage"].append(("{} (Pic de magie sauvage)".format(pic), pic))
            note, terms = max(options.items(), key=lambda kv: sum(v for _, v in kv[1]))
        shield = self.shield_bonus()
        if shield:
            terms.append((f"{shield} (bouclier)", shield))
        if int(a.get("bonus", 0)):
            terms.append((f"{int(a['bonus'])} (bonus magique)", int(a["bonus"])))
        items_ac = self.magic_item_bonuses()["ca"]
        if items_ac:
            terms.append((f"{items_ac} (objets magiques)", items_ac))
        if worn and self.style_active("Défense"):
            terms.append(("1 (style Défense)", 1))
        fx_ca = self.effect_mods()["ca"]
        if fx_ca:
            terms.append((f"{fx_ca} (effets actifs)", fx_ca))
        if self.bladesong_active():                                   # Chant de la lame : + mod. Int (min +1)
            bonus = max(1, self.mod("Intelligence"))
            terms.append((f"{bonus} (Chant de la lame, Int)", bonus))
        values = [v for _, v in terms]
        ca_min = self.effect_mods()["ca_min"]
        if ca_min and sum(values) < ca_min:                           # Peau d'écorce : CA minimale 16
            terms, values, note = [(str(ca_min), ca_min)], [ca_min], "CA minimale {} (effet actif)".format(ca_min)
        total = sum(values)
        variable = any(not label[0].isdigit() for label, _ in terms)
        return {"valeur": total, "formule": " + ".join(label for label, _ in terms),
                "chiffres": f"{self._signed_sum(values)} = {total}", "note": note, "variable": variable,
                "termes": list(terms)}

    def ac_breakdown_text(self) -> str:
        """Calcul de la CA en clair (infobulle de l'en-tête, v36) :
        « CA de base (Armure de cuir clouté : 12) + Mod. Dextérité (+3) + Bouclier (+2) = 17 »."""
        d = self.armor_class_detail()
        terms = d.get("termes") or []
        if not terms:
            return "{} = {}".format(d["formule"], d["valeur"])
        names = {"Dex": "Dextérité", "Con": "Constitution", "Sag": "Sagesse", "Int": "Intelligence", "Cha": "Charisme"}
        armor = self.ch.armure.get("nom", "")
        worn = armor and armor != "Aucune armure" and self.db.armors.get(armor, {}).get("categorie") != "aucune"
        parts = []
        for i, (label, value) in enumerate(terms):
            head = label.split(" ")[0]
            if i == 0 and label[0].isdigit():
                what = armor if worn else (d["note"] or "sans armure")
                parts.append("CA de base ({} : {})".format(what, value))
            elif head in names:
                extra = " max {}".format(label.split("max ")[1].rstrip(")")) if "max" in label else ""
                parts.append("Mod. {}{} ({:+d})".format(names[head], extra, value))
            elif "(" in label:
                parts.append("{} ({:+d})".format(label[label.index("(") + 1:].rstrip(")").capitalize(), value))
            else:
                parts.append("{:+d}".format(value))
        return " + ".join(parts) + " = {}".format(d["valeur"])

    def armor_class(self) -> tuple[int, str]:
        """(CA, formule) — la formule remplace l'ancien simple nom de l'armure."""
        d = self.armor_class_detail()
        return d["valeur"], d["formule"] + (f"  [{d['note']}]" if d["note"] else "")

    def armor_warnings(self) -> list[str]:
        armor = self.db.armors.get(self.ch.armure.get("nom", ""))
        out = []
        if armor and armor["categorie"] != "aucune":
            if not R.armor_proficient(armor["categorie"], self.armor_proficiencies()):
                out.append(f"⚠ Vous ne maîtrisez pas les armures {armor['categorie']}s : désavantage (Force, Dextérité) "
                           "et sorts impossibles.")
        if self.ch.armure.get("bouclier") and not self.shield_proficient():
            out.append("⚠ Vous ne maîtrisez pas les boucliers : désavantage (Force, Dextérité) et sorts impossibles.")
        if armor and armor["categorie"] != "aucune":
            if armor.get("force_min") and self.score("Force") < armor["force_min"]:
                out.append(f"Force {armor['force_min']} requise : vitesse réduite de 3 m.")
            if armor.get("desavantage_discretion"):
                out.append("Désavantage aux tests de Discrétion.")
        return out

    # ---- styles de combat ------------------------------------------------------------
    @memo
    def fighting_style_slots(self) -> list[dict]:
        """
        Emplacements de choix liés au combat, lus dans les aptitudes des classes et sous-classes :
          - « Style de combat » (Guerrier niv. 1, Paladin/Rôdeur niv. 2, Collège des Épées niv. 3,
            « Style de combat supplémentaire » du Champion niv. 10)      -> kind « style »
          - « Modèle d'armure » (Artificier armurier niv. 3)            -> kind « modele »
        Chaque emplacement indique son niveau requis et s'il est débloqué par le niveau actuel.
        """
        slots = []
        for e in self.ch.classes:
            feats = self.features(e)
            styles = sorted((f for f in feats if norm(f["nom"]).startswith("style de combat")),
                            key=lambda f: (f["niveau"], f["nom"]))
            for i, f in enumerate(styles, start=1):
                slots.append({"id": f"{e['nom']}|{i}", "kind": "style", "classe": e["nom"],
                              "niveau_requis": f["niveau"], "debloque": f["debloque"], "source": f["source"]})
            for i, f in enumerate((f for f in feats if norm(f["nom"]).startswith("modele d'armure")), start=1):
                slots.append({"id": f"{e['nom']}|modele{i}", "kind": "modele", "classe": e["nom"],
                              "niveau_requis": f["niveau"], "debloque": f["debloque"], "source": f["source"]})
        for f in self.feat_flag("style"):                # v58 : Initié au combat — un style du Guerrier
            slots.append({"id": "Guerrier|don", "kind": "style", "classe": "Guerrier", "niveau_requis": 1,
                          "debloque": True, "source": "Don : " + f})
        return slots

    def model_names(self) -> list[str]:
        """Modèles d'armure de base (Gardien, Infiltré) : les versions « parachevées » sont automatiques au niv. 15."""
        return [n for n in self.db.armor_models if "parachev" not in norm(n)]

    def style_options(self, slot_id: str) -> list[str]:
        """Choix proposés à un emplacement : liste de la classe (sans doublon de style), ou modèles d'armure."""
        if "|modele" in slot_id:
            return self.model_names()
        cls = slot_id.split("|")[0]
        taken = {v for k, v in self.ch.styles_combat.items() if k != slot_id and "|modele" not in k}
        return [n for n in self.db.styles_by_class.get(cls, {}) if n not in taken]

    def chosen_styles(self) -> list[str]:
        """Styles de combat effectivement actifs (emplacement débloqué + choix valide)."""
        out = []
        for slot in self.fighting_style_slots():
            name = self.ch.styles_combat.get(slot["id"], "")
            if slot["kind"] == "style" and slot["debloque"] and name in self.db.styles_by_class.get(slot["classe"], {}):
                out.append(name)
        return out

    def style_active(self, name: str) -> bool:
        return norm(name) in {norm(n) for n in self.chosen_styles()}

    def armor_model(self) -> tuple[str, str]:
        """(nom, description) du modèle d'armure actif ; « parachevé » dès le niveau 15 de l'artificier."""
        for slot in self.fighting_style_slots():
            name = self.ch.styles_combat.get(slot["id"], "")
            if slot["kind"] == "modele" and slot["debloque"] and name in self.db.armor_models:
                if self.class_level(slot["classe"]) >= 15 and f"{name} parachevé" in self.db.armor_models:
                    name = f"{name} parachevé"
                return name, self.db.armor_models[name]
        return "", ""

    # ---- manifestations occultes (invocations) ---------------------------------------
    @memo
    def manifestation_slots(self) -> dict:
        """
        Nombre de manifestations connues : celles de l'Occultiste (niveau de classe) + une par don du type
        « Initié aux arcanes occultes ». Retourne {'classe': n, 'dons': m, 'sources_dons': [...], 'total': n+m}.
        """
        occ = self.class_level("Occultiste")
        row = self.table_row("Occultiste", occ) if occ else {}
        from_class = int(row["invocations"]) if row.get("invocations") is not None else R.invocations_known(occ)
        feats = [f for f in self.chosen_feats() if "arcanes occultes" in norm(f)]
        return {"classe": from_class, "dons": len(feats), "sources_dons": feats, "total": from_class + len(feats)}

    def pact_available(self) -> bool:
        """Choix séparé du pacte (2014, niveau 3). En 2024, le pacte est une manifestation : pas de choix séparé."""
        return self.sheet_edition != 2024 and self.class_level("Occultiste") >= 3

    def manifestation_status(self, name: str) -> tuple[str, str]:
        """(« ok » | « ko », raison) : pacte et niveau d'Occultiste requis par la manifestation."""
        m = self.db.manifestations.get(name)
        if not m:
            return "ko", "manifestation inconnue"
        occ = self.class_level("Occultiste")
        pact_ok = self.ch.pacte == m["pacte"] and (self.sheet_edition == 2024 or self.pact_available())
        if m["pacte"] and not pact_ok:
            return "ko", f"requiert le {m['pacte']}"
        if m["niveau"] and occ < m["niveau"]:
            return "ko", f"Occultiste niveau {m['niveau']} requis"
        issue = self.invocation_prereq_issue(m)
        if issue:
            return "ko", issue
        return "ok", ""

    def granted_spells(self) -> list[dict]:
        """
        Sorts accordés « à volonté » ou gratuitement par les manifestations choisies. Ils sont injectés dans
        l'onglet Magie avec leur source : [{nom, niveau, usage, source, sort}] (sort = fiche de la bibliothèque ou None).
        """
        out = []
        for name in self.ch.manifestations:
            m = self.db.manifestations.get(name)
            if not m or self.manifestation_status(name)[0] != "ok":
                continue
            for g in m["sorts"]:
                spell = self.db.find_spell(g["sort"])
                key = self.grant_key(name, g["sort"]) if g.get("limite") else ""
                usage = g["usage"]
                if key:
                    usage += " — {} / 1 restant".format(self.granted_limit_left(key))
                out.append({"nom": spell["nom"] if spell else g["sort"], "niveau": spell["niveau"] if spell else None,
                            "usage": usage, "source": f"Manifestation : {name}", "sort": spell,
                            "categorie": "Manifestations occultes", "emplacement": bool(g.get("emplacement")),
                            "limite": g.get("limite", ""), "cle": key, "cible": g.get("cible", "")})
        out += self.feat_spells()                        # v52 : sorts des dons (Initié à la magie, Affinité féérique…)
        out += self.fey_reinforcements()                 # v80 : Renforts féeriques (Vagabond féérique 11)
        out += self.tasha_granted_spells()               # v52 : Conscience primordiale (Tasha, si choisie)
        out += self.build_granted_spells()               # v53 : Secrets magiques, Arcanum, Sorts de prédilection
        out += self.totem_rituals()                      # v82 : totems du Barbare
        out += self.bard_granted_spells()                # v83 : Collège des Esprits
        out += self.cleric_granted_spells()              # v84 : domaines de la Lumière et de la Tombe
        out += self.monk_granted_spells()                # v88 : Voie de l'Ombre
        out += self.ritual_book_spells()                 # Livre des secrets anciens : rituels inscrits
        from .engine_extras import GM_LIMITS
        for g in self.ch.sorts_mj:                       # sorts accordés par le MJ (roleplay)
            spell = self.db.find_spell(g["nom"])
            rec = GM_LIMITS.get(g.get("usage", ""))      # v55 : 1 fois par repos long / court, compteur
            key = self.gm_spell_key(g["nom"]) if rec else ""
            usage = g.get("usage", "À volonté")
            if key:
                usage += " — {} / 1 restant".format(self.granted_limit_left(key))
            out.append({"nom": spell["nom"] if spell else g["nom"], "niveau": spell["niveau"] if spell else None,
                        "usage": usage,
                        "source": "Accordé par le MJ" + (" — " + g["note"] if g.get("note") else ""),
                        "sort": spell, "categorie": "Accordés par le MJ", "mj": True,
                        "emplacement": "emplacement" in norm(g.get("usage", "")), "limite": rec or "", "cle": key,
                        "recover": rec or ""})
        return out

    # ---- armes -----------------------------------------------------------------------
    def unarmed_die(self) -> tuple[int, list[str]]:
        """
        Dé de dégâts des frappes à mains nues (0 = dégâts fixes de 1 + mod.) et sources :
          Moine (Arts martiaux d4 -> d10), Guerrier Pancratiaste (Mains d'acier : d6, d8 au niveau 10),
          style « Combat à mains nues » (d6, d8 si aucune arme ni bouclier en main).
        Le plus grand dé s'applique.
        """
        best, notes = 0, []
        monk = self.class_level("Moine")
        if monk:
            best = self.martial_arts_die(monk)
            notes.append(f"Arts martiaux : d{best}")
        for e in self.ch.classes:
            if e["nom"] == "Guerrier" and "pancratiaste" in norm(self.active_subclass(e)):
                die = 8 if e["niveau"] >= 10 else 6
                notes.append(f"Mains d'acier (Pancratiaste) : d{die}")
                best = max(best, die)
        if self.style_active("Combat à mains nues"):
            notes.append("Combat à mains nues : d6 (d8 si aucune arme ni bouclier)")
            best = max(best, 6)
        if "armes_naturelles" in self.ch.effets_actifs:   # v78 : Modification d'apparence
            notes.append("Armes naturelles : d6")
            best = max(best, 6)
        nat = self.natural_weapon()                       # v53 : arme naturelle de la race (Serres, Griffes…)
        if nat[0]:
            notes.append("{} : d{} {}".format(nat[2], nat[0], nat[1]))
            best = max(best, nat[0])
        dance = self.subclass24_unarmed_die()             # v52 : Collège de la Danse (dé d'inspiration)
        if dance:
            notes.append("Dégâts bardiques : d{}".format(dance))
            best = max(best, dance)
        for f in self.feat_flag("mains_nues"):            # v52 : Bagarreur de tavernes (2024 ; v54 : 2014)
            notes.append("{} : d4{}".format(f, " (relancez les 1)" if "2024" in f else ""))
            best = max(best, 4)
        return best, notes

    def hex_warrior_weapon(self, w: dict, props: list, pact: Optional[dict] = None) -> bool:
        """v53 — l'arme peut utiliser le Charisme : Guerrier des maléfices (La Lame maudite, 2014 : arme maîtrisée
        sans la propriété « deux mains », liée au repos long) ou Pacte de la lame 2024 (arme de pacte au corps à
        corps). Le joueur choisit : le Charisme n'est retenu que s'il est meilleur."""
        hex_blade = any(e["nom"] == "Occultiste" and "lame maudite" in norm(self.active_subclass(e))
                        for e in self.ch.classes)
        if hex_blade and pact is not None:               # « s'applique aussi à votre arme de pacte » (toute forme)
            return True
        if hex_blade and "deux mains" not in props and R.weapon_proficient(
                w["nom"], w.get("categorie", ""), self.weapon_proficiencies()):
            return True
        return self.sheet_edition == 2024 and pact is not None   # Pacte de la lame 2024 : arme liée

    def _best_physical(self) -> str:
        return "Force" if self.mod("Force") >= self.mod("Dextérité") else "Dextérité"

    def weapon_stats(self, slot: dict, offhand: bool = False) -> Optional[dict]:
        """Statistiques d'une arme équipée. `offhand` (v39) : attaque en main secondaire (combat à deux armes) —
        le modificateur de caractéristique n'est PAS ajouté aux dégâts, sauf s'il est négatif ou avec le style
        « Combat à deux armes » ; le style Duel ne s'applique pas."""
        w = self.db.weapons.get(slot.get("nom", "")) or self.model_weapon(slot.get("nom", "")) \
            or self.improvised_weapon(slot.get("nom", ""))   # v53 : armurier ; v54 : arme improvisée
        if not w:
            return None
        if self.sheet_edition == 2024 and w["nom"] in WEAPONS_CHANGED_2024:   # v57 : valeurs du Manuel 2024
            w = dict(w, **WEAPONS_CHANGED_2024[w["nom"]])
        props = [norm(p) for p in w.get("proprietes", [])]
        monk = self.class_level("Moine")
        unarmed = w["nom"] == "Mains nues"
        pancrace = unarmed and any(e["nom"] == "Guerrier" and "pancratiaste" in norm(self.active_subclass(e))
                                   for e in self.ch.classes)
        monk_weapon = (bool(monk) or pancrace) and (unarmed or w["nom"] == "Épée courte" or
                                                    w["nom"] == self.dedicated_weapon() or
                                                    w["nom"] in self.kensei_weapons() or (
            w["categorie"] == "courante" and w["type"] == "cac" and not {"lourde", "deux mains"} & set(props)) or (
            monk and self.class_edition(self.ch.find_class("Moine")) >= 2024 and w["type"] == "cac"
            and "legere" in props))                        # v54 : 2024, armes de guerre légères de corps à corps
        if "finesse" in props or monk_weapon:
            ab = self._best_physical()
        elif w["type"] == "distance":
            ab = "Dextérité"
        else:
            ab = "Force"
        if w.get("modele") and self.mod("Intelligence") > self.mod(ab):
            ab = "Intelligence"                           # v53 : armes du modèle d'armure (Armurier)
        if not unarmed and self.mod("Intelligence") > self.mod(ab) and self.smart_weapon(w, slot):
            ab = "Intelligence"                           # v93 : Apte au combat (Forgeur d'armes), arme magique
        if unarmed and "bras_astraux" in self.ch.effets_actifs and self.mod("Sagesse") > self.mod(ab):
            ab = "Sagesse"                                # v53 : Bras astraux (Astre intérieur)
        if w.get("naturelle") and (not monk_weapon or self.mod("Constitution") > self.mod(ab)):
            ab = "Constitution"                           # v63 : Morsure vampirique (au lieu de la Force)
        pact = None if unarmed else self.pact_entry_for_slot(slot)   # v53 : arme de pacte
        if not unarmed and self.hex_warrior_weapon(w, props, pact) and self.mod("Charisme") > self.mod(ab):
            ab = "Charisme"                               # v53 : Guerrier des maléfices / Pacte de la lame (2024)
        if not unarmed and {"costume_inferieur", "costume_superieur"} & set(self.ch.effets_actifs):   # v62
            ab = max([ab] + [c["carac"] for c in self.casters() if c.get("carac")], key=self.mod)
        w, ab, spell_note = self.spell_weapon(w, ab, offhand)   # v78 : Gourdin magique, Coup au but (2024)
        model_notes = [spell_note] if spell_note else []
        if w.get("modele") == "Gardien":
            model_notes.append("Gantelets tonnants : la cible touchée a le désavantage aux attaques contre d'autres "
                               "cibles que vous jusqu'au début de votre prochain tour")
        elif w.get("modele") == "Infiltré" and self.armorer_level() >= 15:
            model_notes.append("Armure parachevée : la cible scintille — désavantage si elle vous attaque ; prochaine attaque d'un autre "
                               "que vous contre elle avec avantage, +1d6 foudre si elle touche")
        bow_prof, bow_dmg, bow_src = self.bow_item_bonus(w["nom"])   # v53 : Bracelets d'archer
        auto = R.weapon_proficient(w["nom"], w["categorie"], self.weapon_proficiencies()) or unarmed or bow_prof \
            or bool(w.get("modele") or w.get("naturelle")) or pact is not None \
            or (w.get("categorie") == "improvisee" and self.improvised_proficient())   # v54 : Bagarreur de tavernes
        prof = auto if slot.get("maitrise") is None else bool(slot["maitrise"])
        magic = int(slot.get("bonus", 0))
        if pact is not None and not magic and self.sheet_edition != 2024 and \
                "arme_pacte:+1" in self.invocation_effects():
            magic = 1                                    # Arme de pacte améliorée (2014)
            slot = dict(slot, affichage=(slot.get("affichage") or w["nom"]) + " (Arme de pacte améliorée)")
        mod = self.mod(ab)
        sharp = self.sharpening_bonus(w["nom"])          # v54 : Huile d'affûtage (+3 à l'arme enduite)
        attack = mod + (self.prof if prof else 0) + magic + sharp
        hits = [("Huile d'affûtage", sharp)] if sharp else []   # v78 : ce que le jet d'attaque ajoute en plus
        notes: list[str] = list(model_notes)
        if sharp:
            notes.append("Huile d'affûtage : +3 au toucher et aux dégâts (arme magique)")
        spell_buff = self.weapon_spell_buff(slot, offhand)   # v62 : Arme magique, Arme élémentaire
        if spell_buff:
            attack += spell_buff[1]
            hits.append((spell_buff[0], spell_buff[1]))
            notes.append("{} : {:+d} au toucher".format(spell_buff[0], spell_buff[1]))
        honed = self.buff_power("lame_affutee") if "lame_affutee" in self.ch.effets_actifs and not offhand \
            and not magic and w["nom"] in self.kensei_weapons() else 0
        if honed:                                        # v78 : Lame affûtée (Kensei)
            attack += honed
            hits.append(("Lame affûtée", honed))
            notes.append("Lame affûtée : +{} au toucher et aux dégâts".format(honed))
        if w["type"] == "distance" and self.style_active("Archerie"):
            attack += 2
            notes.append("Archerie : +2 au toucher")
        die = w["degats"]
        dtype = w["type_degats"]
        if pact is not None:
            notes.append("Arme de pacte : maîtrisée, magique" + (" — dégâts {}".format(pact["type_degats_pacte"])
                                                                if pact.get("type_degats_pacte") else ""))
            dtype = pact.get("type_degats_pacte") or dtype
        flame = next((k for k in self.ch.effets_actifs if k.startswith("flamme_purificatrice_")), "")
        if flame and not unarmed and not offhand:        # v78 : Serment des Cendres — l'arme s'embrase
            dtype = flame.rsplit("_", 1)[1].rstrip("s")
            notes.append("Flamme purificatrice : dégâts {}".format("de feu" if dtype == "feu" else "radiants"))
        ma_die = self.martial_arts_die(monk) if monk and monk_weapon and not unarmed else 0
        if ma_die:                                       # v54 : dé d'arts martiaux à la place d'un dé d'arme plus petit
            m_die = re.fullmatch(r"1d(\d+)", str(die).strip())
            if m_die and int(m_die.group(1)) < ma_die:
                notes.append("Arts martiaux : d{} au lieu de {}".format(ma_die, die))
                die = "1d{}".format(ma_die)
        if unarmed:
            sides, sources = self.unarmed_die()
            if sides:
                die = f"1d{sides}"
                notes += sources
                nat = self.natural_weapon()               # v53 : type de dégâts de l'arme naturelle
                if nat[0] and nat[0] == sides and nat[1]:
                    dtype = nat[1]
        if w["type"] == "cac" and not unarmed and self.barbarian_surge() == 8:
            dtype = "force"                               # v53 : Accès sauvage — arme imprégnée
            notes.append("Arme imprégnée (Accès sauvage) : dégâts de force, légère, lancer 6 / 18 m")
        if w["type"] == "cac" and not unarmed and not offhand and self.fendoir_type(slot):
            dtype = self.fendoir_type(slot)               # v82 : Fendoir élémentaire (Géant)
            notes.append("Fendoir élémentaire : dégâts de type {}, lancer 6 / 18 m".format(dtype))
        if unarmed and "lien_elementaire" in self.ch.effets_actifs:
            notes.append("Lien élémentaire : allonge +3 m ; dégâts d'acide, de feu, de foudre, de froid ou de tonnerre au choix")
        if unarmed and "bras_astraux" in self.ch.effets_actifs:
            notes.append("Bras astraux : allonge +1,50 m, dégâts de force")
            dtype = "force"                               # v69
        twf = self.style_active("Combat à deux armes")
        mod_used = mod if (not offhand or mod < 0 or twf) else 0
        flat = mod_used + magic
        # v46 : détail des modificateurs de dégâts [(source, valeur)]
        terms = [("Mod. {}".format(R.ABBR.get(ab, ab)), mod_used)] if (mod_used or not offhand) else []
        if magic:
            terms.append(("Objet magique : {}".format(slot["affichage"]) if slot.get("affichage")
                          else "Arme magique", magic))
        if spell_buff and spell_buff[2]:
            flat += spell_buff[2]
            terms.append((spell_buff[0], spell_buff[2]))
        if honed:
            flat += honed
            terms.append(("Lame affûtée", honed))
        if bow_dmg:
            flat += bow_dmg
            terms.append(("Objet : " + bow_src, bow_dmg))
        if sharp:
            flat += sharp
            terms.append(("Huile d'affûtage", sharp))
        if norm(self._slot_magic(slot)[1].get("nom", "")).startswith("lame sanguinaire"):   # v54 : + mod. Con (min 1)
            blood = max(1, self.mod("Constitution"))
            flat += blood
            terms.append(("Lame sanguinaire (Con)", blood))
        if offhand:
            notes.append("Main secondaire : modificateur {} aux dégâts{}".format(
                "ajouté (style Combat à deux armes)" if twf and mod > 0 else
                "négatif conservé" if mod < 0 else "non ajouté", ""))
        # arme polyvalente (Épée longue, Bâton, Trident…) : maniée à deux mains si le commutateur est activé
        # et qu'aucun bouclier n'occupe l'autre main
        # v46 : prise AUTOMATIQUE des armes polyvalentes — main secondaire libre (ni bouclier, ni seconde arme)
        # -> à deux mains (dé supérieur) ; main secondaire occupée -> à une main
        versatile_ok = bool(w.get("polyvalent")) and not offhand and self.off_hand_free(slot)
        two_handed_grip = versatile_ok
        if two_handed_grip:
            die = w["polyvalent"]
            m_die = re.fullmatch(r"1d(\d+)", str(die).strip())
            if ma_die and m_die and int(m_die.group(1)) < ma_die:     # v54 : arts martiaux plus grands
                die = "1d{}".format(ma_die)
            notes.append("Maniée à deux mains : {}".format(w["polyvalent"]))
        one_hand = (w["type"] == "cac" and not {"deux mains", "lourde"} & set(props) and not unarmed and not w.get("naturelle")
                    and not two_handed_grip)
        duel = 2 if one_hand and self.style_active("Duel") and not offhand and not self.dual_wielding() else 0
        if duel:
            flat += duel
            terms.append(("Style de combat : Duel", duel))
            notes.append("Duel : +2 dégâts à une main")
        two_hand = w["type"] == "cac" and bool({"deux mains", "lourde", "polyvalente"} & set(props))
        if "lourde" in props and self.feat_flag("lourde_maitrise"):
            flat += self.prof
            terms.append(("Don : Cogneur lourd", self.prof))
            notes.append("Cogneur lourd : + bonus de maîtrise aux dégâts (action Attaquer)")
        if two_hand and self.style_active("Armes à deux mains"):
            notes.append("Armes à deux mains : relancez les 1 et 2 aux dés de dégâts")
        if "legere" in props and self.style_active("Combat à deux armes"):
            notes.append("Combat à deux armes : ajoutez le modificateur aux dégâts de la 2e arme")
        if "lancer" in props and self.style_active("Arme de lancer"):
            notes.append("Arme de lancer : +2 dégâts quand l'arme est lancée (ajouté au jet)")
        fx_atk = self.attack_mods(w.get("nom", slot.get("nom")) != "Mains nues")                       # effets actifs : bonus, dés, avantage / désavantage
        attack += fx_atk["bonus"]
        for label, val in fx_atk["detail"]:
            notes.append("{} : {} au toucher".format(label, val))
        rage = self.rage_damage_bonus() if (w["type"] == "cac" and ab == "Force") else 0
        if rage:                                          # effet actif « Rage » : bonus aux attaques de Force au CaC
            flat += rage
            terms.append(("Rage", rage))
            notes.append("Rage : +{} dégâts".format(rage))
        if w["type"] == "cac":                            # v71 : Aura de haine (Parjure), Frénésie sanguine
            hate = max(1, self.mod("Charisme")) if self._sub_level("Paladin", "parjure") >= 7 else 0
            hp, top = self.ch.pv_actuels, self.hp_max()
            blood = self._sub_level("Guerrier", "chevalier de sang") >= 15 and 0 < hp <= top // 2
            for name, dmg_up, hit_up in (("Aura de haine", hate, 0),
                                         ("Frénésie sanguine", (4 if hp <= top // 4 else 2) if blood else 0,
                                          1 if blood and hp <= top // 4 else 0)):
                if dmg_up:
                    flat += dmg_up
                    attack += hit_up
                    hits += [(name, hit_up)] if hit_up else []
                    terms.append((name, dmg_up))
                    notes.append("{} : +{} dégâts{}".format(name, dmg_up, ", +1 au toucher" if hit_up else ""))
        power = self.power_attack_feat(w) if prof else ""   # v52 : −5 / +10 (2014, arme maîtrisée)
        if power and self.ch.attaque_puissante:
            attack -= 5
            flat += 10
            terms.append((power + " (−5 / +10)", 10))
            notes.append("{} : −5 au toucher, +10 aux dégâts".format(power))
        ammo = self.selected_ammo(slot) if w["type"] == "distance" else None
        if ammo and ammo["bonus"]:                       # munition magique : bonus au toucher et aux dégâts
            attack += ammo["bonus"]
            flat += ammo["bonus"]
            terms.append(("Munition : {}".format(ammo["nom"]), ammo["bonus"]))
            notes.append("Munition {} : +{} attaque et dégâts".format(ammo["nom"], ammo["bonus"]))
        elif ammo:
            notes.append("Munition : " + ammo["nom"])
        if "d" in die:
            text = R.add_flat(die, flat)
        elif flat and die.strip().isdigit():
            text = str(max(0, int(die) + flat))
        else:                                            # v53 : filet (« — ») : pas de dégâts, même magique
            text = die
        if unarmed and "d" not in die:
            text = str(max(1, 1 + mod))
        calc = damage_calc(die, terms, text)
        if w.get("polyvalent"):                           # les deux prises : à une main / à deux mains
            duel_one = 2 if (w["type"] == "cac" and self.style_active("Duel") and not offhand
                             and not self.dual_wielding()) else 0
            base = [t for t in terms if not t[0].startswith("Style de combat : Duel")]
            one_terms = base + ([("Style de combat : Duel", duel_one)] if duel_one else [])
            def _ma(d):                                   # v54 : dé d'arts martiaux s'il est plus grand
                m_d = re.fullmatch(r"1d(\d+)", str(d).strip())
                return "1d{}".format(ma_die) if ma_die and m_d and int(m_d.group(1)) < ma_die else d
            d1, d2 = _ma(w["degats"]), _ma(w["polyvalent"])
            one_txt = R.add_flat(d1, sum(v for _, v in one_terms))
            two_txt = R.add_flat(d2, sum(v for _, v in base))
            calc_1m, calc_2m = damage_calc(d1, one_terms, one_txt), damage_calc(d2, base, two_txt)
        else:
            one_txt, two_txt = text, ""
            calc_1m, calc_2m = calc, ""
        versatile = (one_txt if two_handed_grip else two_txt) if w.get("polyvalent") else ""
        return {"nom": w["nom"], "affichage": slot.get("affichage") or w["nom"], "carac": ab, "maitrise": bool(prof), "auto_maitrise": bool(auto),
                "attaque": attack, "bonus_toucher": hits, "degats": text, "polyvalent": versatile, "type_degats": dtype,
                "polyvalente": bool(w.get("polyvalent")), "deux_mains": two_handed_grip,
                "deux_mains_possible": versatile_ok, "degats_1m": one_txt, "degats_2m": two_txt,
                "prise": ("à deux mains" if two_handed_grip else "à une main") if w.get("polyvalent") else "",
                "bonus_degats": list(terms), "calcul": calc, "calcul_1m": calc_1m, "calcul_2m": calc_2m,
                "proprietes": w.get("proprietes", []), "portee": w.get("portee", ""), "magique": magic,
                "botte": w.get("botte", "") if self.botte_allowed(w["nom"], bool(prof)) else "",
                "botte_desc": w.get("botte_desc", "") if self.botte_allowed(w["nom"], bool(prof)) else "", "origine": w.get("origine", ""),
                "puissance_possible": bool(power),
                "puissance": bool(power and self.ch.attaque_puissante),
                "styles": notes, "munition": ammo, "etat": M.adv_state(fx_atk), "des_attaque": fx_atk["des"],
                "avantage": fx_atk["avantage"], "desavantage": fx_atk["desavantage"]}

    # ==================================================================================
    # Magie
    # ==================================================================================
    @memo
    def casters(self) -> list[dict]:
        """Une entrée par classe (ou sous-classe) capable de lancer des sorts à son niveau actuel."""
        out = []
        for e in self.ch.classes:
            lvl = e["niveau"]
            sub = self.active_subclass(e)
            cfg = R.CASTERS.get(e["nom"]) or R.SUBCLASS_CASTERS.get((e["nom"], sub))
            if not cfg or lvl < E.min_casting_level(cfg["kind"], cfg["min_level"], self.class_edition(e)):
                continue
            ab = cfg["ability"]
            m = self.mod(ab)
            spell_list = cfg.get("spell_list", e["nom"])
            d = {"classe": e["nom"], "niveau": lvl, "carac": ab, "mod": m, "kind": cfg["kind"], "mode": cfg["mode"],
                 "edition": self.class_edition(e), "liste": spell_list, "dc": R.spell_save_dc(self.prof, m), "attaque": R.spell_attack_bonus(self.prof, m),
                 "mineurs_max": R.cantrips_known(e["nom"], lvl, cfg["kind"]), "connus_max": None, "prepares_max": None,
                 "niveau_max": self._max_spell_level(cfg["kind"], lvl, self.class_edition(e))}
            row = self.table_row(e["nom"], lvl)
            if row.get("sorts_prepares") is not None:         # 2024 : sorts préparés et mineurs lus dans la table
                d.update(mode="prepared", connus_max=None, prepares_max=int(row["sorts_prepares"]),
                         mineurs_max=int(row.get("tours_de_magie") or 0) + self.order_extra_cantrips(e["nom"]))
            elif cfg["mode"] == "known":
                d["connus_max"] = R.spells_known(e["nom"], lvl, cfg["kind"])
            else:
                d["prepares_max"] = R.spells_prepared(e["nom"], lvl, m)
            if e["nom"] == "Ensorceleur" and self.innate_sorcery_active():      # v52 : Sorcellerie innée, DD +1
                d["dc"] += 1
            ib = self.item_spell_bonuses(e["nom"])       # v53 : Grimoire des arcanes, Amulette des dévots…
            d["dc"] += ib["dd"]
            d["attaque"] += ib["attaque"]
            d["attaque_vue"] = d["attaque"] - (2 * self.exhaustion_level() if self.sheet_edition == 2024 else 0)
            out.append(d)                                # v78 : affichage, épuisement 2024 compris (le jet l'ajoute seul)
        return out

    @staticmethod
    def _max_spell_level(kind: str, level: int, edition) -> int:
        """v54 : niveau de sort maximal selon l'édition de la classe (2024 : Paladin et Rôdeur lancent dès le
        niveau 1 — la table 2014 des demi-lanceurs n'en donnait aucun)."""
        if kind == "pact":
            return R.max_spell_level(kind, level)
        slots = E.spell_slots([(kind, level, edition)])
        return max((i + 1 for i, n in enumerate(slots) if n), default=0)

    def caster(self, class_name: str) -> Optional[dict]:
        return next((c for c in self.casters() if c["classe"] == class_name), None)

    @memo
    def spell_slots(self) -> list[int]:
        """Emplacements de sorts ; en multiclassage, chaque classe compte selon son édition (core/editions.py)."""
        slots = E.spell_slots([(c["kind"], c["niveau"], c.get("edition", E.DEFAULT_EDITION)) for c in self.casters()])
        extra = (self.ch.etat_classe or {}).get("emplacements_crees") if isinstance(self.ch.etat_classe, dict) else None
        if extra:                                        # v53 : Source de magie — emplacements créés en plus
            slots = [a + int(b) for a, b in zip(list(slots) + [0] * 9, (list(extra) + [0] * 9)[:9])][:9]
        if len(slots) > 8 and slots[8] and self.feat_flag("emplacement_9"):   # v53 : Faveur de haute magie
            slots = list(slots)
            slots[8] += 1
        return slots

    # ------------------------------------------------------------------ v52 : éditions et règles de la table
    @property
    def db(self):
        """Base de règles ; une fiche 2024 voit les classes et sous-classes 2024 (core/edition_import.EditionView)."""
        base = self._db
        if E.normalize_mode(self.ch.edition_mode) == E.MODE_2024 and hasattr(base, "view_2024"):
            view = base.view_2024()
            if view.classes:
                return view
        return base

    @db.setter
    def db(self, value) -> None:
        self._db = getattr(value, "_base", value)

    @property
    def sheet_edition(self) -> int:
        """Édition des classes de la fiche (une seule par fiche)."""
        return 2024 if getattr(self.db, "edition", 2014) == 2024 else 2014

    def table_row(self, class_name: str, level: int) -> dict:
        """Ligne de la table de progression 2024 d'une classe (vide en 2014)."""
        return self.db.table_row(class_name, level) if self.sheet_edition == 2024 else {}

    def subclass_level(self, class_name: str) -> int:
        """Niveau du choix de sous-classe : 3 pour toutes les classes en 2024."""
        return 3 if self.sheet_edition == 2024 else R.SUBCLASS_LEVEL.get(class_name, 3)

    def martial_arts_die(self, monk_level: int) -> int:
        row = self.table_row("Moine", monk_level)
        m = re.match(r"d(\d+)", str(row.get("arts_martiaux", "")))
        return int(m.group(1)) if m else R.martial_arts_die(monk_level)

    @property
    def edition_mode(self) -> str:
        return E.normalize_mode(self.ch.edition_mode)

    @staticmethod
    def class_edition(entry: dict) -> int:
        return E.item_edition(entry)

    def house_rules(self) -> dict[str, bool]:
        """Règles de la table effectives (choix du personnage, complétés par les défauts du mode)."""
        return dict(self._house_rules())

    def _house_rules(self) -> dict[str, bool]:
        """v55 : règles effectives mises en cache tant que l'édition et les règles cochées ne changent pas (lues des
        dizaines de milliers de fois par calcul de fiche) ; ne pas modifier le dictionnaire renvoyé."""
        stored = self.ch.regles_optionnelles
        key = (self.ch.edition_mode, tuple(stored.items()) if isinstance(stored, dict) else repr(stored))
        cached = self.__dict__.get("_rules_cache")
        if cached is None or cached[0] != key:
            cached = (key, HR.resolve(stored, self.edition_mode))
            self.__dict__["_rules_cache"] = cached
        return cached[1]

    def rule_active(self, key: str) -> bool:
        return self._house_rules().get(key, False)

    def set_edition_mode(self, mode: str) -> list[str]:
        """
        Change l'édition de la fiche ; l'espèce et l'historique passent à leur équivalent de l'autre édition
        quand il existe (« Humain » <-> « Humain (2024) »). Renvoie les incohérences éventuelles des classes.
        """
        self.ch.edition_mode = E.normalize_mode(mode)
        self.normalize()
        for table, attr in ((self.db.races, "race"), (self.db.backgrounds, "historique")):
            current = getattr(self.ch, attr)
            if current in table and self.allowed(table[current]):
                continue
            base = re.sub(r"\s*\(2024\)$", "", current)
            target = next((n for n in (current + " (2024)", base) if n in table and self.allowed(table[n])), "")
            if not target:
                continue
            if attr == "race":
                self.change_race(target)
            else:
                self.ch.historique = target
                self.apply_background()
        self.ch.bonus_libres = [a for a in self.ch.bonus_libres if not self.background_abilities()
                                or a in self.background_abilities()]
        self.normalize()
        return self.edition_problems()

    def set_house_rule(self, key: str, active: bool) -> None:
        if key in HR.BY_KEY:
            self.ch.regles_optionnelles = dict(self.ch.regles_optionnelles or {})
            self.ch.regles_optionnelles[key] = bool(active)

    def edition_problems(self) -> list[str]:
        return E.validate_classes(self.ch.classes, self.edition_mode)

    def background_abilities(self) -> list[str]:
        """2024 : les trois caractéristiques que l'historique propose aux augmentations (+2/+1 ou +1/+1/+1)."""
        if self.sheet_edition != 2024:
            return []
        bg = self.db.backgrounds.get(self.ch.historique) or {}
        return [a for a in bg.get("caracteristiques_2024") or [] if a in ABILITIES]

    def origin_feat(self) -> str:
        """2024 : don d'origine de l'historique (nom du don dans la base), ou ""."""
        if self.sheet_edition != 2024:
            return ""
        text = (self.db.backgrounds.get(self.ch.historique) or {}).get("don_origine", "")
        base = norm(re.split(r"\(", text, maxsplit=1)[0]) if text else ""
        if not base:
            return ""
        for name, f in self.db.feats.items():
            if f.get("edition") == 2024 and norm(re.sub(r"\s*\(2024\)$", "", name)) == base:
                return name
        return ""

    def origin_feat_list(self, feat: str) -> str:
        """v54 : liste de sorts imposée par l'historique (« Initié à la magie (clerc) » → Clerc), "" sinon."""
        if not feat or feat != self.origin_feat():
            return ""
        text = norm((self.db.backgrounds.get(self.ch.historique) or {}).get("don_origine", ""))
        m = re.search(r"\((clerc|druide|magicien)\)", text)
        return m.group(1).capitalize() if m else ""

    # ---- v52 : bottes d'arme (maîtrise des armes 2024) ----------------------------------------
    MASTERY_FEATURES = ("bottes d'arme", "maitrise des armes")

    def mastery_count(self) -> Optional[int]:
        """
        Nombre de bottes d'arme maîtrisées. Fiche 2024 : table de la classe (Barbare, Guerrier), sinon 2 pour les
        classes qui ont l'aptitude (Paladin, Rôdeur, Roublard) ; 0 sans l'aptitude. Fiche 2014 : None (illimité,
        règle de la table « Maîtrises d'armes sur l'arsenal 2014 ») ou 0 si la règle est inactive.
        """
        if self.sheet_edition != 2024:
            return None if self.rule_active("maitrises_armes_2014") else 0
        best = 0
        for e in self.ch.classes:
            if not any(norm(f["nom"]).startswith(self.MASTERY_FEATURES) and f["debloque"] for f in self.features(e)):
                continue
            best = max(best, int(self.table_row(e["nom"], e["niveau"]).get("maitrise_des_armes") or 2))
        return best + self.feat_passive("maitrise_armes")      # don Maître d'armes (2024)

    def mastery_candidates(self) -> list[str]:
        """Armes maîtrisées qui ont une botte (choix proposés)."""
        profs = self.weapon_proficiencies()
        return sorted(n for n, w in self.db.weapons.items()
                      if w.get("botte") and R.weapon_proficient(n, w.get("categorie", ""), profs))

    def mastery_weapons(self) -> Optional[list[str]]:
        """Armes dont la botte s'applique (None = toutes les armes maîtrisées). Sans choix : armes équipées."""
        count = self.mastery_count()
        if count is None:
            return None
        cands = set(self.mastery_candidates())
        chosen = [n for n in self.ch.bottes_choisies if n in cands]
        if not chosen:
            equipped = [s.get("nom", "") for s in list(self.ch.armes_cac) + list(self.ch.armes_distance)]
            chosen = list(dict.fromkeys(n for n in equipped if n in cands))
        return chosen[:count]

    def set_mastery(self, weapon: str, on: bool) -> bool:
        """Coche / décoche une botte (2024 : dans la limite du nombre maîtrisé ; modifiable au repos long)."""
        count = self.mastery_count()
        current = list(self.mastery_weapons() or [])
        if on and weapon not in current:
            if count is not None and len(current) >= count:
                return False
            current.append(weapon)
        elif not on:
            current = [n for n in current if n != weapon]
        self.ch.bottes_choisies = current
        return True

    def botte_allowed(self, weapon_name: str, proficient: bool) -> bool:
        if not proficient:
            return False
        allowed = self.mastery_weapons()
        return allowed is None or weapon_name in allowed

    def allowed(self, item) -> bool:
        """L'élément (sort, don, historique, espèce…) est-il proposé dans le mode d'édition du personnage ?"""
        return E.allowed(item, self.edition_mode)

    def race_options(self) -> list[str]:
        return [n for n in self.db.race_names() if self.allowed(self.db.races[n]) or n == self.ch.race]

    def background_options(self) -> list[str]:
        return [n for n in self.db.background_names()
                if self.allowed(self.db.backgrounds[n]) or n == self.ch.historique]

    def feat_options(self, gm: bool = False) -> list[str]:
        """Dons proposés ; les dons réservés au MJ (faveurs, charmes, bénédictions…) seulement avec `gm`."""
        chosen = set(self.chosen_feats())                # v54 : doublon d'un don officiel proposé seulement s'il est déjà pris
        libre = self.edition_mode == E.MODE_LIBRE         # v54 : dons non officiels seulement en mode libre
        return [n for n, f in self.db.feats.items() if self.allowed(f) and (gm or not f.get("mj_seulement"))
                and (not f.get("doublon_de") or n in chosen) and (libre or not f.get("non_officiel") or n in chosen)]

    def edition_tips(self, items: dict) -> dict[str, str]:
        """Badge discret (info-bulle) « Édition 2014 / 2024 » des éléments en mode libre."""
        tips = {} if self.edition_mode != E.MODE_LIBRE else {
            n: "Édition {} — {}".format(E.item_edition(it), it.get("source", "")).rstrip(" —")
            for n, it in items.items()}
        for n, it in items.items():                      # v54 : historiques sans équivalent dans les livres
            if isinstance(it, dict) and it.get("non_officiel"):
                tips[n] = (tips[n] + " — " if n in tips else "") + "Non officiel (sans équivalent dans les livres)"
        return tips

    def pact(self) -> tuple[int, int]:
        """(nombre d'emplacements, niveau) de Magie des pactes (0, 0 si aucun occultiste)."""
        lvl = self.class_level("Occultiste")
        return R.pact_slots(lvl) if lvl else (0, 0)

    # niveaux de classe auxquels les sorts de domaine / serment / cercle sont toujours préparés : (paliers, sorts par palier)
    DOMAIN_TIERS = {"Clerc": ([1, 3, 5, 7, 9], 2), "Ensorceleur": ([1, 3, 5, 7, 9], 2),
                    "Paladin": ([3, 5, 9, 13, 17], 2), "Artificier": ([3, 5, 9, 13, 17], 2),
                    "Druide": ([3, 5, 7, 9], 2)}
    # variantes acceptées selon la longueur de la liste (Tasha : Fournaises, Astres ; homebrew à 3 paliers)
    DOMAIN_TIERS_BY_LEN = {("Druide", 10): ([2, 3, 5, 7, 9], 2), ("Druide", 6): ([3, 5, 7], 2),
                           ("Druide", 1): ([2], 1),
                           ("Ensorceleur", 15): ([1, 3, 5, 7, 9], 3)}   # v58 : Sorcellerie lunaire

    def _domain_table(self, entry: dict) -> list[str]:
        """
        Sorts toujours préparés accordés par la sous-classe (domaine du Clerc, serment du Paladin...), débloqués
        selon le niveau de classe. Deux formats sont reconnus : listes de 2 sorts par palier, ou paires
        « nom, niveau de sort » (Rôdeur). Les listes de sorts « d'école » ou « étendues » ne sont pas accordées.
        """
        sub = self.db.subclass(entry["nom"], self.active_subclass(entry))
        if sub and str(sub.get("edition", "")) == "2024":           # v52 : tables des sous-classes 2024
            tables = self.subclass_spell_tables(entry)
            table = tables.get(self.land_terrain(entry)) if len(tables) > 1 else tables.get("", [])
            return [self._edition_spell(n)["nom"] if self._edition_spell(n) else n
                    for lvl, names in (table or []) if entry["niveau"] >= lvl for n in names]
        raw = list((sub or {}).get("sorts_domaine") or [])
        terrain = self.land_terrain(entry)
        if terrain:                                          # Cercle de la Terre : liste du terrain choisi
            raw = list(sub["terrains"][terrain])
        if any(re.fullmatch(r"\d+", x.strip()) for x in raw):
            thresholds = [3, 5, 9, 13, 17]
            pairs = [(raw[i], int(raw[i + 1])) for i in range(0, len(raw) - 1, 2)]
            return [n for n, lv in pairs if entry["niveau"] >= thresholds[max(1, min(lv, 5)) - 1]]
        cantrips = [n for n in raw if (self.db.find_spell(n) or {}).get("niveau") == 0]   # sort mineur offert
        raw = [n for n in raw if n not in cantrips]
        cfg = self.DOMAIN_TIERS_BY_LEN.get((entry["nom"], len(raw))) or self.DOMAIN_TIERS.get(entry["nom"])
        if not cfg or len(raw) != len(cfg[0]) * cfg[1]:
            return []
        tiers, per = cfg
        return cantrips + [n for i, n in enumerate(raw) if entry["niveau"] >= tiers[i // per]]

    def subclass_spell_tables(self, entry: dict) -> dict:
        from .features_2024 import subclass_spells_2024
        return subclass_spells_2024(self.db, entry["nom"], self.db.subclass(entry["nom"], self.active_subclass(entry)))

    def land_terrains(self, entry: dict) -> dict:
        """Terrains proposés par la sous-classe (Cercle de la Terre) : {terrain: [sorts]} ; {} sinon."""
        sub = self.db.subclass(entry["nom"], self.active_subclass(entry))
        if sub and str(sub.get("edition", "")) == "2024":           # v52 : Cercle de la Terre 2024
            tables = self.subclass_spell_tables(entry)
            return {t: [n for _, names in rows for n in names] for t, rows in tables.items()} if len(tables) > 1 else {}
        return dict((sub or {}).get("terrains") or {})

    def land_terrain(self, entry: dict) -> str:
        """Terrain choisi (champ « terrain » de l'entrée de classe), ou terrain par défaut ; '' si sans objet."""
        terrains = self.land_terrains(entry)
        if not terrains:
            return ""
        picked = (self.ch.options_classe or {}).get("terrain_cercle", [])   # v53 : choix de l'assistant / Options
        chosen = picked[0] if picked and picked[0] in terrains else entry.get("terrain", "")
        if chosen in terrains:
            return chosen
        sub = self.db.subclass(entry["nom"], self.active_subclass(entry))
        default = sub.get("terrain_defaut", "")
        return default if default in terrains else next(iter(terrains))

    def land_terrain_fixed(self, entry: dict) -> bool:
        """v53 : terrain définitif (2014 : choisi au niveau 2, dans l'assistant) ; changeable au repos en 2024."""
        sub = self.db.subclass(entry["nom"], self.active_subclass(entry))
        return bool(self.land_terrains(entry)) and str((sub or {}).get("edition", "")) != "2024"

    def set_land_terrain(self, index: int, terrain: str) -> bool:
        entry = self.ch.classes[index]
        if terrain not in self.land_terrains(entry):
            return False
        entry["terrain"] = terrain
        if self.ch.options_classe is not None and "terrain_cercle" in self.ch.options_classe:
            self.ch.options_classe["terrain_cercle"] = [terrain]
        return True

    def available_spells(self, class_name: str, include_all: bool = False) -> list[dict]:
        """
        Bibliothèque de sorts restreinte à ce que le personnage peut légalement apprendre : liste de la classe et
        niveau de sort maximal atteint (table de progression de la classe / sous-classe).
        `include_all` = mode « Ajout manuel par le MJ » : lève les deux restrictions (liste ET niveau).
        """
        c = self.caster(class_name)
        if not c:
            return []
        if include_all:
            return [s for s in self.db.all_spells() if self.allowed(s)]
        pool = self.db.spells_for_class(c["liste"])
        pool += [s for s in self.tasha_extra_spells(class_name) if s not in pool]   # v52 : options de Tasha
        for lst in self.build_extra_lists(class_name):   # v53 : Secrets magiques 2024 (barde 10)
            pool += [s for s in self.db.spells_for_class(lst) if s not in pool]
        for name in self.patron_spells(class_name):       # v79 : liste étendue du protecteur (Occultiste 2014)
            sp = self.db.find_spell(name)
            if sp and sp not in pool:
                pool.append(sp)
        for name in (self.db.races.get(self.ch.race) or {}).get("sorts_marque") or []:   # v53 : Sorts de la Marque
            sp = self.db.find_spell(name)
            if sp and sp not in pool:
                pool.append(sp)
        return [s for s in pool if (s["niveau"] == 0 or s["niveau"] <= c["niveau_max"]) and self.allowed(s)]

    def patron_spells(self, class_name: str) -> list[str]:
        """Occultiste 2014 : sorts que le protecteur AJOUTE à la liste de la classe (à apprendre, pas offerts)."""
        e = self.ch.find_class("Occultiste") if class_name == "Occultiste" else None
        sub = self.db.subclass("Occultiste", self.active_subclass(e)) if e else None
        return [n for n in (sub or {}).get("sorts_domaine") or [] if isinstance(n, str) and not n.strip().isdigit()] \
            if str((sub or {}).get("edition", "")) != "2024" else []

    def can_learn(self, class_name: str, spell_name: str) -> bool:
        """Sort apprenable sans intervention du MJ : dans la liste de la classe et au plus du niveau maximal."""
        return any(s["nom"] == spell_name for s in self.available_spells(class_name))

    def spell_counts(self, class_name: str) -> dict:
        chosen = self.ch.sorts.get(class_name, [])
        cantrips = [s for s in chosen if (self.db.find_spell(s["nom"]) or {}).get("niveau", 1) == 0]
        leveled = [s for s in chosen if s not in cantrips]
        swap = self.__dict__.get("_level_swaps", {}).get(class_name) or {}
        held = 1 if swap.get("oublie") and not swap.get("nouveau") else 0   # v44 : sort oublié en attente d'échange
        return {"mineurs": len(cantrips), "sorts": len(leveled) + held,
                "prepares": sum(1 for s in leveled if s.get("prepare") and not (
                    class_name == "Magicien" and self.signature(s["nom"])))}   # v87 : sorts de prédilection non comptés

    def available_cantrips(self) -> list[str]:
        """Sorts mineurs proposés dans les menus de combat : listes des classes du personnage + sorts mineurs raciaux."""
        lists = {c["liste"] for c in self.casters()}
        names = {s["nom"] for s in self.db.spells.values() if s["niveau"] == 0 and lists & set(s.get("classes", []))}
        names |= {r["nom"] for r in self.racial_spells() if r["niveau"] == 0 and r["debloque"]}
        return sorted(names)

    ELDRITCH_BLAST = "Décharge occulte"

    def cantrip_stats(self, name: str) -> Optional[dict]:
        spell = self.db.find_spell(name)
        if not spell or spell["niveau"] != 0:
            return None
        casters = self.casters()
        caster = next((c for c in casters if c["liste"] in spell.get("classes", [])), None)
        racial = next((r for r in self.racial_spells() if r["nom"] == spell["nom"]), None)
        if caster is None and racial is not None:          # sort mineur racial : caractéristique de la race
            caster = {"attaque": racial["attaque"], "dc": racial["dc"]}
        caster = caster or (casters[0] if casters else None)
        mult = R.cantrip_multiplier(self.total_level)
        dmg = spell.get("degats", "")
        key = R.spell_key(spell["nom"])                   # v53 : versions 2024 comprises
        eb = key == norm(self.ELDRITCH_BLAST)
        blast = self.eldritch_blast_bonus() if eb else {"plat": 0, "portee": "", "notes": [], "effets": []}
        bonus = self.spell_damage_bonus(spell)              # règle du sort / Incantation puissante (une fois)
        flat = sum(v for _, v in bonus)
        extra_lines = []
        if dmg and spell.get("rayons"):                     # Décharge occulte : 1 rayon par palier, 1d10 (+ CHA) chacun
            dmg = f"{mult} × {R.add_flat(dmg, blast['plat'])}"
            if flat:
                dmg += " {:+d}".format(flat)
        elif key == "lame retentissante":     # Tasha : dégâts au toucher + si la cible se déplace
            dmg = "{}d8".format(mult)
            extra_lines.append("Au toucher : {} tonnerre en plus des dégâts de l'arme ; si la cible se déplace avant "
                               "le début de votre prochain tour : {}d8 tonnerre.".format(
                                   "{}d8".format(mult - 1) if mult > 1 else "aucun dé", mult))
        elif key == "lame aux flammes vertes":
            m = self.casters()[0]["mod"] if self.casters() else 0
            dmg = R.add_flat("{}d8".format(mult - 1), m) if mult > 1 else str(m)
            extra_lines.append("Au toucher : {} feu en plus des dégâts de l'arme ; seconde créature à 1,50 m : {} feu "
                               "(modificateur d'incantation{}).".format(
                                   "{}d8".format(mult - 1) if mult > 1 else "aucun dé", dmg,
                                   " + dés" if mult > 1 else ""))
        elif dmg:
            if spell.get("echelle", True):
                dmg = R.scale_dice(dmg, mult)
            if flat:
                dmg = R.add_flat(dmg, flat)
            for lab, die in self.spell_damage_dice(spell):
                dmg = R.add_dice(dmg, die)
                extra_lines.append("{} : +{} à un jet de dégâts (compté).".format(lab, die))
        if key == "glas" and dmg:
            extra_lines.append("{} si la cible a déjà perdu des points de vie.".format(R.scale_dice("1d12", mult)))
        test = spell.get("test", "")
        if test in ("A", "AC"):
            check = f"Attaque {R.fmt_bonus(caster['attaque'])}" if caster else "Attaque de sort"
        elif test == "Arme":
            check = "Attaque d'arme"
        elif test:
            ab = R.ABBR_TO_FULL.get(norm(test)[:3], test)
            check = f"JS {ab} DD {caster['dc']}" if caster else f"JS {ab}"
        else:
            check = "—"
        notes = extra_lines + blast["effets"]
        if blast["plat"] or blast.get("plat_source"):
            notes.insert(0, "{} : {:+d} aux dégâts de chaque rayon.".format(blast["plat_source"], blast["plat"]))
        notes += ["{} : {:+d} aux dégâts.".format(lab, v) for lab, v in bonus]
        return {"nom": spell["nom"], "degats": dmg, "type_degats": spell.get("type_degats", ""), "test": check,
                "portee": blast["portee"] or spell.get("portee", ""), "rayons": mult if spell.get("rayons") else 0,
                "degats_rayon": R.add_flat(spell.get("degats", ""), blast["plat"]) if spell.get("rayons") else "",
                "effets": notes,
                "description": spell.get("description", "") + ("\n" + "\n".join(notes) if notes else "")}

    # ==================================================================================
    # Formules des descriptions (affichage des valeurs du personnage)
    # ==================================================================================
    @memo
    def formula_context(self, class_name: str = ""):
        """Contexte d'évaluation des formules (`core.formulas`) pour une aptitude de `class_name`."""
        from .formulas import FormulaContext
        caster = self.caster(class_name) if class_name else None
        return FormulaContext(mods=self.mods(), prof=self.prof, total_level=self.total_level,
                              levels={e["nom"]: e["niveau"] for e in self.ch.classes},
                              current_class=class_name, spell_mod=caster["mod"] if caster else None)

    # ==================================================================================
    # Sorts raciaux (Races.json)
    # ==================================================================================
    def spell_known_elsewhere(self, class_name: str) -> dict[str, str]:
        """v53 : sorts déjà connus autrement que par la liste de `class_name` : {clé du sort : source} — espèce,
        dons, manifestations, sorts accordés, sorts de domaine / de serment. Les apprendre de
        nouveau par la classe ne servirait à rien (règle : on choisit un autre sort)."""
        out: dict[str, str] = {}
        for r in self.racial_spells():
            if r["debloque"]:
                out.setdefault(R.spell_key(r["nom"]), "espèce ({})".format(r["source"] or self.ch.race))
        for g in self.granted_spells():
            out.setdefault(R.spell_key(g["nom"]), g.get("source", "sort accordé"))
        for e in self.ch.classes:
            if e["nom"] != class_name:                   # v54 : sort de domaine d'une AUTRE classe — autorisé
                continue
            for n in self.domain_spells(e):
                out.setdefault(R.spell_key(n), "sous-classe ({})".format(e["nom"]))
        return out                                       # (deux classes peuvent connaître le même sort : autorisé)

    def spell_duplicates(self) -> list[tuple[str, str, str]]:
        """[(classe, sort, source)] : sorts appris par une classe alors qu'une autre source les donne déjà."""
        out = []
        for cls, lst in self.ch.sorts.items():
            elsewhere = self.spell_known_elsewhere(cls)
            for sp in lst:
                src = elsewhere.get(R.spell_key(sp.get("nom", "")))
                if src and not sp.get("accorde"):
                    out.append((cls, sp["nom"], src))
        return out

    def racial_spell_trackers(self) -> list[dict]:
        """v53 : compteurs des sorts raciaux gratuits limités (1 fois / repos long, ou bonus de maîtrise)."""
        out, seen = [], set()
        for r in self.racial_spells():
            if not r.get("cle") or not r["debloque"] or r["cle"] in seen:
                continue                                 # une utilisation commune : un seul compteur
            seen.add(r["cle"])
            out.append({"key": r["cle"], "label": r["nom"] + " (sort racial)", "total": r["total"], "kind": "sursaut",
                        "recover": r["recover"], "where": "interne", "de": "", "race": True, "info": r["usage"]})
        return out

    def racial_spell_ability(self) -> tuple[str, bool]:
        """(caractéristique d'incantation des sorts raciaux, au_choix). Au choix : meilleure de Int / Sag / Cha."""
        race = self.db.races.get(self.ch.race) or {}
        picked = self.race_spell_ability_choice()        # v53 : caractéristique choisie avec la lignée
        if picked:
            return picked, False
        fixed = R.RACE_SPELL_ABILITY.get(self.ch.race)
        if "multivers" in norm(race.get("source", "")):     # Monstres du Multivers : Int, Sag ou Cha au choix
            fixed = None
        if fixed:
            return fixed, False
        return max(("Intelligence", "Sagesse", "Charisme"), key=lambda ab: self.mod(ab)), True

    @memo
    def racial_spells(self) -> list[dict]:
        """
        Sorts accordés par la race (noms en *italique* dans Races.json, retrouvés dans la bibliothèque de sorts) :
        [{nom, sort, niveau, niveau_requis, debloque, usage, carac, carac_choix, dc, attaque, source, au_choix}].
        Ils sont disponibles quelle que soit la classe (un Guerrier tieffelin lance Thaumaturgie).
        """
        race = self.db.races.get(self.ch.race)
        if not race:
            return []
        ab, ab_choice = self.racial_spell_ability()
        m = self.mod(ab)
        out, seen = [], set()
        for cap in self.race_capacities():
            desc = cap.get("description", "")
            dn = norm(desc)
            imported = "sous_race_de" in race and "*" in desc     # v53 : races importées (sorts marqués)
            if not (GRANT_TRAIT.search(norm(cap.get("nom", ""))) or dn.startswith(GRANT_START) or imported):
                continue
            if any(x in dn for x in GRANT_EXCLUDE) or RACIAL_AMONG.search(desc):     # v80 : un seul, choisi (chosen_racial_spells)
                continue
            choice = "au choix" in dn or "selon la saison" in dn or " ou un sort" in dn
            for mt in re.finditer(r"\*([^*]+)\*", desc):
                spell = self.db.find_spell_fuzzy(mt.group(1))
                if not spell or spell["nom"] in seen:
                    continue
                seen.add(spell["nom"])
                clause_start = max(desc.rfind(";", 0, mt.start()), desc.rfind(".", 0, mt.start())) + 1
                before = desc[clause_start:mt.start()]
                after = re.match(r"\s*\(([^)]*)\)", desc[mt.end():])
                paren = after.group(1) if after else ""
                lvl = re.search(r"niv(?:eau|\.)?\s*(\d+)", paren, re.I) or re.search(r"niveau\s*(\d+)\s*:", before, re.I) \
                    or re.search(r"(?:partir du|au) niveau\s*(\d+)", before, re.I)      # v53 : « À partir du niveau 3 »
                req = int(lvl.group(1)) if lvl else 1
                key, total, recover, with_slot = "", 0, "repos long", False
                clause_end = min([i for i in (desc.find(";", mt.end()), desc.find(".", mt.end())) if i >= 0]
                                 or [len(desc)])
                at_will = "a volonte" in norm(desc[mt.end():clause_end] + paren)   # v53 : « … à volonté »
                if spell["niveau"] == 0 or at_will:
                    usage = "À volonté"
                elif "emplacement" in norm(paren + before) and not re.search(r"sans (?:depenser d')?emplacement",
                                                                             norm(paren + before)):
                    usage = "Avec vos emplacements de sort"
                else:                                    # v53 : utilisation gratuite limitée, avec compteur
                    end = desc.find(".", mt.end())               # recharge lue dans la phrase du sort
                    own = norm(desc[mt.start(): end if end >= 0 else len(desc)])
                    total = self.prof if "bonus de maitrise" in dn and "nombre de fois" in dn and \
                        not re.match(r"1 ?(?:fois)? ?/", norm(paren)) else 1   # v58 : « Passage sans trace (1/repos long) »
                    scope = own if "repos" in own else dn
                    recover = "repos court" if "repos court" in scope else "repos long"
                    with_slot = bool(re.search(r"(?:aussi|egalement)[^.]{0,60}emplacements? de sort", dn))
                    key = "racesort:" + norm(spell["nom"]).replace(" ", "_")
                    if re.search(r"l'un de ces sorts", dn) and not re.search(   # utilisation commune aux sorts du trait…
                            r"l'un de ces sorts grace a ce trait, vous ne pouvez plus (?:le|lancer ce sort)\b", dn):   # …v58 : ou une chacun
                        key = "racesort:" + norm(cap.get("nom", "")).replace(" ", "_")
                    left = max(0, total - self.resource_used(key))
                    usage = "{} fois / {} — {} / {} restant{}{}".format(
                        total, recover, left, total, "s" * (left > 1),
                        " ; ensuite avec vos emplacements" if with_slot else "")
                out.append({"nom": spell["nom"], "sort": spell, "niveau": spell["niveau"], "niveau_requis": req,
                            "debloque": self.total_level >= req, "usage": usage, "carac": ab, "carac_choix": ab_choice,
                            "dc": R.spell_save_dc(self.prof, m), "attaque": R.spell_attack_bonus(self.prof, m),
                            "source": cap.get("nom", ""), "au_choix": choice, "cle": key, "total": total,
                            "recover": recover, "emplacement_aussi": with_slot})
        for r in self.chosen_racial_spells():            # v48 : sort mineur racial choisi (Haut-elfe…)
            if r["nom"] not in seen:
                seen.add(r["nom"])
                out.append(r)
        return out

    # ==================================================================================
    # Forme sauvage (Druide) et bestiaire
    # ==================================================================================
    @memo
    def wild_shape(self) -> dict:
        """Règles de Forme sauvage du druide actif : FP max, vol / nage, durée, utilisations, Cercle de la Lune."""
        entry = self.ch.find_class("Druide")
        lvl = entry["niveau"] if entry else 0
        moon = bool(entry) and "lune" in norm(self.active_subclass(entry))
        rules = R.wild_shape_limits(lvl, moon)
        if self.sheet_edition == 2024 and lvl >= 2:      # v52 : Forme sauvage 2024
            rules.update(fp_max=float(max(1, lvl // 3)) if moon else 0.25 if lvl < 4 else 0.5 if lvl < 8 else 1.0,
                         nage=True, vol=lvl >= 8, duree=lvl // 2,
                         formes_connues=4 if lvl < 4 else 6 if lvl < 8 else 8,
                         pv_temp=lvl * (3 if moon else 1), action="Action bonus")
        rules.update(niveau=lvl, lune=moon, mouvements=(
            "vol et nage autorisés" if rules["vol"] else "nage autorisée, vol interdit" if rules["nage"]
            else "ni vol ni nage"))
        return rules

    def beast_status(self, name: str, check_known: bool = True) -> tuple[bool, str]:
        """(autorisée, raison) : une bête est autorisée si son FP, son vol et sa nage respectent les règles du druide."""
        beast = self.db.beasts.get(name)
        ws = self.wild_shape()
        if not beast:
            return False, "bête inconnue"
        if not ws["actif"]:
            return False, "Forme sauvage : druide niveau 2 requis"
        if beast["nuee"]:
            return False, "une nuée n'est pas une bête unique"
        if beast["fp"] > ws["fp_max"] + 1e-9:
            return False, "FP {} > FP max {}".format(beast["fp_txt"], R.fmt_cr(ws["fp_max"]))
        if beast["vol"] and not ws["vol"]:
            return False, "vitesse de vol : druide niveau 8 requis"
        if check_known and ws.get("formes_connues") and name not in self.known_forms():
            return False, "forme non connue (2024 : choisissez vos formes connues)"
        if beast["nage"] and not ws["nage"]:
            return False, "vitesse de nage : druide niveau 4 requis"
        return True, ""

    def allowed_beasts(self, check_known: bool = True) -> list[dict]:
        return [b for n, b in self.db.beasts.items() if self.beast_status(n, check_known)[0]]

    def assume_form(self, name: str) -> bool:
        """Adopte une forme (dépense une utilisation de Forme sauvage si elle n'est pas illimitée)."""
        ok, _ = self.beast_status(name)
        if not ok:
            return False
        tracker = next((t for t in self.resource_trackers("druide") if t["key"] == "forme"), None)
        if tracker and tracker["total"] is not None:
            used = self.resource_used("forme")
            if used >= tracker["total"]:
                return False
            self.ch.ressources_utilisees["forme"] = used + 1
        self.ch.etat_classe.pop("metamorphose_par", None)
        self.ch.forme_active = name
        self.ch.forme_type = "sauvage"
        if self.wild_shape_2024():                       # v52 : 2024 — vos PV + PV temporaires (niveau, ×3 Lune)
            self.ch.forme_pv = 0
            self.apply_temp_hp(self.wild_shape().get("pv_temp", 0))
        else:
            self.ch.forme_pv = self.beast_hp_max(name)   # PV tampon de la bête ; ceux du druide sont mis de côté
        self.add_effect("forme_sauvage")                  # la concentration éventuelle n'est PAS rompue
        self._shape_ends()                               # v85 : Symbiote, Chair adaptable
        return True

    def wild_shape_2024(self) -> bool:
        """Forme sauvage selon les règles 2024 (fiche 2024, transformation de druide, pas Métamorphose)."""
        return self.sheet_edition == 2024 and self.ch.forme_type != "metamorphose"

    def known_forms(self) -> list[str]:
        return list((self.ch.options_classe or {}).get("formes_connues", []))

    def known_forms_option_set(self) -> Optional[dict]:
        """2024 : formes connues de Forme sauvage (4, 6 puis 8) parmi les bêtes autorisées par le FP et le vol."""
        ws = self.wild_shape()
        if self.sheet_edition != 2024 or not ws.get("formes_connues"):
            return None
        saved = (self.ch.options_classe or {}).get("formes_connues")
        names = {b["nom"]: "FP {} — CA {} — {}".format(b["fp_txt"], self.beast_ac(b), b["vitesse"])
                 for b in self.allowed_beasts(check_known=False)}
        return {"key": "formes_connues", "label": "Formes connues (Forme sauvage 2024)", "total": ws["formes_connues"],
                "options": dict(sorted(names.items())), "chosen": list(saved or [])[:ws["formes_connues"]]}

    def end_form(self, overflow: int = 0) -> None:
        """Fin de la forme (manuelle, repos, PV de la bête à 0) : les statistiques du druide sont restaurées ;
        les dégâts excédentaires (`overflow`) sont retirés de ses PV normaux."""
        polymorph = self._own_polymorph()
        dragon = self.dragon_form()
        self.ch.forme_active = ""
        self.ch.forme_pv = 0
        self.ch.forme_type = ""
        self.ch.effets_actifs = [k for k in self.ch.effets_actifs if k not in ("forme_sauvage", "metamorphose")]
        if dragon:                                       # v54 : fin de la forme de dragon = fin de la potion
            gone = ("potion_majeste_dragons", self.ch.etat_classe.pop("majeste_immunite", ""))
            self.ch.effets_actifs = [k for k in self.ch.effets_actifs if k not in gone]
            self.ch.effets_potions = [k for k in self.ch.effets_potions if k not in gone]
        if polymorph and self.is_polymorph(self.ch.concentration):
            self.break_concentration()                   # fin de la transformation = fin du sort
        if overflow > 0:
            cur = self.ch.pv_actuels if self.ch.pv_actuels >= 0 else self.hp_max()
            self.ch.pv_actuels = max(0, cur - int(overflow))

    # ==================================================================================
    # Ressources de classe à suivre (rage, ki, points de sorcellerie)
    # ==================================================================================
    @memo
    def resource_trackers(self, where: str = "") -> list[dict]:
        """
        Compteurs de ressources dépensables : [{key, label, total, kind, recover, info, where}] (`total` None = illimité).
        where : « combat » (Rage, Ki) ou « magie » (points de sorcellerie). Seules les ressources réellement
        possédées (classe, niveau, don de métamagie) sont retournées.
        """
        if where and self._memo is not None:              # web : un seul calcul complet par lot, puis filtré
            return [t for t in self.resource_trackers() if t["where"] == where]
        out = []
        barb = self.class_level("Barbare")
        if barb:
            bonus = 2 if barb < 9 else 3 if barb < 16 else 4
            out.append({"key": "rage", "label": "Rages", "total": R.rage_uses(barb), "kind": "rage",
                        "recover": "repos long", "info": f"Dégâts de rage : +{bonus} — récupérées au repos long",
                        "where": "combat"})
        monk = self.class_level("Moine")
        if monk >= 2:
            dc = R.spell_save_dc(self.prof, self.mod("Sagesse"))
            out.append({"key": "ki", "label": "Points de ki", "total": R.ki_points(monk), "kind": "ki",
                        "recover": "repos court", "info": f"DD de ki : {dc} — récupérés au repos court ou long",
                        "where": "combat"})
        ws = self.wild_shape()
        if ws["actif"]:
            out.append({"key": "forme", "label": "Formes sauvages", "total": ws["utilisations"], "kind": "forme",
                        "recover": "repos court", "info": "FP max {} — {} — durée {} h — récupérées au repos court"
                        .format(R.fmt_cr(ws["fp_max"]), ws["mouvements"], ws["duree"]), "where": "druide"})
        sorc = self.class_level("Ensorceleur")
        points = sorc if sorc >= 2 else 0
        metamagic_feats = [f for f in self.chosen_feats() if "metamagie" in norm(f)]
        points += 2 * len(metamagic_feats)
        if points:
            src = []
            if sorc >= 2:
                src.append(f"Ensorceleur : {sorc}")
            if metamagic_feats:
                src.append("don : " + ", ".join(metamagic_feats))
            out.append({"key": "sorcellerie", "label": "Points de sorcellerie", "total": points, "kind": "sorcellerie",
                        "recover": "repos long", "info": " ; ".join(src) + " — récupérés au repos long", "where": "magie"})
        out += self.class_action_trackers()          # supériorité, second souffle, sursaut, conduit, inspiration...
        out += self.race_action_trackers()           # capacités de race limitées (Fureur des petits, souffle…)
        if self.sheet_edition == 2024:
            out = self._trackers_2024(out)
        return [t for t in out if not where or t["where"] == where]

    def _trackers_2024(self, out: list[dict]) -> list[dict]:
        """v52 : nombres des compteurs à sphères d'une fiche 2024, lus dans les tables de progression 2024."""
        def cell(cls: str, col: str):
            lvl = self.class_level(cls)
            return self.table_row(cls, lvl).get(col) if lvl else None

        result = []
        for t in out:
            t = dict(t)
            key = t["key"]
            if key in ("sens_divin", "cap:ennemi_jure"):   # 2024 : Sens divin = option de Conduit divin ;
                continue                                  # Ennemi juré = compteur « Marque du chasseur » ci-dessous
            if key == "rage" and cell("Barbare", "rages"):
                t["total"] = int(cell("Barbare", "rages"))
            elif key == "ki":
                t["label"] = "Points de concentration"
                t["info"] = t["info"].replace("DD de ki", "DD de concentration")
                if cell("Moine", "points_de_concentration"):
                    t["total"] = int(cell("Moine", "points_de_concentration"))
            elif key == "forme" and cell("Druide", "formes_sauvages"):
                t["total"] = int(cell("Druide", "formes_sauvages"))
                t["info"] += " — 2024 : 1 utilisation au repos court, toutes au repos long"
            elif key == "second_souffle" and cell("Guerrier", "second_souffle"):
                t["total"] = int(cell("Guerrier", "second_souffle"))
                t["info"] += " — 2024 : 1 utilisation au repos court, toutes au repos long"
            elif key == "conduit":
                n = max(int(cell("Clerc", "conduit_divin") or 0), int(cell("Paladin", "conduit_divin") or 0))
                if n:
                    t["total"] = n
                    t["info"] = "Utilisations de Conduit divin — 1 au repos court, toutes au repos long (2024)"
            elif key == "inspiration" and cell("Barde", "de_d_inspiration"):
                t["de"] = str(cell("Barde", "de_d_inspiration"))
            result.append(t)
        if self.class_level("Ensorceleur") >= 1:          # Sorcellerie innée : 2 utilisations par repos long
            result.append({"key": "sorcellerie_innee", "label": "Sorcellerie innée", "total": 2, "kind": "sorcellerie",
                           "recover": "repos long", "where": "combat", "de": "",
                           "info": "Action bonus, 1 minute : DD des sorts d'ensorceleur +1, avantage aux attaques de "
                                   "sorts d'ensorceleur — repos long"})
        if self.class_level("Paladin") >= 2:              # Châtiment de paladin : 1 lancer gratuit par repos long
            result.append({"key": "chatiment_gratuit", "label": "Châtiment divin gratuit", "total": 1,
                           "kind": "conduit", "recover": "repos long", "where": "combat", "de": "",
                           "info": "Lancer Châtiment divin sans emplacement — repos long"})
        return result

    def resource_used(self, key: str) -> int:
        return int(self.ch.ressources_utilisees.get(key, 0))

    def set_resource_used(self, key: str, used: int) -> None:
        """
        Met à jour un compteur et synchronise la barre d'états : dépenser une rage active l'état « Rage »,
        en récupérer une le retire ; dépenser une Forme sauvage active l'état « Forme sauvage ».
        """
        before = self.resource_used(key)
        self.ch.ressources_utilisees[key] = max(0, int(used))
        if key == "superiorite" and used > before:       # Implacable (Maître de guerre 2024)
            self.mark_per_turn("sup_depense")
        if key == "ki" and used > before:                # v88 : Pas fulgurant (Tempête)
            self.ki_spent()
        effect = {"rage": "rage", "forme": "forme_sauvage"}.get(key)
        if effect and used > before:
            self.add_effect(effect)
        elif effect and used < before and not (key == "forme" and self.ch.forme_active):
            self.remove_effect(effect)
        self.normalize()

    # ==================================================================================
    # Objets magiques et harmonisation
    # ==================================================================================
    @memo
    def attunement_limit(self) -> int:
        """
        Objets harmonisables simultanément : 3 par défaut, davantage si une aptitude débloquée l'indique
        (texte « Harmonisation avec N objets » : Artificier niveaux 10, 14 et 18 dans les JSON de classe).
        """
        best = 3
        for e in self.ch.classes:
            for f in self.features(e):
                if f["debloque"]:
                    m = re.search(r"harmoni(?:sation avec|ser avec jusqu'a) (\d+|quatre|cinq|six)",
                                  norm(f["description"]))
                    if m:                                # v54 : texte 2024 « jusqu'à quatre objets »
                        n = m.group(1)
                        best = max(best, int(n) if n.isdigit() else {"quatre": 4, "cinq": 5, "six": 6}[n])
        return best

    def attuned_count(self) -> int:
        return sum(1 for e in self.ch.objets_magiques if e.get("harmonise"))

    def magic_item(self, name: str) -> Optional[dict]:
        """Fiche d'un objet magique : catalogue officiel, sinon objet sur mesure du personnage (v33)."""
        if name == PACT_ITEM:                            # v53 : arme invoquée par le Pacte de la lame
            return PACT_ITEM_DATA
        return self.db.magic_items.get(name) or (self.ch.objets_perso or {}).get(name)

    def all_magic_item_names(self) -> list[str]:
        return list(self.db.magic_items) + [n for n in (self.ch.objets_perso or {}) if n not in self.db.magic_items]

    def add_custom_magic_item(self, nom: str, type_: str = "Objet merveilleux", rarete: str = "peu commun",
                              lien: bool = False, description: str = "", poids: float = 0.0, ca: int = 0,
                              base: str = "", bonus: int = 0, degats_sup: Optional[list] = None,
                              resistances: Optional[list] = None, immunites: Optional[list] = None,
                              immunites_etats: Optional[list] = None, js_bonus: int = 0, sort: str = "",
                              charges: int = 0, avantages: Optional[list] = None,
                              desavantages: Optional[list] = None, case: str = "") -> str:
        """Objet sur mesure : fiche enregistrée avec le personnage puis ajoutée à l'équipement. Renvoie son nom
        (suffixé « (sur mesure) » s'il porte le nom d'un objet officiel), ou « » si le nom est vide."""
        nom = (nom or "").strip()
        if not nom:
            return ""
        if nom in self.db.magic_items:
            nom += " (sur mesure)"
        self.ch.objets_perso[nom] = {
            "id": "perso-" + norm(nom).replace(" ", "-"), "nom": nom, "type": type_ or "Objet merveilleux",
            "precision": "", "rarete": rarete or "peu commun", "lien": bool(lien), "condition": "",
            "description": (description or "").strip() or "Objet sur mesure.", "variable": False,
            "ca_variable": False, "ca": max(0, int(ca or 0)), "js": 0, "source": "Objet sur mesure",
            "poids": max(0.0, float(poids or 0)), "perso": True,
            # v52 : pouvoirs passifs et sort de l'objet sur mesure
            "resistances": list(resistances or []), "immunites": list(immunites or []),
            "immunites_etats": list(immunites_etats or []), "js_bonus": max(0, int(js_bonus or 0)),
            "sort_perso": sort or "", "charges": max(0, int(charges or 0)),
            "avantages": list(avantages or []), "desavantages": list(desavantages or [])}   # v53
        if case:                                           # v54 : case du paperdoll choisie (« aucune » possible)
            self.ch.objets_perso[nom]["case"] = case
        powers = []
        if resistances:
            powers.append("résistance : " + ", ".join(resistances))
        if immunites or immunites_etats:
            powers.append("immunité : " + ", ".join(list(immunites or []) + [e.replace("_1", "") for e in
                                                                               immunites_etats or []]))
        if js_bonus:
            powers.append("+{} aux jets de sauvegarde".format(js_bonus))
        from .item_passives import ADVANTAGE_TARGETS
        labels = dict(ADVANTAGE_TARGETS)
        if avantages:
            powers.append("avantage : " + ", ".join(labels.get(k, k) for k in avantages))
        if desavantages:
            powers.append("désavantage : " + ", ".join(labels.get(k, k) for k in desavantages))
        if sort:
            powers.append("lancer le sort {} ({})".format(sort, "{} charge(s), regagnées à l'aube".format(charges)
                                                          if charges else "à volonté"))
        user_text = (description or "").strip()
        head = ""                                        # v53 : l'objet de base et son bonus en tête de description
        if type_ == "Bâton":                              # v55 : un bâton se tient en main et frappe comme un
            base = base if base in self.db.weapons else "Bâton de combat"   # bâton de combat
            self.ch.objets_perso[nom].update(baton_arme=True)
            self.ch.objets_perso[nom].pop("case", None)
        is_weapon = type_ in ("Arme", "Bâton") and base in self.db.weapons
        shields = getattr(self.db, "shields", {}) or {}
        is_armor = type_ == "Armure" and (base in self.db.armors or base in shields) and base != "Aucune armure"
        if is_weapon:
            extras = [d for d in (degats_sup or []) if d.get("des")]
            tier = max(0, min(3, int(bonus or 0)))
            self.ch.objets_perso[nom].update(bonus_fixe=tier, degats_sup=extras)
            w = self.db.weapons[base]
            head = "{}{} ({}{} {})".format(base, " +{}".format(tier) if tier else "", w.get("degats", ""),
                                          "+{}".format(tier) if tier and w.get("degats") else "",
                                          w.get("type_degats", "")).replace(" ()", "")
            powers = ["+{} {}{}".format(d["des"], d.get("type", ""), "" if d.get("condition", "toujours") == "toujours"
                                        else " ({})".format(d.get("note") or d["condition"])) for d in extras] + powers
        elif is_armor:
            tier = max(0, min(3, int(bonus or ca or 0)))
            self.ch.objets_perso[nom].update(bonus_fixe=tier, ca=tier, precision="bouclier" if base in shields else "")
            if base in shields:
                head = "{}{} (CA +{})".format(base, " +{}".format(tier) if tier else "",
                                             int(shields[base].get("bonus_ca", 2)) + tier)
            else:
                arm = self.db.armors[base]
                dex = "" if arm.get("dex_max") == 0 else " + Dex" + (" (max {})".format(arm["dex_max"])
                                                                    if arm.get("dex_max") else "")
                head = "{}{} (CA {}{})".format(base, " +{}".format(tier) if tier else "",
                                              int(arm.get("ca_base", 10)) + tier, dex)
        elif ca:
            head = "+{} à la CA".format(ca)
        auto_text = " — ".join(x for x in (head, " ; ".join(powers)) if x)
        if auto_text:
            auto_text = auto_text[:1].upper() + auto_text[1:] + "."
        if user_text and auto_text:                       # le texte du joueur d'abord, le résumé en dessous
            desc = user_text + "\n\n" + auto_text
        else:
            desc = user_text or (auto_text if auto_text else "Objet sur mesure.")
        if not user_text and auto_text and not head:
            desc = "Objet sur mesure : " + auto_text[:1].lower() + auto_text[1:]
        self.ch.objets_perso[nom]["description"] = desc
        if is_weapon or is_armor:
            self.add_magic_gear(nom, base)
            return nom
        self.add_magic_item(nom)
        return nom

    def add_magic_item(self, name: str, bonus: int = 0) -> bool:
        """Ajoute un objet du catalogue (avec son bonus choisi pour les objets « +1, +2 ou +3 »)."""
        item = self.magic_item(name)
        if not item:
            return False
        if self.is_ammo_item(item):                     # munitions magiques : rangées dans l'inventaire avec un stock
            entry = next((i for i in self.ch.equipement if i["nom"] == name), None)
            if entry:
                entry["qte"] = int(entry.get("qte", 0)) + 10
            else:
                self.ch.equipement.append({"nom": name, "qte": 10})
            return True
        # v53 : un objet à harmoniser arrive dans le sac (l'équiper prend un emplacement d'harmonisation)
        from . import mechanics as M                    # un consommable se range dans le sac, il ne se porte pas
        entry = {"nom": name, "bonus": max(1, min(3, bonus)) if item["variable"] else 0,
                 "equipe": not item["lien"] and not (M.is_consumable(name) or norm(item.get("type", "")) in
                                                     ("potion", "parchemin")), "harmonise": False}
        elements = self.item_rules(item)["elements"]
        if elements:                                    # v52 : perles… tirées à l'ajout (l'interface fait confirmer)
            from . import dice as D
            import random as _random
            dice, flat = D.parse_damage(elements[0])
            entry["elements"] = flat + sum(s * sum(_random.randint(1, f) for _ in range(n)) for s, n, f in dice)
        self.ch.objets_magiques.append(entry)
        self.split_vecna()
        return True

    @staticmethod
    def is_ammo_item(item: dict) -> bool:
        n = norm(item.get("nom", "")) + " " + norm(item.get("type", ""))
        return bool(re.search(r"\b(munition|fleche(?!tte)|carreau|bille)", n))

    def remove_magic_item(self, idx: int) -> None:
        if 0 <= idx < len(self.ch.objets_magiques):
            self.release_magic_gear(idx)                 # v45 : la case qui portait l'objet est vidée
            self.ch.objets_magiques.pop(idx)

    def set_attuned(self, idx: int, value: bool) -> bool:
        """v53 : l'harmonisation suit l'équipement — harmoniser = équiper l'objet (refusé si l'objet n'en a pas
        besoin ou si tous les emplacements d'harmonisation sont pris), déharmoniser = le ranger."""
        if not 0 <= idx < len(self.ch.objets_magiques):
            return False
        entry = self.ch.objets_magiques[idx]
        item = self.magic_item(entry["nom"])
        if not value:
            self.set_equipped(idx, False)
            entry["harmonise"] = False
            return True
        if not item or not item["lien"]:
            return False
        if not entry.get("equipe"):
            if self.attune_blocked(idx):
                return False
            self.set_equipped(idx, True)
        elif not entry.get("harmonise") and self.attuned_count() < self.attunement_limit():
            entry["harmonise"] = True
        return bool(entry.get("harmonise"))

    def needs_attunement(self, entry: dict) -> bool:
        return bool((self.magic_item(entry.get("nom", "")) or {}).get("lien"))

    def attune_blocked(self, idx: int, slot: str = "") -> str:
        """v53 : message si équiper l'objet n° idx dépasserait la limite d'harmonisation (« » sinon). `slot` : case
        visée — l'objet harmonisé qui l'occupe est rangé, son emplacement se libère."""
        if not 0 <= idx < len(self.ch.objets_magiques):
            return ""
        entry = self.ch.objets_magiques[idx]
        if entry.get("equipe") or not self.needs_attunement(entry):
            return ""
        if self.in_combat():                             # v54 : l'harmonisation demande un repos court (1 heure)
            return ("Harmonisation impossible en combat : s'harmoniser avec « {} » demande un repos court "
                    "(1 heure) concentré sur l'objet.".format(self.magic_display_name(entry)))
        used, limit = self.attuned_count(), self.attunement_limit()
        if slot and used >= limit:
            uids = {h.get(self._uid_key(s)) for s, h in self._gear_slots() if s.startswith(slot)} - {None}
            if any(e.get("harmonise") and (e.get("emplacement") == slot or e.get("uid") in uids)
                   for e in self.ch.objets_magiques if e is not entry):
                used -= 1
        if used < limit:
            return ""
        return ("Harmonisation : {} / {} emplacements occupés — rangez un objet harmonisé avant d'équiper « {} »."
                .format(used, limit, self.magic_display_name(entry)))

    def sync_attunement(self) -> bool:
        """v53 : un objet qui exige l'harmonisation est harmonisé tant qu'il est équipé, et seulement alors ; au-delà
        de la limite (ancienne sauvegarde), les derniers objets équipés sont rangés. Renvoie True si changement."""
        changed, used, limit = False, 0, self.attunement_limit()
        for i, entry in enumerate(self.ch.objets_magiques):
            want = bool(entry.get("equipe")) and self.needs_attunement(entry)
            if want and used >= limit:
                self.set_equipped(i, False)
                want, changed = False, True
            used += want
            if bool(entry.get("harmonise")) != want:
                entry["harmonise"] = want
                changed = True
        return changed

    def _attune_now(self, entry: dict) -> None:
        """Harmonisé dès l'équipement (le bonus de la case est calculé aussitôt)."""
        entry["harmonise"] = self.needs_attunement(entry)

    def set_equipped(self, idx: int, value: bool) -> None:
        """Équiper un objet porté (anneau, bottes…) occupe sa case du mannequin et retire l'occupant précédent."""
        if 0 <= idx < len(self.ch.objets_magiques):
            if value and self.attune_blocked(idx):         # v53 : plus d'emplacement d'harmonisation
                return
            if self.ch.objets_magiques[idx].get("base"):   # v45 : arme / armure magique -> case du mannequin
                if value:
                    self.equip_magic_gear(idx)
                else:
                    self.unequip_magic_gear(idx)
                return
            if value:
                self.equip_magic_item(idx)
            else:
                self.ch.objets_magiques[idx]["equipe"] = False
                self.ch.objets_magiques[idx]["emplacement"] = ""
                self.ch.objets_magiques[idx]["harmonise"] = False

    def attune_status(self, name: str) -> tuple[str, str]:
        """
        Prérequis d'harmonisation (champ « lien_condition ») : (« ok » | « ko » | « ? », condition).
        Reconnaît classes, lanceur de sorts, races et alignements ; le reste est signalé « ? » (à vérifier à la main).
        """
        item = self.magic_item(name)
        cond_text = (item or {}).get("condition", "")
        cond = norm(cond_text)
        if not cond or self.has_feature("erudit des objets magiques"):      # Artificier niv. 14 : plus aucune contrainte
            return "ok", ""
        ch = self.ch
        al = norm(ch.alignement)
        if "alignement" in cond:
            if "non loyal" in cond:
                align_ok = "loyal" not in al.split()
            elif "neutre bon" in cond:
                align_ok = al == "neutre bon"
            elif "alignement bon" in cond:
                align_ok = al.endswith("bon")
            elif "alignement mauvais" in cond:
                align_ok = al.endswith("mauvais")
            else:
                return "?", cond_text
            races = [r for r in ("demi-elfe", "elfe", "nain") if r in cond]
            race_ok = (not races) or any(norm(ch.race).startswith(r) for r in races)
            return ("ok", "") if (align_ok and race_ok) else ("ko", cond_text)
        if "lanceur de sorts" in cond:
            return ("ok", "") if (self.casters() or self.pact()[0]) else ("ko", cond_text)
        classes = [c for c in self.db.class_names() if norm(c) in cond]
        if classes:
            return ("ok", "") if any(self.class_level(c) for c in classes) else ("ko", cond_text)
        for r in ("nain", "elfe", "halfelin", "gnome", "tieffelin", "drakeide"):
            if r in cond:
                return ("ok", "") if norm(ch.race).startswith(r) else ("ko", cond_text)
        return "?", cond_text

    def active_magic_items(self) -> list[dict]:
        """Objets dont les effets s'appliquent : équipés et, si l'harmonisation est requise, harmonisés."""
        out = []
        for entry in self.ch.objets_magiques:
            item = self.entry_item(entry) or None        # v54 : état d'évolution appliqué
            if item and entry.get("equipe") and (not item["lien"] or entry.get("harmonise")):
                out.append({"entry": entry, "item": item})
        return out

    @memo
    def magic_item_bonuses(self) -> dict[str, int]:
        """Bonus cumulés des objets actifs : CA (anneau/cape de protection, armure ou bouclier +N...) et jets de sauvegarde."""
        ca = js = 0
        for a in self.active_magic_items():
            item, entry = a["item"], a["entry"]
            if entry.get("base"):                         # v45 : armure / bouclier +X -> bonus porté par la case
                continue
            ca += int(entry.get("bonus", 0)) if item["ca_variable"] else item["ca"]
            js += item["js"]
        if self.has_feature("ame de l'artifice"):                            # Artificier niv. 20 : +1 aux JS par objet harmonisé
            js += self.attuned_count()
        return {"ca": ca, "js": js}

    # ==================================================================================
    # Équipement
    # ==================================================================================
    def add_item(self, name: str, qty: int = 1) -> None:
        """Ajoute un objet à l'inventaire (fusionne avec une ligne existante de même nom)."""
        for it in self.ch.equipement:
            if it["nom"] == name:
                it["qte"] += qty
                return
        self.ch.equipement.append({"nom": name, "qte": max(1, qty)})

    def remove_item(self, idx: int) -> None:
        if 0 <= idx < len(self.ch.equipement):
            self.ch.equipement.pop(idx)

    def add_pack(self, pack_name: str, expand: bool = True) -> int:
        """Ajoute un paquetage : développé en objets individuels (sinon le paquetage seul). Retourne le nombre de lignes."""
        items = self.db.pack_contents(pack_name) if expand else []
        if not items:
            self.add_item(pack_name)
            return 1
        for qty, name, _ in items:
            self.add_item(name, qty)
        return len(items)

    def add_background_gear(self) -> int:
        """Ajoute l'équipement de l'historique (analysé et croisé avec le catalogue) et son or."""
        bg = self.db.backgrounds.get(self.ch.historique)
        if not bg:
            return 0
        items = self.background_items()                   # v54 : bourse et pièces lues comme à la création
        for qty, name in items:
            self.add_item(name, qty)
        self.ch.pieces["po"] = self.ch.pieces.get("po", 0) + self.background_gold()
        return len(items)

    def carried_weight(self) -> float:
        total = 0.0
        for it in self.ch.equipement:
            item = self.db.catalog.get(it["nom"]) or self.db.catalog.get(re.sub(r"\s*\([^)]*\)$", "", it["nom"])) or {}
            total += item.get("poids", 0.0) * it["qte"]          # v54 : « Livre (prières) » pèse comme un livre
        for e in self.ch.objets_magiques:                 # v54 : objets magiques (sur mesure : poids saisi)
            if not e.get("detruit"):
                total += self.magic_item_weight(e) * max(1, int(e.get("qte", 1) or 1))
        return total + self.coins_weight()

    # v54 : poids des objets magiques (Guide du maître ; 1 livre = 0,5 kg) — mot de tête du nom -> kg
    MAGIC_WEIGHTS = (("sac sans fond", 7.5), ("havresac", 2.5), ("baton", 2.0), ("baguette", 0.5),
                     ("sceptre", 1.0), ("potion", 0.25), ("philtre", 0.25), ("huile", 0.5), ("robe", 2.0),
                     ("bottes", 0.5), ("chaussons", 0.5), ("cape", 0.5), ("manteau", 1.0), ("lanterne", 1.0),
                     ("corne", 1.0), ("cor", 1.0), ("livre", 2.5), ("manuel", 2.5), ("tome", 2.5))

    def magic_item_weight(self, entry: dict) -> float:
        """Poids d'un objet magique : saisi (sur mesure), celui de l'objet de base (arme, armure, bouclier), sinon
        le poids connu de son genre (Sac sans fond 7,5 kg, bâton 2 kg, baguette 0,5 kg…), 0 par défaut."""
        name = entry.get("nom", "")
        perso = (self.ch.objets_perso or {}).get(name)
        if perso is not None:
            return float(perso.get("poids", 0.0) or 0.0)
        base = entry.get("base", "")
        if base:
            return float((self.db.catalog.get(base) or {}).get("poids", 0.0) or 0.0)
        n = norm(name)
        return next((kg for word, kg in self.MAGIC_WEIGHTS if n == word or n.startswith(word + " ")), 0.0)

    def coins_weight(self) -> float:
        """v53 : poids des pièces — 50 pièces pèsent 500 g (10 g la pièce)."""
        return sum(int(v or 0) for v in (self.ch.pieces or {}).values()) * 0.01

    def carry_multiplier(self) -> int:
        """×2 pour les races dotées de « Puissante carrure » (Goliath, Firbolg, Centaure...)."""
        race = self.db.races.get(self.ch.race, {})
        strong = any(norm(c.get("nom", "")).startswith("puissante carrure") for c in race.get("capacites", []))
        base = 2 if strong or self.passive_carry_x2() else 1      # v53 : « compte comme une taille de plus »
        return base * (2 if self.barb("ours", 6) else 1)          # v82 : Aspect de la bête (Ours)

    def carry_capacity(self) -> float:
        """Capacité de charge (Manuel des Joueurs) : Force × 7,5 kg (× 2 avec Puissante carrure)."""
        return self.score("Force") * R.KG_CAPACITY * self.carry_multiplier()

    def encumbrance(self) -> dict:
        """
        État de charge : {poids, capacite, seuil_encombre, seuil_lourd, etat, message, sac}.
        etat : « ok », « encombre », « lourd » (règle optionnelle), « surcharge » (au-delà de la capacité)
        ou « sac » (Sac sans fond : limite ignorée).
        """
        force, mult = self.score("Force"), self.carry_multiplier()
        weight, cap = self.carried_weight(), self.carry_capacity()
        enc, heavy = force * R.KG_ENCUMBERED * mult, force * R.KG_HEAVY * mult
        out = {"poids": weight, "capacite": cap, "seuil_encombre": enc, "seuil_lourd": heavy,
               "sac": bool(self.ch.sac_sans_fond)}
        if self.ch.sac_sans_fond:
            out.update(etat="sac", message="Sac sans fond : la limite de charge est ignorée.")
        elif weight > 2 * cap:
            out.update(etat="surcharge", message="Charge impossible : au-delà de 2 × la capacité, vous ne pouvez "
                                                 "plus déplacer ce poids.")
        elif weight > cap:
            out.update(etat="surcharge", message="Surcharge : vitesse réduite à 1,50 m (pousser, tirer ou "
                                                 "soulever seulement).")
        elif weight > heavy and self.rule_active("encombrement_variante"):
            out.update(etat="lourd", message="Lourdement encombré (règle optionnelle) : vitesse -6 m, désavantage "
                                             "aux tests et jets d'attaque / de sauvegarde de For, Dex et Con.")
        elif weight > enc and self.rule_active("encombrement_variante"):
            out.update(etat="encombre", message="Encombré (règle optionnelle) : vitesse -3 m.")
        else:
            out.update(etat="ok", message="Charge normale.")
        return out

    # ==================================================================================
    # Avertissements (règles non bloquantes)
    # ==================================================================================
    def warnings(self) -> list[str]:
        out: list[str] = []
        ch = self.ch
        if len(ch.classes) > 1:
            for e in ch.classes:
                reqs, how = R.MULTICLASS_PREREQ.get(e["nom"], ([], "et"))
                ok = [self.score(ab) >= mn for ab, mn in reqs]
                if reqs and not (any(ok) if how == "ou" else all(ok)):
                    need = (" ou " if how == "ou" else " et ").join(f"{ab} {mn}" for ab, mn in reqs)
                    out.append(f"Multiclassage : {e['nom']} demande {need}.")
        if ch.methode == "achat":
            ok, msg = R.point_buy_valid(ch.scores_achat)
            if not ok:
                out.append(msg)
        # oublis (valeurs non assignées, bonus libres, styles à choisir…) : voir missing_choices()
        rule = self.race_rule()
        if rule["libres"]:
            picks = [p for p in ch.bonus_libres[:len(rule["libres"])] if p]
            if len(set(picks)) < len(picks):
                out.append("Les bonus raciaux libres doivent viser des caractéristiques différentes.")
        st = self.class_skill_status()
        allowed = st["nombre"] + int(self.race_skill_picks() or 0) + \
            sum(n for _, n, _o in self.multiclass_skill_picks())   # v54 : multiclassage (Rôdeur, Roublard, Barde)
        if len(st["choisies"]) > allowed and ch.classes:
            out.append(f"Compétences de classe : {len(st['choisies'])} cochées pour {allowed} autorisées.")
        for c in self.casters():
            cnt = self.spell_counts(c["classe"])
            if cnt["mineurs"] > c["mineurs_max"]:
                out.append(f"{c['classe']} : {cnt['mineurs']} sorts mineurs pour {c['mineurs_max']} autorisés.")
            if c["connus_max"] is not None and cnt["sorts"] > c["connus_max"]:
                out.append(f"{c['classe']} : {cnt['sorts']} sorts connus pour {c['connus_max']} autorisés.")
            if c["prepares_max"] is not None and cnt["prepares"] > c["prepares_max"]:
                out.append(f"{c['classe']} : {cnt['prepares']} sorts préparés pour {c['prepares_max']} autorisés.")
        if self.attuned_count() > self.attunement_limit():
            out.append(f"Harmonisation : {self.attuned_count()} objets pour {self.attunement_limit()} autorisés.")
        for entry in ch.objets_magiques:
            if entry.get("harmonise"):
                state, cond = self.attune_status(entry["nom"])
                if state == "ko":
                    out.append(f"Objet « {entry['nom']} » : harmonisation réservée à {cond}.")
        slots_m = self.manifestation_slots()
        if len(ch.manifestations) > slots_m["total"]:
            out.append(f"Manifestations occultes : {len(ch.manifestations)} choisies pour {slots_m['total']} autorisées.")
        for name in ch.manifestations:
            state, why = self.manifestation_status(name)
            if state == "ko":
                out.append(f"Manifestation « {name} » : {why}.")
        for feat in self.chosen_feats():
            state, msg = self.feat_status(feat)
            if state == "ko":
                out.append(f"Don « {feat} » : prérequis non rempli ({msg}).")
        enc = self.encumbrance()
        if enc["etat"] == "surcharge":
            out.append("Surcharge : {} kg portés pour {} kg de capacité.".format(
                R.fmt_meters(round(enc["poids"], 2)), R.fmt_meters(enc["capacite"])))
        out += self.armor_warnings()
        out += self.equipment_warnings()                 # v31 : plus d'objets que de cases (3 anneaux…)
        for c in self.casters():                         # v36 : écoles imposées (Chevalier occulte, Arnaqueur)
            r = self.school_restriction(c["classe"])
            if r and r["libres_utilises"] > r["libres_max"]:
                out.append("{} : {} sort(s) hors {} pour {} sort(s) libre(s) autorisé(s).".format(
                    r["sous_classe"], r["libres_utilises"], " / ".join(r["ecoles"]), r["libres_max"]))
        if self.languages_excess():                      # v36 : quota de langues dépassé
            out.append("Langues : {} connues pour {} accordées (espèce, historique, dons).".format(
                self.languages_known(), self.languages_allowed()))
        return out

    # ==================================================================================
    # Repos
    # ==================================================================================
    # 2024 : ressources dont le repos court ne rend qu'une utilisation (toutes au repos long)
    SHORT_REST_PARTIAL_2024 = ("rage", "conduit", "forme", "second_souffle")

    def short_rest(self) -> None:
        """Repos court : emplacements de Pacte et points de ki récupérés ; Restauration de sorcellerie (niv. 20) : 4 points."""
        with self.batch():                               # v55 : clés à remettre lues d'avance (vitesse), avant tout changement
            back = list(self.subclass_short_rest_keys()) + list(self.invocation_short_rest_keys()) + \
                list(self.class_tile_short_rest_keys())
            feat_back = list(self.feat_short_rest_keys())
            tracker_back = [tr["key"] for tr in self.race_action_trackers() + self.racial_spell_trackers() +
                            self.build_trackers() + self.gm_spell_trackers() if tr["recover"] == "repos court"]
        self.ch.pacte_utilises = 0
        self.niche_short_rest()                          # v53 : récit d'outre-tombe oublié
        partial = self.SHORT_REST_PARTIAL_2024 if self.sheet_edition == 2024 else ()
        for key in SHORT_REST_KEYS:                      # ki, formes, supériorité, second souffle, sursaut, conduit
            if key not in partial:
                self.ch.ressources_utilisees.pop(key, None)
        for key in partial:                              # v52 : 2024 — une seule utilisation au repos court
            used = self.ch.ressources_utilisees.get(key, 0)
            if used:
                self.ch.ressources_utilisees[key] = used - 1
        # runes, Tir arcanique, utilisations gratuites psi ; Tombe de Levistus, Voile de mouches, Regard
        # fantomatique ; v39 : aptitudes de classe rechargées au repos court
        for key in back:
            self.ch.ressources_utilisees.pop(key, None)
        self.short_rest_class_recovery()                 # v52 : Restauration d'ensorceleur (2024)
        for key in feat_back:                            # v52 : dons (Faveur du destin, Figure de proue…)
            self.ch.ressources_utilisees.pop(key, None)
        for key in tracker_back:                         # capacités et sorts de race, Sorts de prédilection (v53),
            self.ch.ressources_utilisees.pop(key, None)  # v55 : sorts du MJ « 1 fois par repos court »
        for key in [k for k in self.ch.ressources_utilisees if k.startswith("wa:")]:   # v53 : actions d'arme
            self.ch.ressources_utilisees.pop(key, None)
        if self.class_level("Barde") >= 5:               # Source d'inspiration : inspiration au repos court
            self.ch.ressources_utilisees.pop("inspiration", None)
        if self.class_level("Ensorceleur") >= 20 and self.sheet_edition != 2024:   # 2014 seulement : en 2024,
            # Restauration d'ensorceleur (ci-dessus) est la seule récupération au repos court
            self.ch.ressources_utilisees["sorcellerie"] = max(0, self.ch.ressources_utilisees.get("sorcellerie", 0) - 4)
        self.subclass_after_rest(False)                  # v58 : Surtension

    def long_rest(self) -> None:
        if isinstance(self.ch.etat_classe, dict):
            self.ch.etat_classe.pop("emplacements_crees", None)   # v53 : emplacements créés (Source de magie)
            self.ch.etat_classe.pop("armure_mage_pic", None)   # v53 : Armure de mage du pic (8 heures)
            self.ch.etat_classe.pop("pic_metamagie_gratuite", None)   # v54 : pics n° 64 / 95 (jusqu'au repos long)
            self.ch.etat_classe.pop("pic_metamagie_un", None)
            self.ch.etat_classe.pop("pic_du", None)
        ch = self.ch
        for key in list(ch.effets_actifs):               # v54 : effets « jusqu'au prochain repos long » terminés
            if "prochain repos long" in norm(FX.EFFECTS.get(key, {}).get("duree", "")):
                self.remove_effect(key)
        self.niche_long_rest()                           # v53 : égide, souhait limité, récit, écho…
        self.menagerie_long_rest()                       # v54 : créatures temporaires désinvoquées
        ch.nouveautes = []                                 # v52 : badges « Nouveau » retirés au repos long
        ch.munitions_tirees, ch.combat_etat = {}, {}       # v52 : combat terminé
        ch.pv_actuels = self.hp_max()
        ch.pv_temporaires = 0
        ch.emplacements_utilises = [0] * 9
        ch.pacte_utilises = 0
        ch.ressources_utilisees = {}                       # rages, ki, points de sorcellerie : tout est récupéré
        self.subclass_after_rest(True)                     # v58 : Surtension, Carapace nécrotique
        ch.mort_reussites = ch.mort_echecs = 0
        ch.stabilise = False
        if self.ch.race == "Humain (2024)":               # v53 : Ingénieux — Inspiration héroïque
            ch.inspiration = True
        self.last_recharges = self.recharge_magic_items(getattr(self, "_recharge_rolls", None))   # v52 : formules
        # 2024 : tous les dés de vie ; 2014 : la moitié du NOMBRE TOTAL de dés (minimum 1), les plus gros d'abord
        budget = None if self.sheet_edition == 2024 else max(1, sum(self.hit_dice().values()) // 2)
        for die, total in sorted(self.hit_dice().items(), key=lambda kv: -R.die_sides(kv[0])):
            used = min(total, int(ch.des_vie_utilises.get(die, 0)))
            back = used if budget is None else min(used, budget)
            ch.des_vie_utilises[die] = used - back
            if budget is not None:
                budget -= back

    # ==================================================================================
    # Résumé texte (tests / débogage)
    # ==================================================================================
    def summary(self) -> str:
        ch = self.ch
        classes = " / ".join("{} {}".format(c["nom"], c["niveau"]) for c in ch.classes)
        scores = ", ".join("{} {} ({})".format(R.ABBR[a], self.score(a), R.fmt_bonus(self.mod(a))) for a in ABILITIES)
        lines = ["{} — {} — niveau {} ({})".format(ch.nom or "Sans nom", ch.race, self.total_level, classes),
                 "Carac : " + scores,
                 "PV {}  CA {}  Init {}  Vit {} m  Maîtrise {}".format(
                     self.hp_max(), self.armor_class()[0], R.fmt_bonus(self.initiative()), self.speed(),
                     R.fmt_bonus(self.prof))]
        return "\n".join(lines)
