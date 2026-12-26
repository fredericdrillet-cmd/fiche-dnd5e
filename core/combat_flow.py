"""
Résolution unifiée des actions du Combat (v39) — logique pure, mélangée à `Engine`.

    - Armes : main principale (Action, Attaque supplémentaire), main secondaire (Action bonus, combat à deux armes :
      dégâts sans modificateur sauf s'il est négatif ou avec le style Combat à deux armes), mains nues si la main
      principale est vide. Les données viennent des cases « Main principale » / « Main secondaire » / « Distance »
      du mannequin (ch.armes_cac[0], ch.armes_cac[1], ch.armes_distance[0]).
    - Bonus de dégâts des effets actifs (Faveur divine, Marque du chasseur, Maléfice…) : inconditionnels ajoutés aux
      dés, conditionnels (« cible marquée ») proposés après un coup qui touche.
    - Maître de guerre : une tuile par manœuvre apprise (dé de supériorité dépensé ; manœuvres offensives = attaque
      avec l'arme équipée + dé aux dégâts, Attaque précise = dé au jet d'attaque, DD affiché).
    - Roublard : Attaque sournoise (arme de finesse ou à distance, 1 fois par tour, dégâts de l'arme + Xd6) et une
      tuile par option d'Action astucieuse (Foncer, Se désengager, Se cacher).
    - Sorts : `spell_resolution()` décrit le jet (attaque de sort, JS avec DD, automatique, soins) au niveau
      d'emplacement effectivement dépensé (surclassement, Magie des pactes).
"""
from __future__ import annotations

import math
import random
import re
from typing import Optional

from . import buff_spells as BS
from .channel_tiles import OPTIONS as CONDUITS, key_of
from . import dice as D
from . import effects as FX
from . import rules as R
from .hit_riders import EXTRA, MANEUVERS_FX, MANEUVERS_NOT, RIDERS, SHOTS, HitRidersMixin
from .rules import norm
from .features_2024 import sub_norm_of

# manœuvre -> (flux, type d'action) ; flux : « attaque » (attaque d'arme + dé aux dégâts), « precise » (dé ajouté au
# jet d'attaque), « riposte » (attaque d'arme en réaction + dé), « de » (seul le dé est lancé)
MANEUVER_FLOWS = {
    "Attaque menaçante": ("attaque", "Action"), "Attaque précise": ("precise", "Action"),
    "Attaque repoussante": ("attaque", "Action"), "Attaque avec feinte": ("de", "Action bonus"),
    "Croc-en-jambe": ("attaque", "Action"), "Désarmement": ("attaque", "Action"),
    "Distraction": ("attaque", "Action"), "Fente": ("attaque", "Action"), "Jeu de jambes": ("de", "Spécial"),
    "Manœuvre tactique": ("attaque", "Action"), "Parade": ("parade", "Réaction"), "Provocation": ("attaque", "Action"),
    "Ralliement": ("ralliement", "Action bonus"), "Riposte": ("riposte", "Réaction"),
    "Attaque balayage": ("balayage", "Action"), "Commandement": ("de", "Spécial"),
    # Chaudron des merveilles de Tasha
    "Embuscade": ("de", "Spécial"), "Échange de position": ("de", "Spécial"), "Garde préparée": ("riposte", "Réaction"),
    "Présence imposante": ("de", "Spécial"), "Frappe agrippante": ("de", "Action bonus"),
    "Lancer rapide": ("attaque_lancer", "Action bonus"), "Évaluation tactique": ("de", "Spécial"),
}
CUNNING = [("foncer", "Foncer", "🏃", "foncer"), ("desengager", "Se désengager", "↩️", "desengagement"),
           ("cacher", "Se cacher", "🫥", "cache")]
DUAL_WIELDER_FEATS = ("combattant a deux armes", "maitre des armes doubles")


def maneuvers_known(level: int) -> int:
    """Maître de guerre : 3 manœuvres au niveau 3, 5 au 7, 7 au 10, 9 au 15."""
    return 0 if level < 3 else 3 if level < 7 else 5 if level < 10 else 7 if level < 15 else 9


def _slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", norm(text)).strip("-")


