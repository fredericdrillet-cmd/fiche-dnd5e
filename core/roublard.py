"""v92 — audit des onze archétypes du roublard jusqu'au niveau 20 (règles 2014) : ce qui n'avait qu'un texte.

- Attaque sournoise : une fois par tour, donc de nouveau possible avec une réaction pendant le tour d'un autre ;
- Visée stable : seulement sans s'être déplacé ; Assassin, Conspirateur, Pistoléro : outils et armes maîtrisés ;
- Éclaireur : Nature et Survie doublées, Frappe soudaine après l'action Attaquer, sur une autre cible pour la sournoise ;
- Fantôme : Marche spectrale et question à l'esprit payées d'une babiole ; Lame d'ombre : Pas des ombres, Frappe ténébreuse,
  Clone d'ombre, Exécution ténébreuse ; Pistoléro : arme enrayée, Rechargement éclair, Pluie de plomb.
Ce qui touche une autre créature est appliqué par le site (web/roublards.py)."""
from __future__ import annotations

import re

from .rules import norm

SNEAK, LEAP, HAIL, JAM, EXEC = "sournoise", "pas_ombres", "pluie", "enraye", "execution"
DARK = "tenebreuse"
SHOTS_FIRE = ("cap:rechargement_eclair", "cap:ricochet_acrobatique", "cap:pluie_plomb")
FIREARMS = ("pistolet", "mousquet", "fusil", "revolver", "tromblon", "arme a feu")
# aptitudes « réaction » qui ont leur propre tuile : pas une seconde fois sous le nom de l'aptitude
OWN_TILE = {norm(x) for x in ("Escarmoucheur & Survivaliste", "Bribes des défunts", "Clone d'ombre", "Rechargement éclair", "Redirection",
                              "Voleur de sort")}


def firearm(slot) -> bool:
    low = norm("{} {}".format((slot or {}).get("nom") or "", (slot or {}).get("modele") or ""))
    return any(x in low for x in FIREARMS)


