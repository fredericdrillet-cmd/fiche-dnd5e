"""
Tour de combat (v30, inspiré de la barre d'action de Baldur's Gate 3) — logique pure.

    - `turn_actions()` : TOUT ce qui est jouable ce tour, réuni en tuiles typées Action / Action bonus / Réaction /
      Gratuit — armes équipées, sorts (mineurs, préparés ou connus, raciaux, accordés), actions de classe et de race,
      réactions, actions communes (Foncer, Se désengager, Esquiver, Aider, Se cacher, Bousculer, Saisir,
      Utiliser un objet, Interagir) ;
    - suivi du tour : action, action bonus, réaction (déjà suivie) et mètres de déplacement consommés ;
      « Nouveau round » remet tout à zéro ;
    - réactions programmables : Demander (par défaut) / Automatique (réaction par défaut, en tête) / Désactivée
      (masquée des tuiles, grisée dans l'encart Réactions).
Une tuile utilisée dépense l'élément d'économie d'action correspondant ; elle est grisée s'il est déjà dépensé
ou si sa ressource (emplacement, sphère) est épuisée.
"""
from __future__ import annotations

from . import house_rules as HR

import re
from typing import Optional

from . import dice as D
from . import effects as FX
from . import rules as R
from .rules import norm
from .data_loader import SAVE_TESTS, save_success_text
from .conditions import ESCAPE_DC_2024

ECONOMY = ("Action", "Action bonus", "Réaction", "Gratuit")
REACTION_MODES = {"demander": "Demander", "auto": "Automatique", "off": "Désactivée"}

COMMON_ACTIONS = [
    ("foncer", "Foncer", "🏃", "Action", "foncer",
     "Déplacement supplémentaire égal à votre vitesse pour ce tour."),
    ("desengager", "Se désengager", "↩️", "Action", "desengagement",
     "Votre déplacement ne provoque pas d'attaque d'opportunité jusqu'à la fin du tour."),
    ("esquiver", "Esquiver", "🤺", "Action", "esquive",
     "Jusqu'au début de votre prochain tour : désavantage aux attaques contre vous (si vous voyez l'attaquant), "
     "avantage à vos jets de sauvegarde de Dextérité."),
    ("aider", "Aider", "🤝", "Action", "",
     "Un allié a l'avantage à son prochain test pour la tâche que vous l'aidez à accomplir, ou à sa prochaine "
     "attaque contre une créature à 1,50 m de vous."),
    ("cacher", "Se cacher", "🫥", "Action", "cache", "Test de Dextérité (Discrétion) pour devenir caché."),
    ("bousculer", "Bousculer", "💥", "Action", "",
     "Remplace une attaque : test de Force (Athlétisme) contre Athlétisme ou Acrobaties de la cible — la faire "
     "tomber à terre ou la repousser de 1,50 m."),
    ("saisir", "Saisir", "✊", "Action", "",
     "Remplace une attaque : test de Force (Athlétisme) contre Athlétisme ou Acrobaties de la cible — elle est "
     "agrippée."),
    ("objet", "Utiliser un objet", "🧪", "Action", "",
     "Utiliser un objet qui demande une action — dont administrer une potion à un allié (même inconscient)."),
    ("chercher", "Chercher", "🔎", "Action", "", "Test de Sagesse (Perception) ou d'Intelligence (Investigation)."),
    ("interagir", "Interagir", "🚪", "Gratuit", "",
     "Une interaction gratuite par tour : ouvrir une porte, dégainer une arme, ramasser un objet."),
    ("parler", "Parler", "💬", "Gratuit", "", "Quelques mots pendant votre tour."),
]

# v52 : actions communes selon l'édition. 2024 : Saisir et Bousculer sont des options de la Frappe à mains nues
# (JS de la cible), Se cacher se fait contre DD 15, Étudier / Influencer / Magie sont des actions à part entière.
READY = ("pret", "Se tenir prêt", "⏳", "Action", "",
         "Choisissez un déclencheur et une réaction : vous agissez (action ou déplacement) quand il se produit, "
         "avant la fin du round. Un sort préparé ainsi demande votre concentration.")
COMMON_2024 = {
    "esquiver": ("Jusqu'au début de votre prochain tour : désavantage aux attaques contre vous si vous voyez "
                 "l'attaquant, avantage à vos JS de Dextérité. Perdu si vous êtes neutralisé ou si votre vitesse "
                 "tombe à 0."),
    "aider": ("Aide à un test : vous maîtrisez la compétence ou l'outil, l'allié a l'avantage à son prochain test. "
              "Aide à une attaque : l'allié a l'avantage contre une créature à 1,50 m de vous."),
    "cacher": ("Test de Dextérité (Discrétion) DD 15, très obscurci ou derrière un abri important ou total, hors de "
               "vue : réussite = état Invisible ; le total devient le DD pour vous trouver."),
    "bousculer": ("Option de la Frappe à mains nues, remplace une attaque : la cible (au plus une catégorie de taille "
                  "au-dessus) fait un JS de Force ou de Dextérité (son choix) contre DD {DD} ; échec = repoussée de "
                  "1,50 m ou à terre."),
    "saisir": ("Option de la Frappe à mains nues, remplace une attaque, une main libre : la cible (au plus une "
               "catégorie de taille au-dessus) fait un JS de Force ou de Dextérité contre DD {DD} ; échec = "
               "agrippée (s'échapper : même DD)."),
    "chercher": "Test de Sagesse : Perspicacité, Médecine, Perception ou Survie.",
    "objet": "Utiliser un objet non magique qui demande une action (un objet magique passe par l'action Magie).",
}
EXTRA_2024 = [
    ("etudier", "Étudier", "📖", "Action", "", "Test d'Intelligence : Arcanes, Histoire, Investigation, Nature ou "
                                              "Religion (se souvenir, examiner un indice)."),
    ("influencer", "Influencer", "🗣️", "Action", "", "Convaincre une créature (le MJ fixe le DD, souvent 15 ou "
                                                     "son Intelligence) : Tromperie, Intimidation, Représentation, "
                                                     "Persuasion ou Dressage."),
    ("magie", "Magie", "✨", "Action", "", "Lancer un sort d'une action, utiliser un objet magique ou une aptitude "
                                          "magique : utilisez la tuile du sort ou de l'objet."),
]
COMMON_TESTS = {          # tuile -> (compétences proposées, DD fixe 2024 ou 0)
    "cacher": (["Discrétion"], 15),
    "chercher": (["Perception", "Investigation"], 0),
    "etudier": (["Arcanes", "Histoire", "Investigation", "Nature", "Religion"], 0),
    "influencer": (["Persuasion", "Tromperie", "Intimidation", "Représentation", "Dressage"], 0),
}
ESCAPE = ("liberer", "Se libérer", "🔓", "Action", "",
          "Agrippé ou Entravé : test de Force (Athlétisme) ou de Dextérité (Acrobaties) pour vous libérer.")
COMMON_TESTS_2024 = {"chercher": (["Perception", "Perspicacité", "Médecine", "Survie"], 0)}


def spell_economy(spell: dict) -> str:
    """Temps d'incantation -> type d'action ('' si plus long qu'une action : hors combat)."""
    t = norm(spell.get("temps", ""))
    if "reaction" in t:
        return "Réaction"
    if "bonus" in t:
        return "Action bonus"
    if re.match(r"^(?:1 )?action\b", t):              # v53 : « Action ou rituel » (2024)
        return "Action"
    return ""


def class_economy(kind: str) -> str:
    return kind if kind in ("Action", "Action bonus", "Réaction") else "Gratuit"



# v55 : actions bonus du moine 2014 qui suivent l'action Attaquer (Arts martiaux, Déluge de coups ; 2024 : sans condition)
AFTER_ATTACK_2014 = ("deluge_coups", "frappe_martiale", "cap:soin_deluge", "cap:suture_deluge", "cap:rayons_supplementaires", "cap:vague_brulante")
KI_ACTION = "ki_action"          # v55 : ki dépensé pendant l'action ce tour-ci (Attaque alimentée par le ki, Tasha)

