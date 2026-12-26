"""v91 — audit des dix archétypes du rôdeur jusqu'au niveau 20 (règles 2014) : ce qui n'avait qu'un texte.

- Chasseur : Dérobade ; Maître des bêtes : commander le compagnon du Manuel des joueurs coûte l'action (une attaque reste
  au rôdeur dès le niveau 5) ; Traqueur des ténèbres : premier tour (+3 m, attaque de plus), Rafale, Esquive des ombres ;
- Arpenteur : Guerrier planaire au prochain coup, troisième attaque, Défense spectrale ;
- Tueur de monstres : Proie du tueur au toucher, Défense surnaturelle, Contre-attaque ; Nuées : les trois effets de l'essaim ;
- Traqueur de sang : saignement, dé de vie rendu, saut écarlate ; Pièges : dégâts du niveau 11, réarmement ;
- Drake : résistance à son essence, Frappe infusée.
Ce qui touche une autre créature est appliqué par le site (web/archetypes.py)."""
from __future__ import annotations

from .rules import norm

PLANAR, PREY, SWARM, INFUSED = "planaire", "proie_tueur", "essaim", "frappe_infusee"
BLADE = "cap:lame_sanguine"
# aptitudes « réaction » qui ont leur propre tuile : pas une seconde fois sous le nom de l'aptitude
OWN_TILE = {norm(x) for x in ("Proie du chasseur", "Défense de chasseur supérieure", "Némésis des mages", "Adaptation du terrain",
                              "Lien parfait", "Esquive des ombres", "Défense spectrale", "Contre-attaque du tueur", "Frayeur prédatrice",
                              "Torsion envoûtante", "Dispersion de l'essaim")}


