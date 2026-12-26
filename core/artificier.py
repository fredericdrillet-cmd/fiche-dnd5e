"""v93 — audit des sept spécialités de l'artificier jusqu'au niveau 20 (règles 2014) : ce qui n'avait qu'un texte.

- Alchimiste : Érudit alchimique (Intelligence aux soins et à cinq types de dégâts), Maîtrise chimique (sorts offerts) ;
- Forgeur d'armes : Intelligence avec une arme magique, Décharge arcanique réservée aux armes magiques, en dégâts ou en soin ;
- Cartomancien : Cartes tranchantes (arme), deux attaques, cartes du Tirage du destin, Quinte flush royale ;
- Automaturge : Réseau maillé ; Horloger : Rétrogradation ; Artilleur : pas d'explosion sans canon ;
Ce qui touche une autre créature est appliqué par le site (web/artificiers.py)."""
from __future__ import annotations

import random

from .rules import norm

CARD = "Carte tranchante"
CARD_WEAPON = {"nom": CARD, "categorie": "courante", "type": "distance", "degats": "1d6", "type_degats": "force", "proprietes": [],
               "portee": "18 / 54 m", "polyvalent": "", "botte": "", "modele": "Cartomancien"}
CARD_TYPES = ("force", "tranchant")
SCHOLAR = ("acide", "feu", "necrotique", "poison")
HASTE = "cap:surcharge_temporelle"
JOLT, JOLT_HEAL = "cap:decharge_arcanique", "decharge_soin"
DESTINY = ("destin_carreau", "destin_coeur", "destin_pique", "destin_trefle")
SUITS = ("Carreau", "Cœur", "Pique", "Trèfle")
PIKE = ("feu", "froid", "foudre")
# aptitudes « réaction » qui ont leur propre tuile
OWN_TILE = {norm(x) for x in ("Quinte flush royale", "Cadran d'arcanes & Rétrogradation", "Champ de stase", "Réseau maillé",
                              "Surcharge temporelle", "Éclair de génie", "Défenseur d'acier")}