class TurnMixin:
    """Mélangé à Engine."""

    # ------------------------------------------------------------------ économie du tour
    def relax_economy(self) -> None:
        """v54 : hors combat, pas de round de 6 secondes — action, action bonus, réaction, attaques et déplacement
        sont rendus après chaque usage (seules les ressources limitent : emplacements, utilisations par repos…)."""
        if self.in_combat():
            return
        self.ch.tour_action = self.ch.tour_bonus = False
        self.ch.reaction_utilisee = ""
        self.ch.tour_attaques = 0
        self.ch.tour_deplacement = 0.0
        self.ch.tour_utilises = []

    def blade_ready(self) -> bool:
        """Lame retentissante / aux flammes vertes lancée : l'attaque de corps à corps fait partie du sort (posé par le site)."""
        return ((self.ch.etat_classe or {}).get("sort_impact") or {}).get("lame") == "prete"

    def turn_state(self) -> dict:
        self.relax_economy()
        ride = self.mount_speed() if hasattr(self, "mount_speed") else None   # v54 : en selle -> sa vitesse
        speed = (ride if ride else self.pace()) * (2 if "foncer" in self.ch.effets_actifs else 1)   # Foncer : x2
        return {"Action": bool(self.ch.tour_action), "Action bonus": bool(self.ch.tour_bonus),
                "Réaction": bool(self.ch.reaction_utilisee), "Gratuit": False,
                "deplacement": float(self.ch.tour_deplacement), "vitesse": speed}

    # ------------------------------------------------------------------ v53 : actions d'arme (BG3 adaptées)
    @staticmethod
    def weapon_action_key(row: dict) -> str:
        return "wa:" + norm(row.get("nom", ""))

    def turn_incapacitated(self) -> str:
        """v55 : état qui interdit toute tuile du tour — neutralisé, ou 0 PV même sans l'état posé (PV saisis à la
        main), hors forme sauvage."""
        if self.fights_at_zero():
            return ""
        incap = self.incapacitated()
        if not incap and self.ch.pv_actuels <= 0 and not self.ch.forme_active and self.hp_max() > 0:
            incap = "Inconscient (0 PV)"
        return incap

    LETHARGY = "Léthargie (fin de Hâte) : ni action ni déplacement jusqu'à la fin de votre prochain tour."

    def weapon_action_state(self, row: dict) -> tuple[bool, str]:
        """(disponible, raison) : économie d'action du tour et utilisation par repos court."""
        kind = row.get("action", "")
        if self.turn_incapacitated():                    # v54 : neutralisé ; v55 : à 0 PV, tout est grisé
            return False, "{} : ni action, ni action bonus, ni réaction.".format(self.turn_incapacitated())
        if kind in ("Action", "Action bonus") and "lethargie" in self.ch.effets_actifs:
            return False, self.LETHARGY
        if kind in ("Action", "Action bonus") and self.turn_state().get(kind):
            return False, "{} déjà utilisée ce tour.".format(kind)
        if norm(row.get("recharge", "")).startswith("repos") and self.resource_used(self.weapon_action_key(row)) >= 1:
            return False, "Déjà utilisée — revient après un {}.".format(row["recharge"].lower())
        return True, ""

    def use_weapon_action(self, row: dict) -> dict:
        """Dépense l'action (ou l'action bonus) et l'utilisation de l'action d'arme ; {ok, message}."""
        ok, why = self.weapon_action_state(row)
        if not ok:
            return {"ok": False, "message": "{} : {}".format(row.get("nom", ""), why)}
        kind = row.get("action", "")
        if kind == "Action":
            self.ch.tour_attaques = int(self.ch.tour_attaques) + 1
        self.spend_economy(kind)
        if norm(row.get("recharge", "")).startswith("repos"):
            self.set_resource_used(self.weapon_action_key(row), 1)
        surge = self._surge_release()                    # v55 : Sursaut d'activité
        return {"ok": True, "message": ("{} : {}{}." + (" " + surge if surge else "")).format(row.get("nom", ""), kind.lower(), " — 1 fois par {}".format(
            row["recharge"].lower()) if norm(row.get("recharge", "")).startswith("repos") else "")}

    BONUS_SPELL, ACTION_SPELL = "sort_bonus_lance", "sort_action_lance"

    def second_spell_block(self, kind: str, level: int) -> str:
        """Règle 2014 : un sort lancé par une action bonus ne laisse, ce tour-ci, qu'un sort mineur d'une action ; "" si permis.
        Les réactions ne sont pas bloquées."""
        if self._ed24 or not self.in_combat():
            return ""
        if kind == "Action" and level and self.per_turn_used(self.BONUS_SPELL):
            return "Sort déjà lancé en action bonus : seul un sort mineur est possible avec votre action ce tour-ci."
        if kind == "Action bonus" and self.per_turn_used(self.ACTION_SPELL):
            return "Sort déjà lancé avec votre action : pas de sort en action bonus ce tour-ci (sauf après un sort mineur)."
        return ""

    def spend_economy(self, kind: str, key: str = "") -> None:
        if kind == "Action":
            self.ch.tour_action = True
        elif kind == "Action bonus":
            self.ch.tour_bonus = True
        elif kind == "Réaction":
            self.ch.reaction_utilisee = self.ch.reaction_utilisee or key or "reaction"

    def toggle_economy(self, kind: str) -> None:
        """Clic sur un voyant du pied de tour : bascule consommé / disponible (correction manuelle)."""
        if kind == "Action":
            self.ch.tour_action = not self.ch.tour_action
        elif kind == "Action bonus":
            self.ch.tour_bonus = not self.ch.tour_bonus
        elif kind == "Réaction":
            self.ch.reaction_utilisee = "" if self.ch.reaction_utilisee else "reaction"

    def set_movement(self, meters: float) -> None:
        self.ch.tour_deplacement = max(0.0, float(meters))

    def new_turn(self) -> None:
        """Nouveau round : action, action bonus, réaction et déplacement à nouveau disponibles."""
        self.new_round()

    def attacks_per_action(self) -> int:
        """Attaques par action Attaquer : Attaque supplémentaire (Guerrier 5 / 11 / 20, autres classes 5)."""
        best = 1
        ftr = self.class_level("Guerrier")
        if ftr:
            best = 1 + (ftr >= 5) + (ftr >= 11) + (ftr >= 20)
        if best < 2 and any(n.startswith("attaque supplementaire") for n in self.unlocked_feature_names()):
            best = 2
        if best < 2 and {"costume_inferieur", "costume_superieur", "transformation_tenser"} & set(self.ch.effets_actifs):   # v62
            best = 2
        if best < 2 and self.thirsting_blade():           # manifestation « Lame assoiffée » (arme de pacte)
            best = 2
        if best < 3 and "astre_accompli" in self.ch.effets_actifs:   # v69 : Barrage astral (bras astraux)
            best = 3
        if self.ch.forme_active and self.dragon_form():  # v54 : Attaques multiples du dragon (morsure + 2 griffes)
            best = max(best, 3)
        elif self.ch.forme_active:                        # v64 : « Attaques multiples » du profil de la bête
            best = max(best, self.beast_multiattack())
        if "cap:frappe_eclair_samourai" in (self.ch.tour_utilises or []):   # Frappe éclair : une attaque de plus
            best += 1
        if "conquerant_invincible" in self.ch.effets_actifs:   # v55 : Conquérant invincible
            best += 1
        return best

    # ------------------------------------------------------------------ réactions programmables
    def reaction_programmable(self, key: str) -> bool:
        """v40 : plus de réglage Demander / Automatique / Désactivée — chaque réaction est une simple tuile cliquable,
        utilisable une fois par round (elle consomme la réaction du personnage)."""
        return False

    def reaction_mode(self, key: str) -> str:
        return "demander"

    def set_reaction_mode(self, key: str, mode: str) -> None:
        """Conservé pour les anciennes sauvegardes : sans effet depuis la v40."""
        return
        if mode not in REACTION_MODES or not self.reaction_programmable(key):
            return
        modes = dict(self.ch.modes_reactions or {})
        if mode == "demander":
            modes.pop(key, None)
        else:
            if mode == "auto":                           # une seule réaction par défaut à la fois
                modes = {k: v for k, v in modes.items() if v != "auto"}
            modes[key] = mode
        self.ch.modes_reactions = modes

    def auto_reaction(self) -> Optional[dict]:
        return next((r for r in self.reactions() if self.reaction_mode(r["cle"]) == "auto"), None)

    # ------------------------------------------------------------------ tuiles
    def spell_tile_variants(self, spell_name: str) -> list[tuple[str, str]]:
        """v53 — sorts à variantes affichés en tuiles séparées (onglet En partie) : [(clé d'effet, nom court)].
        Seules les variantes dessinées (core/art_finitions.SPELL_VARIANTS) sont séparées."""
        from .art_finitions import SPELL_VARIANTS
        keys = self.buff_options(spell_name) if hasattr(self, "buff_options") else []
        if len(keys) < 2 or not all(k in SPELL_VARIANTS for k in keys):
            return []
        return [(k, FX.EFFECTS[k]["nom"]) for k in keys]

    def turn_actions(self) -> list[dict]:
        out: list[dict] = []
        state = self.turn_state()

        def tile(tid, nom, icone, kind, origine, desc, ok=True, why="", cost="", ref=None):
            used = state.get(kind) if kind != "Gratuit" else False
            if ok and used:
                ok, why = False, "{} déjà utilisée ce tour.".format("Réaction" if kind == "Réaction" else kind)
            r = ref or {}
            new = (self.is_new("act:" + r["action"]) if r.get("action") else
                   self.is_new("sort:" + r["sort"]) if r.get("sort") else
                   self.is_new("reac:" + r["reaction"]) if r.get("reaction") else False)   # v52 : badge
            out.append({"id": tid, "nom": nom, "icone": icone, "type": kind, "origine": origine,
                        "description": desc, "disponible": ok, "raison": why, "cout": cost, "ref": r,
                        "nouveau": new})

        # armes équipées : l'action Attaquer permet plusieurs attaques (Attaque supplémentaire)
        n_att, done = self.attacks_per_action(), int(self.ch.tour_attaques)
        attack_open = not self.ch.tour_action or 0 < done < n_att
        blade = self.blade_ready()
        blade_with = ("armes_cac", "armes_distance") if self.true_strike() else ("armes_cac",)   # Coup au but 2024 : tout type d'arme
        why_attack = "" if attack_open else ("Toutes les attaques de l'action Attaquer sont faites." if done
                                             else "Action déjà utilisée ce tour.")
        count_txt = " — attaque {} / {}".format(min(done + 1, n_att), n_att) if n_att > 1 else ""
        beast_form = bool(self.ch.forme_active)            # v45 : sous forme animale, les armes sont inutilisables
        for key, label in (("armes_cac", "corps à corps"), ("armes_distance", "distance")):
            for i, slot in enumerate(getattr(self.ch, key) if not beast_form else []):
                if not slot.get("nom") or (key == "armes_cac" and i == 1):
                    continue                              # main secondaire : tuile d'action bonus dédiée
                st = self.weapon_stats(slot)
                if not st:
                    continue
                hand = " (main principale)" if key == "armes_cac" and i == 0 else ""
                grip = " ({})".format(st["prise"]) if st.get("prise") else ""     # v46 : prise automatique
                unprof = not st["maitrise"] and st["nom"] != "Mains nues"     # v43 : sans bonus de maîtrise
                away = self.is_thrown_away(slot)          # v54 : arme lancée, restée au sol
                ok_w, why_w = (False, "🎯 {} lancée — à ramasser.".format(st.get("affichage", st["nom"]))) if away \
                    else (attack_open or blade and key in blade_with, "" if blade and key in blade_with else why_attack)
                if self.jammed(slot):                     # v92 : Pistoléro
                    ok_w, why_w = False, "Arme enrayée : dégagez-la (action, ou action bonus d'Action rusée)."
                always = self.always_thrown(slot)         # fléchette, filet : chaque attaque est un lancer
                stock = self.thrown_stock(slot) if self.throwable(slot) else 0
                back = self.returns_to_hand(slot) if stock else ""
                stock_txt = " (revient en main)" if back else " (×{})".format(stock) if stock else ""
                out.append({"id": "arme:{}:{}".format(key, i),
                            "nom": ("⚠ " if unprof else "") + "Attaque — " + st.get("affichage", st["nom"]) + grip
                                   + hand,
                            "icone": "⚔" if key == "armes_cac" else "🏹", "type": "Action",
                            "origine": "arme ({}){}".format(label, count_txt),
                            "description": "Jet de toucher {} ; si l'attaque touche : {} {}.\nCalcul des dégâts : "
                                           "{}{}".format(R.fmt_bonus(st["attaque"]), st["degats"],
                                                         st["type_degats"], st.get("calcul", ""),
                                                                "\n⚠ Arme non maîtrisée : Le bonus de maîtrise ne "
                                                                "s'applique pas au jet de toucher." if unprof else ""),
                            "disponible": ok_w, "raison": why_w, "cout": "",
                            "ref": dict({"slot": key, "index": i}, **({"lancer": True} if always else {}))})
                if always:
                    out[-1]["nom"] += stock_txt
                elif stock and key == "armes_cac":       # v54 : seconde tuile « 🎯 Lancer »
                    self._throw_tile(out, slot, st, "arme:{}:{}:lancer".format(key, i), {"slot": key, "index": i},
                                     stock_txt, unprof, ok_w, why_w, "Action", count_txt, hand)
        if beast_form:                                     # v45 : attaques de la bête (forme sauvage / Métamorphose)
            beast = self.wild_form()
            poly = self.ch.forme_type == "metamorphose"
            for i, a in enumerate(self.beast_attacks()):
                out.append({"id": "bete:{}".format(i), "nom": "{} — {}".format(a["nom"], self.ch.forme_active),
                            "icone": "🐲" if beast and beast.get("dragon") else "🦋" if poly else "🐾", "type": "Action",
                            "origine": "{} ({}){}".format(self.form_label(),
                                                          self.ch.forme_active, count_txt),
                            "description": "Attaque de la bête : jet de toucher {} ; si l'attaque touche : {} {} — "
                                           "portée {}.{}".format(R.fmt_bonus(a["attaque"]), a["degats"], a["type"],
                                                                a["portee"], "\nTraits : " + " ; ".join(
                                                                    t.split(".")[0] for t in beast.get("traits", [])[:4])
                                                                if beast and beast.get("traits") else ""),
                            "disponible": attack_open, "raison": why_attack, "cout": "", "ref": {"bete": i}})
        armed = self.main_hand_slot() is not None
        if not beast_form and (not armed or self.class_level("Moine")):   # main vide, ou moine (v88 : même armé)
            st = self.weapon_stats(self.unarmed_slot())
            if st:
                out.append({"id": "arme:mains_nues", "nom": "Attaque à mains nues", "icone": "👊", "type": "Action",
                            "origine": "arme (corps à corps){}".format(count_txt),
                            "description": "{}Jet de toucher {} ; dégâts {} {}.".format(
                                "" if armed else "Aucune arme en main principale. ", R.fmt_bonus(st["attaque"]), st["degats"], st["type_degats"]),
                            "disponible": attack_open, "raison": why_attack, "cout": "", "ref": {"mains_nues": True}})
        if not beast_form:                                 # v54 : arme improvisée (chaise, chope, pied…)
            from .improvised import IMPROVISED_TYPES
            for thrown in (False, True):
                st = self.weapon_stats(self.improvised_slot(thrown))
                if not st:
                    continue
                unprof = not st["maitrise"]
                dmg = st["degats"]
                if thrown:
                    spec = self.weapon_damage_spec(self.improvised_slot(True))
                    if spec is not None:
                        self.apply_thrown(spec, self.improvised_slot(True))
                        dmg = spec.formula
                out.append({"id": "arme:improvisee" + (":lancer" if thrown else ""),
                            "nom": ("⚠ " if unprof else "") + ("Lancer — Objet improvisé" if thrown
                                                                else "Attaque — Arme improvisée"),
                            "icone": "🎯" if thrown else "🪑", "type": "Action",
                            "origine": ("arme improvisée lancée (6 / 18 m){}" if thrown
                                        else "arme improvisée (corps à corps){}").format(count_txt),
                            "description": "Chaise, chope, bouteille, pied de table… pris dans le décor (ni dans le "
                                           "sac, ni à ramasser). Jet de toucher {} ; si l'attaque touche : {} ({}, "
                                           "choisi aux dégâts).{}{}".format(
                                               R.fmt_bonus(st["attaque"]), dmg, " / ".join(IMPROVISED_TYPES),
                                               " Attaque à distance : portée 6 m, longue 18 m." if thrown else "",
                                               "\n⚠ Arme non maîtrisée : le bonus de maîtrise ne s'applique pas "
                                               "(maîtrise : Bagarreur de tavernes)." if unprof else ""),
                            "disponible": attack_open, "raison": why_attack, "cout": "",
                            "ref": dict({"improvisee": True}, **({"lancer": True} if thrown else {}))})
        if not beast_form and self.arcane_armor_active() and self.model_weapon_name():   # v53 : arme du modèle
            st = self.weapon_stats(self.model_slot())
            if st:
                out.append({"id": "arme:modele", "nom": "Attaque — " + st["nom"], "icone": "🛡", "type": "Action",
                            "origine": "armure arcanique ({}){}".format(self.armor_model_base(), count_txt),
                            "description": "Arme du modèle {} : jet de toucher {} ; si l'attaque touche : {} {}.{}\n"
                                           "Calcul des dégâts : {}".format(
                                               self.armor_model_base(), R.fmt_bonus(st["attaque"]), st["degats"],
                                               st["type_degats"], " Portée {}.".format(st["portee"]) if st.get(
                                                   "portee") else "", st.get("calcul", "")),
                            "disponible": attack_open, "raison": why_attack, "cout": "", "ref": {"modele": True}})
        if not beast_form and self.specialty("cartomancien"):   # v93 : Cartes tranchantes
            st = self.weapon_stats(self.card_slot())
            out.append({"id": "arme:carte", "nom": "Attaque — " + st["nom"], "icone": "🃏", "type": "Action",
                        "origine": "carte enchantée (distance){}".format(count_txt),
                        "description": "Carte magique lancée : jet de toucher {} ; si l'attaque touche : {} dégâts de force ou tranchants, au "
                                       "choix. Portée {}. La carte revient dans le paquet.".format(R.fmt_bonus(st["attaque"]), st["degats"],
                                                                                                    st["portee"]),
                        "disponible": attack_open, "raison": why_attack, "cout": "", "ref": {"carte": True}})
        if not beast_form and "lame_ombres" in self.ch.effets_actifs:     # v78 : arme créée par le sort
            out += self.shadow_tiles(attack_open, why_attack, count_txt)
        if not beast_form and self.has_vampire_bite():     # v63 : Morsure vampirique = une attaque (jet, puis dégâts)
            st = self.weapon_stats(self.bite_slot())
            if st:
                left = self.bite_uses_left()
                out.append({"id": "arme:morsure", "nom": "Attaque — " + st["nom"], "icone": "🧛", "type": "Action",
                            "origine": "arme naturelle (corps à corps){}".format(count_txt),
                            "description": "Jet de toucher {}{} ; si l'attaque touche : {} {}. Au toucher, contre une "
                                           "créature ni artificielle ni mort-vivante, vous pouvez vous renforcer ({} / {} "
                                           "par repos long) : regagner autant de PV que les dégâts de la morsure, ou "
                                           "ajouter ce nombre à votre prochain test ou jet d'attaque.".format(
                                               R.fmt_bonus(st["attaque"]), " avec avantage (la moitié des PV ou moins)"
                                               if self.bite_bloodied() else "", st["degats"], st["type_degats"], left,
                                               self.prof),
                            "disponible": attack_open, "raison": why_attack, "cout": "", "ref": {"morsure": True}})
        # v53 : mécaniques de sous-classe (core/niche.py)
        for i, v in enumerate(self.portents()):            # Présage : un dé gardé = une tuile
            tile("presage:{}".format(i), "Présage : {}".format(v), "🔮", "Gratuit", "Divination",
                 "Dé de présage tiré au dernier repos long. Pour l'un de vos jets, la fenêtre de dés vous propose de "
                 "l'utiliser à la place du d20. Cliquez ici pour l'utiliser sur le jet d'une autre créature (le dé est "
                 "consommé).", ref={"presage": v})
        tale = self.current_tale()
        if tale:                                           # Récits d'outre-tombe : raconter le récit en tête
            tile("recit:raconter", "Raconter : " + tale["titre"], "👻", "Action", "Collège des Esprits",
                 tale["texte"] + "\n\nDD des sorts de barde : {}.".format(8 + self.prof + self.mod("Charisme")),
                 ref={"recit": tale["numero"]})
        plural, single, glvl = self.genie_kind()
        if glvl >= 14:                                     # Génie : Souhait limité (1d4 repos longs)
            cd = self.wish_cooldown()
            tile("souhait:limite", "Souhait limité", "🧞", "Action", "Le Génie",
                 "Votre patron produit l'effet d'un sort de niveau 6 ou moins (temps d'incantation : une action), "
                 "sans composante ni emplacement. Ensuite, indisponible pendant 1d4 repos longs.", cd == 0,
                 "Encore {} repos long{} avant de pouvoir le réutiliser.".format(cd, "s" * (cd > 1)) if cd else "",
                 ref={"souhait": True})
        for st in self.sorcery_tiles():                    # v53 : Source de magie (Ensorceleur)
            tile(st["id"], st["nom"], st["icone"], st["type"], st["origine"], st["description"], st["disponible"],
                 st["raison"], ref={"sorc": st["id"].split(":")[1]})
        it = self.instrument_tile()                        # v53 : instrument équipé (case du mannequin)
        if it:
            tile(it["id"], it["nom"], it["icone"], it["type"], it["origine"], it["description"], it["disponible"],
                 it["raison"], ref={"instrument": self.equipped_instrument()})
        for tt in self.tool_tiles():                       # v53 : outils maîtrisés (test de l'outil, fabrication)
            tile(tt["id"], tt["nom"], tt["icone"], tt["type"], tt["origine"], tt["description"],
                 ref={"outil": tt["outil"]})
        for pt in self.pact_tiles():                       # v53 : Pacte de la lame (invoquer, lier, congédier)
            tile(pt["id"], pt["nom"], pt["icone"], pt["type"], pt["origine"], pt["description"],
                 ref={"pacte": pt["id"].split(":", 1)[1]})
        if self.echo_level() >= 3:                         # Chevalier de l'Écho
            n = self.echo_count()
            tile("echo:manifester", "Manifester l'écho" if not n else "Manifester un nouvel écho", "👥",
                 "Action bonus", "Chevalier de l'Écho",
                 "Un écho de vous apparaît à 4,50 m (CA {}, 1 PV){}.".format(
                     self.echo_ac(), " — deux échos (Légion à soi seul)" if self.echo_level() >= 18 else ""),
                 ref={"echo": "manifester"})
            if n:
                tile("echo:echanger", "Échanger de place avec l'écho", "🔁", "Action bonus", "Chevalier de l'Écho",
                     "Téléportez-vous en échangeant votre place avec celle de votre écho (coûte 4,50 m de "
                     "déplacement).", ref={"echo": "echanger"})
                tile("echo:detruit", "Écho détruit", "💥", "Gratuit", "Chevalier de l'Écho",
                     "L'écho a été détruit (dégâts ou plus de 9 m de vous)." + (
                         " Récupération du potentiel : 2d6 + mod. de Constitution PV temporaires."
                         if self.echo_level() >= 15 else ""), ref={"echo": "detruit"})
                tile("echo:congedier", "Congédier l'écho", "✋", "Action bonus", "Chevalier de l'Écho",
                     "L'écho disparaît.", ref={"echo": "congedier"})
        if self.armorer_level():                           # v53 : changer de modèle (fin d'un repos)
            model = self.armor_model_base()
            tile("modele:changer", "Modèle d'armure : " + (model or "à choisir"), "🔧", "Gratuit", "Armurier",
                 "Change le modèle de votre armure arcanique (Gardien ⇄ Infiltré). Règle : à la fin d'un repos court "
                 "ou long, outils de forgeron en main.\n\n" + (self.armor_model_text(model) if model else ""),
                 ref={"modele_changer": True})
        off = self.off_hand_slot() if not beast_form else None
        if off is not None:                                # combat à deux armes : action bonus
            st = self.weapon_stats(off, offhand=True)
            ok, why = self.offhand_status()
            nick = self.nick_available(off)                # v54 : botte Coup double (dans l'action Attaquer)
            if ok:
                ok, why = self.offhand_extra_status()
            if ok and state["Action bonus"] and not nick:
                ok, why = False, "Action bonus déjà utilisée ce tour."
            off_kind = "Gratuit" if nick else "Action bonus"
            if st:
                out.append({"id": "arme:main_secondaire", "nom": "Attaque en main secondaire — " +
                            st.get("affichage", st["nom"]),
                            "icone": "🗡", "type": off_kind, "origine": "combat à deux armes" + (
                                " — Coup double (action Attaquer)" if nick else ""),
                            "description": "Jet de toucher {} distinct ; dégâts {} {} (calcul : {}) — {}.".format(
                                R.fmt_bonus(st["attaque"]), st["degats"], st["type_degats"], st.get("calcul", ""),
                                "modificateur ajouté (style Combat à deux armes)" if self.style_active(
                                    "Combat à deux armes") else "sans modificateur de caractéristique (sauf s'il est "
                                                                "négatif)"),
                            "disponible": ok, "raison": why, "cout": "", "ref": {"main_secondaire": True}})
                stock = self.thrown_stock(off) if self.throwable(off) else 0
                if stock:                                 # v54 : lancer l'arme de la main secondaire
                    stock_txt = " (revient en main)" if self.returns_to_hand(off) else " (×{})".format(stock)
                    self._throw_tile(out, off, st, "arme:main_secondaire:lancer", {"main_secondaire": True},
                                     stock_txt, False, ok, why, off_kind, "", " (main secondaire)")
        for i, g in enumerate(self.thrown_groups()):      # v54 : ramasser une arme lancée
            tile("ramasser:{}".format(i), "Ramasser — {}{}".format(g["affichage"], " (×{} au sol)".format(g["n"])
                                                                   if g["n"] > 1 else ""), "✋", "Gratuit",
                 "arme lancée", "Ramasse un exemplaire de l'arme lancée (interaction avec un objet) : il revient dans "
                 "votre main restée vide, sinon dans le sac. Les armes lancées sont toutes ramassées à la fin du combat.",
                 ref={"ramasser": i})
        # sorts
        blocked = self.spells_blocked()
        free = self.smite_levels()
        seen = set()
        quick = "accelere" in self.metamagic_armed()     # v78 : Sort accéléré prêt — action bonus au lieu d'une action
        for name in self.known_spell_names() + [s["nom"] for s in self.ch.sorts_mineurs if s.get("nom")]:
            spell = self.db.find_spell(name)
            if not spell or spell["nom"] in seen:
                continue
            seen.add(spell["nom"])
            kind = spell_economy(spell)
            if quick and kind == "Action" or self.quick_spell(spell):   # v84 : Épargner les mourants (Tombe)
                kind = "Action bonus"
            gm = any(norm(g["nom"]) == norm(spell["nom"]) for g in self.ch.sorts_mj)
            if not kind and gm:                          # v55 : sort du MJ à incantation longue (Appel de destrier
                kind = "Gratuit"                         # supérieur) : tuile quand même, hors combat
            if not kind:
                continue
            lvl = int(spell.get("niveau") or 0)
            race_sp = next((r for r in self.racial_spells() if r["nom"] == spell["nom"] and r["debloque"]), None)
            racial = race_sp is not None
            grants = [g for g in self.granted_spells() if g["nom"] == spell["nom"]]
            known_normally = self.knows_spell(spell["nom"])
            granted = bool(grants) and not known_normally
            free_grant = next((g for g in grants if not g.get("emplacement")), None)
            needs_slot = lvl > 0 and not racial and (free_grant is None or known_normally)
            grant = free_grant or (grants[0] if grants else None)
            limit_key = grant.get("cle", "") if grant and not known_normally else ""
            if limit_key and not racial:                  # v80 : la fois gratuite d'abord, un emplacement ensuite
                limit_key, needs_slot = self.grant_payment(limit_key, needs_slot)
            if racial and race_sp.get("cle") and not known_normally:   # v53 : sort racial 1 fois / repos
                limit_key = race_sp["cle"]
                if not self.granted_limit_left(limit_key) and race_sp.get("emplacement_aussi"):
                    limit_key, needs_slot = "", True      # utilisation gratuite dépensée : avec un emplacement
            if not needs_slot and grants and all(g.get("rituel_seul") for g in grants):
                continue                                  # Livre des secrets anciens : rituel hors combat
            ok, why = True, ""
            if blocked:
                ok, why = False, (self.spell_block_reason() or ("", "Sorts impossibles."))[1]
            elif needs_slot and not any(x >= lvl for x in free) and not self.grimoire_free(spell) and not (
                    spell.get("rituel") and not self.in_combat() and self.ritual_ability(spell["nom"])["possible"]):
                ok, why = False, "Plus d'emplacement de niveau {} ou plus.".format(lvl)   # v54 : sauf rituel
            elif limit_key and not self.granted_limit_left(limit_key):
                ok, why = False, "Déjà utilisé — récupéré au {}.".format(
                    race_sp["recover"] if racial and race_sp.get("cle") == limit_key else
                    (grant or {}).get("recover") or "repos long")
            if ok and not state.get(kind):
                why = self.second_spell_block(kind, lvl)
                ok = not why
            eff = self.default_slot_level(spell["nom"]) if lvl and needs_slot else lvl
            origin = ("sort mineur" if lvl == 0 else "sort niv. {}".format(lvl) + (
                " ⇒ {}".format(eff) if eff > lvl else "")) + (" [Sort Racial]" if racial and not known_normally
                                                             else " (accordé)" if granted else "")
            if kind == "Gratuit" and not spell_economy(spell):
                origin += " — incantation : {} (hors combat)".format(spell.get("temps", "longue"))
            full = spell.get("description_complete") or spell.get("description") or ""   # v53 : texte complet
            desc = full
            if lvl:                                       # niveau effectif : surclassement d'office (pacte)
                vals = self.spell_values(spell["nom"], eff) or {}
                text, _ = R.describe_at(spell, eff)
                parts = []
                if vals.get("degats"):
                    parts.append("Dégâts : {} {}".format(vals["degats"], vals.get("type_degats", "")).strip())
                if vals.get("soins"):
                    parts.append("Soins : {} PV".format(vals["soins"]))
                if vals.get("pv_temp"):
                    parts.append("PV temporaires : {}".format(vals["pv_temp"]))
                head = "Niveau {}{} — ".format(eff, " (Magie des pactes)" if vals.get("pacte") else "") \
                    if eff > lvl else ""
                desc = head + (" — ".join(parts) + "\n" if parts else "") + (
                    full if spell.get("description_complete") else text)   # valeurs surclassées : ligne du dessus
                save = self.spell_resolution(spell["nom"], eff) if spell.get("test") in SAVE_TESTS else None
                if save and save.get("ligne_js"):           # v40 : JS de la cible et effet d'une réussite
                    desc += "\n{} — {}".format(save["ligne_js"], save_success_text(spell))
            if lvl == 0:                                  # sort mineur : valeurs calculées (rayons, manifestations)
                st = self.cantrip_stats(spell["nom"]) or {}
                if st.get("degats"):
                    desc = "{} — {} {} — portée {}{}".format(
                        st["test"], st["degats"], st["type_degats"], st["portee"],
                        "".join("\n• " + e for e in st.get("effets", [])))
                    if st.get("rayons"):
                        desc = "{} rayon{} — ".format(st["rayons"], "s" * (st["rayons"] > 1)) + desc
                    if spell.get("test") in SAVE_TESTS:
                        desc += "\n" + save_success_text(spell)
                    desc += "\n\n" + full                    # v53 : règle complète sous les valeurs calculées
            cost = ("emplacement de Pacte niv. {}".format(eff) if eff > lvl and eff == self.pact()[1]
                    else "à volonté au niveau {}".format(lvl) if needs_slot and self.grimoire_free(spell) == "maitrise"
                    else "gratuit une fois, puis emplacement niv. {}+".format(lvl) if needs_slot and self.grimoire_free(spell)
                    else "emplacement niv. {}+".format(lvl)) if needs_slot else ""
            ref = {"sort": spell["nom"], "niveau": lvl, "emplacement": needs_slot, "limite": limit_key,
                   "niveau_effectif": eff}
            variants = self.spell_tile_variants(spell["nom"])
            for key, label in variants:                  # v53 : Agrandissement / Rapetissement en deux tuiles
                fx = FX.EFFECTS[key]
                tile("sort:{}#{}".format(spell["nom"], key), label, "✦", kind, origin,
                     "{} ({}) — {}\n\n{}".format(label, spell["nom"], fx.get("description", ""), desc), ok, why, cost,
                     ref=dict(ref, effet=key))
            if not variants:
                tile("sort:" + spell["nom"], spell["nom"], "✦" if lvl else "✧", kind, origin, desc, ok, why, cost,
                     ref=ref)
        # actions de classe et de race
        for a in self.class_actions():
            if a.get("origine") == "race" and norm(a["nom"]) == "morsure vampirique":
                continue                                 # v63 : c'est une attaque (tuile « arme:morsure »)
            kind = class_economy(a.get("type", ""))
            origin = {"race": "race", "manifestation": "manifestation"}.get(a.get("origine", ""), "classe")
            if a.get("attaque_arme") and kind == "Action":   # manœuvre offensive, Attaque sournoise : une attaque
                ok, why = a["disponible"], a.get("raison", "")
                if ok and not attack_open:
                    ok, why = False, why_attack
                out.append({"id": "classe:" + a["id"], "nom": a["nom"], "icone": a.get("icone", "⚔"), "type": kind,
                            "origine": origin + " — attaque d'arme" + count_txt, "description": a.get("description", ""),
                            "disponible": ok, "raison": why, "cout": a.get("cout_txt", ""), "ref": {"action": a["id"]}})
                continue
            ok, why = a["disponible"] or bool(a.get("actif")), a.get("raison", "")
            if ok and a["id"] in AFTER_ATTACK_2014 and self.sheet_edition != 2024 and self.in_combat() \
                    and int(self.ch.tour_attaques) <= 0:  # v55 : 2014 — après l'action Attaquer
                ok, why = False, "Faites d'abord l'action Attaquer (2014)."
            if ok and a["id"] == "cap:charge_arcanique" and self.in_combat() and not self.per_turn_used("sursaut_ce_tour"):
                ok, why = False, "Utilisez d'abord Sursaut d'activité, ce tour-ci."
            if ok and a["id"] == "cap:magie_guerre" and kind == "Action bonus" and self.in_combat():   # v81
                any_spell = self._sub_level("Guerrier", "chevalier occulte") >= 18
                if not self.per_turn_used("mineur_action") and not (any_spell and self.per_turn_used("sort_action")):
                    ok, why = False, "Lancez d'abord un sort{} avec votre action.".format("" if any_spell else " mineur")
            if ok and a["id"] == "cap:attaque_ki" and self.in_combat() and not self.per_turn_used(KI_ACTION):
                ok, why = False, "Dépensez d'abord au moins 1 point de ki pendant votre action, ce tour-ci."
            tile("classe:" + a["id"], a["nom"], a.get("icone", "⚔"), kind, origin, a.get("description", ""),
                 ok, why, a.get("cout_txt", ""), ref={"action": a["id"]})
        # réactions (attaque d'opportunité, sorts de réaction déjà listés, aptitudes, dons, styles)
        names = {norm(t["nom"]) for t in out} | {norm(t["nom"].split(" : ")[0]) for t in out}   # « Flammes… : brûler »
        auto = self.auto_reaction()
        for r in self.reactions():
            mode = self.reaction_mode(r["cle"])
            if mode == "off" or norm(r["nom"]) in names:
                continue
            tile("reaction:" + r["cle"], ("★ " if auto and auto["cle"] == r["cle"] else "") + r["nom"],
                 r.get("icone", "⚡"), "Réaction", "réaction ({})".format(r.get("source", "")),
                 "Déclencheur : {}\nEffet : {}".format(r.get("declencheur", ""), r.get("effet", "")),
                 ref={"reaction": r["cle"]})
        if self.vigilant_defender():                     # v81 : réaction à part (Cavalier 18)
            for t in out:
                if t["id"] == "reaction:opportunite":
                    t["disponible"], t["raison"] = True, ""
        # sorts de réaction désactivés : retirés aussi
        out = [t for t in out if not (t["type"] == "Réaction" and t["id"].startswith("sort:") and
                                      self.reaction_mode("sort:" + t["nom"]) == "off")]
        # actions communes
        for cid, nom, icone, kind, _effect, desc in self.common_actions():
            tile("commune:" + cid, nom, icone, kind, "action commune", desc)
        # v45 — capacités activables des objets magiques équipés : badge « [Objet Magique : Nom] »
        for p in self.magic_item_powers():
            entry = self.ch.objets_magiques[p["entree"]]
            left = self.item_charges_left(entry, p["charges"]) if p["charges"] else None
            ok, why = True, ""
            if p["cout"] and left is not None and left < p["cout"]:
                ok, why = False, "Plus assez de charges ({} / {}) — rechargées au repos long.".format(left, p["charges"])
            elif self.item_power_refusal(p):              # v77 : une fois par aube, objet à activer d'abord
                ok, why = False, self.item_power_refusal(p)
            elif p["sort"] and blocked:
                ok, why = False, (self.spell_block_reason() or ("", "Sorts impossibles."))[1]
            charge_txt = " — charges {} / {}".format(left, p["charges"]) if left is not None else ""
            if p.get("aube"):
                charge_txt += " — {} / {} par jour".format(self.item_uses_left(entry, p["aube"], p["usage"]), p["aube"])
            tile(p["id"], p["nom"], "✨", p["type"], "[Objet Magique : {}]{}".format(p["objet"], charge_txt),
                 p["description"][:500], ok, why, "{} charge(s)".format(p["cout"]) if p["cout"] else "",
                 ref={"pouvoir": p["id"]})
        # v52 — compagnons de classe actifs (Maître des bêtes…) : une tuile par attaque, sur votre ordre
        for inst in self.ch.menagerie:
            ent = self.entity(inst.get("id", "")) or {}
            phb = self.is_ranger_companion(inst)          # v54 : compagnon du rôdeur 2014 (ordre = votre action)
            if not self.command_cost(inst, ent) or inst.get("statut", "Actif") != "Actif":
                continue                                  # v54 : spectre maudit — obéit sans coûter d'action
            sheet = self.entity_sheet(inst)
            for i, a in enumerate(sheet["actions"]):
                if a.get("attack_type") in (None, "none"):
                    continue
                tile("compagnon:{}:{}".format(inst["uid"], i), "{} : {}".format(sheet["nom"], a["name"]), "🐾",
                     "Action" if phb else "Action bonus", "Compagnon", ("Ordre à votre compagnon (votre action) : "
                     if phb else "Ordre à votre compagnon (action bonus, ou à la place d'une de vos attaques) : ") +
                     "+{} au toucher, {} {}.{}".format(a.get("attack_bonus", 0), *self.creature_dice(a), " Deux attaques (Fureur "
                                                                 "bestiale)." if sheet.get("attaques_multiples") == 2
                                                                 else ""),
                     ref={"compagnon": inst["uid"], "attaque": i})
        mount = self.mounted()                            # v54 : combat monté — descendre de selle
        if mount is not None:
            cost = self.mount_cost()
            tile("monture:descendre", "Descendre de selle", "🐎", "Gratuit", "Combat monté",
                 "Vous descendez de {} ({}) : coûte {:g} m de déplacement.{}".format(
                     mount["nom"], mount["monte"].lower(), cost,
                     "".join(" " + r for r in self.mount_reminders())), ref={"monture": mount["uid"]})
        # v40 — règle optionnelle : boire soi-même une potion de son inventaire par une action bonus
        drinks = self.drinkable_potions() if self.rule_active("potion_action_bonus") else []
        if self.rule_active("potion_action_bonus"):
            tile("potion:boire", "Boire une potion (Action bonus)", "🧪", "Action bonus", "règle optionnelle",
                 "Vous buvez vous-même une potion de votre inventaire ({}). Administrer une potion à un allié reste "
                 "une action (« Utiliser un objet »).".format(
                     ", ".join("{} ×{}".format(p["nom"], p["qte"]) for p in drinks) if drinks else "aucune potion"),
                 bool(drinks), "" if drinks else "Aucune potion dans l'inventaire.", "1 potion")
        self.quick_tiles(tile)                            # v53 : emplacements rapides (potions, parchemins)
        # v52 — inspiration : règle 2014 ou inspiration héroïque 2024 (règle de la table)
        heroic = self.rule_active("inspiration_heroique")
        if self.ch.inspiration:
            tile("inspiration:utiliser", "Utiliser l'inspiration", "🌟", "Gratuit",
                 "Inspiration héroïque (2024)" if heroic else "Inspiration (2014)", HR.inspiration_text(heroic))
        else:
            tile("inspiration:recevoir", "Recevoir l'inspiration (MJ)", "🌟", "Gratuit",
                 "Inspiration héroïque (2024)" if heroic else "Inspiration (2014)",
                 "Le MJ vous accorde l'inspiration. " + HR.inspiration_text(heroic))
        incap = self.turn_incapacitated()                 # v54 : neutralisé — ni action, ni action bonus, ni réaction
        if incap:
            # v55 (demande utilisateur) : à 0 PV ou neutralisé, tout est grisé — aussi les actions gratuites
            # (Sursaut d'activité) et les tuiles qui n'expliquent qu'une aptitude (Chance du nombre)
            rescue = self.at_zero()                      # v72 : sauf ce qui sert justement à se relever
            for t in out:
                if rescue and t["id"].startswith("classe:") and self.saves_at_zero(t["id"][7:]):
                    continue
                if t["disponible"] and not t["id"].startswith("inspiration:"):
                    t["disponible"], t["raison"] = False, "{} : ni action, ni action bonus, ni réaction.".format(incap)
        elif "lethargie" in self.ch.effets_actifs:       # fin de Hâte : ni action (donc ni action bonus) ; réactions gardées
            for t in out:
                if t["disponible"] and t["type"] in ("Action", "Action bonus"):
                    t["disponible"], t["raison"] = False, self.LETHARGY
        order = {k: i for i, k in enumerate(ECONOMY)}
        actions = {a["id"]: a for a in self.class_actions()}
        rules = self.full_rule_texts()                    # v53 : règle complète sous le résumé de la tuile
        for t in out:                                     # v41 : groupe d'affichage de l'onglet Combat
            t["groupe"] = self.tile_group(t, actions)
            if not t["id"].startswith(("sort:", "commune:", "arme:", "ramasser:", "rappel:")):
                full = rules.get(norm(t["nom"].lstrip("★ ").split(" — ")[0].split(" (")[0]))
                if full and len(full) > len(t.get("description") or "") + 20 and \
                        norm(full[:60]) not in norm(t.get("description") or ""):
                    t["regle_complete"] = full
        auto_first = [t for t in out if t["nom"].startswith("★ ")]
        rest = [t for t in out if not t["nom"].startswith("★ ")]
        return auto_first + sorted(rest, key=lambda t: order.get(t["type"], 9))

    def full_rule_texts(self) -> dict[str, str]:
        """{nom normalisé: texte complet} des aptitudes de classe débloquées, traits raciaux et dons choisis."""
        out: dict[str, str] = {}
        for e in self.ch.classes:
            for f in self.features(e):
                if f.get("debloque"):
                    out.setdefault(norm(f["nom"]), f.get("description", ""))
        for c in self.race_capacities():
            out.setdefault(norm(c.get("nom", "")), c.get("description", ""))
        for name in self.chosen_feats():
            out.setdefault(norm(name), (self.db.feats.get(name) or {}).get("description", ""))
        return out

    @staticmethod
    def tile_group(t: dict, actions: dict) -> str:
        """
        Groupe d'une tuile (v41) : « attaques » (armes, main secondaire, Attaque sournoise, manœuvres, capacités qui
        infligent des dégâts), « magie » (sorts, métamagie, manifestations), « reactions » (tout ce qui consomme la
        réaction), « generiques » (Foncer, Esquiver…, potion, Action astucieuse) et « capacites » (aptitudes de
        classe et de race sans jet d'attaque : Rage, Second souffle… — affichées sous les actions génériques).
        """
        tid = t["id"]
        if t["type"] == "Réaction":
            return "reactions"
        if tid.startswith(("arme:", "bete:", "ramasser:", "rappel:")):
            return "attaques"
        if tid.startswith(("objet:", "rapide:")):
            return "objets"
        if tid.startswith("sort:"):
            return "magie"
        if tid.startswith(("commune:", "potion:")):
            return "generiques"
        if tid.startswith("classe:"):
            a = actions.get(tid[7:], {})
            aid = a.get("id", tid[7:])
            if aid.startswith("ruse"):
                return "generiques"
            if aid.startswith("meta:") or a.get("origine") == "manifestation" and not a.get("degats"):
                return "magie"
            if (a.get("attaque_arme") or a.get("naturelle") or a.get("flux") or a.get("jet") == "attaque_mains_nues"
                    or (a.get("degats") and a.get("type_degats") and not a.get("soin"))
                    or aid in ("sournoise", "chatiment")):
                return "attaques"
            if a.get("origine") == "manifestation":
                return "magie"
        return "capacites"

    def turn_counts(self) -> dict:
        counts = {k: 0 for k in ECONOMY}
        for t in self.turn_actions():
            counts[t["type"]] = counts.get(t["type"], 0) + 1
        return counts

    # ------------------------------------------------------------------ utilisation d'une tuile
    def reckless_weapon_tile(self, acts: Optional[list] = None) -> str:
        """v55 : tuile d'arme de l'Attaque téméraire : la première arme de corps à corps équipée disponible (pas un
        lancer), sinon les mains nues ; "" si aucune attaque n'est possible (action déjà dépensée…).
        `acts` : la liste des tuiles déjà calculée (personnage inchangé depuis)."""
        if acts is None:
            with self.batch():                           # lecture seule
                acts = self.turn_actions()
        tiles = {t["id"]: t for t in acts}
        for i, slot in enumerate(self.ch.armes_cac):
            tid = "arme:armes_cac:{}".format(i)
            if slot.get("nom") in self.db.weapons and not self.is_ranged_attack(slot) and \
                    tiles.get(tid, {}).get("disponible"):
                return tid
        return "arme:mains_nues" if tiles.get("arme:mains_nues", {}).get("disponible") else ""

    def _reckless_attack(self, res: dict) -> None:
        """v55 (demande utilisateur) : l'Attaque téméraire lance aussitôt l'attaque au corps à corps avec l'arme
        équipée, avec l'avantage de l'état ; sans attaque possible, seul l'état est appliqué."""
        with self.batch():                               # lecture seule, servie aussi à l'attaque (vitesse)
            acts = self.turn_actions()
        tid = self.reckless_weapon_tile(acts)
        if not tid:
            res["message"] += " Aucune attaque au corps à corps disponible ce tour : l'avantage s'appliquera."
            return
        sub = self.use_turn_action(tid, acts=acts)
        if sub["ok"] and sub.get("attaque") is not None:
            sub["attaque"].title = "Attaque téméraire — " + sub["attaque"].title.split("Attaque — ", 1)[-1]
            res.update(attaque=sub["attaque"], degats=sub.get("degats"), slot=sub.get("slot"),
                       message="Attaque téméraire : avantage. " + sub["message"])
            if sub.get("lutte_bagarreur"):
                res["lutte_bagarreur"] = True

    def opportunity_slot(self) -> dict:
        """v55 : arme de l'attaque d'opportunité : la première arme de corps à corps équipée, sinon mains nues."""
        for slot in self.ch.armes_cac:
            if slot.get("nom") and slot["nom"] in self.db.weapons and not self.is_ranged_attack(slot):
                return slot
        return self.unarmed_slot()

    def opportunity_beast(self) -> Optional[int]:
        """v64 : rang de l'attaque d'opportunité sous une forme de bête (celle qui frappe le plus fort au contact)."""
        rows = [(i, a) for i, a in enumerate(self.beast_attacks()) if "/" not in a["portee"]]

        def mean(f: str) -> float:
            dice = re.findall(r"(\d+)d(\d+)", f)
            flat = re.sub(r"\d+d\d+", "", f)
            return sum(int(n) * (int(k) + 1) / 2 for n, k in dice) + sum(int(x) for x in re.findall(r"[+-]?\d+", flat))
        return max(rows, key=lambda r: mean(r[1]["degats"]))[0] if rows else None

    def _beast_hit(self, index: int) -> dict:
        """Jet d'attaque et dégâts de l'attaque `index` de la forme active."""
        a = self.beast_attacks()[index]
        dmg = a["degats"]
        rage = self.rage_damage_bonus() if ("rage" in self.active_effect_keys() and a.get("carac") == "FOR"
                                           and "distance" not in norm(a.get("portee", ""))) else 0
        if rage:                                         # v53 : rage en forme sauvage (attaques de Force)
            dmg = R.add_flat(dmg, rage) if "d" in dmg else str(int(dmg) + rage)
        dtype, parts = a["type"], []
        extra = re.fullmatch(r"(\S+)\s*\+\s*(\d+d\d+)\s+(\S+)", a["type"] or "")
        if extra:                                        # v54 : « 2d10+8 perforants + 2d6 feu » (morsure de dragon)
            dtype, parts = extra.group(1), [(dmg, extra.group(1)), (extra.group(2), extra.group(3))]
            dmg = "{}+{}".format(dmg, extra.group(2))
        return {"attaque": self.beast_attack_spec(a),
                "degats": D.DamageSpec("{} — {}".format(self.ch.forme_active, a["nom"]) +
                                       (" (rage +{})".format(rage) if rage else ""), dmg, dtype, parts=parts)}

    SURGE_PENDING = "sursaut:action"                     # v55 : action supplémentaire du Sursaut d'activité

    def use_turn_action(self, tile_id: str, count: int = 0, acts: Optional[list] = None) -> dict:
        """Dépense l'économie d'action et renvoie ce qu'il faut animer :
        {ok, message, attaque (RollSpec|None), degats (DamageSpec|None), soin, sort (nom à lancer via l'onglet Magie)}.
        `acts` : la liste `turn_actions()` déjà calculée pour ce personnage tel quel (évite de la recalculer)."""
        res = self._use_turn_action(tile_id, count, acts)
        if res.get("ok"):
            if tile_id == "classe:sursaut":
                self.mark_per_turn("sursaut_ce_tour")    # v81 : Charge arcanique
            if tile_id == "classe:sursaut":              # v55 : l'action supplémentaire (demande utilisateur)
                if self.SURGE_PENDING not in self.ch.tour_utilises:
                    self.ch.tour_utilises = list(self.ch.tour_utilises) + [self.SURGE_PENDING]
            note = self._surge_release()
            if note:
                res["message"] = (res.get("message") or "").rstrip() + " " + note
        return res

    def _surge_release(self) -> str:
        """v55 : Sursaut d'activité — une fois l'action en cours terminée (toutes les attaques de l'action Attaquer
        faites, ou une autre action), l'action est de nouveau disponible, avec une nouvelle action Attaquer."""
        if self.SURGE_PENDING not in self.ch.tour_utilises or not self.ch.tour_action:
            return ""
        done = int(self.ch.tour_attaques)
        if 0 < done < self.attacks_per_action():
            return ""                                    # l'action Attaquer n'est pas finie
        self.ch.tour_utilises = [k for k in self.ch.tour_utilises if k != self.SURGE_PENDING]
        self.ch.tour_action = False
        self.ch.tour_attaques = 0
        return "Sursaut d'activité : action supplémentaire disponible."

    def _tile_follow_up(self, aid: str, res: dict) -> None:
        """Suite d'une tuile de classe qui agit sur le tour (audit des capacités, lot 1) : attaque supplémentaire,
        test résolu comme une action commune (`tests`), action Aider."""
        if aid == "cap:frappe_eclair_samourai":          # renonce à l'avantage : une attaque de plus dans l'action
            res["message"] = "Frappe éclair : attaque supplémentaire contre la même cible (attaque {} / {}).".format(
                int(self.ch.tour_attaques) + 1, self.attacks_per_action())
        elif aid == "cap:prise_fer":                     # agripper ou bousculer par l'action bonus
            res["tests"], res["dd"] = ["Athlétisme"], 0
            res["message"] = "Prise de fer : test de Force (Athlétisme) contre Athlétisme ou Acrobaties de la cible."
        elif aid == "cap:mains_lestes":                  # Action astucieuse du voleur
            res["tests"], res["dd"] = ["Escamotage"], 0
            res["message"] = ("Mains lestes : test de Dextérité (Escamotage) — ou utilisez vos outils de voleur / un "
                              "objet (action bonus dépensée).")
        elif aid in ("cap:sagacite_combat", "cap:panache", "cap:oeil_percant"):
            res["tests"], res["dd"] = {"cap:panache": ["Persuasion"], "cap:oeil_percant": ["Perception", "Investigation"]
                                       }.get(aid, ["Perspicacité"]), 0
            res["message"] = {"cap:panache": "Panache : test de Charisme (Persuasion) contre Sagesse (Perspicacité).",
                              "cap:oeil_percant": "Œil perçant : test de Perception ou d'Investigation."
                              }.get(aid, "Test de Sagesse (Perspicacité) contre Charisme (Tromperie) de la cible.")
        elif aid == "cap:maitre_tactique":
            res["aider"] = True
            res["message"] = ("Maître tacticien : action Aider par une action bonus — l'allié a l'avantage à son "
                              "prochain test ou à sa prochaine attaque (cible à 9 m ou moins).")

    def _spend_one_attack_effects(self) -> None:
        """v55 : Foulée sélène, Pas de l'ombre, Visée stable — l'avantage ne vaut que pour la prochaine attaque
        (le jet vient d'être préparé avec l'avantage)."""
        from .class_actions import ONE_ATTACK_EFFECTS
        for k in ONE_ATTACK_EFFECTS:
            if k in self.ch.effets_actifs:
                self.remove_effect(k)
                if k == "coup_au_but" and norm(self.ch.concentration or "") == "coup au but":
                    self.break_concentration()

    def tile_options(self, tile_id: str) -> list[dict]:
        """v55 : options d'une tuile à choix (Esprit totem, Révélation dans la chair) : [{nom, description}]."""
        if not tile_id.startswith("classe:"):
            return []
        a = next((x for x in self.class_actions() if x["id"] == tile_id[len("classe:"):]), None)
        if not a or a.get("actif"):
            return []
        if a.get("choix") == "conduit":                  # v55 : option de Conduit divin (comme l'onglet Classes)
            return [{"nom": o["nom"], "description": o.get("court") or o.get("description", "")[:160]}
                    for o in self.channel_options(a["classe"])]
        if len(a.get("sorts_libres") or []) > 1:         # v55 : sort lancé par la capacité, au choix
            return [{"nom": n, "description": "Niveau {}".format((self.db.find_spell(n) or {}).get("niveau", "?"))}
                    for n in a["sorts_libres"]]
        if a.get("choix") != "forme":
            return []
        return [{"nom": o["nom"], "description": o.get("description", "")} for o in a.get("options_effet") or []]

    def state_targets(self, tile_id: str) -> Optional[dict]:
        """v55 : capacité qui pose un état sur d'autres créatures : {cible: allies|soi_allies|aura, max, effet,
        rounds} (le site demande les camarades ; l'exe demande seulement si l'état vous concerne)."""
        if not tile_id.startswith("classe:"):
            return None
        a = next((x for x in self.class_actions() if x["id"] == tile_id[len("classe:"):]), None)
        if not a or not a.get("etat_cible") or a.get("actif"):
            return None
        return {"cible": a["etat_cible"], "max": int(a.get("etat_max") or 1), "effet": a.get("effet", ""),
                "rounds": int(a.get("etat_rounds") or 0), "nom": a["nom"]}

    def lay_on_hands_turn(self, amount: int, target: str = "soi", cure: bool = False) -> dict:
        """Tuile Imposition des mains (Action ; Action bonus en 2024) : puise dans la réserve, soigne si la cible
        est le personnage, puis dépense l'action du tour. Renvoie le résultat de use_lay_on_hands."""
        t = next((x for x in self.turn_actions() if x["id"] == "classe:imposition"), None)
        if t is None or not t["disponible"]:
            return {"ok": False, "soin": 0, "depense": 0,
                    "message": "Imposition des mains : {}".format(t["raison"]) if t else "Action indisponible."}
        out = self.use_lay_on_hands(amount, target, cure)
        if out["ok"]:
            self.spend_economy(t["type"])
        return out

    def _use_turn_action(self, tile_id: str, count: int = 0, acts: Optional[list] = None) -> dict:
        t = next((x for x in (self.turn_actions() if acts is None else acts) if x["id"] == tile_id), None)
        res = {"ok": False, "message": "", "attaque": None, "degats": None, "soin": False, "sort": ""}
        if t is None:
            res["message"] = "Action indisponible."
            return res
        if not t["disponible"]:
            res["message"] = "{} : {}".format(t["nom"], t["raison"])
            return res
        kind, ref = t["type"], t["ref"]
        cact, cflags = {"id": ""}, (False, False, False, False)
        if tile_id.startswith("classe:"):                 # lecture seule, une fois (vitesse du site web)
            with self.batch():
                cact = next((a for a in self.class_actions() if a["id"] == ref.get("action")), {"id": ""})
                cflags = (bool(self.after_roll_tile(cact)), bool(self.rider_tile_explains(cact)),
                          bool(self.defense_tile(cact)),
                          bool(self.ally_damage(tile_id)) and getattr(self, "tile_damage", None) is None)
        if tile_id.startswith("arme:main_secondaire"):   # combat à deux armes : action bonus, d20 distinct
            slot = self.off_hand_slot()
            nick = self.nick_available(slot)
            if nick:                                     # v54 : Coup double — partie de l'action Attaquer, 1/tour
                self.mark_per_turn("coup_double")
            else:
                self.spend_economy("Action bonus")
                if self.per_turn_used("main_secondaire"):
                    self.mark_per_turn("main_secondaire_bonus")
            self.mark_per_turn("main_secondaire")
            spec = self.weapon_attack_spec(slot)
            if spec is not None:
                spec.title = "Main secondaire — " + spec.title
            res.update(ok=True, attaque=spec, degats=self.weapon_damage_spec(slot, offhand=True),
                       message="{} : attaque ({}).".format(t["nom"], "Coup double, dans l'action Attaquer" if nick
                                                           else "action bonus"))
            if ref.get("lancer"):                        # v54 : arme de la main secondaire lancée
                self._mark_thrown_res(res, slot)
            self._spend_one_attack_effects()
        elif tile_id.startswith("arme:"):
            slot = self.unarmed_slot() if ref.get("mains_nues") else self.model_slot() if ref.get("modele") else \
                self.card_slot() if ref.get("carte") else \
                self.bite_slot() if ref.get("morsure") else self.shadow_slot() if ref.get("lame_ombres") else \
                self.improvised_slot(bool(ref.get("lancer"))) if ref.get("improvisee") else \
                getattr(self.ch, ref["slot"])[ref["index"]]
            blade = self.blade_ready() and (ref.get("slot") == "armes_cac" or self.true_strike() and ref.get("slot") == "armes_distance")
            if blade:                                    # l'attaque du sort n'ouvre pas l'Attaque supplémentaire
                self.ch.etat_classe["sort_impact"]["lame"] = "lancee"
            else:
                self.ch.tour_attaques = int(self.ch.tour_attaques) + 1
            self.spend_economy(kind)
            with self.batch():                           # lecture seule, après la dépense (vitesse du site web)
                n = self.attacks_per_action()
                res["slot"] = slot                       # v52 : munitions consommées au jet
                res["degats"] = self.weapon_damage_spec(slot)
                res.update(ok=True, attaque=self.weapon_attack_spec(slot), message="{} : attaque {} / {}.".format(
                    t["nom"], self.ch.tour_attaques, n) if n > 1 and not blade else "{} : attaque.".format(t["nom"]))
            if ref.get("lancer"):                        # v54 : tuile « 🎯 Lancer » (ou fléchette, filet)
                self._mark_thrown_res(res, slot)
            self._spend_one_attack_effects()
            if ref.get("improvisee") and res["degats"] is not None:   # v54 : type selon l'objet
                from .improvised import IMPROVISED_TYPES
                res["degats"].type_choices = list(IMPROVISED_TYPES)
            if ref.get("carte") and res["degats"] is not None:
                from .artificier import CARD_TYPES
                res["degats"].type_choices = list(CARD_TYPES)
            if (ref.get("improvisee") or ref.get("mains_nues")) and self.tavern_grapple_available():
                res["lutte_bagarreur"] = True            # v54 : Bagarreur de tavernes 2014 — lutte si ça touche
        elif tile_id == "rappel:lame_ombres":             # v78
            self.spend_economy(kind)
            self.ch.etat_classe.pop("lame_ombres", None)
            res.update(ok=True, message="La Lame d'ombres réapparaît dans votre main.")
        elif tile_id.startswith("ramasser:"):             # v54 : ramasser une arme lancée
            groups = self.thrown_groups()
            g = groups[ref["ramasser"]] if ref["ramasser"] < len(groups) else None
            msg = self.pick_up_thrown(g["nom"], g["objet"]) if g else ""
            res.update(ok=bool(msg), message=msg or "Rien à ramasser.")
        elif tile_id.startswith("bete:"):                 # v45 : attaque de la bête
            attacks = self.beast_attacks()
            a = attacks[ref["bete"]] if ref["bete"] < len(attacks) else None
            if a is None:
                res["message"] = "Attaque de la bête indisponible."
                return res
            self.ch.tour_attaques = int(self.ch.tour_attaques) + 1
            self.spend_economy(kind)
            res.update(self._beast_hit(ref["bete"]), ok=True, bete=ref["bete"], message="{} : attaque{}.".format(
                t["nom"], " {} / {}".format(self.ch.tour_attaques, self.attacks_per_action())
                if self.attacks_per_action() > 1 else ""))
        elif tile_id.startswith("monture:"):              # v54 : descendre de selle
            res.update(ok=True, message=self.mount_toggle(ref["monture"]))
        elif tile_id.startswith("compagnon:"):            # v52 : attaque du compagnon sur votre ordre
            inst = self.menagerie_get(ref["compagnon"])
            sheet = self.entity_sheet(inst) if inst else None
            a = sheet["actions"][ref["attaque"]] if sheet and ref["attaque"] < len(sheet["actions"]) else None
            if a is None:
                res["message"] = "Compagnon indisponible."
                return res
            self.spend_economy(kind)
            res.update(ok=True, attaque=self.entity_attack_spec(inst, a),
                       degats=self.creature_damage_spec(inst, a),
                       message="{} : attaque sur votre ordre.".format(sheet["nom"]))
        elif tile_id.startswith("objet:"):                # v45 : capacité d'un objet magique
            out = self.use_item_power(ref["pouvoir"], count)   # v52 : charges / perles choisies
            if out["ok"]:
                self.spend_economy(kind)
            res.update(ok=out["ok"], message=out["message"], objet=out if out["ok"] else None,
                       objet_sort=out.get("sort", ""), objet_niveau=out.get("niveau", 0),
                       destruction=out.get("destruction", False), entree=out.get("entree"))
        elif tile_id.startswith("sort:"):
            res.update(ok=True, sort=ref["sort"], message="{} : lancement.".format(t["nom"]),
                       emplacement=ref.get("emplacement", True), limite=ref.get("limite", ""),
                       niveau_effectif=ref.get("niveau_effectif", 0), effet=ref.get("effet", ""))
            self.spend_economy(kind, "sort:" + ref["sort"])   # l'emplacement est dépensé par le lancement
            if kind == "Action bonus":
                self.mark_per_turn(self.BONUS_SPELL)
            elif kind == "Action" and ref.get("niveau"):
                self.mark_per_turn(self.ACTION_SPELL)
        elif tile_id == "classe:imposition":             # points et cible demandés par l'interface
            res.update(ok=False, imposition=True, message="Imposition des mains : choisissez les points et la cible.")
        elif tile_id.startswith("classe:") and cflags[0]:
            res.update(ok=False, apres_jet=True, message="{} s'utilise après le jet : bouton « {} » dans la "
                       "fenêtre de dés (l'utilisation est décomptée à ce moment-là).".format(t["nom"], t["nom"]))
        elif tile_id.startswith("classe:") and cflags[1]:
            res.update(ok=False, au_toucher=True, message="{} s'active quand une attaque touche : cochez-la dans « L'attaque "
                       "touche-t-elle ? » (l'utilisation est décomptée à ce moment-là).".format(t["nom"]))
        elif tile_id.startswith("classe:") and cflags[2]:
            res.update(ok=False, defense=True, message="{} s'utilise quand on vous attaque : bouton dans « 🛡 On "
                       "m'attaque ! » (la réaction est décomptée à ce moment-là).".format(t["nom"]))
        elif tile_id.startswith("classe:") and cflags[3]:
            res["message"] = "{} : indiquez les dégâts que subit la créature.".format(t["nom"])
        elif tile_id == "classe:cap:protection_projetee" and not self.ward()["pv"]:
            res["message"] = "Protection projetée : votre Égide arcanique n'a plus de PV."
        elif tile_id == "classe:cap:frappe_eclair_samourai" and not int(self.ch.tour_attaques or 0):
            res["message"] = "Frappe éclair : seulement pendant l'action Attaquer (renoncez à l'avantage d'une attaque)."
        elif tile_id.startswith("classe:"):
            choice, self.tile_choice = getattr(self, "tile_choice", "") or "", ""
            act = cact if cact.get("id") else {}
            spells = act.get("sorts_libres")
            if spells is not None:                       # v55 : capacité qui lance un sort
                spell = choice if choice in spells else spells[0] if len(spells) == 1 else ""
                if not spell:
                    res["message"] = "{} : {}.".format(t["nom"], "choisissez le sort" if spells
                                                       else "aucun sort éligible sur la fiche")
                    return res
                if act.get("sort_emplacement"):          # Incarnation de la loi : il faut un emplacement libre
                    lvl = int((self.db.find_spell(spell) or {}).get("niveau") or 1)
                    if not self.lowest_free_slot(lvl):
                        res["message"] = "{} : aucun emplacement de niveau {} ou plus disponible.".format(t["nom"], lvl)
                        return res
                choice = ""
            out = self.use_class_action(ref["action"], choice=choice)
            res.update(ok=out["ok"], message=out["message"], attaque=out.get("attaque"), degats=out.get("degats"),
                       soin=out.get("soin", False), pv_temp_si_touche=out.get("pv_temp_si_touche", 0),
                       frappes=out.get("frappes", 1), save=out.get("save"))
            if out.get("slot") is not None:              # v55 : attaque à mains nues (Longues dents)
                res["slot"] = out["slot"]
            if out["ok"] and act.get("effet") == "rage" and "rage" in self.active_effect_keys() \
                    and self.rage_heavy_armor():           # v55 : 2014 — rage permise, mais sans ses avantages
                res["message"] += (" ⚠ Armure lourde : la rage ne donne ni bonus aux dégâts, ni résistances, "
                                   "ni avantage aux tests et sauvegardes de Force.")
            if out["ok"] and ref.get("action") == "attaque_temeraire":
                self._reckless_attack(res)
            if out["ok"]:
                self._tile_follow_up(ref.get("action", ""), res)
            if out["ok"] and self.ally_damage(tile_id):      # v55 : dégâts pris à la place de l'allié
                res["message"] = "{} — {}".format(out["message"], self.apply_ally_damage(ref["action"],
                                                                                      self.tile_damage))
            self.tile_damage = None
            if out["ok"] and spells is not None:         # le sort est lancé par l'interface, sans emplacement
                sp = self.db.find_spell(spell) or {}
                if ref["action"] == "cap:stockage_sort":
                    self.ch.etat_classe["sort_stocke"] = sp.get("nom", spell)
                res.update(sort_classe=sp.get("nom", spell), sort_niveau=int(sp.get("niveau") or 0),
                           sort_emplacement=bool(act.get("sort_emplacement")),
                           message="{} : {}.".format(t["nom"], sp.get("nom", spell)))
            if out["ok"] and kind != "Réaction":            # la réaction est déjà synchronisée par use_class_action
                self.spend_economy(kind)
        elif tile_id.startswith("reaction:"):
            special = ref["reaction"] == "opportunite" and self.vigilant_defender()
            if not special:
                self.ch.reaction_utilisee = ref["reaction"]
            res.update(ok=True, message="{} : {}.".format(t["nom"].lstrip("★ "), "réaction spéciale du Défenseur vigilant "
                       "(votre réaction reste libre)" if special else "réaction du round utilisée"))
            beast = self.opportunity_beast() if ref["reaction"] == "opportunite" else None
            if beast is not None:                          # v64 : sous une forme, l'attaque de la bête, jamais l'arme
                res["bete"], hit = beast, self._beast_hit(beast)
                hit["attaque"].title = "Attaque d'opportunité — " + hit["attaque"].title
                res.update(hit, message="Attaque d'opportunité ({}) : réaction du round utilisée.".format(
                    self.beast_attacks()[beast]["nom"]))
            elif ref["reaction"] == "opportunite":         # v55 : attaque de base au corps à corps
                slot = self.opportunity_slot()
                with self.batch():                       # lecture seule, après la dépense
                    res["slot"] = slot
                    res["attaque"] = self.weapon_attack_spec(slot)
                    res["degats"] = self.weapon_damage_spec(slot)
                if res["attaque"] is not None:
                    res["attaque"].title = "Attaque d'opportunité — " + res["attaque"].title.split("Attaque — ", 1)[-1]
                    res["message"] = "Attaque d'opportunité ({}) : réaction du round utilisée.".format(slot["nom"])
        elif tile_id in ("inspiration:utiliser", "inspiration:recevoir"):
            self.ch.inspiration = tile_id == "inspiration:recevoir"
            res.update(ok=True, message="Inspiration {}.".format("reçue" if self.ch.inspiration else "utilisée"))
        elif tile_id.startswith("rapide:"):              # v53 : l'effet (potion, sort du parchemin) se fait dans l'interface
            slot = self.quick_slots()[int(tile_id.split(":")[1])]
            if slot and slot.get("genre") == "lumiere":    # v56 : torche, bougie, lanterne allumée / éteinte ici
                from .light import light_key_for_item
                ok, text = self.toggle_light(light_key_for_item(slot["nom"]))
                res.update(ok=ok, message=text)
            else:
                self.spend_economy(kind)
                res.update(ok=True, rapide=slot, message="{} : {}.".format(t["nom"], kind.lower()))
        elif tile_id.startswith("presage:"):               # v53 : dé de présage utilisé pour une autre créature
            self.use_portent(ref["presage"])
            res.update(ok=True, message="Présage : le dé {} est utilisé.".format(ref["presage"]))
        elif tile_id == "recit:raconter":                  # v53 : récit conféré (l'interface affiche et lance)
            tale = self.tell_tale()
            self.spend_economy(kind)
            res.update(ok=bool(tale), recit=tale, message="Récit raconté : {}.".format(tale["titre"]) if tale else "")
        elif tile_id == "souhait:limite":
            self.spend_economy(kind)
            res.update(ok=True, message=self.use_limited_wish())
        elif tile_id.startswith("sorc:"):                 # v53 : Source de magie — choix fait par l'interface
            pick = getattr(self, "sorc_choice", None)
            if pick in (None, ""):
                res.update(ok=False, message="Choisissez l'emplacement.")
            else:
                msg = self.create_spell_slot(int(pick)) if ref["sorc"] == "creer" else self.convert_slot_to_points(pick)
                ok = msg.startswith("Source de magie")
                if ok:
                    self.spend_economy(kind)
                res.update(ok=ok, message=msg)
            self.sorc_choice = None
        elif tile_id == "instrument:jouer":              # v53 : Charisme (Représentation) avec l'instrument
            use, dd = getattr(self, "tool_use", None) or ("", 0)
            self.spend_economy(kind)
            res.update(ok=True, outil=ref["instrument"], test=self.instrument_check_spec(use, dd), dd=dd,
                       message="{} : {}.".format(ref["instrument"], use or "vous jouez"))
            self.tool_use = None
        elif tile_id.startswith("outil:"):                 # v53 : test d'outil (utilisation choisie par l'interface)
            use, dd = getattr(self, "tool_use", None) or ("", 0)
            self.spend_economy(kind)
            res.update(ok=True, outil=ref["outil"], test=self.tool_check_spec(ref["outil"], use, dd), dd=dd,
                       message="{} : {}.".format(ref["outil"], use or "test d'outil"))
            self.tool_use = None
        elif tile_id.startswith("pacte:"):                 # v53 : Pacte de la lame — choix fait par l'interface
            what, pick = ref["pacte"], getattr(self, "pact_choice", None)
            dtype = getattr(self, "pact_damage", "") or ""
            if what == "congedier":
                res.update(ok=True, message=self.dismiss_pact_weapon())
            elif pick is None or pick == "":
                res.update(ok=False, pacte_choix=what, message="Choisissez l'arme.")
            else:
                msg = self.conjure_pact_weapon(pick, dtype) if what == "invoquer" else \
                    self.bind_pact_weapon(int(pick), dtype)
                ok = not msg.startswith(("Pas de", "Forme", "Cette arme"))
                if ok:
                    self.spend_economy(kind)
                res.update(ok=ok, message=msg)
            self.pact_choice, self.pact_damage = None, ""
        elif tile_id.startswith("echo:"):                  # v53 : Chevalier de l'Écho
            what = ref["echo"]
            if what == "manifester":
                self.spend_economy(kind)
                res.update(ok=True, message=self.manifest_echo())
            elif what == "echanger" and self.in_combat() and \
                    self.turn_state()["vitesse"] - float(self.ch.tour_deplacement or 0) < 4.5:
                res.update(ok=False, message="Échanger de place coûte 4,50 m de déplacement : il ne vous en reste pas assez.")
            elif what == "echanger":
                self.spend_economy(kind)
                if self.in_combat():                     # v81 : le déplacement est vraiment dépensé
                    self.ch.tour_deplacement = float(self.ch.tour_deplacement or 0) + 4.5
                res.update(ok=True, message="Vous échangez de place avec votre écho (4,50 m de déplacement dépensés).")
            elif what == "detruit":
                self.destroy_echo()
                res.update(ok=True, echo_detruit=True, message="Écho détruit.")
            else:
                self.spend_economy(kind)
                self.dismiss_echo()
                res.update(ok=True, message="Écho congédié.")
        elif tile_id == "modele:changer":                  # v53 : Armurier — le choix se fait dans l'interface
            res.update(ok=True, modele_changer=True, message="Modèle d'armure : choisissez Gardien ou Infiltré.")
        elif tile_id == "potion:boire":                    # le choix et l'effet de la potion se font dans l'interface
            self.spend_economy("Action bonus")
            res.update(ok=True, potion=True, message="Boire une potion : action bonus.")
        elif tile_id.startswith("commune:"):
            cid = tile_id.split(":", 1)[1]
            with self.batch():                           # lecture seule (vitesse : DD de lutte par action)
                effect = next((c[4] for c in self.common_actions() if c[0] == cid), "")
            tests = self.common_action_tests(cid)
            if cid in ("saisir", "bousculer"):           # remplace une attaque de l'action Attaquer
                self.ch.tour_attaques = int(self.ch.tour_attaques) + 1
                n = self.attacks_per_action()
                more = " (attaque {} / {})".format(self.ch.tour_attaques, n) if n > 1 else ""
                if self.sheet_edition == 2024:
                    res["message"] = "{}{} : la cible fait un JS de Force ou de Dextérité DD {}.".format(
                        t["nom"], more, self.grapple_dc())
                else:
                    res["message"] = "{}{} : test de Force (Athlétisme) contre Athlétisme ou Acrobaties.".format(
                        t["nom"], more)
                    res["tests"], res["dd"] = ["Athlétisme"], 0
            elif cid == "liberer":                       # v52 : Agrippé / Entravé
                res["liberer"] = self.escape_conditions()
                res["competence"] = self.escape_skill()
                res["dd"] = ESCAPE_DC_2024 if self.sheet_edition == 2024 else 0
                res["message"] = "Se libérer : test de {}.".format(res["competence"])
            elif tests:
                res["tests"], res["dd"] = tests
                res["message"] = "{} : test de {}.".format(t["nom"], " / ".join(tests[0]))
            elif effect:
                self.add_effect(effect)
            self.spend_economy(kind)
            res["ok"] = True
            res["commune"] = cid
            res["message"] = res["message"] or "{}{}.".format(t["nom"], " — effet actif" if effect else "")
        return res

    # ------------------------------------------------------------------ v52 : actions communes selon l'édition
    def grapple_dc(self) -> int:
        """DD de Saisir / Bousculer 2024 : 8 + modificateur de Force + bonus de maîtrise."""
        return 8 + self.mod("Force") + self.prof

    def common_actions(self) -> list[tuple]:
        base = list(COMMON_ACTIONS)
        base.insert(next(i for i, c in enumerate(base) if c[0] == "objet"), READY)
        if self.sheet_edition != 2024:
            base = [c if c[0] != "cacher" else c[:5] + ("Test de Dextérité (Discrétion) contre la Perception passive "
                                                        "des ennemis, hors de vue : réussite = état Caché.",)
                    for c in base]
            return base + self._escape_action()
        out = []
        for c in base:
            desc = COMMON_2024.get(c[0])
            out.append(c[:5] + (desc.replace("{DD}", str(self.grapple_dc())),) if desc else c)
        i = next(i for i, c in enumerate(out) if c[0] == "objet")
        return out[:i] + EXTRA_2024 + out[i:] + self._escape_action()

    def _escape_action(self) -> list[tuple]:
        """v52 : tuile « Se libérer » quand on est agrippé ou entravé."""
        return [ESCAPE] if self.escape_conditions() else []

    def common_action_tests(self, cid: str):
        """(compétences proposées, DD) d'une action commune qui se résout par un test ; None sinon."""
        if self.sheet_edition == 2024 and cid in COMMON_TESTS_2024:
            return COMMON_TESTS_2024[cid]
        skills, dc = COMMON_TESTS.get(cid, (None, 0))
        if skills is None:
            return None
        return skills, (dc if self.sheet_edition == 2024 else 0)

    def resolve_common_test(self, cid: str, skill: str, total: int, dc: int = 0) -> str:
        """Résultat du test d'une action commune (Se cacher : état Caché / Invisible sur une réussite)."""
        if cid == "cacher":
            if dc and total < dc:
                return "Se cacher : {} contre DD {} — vous restez visible.".format(total, dc)
            self.add_effect("cache")
            return ("Se cacher : {} contre DD {} — caché (Invisible) ; DD {} pour vous trouver.".format(total, dc, total)
                    if dc else "Se cacher : {} — caché si c'est au moins la Perception passive des ennemis."
                    .format(total))
        if dc:
            return "{} : {} contre DD {} — {}.".format(skill, total, dc, "réussite" if total >= dc else "échec")
        return "{} : {} (le MJ compare au DD ou au jet adverse).".format(skill, total)

    def drinkable_potions(self) -> list[dict]:
        """Potions, élixirs, philtres et antitoxines de l'inventaire (les huiles s'appliquent, elles ne se boivent pas)."""
        return [c for c in self.consumables() if not norm(c["nom"]).startswith("huile")]

    def use_auto_reaction(self) -> dict:
        r = self.auto_reaction()
        if r is None:
            return {"ok": False, "message": "Aucune réaction réglée sur « Automatique »."}
        if self.ch.reaction_utilisee:
            return {"ok": False, "message": "Réaction déjà utilisée ce round."}
        if self.incapacitated():                         # v54 : neutralisé
            return {"ok": False, "message": "{} : pas de réaction.".format(self.incapacitated())}
        self.ch.reaction_utilisee = r["cle"]
        return {"ok": True, "message": "{} : réaction du round utilisée.".format(r["nom"])}