class RodeurMixin:
    """Mélangé à Engine, en premier."""

    tracks_misses = False                                # le site note les ratés et les cibles ; l'exe se fie au joueur

    def conclave(self, frag: str, lvl: int = 3) -> int:
        """Niveau de rôdeur si l'archétype porte `frag` (règles 2014) et que l'aptitude de niveau `lvl` est acquise, sinon 0."""
        if self.sheet_edition == 2024 or not self.class_level("Rôdeur"):
            return 0
        n = self._sub_level("Rôdeur", frag)
        return n if n >= lvl else 0

    def first_turn(self) -> bool:
        return self.in_combat() and int((self.ch.combat_etat or {}).get("rounds", 0)) <= 1

    def class_speed_bonus(self, armor_category: str) -> float:
        more = 3.0 if self.conclave("traqueur des tenebres") and self.first_turn() and (self.ch.combat_etat or {}).get("rounds") else 0.0
        return super().class_speed_bonus(armor_category) + more

    def evasion_note(self) -> str:
        if self.conclave("chasseur", 15) and "Dérobade" in ((self.ch.options_classe or {}).get("chasseur_defense") or []):
            return "Dérobade : contre un effet à demi-dégâts, réussite = aucun dégât, échec = moitié des dégâts"
        return super().evasion_note()

    # ------------------------------------------------------------------ drake
    def drake(self) -> dict:
        """Drake compagnon présent (instance de la ménagerie), {} sinon."""
        return next((m for m in self.ch.menagerie if m.get("id") == "compagnon_drake" and m.get("statut", "Actif") == "Actif"
                     and int(m.get("pv") if m.get("pv") is not None else 1) > 0), {}) if self.conclave("drake") else {}

    def subclass_modifiers(self) -> list:
        out = list(super().subclass_modifiers())
        kind = self.drake().get("choix") if self.conclave("drake", 7) else ""
        return out + ([("Lien du croc et de l'écaille", {"resistances": [kind.lower()]})] if kind else [])

    def entity_sheet(self, inst: dict) -> dict:
        sh = super().entity_sheet(inst)
        if inst.get("id") == "compagnon_drake" and inst.get("choix"):
            sh["entite"] = dict(sh["entite"], damage_immunities=[inst["choix"]])
            if self.class_level("Rôdeur") >= 7:
                sh["vitesses"] = dict(sh["vitesses"], Vol="12m")
        return sh

    # ------------------------------------------------------------------ tuiles
    def _class_actions(self) -> list[dict]:
        out = super()._class_actions()
        if self._beast_master_2014() and self.ranger_companion_2014() and self.ranger_companion_2014() not in self.PRIMAL_2024.values():
            for a in out:                                 # Manuel des joueurs : par votre action ; Tasha : action bonus
                if a["id"] == "cap:ordre_compagnon":
                    a["type"] = "Action"
                    a["description"] = "Votre compagnon effectue l'action Attaquer, Foncer, Se désengager, Esquiver ou Aider." + (
                        " S'il attaque, il vous reste une attaque d'arme à faire vous-même." if self.class_level("Rôdeur") >= 5 else "")
        return out

    def _ranger_blocked(self, aid: str) -> str:
        """Pourquoi cette tuile n'est pas possible maintenant, "" sinon."""
        e = self.etat
        hits = int(self.ch.tour_attaques or 0)
        if aid == "cap:embuscade_terrible" and self.in_combat():
            if not self.first_turn():
                return "Seulement au premier tour du combat."
            return "" if hits else "Faites d'abord l'action Attaquer : cette attaque s'y ajoute."
        if aid == "cap:rafale_traqueur" and self.in_combat() and not (e.get("rate_arme") or not self.tracks_misses and hits):
            return "Juste après une attaque d'arme ratée."
        if aid == "cap:frappe_distance" and self.in_combat() and self.ch.tour_action and not hits:
            return "Avant une attaque de l'action Attaquer."
        if aid == "cap:troisieme_frappe" and self.in_combat():
            seen = len(e.get("cibles") or []) if self.tracks_misses and e.get("cibles") else hits
            if seen < 2 or hits < 2:
                return "Après avoir attaqué deux créatures différentes avec cette action."
        if aid == "cap:contre_attaque_tueur" and not e.get(PREY):
            return "Désignez d'abord une Proie du tueur."
        if aid == "cap:saut_ecarlate" and "predateur_ecarlate" not in self.ch.effets_actifs:
            return "Pendant la Forme du prédateur écarlate."
        if aid in ("cap:resistance_reflexe", "cap:ordre_drake") and not self.drake():
            return "Votre drake n'est pas là : invoquez-le d'abord."
        if aid == "cap:essaim_pas" and not e.get("essaim_pas"):
            return "Quand vous touchez, choisissez « l'essaim vous déplace »."
        return ""

    def class_action_state(self, a: dict, slot_level: int = 0) -> dict:
        out = super().class_action_state(a, slot_level)
        why = self._ranger_blocked(a.get("id") or "") if out.get("disponible") and self.conclave("") else ""
        if why:
            out.update(disponible=False, raison=why)
        return out

    def use_class_action(self, action_id: str, slot_level: int = 0, choice: str = "") -> dict:
        fresh = not self.ch.tour_action
        res = super().use_class_action(action_id, slot_level, choice)
        if not res.get("ok") or not self.conclave(""):
            return res
        if action_id == "cap:guerrier_planaire":
            self.etat[PLANAR] = 1
            res.pop("degats", None)                       # les dés viennent quand l'attaque touche
        elif action_id == "cap:proie_tueur":
            self.etat[PREY] = 1
            res.pop("degats", None)
        elif action_id == "cap:rafale_traqueur":
            self.etat.pop("rate_arme", None)
        elif action_id == "cap:souffle_drake" and choice and res.get("degats") is not None:
            res["degats"].damage_type = choice.lower()
            res["degats"].kind = "degats"                  # sans type fixe, la tuile lançait un simple dé
        elif action_id == "cap:essaim_pas":
            self.etat.pop("essaim_pas", None)
            if self.conclave("nuees", 11):
                self.set_flourish(2)
        elif action_id == "cap:saut_ecarlate":
            self.ch.tour_deplacement = float(self.ch.tour_deplacement or 0) + 3.0
        elif action_id == "cap:ordre_compagnon" and fresh and self.in_combat() and self.class_level("Rôdeur") >= 5 and \
                self.ranger_companion_2014() not in self.PRIMAL_2024.values():
            self.ch.tour_action = True                    # il reste une attaque d'arme
            self.ch.tour_attaques = max(1, self.attacks_per_action() - 1)
        return res

    def reactions(self, *a, **k) -> list[dict]:
        out = super().reactions(*a, **k)
        return [r for r in out if not (r["cle"].startswith("apt:") and norm(r["nom"]) in OWN_TILE)] if self.conclave("") else out

    # ------------------------------------------------------------------ au toucher
    def note_miss(self, weapon: bool) -> None:
        """Le site : une attaque d'arme a raté (Rafale du traqueur)."""
        if weapon and self.conclave("traqueur des tenebres", 11) and not self.per_turn_used("cap:rafale_traqueur"):
            self.etat["rate_arme"] = 1

    def note_target(self, tid: str) -> None:
        """Le site : créature attaquée ce tour (troisième attaque de l'Arpenteur)."""
        if tid and self.conclave("horizon", 11):
            self.etat["cibles"] = list(dict.fromkeys(list(self.etat.get("cibles") or []) + [tid]))

    def _marked(self, mark: str):
        """La créature touchée porte-t-elle cette marque ? None : on ne sait pas (sans carte, ou personne ne la porte)."""
        return (getattr(self, "hit_marks", None) or {}).get(mark)

    def class_weapon_riders(self, slot: dict) -> tuple[list, list]:
        always, once = super().class_weapon_riders(slot)
        if self._marked("ennemi_favori") is False:        # une autre créature porte la marque
            once = [r for r in once if not r[0].startswith("Ennemi favori")]
        return always, once

    def on_hit_options(self, slot=None, riders=None, crit: bool = False, psy: bool = False) -> list[dict]:
        out = super().on_hit_options(slot, riders, crit, psy)
        if slot is None or not self.conclave(""):
            return out
        base = {"cout": "une fois par tour", "action": "", "niveau": 0, "coche": True}
        if self.etat.get(PLANAR) and self._marked("cible_planaire") is not False:
            out.append(dict(base, key=PLANAR, label="Guerrier planaire — tous les dégâts de ce coup deviennent de force", type="force",
                            dice="2d8" if self.conclave("horizon", 11) else "1d8", cout="déjà activé", convertit="force"))
        if self.etat.get(PREY) and self.conclave("tueur de monstres") and self._marked("proie") is not False and not self.per_turn_used(PREY):
            out.append(dict(base, key=PREY, label="Proie du tueur" + ("" if self._marked("proie") else " (si c'est la créature désignée)"),
                            dice="1d6", tour=PREY, coche=bool(self._marked("proie"))))
        drake = self.drake()
        if drake and not self.etat.get(INFUSED):
            out.append(dict(base, key=INFUSED, label="Frappe infusée — réaction de votre drake, s'il est à 9 m ou moins de vous",
                            dice="2d6" if self.conclave("drake", 15) else "1d6", type=str(drake.get("choix") or "").lower(),
                            cout="réaction du drake", coche=False))
        swarm = next((i for i, o in enumerate(out) if o["key"] == "cap:essaim"), None)
        if swarm is not None:
            out[swarm:swarm + 1] = self._swarm_options(out[swarm])
        return out

    def _swarm_options(self, o: dict) -> list[dict]:
        dc, big = 8 + self.prof + self.mod("Sagesse"), self.conclave("nuees", 11)
        row = dict(o, groupe=SWARM, cout="une fois par tour", tour="touche:cap:essaim", action="")
        push = {"dd": dc, "carac": "Force", "succes": "", "echec": "repoussée de 4,50 m" + (" et à terre" if big else ""),
                "reussite": "reste sur place", "calcul": "8 + maîtrise + mod. de Sagesse", "source": "Essaim rassemblé"}
        none = {k: v for k, v in row.items() if k not in ("type",)}
        return [dict(row, key="cap:essaim", label="Essaim rassemblé — dégâts perforants", type="perforant"),
                dict(none, key="essaim:repousser", dice="", label="Essaim rassemblé — JS de Force DD {} ou {}".format(dc, push["echec"]), save=push),
                dict(none, key="essaim:pas", dice="", label="Essaim rassemblé — l'essaim vous déplace de 1,50 m" +
                     (", abri partiel (+2 CA) jusqu'à votre prochain tour" if big else ""))]

    def apply_on_hit(self, options: list[dict], chosen: list[str]) -> list[tuple[str, str]]:
        mine = [o["key"] for o in options if o.get("groupe") == SWARM and o["key"] in chosen]
        chosen = [k for k in chosen if k not in mine[1:]]    # un seul effet de l'essaim
        out = super().apply_on_hit(options, chosen)
        picked = {o["key"] for o in options if o["key"] in chosen}
        if PLANAR in picked:
            self.etat.pop(PLANAR, None)
        if INFUSED in picked:
            self.etat[INFUSED] = 1
        if "essaim:pas" in picked:
            self.etat["essaim_pas"] = 1
        return out

    def refund_blood(self) -> str:
        """Exécution vampirique : le dé de vie de la Lame sanguine est rendu (coup critique, ou créature saignante à 0 PV)."""
        if not self.conclave("traqueur de sang", 11):
            return ""
        for die, used in (self.ch.des_vie_utilises or {}).items():
            if int(used or 0) > 0:
                self.ch.des_vie_utilises[die] = int(used) - 1
                return "Exécution vampirique : votre dé de vie vous est rendu."
        return ""

    # ------------------------------------------------------------------ jets et tours
    def action_save(self, a: dict, choice: str = "", *x, **k):
        sv = super().action_save(a, choice, *x, **k)
        if sv and self.conclave("pieges", 11):
            more = {"cap:piege_explosif": "dégâts de feu complets et à terre",
                    "cap:piege_immobilisant": "entravée et dégâts perforants (action et test de Force contre le DD pour se libérer)",
                    "cap:piege_aveuglant": "aveuglée et assourdie jusqu'à la fin de son prochain tour"}.get(a.get("id") or "")
            sv = dict(sv, echec=more) if more else sv
        return sv

    def prey_die(self) -> bool:
        """Défense surnaturelle (Tueur de monstres 7) : 1d6 aux JS que votre proie vous impose."""
        return bool(self.conclave("tueur de monstres", 7))

    def new_round(self) -> list[str]:
        for k in (PLANAR, INFUSED, "rate_arme", "cibles", "essaim_pas"):
            self.etat.pop(k, None)
        return super().new_round()

    def end_turn(self) -> list[str]:
        for k in (PLANAR, "rate_arme", "cibles"):
            self.etat.pop(k, None)
        return super().end_turn()

    def subclass_after_rest(self, long: bool) -> None:
        self.etat.pop(PREY, None)
        return super().subclass_after_rest(long)
