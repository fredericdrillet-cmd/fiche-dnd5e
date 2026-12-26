"""v86 — audit des dix origines magiques jusqu'au niveau 20 (règles 2014) : ce qui n'avait qu'un texte.

- Magie des ombres : Ténèbres connu au niveau 3, lancé contre 2 points de sorcellerie ; Force de la tombe refusée si les
  dégâts étaient radiants ou critiques ;
- Tempêtes : Cœur de la tempête (`storm_heart`) ;
- Esprit aberrant : Sorcellerie psionique (points au lieu d'un emplacement), Révélation dans la chair à plusieurs avantages ;
- Âme mécanique : dés du Bastion de la loi gardés sur la fiche et proposés avant des dégâts ;
- Lignée du Sang : Sacrifice vital blesse vraiment, Métamagie sanguine ;
- Magie Cosmique : le Saut stellaire change la phase, PV temporaires de la phase lunaire selon le sort lancé, Lumière ;
- Sorcellerie lunaire : phase choisie au repos long, changée par la tuile, un sort gratuit par phase, Faveurs lunaires ;
- Âme divine : Soins améliorés, prêt pour le prochain sort de soins.
Ce qui touche une autre créature est appliqué par le site."""
from __future__ import annotations

import random

from . import dice as D
from .metamagic import kind_of
from .rules import norm

LUNAR = {"phase_pleine_lune": ("Pleine lune", ("abjuration", "divination")),
         "phase_nouvelle_lune": ("Nouvelle lune", ("enchantement", "necromancie")),
         "phase_croissant": ("Croissant de lune", ("illusion", "transmutation"))}
PHASE_TILES = {"cap:phase_pleine": "phase_pleine_lune", "cap:phase_nouvelle": "phase_nouvelle_lune", "cap:phase_croissant": "phase_croissant"}
PHENOMENA = {"cap:phenomene_pleine", "cap:phenomene_nouvelle", "cap:phenomene_croissant"}
STORM = ("foudre", "tonnerre")
BLOOD, BLOOD_MAX = "cap:metamagie_sanguine", 2
BASTION = "bastion_loi"
PSIONIC, DARKNESS = "cap:sorcellerie_psionique", "cap:tenebres_ombre"


