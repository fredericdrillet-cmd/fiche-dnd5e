"""
Mécaniques « jeu vidéo » (inspirées de Baldur's Gate 3 / Solasta) branchées sur le moteur de règles 5e :

    - effets actifs (buffs, débuffs, états) et leurs modificateurs (CA, vitesse, notes de jets) ;
    - actions d'arme (bottes PHB 2024 + actions BG3 adaptées) avec DD calculé ;
    - munitions : choix de la munition d'une arme à distance, bonus magique, consommation du stock d'inventaire ;
    - réactions disponibles (attaque d'opportunité, sorts, aptitudes, dons, styles) et réaction du round ;
    - concentration : un seul sort à la fois, lancement d'un sort avec dépense d'emplacement ;
    - repos court / long interactifs : dés de vie, recharges, temps écoulé, rations (règle de survie).

Module pur : l'interface (ui/) appelle ces méthodes ; aucune dépendance Qt. Mixé dans `core.engine.Engine`.
"""
from __future__ import annotations

import functools
import random
import re
from typing import Optional

from . import dice as D
from . import effects as FX
from . import mechanics as M
from . import rules as R
from . import weapon_actions as WA
from .rules import norm
from .vampire_bite import BITE
from .durations import parse_rounds
from .feat_effects import feat_base as feat_base_name

START_MINUTES = 8 * 60                      # l'aventure commence le jour 1 à 8 h 00
SHORT_REST_MIN, LONG_REST_MIN = 60, 8 * 60
DAY = 24 * 60

# type de munition attendu par arme (mot-clé recherché dans le nom de l'objet d'inventaire)
AMMO_BY_WEAPON = (("arbalete", "carreau"), ("arc", "fleche"), ("fronde", "bille"), ("sarbacane", "aiguille"),
                  ("mousquet", "balle"), ("pistolet", "balle"))
AMMO_EXCLUDE = ("etui", "carquois", "sacoche", "paquetage")

# réactions d'aptitudes (fragment de nom normalisé -> fiche) ; les autres aptitudes contenant « votre réaction »
# dans leur description sont ajoutées automatiquement.
REACTION_FEATURES = [
    ("projectiles", "🫴", "Une attaque à distance avec une arme vous touche.",
     "Réduisez les dégâts de 1d10 + votre modificateur de Dextérité + votre niveau de moine. S'ils tombent à 0, "
     "vous pouvez attraper le projectile et, pour 1 point de ki, le renvoyer (attaque à distance, portée 6/18 m)."),
    ("esquive instinctive", "🌀", "Un attaquant que vous voyez vous touche avec une attaque.",
     "Les dégâts de cette attaque sont divisés par deux."),
    ("chute ralentie", "🪶", "Vous tombez.", "Réduisez les dégâts de chute de 5 × votre niveau de moine."),
    ("egide projetee", "🛡", "Une créature à 9 m ou moins que vous voyez subit des dégâts.",
     "Votre Égide arcanique absorbe les dégâts à sa place."),
    ("fureur de l'ouragan", "⛈", "Une créature à 1,50 m vous touche.",
     "JS de Dextérité : 2d8 dégâts de foudre ou de tonnerre (moitié en cas de réussite)."),
    ("illumination protectrice", "✨", "Une créature à 9 m vous attaque.",
     "Imposez-lui le désavantage en l'aveuglant d'une lumière divine (créatures immunisées à l'aveuglement exclues)."),
    ("mots cinglants", "🗯", "Une créature à 18 m effectue un jet d'attaque, de dégâts ou un test.",
     "Dépensez une Inspiration bardique : soustrayez le dé au résultat."),
    ("bouclier spirituel", "👻", "Une créature à 9 m subit des dégâts pendant votre rage.",
     "Réduisez ces dégâts de 2d6 (3d6 au niveau 10, 4d6 au niveau 14)."),
    ("comme par hasard", "🎲", "Une créature que vous voyez fait un jet d'attaque, un test ou un JS.",
     "Dépensez 2 points de sorcellerie : ajoutez ou retranchez 1d4 au résultat."),
    ("riposte", "↩", "Une créature rate une attaque au corps à corps contre vous.",
     "Dépensez un dé de supériorité : attaque au corps à corps avec le dé ajouté aux dégâts."),
    ("parade", "🤺", "Une créature vous touche au corps à corps.",
     "Dépensez un dé de supériorité : réduisez les dégâts du dé + votre modificateur de Dextérité."),
]
REACTION_FEATS = [
    ("sentinelle", "🗡", "Une créature à 1,50 m attaque une cible autre que vous.",
     "Attaque d'arme au corps à corps contre elle ; vos attaques d'opportunité réduisent sa vitesse à 0."),
    ("tueur de mages", "🔮", "Une créature à 1,50 m lance un sort.", "Attaque d'arme au corps à corps contre elle."),
    ("maitre des armes d'hast", "🔱", "Une créature entre dans votre allonge.",
     "Attaque d'opportunité avec votre arme d'hast."),
    # v72 : rappels manquants
    ("maitre d'hast", "🔱", "Une créature entre dans votre allonge.", "Attaque d'opportunité avec votre arme d'hast."),
    ("lanceur de sorts", "✨", "Une créature quitte votre allonge.", "Au lieu d'une attaque d'opportunité, lancez sur elle seule "
     "un sort d'une action."),
    ("mage de guerre", "✨", "Une créature quitte votre allonge.", "Au lieu d'une attaque d'opportunité, lancez sur elle seule un "
     "sort d'une action."),
    ("vigueur du geant des collines", "⛰", "Un effet vous déplacerait ou vous mettrait à terre.", "Vous n'êtes ni déplacé "
     "ni à terre."),
    ("disciple de purphoros", "⚒", "Un effet vous repousserait.", "Vous n'êtes pas repoussé."),
    ("defenseur", "🛡", "Une attaque vous vise.", "Ajoutez votre bonus de maîtrise à votre CA contre cette attaque."),
]
REACTION_STYLES = [
    ("Protection", "🛡", "Une créature que vous voyez attaque une cible autre que vous à 1,50 m (bouclier requis).",
     "Imposez le désavantage au jet d'attaque."),
    ("Interception", "🤚", "Une créature à 1,50 m est touchée (arme ou bouclier en main).",
     "Réduisez les dégâts de 1d10 + votre bonus de maîtrise."),
]


@functools.lru_cache(maxsize=4096)
def _innate_keys(description: str, conditional: tuple, innate: re.Pattern) -> tuple:
    """Effets permanents lus dans le texte d'une aptitude ; ne dépend que du texte (mémorisé)."""
    out = []
    activated = False                                    # après une phrase d'activation, la suite décrit un état temporaire
    for sentence in re.split(r"(?<=[.;])\s+", description):
        n = norm(sentence)
        if any(c in n for c in conditional):
            activated = True
            continue
        if not activated and innate.search(sentence):
            out += M.innate_from_text(sentence)
    return tuple(out)


def _batch_memo(fn):
    """Même principe que `engine.memo` : résultat mémorisé pendant un lot de rafraîchissement (Engine.batch)."""
    name = fn.__name__

    def wrapper(self, *args):
        cache = getattr(self, "_memo", None)
        if cache is None:
            return fn(self, *args)
        key = (name, args)
        if key not in cache:
            cache[key] = fn(self, *args)
        return cache[key]
    wrapper.__name__ = name
    wrapper.__doc__ = fn.__doc__
    return wrapper


# Ascendances draconiques (PHB) : couleur -> (type de dégâts, zone du souffle, caractéristique du JS)
DRACONIC = {
    "Noir": ("acide", "ligne de 1,50 × 9 m", "Dextérité"), "Bleu": ("foudre", "ligne de 1,50 × 9 m", "Dextérité"),
    "Airain": ("feu", "ligne de 1,50 × 9 m", "Dextérité"), "Bronze": ("foudre", "ligne de 1,50 × 9 m", "Dextérité"),
    "Cuivre": ("acide", "ligne de 1,50 × 9 m", "Dextérité"), "Or": ("feu", "cône de 4,50 m", "Dextérité"),
    "Vert": ("poison", "cône de 4,50 m", "Constitution"), "Rouge": ("feu", "cône de 4,50 m", "Dextérité"),
    "Argent": ("froid", "cône de 4,50 m", "Constitution"), "Blanc": ("froid", "cône de 4,50 m", "Constitution"),
}
# v53 : drakéides du Trésor draconique de Fizban — ascendance et souffle propres (1d10 par palier, Dextérité,
# utilisations = bonus de maîtrise par repos long)
FIZBAN = {"chromatique": ({"Noir": "acide", "Bleu": "foudre", "Vert": "poison", "Rouge": "feu", "Blanc": "froid"},
                          "ligne de 1,50 × 9 m"),
          "metallique": ({"Airain": "feu", "Bronze": "foudre", "Cuivre": "acide", "Or": "feu", "Argent": "froid"},
                         "cône de 4,50 m"),
          "diamantin": ({"Améthyste": "force", "Cristal": "radiant", "Émeraude": "psychique", "Saphir": "tonnerre",
                         "Topaze": "nécrotique"}, "cône de 4,50 m")}


def fizban_kind(race: str) -> str:
    n = norm(race or "")
    return next((k for k in FIZBAN if n.startswith("drakeide") and k in n), "")


GM_USAGES = ["À volonté", "Avec vos emplacements de sort", "1 fois par repos long", "1 fois par repos court"]
# v55 : quatre modes, tous au niveau de base du sort ; « Usage unique » / « Autre (voir note) » des anciennes
# fiches restent lisibles (lancés comme « À volonté », la note du MJ fait foi)
GM_LIMITS = {"1 fois par repos long": "repos long", "1 fois par repos court": "repos court"}


