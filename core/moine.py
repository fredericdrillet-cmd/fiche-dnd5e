"""v88 — audit des douze voies du moine jusqu'au niveau 20 (règles 2014) : ce qui n'avait qu'un texte.

- Classe : le Déluge de coups et la frappe d'arts martiaux sont de vraies frappes à mains nues (Frappe étourdissante, effets au
  toucher, bonus actifs) ; attaque à mains nues possible une arme en main ; renvoi d'un projectile arrêté ;
- Paume : ses techniques au Déluge seulement, Ataraxie, une seule Paume vibratoire à la fois ; Ombre : Illusion mineure, Linceul
  d'ombre, Opportuniste ; Âme solaire : les rayons remplacent les attaques, Bouclier solaire et sa riposte ;
- Kensei : Parade agile, Tir du kensei, Frappe précise avec ses seules armes ; Maître ivre : Technique de l'ivrogne, Réorientation,
  Frénésie alcoolisée ; Miséricorde et Sang : une frappe du Déluge devient un soin ; Main meurtrissante gratuite au Déluge ;
- Sang : dégâts nécrotiques, Transfusion ; Tempête : foudre ou tonnerre, Pas fulgurant, Forme d'éclair, Appel de la foudre ;
- Dragon ascendant : type des frappes et du souffle, souffle à la place d'une attaque, ailes avec Pas du vent, aspects, présence ;
- Longue Mort : PV temporaires en achevant une créature.
Ce qui touche une autre créature est appliqué par le site (web/voies.py)."""
from __future__ import annotations

from . import dice as D
from .rules import norm

FISTS = ("frappe_martiale", "deluge_coups", "cap:attaque_ki", "cap:frappe_deluge")     # vraies frappes à mains nues
FLURRY = ("deluge_coups", "cap:frappe_deluge")
FLURRY_HEALS = ("cap:soin_deluge", "cap:suture_deluge")
REPLACES = ("cap:rayon_soleil", "cap:souffle_dragon_moine", "cap:souffle_amplifie")    # à la place d'une attaque de l'action
DRAGON = ("acide", "froid", "feu", "foudre", "poison")
ASPECTS = ("aspect_ver",) + tuple("aspect_ver_" + k for k in DRAGON)
TYPED = ("cap:souffle_dragon_moine", "cap:souffle_amplifie", "cap:fureur_explosive")
HARM = "cap:main_souffrance"
OWN_TILES = ("opportuniste", "bouclier solaire", "chancellements emeches", "disciple draconique",
             "armes du kensei, parade agile & tir du kensei")           # réactions représentées par une tuile de capacité
FLAGS = ("frappes_deluge", "projectile", "reoriente", "fureur", "terreur")          # ne durent que jusqu'au prochain tour