class EnsorceleurMixin:
    """Mélangé à Engine, en premier."""

    hit_crit = False                                      # le coup subi est un critique (posé par l'interface)

    def origin(self, frag: str, lvl: int = 1) -> int:
        """Niveau d'ensorceleur si l'origine porte `frag` et que l'aptitude de niveau `lvl` est acquise, sinon 0."""
        n = self._sub_level("Ensorceleur", frag)
        return n if n >= lvl else 0

    def _spend_sorcery(self, n: int) -> None:
        self.set_resource_used("sorcellerie", max(0, self.resource_used("sorcellerie") + n))

    # ------------------------------------------------------------------ sorts
    def domain_spells(self, entry: dict) -> list[str]:
        out = self._domain_table(entry)
        if entry.get("nom") != "Ensorceleur" or self.sheet_edition == 2024:
            return out
        more = ["Ténèbres"] if self.origin("magie des ombres", 3) else []
        if self.origin("cosmique") and self.cosmic_phase() == "Solaire":
            more.append("Lumière")
        return out + [n for n in more if n not in out]

    def _free_spells(self, aid: str) -> list[str]:
        if aid == PSIONIC:                                # sorts psioniques que les points restants peuvent payer
            entry, left = self.ch.find_class("Ensorceleur"), self.sorcery_points()[0]
            rows = [self.db.find_spell(n) for n in (self._domain_table(entry) if entry else [])]
            return [s["nom"] for s in rows if s and 1 <= int(s.get("niveau") or 0) <= max(1, left)]
        out = super()._free_spells(aid)
        if aid == "cap:sort_lunaire" and self.sheet_edition != 2024:
            out = [n for n in out if n not in (self.etat.get("lunaires") or [])]
        return out

    def storm_heart(self, spell: dict) -> int:
        """Cœur de la tempête : dégâts aux créatures choisies à 3 m quand ce sort est lancé (0 : il ne s'y prête pas)."""
        lvl = self.origin("tempetes", 6)
        hot = any(k in norm(str((spell or {}).get("type_degats") or "")) for k in STORM)
        return lvl // 2 if lvl and hot and int(spell.get("niveau") or 0) >= 1 else 0

    def after_spell_cast(self, spell: dict, slot_level: int) -> None:
        super().after_spell_cast(spell, slot_level)
        lvl = int(spell.get("niveau") or 0)
        if lvl >= 1 and self.origin("cosmique") and self.cosmic_phase() == "Lunaire":
            self.etat["alignement"] = max(lvl, int(slot_level or 0))
        if self.origin("cosmique") and self.cosmic_phase() == "Solaire":
            self._solar(str(spell.get("type_degats") or ""))

    def _solar(self, kinds: str) -> None:
        """Phase solaire : le type du dernier sort de feu ou radiant, pour les 1d4 dégâts en plus."""
        kind = next((k for k in ("radiant", "feu") if k in norm(kinds)), "")
        if kind:
            self.etat["solaire"] = kind

    def new_round(self) -> list[str]:
        for k in ("solaire", "alignement", "phenomene_soin"):   # ils suivent un sort ou une action de ce tour-là
            self.etat.pop(k, None)
        return super().new_round()

    def reaper(self, spell: dict, level: int = 0) -> bool:
        """Feu lunaire (Sorcellerie lunaire) : Flamme sacrée peut viser deux créatures à 1,50 m l'une de l'autre."""
        return super().reaper(spell, level) or bool(self.origin("lunaire")) and norm(spell.get("nom") or "").startswith("flamme sacree")

    def cast_spell(self, spell_name: str, *args, **kw) -> dict:
        out = super().cast_spell(spell_name, *args, **kw)
        paid, self._dark_paid = getattr(self, "_dark_paid", False), False
        if out.get("ok") and norm(spell_name).startswith("tenebres"):   # payées en points : il voit à travers celles-là
            self.etat.pop("tenebres_percees", None)
            if paid:
                self.etat["tenebres_percees"] = 1
        n = self.storm_heart(self.db.find_spell(spell_name) or {}) if out.get("ok") else 0
        if n:
            out["message"] += " Cœur de la tempête : {} dégâts de foudre ou de tonnerre aux créatures de votre choix à 3 m.".format(n)
        return out

    # ------------------------------------------------------------------ phases
    def cosmic_phase(self) -> str:
        return ((self.ch.options_classe or {}).get("phase_cosmique") or [""])[0]

    def lunar_phase(self) -> str:
        return next((k for k in LUNAR if k in self.ch.effets_actifs), "") if self.origin("lunaire") else ""

    def subclass_after_rest(self, long: bool) -> None:
        super().subclass_after_rest(long)
        self.etat.pop("alignement", None)
        if long:
            for k in ("lunaires", "phase_prise", "sang_pret", "soins_prets", "phenomene_offert", "solaire", "tenebres_percees"):
                self.etat.pop(k, None)
            if BASTION in self.ch.effets_actifs:
                self.remove_effect(BASTION)

    # ------------------------------------------------------------------ sang
    def bleed(self, n: int) -> str:
        """Dégâts que rien ne réduit : PV temporaires d'abord, puis PV."""
        ch, before = self.ch, self.ch.pv_actuels if self.ch.pv_actuels >= 0 else self.hp_max()
        soaked = min(int(ch.pv_temporaires or 0), n)
        ch.pv_temporaires -= soaked
        ch.pv_actuels = max(0, before - (n - soaked))
        if ch.pv_actuels == 0:
            self.etat["chute"] = {"degats": n}
            for k in ("inconscient", "a_terre"):
                self.add_effect(k)
        return "vous subissez {} dégâts nécrotiques, que rien ne réduit".format(n)

    def _blood_ready(self) -> bool:
        return bool(self.etat.get("sang_pret")) and bool(self.origin("lignee du sang", 6)) and \
            self.resource_used(BLOOD) < self.prof

    def _with_blood(self, fn):
        """`fn` dépense des points pour une métamagie : 2 au plus sont payés par 1d6 dégâts nécrotiques chacun."""
        if getattr(self, "_blood_open", False) or not self._blood_ready():
            return fn(), ""
        used = self.resource_used("sorcellerie")
        low = max(0, used - BLOOD_MAX)                    # même sans point, le sang peut suffire
        self._blood_open = True
        self.set_resource_used("sorcellerie", low)
        try:
            out = fn()
        finally:
            self._blood_open = False
            cost = max(0, self.resource_used("sorcellerie") - low)
            paid = min(BLOOD_MAX, cost)
            self.set_resource_used("sorcellerie", used + cost - paid)
        if not paid:
            return out, ""
        self.etat.pop("sang_pret", None)
        self.set_resource_used(BLOOD, self.resource_used(BLOOD) + 1)
        return out, "Métamagie sanguine : {} point{} payé{} de votre sang, {}".format(
            paid, "s" * (paid > 1), "s" * (paid > 1), self.bleed(sum(random.randint(1, 6) for _ in range(paid))))

    def arm_metamagic(self, kind: str, extra="") -> str:
        if getattr(self, "_blood_open", False) or not self._blood_ready():
            return super().arm_metamagic(kind, extra)
        used = self.resource_used("sorcellerie")          # rien n'est dépensé : seule la limite change
        self.set_resource_used("sorcellerie", max(0, used - BLOOD_MAX))
        try:
            return super().arm_metamagic(kind, extra)
        finally:
            self.set_resource_used("sorcellerie", used)

    def begin_metamagic(self, spell: dict, level: int = 0, zone: bool = False) -> list[str]:
        before = self.resource_used("sorcellerie")
        out, blood = self._with_blood(lambda: super(EnsorceleurMixin, self).begin_metamagic(spell, level, zone))
        if blood:
            out.append("🩸 {}.".format(blood))
        spent, phase = self.resource_used("sorcellerie") - before, self.lunar_phase()
        if spent > 0 and phase and self.origin("lunaire", 6) and norm(spell.get("ecole") or "").startswith(LUNAR[phase][1]) and \
                self.resource_used("cap:faveurs_lunaires") < self.prof:
            self.set_resource_used("cap:faveurs_lunaires", self.resource_used("cap:faveurs_lunaires") + 1)
            self._spend_sorcery(-1)
            out.append("🌗 Faveurs lunaires ({}) : 1 point de sorcellerie rendu.".format(LUNAR[phase][0].lower()))
        return out

    # ------------------------------------------------------------------ tuiles
    def _state_tile(self, a: dict) -> dict:
        a = super()._state_tile(a)
        aid = a.get("id", "")
        if aid == PSIONIC:
            a = dict(a, cout={"ressource": "sorcellerie", "n": max(1, int(getattr(self, "psi_cost", 0) or 1))})
        elif aid == "cap:saut_stellaire":
            a = dict(a, choix="forme", options_effet=[{"nom": n, "effet": "", "description": text} for n, text in (
                ("Solaire", "Lumière ; +1d4 à un sort de feu ou radiant, une fois par tour."),
                ("Lunaire", "PV temporaires à une créature à 9 m quand vous lancez un sort."),
                ("Vide", "Téléportation de 3 m après un sort (action bonus).")) if n != self.cosmic_phase()])
        elif aid == "cap:croissance_decroissance":
            a = dict(a, choix="forme", exclut=list(LUNAR), options_effet=[
                {"nom": n, "effet": k, "description": "Écoles : " + ", ".join(schools).replace("necro", "nécro")}
                for k, (n, schools) in LUNAR.items() if k not in self.ch.effets_actifs])
        elif aid in PHENOMENA and self.etat.get("phenomene_offert") and self.per_turn_used("cap:croissance_decroissance"):
            a = dict(a, type="Gratuit")                   # dans la même action bonus que le changement de phase
        elif aid == "cap:revelation_chair" and self.per_turn_used(aid):
            a = dict(a, type="Gratuit")                   # un avantage par point, dans la même action bonus
        elif aid == "cap:supernova":
            a = dict(a, choix="forme", options_effet=[{"nom": "Radiants", "effet": "", "description": "8d6 dégâts radiants."},
                                                      {"nom": "Force", "effet": "", "description": "8d6 dégâts de force."}])
        elif aid == "cap:phase_solaire":
            a = dict(a, type_degats=self.etat.get("solaire") or "feu")
        elif aid == "cap:phase_lunaire_cosmique":
            a = dict(a, degats="1d4+{}".format(max(1, int(self.etat.get("alignement") or 1))))
        return a

    def class_action_state(self, a: dict, slot_level: int = 0) -> dict:
        meta = "sang" if kind_of(a.get("id", "")) and not getattr(self, "_blood_open", False) and self._blood_ready() else ""
        used = self.resource_used("sorcellerie") if meta else 0
        if meta:
            self.set_resource_used("sorcellerie", max(0, used - BLOOD_MAX))
        try:
            return super().class_action_state(a, slot_level)
        finally:
            if meta:
                self.set_resource_used("sorcellerie", used)

    def _class_actions(self) -> list[dict]:
        out = super()._class_actions()
        if not self.class_level("Ensorceleur"):
            return out
        no = lambda a, why: a.update(disponible=False, raison=why)
        keep = []
        for a in out:
            aid = a["id"]
            if aid == "cap:phenomene_pleine_soin" and not self.etat.get("phenomene_soin"):
                continue
            keep.append(a)
            if aid == BLOOD:
                a.update(actif=bool(self.etat.get("sang_pret")), disponible=self.resource_used(BLOOD) < self.prof)
                if not a["disponible"]:
                    a["raison"] = "Déjà utilisée {} fois : récupération au repos long.".format(self.prof)
            elif aid == "cap:soins_ameliores":
                a["actif"] = bool(self.etat.get("soins_prets"))
            elif not a.get("disponible"):
                continue
            elif aid == "cap:force_tombe":
                why = (self.etat.get("chute") or {}).get("interdit")
                if why and self.at_zero():
                    no(a, "Sans effet contre {}.".format(why))
            elif aid == "cap:retablissement_celeste":
                now = self.ch.pv_actuels if self.ch.pv_actuels >= 0 else self.hp_max()
                if 2 * now >= self.hp_max():
                    no(a, "Seulement sous la moitié de vos PV maximum.")
            elif aid == "cap:phase_lunaire_cosmique" and not self.etat.get("alignement"):
                no(a, "Juste après un sort de niveau 1 ou plus.")
            elif aid == "cap:phase_solaire" and not self.etat.get("solaire"):
                no(a, "Juste après un sort de feu ou radiant.")
            elif aid in PHASE_TILES and self.sheet_edition != 2024 and self.etat.get("phase_prise") and self.lunar_phase():
                no(a, "Phase choisie jusqu'au repos long" + (" : tuile « Croissance et décroissance » pour en changer."
                                                             if self.origin("lunaire", 6) else "."))
            elif aid == "cap:sort_lunaire" and not self.lunar_phase():
                no(a, "Choisissez d'abord votre phase lunaire.")
            elif aid in (PSIONIC, "cap:sort_lunaire") and not a.get("sorts_libres"):
                no(a, "Sort de cette phase déjà lancé : récupération au repos long." if aid == "cap:sort_lunaire" else "Aucun sort psionique.")
        return keep

    def use_turn_action(self, tile_id: str, count: int = 0, acts=None) -> dict:
        spell = getattr(self, "tile_choice", "") or ""
        if tile_id == "classe:" + PSIONIC and spell:      # autant de points que le niveau du sort
            self.psi_cost, acts = int((self.db.find_spell(spell) or {}).get("niveau") or 1), None
        try:
            res = super().use_turn_action(tile_id, count, acts)
        finally:
            self.psi_cost = 0
        self._dark_paid = bool(res.get("ok") and tile_id == "classe:" + DARKNESS)
        if res.get("ok") and tile_id == "classe:cap:sort_lunaire" and res.get("sort_classe"):
            self.etat["lunaires"] = [*(self.etat.get("lunaires") or []), res["sort_classe"]]
        return res

    def use_class_action(self, action_id: str, slot_level: int = 0, choice: str = "") -> dict:
        done = lambda text: {"ok": True, "message": text, "attaque": None, "degats": None, "soin": False, "lancer_maintenant": False}
        no = lambda text: dict(done(text), ok=False)
        if kind_of(action_id):
            res, blood = self._with_blood(lambda: super(EnsorceleurMixin, self).use_class_action(action_id, slot_level, choice))
            if blood:
                res["message"] = "{} {}.".format(res["message"], blood)
            return res
        if action_id == BLOOD or action_id == "cap:soins_ameliores":
            a = next((x for x in self.class_actions() if x["id"] == action_id), None)
            key = "sang_pret" if action_id == BLOOD else "soins_prets"
            if a is None:
                return no("Action indisponible.")
            if self.etat.pop(key, None):
                return done("{} : rangé, rien n'est dépensé.".format(a["nom"]))
            if not a["disponible"]:
                return no("{} : {}".format(a["nom"], a["raison"]))
            self.etat[key] = 1
            return done("Métamagie sanguine : prête. Votre prochaine métamagie coûte jusqu'à 2 points de moins, contre 1d6 dégâts "
                        "nécrotiques par point." if action_id == BLOOD else
                        "Soins améliorés : prêts. Au prochain sort de soins, les dés faibles seront relancés contre 1 point de sorcellerie.")
        options = {"cap:saut_stellaire": 1, "cap:croissance_decroissance": 1}
        if action_id in options:
            a = next((x for x in self.class_actions() if x["id"] == action_id), None) or {}
            if a.get("disponible") and choice not in [o["nom"] for o in a.get("options_effet") or []]:
                return no("Choisissez d'abord la nouvelle phase.")
        res = super().use_class_action(action_id, slot_level, choice)
        if not res.get("ok"):
            return res
        if action_id == "cap:sacrifice_vital" and res.get("degats") is not None:
            n = D.roll_damage(res["degats"]).total
            res.update(degats=None, message="{} {}.".format(res["message"], self.bleed(n).capitalize()))
            if self.ch.concentration and self.ch.pv_actuels > 0:
                res["message"] += " JS de Constitution DD {} pour garder votre concentration.".format(self.concentration_dc(n))
            elif self.ch.concentration:
                self.break_concentration()
        elif action_id == "cap:saut_stellaire":
            self.ch.options_classe = dict(self.ch.options_classe or {}, phase_cosmique=[choice])
            self.etat.pop("alignement", None)
            res["message"] += " Nouvelle phase : {}.".format(choice.lower())
        elif action_id == "cap:croissance_decroissance":
            self.mark_per_turn(action_id)
            self.etat["phase_prise"] = 1
            if self.origin("lunaire", 18):
                self.etat["phenomene_offert"] = 1
                res["message"] += " Vous pouvez utiliser tout de suite le phénomène de cette phase, sans autre action."
        elif action_id in PHASE_TILES:
            self.etat["phase_prise"] = 1
        elif action_id in PHENOMENA:
            self.etat.pop("phenomene_offert", None)
            if action_id == "cap:phenomene_pleine":       # les soins sont pour une créature choisie : tuile à part
                self.etat["phenomene_soin"] = 1
        elif action_id == "cap:phenomene_pleine_soin":
            self.etat.pop("phenomene_soin", None)
        elif action_id == "cap:revelation_chair":
            self.mark_per_turn(action_id)
        elif action_id == "cap:supernova" and res.get("degats") is not None:
            res["degats"].damage_type = "force" if norm(choice) == "force" else "radiant"
        elif action_id == "cap:phase_lunaire_cosmique":
            self.etat.pop("alignement", None)
        elif action_id == "cap:phase_solaire":
            self.etat.pop("solaire", None)
        return res

    # ------------------------------------------------------------------ Soins améliorés
    def healing_reroll(self) -> bool:
        """Au jet d'un sort de soins : vrai si les dés faibles peuvent être relancés (rien n'est encore payé)."""
        return bool(self.etat.get("soins_prets")) and bool(self.origin("ame divine", 6)) and self.sorcery_points()[0] >= 1 and \
            not self.incapacitated()

    def pay_healing_reroll(self) -> None:
        self.etat.pop("soins_prets", None)
        self._spend_sorcery(1)

    # ------------------------------------------------------------------ dégâts subis
    def take_damage(self, amount: int, dtype: str = "", magical: bool = False) -> str:
        crit, self.hit_crit = self.hit_crit, False
        out = super().take_damage(amount, dtype, magical)
        fall = self.etat.get("chute")
        if self.ch.pv_actuels == 0 and isinstance(fall, dict) and "interdit" not in fall:
            why = "un coup critique" if crit else "des dégâts radiants" if norm(dtype or "").startswith("radiant") else ""
            if why:
                self.etat["chute"] = dict(fall, interdit=why)
        return out

    def bastion_dice(self) -> int:
        """d8 de protection qui restent à cette créature (Bastion de la loi)."""
        return self.buff_power(BASTION) if BASTION in self.ch.effets_actifs else 0

    def defense_options(self, stage: str, total: int = 0, melee=None) -> list[dict]:
        out = super().defense_options(stage, total, melee)
        n = self.bastion_dice() if stage != "attaque" else 0
        return [{"key": "bastion:{}".format(k), "label": "Bastion de la loi : {}d8 en moins aux dégâts (il reste {} dé{})".format(
            k, n, "s" * (n > 1)), "effet": "reduction", "valeur": "{}d8".format(k), "cout": "sans réaction", "bastion": k}
            for k in range(1, n + 1)] + out

    def use_defense(self, option: dict, rng=None) -> dict:
        if not option.get("bastion"):
            return super().use_defense(option, rng)
        k, left = int(option["bastion"]), self.bastion_dice()
        res = {"ok": True, "message": "", "ca": 0, "malus": 0, "moitie": False, "reduction": 0, "desavantage": False, "rate": False,
               "normal": False, "relance": False}
        if k > left:
            return dict(res, ok=False, message="Bastion de la loi : il ne reste que {} dé(s).".format(left))
        n = self._roll_formula("{}d8".format(k), rng or random)
        if k == left:
            self.remove_effect(BASTION)
        else:
            self.ch.etat_classe.setdefault("sort_force", {})[BASTION] = left - k
        return dict(res, reduction=n, message="Bastion de la loi : dégâts réduits de {} ({}d8), {} dé(s) restant(s).".format(n, k, left - k))