class ExtrasMixin:
    # ==================================================================================
    # Temps de jeu
    # ==================================================================================
    def time_text(self, minutes: Optional[int] = None) -> str:
        t = START_MINUTES + int(self.ch.temps_minutes if minutes is None else minutes)
        return "Jour {}, {:02d}:{:02d}".format(1 + t // DAY, (t % DAY) // 60, t % 60)      # « Jour 1, 09:00 »

    def advance_time(self, minutes: int) -> list[str]:
        self.ch.temps_minutes = int(self.ch.temps_minutes) + int(minutes)
        return self.tick_effects(int(minutes) * 10) if minutes > 0 else []   # v52 : durées en rounds

    # ==================================================================================
    # Effets actifs (barre d'états) : effets ajoutés + traits innés (race, classe)
    # ==================================================================================
    CLASS_INNATE = [("Paladin", 6, "aura_protection"), ("Paladin", 10, "aura_courage")]
    _INNATE_SENTENCE = re.compile(r"\bvous\s+(?:avez|obtenez|gagnez|[êe]tes|b[ée]n[ée]ficiez|rend)\b", re.I)
    _CONDITIONAL = ("tant que", "tant qu'", "pendant", "lorsque", "quand ", "si vous", "jusqu'", "par une action", "au choix",
                    "rage", "forme")

    @_batch_memo
    def race_advantage_modifiers(self) -> list[tuple[str, dict]]:
        """v58 (vérification des règles) — avantages permanents aux jets de sauvegarde et aux tests d'une caractéristique
        donnés par un trait d'espèce, sans condition (ceux « contre la magie », « contre l'état charmé »… restent
        proposés avant le jet : core/situational.py)."""
        from .situational import parse_permanent
        out = []
        for c in self._race_trait_list():
            m: dict = {}
            for t in parse_permanent(c.get("description", "")):
                if t["cible"] in ("sauvegarde", "test") and t["carac"]:
                    m.setdefault("js" if t["cible"] == "sauvegarde" else "tests", {})[t["carac"]] = [M.ADV]
            if m:
                out.append(("Trait racial : " + c.get("nom", ""), m))
        return out

    def imported_race_modifiers(self) -> list[tuple[str, dict]]:
        """v53 — traits des races importées de data/editions (marques draconiques, Wildemount…) lus dans le texte :
        « vous pouvez lancer un d4 et ajouter le résultat » aux jets de Comp. (X) -> +1d4 ; « avantage aux tests de
        Carac. (X) et de Carac. (Y) » -> avantage. Les races de Races.json ont leurs propres règles."""
        race = self.db.races.get(self.ch.race) or {}
        if "sous_race_de" not in race:
            return []
        skills = {norm(s["nom"]): s["nom"] for s in self.db.skills}
        out = []
        for c in race.get("capacites", []):
            d = c.get("description", "")
            comp = {}
            for sentence in re.split(r"(?<=[.])\s+", d):
                n = norm(sentence)
                named = [skills[norm(x)] for x in re.findall(r"\(([^)]+)\)", sentence) if norm(x) in skills]
                if not named:
                    continue
                if "un d4 et ajouter" in n:
                    for s in named:
                        comp.setdefault(s, []).append("+1d4")
                elif re.match(r"vous avez l'avantage aux (?:tests|jets)", n) and not re.search(r"lorsque|quand|si ", n):
                    for s in named:
                        comp.setdefault(s, []).append(M.ADV)
            if comp:
                out.append(("Trait racial : " + c.get("nom", ""), {"competences": comp}))
        return out

    def innate_effects(self) -> dict[str, str]:
        """
        Effets permanents conférés par la race et les aptitudes de classe débloquées : {clé: source}.
        Ils s'affichent en permanence dans la barre d'états (sauf s'ils ont été retirés explicitement).
        """
        out: dict[str, str] = {}
        for cap in self.race_capacities():
            for key in M.innate_from_text(cap.get("description", "")):
                out.setdefault(key, "Trait racial : {} ({})".format(cap["nom"], self.ch.race))
        for e in self.ch.classes:
            for f in self.features(e):
                if not f["debloque"]:
                    continue
                for key in _innate_keys(f["description"], self._CONDITIONAL, self._INNATE_SENTENCE):
                    out.setdefault(key, "Aptitude de classe : {} ({} niv. {})".format(
                        f["nom"], e["nom"], f["niveau"]))
        color = self.ch.ascendance_raciale
        dtype = self.draconic_damage_type()
        if dtype and self.has_breath():                  # Résistance draconique selon l'ascendance choisie
            out.setdefault("resist_" + norm(dtype), "Trait racial : Résistance draconique ({}, dragon {})".format(
                self.ch.race, color.lower()))
        # (Affinité élémentaire de l'ensorceleur : résistance activable en dépensant 1 point -> non permanente)
        for cls, lvl, key in self.CLASS_INNATE:
            if self.class_level(cls) >= lvl:
                out.setdefault(key, "Aptitude de classe : {} niv. {}".format(cls, lvl))
        return {k: v for k, v in out.items() if k in FX.EFFECTS}

    def innate_source(self, key: str) -> str:
        return self.innate_effects().get(key, "")

    @_batch_memo
    def active_effect_keys(self) -> list[str]:
        removed = set(self.ch.effets_retires)
        innate = [k for k in self.innate_effects() if k not in removed]
        conc = ["concentration"] if self.ch.concentration else []        # rappel dans la barre d'états
        return list(dict.fromkeys(conc + innate + [k for k in self.ch.effets_actifs if k in FX.EFFECTS]))

    def add_effect(self, key: str) -> bool:
        if key in self.ch.effets_retires:                 # trait inné retiré puis rétabli
            self.ch.effets_retires = [k for k in self.ch.effets_retires if k != key]
            return True
        if key == "image_miroir":                        # v61 : trois doubles, même si le sort est relancé
            self.ch.etat_classe["images_miroir"] = 3
        if key not in FX.EFFECTS or key in self.ch.effets_actifs:
            return False
        if self.effect_blocked(key):                     # v52 : Aura de dévotion, Aura de courage, Pureté du corps…
            return False
        if key.startswith("epuisement_"):                  # un seul niveau d'épuisement à la fois
            self.ch.effets_actifs = [k for k in self.ch.effets_actifs if not k.startswith("epuisement_")]
        self.ch.effets_actifs.append(key)
        if isinstance(self.ch.etat_classe, dict):        # v62 : la force d'un ancien lancement est oubliée
            (self.ch.etat_classe.get("sort_force") or {}).pop(key, None)
        self.start_effect_timer(key)                     # v52 : « 1 minute » = 10 rounds
        msg = self.incapacitation_breaks(key)            # v52 : neutralisé -> concentration rompue
        if key in M.BS.IMMUNITIES:                       # v61 : Héroïsme… met fin à la peur déjà là
            self.purge_immune_conditions()
        self.condition_implied(key)                      # v54 : Inconscient -> À terre, Pétrifié -> immunités
        self.last_effect_message = msg
        return True

    # ---- v62 : effets plus forts avec un emplacement supérieur (Aide, Arme magique, Arme élémentaire, Festin)
    def buff_power(self, key: str) -> int:
        stored = ((self.ch.etat_classe or {}).get("sort_force") or {}).get(key)
        return max(0, int(stored)) if stored else M.BS.HP.get(key, 1)

    def apply_spell_effect(self, key: str, level: int, new: bool = False, rng=None) -> tuple[bool, str]:
        """Pose l'effet d'un sort lancé avec un emplacement de niveau `level` : (posé, complément du message). Aide et
        Festin des héros augmentent aussi les PV actuels ; relancés, ils ne se cumulent pas (le plus fort reste)."""
        old = self.buff_power(key) if key in self.ch.effets_actifs else 0
        done = self.add_effect(key)
        if key not in self.ch.effets_actifs:
            return done, ""
        value = max(old, M.BS.power(key, level, new, rng))
        extra = self.boon_started(key, level)            # v78 : PV temporaires de Tenser…
        if not value:
            return done, extra
        self.ch.etat_classe.setdefault("sort_force", {})[key] = value
        if key in M.BS.HP:
            if value > old:
                self.heal(value - old)
            return done, "{:+d} PV maximums et actuels".format(value)
        return done, "bonus {:+d}".format(value) if M.BS.is_weapon_buff(key) else ""

    def weapon_spell_buff(self, slot: dict, offhand: bool = False) -> Optional[tuple[str, int, int, str, str]]:
        """(nom, toucher, dégâts fixes, dés, clé) d'Arme magique ou d'Arme élémentaire sur cette arme non magique."""
        key = next((k for k in self.ch.effets_actifs if M.BS.is_weapon_buff(k)), "")
        if not key or not slot or offhand or int(slot.get("bonus") or 0) or norm(slot.get("nom", "")) == "mains nues":
            return None
        n = self.buff_power(key)
        return FX.EFFECTS[key]["nom"], n, n if key == "arme_magique" else 0, \
            "" if key == "arme_magique" else "{}d4".format(n), key

    # ---- v61 : effets qui protègent des attaques (Image miroir, Armure d'Agathys, Bouclier de feu)
    def mirror_images(self) -> int:
        """Doubles illusoires encore debout (Image miroir), 0 sans le sort."""
        if "image_miroir" not in self.ch.effets_actifs:
            return 0
        return max(0, min(3, int((self.ch.etat_classe or {}).get("images_miroir", 3) or 0)))

    def mirror_destroy(self) -> int:
        """Un double est détruit ; le sort prend fin avec le dernier. Renvoie les doubles restants."""
        left = max(0, self.mirror_images() - 1)
        self.ch.etat_classe["images_miroir"] = left
        if not left and "image_miroir" in self.ch.effets_actifs:
            self.remove_effect("image_miroir")
        return left

    def melee_retaliation(self) -> list[tuple[str, str, str]]:
        """[(source, dégâts, type)] subis par une créature au contact qui vous touche au corps à corps."""
        out, on = [], self.ch.effets_actifs
        if "armure_agathys" in on and self.ch.pv_temporaires > 0:
            out.append(("Armure d'Agathys", str(int((self.ch.etat_classe or {}).get("agathys", 5) or 5)), "froid"))
        for key, dtype in (("bouclier_feu_chaud", "feu"), ("bouclier_feu_froid", "froid")):
            if key in on:
                out.append(("Bouclier de feu", "2d8", dtype))
        if "ombre_egarement" in on:                       # v78 : toute attaque, à 3 m ou moins
            out.append(("Ombre d'égarement", "2d8", "nécrotiques"))
        if "rage" in on and self._sub_level("Barbare", "fou de guerre") >= 14:   # v71 (armure à pointes de cette voie)
            out.append(("Représailles hérissées", "3", "perforant"))
        return out

    def remove_effect(self, key: str) -> None:
        """Retire un effet ; un trait inné (race / classe) est mémorisé comme « retiré » (l'interface confirme)."""
        had = key in self.ch.effets_actifs
        self.ch.effets_actifs = [k for k in self.ch.effets_actifs if k != key]
        self.ch.effets_potions = [k for k in self.ch.effets_potions if k != key]
        if key == "concentration":                        # retirer l'icône rompt la concentration
            self.break_concentration()
            return
        if key == "inspiration_bardique":                 # v54 : retirer l'icône = perdre le dé reçu
            self.on_bardic_effect_removed()
        if key == "suffoque" and self.ch.suffocation_niveaux:   # v52 : on respire, épuisement de suffocation retiré
            self.breathe_again()
        if key == "martyr_ecarlate" and had:             # v78 : un niveau d'épuisement à la fin
            self.gain_exhaustion("Avatar du martyr écarlate")
        if self.innate_source(key) and key not in self.ch.effets_retires:
            self.ch.effets_retires.append(key)
        if key in ("forme_sauvage", "metamorphose") and self.ch.forme_active:   # retirer l'état = fin de la forme
            self.end_form()
        if key == "potion_majeste_dragons" and self.ch.forme_active and self.dragon_form():   # v54
            self.end_form()

    def clear_temporary_effects(self) -> int:
        """Bouton « nettoyage » : retire tous les effets ajoutés (les traits innés restent). Renvoie le nombre."""
        n = len(self.ch.effets_actifs)
        self.ch.effets_actifs = []
        self.ch.effets_potions = []
        self.ch.forme_active = ""
        return n

    def _expires(self, key: str, long_rest: bool) -> bool:
        """Un effet temporaire expire-t-il pendant ce repos (1 heure pour un repos court, 8 heures pour un long) ?"""
        if key in self.ch.effets_potions:                  # effet de potion / consommable : 1 heure au plus
            return True
        if key.startswith("epuisement_"):
            return False                                   # géré à part (−1 niveau au repos long)
        d = norm(FX.EFFECTS.get(key, {}).get("duree", ""))
        if any(x in d for x in ("permanente", "guerison", "jusqu'a utilisation", "liberation", "extinction",
                                "abri", "releve", "recuperation", "repere")):
            return long_rest and not any(x in d for x in ("permanente", "guerison"))
        if long_rest:
            return "24 heures" not in d
        short = any(x in d for x in ("minute", "tour", "round", "instantan", "1 heure", "jusqu'au debut",
                                     "jusqu'a la fin", "premier", "duree de la rage", "selon le sort"))
        return short or key in ("rage", "frenesie")

    def effects_ending(self, long_rest: bool) -> list[str]:
        """Noms des effets temporaires qui prendront fin avec ce repos (affichés dans la fenêtre de repos)."""
        conc = ["Concentration : " + self.ch.concentration] if self.ch.concentration else []
        return conc + [FX.EFFECTS[k]["nom"] for k in self.ch.effets_actifs
                       if k in FX.EFFECTS and self._expires(k, long_rest)]

    def purge_after_rest(self, long_rest: bool) -> list[str]:
        """Fin des effets temporaires après un repos (les traits innés et les effets plus longs restent)."""
        gone = [k for k in self.ch.effets_actifs if self._expires(k, long_rest)]
        self.ch.effets_actifs = [k for k in self.ch.effets_actifs if k not in gone]
        self.ch.effets_potions = [k for k in self.ch.effets_potions if k not in gone]
        if "forme_sauvage" in gone:
            self.ch.forme_active = ""
        if "potion_majeste_dragons" in gone and self.ch.forme_active and self.dragon_form():   # v54 : 1 heure
            self.end_form()
        return gone

    def rage_damage_bonus(self) -> int:
        """Bonus de dégâts de rage si l'état « Rage » est actif (selon le niveau de barbare, +2 si aucun)."""
        if "rage" not in self.active_effect_keys() or self.rage_heavy_armor():   # v53 : armure lourde
            return 0
        return R.rage_damage(self.class_level("Barbare")) or 2

    def bladesong_active(self) -> bool:
        """Chant de la lame actif et applicable : ni armure intermédiaire / lourde, ni bouclier."""
        if "chant_lame" not in self.active_effect_keys() or self.ch.armure.get("bouclier"):
            return False
        armor = self.db.armors.get(self.ch.armure.get("nom", ""), {})
        return armor.get("categorie", "aucune") in ("aucune", "légère", "legere")

    # ------------------------------------------------------------------ sources de modificateurs
    @_batch_memo
    def modifier_sources(self, with_equipment: bool = True) -> list[tuple[str, dict]]:
        """[(libellé de la source, modificateur MECH)] : effets actifs puis équipement (armure)."""
        out = []
        spared = (self.aura_allies or {}).get("immun") or {}
        for k in self.active_effect_keys():
            if k in spared:                              # v78 : effrayé ou charmé dans l'aura d'un paladin, sans effet
                continue
            m = self.condition_mech(k)                   # v52 : états selon l'édition
            if k.startswith("epuisement_") and self.sheet_edition == 2024:    # v52 : épuisement 2024
                m = self.exhaustion_mech_2024(int(k.split("_")[1]))
            if k in M.BS.HP:                             # v62 : Aide, Festin des héros selon le lancement
                m = dict(m, pv_max=self.buff_power(k))
            if k == "foulee_ashardalon":                 # v78 : +1,50 m par niveau d'emplacement
                m = dict(m, vitesse_bonus=4.5 + 1.5 * self.buff_power(k))
            if k == "pic_resistance_choix":              # v78 : pic n° 44, type choisi
                m = self.surge_resist_mech()
            if m:
                out.append((FX.EFFECTS[k]["nom"], m))
        out += self.order_modifiers()                    # v52 : Thaumaturge / Magicien (2024)
        out += self.feat_modifiers()                     # v52 : dons (PV max, résistances…)
        out += self.class_modifiers()                    # v52 : Sens du danger
        out += self.race_choice_modifiers()              # v53 : choix d'espèce (Carapace, Elfe des bois)
        out += self.class_passive_modifiers()            # v53 : passifs de classe (core/class_passives.py)
        out += self.subclass_modifiers()                 # v52 : résistances et auras de sous-classe
        out += self.subclass24_modifiers()               # v52 : Ours, Protégé de dame Nature, Avatar de bataille…
        out += self.race_advantage_modifiers()           # v58 : Ruse gnome (2024), Kalashtar, Verdan, Giff…
        out += self.imported_race_modifiers()            # v53 : d4 des marques draconiques, Sens incisif…
        out += self.passive_modifiers()                  # v53 : passifs lus (Forgelier, Bracelets de défense…)
        out += self.rune_modifiers()                     # v58 : passifs des runes (Chevalier runique)
        out += self.armorer_modifiers()                  # v53 : Champ d'atténuation (Armurier Infiltré)
        out += self.niche_modifiers()                    # v53 : magie sauvage, génie, crépuscule, fantôme, astre…
        out += self.bite_modifiers()                     # v63 : Morsure vampirique (prochain jet)
        for inst in self.ch.menagerie:                     # v68 : résistance partagée par un esprit draconique
            k = "resist_" + norm(str(inst.get("resist") or ""))
            if k in M.MECH and inst.get("statut", "Actif") != "Congédié":
                out.append((inst.get("nom") or "Esprit draconique", M.MECH[k]))
        if "densite_legere" in self.ch.effets_actifs:
            out.append(("Densité allégée", {"tests": {"Force": ["désavantage"]}, "js": {"Force": ["désavantage"]}}))
        if "densite_lourde" in self.ch.effets_actifs:
            out.append(("Densité doublée", {"tests": {"Force": ["avantage"]}, "js": {"Force": ["avantage"]}}))
        for entry in self.ch.objets_magiques:              # objets magiques équipés (et harmonisés si requis)
            item = self.entry_item(entry)
            m = dict(M.item_mech(entry.get("nom", "")) or M.item_mech(item.get("comme", "") or "-"))
            from .tattoos import tattoo_key
            m.update(self.tattoo_mech(tattoo_key(entry.get("nom", ""))))   # v53 : Gisombre, Fontaine de vie
            for k, v in self.item_passive_mech(entry, item).items():   # v52 : résistances, immunités, JS lus
                if k not in m and k != "etats_immunises":
                    m[k] = v
            if m and entry.get("equipe", True) and not entry.get("detruit") and (
                    entry.get("harmonise") or not item.get("lien")):
                out.append(("Objet : " + entry["nom"], m))
        if self.vecna_pair():                              # v77 : Œil et Main réunis
            out.append(("Œil et Main de Vecna", {"immunites": ["poison"], "notes": [
                "Jamais surpris (prémonitions)", "Immunisé aux maladies", "Rayons X de l'Œil sans épuisement"]}))
        if with_equipment:
            armor = self.db.armors.get(self.ch.armure.get("nom", ""))
            no_armor = not armor or armor.get("categorie") == "aucune"
            if no_armor and self.ch.armure.get("bouclier") and not self.shield_proficient():
                out.append(("Bouclier non maîtrisé", {"tests": {"Force": [M.DIS], "Dextérité": [M.DIS]},
                                                     "js": {"Force": [M.DIS], "Dextérité": [M.DIS]},
                                                     "attaque": [M.DIS]}))
            if armor and armor.get("categorie") != "aucune":
                if armor.get("desavantage_discretion"):
                    out.append(("Armure : " + armor["nom"], {"competences": {"Discrétion": [M.DIS]}}))
                if not R.armor_proficient(armor["categorie"], self.armor_proficiencies()) or (
                        self.ch.armure.get("bouclier") and not self.shield_proficient()):
                    out.append(("Armure non maîtrisée : " + armor["nom"],
                                {"tests": {"Force": [M.DIS], "Dextérité": [M.DIS]},
                                 "js": {"Force": [M.DIS], "Dextérité": [M.DIS]}, "attaque": [M.DIS]}))
                if armor.get("force_min") and self.score("Force") < armor["force_min"] and \
                        not self.heavy_armor_no_slow() and not self.arcane_armor_active():
                    # v53 : nains — vitesse non réduite en armure lourde ; armure arcanique : plus de Force requise
                    out.append(("Armure trop lourde (Force {} requise)".format(armor["force_min"]),
                                {"vitesse_bonus": -3.0}))
            out += self.encumbrance_modifiers()          # v54 : encombrement détaillé (règle de table)
        return out

    def encumbrance_modifiers(self) -> list[tuple[str, dict]]:
        """v54 — Encombrement détaillé (règle de table « encombrement_variante ») : -3 m encombré ; -6 m et
        désavantages (For, Dex, Con, attaques) lourdement encombré. La surcharge est appliquée par speed_terms()."""
        if not self.rule_active("encombrement_variante"):
            return []
        state = self.encumbrance()["etat"]
        if state == "encombre":
            return [("Encombré", {"vitesse_bonus": -3.0})]
        if state == "lourd":
            abil = {a: [M.DIS] for a in ("Force", "Dextérité", "Constitution")}
            return [("Lourdement encombré", {"vitesse_bonus": -6.0, "tests": dict(abil), "js": dict(abil),
                                             "attaque": [M.DIS]})]
        return []

    def ability_effects(self, ab: str) -> tuple[int, int, list[str]]:
        """(bonus de score, score minimum imposé, sources) dus aux effets actifs (potions de force de géant...)."""
        bonus, floor, src = 0, 0, []
        for label, m in self.modifier_sources(False):
            if ab in m.get("carac", {}):                   # (le plafond de 20 est appliqué par le moteur)
                bonus += m["carac"][ab]
                src.append("{} {:+d}".format(label, m["carac"][ab]))
            if ab in m.get("carac_min", {}):
                floor = max(floor, m["carac_min"][ab])
                src.append("{} : {} {}".format(label, ab, m["carac_min"][ab]))
        return bonus, floor, src

    @_batch_memo
    def check_mods(self, ab: str, skill: str = "") -> dict:
        """Modificateurs d'un test de caractéristique / d'une compétence (avantage, désavantage, bonus, dés)."""
        entries = []
        for label, m in self.modifier_sources():
            t = m.get("tests", {})
            entries.append((label, list(t.get("*", [])) + list(t.get(ab, []))))
            if skill:
                entries.append((label, list(m.get("competences", {}).get(skill, []))))
        entries += self._astral_strength(ab)
        return M.collect(entries, self.mods())

    @_batch_memo
    def save_mods(self, ab: str) -> dict:
        entries = []
        for label, m in self.modifier_sources():
            j = m.get("js", {})
            entries.append((label, list(j.get("*", [])) + list(j.get(ab, []))))
        entries += self._astral_strength(ab)
        return M.collect(entries, self.mods())

    def _astral_strength(self, ab: str) -> list:
        """v69 : Bras astraux — la Sagesse remplace la Force aux tests et aux JS (hors de modifier_sources, qui sert à
        calculer les caractéristiques elles-mêmes)."""
        if ab != "Force" or "bras_astraux" not in (self.ch.effets_actifs or []):
            return []
        gain = self.mod("Sagesse") - self.mod("Force")
        return [("Bras astraux : Sagesse au lieu de Force", [gain])] if gain > 0 else []

    @_batch_memo
    def attack_mods(self, arme: bool = True) -> dict:
        """`arme` False (sort, mains nues, arme naturelle, bête) : sans l'Arme sacrée, qui ne vaut que pour l'arme tenue."""
        return M.collect([(label, list(m.get("attaque", []))) for label, m in self.modifier_sources()
                          if arme or label != "Arme sacrée"], self.mods())

    @_batch_memo
    def effect_mods(self) -> dict:
        """CA et vitesse dues aux effets (modificateurs structurés) + listes lisibles pour le récapitulatif."""
        res = FX.summary_mods(self.active_effect_keys())
        exh = self.exhaustion_level()
        if exh and self.sheet_edition == 2024:            # v52 : épuisement 2024 (−2 par niveau), pas la table 2014
            label = "{} (Épuisement {})".format(-2 * exh, exh)
            for key in ("attaque", "js", "tests"):
                res[key] = [x for x in res.get(key, []) if "Épuisement" not in x] + [label]
        ca, mult, bonus, ca_min, pv_max, half = 0, 1.0, 0.0, 0, 0, False
        for _, m in self.modifier_sources():
            ca += int(m.get("ca", 0))
            if "vitesse_mult" in m:
                mult *= float(m["vitesse_mult"])
            bonus += float(m.get("vitesse_bonus", 0.0))
            ca_min = max(ca_min, int(m.get("ca_min", 0)))
            pv_max += int(m.get("pv_max", 0))
            half = half or bool(m.get("pv_max_moitie"))
        res.update({"ca": ca, "vitesse_mult": mult, "vitesse_bonus": bonus, "ca_min": ca_min, "pv_max": pv_max,
                    "pv_moitie": half})
        return res

    def defenses(self) -> dict:
        """Résistances et immunités en vigueur : {"resistances": [(type, source)], "immunites": [...]}."""
        out = {"resistances": [], "immunites": [], "vulnerabilites": []}
        for label, m in self.modifier_sources(False):
            for t in m.get("resistances", []):
                out["resistances"].append((t, label))
            for t in m.get("immunites", []):
                out["immunites"].append((t, label))
            for t in m.get("vulnerabilites", []):
                out["vulnerabilites"].append((t, label))
        return out

    def effect_summary_lines(self) -> list[str]:
        """Rappel lisible des modificateurs en vigueur (« CA +2 », « Attaques : avantage (Hâte) »...)."""
        m, out = self.effect_mods(), []
        if m["ca"]:
            out.append("CA {:+d}".format(m["ca"]))
        if m["vitesse_mult"] != 1 or m["vitesse_bonus"]:
            out.append(("Vitesse " + ("0" if m["vitesse_mult"] == 0 else
                                      ("×{:g}".format(m["vitesse_mult"]) if m["vitesse_mult"] != 1 else "")
                                      + (" {:+g} m".format(m["vitesse_bonus"]) if m["vitesse_bonus"] else "")))
                       .replace("  ", " "))
        for key, label in (("attaque", "Attaques"), ("js", "Jets de sauvegarde"), ("tests", "Tests"),
                           ("degats", "Dégâts")):
            if m[key]:
                out.append("{} : {}".format(label, ", ".join(m[key])))
        return out + m["notes"]

    # ==================================================================================
    # Consommables (potions, huiles, élixirs, antitoxine)
    # ==================================================================================
    def consumables(self) -> list[dict]:
        """Consommables de l'inventaire : [{nom, source ('equipement' | 'objet'), index, qte}]."""
        out = []
        for i, it in enumerate(self.ch.equipement):
            if M.is_consumable(it.get("nom", "")) and int(it.get("qte", 0)) > 0:
                out.append({"nom": it["nom"], "source": "equipement", "index": i, "qte": int(it["qte"])})
        for i, it in enumerate(self.ch.objets_magiques):
            if M.is_consumable(it.get("nom", "")):
                out.append({"nom": it["nom"], "source": "objet", "index": i, "qte": 1})
        return out

    LONG_POTION_EFFECTS = ("fragments_possibilite",)     # v54 : 8 heures, survivent à un repos court

    def worn_item(self, *prefixes: str) -> str:
        """v54 : nom d'un objet magique actif (équipé, harmonisé si besoin) dont le nom commence par un préfixe."""
        for a in self.active_magic_items():
            if norm(a["item"].get("nom", "")).startswith(tuple(norm(p) for p in prefixes)):
                return a["item"]["nom"]
        return ""

    def feather_fall_item(self) -> str:
        """Anneau de feuille morte porté, Jeton plume transporté (« lorsque le jeton est sur vous »), ou sort Feuille
        morte actif sur vous (v55)."""
        token = next((e["nom"] for e in self.ch.objets_magiques if norm(e.get("nom", "")).startswith("jeton plume")),
                     "")
        sort = "Feuille morte (sort)" if "feuille_morte" in self.ch.effets_actifs else ""   # v55 : sort lancé
        return self.worn_item("Anneau de feuille morte") or token or sort

    def crit_immunity_item(self) -> str:
        """v54 : Armure d'adamantium — un coup critique contre vous devient un coup normal."""
        return self.worn_item("Armure d'adamantium")

    def sharpenable_weapons(self) -> list[str]:
        """v54 : armes équipées tranchantes ou perforantes (cibles de l'huile d'affûtage)."""
        out = []
        for slot in list(self.ch.armes_cac) + list(self.ch.armes_distance):
            w = self.db.weapons.get((slot or {}).get("nom", ""))
            if w and norm(w.get("type_degats", "")) in ("tranchant", "perforant") and w["nom"] not in out:
                out.append(w["nom"])
        return out

    def sharpening_bonus(self, weapon_name: str) -> int:
        """v54 : +3 de l'huile d'affûtage sur l'arme enduite (tant que l'état est actif)."""
        if "huile_affutage" in self.ch.effets_actifs and self.ch.etat_classe.get("huile_affutage") == weapon_name:
            return 3
        return 0

    def possibility_left(self) -> int:
        """v54 : fragments de possibilité restants (Potion de possibilités)."""
        luck = int("faveur_fortune" in self.ch.effets_actifs)   # v62 : Faveur de la fortune, même règle
        if "fragments_possibilite" not in self.ch.effets_actifs:
            return luck
        return luck + max(0, int(self.ch.etat_classe.get("fragments_possibilite", 0) or 0))

    def possibility_name(self) -> str:
        return "Faveur de la fortune" if "faveur_fortune" in self.ch.effets_actifs else "Fragment de possibilité"

    def spend_possibility(self) -> bool:
        left = self.possibility_left()
        if not left:
            return False
        if "faveur_fortune" in self.ch.effets_actifs:    # v62 : le sort prend fin
            self.remove_effect("faveur_fortune")
            return True
        self.ch.etat_classe["fragments_possibilite"] = left - 1
        if left == 1:
            self.remove_effect("fragments_possibilite")
        return True

    def max_damage_source(self, level: int, types: str = "") -> str:
        """v54 : état qui met au maximum les dés du prochain sort de dégâts ('' si aucun). `types` : types de dégâts du
        sort (v71 : Fureur destructrice, foudre et tonnerre seulement)."""
        if "fureur_destructrice" in self.ch.effets_actifs and any(x in norm(types) for x in ("foudre", "tonnerre")):
            return "fureur_destructrice"
        if "surcharge_magique" in self.ch.effets_actifs and 1 <= int(level or 0) <= 5:
            return "surcharge_magique"
        if "potion_puissance_max" in self.ch.effets_actifs and int(level or 0) <= 4:
            return "potion_puissance_max"
        if "pic_degats_max" in self.ch.effets_actifs:
            return "pic_degats_max"
        return ""

    def apply_max_damage(self, res: dict) -> str:
        """v54 : dés au maximum sur les dégâts d'un sort (Potion de puissance maximale, Pic de magie sauvage).
        L'état est consommé par le premier sort qui inflige des dégâts. Renvoie le nom de l'état utilisé."""
        specs = [res.get(k) for k in ("degats", "rayon_degats", "rayon_premier", "explosion") if res and res.get(k) is not None]
        key = self.max_damage_source(res.get("niveau", 0), " ".join(str(s.damage_type) for s in specs)) if specs else ""
        if not key:
            return ""
        label = FX.EFFECTS[key]["nom"]
        for spec in specs:
            spec.maximise = True
            spec.note = ((spec.note + " — ") if spec.note else "") + label + " : chaque dé au maximum."
        self.remove_effect(key)
        return label

    def drink_youth_elixir(self, rng=None, roll: Optional[int] = None) -> str:
        """v54 : Élixir de jouvence — 1d6+6 ans de moins (minimum 13) ; chaque nouvelle dose a 10 % de chance
        cumulative de faire vieillir d'autant. Le résultat est noté dans les notes de campagne."""
        rng = rng or random
        drunk = int(self.ch.etat_classe.get("elixirs_jouvence", 0) or 0)
        self.ch.etat_classe["elixirs_jouvence"] = drunk + 1
        years = roll if roll is not None else rng.randint(1, 6) + 6
        older = drunk > 0 and rng.randint(1, 100) <= 10 * drunk
        total = int(self.ch.etat_classe.get("jouvence_ans", 0) or 0) + (years if older else -years)
        self.ch.etat_classe["jouvence_ans"] = total
        text = "{} de {} ans (1d6 + 6){} — bilan des élixirs : {:+d} ans d'âge physique (minimum 13 ans)".format(
            "vieillissement" if older else "rajeunissement", years,
            " — malchance ({} % de risque)".format(10 * drunk) if older else
            " (risque de {} % évité)".format(10 * drunk) if drunk else "", total)
        line = "Élixir de jouvence : " + text + "."
        notes = self.ch.notes or ""                       # ajout en fin : le texte existant reste intact
        self.ch.notes = notes + ("" if not notes or notes.endswith("\n") else "\n") + line
        return text

    def use_consumable(self, source: str, index: int, rng=None, roll: Optional[int] = None,
                       choice: str = "") -> str:
        """
        Boit / applique un consommable et déclenche son effet officiel (soins, état actif, purge des états
        néfastes...). Le consommable est retiré de l'inventaire. Renvoie un message lisible.
        """
        items = self.ch.equipement if source == "equipement" else self.ch.objets_magiques
        if not 0 <= index < len(items):
            return ""
        name = items[index]["nom"]
        if norm(name).startswith("elixir experimental"):   # v53 : élixir de l'Alchimiste
            msg = self.drink_elixir(name, rng)
            items[index]["qte"] = int(items[index].get("qte", 1)) - 1
            if items[index]["qte"] <= 0:
                items.pop(index)
            return msg
        kind, arg = M.potion_action(name)
        rng = rng or random
        before_keys = set(self.ch.effets_actifs)
        msg = name + " : "
        if kind == "soin":
            dice = re.match(r"(\d+)d(\d+)\+(\d+)", arg)
            n, sides, flat = (int(x) for x in dice.groups())
            total = roll if roll is not None else sum(rng.randint(1, sides) for _ in range(n)) + flat
            if "lueur_espoir" in self.ch.effets_actifs:   # v62 : Lueur d'espoir, chaque soin au maximum
                total = max(total, n * sides + flat)
                msg += "Lueur d'espoir, soin maximal : "
            before = self.ch.pv_actuels if self.ch.pv_actuels >= 0 else self.hp_max()
            self.ch.pv_actuels = min(self.hp_max(), before + total)
            msg += "{} ({}) → +{} PV".format(total, arg.replace("+", " + "), self.ch.pv_actuels - before)
        elif kind == "force":
            key = next((k for k in FX.EFFECTS if k.startswith("potion_force_") and
                        norm(FX.EFFECTS[k]["nom"]).replace("force de geant ", "") in norm(name)), None)
            if key:
                self.add_effect(key)
                msg += "état « {} » actif (1 heure)".format(FX.EFFECTS[key]["nom"])
        elif kind == "effet":
            self.add_effect(arg)
            msg += "état « {} » actif".format(FX.EFFECTS.get(arg, {}).get("nom", arg))
        elif kind == "purge":
            gone = [k for k in self.active_effect_keys() if k in arg]
            for k in gone:
                self.ch.effets_actifs = [x for x in self.ch.effets_actifs if x != k]
            msg += ("états retirés : " + ", ".join(FX.EFFECTS[k]["nom"] for k in gone)) if gone else \
                "aucun état néfaste à purger"
        elif kind == "antidote":
            self.ch.effets_actifs = [x for x in self.ch.effets_actifs if x != "empoisonne"]
            self.add_effect("antitoxine")
            msg += "poison purgé, avantage aux JS contre le poison (1 heure)"
        elif kind == "heroisme":
            self.ch.pv_temporaires = max(self.ch.pv_temporaires, 10)
            self.add_effect("ivresse_magique")
            msg += "10 PV temporaires et Bénédiction (1 heure)"
        elif kind == "resistance":
            types = M.damage_types_in(name)
            dtype = choice or (types[0] if types else "")
            if dtype in M.DAMAGE_TYPES:
                self.add_effect("resist_" + dtype)
                msg += "résistance aux dégâts {} (1 heure)".format(M.DAMAGE_TYPES[dtype][0])
            else:
                msg += "choisissez le type de dégâts de la potion (ajoutez l'état « Résistance (type) »)"
        elif kind == "poison":
            self.add_effect("empoisonne")
            msg += "empoisonné ! (3d6 dégâts de poison, JS Con DD 13 pour réduire)"
        elif kind == "affutage":                           # v54 : +3 à l'arme tranchante / perforante enduite
            weapons = self.sharpenable_weapons()
            target = choice if choice in weapons else (weapons[0] if weapons else "")
            if not target:
                return name + " : aucune arme tranchante ou perforante équipée — l'huile n'est pas utilisée"
            self.ch.etat_classe["huile_affutage"] = target
            self.add_effect("huile_affutage")
            msg += "{} : +3 aux jets d'attaque et de dégâts (1 heure)".format(target)
        elif kind == "possibilites":                       # v54 : deux fragments, un d20 de plus au choix
            if self.possibility_left():
                msg += "vous possédez déjà des fragments : la potion est sans effet"
            else:
                self.ch.etat_classe["fragments_possibilite"] = 2
                self.add_effect("fragments_possibilite")
                msg += "2 fragments de possibilité (8 heures) — bouton « Fragment » dans la fenêtre des jets"
        elif kind == "dragon":                             # v54 : forme de dragon adulte de l'espèce de l'écaille
            from .dragons import BY_COLOUR, DRAGONS
            colour = choice if choice in M.DRAGON_KINDS else ""
            profile = BY_COLOUR.get(colour, "")
            if profile and self.ch.forme_active:
                return name + " : vous êtes déjà transformé — mettez fin à la forme actuelle d'abord"
            self.add_effect("potion_majeste_dragons")
            dtype = M.DRAGON_KINDS.get(colour, "")
            if dtype and "immun_" + dtype not in self.ch.effets_actifs:
                self.add_effect("immun_" + dtype)
                if profile:                                # retirée avec la forme (fin anticipée, 0 PV)
                    self.ch.etat_classe["majeste_immunite"] = "immun_" + dtype
            self.ch.etat_classe["majeste_dragons"] = colour
            if profile:                                    # statblock du dragon : transformation complète
                self.ch.forme_active = profile
                self.ch.forme_type = "metamorphose"        # 6 caractéristiques et PV du dragon, comme Métamorphose
                self.ch.forme_pv = self.beast_hp_max(profile)
                d = DRAGONS[profile]
                msg += "vous devenez un {} pendant 1 heure — CA {}, {} PV, {}".format(
                    profile.lower(), d["ca"], self.ch.forme_pv, d["vitesse"])
            else:
                msg += "transformé en dragon adulte{} pendant 1 heure — statistiques du dragon (MJ){}".format(
                    " " + colour.lower() if colour else "",
                    ", immunité aux dégâts {}".format(M.DAMAGE_TYPES[dtype][0]) if dtype else "")
        elif kind == "livre":                              # v54 : manuels et traités — +2, maximum relevé de 2
            self.ch.bonus_divers[arg] = int(self.ch.bonus_divers.get(arg, 0) or 0) + 2
            msg += "après 48 heures d'étude, {} +2 (maximum relevé de 2) ; le livre perd sa magie pour un " \
                   "siècle".format(arg)
        elif kind == "jouvence":                           # v54 : -(1d6+6) ans, risque cumulatif de vieillir
            msg += self.drink_youth_elixir(rng, roll)
        else:
            msg += "effet narratif — voir la description de l'objet"
        for k in self.ch.effets_actifs:                    # effets apportés par le consommable : temporaires
            if k not in before_keys and k not in self.ch.effets_potions and k not in self.LONG_POTION_EFFECTS:
                self.ch.effets_potions.append(k)
        if source == "equipement":
            items[index]["qte"] = int(items[index].get("qte", 1)) - 1
            if items[index]["qte"] <= 0:
                items.pop(index)
        else:
            items.pop(index)
        return msg

    # ==================================================================================
    # Actions d'arme (BG3)
    # ==================================================================================
    def weapon_actions(self, slot: dict) -> list[dict]:
        w = self.db.weapons.get(slot.get("nom", ""))
        st = self.weapon_stats(slot)
        if not w or not st:
            return []
        # v52 : la botte (maîtrise d'arme 2024) exige la règle de la table ET la maîtrise de l'arme
        botte = self.botte_allowed(w["nom"], bool(st.get("maitrise", True)))
        return WA.weapon_action_rows(w, self.mod(st["carac"]), self.prof, botte=botte,
                                     extras=self.rule_active("actions_arme_bg3"))

    # ==================================================================================
    # Munitions
    # ==================================================================================
    @staticmethod
    def ammo_kind(weapon: dict) -> str:
        if not any(norm(p).startswith("munition") for p in weapon.get("proprietes", [])):
            return ""
        n = norm(weapon.get("nom", ""))
        return next((kind for frag, kind in AMMO_BY_WEAPON if frag in n), "munition")

    def ammo_options(self, slot: dict) -> list[dict]:
        """Munitions de l'inventaire compatibles avec l'arme : [{nom, qte, bonus, magique, description}]."""
        w = self.db.weapons.get(slot.get("nom", ""))
        kind = self.ammo_kind(w) if w else ""
        if not kind:
            return []
        out = []
        for it in self.ch.equipement:
            n = norm(it.get("nom", ""))
            if any(x in n for x in AMMO_EXCLUDE) or not (kind in n or "munition" in n):
                continue
            plus = re.search(r"\+(\d)", it["nom"])
            magic = self.db.magic_items.get(it["nom"]) if isinstance(self.db.magic_items, dict) else None
            out.append({"nom": it["nom"], "qte": int(it.get("qte", 0)), "bonus": int(plus.group(1)) if plus else 0,
                        "magique": bool(magic or plus),
                        "description": (magic or {}).get("description", "")})
        return out

    def selected_ammo(self, slot: dict) -> Optional[dict]:
        name = slot.get("munition", "")
        return next((a for a in self.ammo_options(slot) if a["nom"] == name), None) if name else None

    def shoot(self, slot: dict) -> str:
        """Tir : consomme une munition choisie (ou une munition ordinaire si aucune n'est choisie)."""
        opts = self.ammo_options(slot)
        if not opts and not self.ammo_kind(self.db.weapons.get(slot.get("nom", ""), {})):
            return ""
        target = self.selected_ammo(slot) or next((a for a in opts if not a["magique"] and a["qte"] > 0), None)
        if target is None:
            return "Aucune munition compatible dans l'inventaire."
        item = next(i for i in self.ch.equipement if i["nom"] == target["nom"])
        if int(item.get("qte", 0)) <= 0:
            return f"Stock épuisé : {target['nom']}."
        item["qte"] = int(item["qte"]) - 1
        self.note_shot(target["nom"])                    # v52 : récupération en fin de combat
        return f"{target['nom']} tiré(e) — reste {item['qte']}."

    # ==================================================================================
    # Réactions
    # ==================================================================================
    def known_spell_names(self) -> list[str]:
        names = []
        modes = {c["classe"]: c["mode"] for c in self.casters()}
        for cls, spells in self.ch.sorts.items():
            for s in spells:
                if s.get("prepare", False) or modes.get(cls) == "known":
                    names.append(s["nom"])
        for e in self.ch.classes:
            names += self.domain_spells(e)
        names += [s["nom"] for s in self.racial_spells() if s["debloque"]]
        names += [g["nom"] for g in self.granted_spells()]
        return list(dict.fromkeys(names))

    def vengeful_soul(self) -> bool:
        """Âme vengeresse (Paladin, Serment de vengeance niv. 15) : une réaction pour frapper la cible du vœu qui attaque."""
        return any(n.startswith("ame vengeresse") for n in self.unlocked_feature_names())

    def reflects_psychic(self) -> bool:
        """Bouclier mental (Occultiste, Grand Ancien niv. 10) : qui inflige des dégâts psychiques en subit autant."""
        return self.class_level("Occultiste") >= 10 and any(n.startswith("bouclier mental") for n in self.unlocked_feature_names())

    def vigilant_defender(self) -> bool:
        """v81 : Cavalier 18 : une réaction de plus, au tour de chaque autre créature, pour l'attaque d'opportunité seulement."""
        return self._sub_level("Guerrier", "cavalier") >= 18

    def reactions(self) -> list[dict]:
        """Réactions disponibles : [{cle, nom, icone, source, declencheur, effet}]."""
        out = [{"cle": "opportunite", "nom": "Attaque d'opportunité", "icone": "⚔", "source": "Règle de base (PHB)",
                "declencheur": "Une créature hostile que vous voyez quitte votre allonge.",
                "effet": "Une attaque au corps à corps contre elle, avant qu'elle ne sorte de votre allonge."}]
        if self.vengeful_soul():
            out[0]["effet"] += (" Âme vengeresse : aussi quand la créature sous votre Vœu d'hostilité vient d'attaquer (touché ou "
                                "raté), si elle est à votre portée.")
        if self.vigilant_defender():
            out[0]["effet"] += (" Défenseur vigilant : une fois au tour de chaque autre créature, sans dépenser votre réaction.")
        for name in self.known_spell_names():
            spell = self.db.find_spell(name)
            if spell and "reaction" in norm(spell.get("temps", "")):
                out.append({"cle": "sort:" + spell["nom"], "nom": spell["nom"], "icone": "✦",
                            "source": "Sort de niveau {}".format(spell["niveau"]) if spell["niveau"] else "Sort mineur",
                            "declencheur": spell.get("temps", ""), "effet": spell.get("description", "")})
        seen = set()
        for e in self.ch.classes:
            for f in self.features(e):
                if not f["debloque"]:
                    continue
                n = norm(f["nom"])
                curated = next((c for c in REACTION_FEATURES if c[0] in n), None)
                generic = ("votre reaction" in norm(f["description"]) or "par une reaction" in norm(f["description"])) \
                    and not n.startswith("style de combat") and n not in ("armure parachevee", "defenseur vigilant", "pouvoirs psioniques",
                                                                           "manifestation d'un echo")
                # (Protection / Interception : voir plus bas ; Armure parachevée : tuile « Attraction » du Gardien)
                if (curated or generic) and f["nom"] not in seen:
                    seen.add(f["nom"])
                    out.append({"cle": "apt:" + f["nom"], "nom": f["nom"], "icone": curated[1] if curated else "⚡",
                                "source": "{} niv. {}".format(f["source"], f["niveau"]),
                                "declencheur": curated[2] if curated else "Voir la description de l'aptitude.",
                                "effet": curated[3] if curated else f["description"]})
        for feat in self.chosen_feats():
            c = next((c for c in REACTION_FEATS if c[0] in norm(feat)), None)
            if c and not (c[0] == "tueur de mages" and "2024" in feat):   # v72 : plus de réaction en 2024
                out.append({"cle": "don:" + feat, "nom": feat, "icone": c[1], "source": "Don",
                            "declencheur": c[2], "effet": c[3]})
        for feat, spec in self.feat_specs():             # v52 : réactions des dons du registre (Duelliste défensif)
            if spec.get("reaction") and not any(o["cle"] == "don:" + feat for o in out):
                icon, trig, eff = spec["reaction"]
                out.append({"cle": "don:" + feat, "nom": feat, "icone": icon, "source": "Don", "declencheur": trig,
                            "effet": eff})
        out += self.race_reactions()                     # Endurance de pierre, Esquive hadozi, Gambade heureuse…
        for style, icon, trig, eff in REACTION_STYLES:
            if self.style_active(style):
                out.append({"cle": "style:" + style, "nom": style, "icone": icon, "source": "Style de combat",
                            "declencheur": trig, "effet": eff})
        return out

    def use_reaction(self, key: str) -> None:
        """Clic sur une réaction : la marque utilisée pour ce round (un second clic l'annule)."""
        self.clear_new("reac:" + key)
        self.ch.reaction_utilisee = "" if self.ch.reaction_utilisee == key else key

    def new_round(self) -> list[str]:
        """Début de votre tour : réaction, action, action bonus et déplacement de nouveau disponibles (v30) ;
        renvoie les effets appliqués automatiquement (v52)."""
        self.ch.reaction_utilisee = ""
        if ((self.ch.etat_classe or {}).get("sort_impact") or {}).get("lame"):
            self.ch.etat_classe.pop("sort_impact")       # Lame retentissante lancée sans attaquer : perdue
        self.shadow_fades()
        self.absorption_turn()                           # v78 : Absorption des éléments
        applied = self.subclass24_turn_start()           # v52 : Héros du champ d'honneur, Ralliement héroïque
        applied = list(applied) + self.surge_turn_start()   # v53 : un pic par tour ; régénérations de la table
        if self.reprieve() == "sursis_samourai":         # v81 : tour supplémentaire oublié en cours
            applied = list(applied) + [self.end_reprieve()]
        elif self.reprieve():
            self.etat["sursis"] = 1                      # Inexorable martyr : finit avec ce tour-ci
        self.ch.tour_action = self.ch.tour_bonus = False
        self.ch.tour_attaques = 0
        self.ch.tour_deplacement = 0.0
        self.ch.tour_utilises = []                       # Attaque sournoise… : de nouveau disponibles
        self.etat.pop("feinte", None)                    # v70 : Attaque avec feinte, « ce tour »
        ending = [k for k in self.ch.effets_actifs if norm(FX.EFFECTS.get(k, {}).get("duree", "")).startswith(
            ("jusqu'au debut de votre prochain tour", "jusqu'a la fin du tour"))]   # Bouclier, Esquiver, Foncer…
        for k in ending:
            self.remove_effect(k)
        ending = [FX.EFFECTS[k]["nom"] for k in ending] + self.tick_effects(1)    # v52 : durées en rounds
        if "champion_antique" in self.ch.effets_actifs and self.ch.pv_actuels > 0:   # v55 : 10 PV par tour
            applied = list(applied) + ["Champion antique : +{} PV".format(self.heal(10))]
        applied = list(applied) + self.vecna_turn_start()   # v77 : 1d10 PV avec l'Œil et la Main
        if ending:
            applied = list(applied) + ["Fin de : " + ", ".join(ending)]
        return applied

    # ==================================================================================
    # Concentration et lancement de sorts
    # ==================================================================================
    def concentration_conflict(self, spell_name: str) -> str:
        """Nom du sort dont la concentration serait rompue en lançant `spell_name` ('' si aucun conflit)."""
        spell = self.db.find_spell(spell_name)
        if not spell or not spell.get("concentration"):
            return ""
        current = self.ch.concentration
        return current if current and current != spell["nom"] else ""

    def break_concentration(self) -> str:
        old = self.ch.concentration
        if old:
            linked = self.ch.concentration_effet
            self.ch.effets_actifs = [k for k in self.ch.effets_actifs
                                     if k != linked and not (FX.EFFECTS.get(k, {}).get("concentration")
                                                             and norm(FX.EFFECTS[k]["nom"]).startswith(norm(old)))]
            if linked == "hate":                       # fin de Hâte : un tour de léthargie (PHB)
                self.add_effect("lethargie")
        self.ch.concentration = ""
        self.ch.concentration_cible = ""
        self.ch.concentration_effet = ""
        if old and self.is_polymorph(old) and self._own_polymorph():
            self.end_form()                               # concentration rompue : la Métamorphose prend fin
        if old and hasattr(self, "dismiss_concentration_summons"):
            self.dismiss_concentration_summons(old)       # v54 : les créatures convoquées disparaissent
        return old

    def pact_slots_first(self) -> bool:
        """v53 — multiclasse avec l'occultiste : à niveau égal, dépenser d'abord l'emplacement de Pacte (récupéré au
        repos court) plutôt que celui de l'autre classe (réglage de la fiche, onglet Magie)."""
        return bool((self.ch.etat_classe or {}).get("pacte_d_abord"))

    def set_pact_slots_first(self, value: bool) -> None:
        self.ch.etat_classe = dict(self.ch.etat_classe or {}, pacte_d_abord=bool(value))

    def has_mixed_slots(self) -> bool:
        """Emplacements de Pacte ET emplacements d'une autre classe (Occultiste / Paladin…)."""
        return bool(self.pact()[0]) and any(self.spell_slots())

    def lowest_free_slot(self, level: int) -> Optional[str]:
        """« slot:N » (emplacement de niveau N) ou « pacte » : le plus bas disponible de niveau ≥ level. v53 : le
        Pacte est comparé à niveau égal (avant, un emplacement de classe de niveau supérieur passait devant) ; à
        égalité, le réglage « Pacte d'abord » décide."""
        slots = self.spell_slots()
        cands = [(lvl, 1 if self.pact_slots_first() else 0, f"slot:{lvl}") for lvl in range(level, 10)
                 if lvl - 1 < len(slots) and self.ch.emplacements_utilises[lvl - 1] < slots[lvl - 1]]
        count, plvl = self.pact()
        if count and plvl >= level and self.ch.pacte_utilises < count:
            cands.append((plvl, 0 if self.pact_slots_first() else 1, "pacte"))
        return min(cands)[2] if cands else None

    # ------------------------------------------------------------------ sorts de buff (style BG3)
    def buff_options(self, spell_name: str) -> list[str]:
        """Effets bénéfiques que le sort peut appliquer (plusieurs : Agrandissement / Rapetissement, Amélioration
        de caractéristique…)."""
        if not hasattr(self.db, "_spell_buffs"):
            self.db._spell_buffs = M.spell_buffs(self.db)
        spell = self.db.find_spell(spell_name)
        if not spell:
            return []
        out = list(self.db._spell_buffs.get(R.spell_key(spell["nom"]), []))   # v53 : 2024 aussi
        return [k for k in out if M.BS.EDITION.get(k, "(2024)" in spell["nom"]) == ("(2024)" in spell["nom"])]

    def spell_is_personal(self, spell_name: str) -> bool:
        """Portée « personnelle » (Bouclier, Flou, Esprits gardiens…) ou sort de zone centré sur le lanceur."""
        spell = self.db.find_spell(spell_name)
        if not spell:
            return False
        if R.spell_key(spell["nom"]) in M.BS.GROUP:      # v61 : Aura sacrée… : le lanceur et les alliés choisis
            return False
        if norm(spell.get("portee", "")).startswith("personnel") or R.spell_key(spell["nom"]) in M.PERSONAL_BUFFS:
            return True
        buffs = self.buff_options(spell_name)                    # Maléfice, Marque du chasseur : l'effet bénéfique
        return bool(buffs) and all(k.endswith("_lanceur") for k in buffs)   # est sur le lanceur, la cible est un ennemi

    def buff_target_count(self, spell_name: str, slot_level: int = 0) -> int:
        """Nombre de créatures qu'un sort de buff peut viser avec cet emplacement (Bénédiction : 3, +1 par niveau
        au-dessus du 1er ; Aide : 3 ; Vol : 1, +1 par niveau au-dessus du 3e…). Portée personnelle : 1 (soi)."""
        spell = self.db.find_spell(spell_name)
        if not spell or self.spell_is_personal(spell_name):
            return 1
        base, above, above_2024 = M.BUFF_TARGETS.get(R.spell_key(spell["nom"]), (1, 0, 0))
        from .editions import item_edition
        step = above_2024 if item_edition(spell) == 2024 else above
        level = max(int(spell.get("niveau") or 0), int(slot_level or 0))
        return base + (level - step if step and level > step else 0)

    def slot_plan(self, level: int) -> dict:
        """Emplacement qui sera utilisé : {niveau, exact, pacte, disponible}. Repli sur un niveau supérieur."""
        if level <= 0:
            return {"niveau": 0, "exact": True, "pacte": False, "disponible": True}
        slot = self.lowest_free_slot(level)
        if slot is None:
            return {"niveau": None, "exact": False, "pacte": False, "disponible": False}
        if slot == "pacte":
            plvl = self.pact()[1]
            return {"niveau": plvl, "exact": plvl == level, "pacte": True, "disponible": True}
        n = int(slot[5:])
        return {"niveau": n, "exact": n == level, "pacte": False, "disponible": True}

    def cast_spell(self, spell_name: str, use_slot: bool = True, target: str = "", effect: str = "",
                   slot_level: int = 0, rng=None, ritual: str = "") -> dict:
        """
        Lance un sort : dépense le plus petit emplacement disponible (sorts de niveau 1+) et, pour un sort de
        concentration, remplace la concentration en cours (l'interface a demandé confirmation avant).
        `ritual` (v54) : "rituel" (+10 minutes, sans emplacement) ou "rituel_rapide" (Grimoire éveillé : temps
        normal, 1 / repos long) — le sort reste à son niveau de base.
        Renvoie {ok, message, emplacement}.
        """
        spell = self.db.find_spell(spell_name)
        if not spell:
            return {"ok": False, "message": f"Sort introuvable : {spell_name}", "emplacement": None}
        if norm(spell["nom"]).startswith("armure de mage") and isinstance(self.ch.etat_classe, dict):
            self.ch.etat_classe.pop("armure_mage_pic", None)   # v53 : lancé normalement, sans bonus du pic
        self.clear_new("sort:" + spell["nom"])           # v52 : badge « Nouveau »
        block = self.spell_block_reason()
        if block:
            return {"ok": False, "emplacement": None, "message": block[1]}
        if ritual and not spell.get("rituel"):
            ritual = ""
        if ritual == "rituel" and self.in_combat():
            return {"ok": False, "emplacement": None,
                    "message": "Impossible en combat : un rituel prend 10 minutes d'incantation."}
        if ritual == "rituel_rapide":
            from .rituals import QUICK_RITUAL
            if self.quick_ritual_left() <= 0:
                return {"ok": False, "emplacement": None,
                        "message": "Grimoire éveillé : déjà utilisé — récupéré au repos long."}
            self.ch.ressources_utilisees[QUICK_RITUAL] = int(self.ch.ressources_utilisees.get(QUICK_RITUAL, 0)) + 1
        if ritual:
            use_slot = False
        refused = self.effect_blocked(effect) if effect.startswith("talent_") and target != "allie" else ""
        if refused:                                      # v62 : compétence non maîtrisée — rien n'est dépensé
            return {"ok": False, "emplacement": None, "message": refused}
        slot = None
        if spell["niveau"] and use_slot:
            slot = self.lowest_free_slot(max(spell["niveau"], int(slot_level or 0)))   # niveau choisi (surclassement)
            if slot is None:
                return {"ok": False, "emplacement": None,
                        "message": "Aucun emplacement de niveau {} ou plus disponible.".format(spell["niveau"])}
            if slot == "pacte":
                self.ch.pacte_utilises += 1
            else:
                self.ch.emplacements_utilises[int(slot[5:]) - 1] += 1
        if norm(spell.get("temps", "")).startswith(("1 action", "action")) and "bonus" not in norm(spell.get("temps", "")):
            self.mark_per_turn("sort_action" if spell["niveau"] else "mineur_action")   # v81 : Magie de guerre
        msg = "{} lancé".format(spell["nom"])
        if ritual == "rituel":
            msg += " en rituel (+10 minutes d'incantation, sans emplacement)"
        elif ritual == "rituel_rapide":
            msg += " en rituel au temps d'incantation normal (Grimoire éveillé, sans emplacement)"
        cast_level = spell["niveau"]
        if slot:
            cast_level = self.pact()[1] if slot == "pacte" else int(slot[5:])
            msg += " (emplacement de Pacte, niveau {}{})".format(
                cast_level, ", niveau supérieur" if cast_level > spell["niveau"] else "") if slot == "pacte" else \
                " (emplacement de niveau {}{})".format(cast_level, ", niveau supérieur" if cast_level > spell["niveau"]
                                                       else "")
        if slot and 1 <= cast_level <= 4 and self.feat_flag("memoire_sorts"):    # v52 : Faveur de mémoire des sorts
            roll = (rng or random).randint(1, 4)
            if roll == cast_level:
                if slot == "pacte":
                    self.ch.pacte_utilises = max(0, self.ch.pacte_utilises - 1)
                else:
                    self.ch.emplacements_utilises[cast_level - 1] -= 1
                msg += " — Faveur de mémoire des sorts : 1d4 = {}, emplacement conservé".format(roll)
            else:
                msg += " — Faveur de mémoire des sorts : 1d4 = {}, emplacement dépensé".format(roll)
        vals = self.spell_values(spell["nom"], cast_level) if spell["niveau"] else None
        if vals and vals.get("degats"):                  # dégâts au niveau réellement lancé (surclassement)
            msg += " — Dégâts : {} {}".format(vals["degats"], vals.get("type_degats", "")).rstrip()
        elif vals and vals.get("soins"):
            msg += " — Soins : {} PV".format(vals["soins"])
        if spell.get("concentration"):
            old = self.break_concentration()
            self.ch.concentration = spell["nom"]
            self.ch.concentration_cible = target or "soi"
            self.ch.effets_rounds.pop("concentration", None)
            self.start_effect_timer("concentration", self.spell_rounds(spell))   # v52
            msg += " — concentration" + (f" (remplace {old})" if old and old != spell["nom"] else "")
        harmful = bool(spell.get("test") or spell.get("degats") and
                       not norm(spell.get("portee", "")).startswith("personnel"))
        fragile = [k for k in M.BS.FRAGILE if k in self.ch.effets_actifs and
                   (k != "sanctuaire" or harmful or self.sheet_edition == 2024)]
        if effect and target != "allie":              # sur soi : les bonus s'appliquent à la fiche
            extra = self.apply_spell_effect(effect, cast_level, "(2024)" in spell["nom"], rng)[1]
            self.start_effect_timer(effect, self.spell_rounds(spell) or None)   # v52 : durée du sort
            if spell.get("concentration"):
                self.ch.concentration_effet = effect
            msg += " — effet « {} » actif sur vous".format(FX.EFFECTS[effect]["nom"]) + (" ({})".format(extra) if extra else "")
        elif target == "allie":
            msg += " — lancé sur un allié (aucun bonus sur votre fiche)"
        if slot and "constellation_calice" in self.ch.effets_actifs and (spell.get("soins") or norm(
                spell["nom"]).replace(" (2024)", "") in ("guerison", "guerison de groupe")):   # v69 : Calice
            self.etat["calice"] = 1
            msg += " — Calice : la tuile « Calice : soin » rend des PV en plus, à vous ou à une créature à 9 m"
        if effect == "armure_agathys" and target != "allie":   # v61 : froid rendu à qui vous touche au contact
            self.ch.etat_classe["agathys"] = 5 * max(1, cast_level)
        for key in fragile:                              # v61 : lancer un sort rompt l'Invisibilité (et le Sanctuaire)
            if key != effect and key in self.ch.effets_actifs:
                msg += " — " + self.end_fragile(key).rstrip(".")
        if "cache" in self.ch.effets_actifs:             # v52 : lancer un sort met fin à l'état Caché
            self.remove_effect("cache")
            msg += " — vous n'êtes plus caché"
        self.log("Sort lancé : {}{}".format(spell["nom"], (" (emplacement de Pacte, niveau {})" if slot == "pacte" else " (emplacement de niveau {})").format(
            cast_level) if slot else " (rituel)" if ritual else ""))   # v52 : journal de session
        ward_before = self.ward()["pv"] if self.abjurer_level() >= 2 else None
        self.after_spell_cast(spell, cast_level)         # v53 : excès de magie sauvage, Égide arcanique
        if ward_before is not None and self.ward()["active"] and self.ward()["pv"] != ward_before:
            msg += " — Égide arcanique : {} / {} PV".format(self.ward()["pv"], self.ward()["max"])
        if getattr(self, "surge_due", False):
            msg += " — Marée du chaos : excès de magie sauvage !"
        if getattr(self, "surge_check", None):            # v53 : d20 de magie sauvage (règle de la table)
            msg += " — magie sauvage : d20 (pic sur {})".format(
                "1" if self.surge_check["seuil"] == 1 else "1 à {}".format(self.surge_check["seuil"]))
        return {"ok": True, "message": msg + ".", "emplacement": slot, "niveau": cast_level}

    # ==================================================================================
    # Repos
    # ==================================================================================
    def hit_dice_pool(self) -> list[dict]:
        out = []
        for die, total in sorted(self.hit_dice().items(), key=lambda kv: -R.die_sides(kv[0])):
            used = min(total, int(self.ch.des_vie_utilises.get(die, 0)))
            out.append({"de": die, "total": total, "utilises": used, "restants": total - used})
        return out

    def spend_hit_die(self, die: str, roll: Optional[int] = None, rng=None) -> Optional[dict]:
        """Dépense un dé de vie : PV regagnés = jet + modificateur de Constitution (minimum 0)."""
        pool = next((p for p in self.hit_dice_pool() if p["de"] == die), None)
        if not pool or pool["restants"] <= 0:
            return None
        sides = R.die_sides(die)
        roll = roll if roll is not None else (rng or random).randint(1, sides)
        if self.worn_item("Perceur"):                   # v54 : Perceur — maximum de chaque dé de vie dépensé
            roll = sides
        con = self.mod("Constitution")
        floor = max(2, 2 * con) if any(norm(f) == "dur a cuire" for f in self.chosen_feats()) else 0
        gain = max(0, max(roll, floor) + con)            # v54 : Dur à cuire — résultat du dé au moins 2 × Con
        wound = any(norm(a["item"].get("nom", "")).startswith("amulette de cicatrisation")
                    for a in self.active_magic_items())
        if wound:
            gain *= 2                                    # v54 : Amulette de cicatrisation — PV doublés
        before = self.ch.pv_actuels if self.ch.pv_actuels >= 0 else self.hp_max()
        self.ch.pv_actuels = min(self.hp_max(), before + gain)
        self.ch.des_vie_utilises[die] = pool["utilises"] + 1
        return {"de": die, "jet": roll, "con": con, "gain": self.ch.pv_actuels - before,
                "dur_a_cuire": floor > roll, "double": wound}

    def short_rest_recharges(self) -> list[str]:
        out = []
        if self.pact()[0]:
            out.append("Emplacements de Magie de pacte")
        if self.class_level("Moine") >= 2:
            out.append("Points de ki")
        one = self.sheet_edition == 2024                 # v52 : 2024 — une utilisation au repos court
        if self.class_level("Barbare") and one:
            out.append("1 rage")
        if self.class_level("Druide") >= 2:
            out.append("1 Forme sauvage" if one else "Formes sauvages")
        if self.class_level("Guerrier"):
            out.append(("1 Second souffle" if one else "Second souffle") +
                       (" et Fougue" if self.class_level("Guerrier") >= 2 else ""))
        if self.class_level("Clerc") >= 2 or self.class_level("Paladin") >= 3:
            out.append("1 Conduit divin" if one else "Conduit divin")
        if self.class_level("Barde") >= 5:
            out.append("Inspiration bardique (Source d'inspiration)")
        if self.class_level("Magicien"):
            out.append("Restauration arcanique possible (une fois par jour, à gérer dans l'onglet Magie)")
        if self.class_level("Ensorceleur") >= 20:
            out.append("4 points de sorcellerie (Restauration de sorcellerie)")
        out.append("Actions d'arme (1 utilisation par repos court)")
        out += ["{} (race)".format(t["label"]) for t in self.race_action_trackers() if t["recover"] == "repos court"]
        out += self.musician_note()
        return out

    # ------------------------------------------------------------------ v52 : inspiration héroïque automatique
    def resourceful(self) -> bool:
        """Ingénieux (Humain 2024) : inspiration héroïque à chaque repos long."""
        return any(norm(c.get("nom", "")) in ("ingenieux", "resourceful") for c in self.race_capacities())

    def musician_note(self) -> list[str]:
        """Musicien (2024) : à la fin d'un repos, inspiration héroïque à des alliés (rappel, pas sur votre fiche)."""
        if not any(norm(f).startswith("musicien") for f in self.chosen_feats()) or self.sheet_edition != 2024:
            return []
        return ["Musicien : jouez un air pour donner l'inspiration héroïque à {} allié(s)".format(self.prof)]

    def long_rest_recharges(self) -> list[str]:
        out = ["Points de vie au maximum", "Tous les dés de vie" if self.sheet_edition == 2024 else
               "Moitié des dés de vie (minimum 1)", "Tous les emplacements de sorts"]
        for cls, label in (("Barbare", "Rages"), ("Moine", "Points de ki"), ("Druide", "Formes sauvages"),
                           ("Ensorceleur", "Points de sorcellerie"), ("Paladin", "Imposition des mains et Sens divin")):
            if self.class_level(cls):
                out.append(label)
        out += ["{} (race)".format(t["label"]) for t in self.race_action_trackers()]
        if self.resourceful():
            out.append("Inspiration héroïque (Ingénieux)")
        out += self.musician_note()
        if any(k.startswith("epuisement_") for k in self.ch.effets_actifs):
            out.append("Épuisement réduit d'un niveau")
        out.append("Concentration et réaction réinitialisées")
        return out

    def rations_available(self) -> int:
        return sum(int(i.get("qte", 0)) for i in self.ch.equipement if norm(i.get("nom", "")).startswith("ration"))

    def consume_ration(self) -> bool:
        for it in self.ch.equipement:
            if norm(it.get("nom", "")).startswith("ration") and int(it.get("qte", 0)) > 0:
                it["qte"] = int(it["qte"]) - 1
                return True
        return False

    def darkvision(self) -> dict:
        """Vision dans le noir : {portee (m, 0 = vision normale), source, superieure, detail}.
        Lue dans les traits de l'espèce / sous-espèce ; le sort « Vision dans le noir » actif donne 18 m au moins."""
        best, src, text = 0.0, "", ""
        for c in self.race_capacities():
            n, d = norm(c.get("nom", "")), norm(c.get("description", ""))
            if "vision dans le noir" not in n and "dans le noir" not in d:
                continue
            m = re.search(r"(\d+(?:[.,]\d+)?)\s*(?:m\b|metres)", d)
            dist = float(m.group(1).replace(",", ".")) if m else 18.0
            if dist > best:
                best, src, text = dist, c["nom"], c.get("description", "")
        cls_dv, cls_src = self.class_passive_darkvision()   # v53 : Yeux de la nuit, Yeux de ténèbres
        if cls_dv > best:
            best, src, text = cls_dv, cls_src, "Vision dans le noir à {:g} m ({}).".format(cls_dv, cls_src)
        from .subclass_features import RUNE_DARKVISION
        if "Rune de la pierre" in self.known_runes() and best < RUNE_DARKVISION:    # v58
            best, src, text = RUNE_DARKVISION, "Rune de la pierre", "Vision dans le noir à 36 m (Rune de la pierre)."
        sub_dv = self.subclass_darkvision() or self.subclass24_darkvision()     # v52 : Vision ombreuse, Chouette
        if sub_dv:
            gain = sub_dv if (best == 0 or self._ed24) else 9.0
            best, src = best + gain if best else sub_dv, "Vision ombreuse (Traqueur des ténèbres)"
        for label, fx in self.class_passive_entries():   # Arts des ombres (2024), Enfant des ténèbres
            if fx.get("vision_plus"):
                best, src = (best + fx["vision_plus"], src + " + " + label) if best else (18.0, label)
        for f, spec in self.feat_specs():                # v54 : Adresse du géant des pierres (+18 m ou 18 m)
            plus = spec.get("vision_noir_plus", 0)
            if plus:
                best, src = (best + plus, src + " + " + f) if best else (float(plus), f)
        item_dv, item_src, item_plus = self.item_darkvision()   # v53 : Lunettes de nuit, Robe de vision totale
        if best and item_plus and best + item_plus >= item_dv:
            best, src = best + item_plus, src + " + " + item_src
        elif item_dv > best:
            best, src, text = item_dv, item_src, "Vision dans le noir à {:g} m (objet).".format(item_dv)
        if self.tattoo_darkvision() > best:              # v53 : Tatouage de Gisombre
            best, src, text = self.tattoo_darkvision(), "Tatouage de Gisombre", "Vision dans le noir à 18 m."
        if "yeux_nuit" in self.ch.effets_actifs and best < 90:   # v84 : partagée par un clerc du Crépuscule
            best, src, text = 90.0, "Yeux de la nuit (partagée)", "Vision dans le noir à 90 m (Yeux de la nuit)."
        if "vision_noir" in self.ch.effets_actifs and best < 18:
            best, src, text = 18.0, "Sort « Vision dans le noir »", "La cible voit dans les ténèbres jusqu'à 18 m."
        for key, src2, far in (("chair_adaptable_vision", "Chair adaptable", 18.0),
                               ("oeil_noir", "Troisième œil", 36.0 if self._ed24 else 18.0), ("pierre_vision", "Pierre du transmutateur", 18.0)):   # v78
            if key in self.ch.effets_actifs and best < far:
                best, src, text = far, src2, "Vision dans le noir à {:g} m ({}).".format(far, src2)
        magic = False
        if "pic_vision_noir" in self.ch.effets_actifs:   # v78 : pic de magie sauvage
            magic = True
            if best < 36:
                best, src = 36.0, "Pic : vision des ténèbres"
                text = "Vous voyez dans le noir, ténèbres magiques comprises."
        if "visage_astral" in self.ch.effets_actifs:     # v69 : Vision astrale
            magic = True
            if best <= 36:
                best, src = 36.0, "Visage astral"
                text = "Vous voyez normalement dans les ténèbres, magiques ou non, jusqu'à 36 m."
        if self.devils_sight():                          # manifestation occulte « Vision du diable »
            magic = True
            if best <= 36:
                best, src = 36.0, "Manifestation « Vision du diable »"
                text = "Vous voyez normalement dans les ténèbres, magiques ou non, jusqu'à 36 m."
            else:
                text += "\nVision du diable : ténèbres magiques comprises jusqu'à 36 m."
        for f, spec in self.feat_specs():                # v52 : Faveur de vision véritable, Discret (2024)
            if spec.get("vision_veritable"):
                text += "\nVision véritable {} m ({}).".format(spec["vision_veritable"], f)
            if spec.get("vision_aveugle"):
                text += "\nVision aveugle {} m ({}).".format(spec["vision_aveugle"], f)
        for line in self.class_senses():
            text += "\n" + line + "."
        for line in self.passive_senses():               # v53 : vision aveugle, perception des vibrations…
            text += "\n" + line + "."
        return {"portee": best, "source": src, "superieure": best >= 36, "detail": text.strip(), "magique": magic}

    def has_trance(self) -> bool:
        """Transe elfique (Elfe et ses sous-espèces, Drow, Eladrin…) : trait racial « Transe »."""
        return any(norm(c.get("nom", "")).startswith(("transe", "trance"))    # v80 : « Trance astrale »
                   for c in self.race_capacities())

    def trance_rule(self) -> tuple[int, int]:
        """v80 — (compétences, armes ou outils) dont la transe donne la maîtrise jusqu'au prochain repos long."""
        for c in self.race_capacities():
            d = norm(c.get("description", ""))
            if norm(c.get("nom", "")).startswith(("transe", "trance")) and "jusqu'a votre prochain repos long" in d:
                return (1, 1) if "maitrise d'une competence" in d else (0, 2) if "deux maitrises" in d else (0, 0)
        return 0, 0

    def trance_picks(self) -> tuple[list[str], list[str]]:
        """v80 — (compétences, armes ou outils) choisis pendant la dernière transe."""
        held = (self.ch.etat_classe or {}).get("transe")
        if not held:
            return [], []
        s, t = self.trance_rule()
        return [str(x) for x in held.get("competences") or []][:s], [str(x) for x in held.get("outils") or []][:t]

    def trance_options(self) -> dict:
        """v80 — ce que la fenêtre de repos long propose : compétences, armes et outils pas encore maîtrisés."""
        had = (self.ch.etat_classe or {}).pop("transe", None)      # sans les choix de la dernière transe
        try:
            tools = set(self.tool_proficiencies())
            profs = self.weapon_proficiencies()
            return {"competences": [r["nom"] for r in self.skill_rows() if not r["maitrise"]],
                    "outils": sorted({n for n, w in self.db.weapons.items() if n != "Mains nues" and w.get("categorie") and
                                      not R.weapon_proficient(n, w["categorie"], profs)}, key=norm) +
                    sorted({t["nom"] for t in self.db.tools} - tools, key=norm)}
        finally:
            if had is not None:
                self.ch.etat_classe["transe"] = had

    def set_trance(self, skills: list, tools: list) -> str:
        """v80 — maîtrises gagnées à la fin de la transe ; « » si rien n'est choisi."""
        s, t = self.trance_rule()
        opts = self.trance_options()
        skills = list(dict.fromkeys(x for x in skills if x in opts["competences"]))[:s]
        tools = list(dict.fromkeys(x for x in tools if x in opts["outils"]))[:t]
        self.etat.pop("transe", None)
        if skills or tools:
            self.etat["transe"] = {"competences": skills, "outils": tools}
        return "Transe — maîtrises jusqu'au prochain repos long : {}.".format(", ".join(skills + tools)) if skills or tools else ""

    def long_rest_minutes(self) -> int:
        """Durée du repos long : 4 heures sous Transe elfique, 8 heures sinon."""
        return 4 * 60 if self.has_trance() else LONG_REST_MIN

    def long_rest_warning(self) -> str:
        last = int(self.ch.dernier_repos_long)
        if last >= 0 and self.ch.temps_minutes - last < DAY:
            return ("Règle officielle : un seul repos long par période de 24 heures (dernier repos long : {})."
                    .format(self.time_text(last)))
        return ""

    def do_short_rest(self) -> None:
        if self.in_combat():                             # v54 : on ne se repose pas en combat
            self.end_combat()
        self.recover_thrown()                            # v54 : armes lancées ramassées
        self.rest_from_zero()                            # v52 : à 0 PV, on se réveille à 1 PV
        self.ch.effets_actifs = [k for k in self.ch.effets_actifs if k != "a_terre"]
        if self.ch.forme_active:
            self.end_form()                               # la forme sauvage prend fin avec le repos
        self.short_rest()
        self.break_concentration()                       # 1 heure : bien plus long que tout sort de concentration
        self.ch.ressources_utilisees.pop("souffle", None)
        self.purge_after_rest(long_rest=False)
        self.ch.reaction_utilisee = ""
        self.advance_time(SHORT_REST_MIN)
        vigor = self.celestial_vigor()
        self.last_rest_notes = [vigor] if vigor else []
        self.log("Repos court")

    def do_long_rest(self, eat_ration: bool = False, recharge_rolls: Optional[dict] = None,
                     elixir_rolls: Optional[list] = None, fed: bool = True, wake_hours: Optional[int] = None) -> None:
        """`fed` (v54) : le personnage a mangé et bu (2014 : condition pour retirer un niveau d'épuisement).
        `wake_hours` : 1d4 du réveil si le repos commence à 0 PV (il faut au moins 1 PV pour en profiter)."""
        self.last_rest_notes = []
        if self.in_combat():                             # v54 : on ne se repose pas en combat
            self.end_combat()
        self.recover_thrown()                            # v54 : armes lancées ramassées
        if self.ch.pv_actuels == 0:                      # v54 : 0 PV — réveil (1d4 h) avant le repos long
            self.last_rest_notes.append("À 0 PV, le repos long ne commence qu'au réveil : " +
                                        self.recover_from_stable(wake_hours))
        self.rest_from_zero()                            # v52 : à 0 PV, on se réveille à 1 PV
        self.ch.effets_actifs = [k for k in self.ch.effets_actifs if k != "a_terre"]
        if self.ch.forme_active:
            self.end_form()
        self._recharge_rolls = recharge_rolls             # v52 : recharges d'objets lancées par l'interface
        self.long_rest()
        self._recharge_rolls = None
        self.last_elixirs = {"crees": [], "disparus": []}
        if self.alchemist_level() or self.own_elixirs():  # v53 : élixirs expérimentaux de l'Alchimiste
            self.last_elixirs = self.long_rest_elixirs(elixir_rolls)
        exhaustion = sorted(k for k in self.ch.effets_actifs if k.startswith("epuisement_"))
        if exhaustion and not fed and self.sheet_edition != 2024:   # v54 : 2014 — il faut avoir mangé et bu
            self.last_rest_notes.append("Épuisement inchangé : sans nourriture ni boisson, le repos long ne retire "
                                        "pas de niveau d'épuisement (2014).")
            exhaustion = []
        if exhaustion:
            lvl = int(exhaustion[-1].split("_")[1])
            self.ch.effets_actifs = [k for k in self.ch.effets_actifs if not k.startswith("epuisement_")]
            if lvl > 1:
                self.ch.effets_actifs.append(f"epuisement_{lvl - 1}")
        self.break_concentration()
        self.purge_after_rest(long_rest=True)            # fin des effets temporaires (rage, sorts, potions...)
        self.ch.reaction_utilisee = ""
        if eat_ration:
            self.consume_ration()
        self.advance_time(self.long_rest_minutes())        # Transe elfique : 4 heures au lieu de 8
        self.ch.dernier_repos_long = self.ch.temps_minutes
        vigor = self.celestial_vigor()
        if vigor:
            self.last_rest_notes.append(vigor)
        self.log("Repos long")
        if self.resourceful():                             # v52 : Ingénieux (Humain 2024)
            self.ch.inspiration = True

    # ==================================================================================
    # Jets de d20 animés : description des bonus / malus de chaque jet (core/dice.py)
    # ==================================================================================
    def ability_check_spec(self, ab: str) -> "D.RollSpec":
        fx = self.check_mods(ab)
        detail = [(R.mod_label(ab), "{:+d}".format(self.mod(ab)))] + fx["detail"]
        spec = D.spec_from_detail("Test de " + ab, "test", detail, fx["avantage"], fx["desavantage"], fx["echec"])
        spec.ability = ab                                # v53 : avantages sous condition
        return self._apply_floors(spec, ab, "test")

    def skill_spec(self, name: str) -> "D.RollSpec":
        row = next(r for r in self.skill_rows() if r["nom"] == name)
        spec = D.spec_from_detail("{} ({})".format(name, row["carac"]), "competence", row["detail"],
                                  row["avantage"], row["desavantage"], row["echec"])
        spec.ability, spec.skill = row["carac"], name     # v53 : avantages sous condition
        return self._apply_floors(spec, row["carac"], "test", proficient=row["maitrise"])

    def save_spec(self, ab: str) -> "D.RollSpec":
        row = next(r for r in self.save_rows() if r["carac"] == ab)
        spec = D.spec_from_detail("Jet de sauvegarde de " + ab, "sauvegarde", row["detail"],
                                  row["avantage"], row["desavantage"], row["echec"])
        spec.ability = ab                                # v53 : avantages sous condition
        spec = self._apply_floors(spec, ab, "sauvegarde")
        if ab == "Dextérité" and self.ch.armure.get("bouclier") and any(
                feat_base_name(f) == "maitre des boucliers" for f in self.chosen_feats()):
            spec.note = (spec.note + " — " if spec.note else "") + "Maître des boucliers : + bonus du bouclier ({}) " \
                "contre un effet qui ne vise que vous".format(self.shield_bonus())
        if ab == "Dextérité":                            # v52 : Évasion, Esquive cavalière
            ev = self.evasion_note()
            if ev:
                spec.note = (spec.note + " — " if spec.note else "") + ev
        return self.aura_term(spec)                      # v78 : Aura de protection d'un allié

    def _apply_floors(self, spec, ab: str, kind: str, proficient: bool = False):
        """v52 : Talent fiable (compétence maîtrisée : d20 ≤ 9 → 10) et Puissance indomptable (total ≥ Force)."""
        if proficient and self.has_feature("talent fiable"):
            spec.d20_min, spec.floor_label = 10, "Talent fiable"
            spec.note = (spec.note + " — " if spec.note else "") + "Talent fiable : un d20 de 9 ou moins compte 10"
        if ab == "Charisme" and kind == "test" and "bagou" in self.active_effect_keys():   # v61
            spec.d20_min, spec.floor_label = 15, "Bagou"
            spec.note = (spec.note + " — " if spec.note else "") + "Bagou : un d20 inférieur à 15 compte 15"
        if ab in ("Intelligence", "Sagesse") and kind == "test" and "constellation_dragon" in self.ch.effets_actifs:
            self.dragon_floor(spec)                      # v69
        self.order_floor(spec)
        if ab == "Force" and self.has_feature("puissance indomptable") and (
                kind == "test" or self.sheet_edition == 2024):
            spec.total_min, spec.floor_label = self.score("Force"), "Puissance indomptable"
            spec.note = (spec.note + " — " if spec.note else "") + "Puissance indomptable : total au moins {}".format(
                self.score("Force"))
        return spec

    def order_floor(self, spec):
        """v78 : Transe de l'ordre (Âme mécanique) — d20 de 9 ou moins = 10 aux attaques, tests et JS."""
        if spec is not None and "transe_ordre" in self.ch.effets_actifs:
            if spec.d20_min < 10:
                spec.d20_min, spec.floor_label = 10, "Transe de l'ordre"
            spec.note = (spec.note + " — " if spec.note else "") + "Transe de l'ordre : un d20 de 9 ou moins compte 10"
        return spec

    @staticmethod
    def dragon_floor(spec) -> None:
        """v69 : Forme étoilée, constellation du Dragon — un d20 de 9 ou moins compte 10."""
        if spec.d20_min < 10:
            spec.d20_min, spec.floor_label = 10, "Dragon étoilé"
        spec.note = (spec.note + " — " if spec.note else "") + "Dragon étoilé : un d20 de 9 ou moins compte 10"

    def evasion_note(self) -> str:
        """Évasion (Moine 7, Roublard 7) / Esquive cavalière (Danse 14, 2024) : rappel sur les JS de Dextérité."""
        src = [n for n, frag in (("Évasion", "evasion"), ("Dérobade (Évasion)", "derobade"),
                                 ("Esquive totale", "esquive totale"),
                                 ("Esquive cavalière", "esquive cavaliere")) if self.has_feature(frag)]
        if not src:
            return ""
        return ("{} : contre un effet à demi-dégâts, réussite = aucun dégât, échec = moitié des dégâts"
                .format(" / ".join(dict.fromkeys(src))))

    def reckless_advantage(self, ability: str, melee: bool) -> bool:
        """v55 (demande utilisateur) : Attaque téméraire — avantage aux attaques au corps à corps utilisant la Force
        (ni à distance, ni lancées, ni avec la Dextérité, ni les sorts)."""
        return melee and ability == "Force" and "attaque_temeraire" in self.ch.effets_actifs

    def weapon_attack_spec(self, slot: dict) -> Optional["D.RollSpec"]:
        st = self.weapon_stats(slot)
        if not st:
            return None
        detail = [(R.mod_label(st["carac"]), "{:+d}".format(self.mod(st["carac"])))]
        if st["maitrise"]:
            detail.append(("Maîtrise", "{:+d}".format(self.prof)))
        if st["magique"]:
            detail.append(("Arme magique", "{:+d}".format(st["magique"])))
        detail += [(name, "{:+d}".format(n)) for name, n in st["bonus_toucher"]]   # v78 : Arme magique (sort), huile…
        if any(n.startswith("Archerie") for n in st["styles"]):
            detail.append(("Style Archerie", "+2"))
        if st.get("puissance"):                          # v52 : Tireur d'élite / Briseur d'armes lourdes
            detail.append(("Attaque puissante (−5 / +10)", "-5"))
        ammo = st.get("munition")
        if ammo and ammo.get("bonus"):
            detail.append(("Munition : " + ammo["nom"], "{:+d}".format(ammo["bonus"])))
        fx = self.attack_mods(slot.get("nom") != "Mains nues")
        note = "Dégâts si le coup porte : {} {}{}".format(
            st["degats"], st["type_degats"], " (critique : doublez les dés)" if st["degats"] else "")
        heavy = self.heavy_weapon_penalty(self.db.weapons.get(slot.get("nom", "")) or {})   # v53 : petite taille
        reckless = ["Attaque téméraire"] if self.reckless_advantage(st["carac"], not self.is_ranged_attack(slot)) \
            else []
        bite = ["Morsure vampirique (la moitié des PV ou moins)"] if slot.get("nom") == BITE and self.bite_bloodied() \
            else []                                       # v63
        spec = D.spec_from_detail("Attaque — " + st.get("affichage", st["nom"]), "attaque", detail + fx["detail"],
                                  list(fx["avantage"]) + reckless + bite + self.boon_advantage(st["carac"]),
                                  list(fx["desavantage"]) + ([heavy] if heavy else []), fx["echec"], note)
        spec.crit_min = min(self.crit_min(), self.item_crit_min(slot))   # v52 : Champion ; v53 : Lamelune…
        if "tranchant" in R.norm(st.get("type_degats", "")) and self.wears_magic("bavoir du boucher"):   # v77
            spec.crit_min = min(spec.crit_min, 19)
        if spec.crit_min < 20:
            spec.note += " — critique sur {}-20".format(spec.crit_min)
        return self.order_floor(spec)

    def weapon_action_spec(self, slot: dict, row: dict) -> Optional["D.RollSpec"]:
        """Jet d'attaque d'une action / botte d'arme : attaque normale de l'arme + rappel de l'effet et du DD."""
        spec = self.weapon_attack_spec(slot)
        if spec is None:
            return None
        spec.title = "{} — {} {}".format(spec.title, row.get("icone", ""), row.get("nom", "")).strip()
        bits = []
        if row.get("sauvegarde"):
            bits.append("Si l'attaque touche : JS de {} DD {}".format(
                row["sauvegarde"], row["dd"] if row.get("dd") is not None else "8 + maîtrise + mod."))
        effect = row.get("echec") if row.get("echec") not in (None, "", "—") else row.get("succes", "")
        if effect and effect != "—":
            bits.append(("Échec : " if row.get("sauvegarde") else "Effet : ") + effect)
        spec.note = " — ".join(bits + ([spec.note] if spec.note else []))
        return spec

    # v54 : actions d'arme à dégâts propres (au lieu des dégâts de l'arme) ou à dé supplémentaire
    WEAPON_ACTION_OWN_DAMAGE = {"frappe_pommeau": ("1d4", True, "contondant"),    # 1d4 + mod., contondant
                                "coup_cinglant": ("1d4", False, "tranchant")}     # claquement du fouet : 1d4
    WEAPON_ACTION_EXTRA_DIE = {"tenacite": ("1d4", "contondant"), "arret_coeur": ("1d6", "contondant"),
                               "preparation": ("1d6", "")}                         # "" : type de l'arme

    def weapon_action_damage_spec(self, slot: dict, row: dict) -> Optional["D.DamageSpec"]:
        """Dégâts d'une action d'arme : Frappe du pommeau = 1d4 + modificateur de l'arme (contondant), Coup cinglant
        = 1d4 tranchant ; Ténacité, Arrêt-cœur, Préparation = dégâts de l'arme + leur dé ; sinon dégâts de l'arme."""
        key = row.get("cle", "")
        own = self.WEAPON_ACTION_OWN_DAMAGE.get(key)
        if own:
            dice, with_mod, dtype = own
            st = self.weapon_stats(slot) or {}
            mod = self.mod(st.get("carac", "Force")) if with_mod else 0
            return D.DamageSpec("Dégâts — " + row.get("nom", ""), R.add_flat(dice, mod) if mod else dice, dtype)
        extra = self.WEAPON_ACTION_EXTRA_DIE.get(key)
        if extra:
            die, dtype = extra
            return self.weapon_damage_spec(slot, extra=die, extra_label="{}{}".format(
                row.get("nom", ""), " ({})".format(dtype) if dtype else ""))
        return self.weapon_damage_spec(slot)

    def spell_attack_spec(self, spell_name: str, class_name: str = "", slot_level: int = 0) -> Optional["D.RollSpec"]:
        """Jet d'attaque de sort (sorts au test « A » / « AC ») avec la caractéristique de la classe ou de la race."""
        spell = self.db.find_spell(spell_name)
        from .ranged import THROWN_LATER
        if not spell or spell.get("test") not in ("A", "AC") and norm(spell["nom"]) not in THROWN_LATER:
            return None                                  # v69 : l'éclair de la Sphère de tempête est une attaque
        override = getattr(self, "item_spell_override", None)     # v53 : objet à bonus d'attaque fixe
        if override and override.get("attaque") is None:
            override = None                              # objet à DD fixe seulement : attaque du personnage
        caster = self.caster(class_name) if class_name else None
        if caster is None:
            caster = next((c for c in self.casters() if c["liste"] in spell.get("classes", [])), None)
        if override:
            caster, ab = None, ""
        elif caster is not None:
            ab = caster["carac"]
        else:
            racial = next((r for r in self.racial_spells() if r["nom"] == spell["nom"]), None) or \
                self.feat_spell(spell["nom"])
            # sort accordé par le MJ à un personnage sans magie : maîtrise seule (Guide du MJ, objets magiques)
            ab = racial["carac"] if racial else self.casters()[0]["carac"] if self.casters() else ""
        detail = [("Bonus de l'objet", "{:+d}".format(override["attaque"]))] if override else \
            ([(R.mod_label(ab), "{:+d}".format(self.mod(ab)))] if ab else []) + [("Maîtrise", "{:+d}".format(self.prof))]
        ib = self.item_spell_bonuses(caster["classe"] if caster else "") if not override else {"attaque": 0}
        if ib["attaque"]:                                # v53 : objets qui améliorent les attaques de sort
            detail.append(("Objets ({})".format(", ".join(ib["sources"])), "{:+d}".format(ib["attaque"])))
        fx = self.attack_mods(False)
        if self.innate_sorcery_active() and caster is not None and caster["classe"] == "Ensorceleur":
            fx = dict(fx, avantage=list(fx["avantage"]) + ["Sorcellerie innée"])      # v52 (2024)
        if self.boon_advantage(ab):                      # v78 : Gardien de la nature (grand arbre)
            fx = dict(fx, avantage=list(fx["avantage"]) + self.boon_advantage(ab))
        stats = self.cantrip_stats(spell["nom"]) if spell["niveau"] == 0 else None
        dmg = ((stats or {}).get("degats") or spell.get("degats", "")) if spell["niveau"] == 0 else \
            self.spell_damage_formula(spell["nom"], slot_level, class_name)
        if spell["niveau"]:
            lvl = max(int(slot_level or 0), spell["niveau"]) if slot_level else \
                self.default_slot_level(spell["nom"], class_name)
            if dmg and lvl > spell["niveau"]:
                dmg += " (niveau {}{})".format(lvl, ", Magie des pactes" if not slot_level and lvl == self.pact()[1]
                                              else "")
        note = "Dégâts si le sort touche : {} {}".format(dmg, spell.get("type_degats", "")) if dmg else ""
        return self.order_floor(D.spec_from_detail("Attaque de sort — " + spell["nom"], "sort", detail + fx["detail"],
                                                   fx["avantage"], fx["desavantage"], fx["echec"], note))

    # ==================================================================================
    # Ascendance draconique (Drakéide, Demi-dragon, Ensorceleur de lignée draconique)
    # ==================================================================================
    def has_breath(self) -> bool:
        race = self.db.races.get(self.ch.race) or {}
        return any("souffle" in norm(c.get("nom", "")) and "infini" not in norm(c.get("nom", ""))
                   for c in race.get("capacites", [])) or self.breath_2024()

    def breath_2024(self) -> bool:
        """v55 : Drakéide 2024 — l'Arme de souffle est décrite dans le trait « Ascendance draconique »."""
        race = self.db.races.get(self.ch.race) or {}
        return norm(self.ch.race).startswith("drakeide") and int(race.get("edition") or 0) == 2024 and any(
            "arme de souffle." in norm(c.get("description", "")) for c in race.get("capacites", []))

    def draconic_damage_type(self) -> str:
        """Type de dégâts de l'ascendance draconique de l'espèce (table du Manuel ou de Fizban)."""
        color, kind = self.ch.ascendance_raciale, fizban_kind(self.ch.race)
        if kind:
            return FIZBAN[kind][0].get(color, "")
        return DRACONIC[color][0] if color in DRACONIC else ""

    def breath_weapon(self) -> Optional[dict]:
        """Souffle draconique calculé selon la couleur choisie (type, zone, JS, DD, dés, utilisations)."""
        if not self.has_breath():
            return None
        kind = fizban_kind(self.ch.race)
        dc = 8 + self.prof + self.mod("Constitution")
        if self.breath_2024():                           # v55 : Drakéide 2024 — cône ou ligne au choix, 1d10 par
            lvl = self.total_level                       # palier, bonus de maîtrise par repos long
            color = self.ch.ascendance_raciale if self.ch.ascendance_raciale in DRACONIC else ""
            return {"couleur": color, "type": DRACONIC[color][0] if color else "",
                    "zone": "cône de 4,50 m ou ligne de 9 × 1,50 m (au choix à chaque utilisation)",
                    "js": "Dextérité", "dd": dc,
                    "degats": "{}d10".format(1 if lvl < 5 else 2 if lvl < 11 else 3 if lvl < 17 else 4),
                    "utilise": self.resource_used("souffle") >= self.prof, "utilisations": self.prof,
                    "recuperation": "repos long", "fizban": True}
        if kind:                                         # v53 : Fizban — remplace une attaque de l'action Attaquer
            lvl = self.total_level
            colors, shape = FIZBAN[kind]
            color = self.ch.ascendance_raciale if self.ch.ascendance_raciale in colors else ""
            return {"couleur": color, "type": colors.get(color, ""), "zone": shape, "js": "Dextérité",
                    "dd": 8 + self.prof + self.mod("Constitution"),
                    "degats": "{}d10".format(1 if lvl < 5 else 2 if lvl < 11 else 3 if lvl < 17 else 4),
                    "utilise": self.resource_used("souffle") >= self.prof, "utilisations": self.prof,
                    "recuperation": "repos long", "fizban": True}
        color = self.ch.ascendance_raciale if self.ch.ascendance_raciale in DRACONIC else ""
        dtype, shape, save = DRACONIC.get(color, ("", "", "Dextérité"))
        if norm(self.ch.race) == "demi-dragon":          # homebrew : toujours un cône de 4,50 m
            shape = "cône de 4,50 m"
        lvl = self.total_level
        dice = "{}d6".format(2 if lvl < 6 else 3 if lvl < 11 else 4 if lvl < 16 else 5)
        dc = 8 + self.prof + self.mod("Constitution")
        return {"couleur": color, "type": dtype, "zone": shape, "js": save, "dd": dc, "degats": dice,
                "utilise": self.resource_used("souffle") >= 1}

    def sorcerer_lineage(self) -> Optional[dict]:
        entry = next((e for e in self.ch.classes if e["nom"] == "Ensorceleur"
                      and "draconique" in norm(self.active_subclass(e))), None)
        color = self.ch.ascendance_ensorceleur
        if entry is None or color not in DRACONIC:
            return None
        return {"couleur": color, "type": DRACONIC[color][0], "niveau": entry["niveau"],
                "bonus_degats": self.mod("Charisme") if entry["niveau"] >= 6 else 0}

    def is_draconic_sorcerer(self) -> bool:
        return any(e["nom"] == "Ensorceleur" and "draconique" in norm(self.active_subclass(e)) for e in self.ch.classes)

    def racial_combat_traits(self) -> list[dict]:
        """Traits raciaux utiles en combat (armes naturelles, souffle, réactions chiffrées...)."""
        race = self.db.races.get(self.ch.race) or {}
        out = []
        in_actions = {norm(a["nom"]) for a in self.race_actions()}      # déjà dans l'encart Actions
        for c in race.get("capacites", []):
            if norm(c.get("nom", "")) in in_actions and "souffle" not in norm(c.get("nom", "")):
                continue
            d = norm(c.get("description", ""))
            if (re.search(r"\d+d\d+", d) and any(k in d for k in ("degats", "attaque", "jet de sauvegarde",
                                                                       "js de", "reaction"))) \
                    or ("souffle" in norm(c["nom"]) and "infini" not in norm(c["nom"])):
                out.append({"nom": c["nom"], "description": c["description"],
                            "souffle": "souffle" in norm(c["nom"])})
        return out

    # ==================================================================================
    # Sorts accordés par le MJ (roleplay)
    # ==================================================================================
    def add_gm_spell(self, name: str, usage: str = "À volonté", note: str = "") -> bool:
        spell = self.db.find_spell(name)
        real = spell["nom"] if spell else name.strip()
        if not real or any(s["nom"] == real for s in self.ch.sorts_mj):
            return False
        self.ch.sorts_mj.append({"nom": real, "usage": usage or "À volonté", "note": note.strip()})
        return True

    def remove_gm_spell(self, name: str) -> None:
        self.ch.sorts_mj = [s for s in self.ch.sorts_mj if s["nom"] != name]

    @staticmethod
    def gm_spell_key(name: str) -> str:
        return "mj_sort:" + norm(name or "").replace(" ", "_")

    def gm_spell_trackers(self) -> list[dict]:
        """v55 : sorts du MJ « 1 fois par repos long / court » : un compteur chacun (tuile ●○, repos)."""
        out = []
        for g in self.ch.sorts_mj:
            rec = GM_LIMITS.get(g.get("usage", ""))
            if rec:
                out.append({"key": self.gm_spell_key(g["nom"]), "label": g["nom"] + " (accordé par le MJ)",
                            "total": 1, "kind": "sursaut", "recover": rec, "where": "interne", "de": "",
                            "info": g.get("usage", "")})
        return out

    # ==================================================================================
    # Forme sauvage : substitution des statistiques, PV tampon, attaques de la bête, soins du Cercle de la Lune
    # ==================================================================================
    def form_creature(self, name: str) -> Optional[dict]:
        """Profil d'une forme : bête du bestiaire, ou dragon adulte (v54 : Potion de majesté des dragons)."""
        from .dragons import DRAGONS
        return self.db.beasts.get(name) or DRAGONS.get(name) if name else None

    def dragon_form(self) -> bool:
        return bool((self.wild_form() or {}).get("dragon"))

    def form_label(self) -> str:
        return "Majesté des dragons" if self.dragon_form() else \
            "Métamorphose" if self.ch.forme_type == "metamorphose" else "Forme sauvage"

    def form_saves(self) -> dict:
        """JS maîtrisés de la forme (dragon : bonus totaux du statblock) ; {} pour une bête."""
        return dict((self.wild_form() or {}).get("jets_sauvegarde") or {})

    def wild_form(self) -> Optional[dict]:
        return self.form_creature(self.ch.forme_active) if self.ch.forme_active else None

    @staticmethod
    def _first_int(text: str, default: int = 0) -> int:
        m = re.search(r"\d+", str(text))
        return int(m.group(0)) if m else default

    def beast_hp_max(self, name: str) -> int:
        beast = self.form_creature(name)
        return self._first_int(beast["pv"], 1) if beast else 0

    def beast_ac(self, beast: dict) -> int:
        ac = self._first_int(beast["ca"], 10)
        if self.sheet_edition == 2024 and self.class_level("Druide") >= 3 and self.wild_shape().get("lune"):
            ac = max(ac, 13 + self.mod("Sagesse"))      # v52 : Formes du cercle (Lune 2024)
        return ac

    @staticmethod
    def beast_prof(beast: dict) -> int:
        """Bonus de maîtrise d'une créature selon son FP (MM) : +2 jusqu'à FP 4, +3 de 5 à 8, +4 de 9 à 12…"""
        fp = beast.get("fp", 0) or 0
        return 2 if fp <= 4 else 3 if fp <= 8 else 4 if fp <= 12 else 5 if fp <= 16 else 6

    def beast_skills(self) -> dict:
        """Compétences du statblock de la bête active : {nom normalisé: bonus}."""
        beast = self.wild_form()
        if beast is None:
            return {}
        return {norm(m.group(1)).strip(): int(m.group(2))
                for m in re.finditer(r"([A-Za-zÀ-ÿ' ]+?)\s*([+-]\d+)", beast.get("competences", "") or "")}

    def spells_blocked(self) -> bool:
        """Aucun sort possible : forme sauvage (avant Sorts bestiaux, niveau 18) ou armure / bouclier non maîtrisé."""
        return self.spell_block_reason() is not None

    def beast_multiattack(self) -> int:
        """Nombre d'attaques de l'action « Attaques multiples » de la bête active (scorpion géant : 3) ; 1 sans elle."""
        beast = self.wild_form()
        if beast is None or not any(norm(a).startswith("attaques multiples") for a in beast.get("actions", [])):
            return 1
        return 3 if norm(beast["nom"]) == "scorpion geant" else 2

    def beast_attacks(self) -> list[dict]:
        """
        Attaques de la bête : [{nom, attaque, carac, mod, maitrise, portee, degats, type, estime}] calculées avec
        les modificateurs PROPRES à la créature (FOR / DEX et bonus de maîtrise selon son FP).
        """
        beast = self.wild_form()
        if beast is None:
            return []
        prof = self.beast_prof(beast)
        mods = {ab: int(beast["carac"][ab][1]) for ab in ("FOR", "DEX")}
        out = []
        for raw in beast["actions"]:
            m = re.match(r"^\s*([^.]+)\.\s*([+-]\d+)\s*,\s*(.+?\bm)\s*,\s*(\d+d\d+(?:\s*[+-]\s*\d+)?|\d+)\s*(.*)$", raw)
            name = raw.split(".")[0].strip()
            if norm(name).startswith("attaques multiples"):
                continue
            if m:
                bonus = int(m.group(2))
                ab = min(mods, key=lambda k: abs(bonus - prof - mods[k]))   # FOR ou DEX selon le statblock
                out.append({"nom": m.group(1).strip(), "attaque": bonus, "carac": ab, "mod": mods[ab],
                            "maitrise": prof, "ajustement": bonus - prof - mods[ab], "portee": m.group(3).strip(),
                            "degats": m.group(4).replace(" ", ""), "type": m.group(5).strip(" ."), "estime": False})
            elif not re.search(r"recharge|nuage|toile|engloutissement", norm(raw)):
                ab = "DEX" if mods["DEX"] > mods["FOR"] else "FOR"       # statblock sans bonus explicite : FOR/DEX de la bête
                out.append({"nom": name, "attaque": prof + mods[ab], "carac": ab, "mod": mods[ab], "maitrise": prof,
                            "ajustement": 0, "portee": "1,50 m", "degats": "1" if mods[ab] <= 0 else "1d4{:+d}".format(mods[ab]),
                            "type": "", "estime": True})
        return out

    def beast_attack_spec(self, attack: dict) -> "D.RollSpec":
        label = {"FOR": "Force", "DEX": "Dextérité"}[attack["carac"]]
        detail = [("{} de la bête".format(R.mod_label(label)), "{:+d}".format(attack["mod"])),
                  ("Maîtrise de la bête (FP {})".format(self.wild_form()["fp_txt"]), "{:+d}".format(attack["maitrise"]))]
        if attack["ajustement"]:
            detail.append(("Ajustement du statblock", "{:+d}".format(attack["ajustement"])))
        fx = self.attack_mods(False)
        note = "Dégâts si l'attaque touche : {} {}".format(attack["degats"], attack["type"]).strip()
        return D.spec_from_detail("{} — {}".format(self.ch.forme_active, attack["nom"]), "attaque",
                                  detail + fx["detail"], fx["avantage"], fx["desavantage"], fx["echec"], note)

    # ---- v52 : saisie rapide des PV -------------------------------------------
    # ---- v52 : type de dégâts (résistances, immunités, réductions) -------------------------
    DAMAGE_TYPES = ["acide", "contondant", "feu", "force", "foudre", "froid", "nécrotique", "perforant", "poison",
                    "psychique", "radiant", "tonnerre", "tranchant"]
    PHYSICAL = ("contondant", "perforant", "tranchant")

    @staticmethod
    def _defense_matches(entry: str, dtype: str, magical: bool) -> bool:
        n, root = norm(entry), norm(dtype).rstrip("s")
        if "tous les degats" in n:
            return True
        if "non magique" in n and magical:
            return False
        return any(w.rstrip("s") == root or (len(root) > 4 and w.startswith(root)) for w in re.findall(r"[a-z]+", n))

    def damage_after_defenses(self, amount: int, dtype: str = "", magical: bool = False) -> tuple[int, list[str]]:
        """Dégâts après réductions (Maître des armures lourdes), puis immunité / résistance / vulnérabilité."""
        if not dtype:
            return amount, []
        notes = []
        armor = self.db.armors.get(self.ch.armure.get("nom", ""), {})
        if dtype in self.PHYSICAL and armor.get("categorie") == "lourde":
            for f in self.chosen_feats():
                if feat_base_name(f) != "maitre des armures lourdes":
                    continue
                if self._feat_edition(f) == 2024:
                    red = self.prof
                    notes.append("Maître des armures lourdes : -{} (attaque)".format(red))
                elif not magical:
                    red = 3
                    notes.append("Maître des armures lourdes : -3 (non magique)")
                else:
                    continue
                amount = max(0, amount - red)
                break
        d = self.defenses()
        if any(self._defense_matches(t, dtype, magical) for t, _ in d["immunites"]):
            src = next(s for t, s in d["immunites"] if self._defense_matches(t, dtype, magical))
            return 0, notes + ["immunité ({})".format(src)]
        res = [s for t, s in list(d["resistances"]) + list(((self.aura_allies or {}).get("resist") or {}).items())
               if self._defense_matches(t, dtype, magical)]
        vul = [s for t, s in d.get("vulnerabilites", []) if self._defense_matches(t, dtype, magical)]
        if res and not vul:
            amount //= 2
            notes.append("résistance ({}) : moitié".format(res[0]))
        elif vul and not res:
            amount *= 2
            notes.append("vulnérabilité ({}) : double".format(vul[0]))
        return amount, notes

    def take_damage(self, amount: int, dtype: str = "", magical: bool = False) -> str:
        """Dégâts subis : forme sauvage d'abord, puis PV temporaires, puis PV ; rappel de concentration, 0 PV."""
        amount = max(0, int(amount))
        raw = amount
        amount, notes = self.damage_after_defenses(amount, dtype, magical)
        prefix = "{} {} → {} ({}) — ".format(raw, dtype, amount, " ; ".join(notes)) if notes else ""
        if self.ch.forme_active and not self.wild_shape_2024():      # 2024 : la forme ne protège pas vos PV
            return prefix + self.damage_form(amount)
        ch = self.ch
        if ch.pv_actuels == 0 and amount > 0 and not ch.pv_temporaires:
            if amount >= self.hp_max():                  # v54 : dégâts massifs à 0 PV — mort instantanée
                ch.mort_echecs = 3
                return prefix + "Mort instantanée : {} dégâts à 0 PV atteignent votre maximum de PV ({}).".format(
                    amount, self.hp_max()) + self.pact_on_death()
            return prefix + self.death_damage()
        ward_took, amount = self.ward_absorb(amount)      # v53 : Égide arcanique (Abjuration) d'abord
        if ward_took:
            prefix += "Égide arcanique : {} absorbé(s) ({} PV restants) — ".format(ward_took, self.ward()["pv"])
        absorbed = min(ch.pv_temporaires, amount)
        ch.pv_temporaires -= absorbed
        before = ch.pv_actuels if ch.pv_actuels >= 0 else self.hp_max()
        overflow = (amount - absorbed) - before                    # dégâts au-delà de 0 PV
        ch.pv_actuels = max(0, before - (amount - absorbed))
        for key in ("armure_agathys", "discours_motivant", "entite_symbiotique"):   # v61 : finis avec les PV temporaires
            if absorbed and not ch.pv_temporaires and key in ch.effets_actifs:
                self.remove_effect(key)
        text = prefix + "{} dégât(s) subi(s)".format(amount) + (
            " dont {} absorbé(s) par les PV temporaires".format(absorbed) if absorbed else "")
        if ch.pv_actuels == 0 and before > 0 and "protection_mort" in ch.effets_actifs:   # v61
            ch.pv_actuels = 1
            self.remove_effect("protection_mort")
            text += ". Protection contre la mort : vous restez à 1 PV, le sort prend fin"
        if ch.pv_actuels == 0 and before > 0 and "martyr_ecarlate" in ch.effets_actifs and overflow < self.hp_max():   # v78
            ch.pv_actuels = 1
            text += ". Avatar du martyr écarlate : vous restez à 1 PV"
        self.pending_concentration = 0
        if ch.concentration and amount > 0:
            last_stand = self.feat_flag("dernier_rempart") and not self.resource_used("don_dernier_rempart")
            if ch.pv_actuels == 0 and not last_stand:    # v52 : inconscient = concentration rompue
                text += ". Concentration rompue : {} prend fin".format(self.break_concentration())
            else:
                self.pending_concentration = amount      # v52 : l'interface propose le JS
                text += ". JS de Constitution DD {} pour maintenir {}".format(self.concentration_dc(amount),
                                                                          ch.concentration)
        if ch.pv_actuels == 0 and overflow < self.hp_max():
            saved = self.life_well_saves()               # v53 : Tatouage de fontaine de vie
            if saved:
                return text + ". " + saved + "."
        if ch.pv_actuels == 0 and self.feat_flag("dernier_rempart") and not self.resource_used("don_dernier_rempart"):
            self.set_resource_used("don_dernier_rempart", 1)              # v52 : Faveur de récupération
            ch.pv_actuels = min(self.hp_max(), 1 + self.hp_max() // 2)
            return text + ". Dernier rempart (Faveur de récupération) : vous restez debout avec {} PV.".format(
                ch.pv_actuels)
        if ch.pv_actuels == 0 and ch.forme_active and self.wild_shape_2024():
            self.end_form()                              # v52 : 2024 — neutralisé, la forme prend fin
            text += ". Votre Forme sauvage prend fin"
        if ch.pv_actuels == 0:
            self.etat["chute"] = {"degats": amount}         # v72 : Force de la tombe (DD 5 + dégâts)
            if not self.fights_at_zero():                # Zélote 14 en rage : toujours debout
                if "inconscient" in FX.EFFECTS:
                    self.add_effect("inconscient")
                self.add_effect("a_terre")               # v52 : inconscient = à terre
            self.dropped_to_zero = overflow < self.hp_max()   # l'interface propose le jet contre la mort
            if overflow >= self.hp_max():
                ch.mort_echecs = 3                       # v54 : mort instantanée (l'interface l'annonce)
            text += ". Vous tombez à 0 PV : jets contre la mort" if overflow < self.hp_max() else \
                ". Mort instantanée : les dégâts restants ({}) atteignent votre maximum de PV".format(overflow)
        return text + "."

    # ---- v52 : jet contre la mort ------------------------------------------------------------
    def is_dead(self) -> bool:
        """v54 : mort (trois échecs aux jets contre la mort ou mort instantanée) à 0 PV."""
        return self.ch.pv_actuels == 0 and self.ch.mort_echecs >= 3

    def death_save_spec(self) -> "D.RollSpec":
        """Jet contre la mort : d20 sans modificateur ; avantage avec le don Gaillard (2024)."""
        fx = self.save_mods("mort") if hasattr(self, "save_mods") else {"avantage": [], "desavantage": []}
        adv = list(fx.get("avantage", [])) + ["Don : " + f for f in self.feat_flag("mort_avantage")] + (
            ["Survivant (Champion)"] if self.death_save_crit_min() < 20 else [])
        spec = D.spec_from_detail("Jet contre la mort", "sauvegarde", [], adv, list(fx.get("desavantage", [])), (),
                                  "10 ou plus : réussite ; 1 : deux échecs ; 20 : vous reprenez 1 PV.")
        spec.ability = "mort"                            # v53 : avantages sous condition « contre la mort »
        return self.aura_term(spec)

    def apply_death_save(self, natural: int, total: Optional[int] = None) -> str:
        """Applique le résultat d'un jet contre la mort (20 naturel : 1 PV ; 1 naturel : 2 échecs)."""
        ch = self.ch
        total = natural if total is None else total
        if natural >= self.death_save_crit_min():         # 20 (18 à 20 : Survivant du Champion)
            ch.pv_actuels = max(1, ch.pv_actuels)
            ch.mort_reussites = ch.mort_echecs = 0
            ch.stabilise = False
            if "inconscient" in ch.effets_actifs:
                self.remove_effect("inconscient")
            return "20 naturel : vous reprenez connaissance avec 1 PV."
        if natural == 1:
            ch.mort_echecs = min(3, ch.mort_echecs + 2)
        elif total >= 10:
            ch.mort_reussites = min(3, ch.mort_reussites + 1)
        else:
            ch.mort_echecs = min(3, ch.mort_echecs + 1)
        if ch.mort_echecs >= 3:
            return "Troisième échec : le personnage meurt." + self.pact_on_death()
        if ch.mort_reussites >= 3:
            return "Troisième réussite : " + self.stabilize()
        return "Jet contre la mort : {} — réussites {} / 3, échecs {} / 3.".format(
            total, ch.mort_reussites, ch.mort_echecs)

    def death_damage(self) -> str:
        """Dégâts subis à 0 PV : un échec (deux sur un coup critique, à cocher à la main) ; un personnage stabilisé
        recommence ses jets contre la mort."""
        was_stable = bool(getattr(self.ch, "stabilise", False))
        self.ch.stabilise = False
        self.ch.mort_echecs = min(3, self.ch.mort_echecs + 1)
        return ("Vous n'êtes plus stabilisé. " if was_stable else "") + \
            "Dégâts à 0 PV : un échec au jet contre la mort ({} / 3).".format(self.ch.mort_echecs) + (
            self.pact_on_death() if self.ch.mort_echecs >= 3 else "")

    # ---- v54 : état « Stabilisé » ------------------------------------------------------------
    def stabilize(self) -> str:
        """0 PV stabilisé : inconscient, plus de jets contre la mort ; 1 PV après 1d4 heures."""
        ch = self.ch
        ch.mort_reussites = ch.mort_echecs = 0
        if ch.pv_actuels > 0:
            return "vous n'êtes pas à 0 PV."
        ch.stabilise = True
        self.log("Stabilisé (0 PV)")
        return "vous êtes stabilisé (0 PV, inconscient ; 1 PV après 1d4 heures)."

    def recover_from_stable(self, hours: Optional[int] = None, rng=None) -> str:
        """Stabilisé : 1d4 heures plus tard, vous reprenez 1 PV (l'horloge avance d'autant)."""
        if self.ch.pv_actuels > 0:
            return ""
        hours = int(hours) if hours else (rng or random).randint(1, 4)
        self.advance_time(hours * 60)
        self.ch.pv_actuels = 1
        self.ch.stabilise = False
        self.wake_up()
        self.log("Réveil après {} heure(s) : 1 PV".format(hours))
        return "{} heure{} plus tard (1d4), vous reprenez conscience avec 1 PV.".format(hours, "s" * (hours > 1))

    def receive_healing(self, amount: int) -> str:
        """Soins reçus (forme sauvage d'abord) ; sortir de 0 PV remet les jets contre la mort à zéro."""
        amount = max(0, int(amount))
        if self.ch.forme_active and not self.wild_shape_2024():
            self.heal_form(amount)
            return "La bête récupère {} PV.".format(amount)
        gained = self.heal(amount)
        if gained and self.ch.pv_actuels > 0:
            self.ch.mort_reussites = self.ch.mort_echecs = 0
            self.ch.stabilise = False
            if "inconscient" in self.ch.effets_actifs:
                self.remove_effect("inconscient")
        return "{} PV récupéré(s).".format(gained)

    def apply_hp_input(self, text: str, kind: str = "", dtype: str = "", magical: bool = False) -> str:
        """
        Saisie rapide : « 7 » ou « -7 » = dégâts, « +5 » = soins ; `kind` (« degats » | « soins ») force le sens.
        Renvoie le message affiché, ou "" si la saisie n'est pas un nombre.
        """
        m = re.fullmatch(r"\s*([+-]?)\s*(\d+)\s*", text or "")
        if not m:
            return ""
        amount = int(m.group(2))
        heal = kind == "soins" or (not kind and m.group(1) == "+")
        return self.receive_healing(amount) if heal else self.take_damage(amount, dtype, magical)

    MAX_ROLL_HISTORY = 50

    def record_roll(self, title: str, kind: str, total: int, detail: str = "", mode: str = "",
                    dice: Optional[list] = None) -> None:
        """Historique des lancers (le plus récent en tête), gardé dans la sauvegarde ; format prévu pour un futur
        journal de table partagé : {heure, titre, type, total, detail, mode, des}."""
        import datetime as _dt
        self.bite_bonus_spent(kind)                      # v63 : bonus en attente de la Morsure vampirique
        entry = {"heure": _dt.datetime.now().strftime("%d/%m %H:%M"), "titre": title, "type": kind,
                 "total": int(total), "detail": detail, "mode": mode, "des": list(dice or []),
                 "ts": self.stamp()}                             # v54 : horodatage précis (bilan de combat)
        self.ch.historique_jets = ([entry] + list(self.ch.historique_jets or []))[:self.MAX_ROLL_HISTORY]

    def damage_form(self, amount: int) -> str:
        """Dégâts subis sous forme sauvage : d'abord les PV de la bête ; à 0, la forme prend fin et l'excédent
        est retiré des PV normaux du druide."""
        if not self.ch.forme_active:
            return ""
        self.ch.forme_pv -= max(0, int(amount))
        if self.ch.forme_pv > 0:
            msg = "La bête encaisse {} dégâts (PV restants : {}).".format(amount, self.ch.forme_pv)
            if self.ch.forme_type == "metamorphose" and self.ch.concentration and amount > 0:
                msg += " JS de Constitution DD {} pour maintenir la concentration sur {}{}.".format(
                    max(10, int(amount) // 2), self.ch.concentration,
                    " (avantage : Esprit occulte)" if self.concentration_advantage() else "")
            return msg
        overflow = -self.ch.forme_pv
        name = self.ch.forme_active
        poly = self.ch.forme_type == "metamorphose"
        label = self.form_label()
        self.end_form()                                   # statistiques du personnage restaurées
        msg = "{} tombe à 0 PV : {}.".format(name, "la {} prend fin".format(label) if poly else
                                             "vous reprenez votre forme normale")
        if overflow > 0:                                  # v52 : excédent = dégâts normaux (PV temp., concentration,
            msg += " Les {} dégâts restants vous atteignent : {} Il vous reste {} / {} PV.".format(   # 0 PV, mort
                overflow, self.take_damage(overflow), self.ch.pv_actuels, self.hp_max())  # instantanée)
        else:
            msg += " Vos PV sont intacts ({} / {}).".format(self.ch.pv_actuels, self.hp_max())
        self.form_ended_message = msg                     # l'interface affiche une fenêtre
        return msg

    form_ended_message = ""                              # v52 : fin de transformation à 0 PV (fenêtre)

    def heal_form(self, amount: int) -> None:
        if self.ch.forme_active:
            self.ch.forme_pv = min(self.beast_hp_max(self.ch.forme_active), self.ch.forme_pv + max(0, int(amount)))

    def moon_heal_available(self) -> bool:
        return bool(self.ch.forme_active) and self.ch.forme_type == "sauvage" and self.wild_shape()["lune"]

    def moon_heal(self, slot_level: int, rng=None, rolls: Optional[list] = None) -> Optional[dict]:
        """Cercle de la Lune (Forme sauvage de combat) : action bonus + un emplacement de sort de niveau N
        -> la bête regagne Nd8 PV."""
        if not self.moon_heal_available():
            return None
        slots = self.spell_slots()
        if not 1 <= slot_level <= len(slots) or self.ch.emplacements_utilises[slot_level - 1] >= slots[slot_level - 1]:
            return None
        self.ch.emplacements_utilises[slot_level - 1] += 1
        rng = rng or random
        dice = rolls if rolls is not None else [rng.randint(1, 8) for _ in range(slot_level)]
        before = self.ch.forme_pv
        self.heal_form(sum(dice))
        return {"des": dice, "total": sum(dice), "gain": self.ch.forme_pv - before, "niveau": slot_level}

    def moon_heal_levels(self) -> list[int]:
        slots = self.spell_slots()
        return [i + 1 for i, n in enumerate(slots) if n and self.ch.emplacements_utilises[i] < n]

    # ==================================================================================
    # Sort « Métamorphose » appliqué à soi-même (même moteur que la Forme sauvage)
    # ==================================================================================
    POLYMORPH = "Métamorphose"

    @staticmethod
    def is_polymorph(name: str) -> bool:
        """Le sort Métamorphose, version 2014 ou 2024 (ni « de groupe » ni « suprême »)."""
        return norm(name or "").replace("(2024)", "").strip() == "metamorphose"

    def _own_polymorph(self) -> bool:
        """v65 : transformé par sa propre Métamorphose (`metamorphose_par` : celle d'un autre lanceur)."""
        return (self.ch.forme_type == "metamorphose" and bool(self.ch.forme_active)
                and not self.ch.etat_classe.get("metamorphose_par"))

    def receive_polymorph(self, beast_name: str, caster: str) -> str:
        """v65 : Métamorphose lancée par un autre (`caster`, gardé tel quel) : ni emplacement ni concentration ici ;
        le FP est vérifié par l'appelant. Renvoie le message, ValueError si impossible."""
        beast = self.db.beasts.get(beast_name)
        if not beast or beast["nuee"]:
            raise ValueError("bête inconnue")
        if self.ch.forme_active:
            raise ValueError("déjà transformé")
        self.ch.forme_active = beast_name
        self.ch.forme_type = "metamorphose"
        self.ch.forme_pv = self.beast_hp_max(beast_name)
        self.ch.etat_classe["metamorphose_par"] = caster
        self.add_effect("metamorphose")
        return "transformé en {}".format(beast_name)

    def polymorph_status(self, name: str) -> tuple[bool, str]:
        """Bête autorisée par Métamorphose : FP ≤ niveau de la cible (le personnage), pas de nuée."""
        beast = self.db.beasts.get(name)
        if not beast:
            return False, "bête inconnue"
        if beast["nuee"]:
            return False, "une nuée n'est pas une bête unique"
        if beast["fp"] > self.total_level + 1e-9:
            return False, "FP {} > votre niveau ({})".format(beast["fp_txt"], self.total_level)
        return True, ""

    def polymorph_beasts(self) -> list[dict]:
        return [b for n, b in self.db.beasts.items() if self.polymorph_status(n)[0]]

    def cast_polymorph(self, beast_name: str, use_slot: bool = True, spell: str = "") -> dict:
        """
        Lance Métamorphose sur soi : dépense l'emplacement, prend la concentration (rompt toute autre
        concentration), puis applique la transformation (6 caractéristiques et PV de la bête).
        """
        ok, why = self.polymorph_status(beast_name)
        if not ok:
            return {"ok": False, "message": why}
        if self.ch.forme_active:
            return {"ok": False, "message": "Vous êtes déjà transformé."}
        res = self.cast_spell(spell if self.is_polymorph(spell) else self.POLYMORPH, use_slot)
        if not res["ok"]:
            return res
        self.ch.etat_classe.pop("metamorphose_par", None)
        self.ch.forme_active = beast_name
        self.ch.forme_type = "metamorphose"
        self.ch.forme_pv = self.beast_hp_max(beast_name)
        self.add_effect("metamorphose")
        res["message"] += " Vous voici : {}.".format(beast_name)
        return res

    def form_status(self) -> Optional[dict]:
        """État de transformation pour l'affichage : {icone, libelle, bete, pv, pv_max, ca} ou None."""
        beast = self.wild_form()
        if beast is None:
            return None
        poly = self.ch.forme_type == "metamorphose"
        return {"icone": "🐲" if beast.get("dragon") else "🦋" if poly else "🐺", "bete": beast["nom"],
                "libelle": "État actif : {} - {}".format(self.form_label().replace("Forme sauvage", "Forme Sauvage"),
                                                         beast["nom"]),
                "pv": self.ch.forme_pv, "pv_max": self.beast_hp_max(beast["nom"]), "ca": self.beast_ac(beast),
                "regles_2024": self.wild_shape_2024(),
                "metamorphose": poly}