class CombatFlowMixin:
    # ------------------------------------------------------------------ armes équipées (mannequin)
    def main_hand_slot(self) -> Optional[dict]:
        slot = self.ch.armes_cac[0] if self.ch.armes_cac else None
        return slot if slot and slot.get("nom") and slot["nom"] in self.db.weapons and not slot.get("lancee") else None

    def off_hand_slot(self) -> Optional[dict]:
        slot = self.ch.armes_cac[1] if len(self.ch.armes_cac) > 1 else None
        return slot if slot and slot.get("nom") and slot["nom"] in self.db.weapons and not slot.get("lancee") else None

    def ranged_slot(self) -> Optional[dict]:
        slot = self.ch.armes_distance[0] if self.ch.armes_distance else None
        return slot if slot and slot.get("nom") and slot["nom"] in self.db.weapons and not slot.get("lancee") else None

    def unarmed_slot(self) -> dict:
        """Mains nues ; +1 au toucher et aux dégâts avec le Tatouage de la griffe occulte (v53)."""
        bonus = self.tattoo_unarmed_bonus() if hasattr(self, "tattoo_unarmed_bonus") else 0
        if "armes_naturelles" in self.ch.effets_actifs and self.sheet_edition != 2024:
            bonus = max(bonus, 1)
        return {"nom": "Mains nues", "bonus": bonus, "maitrise": None}

    def off_hand_free(self, slot: Optional[dict] = None) -> bool:
        """v46 : main secondaire libre (ni bouclier, ni seconde arme) — une arme polyvalente se tient alors à deux
        mains. `slot` = arme examinée : l'arme de la main secondaire elle-même est toujours à une main."""
        ch = self.ch
        if ch.armure.get("bouclier"):
            return False
        off = ch.armes_cac[1] if len(ch.armes_cac) > 1 else {}
        if slot is not None and off is slot:
            return False
        return not (off.get("nom") and off["nom"] in self.db.weapons and not off.get("lancee"))

    def dual_wielding(self) -> bool:
        return self.main_hand_slot() is not None and self.off_hand_slot() is not None

    def _props(self, slot: Optional[dict]) -> set[str]:
        w = self.db.weapons.get((slot or {}).get("nom", "")) or self.model_weapon((slot or {}).get("nom", "")) or {}
        return {norm(p) for p in w.get("proprietes", [])}

    def has_dual_wielder(self) -> bool:
        return any(norm(f).startswith(DUAL_WIELDER_FEATS) for f in self.chosen_feats())

    def offhand_status(self) -> tuple[bool, str]:
        """Attaque en main secondaire possible ? (règle du combat à deux armes, PHB p. 195)."""
        main, off = self.main_hand_slot(), self.off_hand_slot()
        if off is None:
            return False, "Aucune arme en main secondaire."
        if main is None:
            return False, "Aucune arme en main principale."
        feat = self.has_dual_wielder()
        for slot, label in ((main, "principale"), (off, "secondaire")):
            props = self._props(slot)
            w = self.db.weapons.get(slot["nom"], {})
            if w.get("type") != "cac" or "deux mains" in props:
                return False, "L'arme en main {} doit être une arme de corps à corps à une main.".format(label)
            if not feat and "legere" not in props:
                return False, ("L'arme en main {} doit avoir la propriété Légère (sauf don Combattant à deux "
                               "armes).".format(label))
        if int(self.ch.tour_attaques) <= 0:
            return False, "Faites d'abord l'action Attaquer avec l'arme de la main principale."
        return True, ""

    # ------------------------------------------------------------------ bonus de dégâts des effets actifs
    def damage_riders(self, slot: Optional[dict] = None) -> tuple[list[tuple[str, str]], list[tuple[str, str]]]:
        """([(source, dés)] toujours ajoutés, [(source, dés)] conditionnels) — Faveur divine, Marque du chasseur…"""
        always, conditional = [], []
        ranged = bool(slot) and self.is_ranged_attack(slot)
        for key in self.active_effect_keys():
            if ranged and key in BS.MELEE_ONLY:          # v61 : Fontaine de lune, Maillet occulte
                continue
            if key in BS.ON_ARM and (slot or {}).get("nom") == "Mains nues" or key in BS.AMMO_ONLY and not (
                    slot and self.ammo_kind(self.db.weapons.get(slot.get("nom", ""), {}))):
                continue                                 # v78 : Arme sacrée, Flèches enflammées
            if BS.is_weapon_buff(key):                   # v62 : une arme non magique, dés selon l'emplacement
                buff = self.weapon_spell_buff(slot) if slot else None
                if buff and buff[3] and buff[4] == key:
                    always.append((buff[0], buff[3]))
                continue
            fx = FX.EFFECTS.get(key) or {}
            text = str((fx.get("mods") or {}).get("degats", ""))
            m = re.match(r"^\+\s*(\d*d\d+)", text)
            if not m:
                continue
            kind = "" if text.count(",") > 1 else D.damage_type_in(text)     # Arme élémentaire : type au choix
            label = "{} ({})".format(fx["nom"], kind) if kind else fx["nom"]    # v60 : Faveur divine (radiants)
            (conditional if "(" in text and ("cible" in norm(text) or "1/tour" in norm(text)) else always).append(
                (label, m.group(1)))
        return always, conditional

    def weapon_damage_spec(self, slot: dict, offhand: bool = False, extra: str = "",
                           extra_label: str = "") -> Optional["D.DamageSpec"]:
        """Dégâts d'une arme équipée (prise, main secondaire, effets actifs) + dé supplémentaire éventuel
        (dé de supériorité, Attaque sournoise)."""
        st = self.weapon_stats(slot, offhand)
        if not st or not st.get("degats"):
            return None
        always, conditional = self.damage_riders(slot)
        if offhand:                                      # v78 : Arme sacrée imprègne une seule arme
            always = [a for a in always if not a[0].startswith("Arme sacrée (sort)")]
        cls_always, cls_once = self.class_weapon_riders(slot)       # v52 : Frappes radiantes, Frappe divine…
        always, conditional = always + cls_always, conditional + cls_once + self.subclass_weapon_riders() + \
            self.subclass24_riders()
        item_always, item_cond = self.item_damage_riders(slot)       # v52 : Épée ardente, arme sur mesure…
        wtype = st.get("type_degats", "")
        parts = [(st["degats"], wtype)]
        formula = st["degats"]
        notes = [n for n in st.get("styles", []) if n.startswith(("Gantelets tonnants", "Armure parachevée"))]   # v53
        for label, dice in always:
            formula += "+" + dice
            notes.append("{} : +{}".format(label, dice))
            parts.append((dice, D.damage_type_in(label) or wtype))
        for label, dice, dtype in item_always:
            formula += "+" + dice
            notes.append(label)
            parts.append((dice, dtype or wtype))
            always = always + [(label.split(" : ")[0] + " ({})".format(dtype) if dtype else label, dice)]
        conditional = list(conditional) + [(label, dice) for label, dice, _t in item_cond]
        if extra:
            formula += "+" + extra
            notes.append("{} : +{}".format(extra_label or "Bonus", extra))
            parts.append((extra, D.damage_type_in(extra_label) or wtype))
        if offhand:
            notes.append(next((n for n in st["styles"] if n.startswith("Main secondaire")), ""))
        grip = " ({})".format(st["prise"]) if st.get("prise") else ""
        calc = st.get("calcul", "")
        dice_extra = [(label, dice) for label, dice in always] + ([(extra_label or "Bonus", extra)] if extra else [])
        if dice_extra:                                    # v46 : dés ajoutés dans le calcul détaillé
            head, _, tail = calc.partition(" = ")
            calc = "{}{} = {}".format(head, "".join(" + {} ({})".format(d, lab) for lab, d in dice_extra),
                                      re.sub(r"\s*([+-])\s*", r" \1 ", formula))
        spec = D.DamageSpec("Dégâts — " + st.get("affichage", st["nom"]) + grip +
                            (" (main secondaire)" if offhand else ""), formula, st.get("type_degats", ""),
                            " ; ".join(n for n in notes if n))
        spec.flat_labels = [(label, v) for label, v in st.get("bonus_degats", []) if v]
        spec.calcul = calc                                # affiché par la fenêtre de dés (v46)
        spec.options = list(conditional)
        spec.parts = parts                                # v52 : total par type de dégâts après le jet
        return spec

    def thrown_damage_terms(self, slot: dict) -> list[tuple[str, int]]:
        """v54 : ajustements des dégâts d'une arme de corps à corps LANCÉE : style Arme de lancer (+2) ; en 2014,
        la rage ne s'applique qu'aux attaques au corps à corps (2024 : toute attaque utilisant la Force)."""
        st = self.weapon_stats(slot) or {}
        out = []
        if self.style_active("Arme de lancer") and not self.is_improvised(slot):   # arme dotée de « lancer » seulement
            out.append(("Style de combat : Arme de lancer", 2))
        rage = next((v for label, v in st.get("bonus_degats", []) if label == "Rage"), 0)
        if rage and self.sheet_edition != 2024:
            out.append(("Rage (attaque à distance : sans effet en 2014)", -rage))
        return out

    def apply_thrown(self, spec, slot: dict) -> None:
        """v54 : applique `thrown_damage_terms` à la fiche de dégâts d'une arme lancée."""
        terms = self.thrown_damage_terms(slot)
        delta = sum(v for _, v in terms)
        if spec is None or not terms:
            return
        if delta and spec.parts and spec.formula.startswith(spec.parts[0][0]):
            first = spec.parts[0][0]
            new = R.add_flat(first, delta)
            spec.formula = new + spec.formula[len(first):]
            spec.parts = [(new, spec.parts[0][1])] + list(spec.parts[1:])
        elif delta:
            spec.formula = R.add_flat(spec.formula, delta)
        spec.flat_labels = list(spec.flat_labels) + list(terms)
        spec.note = " ; ".join(x for x in [spec.note] + ["{} : {:+d}".format(l, v) for l, v in terms] if x)
        if spec.calcul:
            head, _, _tail = spec.calcul.partition(" = ")
            spec.calcul = "{}{} = {}".format(head, "".join(" {} {} ({})".format("+" if v >= 0 else "−", abs(v), l)
                                                            for l, v in terms), spec.formula)

    # ------------------------------------------------------------------ Maître de guerre : manœuvres
    def battle_master_level(self) -> int:
        e = self.ch.find_class("Guerrier")
        return e["niveau"] if e and e["niveau"] >= 3 and sub_norm_of(e) == "maitre de guerre" else 0

    def martial_adepts(self) -> list[str]:
        """v58 — dons Adepte martial : chacun donne 2 manœuvres et 1 dé de supériorité (d6 sans Maître de guerre)."""
        return self.feat_flag("manoeuvres")

    def maneuver_option_set(self) -> Optional[dict]:
        lvl, feats = self.battle_master_level(), self.martial_adepts()
        if not lvl and not feats:
            return None
        return {"key": "manoeuvres", "label": "Manœuvres ({})".format(" + ".join(["Maître de guerre"] * bool(lvl) +
                                                                                    feats)),
                "total": maneuvers_known(lvl) + 2 * len(feats),
                "options": dict(self.db.maneuvers), "chosen": list((self.ch.options_classe or {}).get("manoeuvres", []))}

    def maneuver_actions(self) -> list[dict]:
        lvl = self.battle_master_level()
        if not lvl and not self.martial_adepts():
            return []
        dc = self.maneuver_dc()
        out = []
        for name in (self.ch.options_classe or {}).get("manoeuvres", []):
            if name not in self.db.maneuvers:
                continue
            flow, kind = MANEUVER_FLOWS.get(name, ("de", "Spécial"))
            desc = self.db.maneuvers[name]
            weapon = flow in ("attaque", "precise", "riposte", "balayage", "attaque_lancer")
            die = self.class_action_formula({"degats": "{SUPERIORITE}"})
            formula = "{SUPERIORITE}"
            if flow == "parade":                          # réduction = dé + mod. de Dextérité
                formula = R.add_flat(die, self.mod("Dextérité"))
            elif flow == "ralliement":                    # PV temporaires de l'allié = dé + mod. de Charisme
                formula = R.add_flat(die, self.mod("Charisme"))
            out.append({"id": "manoeuvre:" + _slug(name), "nom": name, "icone": "🎯", "classe": "Guerrier" if lvl else "Don",
                        "sous_classe": "Maître de guerre" if lvl else "", "niveau": 3 if lvl else 1, "type": kind,
                        "cout": {"ressource": "superiorite", "n": 1}, "jet": "degats", "degats": formula,
                        "type_degats": "", "manoeuvre": name, "flux": flow,
                        "attaque_arme": weapon and kind in ("Action", "Réaction", "Action bonus"),
                        "description": "{} (DD {} : 8 + maîtrise + mod. de Force ou de Dextérité). Dépense 1 dé de "
                                       "supériorité.".format(desc, dc)})
        return out

    # ------------------------------------------------------------------ Roublard
    def sneak_attack_dice(self) -> str:
        rogue = self.class_level("Roublard")
        weak = 3 if getattr(self, "weakness_seen", False) and rogue >= 17 and "enqueteur" in self._sub_of("Roublard") else 0
        return "{}d6".format(max(1, math.ceil(rogue / 2)) + weak) if rogue else ""   # + Sens de la faiblesse (Enquêteur 17)

    def sneak_weapon(self) -> Optional[dict]:
        """Arme utilisable pour l'Attaque sournoise : finesse (main principale ou secondaire) ou arme à distance."""
        for slot in (self.main_hand_slot(), self.ranged_slot(), self.off_hand_slot()):
            if slot is None:
                continue
            w = self.db.weapons.get(slot["nom"], {})
            if "finesse" in self._props(slot) or w.get("type") == "distance":
                return slot
        return None

    def cunning_actions_tiles(self, base: dict) -> list[dict]:
        return [dict(base, id="ruse_" + cid, nom="Action astucieuse : " + nom, icone=icone, effet=effect,
                     choix="", description="Action bonus : {} (Action astucieuse du roublard).".format(nom))
                for cid, nom, icone, effect in CUNNING]

    # ------------------------------------------------------------------ arme d'une action « attaque d'arme »
    def action_weapon_slot(self, a: dict) -> Optional[dict]:
        if a.get("id") == "sournoise":
            return self.sneak_weapon()
        if a.get("flux") == "attaque_lancer":
            slot = self.main_hand_slot()
            return slot if slot and "lancer" in self._props(slot) else None
        return self.main_hand_slot() or self.ranged_slot() or self.unarmed_slot()

    def per_turn_used(self, aid: str) -> bool:
        if not self.in_combat():                         # v54 : hors combat, pas de tour — « une fois par tour » libre
            return False
        return aid in (self.ch.tour_utilises or [])

    def mark_per_turn(self, aid: str) -> None:
        self.ch.tour_utilises = list(dict.fromkeys(list(self.ch.tour_utilises or []) + [aid]))

    def weapon_action_specs(self, a: dict, die: str) -> tuple[Optional["D.RollSpec"], Optional["D.DamageSpec"]]:
        """Jet d'attaque et dégâts d'une action qui se résout par une attaque d'arme (manœuvre, Attaque sournoise)."""
        if a.get("naturelle"):                                      # arme naturelle (Forme de la bête…)
            dice, dtype = a["naturelle"]
            st_mod = self.mod("Force")
            fx = self.attack_mods(False)
            detail = [(R.mod_label("Force"), "{:+d}".format(st_mod)), ("Maîtrise", "{:+d}".format(self.prof))]
            attack = D.spec_from_detail(a["nom"], "attaque", detail + fx["detail"], list(fx["avantage"]) + self.natural_reckless(),
                                        fx["desavantage"], fx["echec"])
            flat = st_mod + (self.rage_damage_bonus() if "rage" in self.active_effect_keys() else 0)
            formula = R.add_flat(dice, flat) + ("+" + die if die else "")
            return attack, D.DamageSpec("Dégâts — " + a["nom"], formula, dtype)
        slot = self.action_weapon_slot(a)
        if slot is None:
            return None, None
        attack = self.weapon_attack_spec(slot)
        label = ("Attaque sournoise" if a.get("id") == "sournoise" else
                 "Dé de supériorité ({})".format(a["manoeuvre"]) if a.get("manoeuvre") else a["nom"])
        if a.get("type_degats") and not D.damage_type_in(label):   # v81 : Châtiment de sang (nécrotique)
            label += " ({})".format(a["type_degats"])
        if a.get("flux") == "pommeau":                              # v52 : talon d'une arme d'hast, 1d4 contondant
            st = self.weapon_stats(slot) or {}
            mod = self.mod(st.get("carac", "Force"))
            return attack, D.DamageSpec("Dégâts — talon de l'arme", R.add_flat("1d4", mod), "contondant")
        if a.get("flux") == "precise" and attack is not None:      # Attaque précise : le dé s'ajoute au d20
            attack.terms.append(D.Term(label, 0, "+" + die))
            dmg = self.weapon_damage_spec(slot)
        elif a.get("flux") == "balayage":                           # Balayage : le dé touche une seconde créature
            dmg = self.weapon_damage_spec(slot)
            if dmg is not None:
                dmg.note = (dmg.note + " ; " if dmg.note else "") + "Seconde créature à 1,50 m : {} dégâts".format(die)
        elif die and D.has_dice(die):
            dmg = self.weapon_damage_spec(slot, extra=die, extra_label=label)
        elif die:                                                   # bonus fixe (Marque inébranlable…)
            dmg = self.weapon_damage_spec(slot)
            if dmg is not None:
                dmg.formula = R.add_flat(dmg.formula, int(die)) if str(die).lstrip("-").isdigit() else dmg.formula
                dmg.note = (dmg.note + " ; " if dmg.note else "") + "{} : +{}".format(label, die)
        else:
            dmg = self.weapon_damage_spec(slot)
        if attack is not None:
            attack.title = "{} — {}".format(a["nom"], attack.title)
            if a.get("id") == "cap:marque_inebranlable":  # v81 : attaque avec l'avantage
                attack.avantage = list(attack.avantage) + ["Marque inébranlable"]
        return attack, dmg

    # ------------------------------------------------------------------ sorts : résolution
    def potent_cantrip(self) -> bool:
        """Évocation (magicien 6, ou 3 en 2024) : un sort mineur évité inflige quand même la moitié de ses dégâts."""
        return self._sub_level("Magicien", "evocation") >= (3 if self.sheet_edition == 2024 else 6)

    def spell_resolution(self, name: str, slot_level: int = 0, class_name: str = "") -> Optional[dict]:
        """
        Comment résoudre un sort lancé au niveau `slot_level` :
        {mode: attaque | sauvegarde | automatique | soins | aucun, dd, carac, attaque (RollSpec), degats (DamageSpec),
         rayons, reussite, echec, niveau}.
        """
        spell = self.db.find_spell(name)
        if not spell:
            return None
        lvl = int(spell["niveau"])
        caster = self.caster(class_name) if class_name else None
        caster = caster or next((c for c in self.casters() if c["liste"] in spell.get("classes", [])), None) or \
            (self.casters()[0] if self.casters() else None)
        racial = next((r for r in self.racial_spells() if r["nom"] == spell["nom"]), None) or \
            self.feat_spell(spell["nom"])                # v52 : sort accordé par un don
        dc = caster["dc"] if caster else (racial["dc"] if racial else 8 + self.prof)   # sans magie : sort du MJ
        if getattr(self, "item_spell_override", None):   # v53 : sort lancé par un objet à DD fixe (tatouage)
            dc = self.item_spell_override["dd"]
        test = spell.get("test", "")
        rays, parts, dtype = 0, [], spell.get("type_degats", "")
        tirs = first = 0
        more = []
        if lvl == 0:
            st = self.cantrip_stats(spell["nom"]) or {}
            formula, heal, level = st.get("degats", ""), "", 0
            rays = st.get("rayons", 0)
            per_ray = st.get("degats_rayon", "")
        else:
            vals = self.spell_values(spell["nom"], slot_level, class_name) or {}
            formula, heal, level = vals.get("degats", ""), vals.get("soins", ""), vals.get("niveau", lvl)
            more = vals.get("des_bonus") or []
            per_ray, parts, dtype = "", vals.get("parts") or [], vals.get("type_degats", dtype)
            shots = re.match(r"^(\d+) × (\(.+?\)|\d+d\d+)(?: ([+-]\d+))?$", formula or "")   # v69 : chaque tir à part
            key = norm(spell["nom"]).replace(" (2024)", "")
            if shots and key in self.ONE_BY_ONE:
                tirs, formula = int(shots.group(1)), R.add_flat(shots.group(2).strip("()"), int(shots.group(3) or 0))
            elif shots and test == "A":                  # Rayon ardent : un jet d'attaque et une cible par rayon
                rays, per_ray, first = int(shots.group(1)), shots.group(2).strip("()"), int(shots.group(3) or 0)
        title = "{}{}".format(spell["nom"], " (niveau {})".format(level) if level and level > lvl else "")
        dmg = D.DamageSpec("Dégâts — " + title, formula, dtype, parts=list(parts)) if formula and D.has_dice(formula) else None
        heal_spec = D.DamageSpec("Soins — " + title, heal, "", "", "soins") if heal and D.has_dice(heal) else None
        desc = norm(spell.get("description", ""))
        out = {"nom": spell["nom"], "niveau": level, "dd": dc, "carac": "", "attaque": None, "degats": dmg,
               "soins": heal_spec, "rayons": rays, "rayon_degats": D.DamageSpec("Dégâts — " + spell["nom"] +
                                                                                  " (un rayon)", per_ray, dtype)
               if per_ray else None, "reussite": "", "echec": "", "mode": "aucun"}
        if (first or more) and per_ray:                  # bonus d'un seul jet (Affinité élémentaire, Arme à feu arcanique) : le 1er rayon
            ray = R.add_flat(per_ray, first)
            for _lab, die in more:
                ray = R.add_dice(ray, die)
            out["rayon_premier"] = D.DamageSpec("Dégâts — " + spell["nom"] + " (un rayon)", ray, dtype)
        if tirs:
            out["tirs"] = tirs
            if dmg is not None:
                dmg.note = "Un seul tir ; le sort en donne {}.".format(tirs)
        if test in ("A", "AC"):
            out["mode"] = "attaque"
            out["attaque"] = self.spell_attack_spec(spell["nom"], class_name, slot_level)
            out["attaque"].spell_name = spell["nom"]     # v54 : distance de la cible (attaque de sort à distance)
            blast = self.SAVE_AFTER_ATTACK.get(norm(spell["nom"]).replace(" (2024)", ""))
            if blast is not None:                         # v54 : Couteau de glace — explosion, touché ou non
                dice, faces, btype, ab, rule = blast
                up = max(0, int(level or lvl) - lvl)
                spec = D.DamageSpec("Explosion — " + title, "{}d{}".format(dice + up, faces), btype,
                                    "L'éclat explose, que l'attaque ait touché ou non : la cible et chaque créature "
                                    "à 1,50 m ou moins d'elle font un jet de sauvegarde.")
                spec.save = {"dd": dc, "carac": ab, "succes": rule}
                out["explosion"] = spec
        elif test in ("For", "Dex", "Con", "Int", "Sag", "Cha"):
            out["mode"] = "sauvegarde"
            out["carac"] = R.ABBR_TO_FULL.get(norm(test)[:3], test)
            rule = spell.get("js_succes", "moitie" if lvl else "aucun")
            if not lvl and rule == "aucun" and self.potent_cantrip():   # v71 : Sort mineur puissant (Évocation)
                rule = "moitie"
            out["succes"] = rule                                   # moitie | aucun | toujours | texte
            noun = {"acide": "d'acide"}.get(dtype, "de " + dtype if dtype in ("feu", "froid", "foudre", "force",
                                                                               "tonnerre", "poison") else dtype)
            out["echec"] = "{} dégâts {}".format(formula, noun).strip() if formula else "Subit l'effet du sort."
            if not formula:
                out["reussite"] = "Aucun effet (ou effet réduit, voir la description)."
            elif rule == "moitie":
                out["reussite"] = "Moitié des dégâts (arrondie à l'inférieur)."
            elif rule == "aucun":
                out["reussite"] = "Aucun dégât."
            elif rule == "toujours":
                out["reussite"] = "Dégâts complets (le jet de sauvegarde n'évite que l'effet)."
            else:
                out["reussite"] = rule[:1].upper() + rule[1:] + "."
            out["ligne_js"] = "Jet de sauvegarde de {} : DD {}".format(out["carac"], dc) if dc else \
                "Jet de sauvegarde de {}".format(out["carac"])
            if dmg is not None:                                    # v54 : DD et demi-dégâts dans la fenêtre des dés
                dmg.save = {"dd": dc, "carac": out["carac"], "succes": rule}
        elif heal_spec is not None:
            out["mode"] = "soins"
        elif dmg is not None and norm(spell["nom"]).replace(" (2024)", "") in self.DAMAGE_LATER:
            out["degats"], out["degats_plus_tard"] = None, dmg
        elif dmg is not None:
            out["mode"] = "automatique"
        pool = self.hp_pool_spec(spell, slot_level)
        if pool is not None:                              # v52 : Sommeil, Couleurs dansantes (2014)
            out.update(mode="reserve", reserve=pool)
        out["jets"] = self.cast_extra_rolls(spell, level or lvl, dc)
        return out

    # v69 : projectiles gardés en réserve et lancés un à un (ou deux) aux tours suivants
    ONE_BY_ONE = {"minuscules meteores de melf", "couronne d'etoiles"}

    # v57 (vérification des règles) : sorts dont les dés ne frappent personne au lancement — bonus aux attaques, créature
    # invoquée qui mord, zone où l'on se déplace, accident… Les dés restent dans le détail du sort et ses effets actifs.
    DAMAGE_LATER = {
        "malefice", "marque du chasseur", "faveur divine", "arme elementaire", "fleches enflammees", "aura du croise",
        "arme sacree", "fontaine de lune", "voile spirituel", "gourdin magique", "foulee d'ashardalon",
        "croissance d'epines", "interdiction", "bouclier de feu", "chien de garde de mordenkainen", "insecte geant",
        "fusion dans la pierre", "porte dimensionnelle", "teleportation", "souhait"}

    # v55 (site web) : dés lancés au lancement qui ne sont ni l'attaque ni les dégâts principaux (durée, table,
    # PV, éclaboussure) — {nom de base normalisé : [(éditions, titre, formule, note, genre, type, dés par niveau sup.)]}
    BOTH = (2014, 2024)
    CAST_ROLLS = {
        "arret du temps": [(BOTH, "tours consécutifs", "1d4+1", "Vous jouez ce nombre de tours d'affilée. Le sort prend "
                            "fin si l'une de vos actions affecte une autre créature ou un objet porté par une autre.",
                            "de", "", 0)],
        "controle du climat": [(BOTH, "délai du changement (× 10 minutes)", "1d4", "Multipliez par 10 : minutes "
                                "avant que les nouvelles conditions s'installent.", "de", "", 0)],
        "reincarnation": [((2024,), "nouvelle espèce (table 1d10)", "1d10", "Consultez la table du sort pour la "
                           "nouvelle espèce.", "de", "", 0),
                          ((2014,), "nouvelle race (table d100)", "1d100", "Consultez la table du sort (Manuel des "
                           "joueurs 2014) pour la nouvelle race, ou le MJ choisit.", "de", "", 0)],
        "festin des heros": [(BOTH, "PV maximum en plus", "2d10", "Chaque convive : PV maximum augmentés de ce nombre "
                              "et autant de PV gagnés, pendant 24 heures.", "de", "", 0)],
        "fleche de foudre": [(BOTH, "éclaboussure (créatures à 3 m de la cible)", "2d8", "Touché ou non : chaque "
                              "créature à 3 m ou moins de la cible fait un jet de sauvegarde de Dextérité — moitié "
                              "des dégâts en cas de réussite.", "degats", "foudre", 1)],
    }

    def cast_extra_rolls(self, spell: dict, level: int, dc=None) -> list:
        """Jets annexes du sort lancé (CAST_ROLLS), avec les dés en plus des niveaux d'emplacement supérieurs."""
        rows = self.CAST_ROLLS.get(norm(spell["nom"]).replace(" (2024)", ""), [])
        ed = int(spell.get("edition") or 2014)
        out = []
        for eds, title, formula, note, kind, dtype, per in rows:
            if ed not in eds:
                continue
            up = max(0, int(level or 0) - int(spell["niveau"])) * per
            if up:
                n, rest = formula.split("d", 1)
                formula = "{}d{}".format(int(n) + up, rest)
            spec = D.DamageSpec("{} — {}".format(spell["nom"], title), formula, dtype, note, kind)
            if kind == "degats" and "sauvegarde" in norm(note):
                spec.save = {"dd": dc, "carac": "Dextérité", "succes": "moitie"}
            out.append(spec)
        return out

    # v54 : sorts à attaque suivie d'un JS : (dés, faces, type, caractéristique du JS, réussite) — +1 dé par niveau sup.
    SAVE_AFTER_ATTACK = {"couteau de glace": (2, 6, "froid", "Dextérité", "aucun")}

    # v52 : sorts 2014 qui affectent une réserve de PV (créatures par PV actuels croissants) : (dés, dés par niveau sup.)
    HP_POOL_SPELLS = {"sommeil": ("5d8", 2), "couleurs dansantes": ("6d10", 2)}

    def hp_pool_spec(self, spell: dict, slot_level: int = 0) -> Optional["D.DamageSpec"]:
        """Réserve de PV d'un sort 2014 (Sommeil : 5d8 + 2d8 par niveau d'emplacement au-delà du 1er)."""
        base = self.HP_POOL_SPELLS.get(norm(spell["nom"]))
        if base is None or " pv" not in " " + norm(spell.get("description", "")):   # Sommeil 2024 : un JS, pas de réserve
            return None
        dice, per = base
        n, faces = dice.split("d")
        lvl = int(spell["niveau"])
        up = max(0, int(slot_level or lvl) - lvl)
        formula = "{}d{}".format(int(n) + per * up, faces)
        title = "{} — PV de créatures affectés{}".format(spell["nom"], " (niveau {})".format(slot_level) if up else "")
        return D.DamageSpec(title, formula, "", self.HP_POOL_IGNORED.get(norm(spell["nom"]), ""), "reserve")

    # v54 : créatures ignorées par la réserve (Manuel des joueurs 2014) — l'ordre croissant est expliqué par la fenêtre
    HP_POOL_IGNORED = {"sommeil": "Non affectés : morts-vivants et créatures immunisées contre le charme.",
                       "couleurs dansantes": "Non affectées : créatures inconscientes et créatures qui ne voient pas."}