class RoublardMixin:
    """Mélangé à Engine, en premier."""

    def archetype(self, frag: str, lvl: int = 3) -> int:
        """Niveau de roublard si l'archétype porte `frag` (règles 2014) et que l'aptitude de niveau `lvl` est acquise, sinon 0."""
        if self.sheet_edition == 2024 or not self.class_level("Roublard"):
            return 0
        n = self._sub_level("Roublard", frag)
        return n if n >= lvl else 0

    # ------------------------------------------------------------------ fiche
    def feat_skill_grants(self) -> tuple[set, set]:
        prof, exp = super().feat_skill_grants()
        both = {"Nature", "Survie"} if self.archetype("eclaireur") else set()   # Survivaliste
        return prof | both, exp | both

    def class_passive_speeds(self) -> dict:
        out = super().class_passive_speeds()
        if self.archetype("eclaireur", 9):               # Mobilité supérieure : escalade et nage aussi
            out.update({k: v + 3.0 for k, v in out.items() if k in ("nage", "escalade") and isinstance(v, (int, float))})
        return out

    def range_check(self, slot: dict, cases: int) -> dict:
        out = super().range_check(slot, cases)
        if firearm(slot) and self.archetype("pistolero", 9) and any("contact" in d for d in out["desavantage"]):
            out["desavantage"] = [d for d in out["desavantage"] if "contact" not in d]
            out["message"] = "; ".join(out["desavantage"] + ["Rechargement éclair : pas de désavantage au contact"])
        return out

    def situational_advantages(self) -> list[dict]:
        """Ce que la tuile, le premier round ou la carte applique déjà n'est pas redemandé avant chaque jet."""
        drop = {"Escroquerie polyvalente", "Maître de l'embuscade", "Bribes des défunts"}
        first = getattr(self, "opening", None) is None and int((self.ch.combat_etat or {}).get("rounds", 0) or 0) <= 1
        out = [o for o in super().situational_advantages() if o["source"].replace("’", "'") not in drop
               and (first or not o["source"].endswith("Assassinat"))]
        if self.archetype("lame d'ombre", 9):
            out.append({"cible": "competence", "competence": "Discrétion", "carac": "", "source": "Manteau d'obscurité",
                        "condition": "dans la pénombre ou l'obscurité"})
        return out

    def _apply_floors(self, spec, ab: str, kind: str, proficient: bool = False):
        out = super()._apply_floors(spec, ab, kind, proficient)
        if spec is not None and "Perspicacité" in str(spec.title or "") and int(spec.d20_min or 1) < 8 and self.archetype("enqueteur"):
            spec.d20_min, spec.floor_label = 8, "Détecteur de mensonges"
            spec.note = (spec.note + " — " if spec.note else "") + "Détecteur de mensonges : un d20 de 7 ou moins compte 8"
        return out

    def fire_ammo(self, slot: dict) -> str:
        if self.etat.get(HAIL):                           # Pluie de plomb : une seule munition pour tous les tirs
            if self.etat.get("pluie_tir"):
                return ""
            self.etat["pluie_tir"] = 1
        return super().fire_ammo(slot)

    # ------------------------------------------------------------------ une fois par tour
    def per_turn_used(self, aid: str) -> bool:
        used = super().per_turn_used(aid)
        if not used or aid != SNEAK or not self.archetype(""):
            return used
        if self.etat.get(HAIL):                           # Pluie de plomb : chaque créature touchée
            return False
        if self.etat.get("soudaine"):                     # Frappe soudaine : une seconde fois, sur une autre cible
            mine, first = str(getattr(self, "hit_target", "") or ""), str(self.etat.get("sournoise_cible") or "")
            return bool(mine and first and mine == first)
        return used

    def sneak_attack_dice(self) -> str:
        dice = super().sneak_attack_dice()
        m = re.match(r"(\d+)d6", dice or "")
        if m and self.etat.get(HAIL) == 2:                # Pluie de plomb : la moitié pour les suivantes
            return "{}d6".format(max(1, -(-int(m.group(1)) // 2)))
        return dice

    # ------------------------------------------------------------------ tuiles
    def _class_actions(self) -> list[dict]:
        out = super()._class_actions()
        if any(a["id"] == "main_arcanique" for a in out):   # même geste, une seule tuile
            out = [a for a in out if a["id"] != "cap:passe_passe"]
        return out

    def _rogue_blocked(self, aid: str) -> str:
        """Pourquoi cette tuile n'est pas possible maintenant, "" sinon."""
        e, on = self.etat, self.ch.effets_actifs
        if aid == "cap:visee_stable" and self.in_combat() and float(self.ch.tour_deplacement or 0) > 0:
            return "Vous vous êtes déjà déplacé ce tour-ci."
        if aid == "cap:frappe_soudaine" and self.in_combat() and not int(self.ch.tour_attaques or 0):
            return "Après l'action Attaquer."
        if aid in ("cap:degager_arme", "cap:degager_ruse") and self.tracks_misses and not e.get(JAM):
            return "Votre arme à feu n'est pas enrayée."
        if aid in SHOTS_FIRE and not firearm(self.ranged_slot()):
            return "Équipez une arme à feu."
        if aid in SHOTS_FIRE + ("cap:tir_cible",) and e.get(JAM):
            return "Votre arme à feu est enrayée : dégagez-la d'abord."
        if aid == "cap:execution_bond" and not e.get(EXEC):
            return "Marquez d'abord une créature avec Exécution ténébreuse."
        if aid == "cap:clone_echange" and "clone_ombre" not in on:
            return "Votre clone d'ombre n'est pas là."
        if aid == "cap:question_babiole" and not self.soul_trinkets():
            return "Aucune babiole d'âme."
        if aid == "cap:bribes_defunts" and self.soul_trinkets() >= self.prof:
            return "Vous avez déjà {} babioles d'âme, le maximum.".format(self.prof)
        return ""

    def _walk_by_trinket(self, aid: str) -> bool:
        """Marche spectrale déjà utilisée : une babiole d'âme la rend."""
        return aid == "cap:marche_spectrale" and bool(self.archetype("fantome", 13)) and self.resource_used(aid) >= 1 and self.soul_trinkets() > 0 \
            and "marche_spectrale" not in self.ch.effets_actifs

    def class_action_state(self, a: dict, slot_level: int = 0) -> dict:
        aid = a.get("id") or ""
        if not self.archetype(""):
            return super().class_action_state(a, slot_level)
        if self._walk_by_trinket(aid):
            out = super().class_action_state(dict(a, cout={}), slot_level)
            out["cout_txt"] = "1 babiole d'âme"
            return out
        out = super().class_action_state(a, slot_level)
        why = self._rogue_blocked(aid) if out.get("disponible") else ""
        if why:
            out.update(disponible=False, raison=why)
        return out

    def use_class_action(self, action_id: str, slot_level: int = 0, choice: str = "") -> dict:
        trinket = bool(self.archetype("")) and self._walk_by_trinket(action_id)
        if trinket:
            self.set_resource_used(action_id, 0)
        res = super().use_class_action(action_id, slot_level, choice)
        if not self.archetype(""):
            return res
        if not res.get("ok"):
            if trinket:
                self.set_resource_used(action_id, 1)
            return res
        e = self.etat
        if trinket or action_id == "cap:question_babiole":
            self.spend_soul_trinket()
        elif action_id in ("cap:pas_ombres", "cap:pas_ombres_gratuit"):
            e[LEAP] = 1
        elif action_id in ("cap:degager_arme", "cap:degager_ruse"):
            e.pop(JAM, None)
        elif action_id == "cap:escarmoucheur":            # jusqu'à son prochain tour, s'éloigner ne provoque rien
            e["escarmouche"] = 1
        elif action_id == "cap:frappe_soudaine":
            e["soudaine"] = 1
        elif action_id == "cap:pluie_plomb":
            e[HAIL] = 1
        elif action_id == "cap:execution_tenebreuse":
            e[EXEC] = 1
        elif action_id == "cap:execution_bond":
            e[EXEC] = 2
        elif action_id == "cap:clone_echange":
            self.drop_clone()
        return res

    def drop_clone(self) -> None:
        self.remove_effect("clone_ombre")
        if norm(self.ch.concentration or "").startswith("clone d"):
            self.ch.concentration, self.ch.concentration_effet = "", ""

    def reactions(self, *a, **k) -> list[dict]:
        out = super().reactions(*a, **k)
        return [r for r in out if not (r["cle"].startswith("apt:") and norm(r["nom"].replace("’", "'")) in OWN_TILE)] \
            if self.archetype("") else out

    # ------------------------------------------------------------------ attaques
    def note_natural(self, slot, failed: bool) -> str:
        """Le site : une attaque d'arme à feu a fini sur un 1 naturel, elle s'enraye."""
        if failed and firearm(slot) and self.archetype("pistolero"):
            self.etat[JAM] = 1
            return "🔧 Enrayement : 1 naturel, votre arme à feu ne tire plus tant que vous ne l'avez pas dégagée (une action, ou l'action bonus " \
                   "d'Action rusée)."
        return ""

    def action_weapon_slot(self, a: dict):
        if a.get("id") in SHOTS_FIRE:
            return self.ranged_slot()
        return super().action_weapon_slot(a)

    def jammed(self, slot) -> bool:
        return bool(self.etat.get(JAM)) and firearm(slot) and bool(self.archetype("pistolero"))

    def note_melee(self, tid: str) -> None:
        """Le site : Jeu de jambes sophistiqué, cette créature ne peut plus faire d'attaque d'opportunité contre lui ce tour-ci."""
        if tid and self.archetype("bretteur"):
            self.etat["jambes"] = list(dict.fromkeys(list(self.etat.get("jambes") or []) + [tid]))

    def on_hit_options(self, slot=None, riders=None, crit: bool = False, psy: bool = False) -> list[dict]:
        out = super().on_hit_options(slot, riders, crit, psy)
        if getattr(self, "hit_surprised", None) is False and self.sheet_edition != 2024:   # le site sait que la cible n'est pas surprise
            out = [o for o in out if o["key"] != "coup_meurtrier"]
        if not self.archetype("") or not any(o["key"] == SNEAK for o in out):
            return out
        base = {"dice": "", "cout": "", "action": "", "niveau": 0, "exige": SNEAK, "coche": False}
        if self.archetype("lame d'ombre"):
            kinds = [("necrotique", "nécrotique")] + [("force", "force")] * bool(self.etat.get(LEAP))
            out += [dict(base, key="{}:{}".format(DARK, k), groupe=DARK,
                         label="Frappe ténébreuse — les dés d'Attaque sournoise infligent des dégâts {} (vous ou la cible dans la pénombre)".format(
                             "de force" if k == "force" else "nécrotiques")) for k, _t in kinds]
        if self.etat.get(EXEC) == 2:
            dc = 8 + self.prof + self.mod("Dextérité")
            out.append(dict(base, key="execution_max", coche=True, cout="déjà activé",
                            label="Exécution ténébreuse — JS de Constitution DD {}, sinon les dés d'Attaque sournoise infligent leur maximum".format(dc),
                            save={"dd": dc, "carac": "Constitution", "succes": "", "echec": "les dés d'Attaque sournoise infligent leur maximum",
                                  "reussite": "dés lancés normalement", "calcul": "8 + maîtrise + mod. de Dextérité", "source": "Exécution ténébreuse"}))
        return out

    def apply_on_hit(self, options: list[dict], chosen: list[str]) -> list[tuple[str, str]]:
        out = super().apply_on_hit(options, chosen)
        if not self.archetype(""):
            return out
        picked = {o["key"] for o in options if o["key"] in chosen}
        if SNEAK not in picked:
            return out
        dark = next((k.split(":")[1] for k in sorted(picked) if k.startswith(DARK + ":")), "")
        if dark:                                          # le type des dés se lit dans le libellé
            out = [("{} ({})".format(label, "force" if dark == "force" else "nécrotique"), dice) if norm(label).startswith("attaque sournoise")
                   else (label, dice) for label, dice in out]
        if "execution_max" in picked:
            self.etat.pop(EXEC, None)
        if self.etat.get(HAIL):
            self.etat[HAIL] = 2
        self.etat.pop("soudaine", None)
        self.etat["sournoise_cible"] = str(getattr(self, "hit_target", "") or "")
        return out

    # ------------------------------------------------------------------ tours
    def _rogue_clean(self) -> None:
        for k in (LEAP, HAIL, "soudaine", "sournoise_cible", "jambes", "escarmouche", "pluie_tir"):
            self.etat.pop(k, None)

    def new_round(self) -> list[str]:
        self._rogue_clean()
        return super().new_round()

    def end_turn(self) -> list[str]:
        self._rogue_clean()
        if self.etat.get(EXEC) == 2:                      # l'avantage et le bond ne valaient que pour cette attaque
            self.etat.pop(EXEC, None)
        out = super().end_turn()
        if self.class_level("Roublard"):                  # « une fois par tour » : le tour d'un autre en est un nouveau
            self.ch.tour_utilises = [k for k in self.ch.tour_utilises or [] if k != SNEAK]
        return out

    def subclass_after_rest(self, long: bool) -> None:
        self._rogue_clean()
        for k in (EXEC, JAM):
            self.etat.pop(k, None)
        return super().subclass_after_rest(long)
