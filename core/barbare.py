"""
Barbare (v82) — audit des sous-classes jusqu'au niveau 20 (règles 2014), logique pure mélangée à Engine, avant les autres
(les méthodes complètent celles des mixins suivants par `super()`).

Rage : `rage_gone` rassemble tout ce qui finit avec elle (épuisement de la Frénésie, PV temporaires de l'Armure de givre
éternel et de l'Abandon imprudent, arme imprégnée, arme naturelle choisie, aura offerte à l'entrée en rage…).
État gardé dans `etat["rage"]` : {pvt, pvt_src, forme, fendoir, aura, obstine}.
"""
from __future__ import annotations

from .rules import norm

BEAR_2014 = ["acide", "contondant", "feu", "force", "foudre", "froid", "nécrotique", "perforant", "poison", "radiant",
             "tonnerre", "tranchant"]
AURAS = ("cap:aura_desert", "cap:aura_mer", "cap:aura_toundra")
STORM_RESIST = {"cap:aura_desert": "feu", "cap:aura_mer": "foudre", "cap:aura_toundra": "froid"}
BEAST = {"cap:morsure_bete": "morsure", "cap:griffes_bete": "griffes", "cap:queue_bete": "queue",
         "cap:queue_parade": "queue"}
FENDOIR = ["acide", "feu", "foudre", "froid", "tonnerre"]
TOTEM_RITUALS = [(3, "Chercheur spirituel", ("Sens animal", "Communication avec les animaux")),
                 (10, "Marcheur spirituel", ("Communion avec la nature",))]
SPIKED = "Armure à pointes"