class OnHitMixin(HitRidersMixin):
    """v52 — « Quand vous touchez » : bonus de dégâts à cocher avant de lancer les dégâts (rien n'est coché d'office :
    l'Attaque sournoise dépend de l'avantage ou d'un allié, le Châtiment se décide après avoir touché)."""

    _HIT_WORDS = ("quand vous touchez", "lorsque vous touchez", "si l'attaque touche", "quand l'attaque touche",
                  # v55 : « blessez » / « infligez des dégâts » (Fureur des petits…) se décident aussi au toucher
                  "quand vous blessez", "lorsque vous blessez", "quand vous infligez des degats",
                  "lorsque vous infligez des degats", "qui touche :", "a mains nues qui touche", "apres avoir touche",
                  "juste avant de toucher", "quand vous ou le defenseur touchez")
    # v55 : capacités activées AVANT l'attaque (marque, transformation…) : leur tuile, pas une case au toucher
    _ACTIVATION_WORDS = ("designez", "pendant 1 minute", "jusqu'a la fin du tour", "votre prochaine attaque")

    hit_target = ""                                      # v80 : la créature touchée (jeton de la carte), « » si inconnue

    hit_type = ""                                        # v81 : son type (« Géant »), « » si inconnu

    def foe_slayer(self) -> Optional[dict]:
        """v81 — Tueur d'ennemis (rôdeur 20, 2014) : {bonus, contre, sur} encore disponible ce tour contre la cible visée,
        ou None. `sur` : la cible est à coup sûr un ennemi juré."""
        if self.class_level("Rôdeur") < 20 or self.sheet_edition == 2024 or self.mod("Sagesse") < 1 or \
                self.per_turn_used("tueur_ennemis"):
            return None
        bonus = self.mod("Sagesse")
        if self.has_tasha("ennemi favori"):              # Tasha : la créature marquée
            return {"bonus": bonus, "contre": "contre la créature marquée", "sur": False} \
                if self.ch.concentration == "Ennemi favori" else None
        words = lambda x: {w.rstrip("sx") for w in re.findall(r"[a-z]+", norm(str(x).split("(")[0]))}   # noqa: E731
        foes, kind = [str(x) for x in (self.ch.options_classe or {}).get("ennemis_jures") or [] if x], words(self.hit_type)
        if kind:
            foes = [f for f in foes if words(f) <= kind]
        if not foes:
            return None
        return {"bonus": bonus, "sur": bool(kind) and any("(" not in f for f in foes),   # humanoïdes : deux espèces au choix
                "contre": "contre un ennemi juré ({})".format(", ".join(f.split(" (")[0].lower() for f in foes))}

    def on_hit_options(self, slot: Optional[dict] = None, riders: Optional[list] = None,
                       crit: bool = False, psy: bool = False) -> list[dict]:
        """[{key, label, dice, cout, action, niveau}] proposés après un coup réussi (crit : effets d'un 20 naturel
        de l'arme magique, cochés d'office — v53 ; psy : lame psychique du roublard, sans emplacement d'arme — v70)."""
        out = [{"key": "rider:{}".format(i), "label": label, "dice": dice, "cout": "", "action": "", "niveau": 0}
               for i, (label, dice) in enumerate(riders or [])]
        slayer = self.foe_slayer() if slot is not None else None
        if slayer:
            out.append({"key": "tueur_ennemis", "label": "Tueur d'ennemis — " + slayer["contre"], "dice": str(slayer["bonus"]),
                        "cout": "une fois par tour", "action": "", "niveau": 0, "tour": "tueur_ennemis", "coche": slayer["sur"]})
        if crit and slot is not None:
            out += self.item_crit_options(slot)
        monk = self.class_level("Moine")
        ki = next((t for t in self.resource_trackers() if t["key"] == "ki"), None)
        if monk >= 5 and self.sheet_edition == 2014 and slot is not None and ki and (ki.get("total") or 0) - self.resource_used("ki") > 0:
            dd = 8 + self.prof + self.mod("Sagesse")     # v53 : Frappe étourdissante (attaque d'arme de corps à corps)
            w = self.db.weapons.get(slot.get("nom", "")) or self.model_weapon(slot.get("nom", "")) or {}
            if slot.get("nom") == "Mains nues" or w.get("type") == "cac":
                out.append({"key": "frappe_etourdissante", "label": "Frappe étourdissante — 1 ki : JS de Constitution "
                            "DD {} ou étourdie jusqu'à la fin de votre prochain tour".format(dd), "dice": "",
                            "cout": "1 point de ki", "action": "", "niveau": 0, "ressource": "ki",
                            "save": self.on_hit_save("frappe_etourdissante", "Moine")})
        out += self._save_on_hit(slot, monk, ki)         # v54 : effets au toucher qui imposent un JS
        plural, single, glvl = self.genie_kind() if hasattr(self, "genie_kind") else ("", "", 0)
        if glvl and single and not self.per_turn_used("courroux_genie"):   # v53 : Courroux du génie
            out.append({"key": "courroux_genie", "label": "Courroux du génie — dégâts de {} (une fois par tour)".format(
                plural), "dice": str(self.prof), "cout": "1 fois par tour", "action": "", "niveau": 0,
                "tour": "courroux_genie", "coche": True})
        if slot is not None and slot.get("nom") == "Mains nues" and getattr(self, "astral_level", lambda: 0)() >= 11 \
                and {"bras_astraux", "visage_astral"} <= set(self.ch.effets_actifs) \
                and not self.per_turn_used("bras_renforces"):   # v53 : Corps de l'astre intérieur
            die = self.martial_arts_die(self.class_level("Moine"))
            out.append({"key": "bras_renforces", "label": "Bras renforcés — dégâts de force (une fois par tour)",
                        "dice": "1d{}".format(die), "cout": "1 fois par tour", "action": "", "niveau": 0,
                        "tour": "bras_renforces", "coche": True})
        w = (self.db.weapons.get(slot.get("nom", "")) or self.model_weapon(slot.get("nom", "")) or {}) if slot else {}
        props = self._props(slot) if slot else []
        acts = {a["id"]: a for a in self.class_actions()}
        sneak = acts.get("sournoise")
        if sneak and not self.per_turn_used("sournoise") and (psy or slot and ("finesse" in props or w.get("type") == "distance")):
            out.append({"key": "sournoise", "label": "Attaque sournoise (une fois par tour : avantage, ou allié à "
                        "1,50 m de la cible)", "dice": self.sneak_attack_dice(), "cout": "1 fois par tour",
                        "action": "sournoise_hit", "niveau": 0})
        smite_24_used = self.sheet_edition == 2024 and (self.ch.tour_bonus or self.per_turn_used("chatiment") or
                                                         self.per_turn_used("chatiment_gratuit"))
        if slot and w.get("type") == "cac" and not smite_24_used:     # 2024 : sort en action bonus, 1 par tour
            for aid in ("chatiment_gratuit", "chatiment"):
                a = acts.get(aid)
                if not a or not a.get("disponible"):
                    continue
                levels = [1] if aid == "chatiment_gratuit" else self.smite_levels()
                for lvl in levels:
                    out.append({"key": "{}:{}".format(aid, lvl), "label": "{} (niveau {})".format(a["nom"], lvl),
                                "dice": self.class_action_formula(a, lvl), "cout": "gratuit" if aid ==
                                "chatiment_gratuit" else "emplacement de niveau {}".format(lvl),
                                "action": aid, "niveau": lvl, "groupe": "chatiment"})
        if any(o["key"] == "sournoise" for o in out):    # v71 : Frappe malicieuse (2024), payée en dés de sournoise
            out += self.cunning_riders(acts)
        out += self.channel_riders(slot, acts)           # v71 : Toucher de la mort, Lame de sacrifice
        out += self.table_riders(slot, acts, psy)        # v70 : fioritures, tirs arcaniques, Lame de sang…
        out += self._extra_on_hit(slot, acts)            # v53 : manœuvres, psi, Tueur de colosses, Frappe divine…
        # v60 : un même bonus n'est proposé qu'une fois (dégâts de l'arme et case dédiée), ni après avoir servi ce tour
        base = [norm(o["label"].split(" (")[0].split(" — ")[0]) for o in out]
        spent = {n for n, k in (("frappe divine", "frappe_divine"), ("fureur divine", "fureur_divine"))
                 if self.per_turn_used(k)}
        out = [o for i, o in enumerate(out) if not o["key"].startswith("rider:")
               or (base[i] not in base[i + 1:] and base[i] not in spent)]
        out += self.bite_on_hit(slot)                    # v63 : Morsure vampirique (se renforcer)
        out += self.tattoo_on_hit(slot)                  # v53 : Tatouage de fureur sanglante
        out += self.item_on_hit(slot, crit)                    # v77 : objets magiques (core/item_effects.py)
        out += self.boon_on_hit(slot)                          # v78 : Voile spirituel, Frappe du zéphyr…
        for a in acts.values():
            if not a.get("disponible") or a.get("des_sournoise") or a.get("conduit") or a["id"] in RIDERS or a["id"] in SHOTS or a["id"] == "cap:tir_cible" \
                    or not self.on_hit_rider(a):
                continue
            if a.get("origine") == "race" and a.get("type") == "Action bonus" and self.ch.tour_bonus:
                continue                                 # v72 : Cornes martelantes après une Ruée cornue
            desc = norm(a.get("description", ""))
            formula = str(a.get("formule") or "").strip()
            dice = D.has_dice(formula) or (formula.isdigit() and int(formula) > 0)
            if "mains nues" in desc and (slot or {}).get("nom") != "Mains nues":
                continue
            if "corps a corps" in desc and slot and w.get("type") == "distance":
                continue
            if True:
                once = "une fois par tour" in desc                       # v55 : Fureur des petits…
                turn = "touche:" + a["id"]
                if a["id"] == "cap:frappes_terribles":   # v80 : une fois par tour ET par créature (cible connue sur la carte)
                    once = bool(self.hit_target)
                    turn += ":" + self.hit_target
                if once and self.per_turn_used(turn):
                    continue
                out.append({"key": a["id"], "label": a["nom"] + ("" if dice else " — " + self._short_text(a.get("description", ""))),
                            "dice": formula if dice else "", "type": D.dealt_type(a.get("description", "")) if dice else "",
                            "cout": self.class_action_state(a).get("cout_txt", ""), "action": a["id"], "niveau": 0,
                            **({"tour": turn} if once else {}), **({} if dice else {"sans_des": True}),
                            **({"action_bonus": True} if a.get("origine") == "race" and a.get("type") == "Action bonus" else {})})
        return out

    def _save_on_hit(self, slot: Optional[dict], monk: int, ki: Optional[dict]) -> list[dict]:
        """v54 — effets au toucher à JS : Frappe étourdissante 2024, Technique de la paume, Coup meurtrier /
        Frappe mortelle (Assassin)."""
        out = []
        if slot is None:
            return out
        w = self.db.weapons.get(slot.get("nom", ""), {}) or {}
        unarmed = slot.get("nom") == "Mains nues"
        ki_left = bool(ki) and (ki.get("total") or 0) - self.resource_used("ki") > 0
        if monk >= 5 and self.sheet_edition == 2024 and ki_left and (unarmed or w.get("type") == "cac") \
                and not self.per_turn_used("frappe_etourdissante"):
            sv = self.on_hit_save("frappe_etourdissante", "Moine")
            out.append({"key": "frappe_etourdissante", "label": "Frappe étourdissante — 1 point de concentration, "
                        "une fois par tour : JS de Constitution DD {}".format(sv["dd"]), "dice": "",
                        "cout": "1 point de concentration", "action": "", "niveau": 0, "ressource": "ki",
                        "tour": "frappe_etourdissante", "save": sv})
        entry = self.ch.find_class("Moine")
        if monk >= 3 and unarmed and entry and "paume" in norm(entry.get("sous_classe", "")):
            label = "Technique de la paume (frappe du Déluge de coups)"
            for key, what in (("paume_renverser", "à terre"), ("paume_repousser", "repoussée de 4,50 m")):
                sv = self.on_hit_save(key, "Moine")
                out.append({"key": key, "label": "{} — JS de {} DD {}, sinon {}".format(label, sv["carac"], sv["dd"],
                                                                                        what),
                            "dice": "", "cout": "", "action": "", "niveau": 0, "groupe": "paume", "save": sv})
            out.append({"key": "paume_reactions", "label": label + (" — Déconcerter : pas d'attaque d'opportunité "
                        "jusqu'au début de son prochain tour" if self.sheet_edition == 2024 else
                        " — pas de réaction jusqu'à la fin de votre prochain tour"), "dice": "", "cout": "",
                        "action": "", "niveau": 0, "groupe": "paume"})
        rogue = self.ch.find_class("Roublard")
        props = self._props(slot)
        if rogue and rogue["niveau"] >= 17 and "assassin" in norm(rogue.get("sous_classe", "")) and \
                ("finesse" in props or w.get("type") == "distance"):
            sv = self.on_hit_save("coup_meurtrier", "Roublard")
            name = "Frappe mortelle (premier round, Attaque sournoise)" if self.sheet_edition == 2024 else \
                "Coup meurtrier (créature surprise)"
            out.append({"key": "coup_meurtrier", "label": "{} — JS de Constitution DD {}, sinon dégâts doublés".format(
                name, sv["dd"]), "dice": "", "cout": "", "action": "", "niveau": 0, "save": sv})
        return out

    def _extra_on_hit(self, slot: Optional[dict], acts: dict) -> list[dict]:
        """v53 — bonus de dégâts au toucher absents jusque-là : manœuvres qui ajoutent le dé aux dégâts (une par
        coup, un dé de supériorité), Frappe psionique (un dé psi, une fois par tour), Tueur de colosses, Frappe
        divine (2014) / Frappes bénies (2024), Fureur divine (Zélote en rage), Marque du chasseur et Maléfice."""
        out = []
        if not slot:
            return out
        if slot.get("nom") == "Lance-foudre" and not self.per_turn_used("lance_foudre"):   # v53 : Infiltré
            out.append({"key": "lance_foudre", "label": "Lance-foudre — dégâts de foudre (une fois par tour)",
                        "dice": "1d6", "cout": "1 fois par tour", "action": "", "niveau": 0, "tour": "lance_foudre"})
        giant = self.giant_might_dice()
        if giant:                                        # v58 : Chevalier runique
            out.append({"key": "puissance_geants", "label": "Puissance des géants (une fois par tour)", "dice": giant,
                        "cout": "1 fois par tour", "action": "", "niveau": 0, "tour": "puissance_geants",
                        "coche": True})
        sup = next((t for t in self.resource_trackers() if t["key"] == "superiorite"), None)
        sup_left = sup is not None and (sup.get("total") or 0) - self.resource_used("superiorite") > 0
        for a in acts.values():                          # une action « manoeuvre:<nom> » par manœuvre choisie
            if not a["id"].startswith("manoeuvre:") or not sup_left or not a.get("formule") or a["nom"] in MANEUVERS_NOT:
                continue
            desc = norm(self.db.maneuvers.get(a["nom"], a.get("description", "")))
            if "aux degats" in desc and "subit" not in desc.split("aux degats")[0][-40:]:
                out.append({"key": "man:" + a["nom"], "label": "Manœuvre : " + a["nom"], "dice": a["formule"],
                            "cout": "1 dé de supériorité", "action": a["id"], "niveau": 0, "groupe": "manoeuvre",
                            **MANEUVERS_FX.get(a["nom"], {})})
        out += self.maneuver_riders(acts)                # v70 : balayage, feinte préparée…
        tech = acts.get("manoeuvre_style")
        if tech and tech.get("disponible") and "aux degats" in norm(self.db.maneuvers.get(self.ch.technique_manoeuvre, "")):
            out.append({"key": "man_style", "label": "Manœuvre : " + self.ch.technique_manoeuvre, "dice": "1d6",
                        "cout": "dé de Technique supérieure", "action": "manoeuvre_style", "niveau": 0,
                        "groupe": "manoeuvre"})
        psi = acts.get("psi_frappe")
        if psi and psi.get("disponible") and psi.get("formule") and not self.per_turn_used("psi_frappe"):
            out.append({"key": "psi_frappe", "label": "Frappe psionique", "dice": psi["formule"], "type": "force",
                        "cout": "1 dé psi, une fois par tour", "action": "psi_frappe", "niveau": 0, "tour": "psi_frappe"})
        col = acts.get("cap:tueur_colosses")
        if col and col.get("formule") and not self.per_turn_used("tueur_colosses"):
            out.append({"key": "tueur_colosses", "label": "Tueur de colosses (cible déjà blessée)", "dice": col["formule"],
                        "cout": "une fois par tour", "action": "", "niveau": 0, "tour": "tueur_colosses"})
        clerc = self.class_level("Clerc")
        passives = {norm(p["nom"]) for p in self.class_passives()}
        blessed = "Frappe divine" in ((self.ch.options_classe or {}).get("frappes_benies") or [])
        if clerc >= 8 and ("frappe divine" in passives or blessed) and not self.per_turn_used("frappe_divine"):
            out.append({"key": "frappe_divine", "label": "Frappe divine", "type": self.divine_strike_type(), "dice": "2d8" if clerc >= 14 else "1d8",
                        "cout": "une fois par tour", "action": "", "niveau": 0, "tour": "frappe_divine"})
        if ("fureur divine" in passives or self.subclass_weapon_riders()) and "rage" in self.ch.effets_actifs and not self.per_turn_used("fureur_divine"):
            out.append({"key": "fureur_divine", "label": "Fureur divine (radiants ou nécrotiques)",
                        "dice": "1d6+{}".format(self.class_level("Barbare") // 2), "cout": "premier coup du tour en rage",
                        "action": "", "niveau": 0, "tour": "fureur_divine"})
        mult = R.cantrip_multiplier(self.total_level)
        if mult > 1 and (self.db.weapons.get(slot.get("nom", ""), {}) or {}).get("type") == "cac" \
                and slot.get("nom") != "Mains nues":     # v60 : tours de magie portés par l'attaque (Tasha)
            known = {norm(n) for n in self.known_spell_names()} | {
                norm(s["nom"]) for spells in self.ch.sorts.values() for s in spells}      # mineurs : jamais « préparés »
            for key, name, kind in (("lame_retentissante", "Lame retentissante", "tonnerre"),
                                    ("lame_flammes_vertes", "Lame aux flammes vertes", "feu")):
                if norm(name) in known:
                    out.append({"key": key, "label": "{} ({}, si l'attaque fait partie de ce sort)".format(name, kind),
                                "dice": "{}d8".format(mult - 1), "cout": "action Lancer un sort", "action": "",
                                "niveau": 0, "type": kind, "groupe": "lame"})
        conc = norm(re.sub(r"\s*\(2024\)$", "", self.ch.concentration or ""))
        if conc in ("marque du chasseur", "malefice"):
            out.append({"key": "conc:" + conc, "label": ("Marque du chasseur" if conc.startswith("marque") else
                                                         "Maléfice (nécrotiques)"), "dice": "1d6",
                        "cout": "sort de concentration actif", "action": "", "niveau": 0,
                        "type": "force" if conc.startswith("marque") and self.sheet_edition == 2024 else ""})
        return out

    def divine_strike_type(self) -> str:
        """v60 : type de la Frappe divine, selon le domaine (Tempête : tonnerre, Vie : radiants…) ; '' : l'arme."""
        text = next((p.get("description", "") for p in self.class_passives() if norm(p["nom"]) == "frappe divine"), "")
        return D.dealt_type(text) or ("radiants" if self.sheet_edition == 2024 else "")

    _RIDER_OWN = {"sournoise", "chatiment", "chatiment_gratuit", "manoeuvre", "manoeuvre_style", "psi_frappe",
                  "cap:tueur_colosses", "coup_etourdissant"}      # cases dédiées (Frappe étourdissante comprise)

    def on_hit_rider(self, a: dict) -> bool:
        """v55 — capacité décidée quand l'attaque touche (Fureur des petits, Cornes martelantes…) : proposée comme
        case dans « L'attaque touche-t-elle ? » ; sa tuile ne fait que l'expliquer (rien n'est dépensé au clic)."""
        if a["id"].startswith("manoeuvre:") or a["id"] in self._RIDER_OWN or (
                a.get("attaque_arme") and not a["id"].startswith("cap:fioriture_")):   # fioriture : au toucher, jamais avant
            return False
        if a.get("type") == "Réaction" and a.get("conduit"):
            return False
        if a["id"] in RIDERS or a["id"] in SHOTS or a["id"] == "cap:tir_cible" or a.get("des_sournoise") \
                or (CONDUITS.get(key_of(a.get("conduit") or "")) or {}).get("touche"):   # v70, v71
            return True
        if a["id"] == "rune:rune-du-feu":                 # v58 : « entravée pendant 1 minute » n'est pas une activation
            return True
        desc = norm(a.get("description", ""))
        if not any(x in desc for x in self._HIT_WORDS) or any(x in desc for x in self._ACTIVATION_WORDS) \
                or "si vous ratez" in desc:               # Frappes autoguidées : sur un échec, pas au toucher
            return False
        formula = str(a.get("formule") or "").strip()
        if D.has_dice(formula) or (formula.isdigit() and int(formula) > 0):   # dégâts (fixes : bonus de maîtrise)
            return True
        return bool(a.get("js") or "js de" in desc or "a terre" in desc or "repousse" in desc)   # effet sans dés

    # cases au toucher dont la tuile reste utilisable : Décharge arcanique sert aussi quand le défenseur d'acier touche
    _RIDER_TILE_KEEP = {"cap:decharge_arcanique"}

    def rider_tile_explains(self, a: dict) -> bool:
        """v55 : la tuile d'une capacité au toucher l'explique seulement (rien n'est dépensé au clic)."""
        return a["id"] not in self._RIDER_TILE_KEEP and self.on_hit_rider(a)

    @staticmethod
    def _short_text(text: str, size: int = 140) -> str:
        """v55 : début d'une description, coupé à un mot (libellé d'une case au toucher)."""
        text = " ".join(str(text).split())
        if len(text) <= size:
            return text
        return text[:size].rsplit(" ", 1)[0].rstrip(",;:") + "…"

    def apply_on_hit(self, options: list[dict], chosen: list[str]) -> list[tuple[str, str]]:
        """Dépense les coûts des bonus choisis et renvoie [(libellé, dés)] à ajouter aux dégâts."""
        out, smite_done, man_done, palm_done, bite_done, groups = [], False, False, False, False, set()
        chosen = self._cunning_limit(options, chosen)     # v71 : un effet malicieux, deux dès le niveau 11
        less = sum(int(o.get("moins_sournoise") or 0) for o in options if o["key"] in chosen)
        self.last_on_hit_fx = []                          # v70 : seconde cible, recul, soin, CA… (appliqués par le site)
        self.last_on_hit_temp = self.last_on_hit_loss = 0
        self.last_on_hit_saves = []                       # v54 : JS imposés par les effets choisis
        for o in options:
            if o["key"] not in chosen or o.get("exige") and o["exige"] not in chosen:
                continue
            if o.get("groupe") in ("fioriture", "tir", "tir_cible", "tenebreuse", "psi_poussee", "objet_charges", "objet_poison", "elementaires", "frappe_divine", "decharge", "pique"):   # v70 : une seule case du groupe
                if o["groupe"] in groups:
                    continue
                groups.add(o["groupe"])
            if o.get("groupe") == "paume":                # v54 : un seul effet de Technique de la paume
                if palm_done:
                    continue
                palm_done = True
            if o.get("save"):
                self.last_on_hit_saves.append(dict(o["save"], source=o["label"].split(" — ")[0].split(" (")[0]))
            if o.get("groupe") == "chatiment":
                if smite_done:                            # un seul Châtiment par coup
                    continue
                smite_done = True
            if o.get("groupe") == "manoeuvre":            # v53 : une seule manœuvre par coup
                if man_done:
                    continue
                man_done = True
            if o.get("groupe") == "morsure":              # v63 : PV ou prochain jet, pas les deux
                if bite_done:
                    continue
                bite_done = True
            if o.get("feinte"):
                self.etat.pop("feinte", None)
            if o.get("charge_objet") is not None and not self.spend_item_charge(
                    o["charge_objet"], int(o.get("charge_total") or 10), int(o.get("charge_n") or 1)):
                continue                                  # v53 : charge de l'objet (Fureur sanglante)
            if o.get("usage_objet"):                      # v77 : une fois par aube
                self.spend_item_use(self.ch.objets_magiques[o["usage_objet"][0]], o["usage_objet"][1])
            if o.get("tour"):
                self.mark_per_turn(o["tour"])
            if o.get("etat_fin"):                         # v78 : bonus de sort qui ne sert qu'une fois
                self.ch.etat_classe.pop(o["etat_fin"][0], None)
                if o["etat_fin"][1]:
                    self.ch.etat_classe[o["etat_fin"][0]] = o["etat_fin"][1]
            if o.get("perte"):                            # v71 : Lame de sacrifice — PV perdus, sans réduction
                n = max(1, sum(random.randint(1, 6) for _ in range(int(o["perte"].split("d")[0]))))
                now = self.ch.pv_actuels if self.ch.pv_actuels >= 0 else self.hp_max()
                self.ch.pv_actuels = max(0, now - n)
                self.last_on_hit_loss += min(n, now)
            if o.get("pv_temp"):                          # v53 : Épée voleuse de vie, Cri du faucheur
                self.apply_temp_hp(int(o["pv_temp"]))
                self.last_on_hit_temp = int(o["pv_temp"])
            if o.get("ressource"):                        # v53 : Frappe étourdissante — 1 point de ki
                self.set_resource_used(o["ressource"], self.resource_used(o["ressource"]) + 1)
                if o["ressource"] == "ki":               # v55 : ki dépensé pendant l'action (Attaque alimentée)
                    self.mark_per_turn("ki_action")
            if not o.get("dice"):
                if o.get("action") and o.get("sans_des"):     # v55 : effet au toucher sans dés (à terre, JS…)
                    res = self.use_class_action(o["action"], 0)
                    if res.get("ok") and res.get("save") and not (o.get("seconde") or {}).get("seule"):
                        self.last_on_hit_saves.append(dict(res["save"], source=o["label"].split(" — ")[0],
                                                           **({"echec": o["echec"]} if o.get("echec") else {})))
                    if res.get("ok") and o.get("seconde"):
                        o = dict(o, seconde=dict(o["seconde"], save=res.get("save")))
                    if not res.get("ok"):
                        continue
                    if o.get("action_bonus"):             # v72 : Cornes martelantes
                        self.ch.tour_bonus = True
                self._rider_fx(o)
                continue                                  # sans dés : PV temporaires, Frappe étourdissante…
            if o["action"] == "sournoise_hit":
                self.mark_per_turn("sournoise")
                if less:                                  # v70 : Tir ciblé
                    n = int(o["dice"].split("d")[0]) - less
                    if n < 1:
                        continue
                    o = dict(o, dice="{}d6".format(n))
            elif o["action"]:
                res = self.use_class_action(o["action"], o.get("niveau") or 0)
                if not res.get("ok"):
                    continue
                if res.get("save"):                       # v54 : manœuvre au toucher (Croc-en-jambe…)
                    self.last_on_hit_saves.append(dict(res["save"], source=o["label"].split(" (")[0].split(" — ")[0]))
                if o.get("groupe") == "chatiment" and self.sheet_edition == 2024:
                    self.ch.tour_bonus = True                # Châtiment divin 2024 : action bonus
            self._rider_fx(o)
            label = o["label"].split(" (")[0].split(" — ")[0]
            kind = o.get("type") or D.damage_type_in(o["label"])    # v60 : chaque bonus garde son type de dégâts
            out.append((label if not kind or D.damage_type_in(label) else "{} ({})".format(label, kind), o["dice"]))
        if smite_done and SMITE_UNDEAD in chosen:          # v53 : +1d8 contre un fiélon ou un mort-vivant
            out.append(("Châtiment divin — fiélon ou mort-vivant", "1d8"))
        return out

    def _rider_fx(self, o: dict) -> None:
        fx = {k: o[k] for k in EXTRA if o.get(k)}
        if fx:
            self.last_on_hit_fx.append(dict(fx, nom=o["label"].replace("Manœuvre : ", "").split(" — ")[0], des=o.get("dice", "")))


SMITE_UNDEAD = "chatiment:fielon_mort_vivant"            # case de la fenêtre « touche ? » (Châtiment divin)

MASTERY_EFFECTS = {
    "Coup double": "Coup double : l'attaque supplémentaire de l'arme légère fait partie de l'action Attaquer (pas "
                   "d'action bonus), une fois par tour.",
    "Enchaînement": "Enchaînement : attaque de corps à corps contre une seconde créature à 1,50 m de la première "
                    "et à votre allonge (dégâts sans le modificateur, sauf s'il est négatif), une fois par tour.",
    "Ouverture": "Ouverture : vous avez l'avantage à votre prochaine attaque contre cette créature avant la fin de "
                 "votre prochain tour.",
    "Poussée": "Poussée : repoussez la cible (taille G ou moins) de 3 m en ligne droite.",
    "Ralentissement": "Ralentissement : la vitesse de la cible baisse de 3 m jusqu'au début de votre prochain tour (pas plus "
                      "de 3 m au total, même touchée plusieurs fois).",
    "Renversement": "Renversement : JS de Constitution DD {dd} ou la cible tombe à terre.",
    "Sape": "Sape : la cible a le désavantage à son prochain jet d'attaque avant le début de votre prochain tour.",
}


class MasteryFlowMixin:
    """v52 — bottes d'arme appliquées dans le déroulé d'attaque (rappel au toucher, Écorchure sur un raté)."""

    def nick_available(self, slot: Optional[dict]) -> bool:
        """v54 — botte Coup double de l'arme de la main secondaire : l'attaque supplémentaire (propriété Légère) se
        fait dans l'action Attaquer au lieu d'une action bonus, une fois par tour."""
        st = self.weapon_stats(slot, offhand=True) if slot else None
        return (st or {}).get("botte") == "Coup double" and not self.per_turn_used("main_secondaire")

    def offhand_extra_status(self) -> tuple[bool, str]:
        """v54 — une seule attaque supplémentaire (propriété Légère) par tour ; après un Coup double, le don
        Combattant à deux armes permet encore une attaque en action bonus."""
        if not self.per_turn_used("main_secondaire"):
            return True, ""
        if self.per_turn_used("coup_double") and not self.per_turn_used("main_secondaire_bonus") and \
                self.has_dual_wielder():
            return True, ""
        return False, "Attaque supplémentaire de la main secondaire déjà faite ce tour."

    def cleave_available(self, slot: Optional[dict], thrown: bool = False) -> bool:
        """v54 — botte Enchaînement : après un coup réussi au corps à corps, une attaque contre une seconde créature
        à 1,50 m de la première et à votre allonge, une fois par tour."""
        if not slot or thrown or self.per_turn_used("enchainement"):
            return False
        st = self.weapon_stats(slot)
        w = self.db.weapons.get(slot.get("nom", "")) or {}
        return (st or {}).get("botte") == "Enchaînement" and w.get("type") == "cac"

    def cleave_attack(self, slot: dict) -> tuple[Optional["D.RollSpec"], Optional["D.DamageSpec"]]:
        """Jet de toucher et dégâts de l'attaque d'Enchaînement (dés de l'arme et bonus magique, sans le
        modificateur de caractéristique sauf s'il est négatif). Marque la botte comme utilisée ce tour."""
        self.mark_per_turn("enchainement")
        st = self.weapon_stats(slot)
        spec = self.weapon_attack_spec(slot)
        if spec is not None:
            spec.title = "Enchaînement — " + spec.title
        m = re.match(r"\s*(\d*d\d+)", (st or {}).get("degats", ""))
        if not st or not m:
            return spec, None
        bonus = int(slot.get("bonus") or 0) + min(0, self.mod(st["carac"]))
        formula = m.group(1) + ("{:+d}".format(bonus) if bonus else "")
        dmg = D.DamageSpec("Enchaînement — " + st.get("affichage", st["nom"]), formula, st.get("type_degats", ""),
                           "Seconde créature : dégâts de l'arme sans le modificateur de caractéristique.")
        return spec, dmg

    def mastery_on_hit(self, slot: Optional[dict]) -> str:
        st = self.weapon_stats(slot) if slot else None
        botte = (st or {}).get("botte", "")
        if not botte or botte == "Écorchure":
            return ""
        text = MASTERY_EFFECTS.get(botte, "")
        if "{dd}" in text:
            text = text.format(dd=8 + self.prof + self.mod(st["carac"]))
        return "Botte d'arme — " + text if text else ""

    def mastery_on_miss(self, slot: Optional[dict]) -> str:
        st = self.weapon_stats(slot) if slot else None
        if (st or {}).get("botte") != "Écorchure":
            return ""
        dmg = max(0, self.mod(st["carac"]))
        return ("Botte d'arme — Écorchure : la cible subit quand même {} dégâts {} (modificateur de {})."
                .format(dmg, st.get("type_degats", ""), st["carac"])) if dmg else ""