class MoineMixin:
    """Mélangé à Engine, en premier."""

    def way(self, frag: str, lvl: int = 3) -> int:
        """Niveau de moine si la voie porte `frag` (règles 2014) et que l'aptitude de niveau `lvl` est acquise, sinon 0."""
        if self.sheet_edition == 2024:
            return 0
        n = self._sub_level("Moine", frag)
        return n if n >= lvl else 0

    def ki_left(self) -> int:
        tr = self._tracker_by_key().get("ki")
        return max(0, int(tr["total"] or 0) - self.resource_used("ki")) if tr else 0

    def ki_dc(self) -> int:
        return 8 + self.prof + self.mod("Sagesse")

    def ki_spent(self) -> None:
        """Pas fulgurant (Tempête) : du ki dépensé pendant votre tour, +3 m jusqu'à la fin de ce tour."""
        if self.way("tempete") and self.in_combat():
            self.add_effect("pas_fulgurant")

    def fist_types(self) -> list[str]:
        """Types de dégâts au choix d'une frappe à mains nues ; [] si elle reste contondante."""
        if self.way("voie du sang"):
            return ["contondant", "nécrotique"]
        if self.way("tempete"):
            return ["contondant", "foudre", "tonnerre"]
        if self.way("dragon ascendant"):
            return ["contondant"] + list(DRAGON)
        return []

    # ------------------------------------------------------------------ frappes
    def weapon_damage_spec(self, slot: dict, offhand: bool = False, extra: str = "", extra_label: str = ""):
        spec = super().weapon_damage_spec(slot, offhand, extra, extra_label)
        if spec is not None and (slot or {}).get("nom") == "Mains nues" and self.class_level("Moine"):
            kinds = self.fist_types()
            if kinds:
                last = str(self.etat.get("type_frappe") or "")   # le dernier type choisi est proposé d'abord
                spec.type_choices = sorted(kinds, key=lambda k: k != last)
        return spec

    def damage_riders(self, slot=None):
        always, conditional = super().damage_riders(slot)
        if "tir_kensei" in self.ch.effets_actifs and not (slot and self.is_ranged_attack(slot) and self.rider_weapon_fits("kensei", slot)):
            always = [r for r in always if not r[0].startswith("Tir du kensei")]
        return always, conditional

    def on_hit_options(self, slot=None, riders=None, crit: bool = False, psy: bool = False) -> list[dict]:
        out = super().on_hit_options(slot, riders, crit, psy)
        if not self.class_level("Moine") or not slot or slot.get("nom") != "Mains nues":
            return out
        flurry = bool(slot.get("deluge"))
        if self.sheet_edition != 2024 and not flurry:     # Technique de la paume : les frappes du Déluge de coups
            out = [o for o in out if o.get("groupe") != "paume"]
        lvl = self.way("misericorde")
        if not lvl:
            return out
        a = next((x for x in self.class_actions() if x["id"] == HARM), None)
        free = flurry and lvl >= 11
        out = [o for o in out if o["key"] != HARM]
        if a and not self.per_turn_used(HARM) and (free or a.get("disponible")):
            text = "dégâts nécrotiques" + (", et elle est empoisonnée jusqu'à la fin de votre prochain tour" if lvl >= 6 else "")
            out.append({"key": HARM, "label": "{} — {}".format(a["nom"], text), "dice": a["formule"], "type": "nécrotique",
                        "cout": "gratuit avec le Déluge" if free else a.get("cout_txt", ""), "action": "" if free else HARM,
                        "niveau": 0, "tour": HARM if free else "", **({"marque": ("empoisonne", "f")} if lvl >= 6 else {})})
        return out

    # ------------------------------------------------------------------ tuiles
    def _free_spells(self, aid: str) -> list[str]:
        return ["Appel de la foudre"] if aid == "cap:appel_foudre_moine" else super()._free_spells(aid)

    def _state_tile(self, a: dict) -> dict:
        a = super()._state_tile(a)
        aid = a.get("id", "")
        if aid in TYPED:
            return dict(a, choix="forme", options_effet=[{"nom": k.capitalize(), "effet": "", "description": ""} for k in DRAGON])
        if aid == "cap:aspect_ver":
            on = next((k for k in ASPECTS if k in self.ch.effets_actifs), "aspect_ver")
            return dict(a, effet=on, choix="forme", options_effet=[
                {"nom": "Présence terrifiante", "effet": "aspect_ver", "description": "Effrayez une créature de l'aura, maintenant puis par une "
                                                                                      "action bonus à chaque tour."}] + [
                {"nom": "Résistance : " + k, "effet": "aspect_ver_" + k, "description": "Pour vous et vos alliés dans l'aura."} for k in DRAGON])
        return a

    def _class_actions(self) -> list[dict]:
        out = super()._class_actions()
        if not self.class_level("Moine") or self.sheet_edition == 2024:
            return out
        no = lambda a, why: a.update(disponible=False, raison=why)
        fight, left = self.in_combat(), int(self.etat.get("frappes_deluge") or 0)
        aspect = any(k in self.ch.effets_actifs for k in ASPECTS)
        keep = []
        for a in out:
            aid = a["id"]
            if aid in ("cap:frappe_deluge", "cap:soin_deluge_suite") and not left or \
                    aid == "cap:soin_deluge_suite" and not self.way("misericorde", 11) or \
                    aid == "cap:renvoi_projectile" and not self.etat.get("projectile"):
                continue
            keep.append(a)
            if aid == "cap:renvoi_projectile":
                a["type_degats"] = str((self.etat["projectile"] or {}).get("type") or "perforant")
            elif aid == "cap:frappe_deluge":
                a["description"] = "{} frappe{} encore possible{} avec votre Déluge de coups.{}".format(
                    left, "s" * (left > 1), "s" * (left > 1), " Chaque frappe du Déluge doit viser une créature différente." if self.way(
                        "maitre ivre", 17) else "")
            elif aid == "cap:balancement_ivre" and self.etat.get("reoriente"):
                a["type_degats"] = self.etat["reoriente"]["degats"][0][1]
            elif aid == "cap:presence_terrifiante_ver" and self.etat.get("terreur"):
                a["type"] = "Spécial"                     # la première, en créant l'aura
            if not a.get("disponible"):
                continue
            if aid == "cap:ailes_deployees" and fight and not self.per_turn_used("pas_vent"):
                no(a, "En utilisant Pas du vent, ce tour-ci.")
            elif aid == "cap:souffle_amplifie" and a.get("secours") and self.ki_left() < 3:
                no(a, "Il faut 3 points de ki quand les utilisations du souffle sont épuisées.")
            elif aid == "cap:fureur_explosive" and not (self.etat.get("fureur") if fight else aspect):
                no(a, "Seulement au moment où vous activez Aspect du ver.")
            elif aid == "cap:paume_vibratoire_fin" and not self.etat.get("vibrations"):
                no(a, "Aucune créature ne porte vos vibrations.")
            elif aid == "cap:balancement_ivre" and fight and not self.etat.get("reoriente"):
                no(a, "Quand une créature vous rate au corps à corps.")
        return keep

    def class_actions(self) -> list[dict]:
        with self.batch():                                # chaque tuile relit caractéristiques et aptitudes : une seule fois
            return super().class_actions()

    def turn_actions(self) -> list[dict]:
        with self.batch():
            return self._monk_turn_actions(super().turn_actions())

    def _monk_turn_actions(self, out: list[dict]) -> list[dict]:
        if not self.class_level("Moine") or self.sheet_edition == 2024:
            return out
        n, done = self.attacks_per_action(), int(self.ch.tour_attaques or 0)
        acts = None
        for t in out:                                     # rayon, souffle : une attaque de l'action Attaquer
            if t["id"][7:] not in REPLACES or not t["id"].startswith("classe:"):
                continue
            acts = acts if acts is not None else {a["id"]: a for a in self.class_actions()}
            a = acts.get(t["id"][7:]) or {}
            if not a.get("disponible") or self.turn_incapacitated():
                continue
            if self.ch.tour_action and not 0 < done < n:
                t.update(disponible=False, raison="Toutes les attaques de l'action Attaquer sont faites." if done else
                         "Action déjà utilisée ce tour.")
            else:
                t.update(disponible=True, raison="")
        return out

    def use_class_action(self, action_id: str, slot_level: int = 0, choice: str = "") -> dict:
        if not self.class_level("Moine"):
            return super().use_class_action(action_id, slot_level, choice)
        old = self.sheet_edition != 2024
        if old and action_id in TYPED and norm(choice) not in DRAGON:
            return {"ok": False, "message": "Choisissez d'abord le type de dégâts.", "attaque": None, "degats": None, "soin": False,
                    "lancer_maintenant": False}
        aspect_on = any(k in self.ch.effets_actifs for k in ASPECTS)
        redirect = self.etat.get("reoriente") if action_id == "cap:balancement_ivre" else None
        res = super().use_class_action(action_id, slot_level, choice)
        if not res.get("ok"):
            return res
        if action_id in FISTS:                            # le coup de la ligne « Mains nues », avec tous ses effets
            slot = dict(self.unarmed_slot(), **({"deluge": True} if action_id in FLURRY else {}))
            with self.batch():
                atk, dmg = self.weapon_attack_spec(slot), self.weapon_damage_spec(slot)
            if atk is not None and dmg is not None:
                name = res["attaque"].title if res.get("attaque") is not None else atk.title
                atk.title, dmg.title = name, name
                res.update(attaque=atk, degats=dmg, slot=slot)
        if not old:
            return res
        if action_id in TYPED and res.get("degats") is not None:
            res["degats"].damage_type, res["degats"].kind = norm(choice), "degats"
        if action_id == "deluge_coups":
            if self.way("maitre ivre"):
                self.add_effect("technique_ivrogne")
                self.add_effect("desengagement")
                res["message"] += " Technique de l'ivrogne : vous êtes désengagé, +3 m de vitesse ce tour-ci."
            if self.way("maitre ivre", 17):
                self.etat["frappes_deluge"] = 3
                res["message"] += (" Frénésie alcoolisée : trois frappes de plus avec la tuile « Frappe du Déluge », si chaque frappe du "
                                   "Déluge vise une créature différente.")
        elif action_id in FLURRY_HEALS:
            self.etat["frappes_deluge"] = self.flurry_strikes() - 1
            res["message"] += " Il vous reste une frappe : tuile « Frappe du Déluge »."
        elif action_id in ("cap:frappe_deluge", "cap:soin_deluge_suite"):
            self.etat["frappes_deluge"] = max(0, int(self.etat.get("frappes_deluge") or 0) - 1)
        elif action_id == "cap:riposte_solaire" and res.get("degats") is not None:
            res["degats"].formula = str(max(1, 5 + self.mod("Sagesse")))
        elif action_id == "pas_du_vent":
            self.mark_per_turn("pas_vent")
        elif action_id == "cap:forme_eclair":
            self.add_effect("desengagement")
        elif action_id == "cap:aspect_ver" and not aspect_on:
            if "aspect_ver" in self.ch.effets_actifs:
                self.etat["terreur"] = 1
                res["message"] += " Présence terrifiante : utilisez sa tuile sur une créature de l'aura (gratuit maintenant)."
            if self.way("dragon ascendant", 17):
                self.etat["fureur"] = 1
                res["message"] += " Fureur explosive : utilisez sa tuile maintenant."
        elif action_id == "cap:presence_terrifiante_ver":
            self.etat.pop("terreur", None)
        elif action_id == "cap:fureur_explosive":
            self.etat.pop("fureur", None)
        elif action_id == "cap:paume_vibratoire":
            self.etat["vibrations"] = 1
        elif action_id == "cap:paume_vibratoire_fin":
            self.etat.pop("vibrations", None)
        elif action_id == "cap:renvoi_projectile":
            self.etat.pop("projectile", None)
        elif redirect:
            self.etat.pop("reoriente", None)
            parts = [tuple(p) for p in redirect["degats"]]
            res["degats"] = D.DamageSpec("Balancement éméché — attaque redirigée", "+".join(f for f, _t in parts), parts[0][1],
                                         "Dégâts de l'attaque qui vous a raté.")
            res["degats"].parts = parts
        return res

    def use_turn_action(self, tile_id: str, count: int = 0, acts=None) -> dict:
        res = super().use_turn_action(tile_id, count, acts)
        if not res.get("ok") or not self.class_level("Moine") or self.sheet_edition == 2024:
            return res
        if tile_id[7:] in REPLACES and tile_id.startswith("classe:"):
            self.ch.tour_attaques = int(self.ch.tour_attaques or 0) + 1
            self.spend_economy("Action")
        elif tile_id == "arme:mains_nues" and self.way("kensei") and self.in_combat():
            slot = self.main_hand_slot()
            if slot and self.rider_weapon_fits("kensei", slot) and not self.is_ranged_attack(slot):
                self.add_effect("parade_agile")
                res["message"] += " Parade agile : +2 à la CA jusqu'au début de votre prochain tour."
        return res

    # ------------------------------------------------------------------ réactions, repos, tours
    def reactions(self) -> list[dict]:
        out = super().reactions()
        if not self.class_level("Moine") or self.sheet_edition == 2024:
            return out
        return [r for r in out if not (r["cle"].startswith("apt:") and norm(r["nom"]) in OWN_TILES)]

    def use_defense(self, option: dict, rng=None) -> dict:
        res = super().use_defense(option, rng)
        if res.get("ok") and option.get("key") == "cap:parade_projectiles" and self.sheet_edition != 2024:
            self.etat["parade"] = int(res.get("reduction") or 0)   # le site la compare aux dégâts (projectile renvoyé)
        return res

    def defense_tile(self, a: dict) -> bool:
        if a.get("id") == "cap:balancement_ivre" and self.etat.get("reoriente"):
            return False                                  # l'attaque vient de rater : la tuile la redirige
        return super().defense_tile(a)

    def catch_missile(self, damage: int, dtype: str = "") -> bool:
        """Parade de projectiles : le projectile est arrêté (dégâts réduits à 0) et peut repartir contre 1 point de ki."""
        stop = int(self.etat.pop("parade", 0) or 0)
        if not stop or stop < int(damage) or self.sheet_edition == 2024:
            return False
        self.etat["projectile"] = {"type": norm(dtype) or "perforant"}
        return self.ki_left() > 0

    def missed_by(self, parts: list, melee: bool = True) -> bool:
        """Réorientation (Maître ivre 6) : une attaque au corps à corps vous rate ; ses dégâts peuvent frapper un voisin."""
        if not melee or not self.way("maitre ivre", 6) or self.ch.reaction_utilisee or not self.ki_left() or not parts:
            return False
        self.etat["reoriente"] = {"degats": [[str(f), str(t)] for f, t in parts]}
        return True

    def felled(self, unarmed: bool, crit: bool, killed: bool, near: bool = True) -> list[str]:
        """Après un coup au but : Transfusion de combat (Sang 11) et Toucher de la mort (Longue Mort 3) ; phrases à dire."""
        out = []
        if self.way("voie du sang", 11) and unarmed and (crit or killed):
            tr, key = self._tracker_by_key().get("cap:transfusion_combat"), "cap:transfusion_combat"
            if tr and tr["total"] - self.resource_used(key) > 0 and not self.per_turn_used(key):
                self.set_resource_used(key, self.resource_used(key) + 1)
                self.mark_per_turn(key)
                self.ch.ressources_utilisees["ki"] = max(0, self.resource_used("ki") - 1)
                self.apply_temp_hp(self.class_level("Moine"))
                out.append("Transfusion de combat : +1 point de ki et {} PV temporaires.".format(self.class_level("Moine")))
        lvl = self.way("longue mort")
        if lvl and killed and near:
            n = max(1, self.mod("Sagesse") + lvl)
            self.apply_temp_hp(n)
            out.append("Toucher de la mort : {} PV temporaires.".format(n))
        return out

    def monk_granted_spells(self) -> list[dict]:
        sp = self.db.find_spell("Illusion mineure") if self.way("voie de l'ombre") else None
        return [] if not sp else [{"nom": sp["nom"], "niveau": 0, "usage": "Sort mineur connu (à volonté)", "source": "Artiste des ombres",
                                   "sort": sp, "categorie": "Moine", "emplacement": False, "limite": "", "cle": "", "cible": "",
                                   "classe": "Moine", "carac": "Sagesse"}]

    def subclass_skill_grants(self) -> set:
        out = super().subclass_skill_grants()
        return out | {"Représentation"} if self.way("maitre ivre") else out

    def subclass_after_rest(self, long: bool) -> None:
        super().subclass_after_rest(long)
        for k in FLAGS:
            self.etat.pop(k, None)
        if long and self.way("voie de la paume", 11):     # Ataraxie
            self.add_effect("sanctuaire")
            self.etat["dd_sanctuaire"] = self.ki_dc()

    def new_round(self) -> list[str]:
        for k in FLAGS:
            self.etat.pop(k, None)
        return super().new_round()