class BarbareMixin:
    """Mélangé à Engine, en premier."""

    rage_end_message = ""

    def barb(self, frag: str, lvl: int = 3) -> int:
        """Niveau de barbare si la sous-classe (règles 2014) porte `frag` et que l'aptitude de niveau `lvl` est acquise."""
        n = self._sub_level("Barbare", frag) if self.sheet_edition != 2024 else 0
        return n if n >= lvl else 0

    def raging(self) -> bool:
        return "rage" in self.ch.effets_actifs

    def full_rage(self) -> bool:
        """En rage avec ses avantages (pas en armure lourde)."""
        return self.raging() and not self.rage_heavy_armor()

    def rage_state(self) -> dict:
        return self.etat.get("rage") or {} if self.raging() else {}

    def _rage_set(self, **kw) -> None:
        self.etat["rage"] = dict(self.etat.get("rage") or {}, **kw)

    # ------------------------------------------------------------------ début et fin de la rage
    def on_rage_start(self) -> str:
        self.etat.pop("rage", None)
        before = self.ch.pv_temporaires
        out = [super().on_rage_start()]
        if self.barb("colosse des glaces") and self.ch.pv_temporaires > before:
            self._rage_set(pvt=self.ch.pv_temporaires, pvt_src="givre")
        if self.barb("tempetes"):
            self._rage_set(aura=1)
            out.append("Aura des tempêtes : activez-la gratuitement ce tour-ci")
        if self.barb("voie du geant"):
            out.append("Stature de géant : taille G, allonge +{}".format("3 m" if self.barb("voie du geant", 14) else "1,50 m"))
        return " — ".join(x for x in out if x)

    def rage_gone(self) -> str:
        """La rage vient de finir : ce qui finit avec elle. Renvoie le message."""
        st, out = self.etat.pop("rage", None) or {}, []
        if st.get("pvt") and 0 < self.ch.pv_temporaires <= int(st["pvt"]):
            self.ch.pv_temporaires = 0
            out.append("les PV temporaires de la rage disparaissent")
        if "fendoir_elementaire" in self.ch.effets_actifs:
            self.ch.effets_actifs = [k for k in self.ch.effets_actifs if k != "fendoir_elementaire"]
        if "frenesie" in self.ch.effets_actifs:           # 2014 : un niveau d'épuisement
            self.ch.effets_actifs = [k for k in self.ch.effets_actifs if k != "frenesie"]
            if self.sheet_edition == 2014:
                out.append(self.gain_exhaustion("Frénésie"))
        self.rage_end_message = " ".join(x if x.endswith(".") else x[0].upper() + x[1:] + "." for x in out if x)
        return self.rage_end_message

    def remove_effect(self, key: str) -> None:
        had = key == "rage" and self.raging()
        super().remove_effect(key)
        if had:
            self.rage_gone()

    def purge_after_rest(self, long_rest: bool) -> list[str]:
        had = self.raging()
        frenzy = had and "frenesie" in self.ch.effets_actifs
        gone = super().purge_after_rest(long_rest)
        if had and not self.raging():
            if frenzy and not long_rest:                 # un repos long en retire de toute façon un
                self.ch.effets_actifs.append("frenesie")
            self.rage_gone()
        return gone

    def clear_temporary_effects(self) -> int:
        self.etat.pop("rage", None)
        return super().clear_temporary_effects()

    # ------------------------------------------------------------------ modificateurs
    def class_modifiers(self) -> list[tuple[str, dict]]:
        out = super().class_modifiers()
        if self.full_rage() and self.barb("ours"):
            out.append(("Esprit totem : Ours (en rage)", {"resistances": list(BEAR_2014)}))
        return out

    def rage_giant(self) -> int:
        """Stature de géant : mètres d'allonge en plus × 10 (0 hors de la rage) : 15 ou 30."""
        return 0 if not self.raging() or not self.barb("voie du geant") else 30 if self.barb("voie du geant", 14) else 15

    def natural_reckless(self) -> list[str]:
        return ["Attaque téméraire"] if self.reckless_advantage("Force", True) else []

    # ------------------------------------------------------------------ PV temporaires liés à la rage
    def frost_armor(self) -> bool:
        """Armure de givre éternel : ses PV temporaires tiennent encore (Riposte de givre)."""
        st = self.rage_state()
        return st.get("pvt_src") == "givre" and 0 < self.ch.pv_temporaires <= int(st.get("pvt") or 0)

    def reckless_vigor(self) -> str:
        """Abandon imprudent (Fou de guerre 6) : PV temporaires égaux au modificateur de Constitution."""
        if not self.full_rage() or not self.barb("fou de guerre", 6):
            return ""
        n = max(1, self.mod("Constitution"))
        if self.ch.pv_temporaires >= n:
            return ""
        self.apply_temp_hp(n)
        self._rage_set(pvt=n, pvt_src="abandon")
        return "Abandon imprudent : {} PV temporaires".format(n)

    def spiked_armor(self) -> bool:
        return "pointes" in norm(self.ch.armure.get("nom", ""))

    def melee_retaliation(self) -> list[tuple[str, str, str]]:
        out = super().melee_retaliation()
        if not self.spiked_armor():
            out = [r for r in out if r[0] != "Représailles hérissées"]
        if self.frost_armor():
            out.append(("Riposte de givre", "1d4", "froid"))
        return out

    # ------------------------------------------------------------------ Géant : arme imprégnée, lancers
    def fendoir_type(self, slot=None) -> str:
        """Type de l'arme imprégnée (Fendoir élémentaire) si `slot` est l'arme tenue en main principale."""
        if "fendoir_elementaire" not in self.ch.effets_actifs:
            return ""
        main = self.ch.armes_cac[0] if self.ch.armes_cac else None
        if slot is not None and not (main and main.get("nom") and slot.get("nom") == main.get("nom")
                                     and (slot.get("objet") or "") == (main.get("objet") or "")):
            return ""
        return str(self.rage_state().get("fendoir") or "feu")

    def _comes_back(self, slot) -> str:
        nom = (slot or {}).get("nom", "")
        if nom and nom != "Mains nues" and (self.db.weapons.get(nom) or {}).get("type") == "cac":
            if self.fendoir_type(slot):
                return "Fendoir élémentaire"
            if self.barbarian_surge() == 8:
                return "Accès sauvage : à la fin du tour"
        return ""

    def slot_ranges(self, slot):
        rng = super().slot_ranges(slot)
        return rng if rng[0] > 0 or not self._comes_back(slot) else (6.0, 18.0)

    def returns_to_hand(self, slot) -> str:
        return super().returns_to_hand(slot) or self._comes_back(slot)

    def damage_riders(self, slot):
        always, cond = super().damage_riders(slot)
        kind = self.fendoir_type(slot)
        if kind:
            always = always + [("Fendoir élémentaire ({})".format(kind), "2d6" if self.barb("voie du geant", 14) else "1d6")]
        return always, cond

    def thrown_damage_terms(self, slot: dict) -> list[tuple[str, int]]:
        out = super().thrown_damage_terms(slot)           # Lancer écrasant : la rage vaut aussi pour une arme lancée
        return [t for t in out if not t[0].startswith("Rage")] if self.barb("voie du geant") else out

    # ------------------------------------------------------------------ sorts rituels des totems
    def totem_rituals(self) -> list[dict]:
        out = []
        for lvl, src, names in TOTEM_RITUALS:
            if not self.barb("totemique", lvl):
                continue
            for n in names:
                sp = self.db.find_spell(n)
                if sp:
                    out.append({"nom": sp["nom"], "niveau": sp["niveau"], "usage": "Rituel uniquement (+10 minutes)",
                                "source": src, "sort": sp, "categorie": "Voie totémique", "emplacement": False, "limite": "",
                                "cle": "", "rituel_seul": True, "classe": "Barbare", "carac": "Sagesse"})
        return out

    # ------------------------------------------------------------------ tuiles
    def class_tile_actions(self) -> list[dict]:
        out = super().class_tile_actions()
        if self.sheet_edition == 2024 or not self.class_level("Barbare"):
            return out
        free = self.rage_state().get("aura") and not self.per_turn_used("aura_tempete")
        for a in out:
            if a["id"] in AURAS and free:
                a.update(type="Gratuit", description="Vous venez d'entrer en rage : activation gratuite. " + a["description"])
            elif a["id"] == "cap:fendoir_elementaire":
                a.update(choix="forme", effet="fendoir_elementaire", jet="aucun", options_effet=[
                    {"nom": t.capitalize(), "effet": "fendoir_elementaire", "description": "Dégâts de l'arme : {}, +{} {}.".format(
                        t, a["degats"], t)} for t in FENDOIR])
        return out

    def class_action_state(self, a: dict, slot_level: int = 0) -> dict:
        st = super().class_action_state(a, slot_level)
        if not st["disponible"] or st.get("actif") or a.get("classe") != "Barbare" or self.sheet_edition == 2024:
            return st
        aid, rage, why = a["id"], self.rage_state(), ""
        if aid in BEAST and rage.get("forme") and rage["forme"] != BEAST[aid]:
            why = "Arme naturelle choisie pour cette rage : {}.".format(rage["forme"])
        elif aid == "cap:pointes_armure" and not self.spiked_armor():
            why = "Il faut porter une armure à pointes."
        elif aid == "cap:obstination_fanatique" and rage.get("obstine"):
            why = "Déjà utilisée pendant cette rage."
        elif aid in AURAS and self.per_turn_used("aura_tempete"):
            why = "Aura déjà activée ce tour."
        return dict(st, disponible=False, raison=why) if why else st

    def use_class_action(self, aid: str, *args, **kw) -> dict:
        choice = kw.get("choice") or next((x for x in args if isinstance(x, str)), "")
        self.rage_end_message = ""
        out = super().use_class_action(aid, *args, **kw)
        if not out.get("ok") or not self.class_level("Barbare"):
            return out
        extra = ""
        if aid == "rage" and self.rage_end_message and not self.raging():
            extra = self.rage_end_message
        elif aid in BEAST and self.raging():
            self._rage_set(forme=BEAST[aid])
            if aid == "cap:morsure_bete" and self.bite_heal() and not getattr(self, "bite_auto", False):
                extra = "Si la morsure touche, regagnez {} PV.".format(self.bite_heal())
            if aid == "cap:griffes_bete":
                self.mark_per_turn("griffes_bete")
        elif aid == "cap:frenesie" and self.sheet_edition == 2014 and "frenesie" not in self.ch.effets_actifs:
            self.add_effect("frenesie")
            extra = "Rage frénétique : un niveau d'épuisement à la fin de la rage."
        elif aid == "cap:obstination_fanatique":
            self._rage_set(obstine=1)
        elif aid in AURAS:
            self.mark_per_turn("aura_tempete")
            self._rage_set(aura=0)
        elif aid == "cap:fendoir_elementaire":
            kind = norm(choice) if norm(choice) in FENDOIR else "feu"
            self._rage_set(fendoir=kind)
            extra = "Votre arme inflige des dégâts de type {} et peut être lancée (6 / 18 m).".format(kind)
        elif aid == "attaque_temeraire":
            extra = self.reckless_vigor()
        if extra:
            out["message"] = "{} {}".format(out.get("message", ""), extra if extra.endswith(".") else extra + ".").strip()
        return out

    def attacks_per_action(self) -> int:
        n = super().attacks_per_action()                  # griffes : une attaque de griffes en plus, une fois par tour
        return n + 1 if "griffes_bete" in (self.ch.tour_utilises or []) and self.raging() else n

    def bite_heal(self) -> int:
        """Forme de la bête, morsure : PV regagnés au toucher sous la moitié des PV (une fois par tour)."""
        if not self.raging() or not self.barb("voie de la bete") or self.per_turn_used("morsure_soin") or self.at_zero():
            return 0
        return self.prof if 0 < self.ch.pv_actuels < self.hp_max() / 2 else 0

    def new_round(self) -> list[str]:
        if (self.etat.get("rage") or {}).get("aura"):     # l'aura n'était offerte que le tour de l'entrée en rage
            self._rage_set(aura=0)
        return super().new_round()
