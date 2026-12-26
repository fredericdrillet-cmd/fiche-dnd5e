"""v87 — audit des seize écoles de magie jusqu'au niveau 20 (règles 2014) : ce qui n'avait qu'un texte.

- Classe : Maîtrise des sorts (18) et Sorts de prédilection (20), choisis dans le grimoire et lancés sans emplacement ;
- Abjuration : résistance aux dégâts des sorts ; Divination : emplacement rendu ; Enchantement : Altération mémorielle ;
- Évocation : contrecoup de Surcharge magique ; Invocation : concentration tenue sous les coups, Transposition rendue, 30 PV
  temporaires aux créatures ; Transmutation : pierre du transmutateur ;
- Magie de guerre : Déviation arcanique (sorts mineurs seulement ensuite), Linceul déflecteur ; Chantelame : Chant de défense ;
- Scribes : type de dégâts emprunté au grimoire, parchemin, Union avec le verbe ; Sang : pertes de PV réelles, résistances
  percées ; Liaison élémentaire : type changé, résistance percée, 1 comptés 2, + Int ; Runes : gravées, portées, d'infinité ;
- Graviturgie : Puits gravitationnel.
Ce qui touche une autre créature est appliqué par le site (web/ecoles.py)."""
from __future__ import annotations

import random

from . import dice as D
from .rules import norm

ELEMENTS = ("acide", "feu", "foudre", "froid", "tonnerre")
MASTERY = {"maitrise_sorts_1": 1, "maitrise_sorts_2": 2}
SIGNATURE = "sorts_predilection"
STONE = {"Vision dans le noir": ("pierre_vision", "18 m."), "Vitesse": ("pierre_vitesse", "+3 m si vous n'êtes pas encombré."),
         "Constitution": ("pierre_constitution", "Maîtrise des jets de sauvegarde de Constitution."),
         "Acide": ("pierre_acide", "Résistance à l'acide."), "Feu": ("pierre_feu", "Résistance au feu."),
         "Foudre": ("pierre_foudre", "Résistance à la foudre."), "Froid": ("pierre_froid", "Résistance au froid."),
         "Tonnerre": ("pierre_tonnerre", "Résistance au tonnerre.")}
STONE_KEYS = tuple(k for k, _t in STONE.values())
OVER = "cap:surcharge_magique_2014"
RUNE, DEVIATION, SPIRIT = "rune_gravee", "deviation_arcanique", "esprit_manifeste"
RUNE_PICKS = {"rune:garde": ("attaque", "ca", 2, "Rune de garde (+2 à la CA contre cette attaque)"),
              "rune:endurance": ("degats", "moitie", 0, "Rune d'endurance (moitié des dégâts d'acide, de feu, de foudre, de froid ou "
                                                        "de tonnerre)")}
OWN_TILES = ("egide projetee", "double illusoire", "deviation arcanique & esprit tactique", "chant de defense", "union avec le verbe",
             "conscience temporelle & dephasage chronal")          # réactions déjà représentées par une tuile de capacité
ONE_ACTION = ("1 action", "action", "action ou rituel")