class ArtificierMixin:
    """Mélangé à Engine, en premier."""

    destiny_roll = 0                                      # carte imposée (tests)

    def specialty(self, frag: str, lvl: int = 3) -> int:
        """Niveau d'artificier si la spécialité porte `frag` et que l'aptitude de niveau `lvl` est acquise, sinon 0."""
        n = self._sub_level("Artificier", frag)
        return n if n >= lvl else 0

    # ------------------------------------------------------------------ armes
    def model_weapon(self, name: str):
        return CARD_WEAPON if name == CARD else super().model_weapon(name)

    def card_slot(self) -> dict:
        return {"nom": CARD, "bonus": 0, "maitrise": True, "affichage": CARD}

    def attacks_per_action(self) -> int:
        n = super().attacks_per_action()
        return max(n, 2) if self.specialty("cartomancien", 5) and not self.ch.forme_active else n

    def magic_weapon(self, slot) -> bool:
        """L'arme de cette case est-elle magique ? (bonus, objet magique, huile, sort, carte enchantée)"""
        slot = slot or {}
        name = slot.get("nom", "")
        if not name or norm(name) == "mains nues":
            return False
        return bool(int(slot.get("bonus") or 0) or name == CARD or self._slot_magic(slot)[0] or self.pact_entry_for_slot(slot)
                    or self.sharpening_bonus(name) or self.weapon_spell_buff(slot))

    def smart_weapon(self, w: dict, slot: dict) -> bool:
        """Apte au combat (Forgeur d'armes) : l'Intelligence peut servir avec cette arme."""
        return bool(self.specialty("forgeur")) and self.magic_weapon(slot)

    # ------------------------------------------------------------------ sorts
    def _scholar(self, spell: dict) -> int:
        """Érudit alchimique : bonus d'Intelligence si ce sort est un sort d'artificier, 0 sinon."""
        e = self.ch.find_class("Artificier")
        if not self.specialty("alchimiste", 5):
            return 0
        mine = "Artificier" in (spell.get("classes") or []) or spell.get("nom") in self.domain_spells(e)
        return max(1, self.mod("Intelligence")) if mine else 0

    def spell_damage_bonus(self, spell: dict) -> list[tuple[str, int]]:
        out = super().spell_damage_bonus(spell)
        kinds = norm(str(spell.get("type_degats") or ""))
        n = self._scholar(spell) if any(k in kinds for k in SCHOLAR) else 0
        return out + [("Érudit alchimique (Intelligence)", n)] if n else out

    def life_disciple_bonus(self, spell: dict, slot_level: int) -> int:
        return super().life_disciple_bonus(spell, slot_level) + self._scholar(spell)

    # ------------------------------------------------------------------ réactions et tuiles
    def reactions(self, *a, **k) -> list[dict]:
        out = super().reactions(*a, **k)
        return [r for r in out if not (r["cle"].startswith("apt:") and norm(r["nom"].replace("’", "'")) in OWN_TILE)] \
            if self.class_level("Artificier") else out

    def _my(self, kind: str) -> list[dict]:
        return [m for m in self.ch.menagerie if str(m.get("id") or "").startswith(kind) and m.get("statut", "Actif") == "Actif"]

    def _artificer_blocked(self, aid: str) -> str:
        if aid == "cap:exploser_canon" and not self._my("canon_occulte"):
            return "Aucun canon occulte : créez-en un d'abord."
        if aid in ("cap:protocole_stabilisation", "cap:protocole_diversion", "cap:surcharge_flash", "cap:surcharge_decharge", "cap:singularite_mecanique",
                   "cap:reseau_maille", "cap:drone_ordre", "cap:drone_sens") and not self._my("drone_automaturge"):
            return "Aucun drone actif : ajoutez-le depuis l'onglet Familiers."
        return ""

    def class_action_state(self, a: dict, slot_level: int = 0) -> dict:
        out = super().class_action_state(a, slot_level)
        why = self._artificer_blocked(a.get("id") or "") if out.get("disponible") and self.class_level("Artificier") else ""
        if why:
            out.update(disponible=False, raison=why)
        return out

    def tile_options(self, tile_id: str) -> list[dict]:
        if tile_id == "classe:" + HASTE and len(self.smite_levels()) > 1:   # Surcharge temporelle : +1d6 par niveau d'emplacement
            return [{"nom": "Niveau {}".format(n), "description": "+{}d6 dégâts de force".format(n - 1) if n > 1 else "sans dégâts de plus"}
                    for n in self.smite_levels()]
        return super().tile_options(tile_id)

    def use_class_action(self, action_id: str, slot_level: int = 0, choice: str = "") -> dict:
        if action_id == HASTE and choice.startswith("Niveau "):
            slot_level, choice = int(choice.split()[1]), ""
        res = super().use_class_action(action_id, slot_level, choice)
        if not res.get("ok"):
            return res
        if action_id == "cap:tirage_destin":
            res["message"] = self.draw_card()
            res["degats"] = None
        elif action_id == "cap:exploser_canon":
            res["message"] = "{} — {}.".format(res["message"], self.blow_cannon(str(getattr(self, "canon_vise", "") or "")))
        return res

    def draw_card(self) -> str:
        """Tirage du destin : la carte précédente s'efface, la nouvelle agit une minute."""
        for k in DESTINY:
            if k in self.ch.effets_actifs:
                self.remove_effect(k)
        n = int(self.destiny_roll or random.randint(1, 4))
        suit = SUITS[n - 1]
        if n == 2:
            pv = max(1, random.randint(1, 6) + self.mod("Intelligence"))
            self.etat["coeur"] = {"pv": pv, "avant": int(self.ch.pv_temporaires or 0)}   # le site propose de les donner à un allié
            self.apply_temp_hp(pv)
            return "🃏 Tirage du destin : 2, Cœur — {} PV temporaires.".format(pv)
        self.add_effect(DESTINY[n - 1])
        what = {1: "+1 à votre CA", 3: "+1d4 dégâts une fois par tour avec vos cartes et vos attaques de sort", 4: "+1d4 à vos jets de sauvegarde"}[n]
        return "🃏 Tirage du destin : {}, {} — {} pendant 1 minute.".format(n, suit, what)

    def heart_over(self, given: bool) -> int:
        """Cœur : le choix est fait. Donnés à une autre créature, ces PV temporaires quittent la fiche. Renvoie leur nombre."""
        row = self.etat.pop("coeur", None) or {}
        if row and given and int(self.ch.pv_temporaires or 0) == max(int(row["pv"]), int(row["avant"])):
            self.ch.pv_temporaires = int(row["avant"])
        return int(row.get("pv") or 0)

    def blow_cannon(self, uid: str = "") -> str:
        """Canon explosif : le canon désigné (le plus abîmé sinon) est détruit."""
        rows = self._my("canon_occulte")
        inst = next((m for m in rows if m.get("uid") == uid), None) or min(rows, key=lambda m: int(m.get("pv") or 0), default=None)
        if inst is None:
            return ""
        self.ch.menagerie.remove(inst)
        return "{} est détruit".format(inst.get("nom") or "Canon occulte")

    # ------------------------------------------------------------------ créatures
    def entity_sheet(self, inst: dict) -> dict:
        out = super().entity_sheet(inst)
        if out and inst.get("id") == "defenseur_acier" and self.specialty("forgeur", 15):   # Défenseur amélioré
            out["ca"] = int(out.get("ca") or 15) + 2
            out["ca_note"] = (str(out.get("ca_note") or "") + " + 2 (Défenseur amélioré)").strip()
        return out

    # ------------------------------------------------------------------ coup au but
    def on_hit_options(self, slot=None, riders=None, crit: bool = False, psy: bool = False) -> list[dict]:
        out = super().on_hit_options(slot, riders, crit, psy)
        if not self.class_level("Artificier"):
            return out
        jolt = next((o for o in out if o["key"] == JOLT), None)
        if jolt and not self.magic_weapon(slot):
            out = [o for o in out if o is not jolt]
        elif jolt:
            i = out.index(jolt)
            out[i] = dict(jolt, groupe="decharge", label="Décharge arcanique — dégâts de force", type="force")
            out.insert(i + 1, dict(jolt, key=JOLT_HEAL, groupe="decharge", dice="", sans_des=True, coche=False, soin_allie=jolt["dice"],
                                   label="Décharge arcanique — {} PV à une créature à 9 m de la cible".format(jolt["dice"])))
        lvl = self.specialty("cartomancien")
        card = bool(slot) and slot.get("nom") == CARD
        base = {"cout": "1 fois par tour", "action": "", "niveau": 0, "coche": True}
        if card and lvl >= 15 and not self.per_turn_used("cartes_royales"):
            out.append(dict(base, key="cartes_royales", label="Quinte flush royale — dégâts de force (une fois par tour)", dice="1d6", type="force",
                            tour="cartes_royales"))
        if lvl and "destin_pique" in self.ch.effets_actifs and (card or slot is None and not psy) and not self.per_turn_used("pique"):
            out += [dict(base, key="pique:" + k, label="Pique — dégâts de {} (une fois par tour)".format(k), dice="1d4", type=k, tour="pique",
                         groupe="pique", coche=k == PIKE[0]) for k in PIKE]
        return out

    def apply_on_hit(self, options: list[dict], chosen: list[str]) -> list[tuple[str, str]]:
        if JOLT in chosen and JOLT_HEAL in chosen:
            chosen = [k for k in chosen if k != JOLT_HEAL]
        out = super().apply_on_hit(options, chosen)
        heal = next((o for o in options if o["key"] == JOLT_HEAL and JOLT_HEAL in chosen), None)
        if heal:
            self.last_on_hit_fx = list(getattr(self, "last_on_hit_fx", None) or []) + [{"nom": "Décharge arcanique", "soin_allie": heal["soin_allie"]}]
        return out

    # ------------------------------------------------------------------ repos
    def subclass_after_rest(self, long: bool) -> None:
        for k in DESTINY:
            if k in self.ch.effets_actifs:
                self.remove_effect(k)
        self.etat.pop("coeur", None)
        return super().subclass_after_rest(long)