class MagicienMixin:
    """Mélangé à Engine, en premier."""

    hit_spell = False                                     # les dégâts subis viennent d'un sort (posé par l'interface)

    def school(self, frag: str, lvl: int = 2) -> int:
        """Niveau de magicien si l'école porte `frag` (règles 2014) et que l'aptitude de niveau `lvl` est acquise, sinon 0."""
        if self.sheet_edition == 2024:
            return 0
        n = self._sub_level("Magicien", frag)
        return n if n >= lvl else 0

    def wizard_spell(self, spell: dict) -> bool:
        n = norm((spell or {}).get("nom", ""))
        return bool(n) and ("Magicien" in (spell.get("classes") or []) or any(
            norm(s.get("nom", "")) == n for s in self.ch.sorts.get("Magicien", [])))

    def _school_of(self, spell: dict, name: str) -> bool:
        return norm((spell or {}).get("ecole", "") or "").startswith(name)

    # ------------------------------------------------------------------ grimoire
    def spellbook(self, level: int = 0) -> list[dict]:
        rows = [self.db.find_spell(s.get("nom", "")) for s in self.ch.sorts.get("Magicien", [])]
        return [s for s in rows if s and int(s.get("niveau") or 0) and (not level or int(s["niveau"]) == level)]

    def _wizard_pool(self, level: int, n: int, one_action: bool = False) -> dict:
        ok = lambda s: not one_action or norm(s.get("temps", "")) in ONE_ACTION
        own = [s["nom"] for s in self.spellbook(level) if ok(s)]
        if len(own) < n:                                  # grimoire incomplet (ancienne fiche) : toute la liste
            own = [s["nom"] for s in self.db.spells_for_class("Magicien") if s["niveau"] == level and self.allowed(s) and ok(s)]
        return {x: "" for x in own}

    def build_option_sets(self) -> list[dict]:
        out = [s for s in super().build_option_sets() if s["key"] != SIGNATURE]
        lvl = self.class_level("Magicien")
        if lvl >= 18:
            for key, n in MASTERY.items():
                out.append(self._set(key, "Maîtrise des sorts (sort de niveau {} de votre grimoire)".format(n), 1,
                                     self._wizard_pool(n, 1, self.sheet_edition == 2024)))
        if lvl >= 20:
            out.append(self._set(SIGNATURE, "Sorts de prédilection (deux sorts de niveau 3 de votre grimoire)", 2, self._wizard_pool(3, 2)))
        return out

    def mastered(self, spell_name: str) -> bool:
        """Maîtrise des sorts : lancé à volonté à son niveau, s'il est préparé."""
        n = norm(spell_name or "")
        if self.class_level("Magicien") < 18 or n not in {norm(x) for k in MASTERY for x in self.build_choice(k)}:
            return False
        row = next((s for s in self.ch.sorts.get("Magicien", []) if norm(s.get("nom", "")) == n), None)
        return row is None or bool(row.get("prepare"))

    @staticmethod
    def signature_key(spell_name: str) -> str:
        return "predilection:" + norm(spell_name).replace(" ", "_")

    def signature(self, spell_name: str) -> bool:
        return self.class_level("Magicien") >= 20 and norm(spell_name or "") in {norm(x) for x in self.build_choice(SIGNATURE)}

    def grimoire_free(self, spell: dict, slot_level: int = 0) -> str:
        """Ce sort se lance-t-il sans emplacement à ce niveau ? « maitrise », le compteur à dépenser, ou ''."""
        lvl = int((spell or {}).get("niveau") or 0)
        if lvl not in (1, 2, 3) or int(slot_level or 0) > lvl or not self.class_level("Magicien"):
            return ""
        if lvl < 3:
            return "maitrise" if self.mastered(spell["nom"]) else ""
        key = self.signature_key(spell["nom"])
        return key if self.signature(spell["nom"]) and not self.resource_used(key) else ""

    def spell_slot_plan(self, spell: dict, slot_level: int = 0) -> dict:
        lvl = int((spell or {}).get("niveau") or 0)
        if self.grimoire_free(spell, slot_level):
            return {"niveau": lvl, "exact": True, "pacte": False, "disponible": True, "gratuit": True}
        return self.slot_plan(lvl)

    def build_granted_spells(self) -> list[dict]:
        """Les sorts de prédilection viennent du grimoire : ils n'y sont pas ajoutés une seconde fois."""
        own = {norm(s["nom"]) for s in self.spellbook(3)}
        return [s for s in super().build_granted_spells() if s["source"] != "Sorts de prédilection" or norm(s["nom"]) not in own]

    def build_trackers(self) -> list[dict]:
        out = super().build_trackers()
        if self.class_level("Magicien") >= 20:
            have = {t["key"] for t in out}
            out += [{"key": self.signature_key(n), "label": n, "total": 1, "kind": "sursaut", "recover": "repos court", "where": "interne",
                     "de": "", "info": "Sort de prédilection : 1 fois au niveau 3 sans emplacement"}
                    for n in self.build_choice(SIGNATURE) if self.signature_key(n) not in have]
        return out

    def known_spell_names(self) -> list[str]:
        out = super().known_spell_names()
        if self.class_level("Magicien") >= 20:            # toujours préparés
            out += [n for n in self.build_choice(SIGNATURE) if n not in out]
        return out

    def _granted_names(self, class_name: str) -> list[str]:
        out = super()._granted_names(class_name)
        return out + self.build_choice(SIGNATURE) if class_name == "Magicien" and self.class_level("Magicien") >= 20 else out

    # ------------------------------------------------------------------ sorts lancés
    def cast_spell(self, spell_name: str, use_slot: bool = True, target: str = "", effect: str = "", slot_level: int = 0,
                   *args, **kw) -> dict:
        spell = self.db.find_spell(spell_name) or {}
        lvl = int(spell.get("niveau") or 0)
        if "sort_depuis_esprit" in self.ch.effets_actifs and self.wizard_spell(spell):
            self.remove_effect("sort_depuis_esprit")      # celui-ci part de l'esprit
        if lvl and DEVIATION in self.ch.effets_actifs:
            return {"ok": False, "emplacement": None, "message": "Déviation arcanique : seulement des sorts mineurs jusqu'à la fin de "
                                                                 "votre prochain tour."}
        ritual = kw.get("ritual") or (args[1] if len(args) > 1 else "")
        free = self.grimoire_free(spell, slot_level) if use_slot and not ritual else ""
        out = super().cast_spell(spell_name, use_slot and not free, target, effect, slot_level, *args, **kw)
        if not out.get("ok"):
            return out
        if free and free != "maitrise":
            self.set_resource_used(free, 1)
            out["message"] += " — sort de prédilection : sans emplacement, une fois par repos court"
        elif free:
            out["message"] += " — Maîtrise des sorts : sans emplacement"
        slot = str(out.get("emplacement") or "")
        cast = self.pact()[1] if slot == "pacte" else int(slot[5:]) if slot.startswith("slot:") else lvl
        out["message"] += self._school_after(spell, lvl, cast, slot)
        new, only = self.spell_swap_type(spell)
        old = norm(str(spell.get("type_degats") or ""))
        if new and old and new not in old and (not only or any(e in old for e in only)):
            out["message"] += " — dégâts de type {} à la place".format(new)
        return out

    def _school_after(self, spell: dict, lvl: int, cast: int, slot: str) -> str:
        """Ce que l'école ajoute au sort qui vient d'être lancé."""
        text = ""
        if lvl >= 2 and slot and self._school_of(spell, "divination") and self.school("divination", 6):
            back = next((n for n in range(min(5, cast - 1), 0, -1) if self.ch.emplacements_utilises[n - 1] > 0), 0)
            if back:
                self.ch.emplacements_utilises[back - 1] -= 1
                text += " — Divination experte : un emplacement de niveau {} revient".format(back)
        if lvl and self._school_of(spell, "invocation") and self.school("ecole de l'invocation", 6) and \
                self.resource_used("cap:transposition"):
            self.set_resource_used("cap:transposition", 0)
            text += " — Transposition bienveillante de nouveau disponible"
        if lvl and self._school_of(spell, "transmutation") and self.school("transmutation", 6) and self.stone():
            self.etat["pierre_prete"] = 1
            text += " — vous pouvez changer l'effet de votre pierre du transmutateur"
        if self.school("graviturgie", 6):
            self.etat["puits"] = 1
        kinds = norm(str(spell.get("type_degats") or ""))
        self.etat.pop("incarne", None)
        if kinds and "incarnation_element" in self.ch.effets_actifs and not self.per_turn_used("cap:incarner_bonus") and \
                self.wizard_spell(spell) and self._own_element(kinds):
            self.mark_per_turn("cap:incarner_bonus")
            self.etat["incarne"] = spell["nom"]
        kind = self.etat.get("type_grimoire")
        if kind and slot and self.wizard_spell(spell) and kinds:
            if kind in self.book_types(cast):
                self.etat["type_sort"] = {"sort": spell["nom"], "type": self.etat.pop("type_grimoire")}
                text += " — Grimoire éveillé : dégâts de type {}".format(kind)
            else:
                text += " — Grimoire éveillé : aucun sort de niveau {} de votre grimoire n'inflige des dégâts de type {}".format(cast, kind)
        elif (self.etat.get("type_sort") or {}).get("sort") != spell.get("nom") or slot:
            self.etat.pop("type_sort", None)
        return text

    def new_round(self) -> list[str]:
        for k in ("puits", "incarne"):
            self.etat.pop(k, None)
        return super().new_round()

    def subclass_after_rest(self, long: bool) -> None:
        super().subclass_after_rest(long)
        for k in ("puits", "incarne", "linceul", "type_grimoire", "type_sort"):
            self.etat.pop(k, None)
        for k in (DEVIATION, SPIRIT):
            if k in self.ch.effets_actifs:
                self.remove_effect(k)
        if long:
            for k in ("surcharge", "parchemin", "rune_infinie", "pierre_detruite"):
                self.etat.pop(k, None)
            if RUNE in self.ch.effets_actifs:
                self.remove_effect(RUNE)
            if self.school("transmutation", 6):
                self.etat["pierre_prete"] = 1

    # ------------------------------------------------------------------ dégâts des sorts
    def element(self) -> str:
        """Élément de la Liaison élémentaire (« feu »…) ou ''."""
        if not self.school("liaison elementaire"):
            return ""
        own = norm(((self.ch.options_classe or {}).get("element_liaison") or [""])[0])
        return next((e for e in ELEMENTS if e in own), "")

    def _own_element(self, kinds: str) -> bool:
        el = self.element()
        return bool(el) and (el in kinds or bool(self.etat.get("affinite")) and any(e in kinds for e in ELEMENTS))

    def book_types(self, level: int) -> list[str]:
        """Types de dégâts des sorts de ce niveau du grimoire."""
        return sorted({norm(k).strip() for s in self.spellbook(level) for k in str(s.get("type_degats") or "").replace(" ou ", ",").split(",")
                       if k.strip()} - {""})

    def spell_swap_type(self, spell: dict) -> tuple[str, tuple]:
        """(nouveau type, types remplacés) pour les dégâts de ce sort ; ('', ()) s'ils ne changent pas."""
        borrowed = self.etat.get("type_sort") or {}
        if borrowed and borrowed.get("sort") == spell.get("nom"):
            return borrowed["type"], ()
        if self.etat.get("affinite") and self.element() and self.wizard_spell(spell):
            return self.element(), ELEMENTS
        return "", ()

    def spell_resolution(self, name: str, slot_level: int = 0, class_name: str = ""):
        out = super().spell_resolution(name, slot_level, class_name)
        if not out or not self.class_level("Magicien"):
            return out
        new, only = self.spell_swap_type(self.db.find_spell(name) or {})
        if new:
            swap = lambda k: new if k and (not only or any(e in norm(str(k)) for e in only)) else k
            for key in ("degats", "rayon_degats", "rayon_premier", "explosion"):
                spec = out.get(key)
                if spec is not None:
                    spec.damage_type = swap(spec.damage_type)
                    spec.parts = [(f, swap(t)) for f, t in getattr(spec, "parts", None) or []]
        return out

    def spell_damage_bonus(self, spell: dict) -> list[tuple[str, int]]:
        out = super().spell_damage_bonus(spell)
        if "incarnation_element" in self.ch.effets_actifs and self.wizard_spell(spell) and \
                self._own_element(norm(str(spell.get("type_degats") or ""))) and \
                (self.etat.get("incarne") == spell.get("nom") or not self.per_turn_used("cap:incarner_bonus")):
            out.append(("Incarner l'élément (Intelligence, une fois par tour)", self.mod("Intelligence")))
        return out

    def damage_die_min(self, title: str, damage_type: str = "", kind: str = "degats") -> int:
        """Surcharge élémentaire (6) : un 1 compte comme un 2 sur les dés de votre élément."""
        if kind == "degats" and self.school("liaison elementaire", 6) and self.element() and self.element() in norm(damage_type):
            name = str(title or "").split(" — ")[-1].split(" (")[0].strip()
            if self.wizard_spell(self.db.find_spell(name) or {}):
                return 2
        return super().damage_die_min(title, damage_type, kind)

    def pierces(self, spell_name: str) -> str:
        """Types dont ce sort ignore la résistance, séparés par « | »."""
        spell = self.db.find_spell(spell_name) if spell_name else None
        if spell and self.wizard_spell(spell):
            if self.school("magicien du sang", 10):
                return "nécrotique|poison"
            if self.school("liaison elementaire", 6) and self.element():
                return self.element()
        return super().pierces(spell_name)

    def shares_charm(self, spell: dict, level: int = 0, zone: bool = False) -> bool:
        """Enchantement partagé (10) : ce sort d'enchantement à une seule cible peut en viser une seconde."""
        lvl = int((spell or {}).get("niveau") or 0)
        if zone or norm((spell or {}).get("nom", "")) in self.HP_POOL_SPELLS:
            return False
        if not lvl or not self.school("enchantement", 10) or not self._school_of(spell, "enchantement"):
            return False
        from .metamagic import spell_targets
        reach = norm(str(spell.get("portee") or ""))
        return not reach.startswith(("personnel", "soi")) and spell_targets(spell, level or lvl) == 1

    # ------------------------------------------------------------------ Surcharge magique
    def apply_max_damage(self, res: dict) -> str:
        label = super().apply_max_damage(res)
        if label and norm(label) == "surcharge magique":
            n, lvl = int(self.etat.get("surcharge") or 0), max(1, int(res.get("niveau") or 1))
            self.etat["surcharge"] = n + 1
            if n and self.sheet_edition != 2024:
                hurt = self._roll_formula("{}d12".format((n + 1) * lvl), random)
                label += " (contrecoup, {}d12 : {}.{})".format((n + 1) * lvl, self.bleed(hurt), self._bleed_focus(hurt))
        return label

    def _bleed_focus(self, n: int, blood: bool = False) -> str:
        """Concentration après une perte de PV que rien ne réduit."""
        if not self.ch.concentration or blood and self.school("magicien du sang", 10):
            return ""
        if self.ch.pv_actuels == 0:
            return " Concentration rompue : {}.".format(self.break_concentration())
        if self._focused():
            return ""
        return " JS de Constitution DD {} pour garder votre concentration.".format(self.concentration_dc(n))

    # ------------------------------------------------------------------ dégâts subis
    def damage_after_defenses(self, amount: int, dtype: str = "", magical: bool = False) -> tuple[int, list[str]]:
        out, notes = super().damage_after_defenses(amount, dtype, magical)
        if self.hit_spell and out and self.school("abjuration", 14) and not any("résistance (" in n for n in notes):
            return out // 2, notes + ["résistance (Résistance aux sorts) : moitié"]
        return out, notes

    def _focused(self) -> bool:
        """Invocation focalisée (10) : les dégâts ne rompent pas la concentration sur un sort d'invocation."""
        return bool(self.ch.concentration) and bool(self.school("ecole de l'invocation", 10)) and \
            self._school_of(self.db.find_spell(self.ch.concentration), "invocation")

    def take_damage(self, amount: int, dtype: str = "", magical: bool = False) -> str:
        kept = self._focused()
        try:
            out = super().take_damage(amount, dtype, magical)
        finally:
            self.hit_spell = False
        if kept and self.pending_concentration:
            self.pending_concentration = 0
            i = out.find(". JS de Constitution DD")
            out = (out[:i] if i >= 0 else out.rstrip(".")) + ". Invocation focalisée : votre concentration tient."
        return out

    # ------------------------------------------------------------------ créatures
    def summon_cast(self, spell_name: str, *args, **kw) -> list[dict]:
        out = super().summon_cast(spell_name, *args, **kw)
        if self.school("ecole de l'invocation", 14) and self._school_of(self.db.find_spell(spell_name), "invocation"):
            for inst in out:                              # Convocations durables
                inst["pv_temp"] = max(30, int(inst.get("pv_temp") or 0))
        return out

    # ------------------------------------------------------------------ passifs
    def stone(self) -> str:
        """État posé par la pierre du transmutateur, ou ''."""
        return next((k for k in STONE_KEYS if k in self.ch.effets_actifs), "")

    def niche_modifiers(self) -> list[tuple[str, dict]]:
        out = super().niche_modifiers()
        if self.element() and "incarnation_element" not in self.ch.effets_actifs:      # immunité à la place
            out.append(("Affinité élémentaire", {"resistances": [self.element()]}))
        return out

    def subclass_save_profs(self) -> set:
        out = super().subclass_save_profs()
        return out | {"Constitution"} if "pierre_constitution" in self.ch.effets_actifs else out

    def reactions(self) -> list[dict]:
        out = super().reactions()
        if not self.class_level("Magicien") or self.sheet_edition == 2024:
            return out
        return [r for r in out if not (r["cle"].startswith("apt:") and norm(r["nom"]) in OWN_TILES)]

    # ------------------------------------------------------------------ réactions défensives
    def defense_options(self, stage: str, total: int = 0, melee=None) -> list[dict]:
        out = super().defense_options(stage, total, melee)
        if self.ch.reaction_utilisee or self.incapacitated():
            return out
        if RUNE in self.ch.effets_actifs:
            out += [{"key": k, "label": label, "effet": kind, "valeur": val, "cout": "réaction, la rune est consommée", "rune": True}
                    for k, (st, kind, val, label) in RUNE_PICKS.items() if st == stage]
        if stage == "attaque" and any(self.mastered(n) for n in ("Bouclier",)) and not any(o["key"] == "bouclier" for o in out) and \
                self._shield_spell():
            out.append({"key": "bouclier", "label": "Bouclier (Maîtrise des sorts, sans emplacement)", "effet": "ca", "valeur": 5,
                        "cout": "réaction", "spell": self._shield_spell()})
        if stage != "attaque":
            if self.school("chantelame", 10) and "chant_lame" in self.active_effect_keys():
                out += [{"key": "chant_defense:{}".format(n), "label": "Chant de défense (emplacement de niveau {} : {} dégâts de moins)".format(
                    n, 5 * n), "effet": "reduction", "valeur": str(5 * n), "cout": "réaction, 1 emplacement", "chant": n}
                    for n in sorted(set(self.smite_levels()))]
            if self.school("scribes", 14) and SPIRIT in self.ch.effets_actifs and not self.resource_used("cap:union_verbe"):
                out.append({"key": "union_verbe", "label": "Union avec le verbe (aucun dégât ; l'esprit disparaît, des sorts quittent le "
                            "grimoire)", "effet": "reduction", "valeur": "9999", "cout": "réaction, 1 fois par repos long", "union": True})
        return out

    def use_defense(self, option: dict, rng=None) -> dict:
        if not any(option.get(k) for k in ("rune", "chant", "union")):
            out = super().use_defense(option, rng)
            if out.get("ok") and option.get("key") == "cap:" + DEVIATION:
                self.after_deviation()
            return out
        res = {"ok": True, "message": "", "ca": 0, "malus": 0, "moitie": False, "reduction": 0, "desavantage": False, "rate": False,
               "normal": False, "relance": False}
        if self.ch.reaction_utilisee:
            return dict(res, ok=False, message="Réaction déjà utilisée ce round.")
        if option.get("chant"):
            n = int(option["chant"])
            if n not in self.smite_levels():
                return dict(res, ok=False, message="Aucun emplacement de niveau {} disponible.".format(n))
            count, plvl = self.pact()
            if n - 1 < len(self.spell_slots()) and self.ch.emplacements_utilises[n - 1] < self.spell_slots()[n - 1]:
                self.ch.emplacements_utilises[n - 1] += 1
            else:
                self.ch.pacte_utilises += 1
            res.update(reduction=5 * n, message="Chant de défense : dégâts réduits de {} (emplacement de niveau {}).".format(5 * n, n))
        elif option.get("union"):
            self.set_resource_used("cap:union_verbe", 1)
            self.remove_effect(SPIRIT)
            n, days = self._roll_formula("3d6", rng or random), self._roll_formula("1d6", rng or random)
            res.update(reduction=9999, message="Union avec le verbe : aucun dégât. Votre esprit disparaît. Retirez de vos sorts préparés des "
                       "sorts du grimoire pour un total de {} niveaux au moins : ils reviennent dans {} repos longs.".format(n, days))
        else:
            if RUNE not in self.ch.effets_actifs:
                return dict(res, ok=False, message="Vous ne portez plus de rune.")
            self.remove_effect(RUNE)
            res["ca" if option["effet"] == "ca" else "moitie"] = 2 if option["effet"] == "ca" else True
            res["message"] = option["label"].split(" (")[0] + (" : +2 à la CA contre cette attaque." if option["effet"] == "ca" else
                                                               " : dégâts divisés par deux.")
        self.ch.reaction_utilisee = option["key"]
        return res

    def after_deviation(self) -> None:
        """Déviation arcanique utilisée : sorts mineurs seulement, puis le linceul déflecteur au niveau 14."""
        self.add_effect(DEVIATION)
        self.start_effect_timer(DEVIATION, 2)
        if self.school("guerre", 14):
            self.etat["linceul"] = 1

    # ------------------------------------------------------------------ tuiles
    def _free_spells(self, aid: str) -> list[str]:
        if aid == "cap:parchemin_lancer":
            name = str(self.etat.get("parchemin") or "")
            return [name] if name else []
        if aid == "cap:rune_infinite":
            name = str((self.etat.get("rune_infinie") or {}).get("sort") or "")
            return [name] if name else []
        return super()._free_spells(aid)

    def _state_tile(self, a: dict) -> dict:
        a = super()._state_tile(a)
        aid = a.get("id", "")
        pick = lambda rows: dict(a, choix="forme", options_effet=[{"nom": n, "effet": e, "description": t} for n, e, t in rows])
        if aid == "cap:pierre_transmutateur":
            return dict(pick([(n, k, t) for n, (k, t) in STONE.items() if k != self.stone()]), exclut=list(STONE_KEYS))
        if aid == "cap:grimoire_type":
            kinds = sorted({t for n in range(1, 10) for t in self.book_types(n)})
            return pick([(k.capitalize(), "", "Si un sort de ce type et du même niveau est dans votre grimoire.") for k in kinds])
        if aid == "cap:parchemin_scribe":
            return pick([(s["nom"], "", "Niveau {}, lancé au niveau {}.".format(s["niveau"], s["niveau"] + 1)) for n in (1, 2)
                         for s in self.spellbook(n) if norm(s.get("temps", "")) in ONE_ACTION])
        if aid == "cap:rune_infinie_graver":
            free = set(self.smite_levels())
            return pick([(s["nom"], "", "Dépense un emplacement de niveau {}.".format(s["niveau"])) for s in sorted(
                self.spellbook(), key=lambda s: (s["niveau"], norm(s["nom"]))) if s["niveau"] <= 6 and s["niveau"] in free and
                norm(s.get("temps", "")) in ONE_ACTION])
        if aid == "cap:affinite_liaison":
            return dict(a, actif=bool(self.etat.get("affinite")), description=a["description"].replace("votre élément", self.element() or "votre élément"))
        if aid == "cap:aura_elementaire" and self.element():
            return dict(a, type_degats=self.element())
        if aid == OVER and self.etat.get("surcharge"):
            n = int(self.etat["surcharge"])
            return dict(a, cout={}, uses=None, description=a["description"] + " Cette fois : {}d12 dégâts nécrotiques par niveau du sort, "
                                                                              "pour vous.".format(n + 1))
        return a

    def _class_actions(self) -> list[dict]:
        out = super()._class_actions()
        if not self.class_level("Magicien"):
            return out
        no = lambda a, why: a.update(disponible=False, raison=why)
        fight = self.in_combat()
        keep = []
        for a in out:
            aid = a["id"]
            if aid == "cap:linceul_deflecteur" and not self.etat.get("linceul") or \
                    aid == "cap:parchemin_lancer" and not self.etat.get("parchemin"):
                continue
            keep.append(a)
            if aid == OVER and a.get("disponible") is False and "surcharge_magique" not in self.ch.effets_actifs and self.etat.get("surcharge"):
                a.update(disponible=True, raison="")
            if not a.get("disponible"):
                continue
            if aid == "cap:pierre_transmutateur":
                if self.etat.get("pierre_detruite"):
                    no(a, "Pierre détruite : une nouvelle après un repos long.")
                elif self.stone() and not self.etat.get("pierre_prete"):
                    no(a, "Lancez d'abord un sort de transmutation de niveau 1 ou plus.")
            elif aid == "cap:maitre_transmutateur" and self.etat.get("pierre_detruite"):
                no(a, "Pierre déjà détruite.")
            elif aid in ("cap:parchemin_scribe", "cap:rune_infinie_graver", "cap:graver_rune"):
                if fight and self.in_combat():
                    no(a, "Hors combat, à la fin d'un repos long.")
                elif aid == "cap:rune_infinie_graver" and (self.etat.get("rune_infinie") or self.resource_used("cap:rune_infinite")):
                    no(a, "Une seule rune d'infinité par repos long.")
                elif aid != "cap:graver_rune" and not a.get("options_effet"):
                    no(a, "Aucun sort de votre grimoire ne convient.")
            elif aid == "cap:rune_infinite" and not self.etat.get("rune_infinie"):
                no(a, "Gravez d'abord la rune (tuile « Rune d'infinité : graver », hors combat).")
            elif aid == "cap:protection_projetee" and not self.ward()["pv"]:
                no(a, "Votre Égide arcanique n'a plus de points de vie." if self.ward()["active"] else
                   "Lancez d'abord un sort d'abjuration : il crée votre Égide arcanique.")
            elif aid == "cap:puits_gravitationnel" and not self.etat.get("puits"):
                no(a, "Juste après un sort lancé sur une créature.")
            elif aid == "cap:affinite_liaison" and not self.element():
                no(a, "Élément non choisi.")
            elif aid == "cap:sacrifice_arcanique" and not self.sacrifice_level():
                no(a, "Aucun emplacement dépensé à récupérer.")
        return keep

    def sacrifice_level(self) -> int:
        """Sacrifice arcanique : meilleur emplacement dépensé récupérable (3 au plus, un dé de vie par niveau)."""
        dice = sum(max(0, int(p.get("total") or 0) - int(p.get("utilises") or 0)) for p in self.hit_dice_pool())
        top = min(3, self.class_level("Magicien") // 2, dice)
        return next((n for n in range(top, 0, -1) if self.ch.emplacements_utilises[n - 1] > 0), 0)

    def use_class_action(self, action_id: str, slot_level: int = 0, choice: str = "") -> dict:
        done = lambda text: {"ok": True, "message": text, "attaque": None, "degats": None, "soin": False, "lancer_maintenant": False}
        no = lambda text: dict(done(text), ok=False)
        mine = {"cap:affinite_liaison", "cap:grimoire_type", "cap:parchemin_scribe", "cap:rune_infinie_graver", "cap:sacrifice_arcanique"}
        a = next((x for x in self.class_actions() if x["id"] == action_id), None) if action_id in mine | {"cap:pierre_transmutateur"} else None
        if a is not None and not a.get("disponible"):
            return no("{} : {}".format(a["nom"], a.get("raison") or "indisponible."))
        if a is not None and a.get("options_effet") is not None and choice not in [o["nom"] for o in a["options_effet"]]:
            return no("{} : faites d'abord votre choix.".format(a["nom"]))
        if action_id == "cap:affinite_liaison" and a:
            on = not self.etat.pop("affinite", None)
            if on:
                self.etat["affinite"] = 1
            return done("Affinité élémentaire : vos sorts d'acide, de feu, de foudre, de froid et de tonnerre {}.".format(
                "infligent maintenant des dégâts de type {}".format(self.element()) if on else "gardent leur type"))
        if action_id == "cap:grimoire_type" and a:
            self.etat["type_grimoire"] = norm(choice)
            return done("Grimoire éveillé : votre prochain sort lancé avec un emplacement infligera des dégâts de type {}.".format(norm(choice)))
        if action_id == "cap:parchemin_scribe" and a:
            self.set_resource_used(action_id, 1)
            self.etat["parchemin"] = choice
            return done("Maître scribe : parchemin de « {} » écrit. Il disparaît au prochain repos long.".format(choice))
        if action_id == "cap:rune_infinie_graver" and a:
            lvl = int((self.db.find_spell(choice) or {}).get("niveau") or 0)
            slot = self.lowest_free_slot(lvl)
            if slot != "slot:{}".format(lvl):
                return no("Rune d'infinité : aucun emplacement de niveau {} disponible.".format(lvl))
            self.ch.emplacements_utilises[lvl - 1] += 1
            self.etat["rune_infinie"] = {"sort": choice, "niveau": lvl}
            return done("Rune d'infinité : « {} » gravé (emplacement de niveau {} dépensé).".format(choice, lvl))
        if action_id == "cap:sacrifice_arcanique" and a:
            lvl = self.sacrifice_level()
            self.set_resource_used(action_id, 1)
            for _ in range(lvl):
                die = self._hit_die_left()
                self.ch.des_vie_utilises[die] = next(p["utilises"] for p in self.hit_dice_pool() if p["de"] == die) + 1
            self.ch.emplacements_utilises[lvl - 1] -= 1
            n = self._roll_formula("{}d6".format(lvl), random)
            return done("Sacrifice arcanique : {} dé{} de vie dépensé{}, {}. Emplacement de niveau {} récupéré.{}".format(
                lvl, "s" * (lvl > 1), "s" * (lvl > 1), self.bleed(n), lvl, self._bleed_focus(n, True)))
        res = super().use_class_action(action_id, slot_level, choice)
        if not res.get("ok"):
            return res
        if action_id == "cap:pierre_transmutateur":
            self.etat.pop("pierre_prete", None)
            res["message"] = "Pierre du transmutateur : {}.".format(choice.lower())
        elif action_id == "cap:maitre_transmutateur":
            if self.stone():
                self.remove_effect(self.stone())
            self.etat["pierre_detruite"] = 1
        elif action_id == "cap:" + DEVIATION:
            self.after_deviation()
        elif action_id == "cap:linceul_deflecteur":
            self.etat.pop("linceul", None)
        elif action_id == "cap:puits_gravitationnel":
            self.etat.pop("puits", None)
        elif action_id == "cap:saignee":
            n = self._roll_formula("1d6", random)
            res["message"] = "{} Vous perdez {} PV.{}".format(res["message"], n, "")
            self.bleed(n)
            res["message"] += self._bleed_focus(n, True)
        elif action_id == "cap:parchemin_lancer":
            self.etat.pop("parchemin", None)
        elif action_id == "cap:rune_infinite":
            self.etat.pop("rune_infinie", None)
        return res

    def use_turn_action(self, tile_id: str, count: int = 0, acts=None) -> dict:
        res = super().use_turn_action(tile_id, count, acts)
        if res.get("ok") and tile_id == "classe:cap:parchemin_lancer" and res.get("sort_classe"):
            res["sort_niveau"] = int(res.get("sort_niveau") or 1) + 1      # lancé un niveau au-dessus
        return res
