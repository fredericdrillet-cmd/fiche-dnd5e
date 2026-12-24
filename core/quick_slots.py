"""
Emplacements rapides (v53), sous le mannequin : potions, élixirs, huiles et parchemins placés là ont leur tuile dans
l'onglet « En partie ». Boire une potion : action (action bonus avec la règle de la table « Potion en action
bonus ») ; huile, antitoxine appliquée, parchemin : action. Le parchemin de sort lance le sort choisi puis disparaît.
L'emplacement retient le NOM de l'objet (une pile de potions identiques) ; vidé quand le sac n'en contient plus.
"""
from __future__ import annotations

import re
from typing import Optional

from . import mechanics as M
from .light import LIGHT_SOURCES, light_key_for_item
from .rules import norm

QUICK_SLOTS = 4
SCROLL_PREFIX = "Parchemin de sort : "                  # v53 : parchemin sur mesure (« Parchemin de sort : Sommeil »)
SCROLL_STATS = ((2, 13, 5), (4, 15, 7), (6, 17, 9), (8, 18, 10), (9, 19, 11))   # (niveau au plus, DD, bonus d'attaque) du parchemin
HEALER_KIT = "Trousse de soins"
HEALER_KIT_USES = 10


class QuickSlotsMixin:
    """Mélangé à Engine."""

    @staticmethod
    def is_quick_item(name: str) -> bool:
        n = norm(name or "")
        return (M.is_consumable(name or "") or n.startswith("parchemin") or n.startswith("trousse de soins")
                or bool(light_key_for_item(name)))       # v56 : torche, bougie, lanterne (s'allume d'un clic)

    def _quick_find(self, name: str) -> Optional[dict]:
        """{nom, source, index, qte} de l'objet du sac portant ce nom (objets courants d'abord)."""
        for i, it in enumerate(self.ch.equipement):
            if it.get("nom") == name and int(it.get("qte", 0) or 0) > 0:
                return {"nom": name, "source": "equipement", "index": i, "qte": int(it.get("qte", 1))}
        hits = [i for i, e in enumerate(self.ch.objets_magiques) if e.get("nom") == name]
        if hits:
            return {"nom": name, "source": "objet", "index": hits[0], "qte": len(hits)}
        return None

    def quick_slots(self) -> list[Optional[dict]]:
        """Contenu des emplacements : None (vide) ou {nom, source, index, qte, genre, type}."""
        out = []
        for name in (list(self.ch.emplacements_rapides) + [""] * QUICK_SLOTS)[:QUICK_SLOTS]:
            found = self._quick_find(name) if name else None
            if found:
                found.update(genre=self.quick_kind(name), type=self.quick_tile_type(name))
            out.append(found)
        return out

    def sync_quick_slots(self) -> None:
        """Longueur fixe ; un emplacement dont le sac ne contient plus l'objet est vidé."""
        names = (list(self.ch.emplacements_rapides or []) + [""] * QUICK_SLOTS)[:QUICK_SLOTS]
        self.ch.emplacements_rapides = [n if n and self._quick_find(n) else "" for n in names]

    def set_quick_slot(self, n: int, key: str) -> tuple[bool, str]:
        """Place l'objet du sac `key` (`bag_key` : « #mg:<indice> » ou nom) dans l'emplacement n (0 à 3)."""
        if not 0 <= n < QUICK_SLOTS:
            return False, ""
        name = key
        if key.startswith("#mg:") and key[4:].isdigit():
            idx = int(key[4:])
            if idx >= len(self.ch.objets_magiques):
                return False, "Objet introuvable."
            name = self.ch.objets_magiques[idx]["nom"]
        if not self.is_quick_item(name) or self._quick_find(name) is None:
            return False, "« {} » ne va pas dans un emplacement rapide (potions, huiles, parchemins, torches, " \
                          "lanternes, bougies).".format(name)
        slots = (list(self.ch.emplacements_rapides) + [""] * QUICK_SLOTS)[:QUICK_SLOTS]
        slots = ["" if s == name else s for s in slots]          # un objet : un seul emplacement
        slots[n] = name
        self.ch.emplacements_rapides = slots
        return True, "Emplacement rapide {} : {}.".format(n + 1, name)

    def clear_quick_slot(self, n: int) -> None:
        slots = (list(self.ch.emplacements_rapides) + [""] * QUICK_SLOTS)[:QUICK_SLOTS]
        if 0 <= n < QUICK_SLOTS:
            slots[n] = ""
        self.ch.emplacements_rapides = slots

    @staticmethod
    def quick_kind(name: str) -> str:
        n = norm(name or "")
        if light_key_for_item(name):
            return "lumiere"
        if n.startswith("trousse de soins"):
            return "trousse"
        if n.startswith("parchemin"):
            return "parchemin"
        if n.startswith("huile"):
            return "huile"
        return "potion"

    def quick_tile_type(self, name: str) -> str:
        if self.quick_kind(name) == "lumiere":               # allumer ou éteindre : interaction avec un objet
            return "Gratuit"
        if self.quick_kind(name) == "potion" and self.rule_active("potion_action_bonus"):
            return "Action bonus"
        if self.scroll_spell_name(name):                  # v77 : « le temps d'incantation normal du sort »
            from .turn import spell_economy
            return spell_economy(self.db.find_spell(self.scroll_spell_name(name)) or {}) or "Action"
        return "Action"

    # ------------------------------------------------------------------ v77 : règles du parchemin de sort
    def scroll_stats(self, level: int) -> dict:
        """DD et bonus d'attaque écrits sur le parchemin, selon le niveau de son sort (jamais ceux du lecteur)."""
        _top, dc, atk = next(row for row in SCROLL_STATS if int(level or 0) <= row[0])
        return {"dd": dc, "attaque": atk, "mod": 0}

    def scroll_reading(self, spell_name: str) -> dict:
        """{hors_liste, test: {carac, dd} | None} : sort hors des listes du personnage (illisible), ou trop puissant pour lui
        (test de sa caractéristique d'incantation, DD 10 + niveau du sort ; raté, le parchemin est perdu)."""
        sp = self.db.find_spell(spell_name) or {}
        level = int(sp.get("niveau") or 0)
        mine = [c for c in self.casters() if c.get("liste") in (sp.get("classes") or [])]
        if not mine:
            return {"hors_liste": True, "test": None}
        if not level or max(int(c.get("niveau_max") or 0) for c in mine) >= level:
            return {"hors_liste": False, "test": None}
        return {"hors_liste": False, "test": {"carac": max(mine, key=lambda c: c["mod"])["carac"], "dd": 10 + level}}

    def scroll_spell_name(self, name: str) -> str:
        """v53 : sort d'un parchemin sur mesure « Parchemin de sort : Boule de feu » (« » sinon)."""
        if not norm(name or "").startswith(norm(SCROLL_PREFIX)):
            return ""
        sp = self.db.find_spell(name.split(":", 1)[1].strip())
        return sp["nom"] if sp else ""

    def scroll_level(self, name: str) -> Optional[int]:
        """Niveau du sort d'un « Parchemin de sort (niveau N) » (0 : sort mineur) ; None pour un autre parchemin."""
        custom = self.scroll_spell_name(name)
        if custom:
            return int((self.db.find_spell(custom) or {}).get("niveau") or 0)
        n = norm(name or "")
        if not n.startswith("parchemin de sort"):
            return None
        if "sort mineur" in n or "tour de magie" in n:
            return 0
        m = re.search(r"niveau\s*(\d)|(\d)(?:er|e|eme) niveau", n)
        return int(m.group(1) or m.group(2)) if m else None

    def scroll_spells(self, name: str) -> list[str]:
        """Sorts que peut contenir le parchemin (sorts de son niveau, édition de la fiche)."""
        custom = self.scroll_spell_name(name)
        if custom:
            return [custom]
        lvl = self.scroll_level(name)
        if lvl is None:
            return []
        want = self.sheet_edition == 2024
        return sorted((s for s, sp in self.db.spells.items() if int(sp.get("niveau") or 0) == lvl
                       and want == ("(2024)" in s or sp.get("edition") == 2024)), key=norm)

    def consume_one(self, source: str, index: int) -> None:
        """Retire un exemplaire de l'objet (pile d'objets courants ou objet magique)."""
        if source == "equipement" and 0 <= index < len(self.ch.equipement):
            it = self.ch.equipement[index]
            it["qte"] = int(it.get("qte", 1)) - 1
            if it["qte"] <= 0:
                self.ch.equipement.pop(index)
        elif source == "objet":
            self.remove_magic_item(index)

    def quick_tiles(self, tile) -> None:
        """Tuiles des emplacements remplis (appelé par `turn_actions`)."""
        for n, s in enumerate(self.quick_slots()):
            if not s:
                continue
            if s["genre"] == "lumiere":                   # v56 : torche, bougie, lanterne
                key = light_key_for_item(s["nom"])
                src = next(x for x in LIGHT_SOURCES if x[0] == key)
                lit = key in self.active_light()
                opt = next(o for o in self.light_options() if o["key"] == key)
                what = ("Éteindre : la lumière s'arrête ({}).".format(self.effect_rounds_text(key) or "allumée")
                        if lit else "Allumer : lumière vive {}, faible {} de plus, {} h.".format(src[4], src[5], src[6]))
                tile("rapide:{}".format(n), "{} — {}".format(s["nom"], "éteindre" if lit else "allumer"),
                     {"lumiere_bougie": "🕯️", "lumiere_lanterne": "🏮", "lumiere_sourde": "🔦"}.get(key, "🔥"),
                     s["type"], "Emplacement rapide {} — ×{}".format(n + 1, s["qte"]), what,
                     ok=lit or opt["possible"], why="" if lit else opt["raison"],
                     cost="" if lit else "1 {}".format(src[2]))
                continue
            item = self.magic_item(s["nom"]) or {}
            info = self.db.catalog.get(s["nom"], {}) if hasattr(self.db, "catalog") else {}
            desc = item.get("description") or info.get("description") or ""
            what = {"potion": "boire la potion", "huile": "appliquer l'huile",
                    "trousse": "soigner : stabiliser une créature à 0 PV sans jet de Médecine (1 utilisation sur "
                               "10 — reste {})".format(self.healer_kit_left()),
                    "parchemin": "lire le parchemin : le sort est lancé, le parchemin disparaît. Le sort doit figurer "
                                 "dans la liste de sorts de votre classe ; s'il est de niveau supérieur à ce que vous pouvez "
                                 "lancer, test de votre caractéristique d'incantation (DD 10 + niveau du sort) : raté, le "
                                 "parchemin est perdu"}[s["genre"]]
            tile("rapide:{}".format(n), s["nom"], {"parchemin": "📜", "trousse": "🩹"}.get(s["genre"], "🧪"), s["type"],
                 "Emplacement rapide {} — ×{}".format(n + 1, s["qte"]),
                 "{}.\n{}".format(what[0].upper() + what[1:], desc), cost="1 {}".format(s["nom"]))

    # ------------------------------------------------------------------ v53 : parchemins sur mesure, trousse de soins
    def create_spell_scroll(self, spell_name: str, qty: int = 1) -> str:
        sp = self.db.find_spell(spell_name)
        if not sp:
            return ""
        name = SCROLL_PREFIX + sp["nom"]
        self.add_item(name, qty)
        return name

    def scroll_learnable(self, name: str) -> tuple[bool, str]:
        """Un magicien peut-il recopier le sort de ce parchemin (liste, niveau, pas déjà connu) ?"""
        spells = self.scroll_spells(name)
        if self.caster("Magicien") is None:
            return False, "Seul un magicien peut apprendre un sort d'un parchemin."
        if len(spells) != 1:
            return False, "Choisissez d'abord le sort du parchemin."
        spell = self.db.find_spell(spells[0]) or {}
        if not int(spell.get("niveau") or 0):
            return False, "Un sort mineur ne se recopie pas dans le grimoire."
        if not self.can_learn("Magicien", spell["nom"]):
            return False, "« {} » n'est pas un sort de magicien d'un niveau que vous pouvez lancer.".format(spell["nom"])
        if any(s["nom"] == spell["nom"] for s in self.ch.sorts.get("Magicien", [])):
            return False, "« {} » est déjà dans votre grimoire.".format(spell["nom"])
        return True, ""

    def learn_scroll(self, index: int, spell_name: str, arcana_total: int) -> str:
        """Recopie depuis un parchemin : test d'Arcanes DD 10 + niveau ; réussi ou non, le parchemin est détruit.
        Réussite : sort ajouté au grimoire (50 po et 2 heures par niveau)."""
        spell = self.db.find_spell(spell_name) or {}
        dd = 10 + int(spell.get("niveau") or 0)
        name = self.ch.equipement[index]["nom"] if 0 <= index < len(self.ch.equipement) else ""
        if int(arcana_total) < dd:
            self.consume_one("equipement", index)
            return "Test d'Arcanes {} contre DD {} : échec — le sort n'est pas recopié et {} est détruit.".format(
                arcana_total, dd, name)
        ok, msg = self.scribe_spell(spell["nom"])
        if not ok:
            return msg
        self.consume_one("equipement", index)
        return "Test d'Arcanes {} contre DD {} : réussite. {} Le parchemin est détruit.".format(arcana_total, dd, msg)

    def _kit_entry(self) -> Optional[dict]:
        return next((e for e in self.ch.equipement if norm(e.get("nom", "")).startswith("trousse de soins")
                     and int(e.get("qte", 0) or 0) > 0), None)

    def healer_kit_left(self) -> int:
        e = self._kit_entry()
        return HEALER_KIT_USES - int(e.get("utilisations", 0) or 0) if e else 0

    def use_healer_kit(self, on_self: bool) -> str:
        """Une utilisation de la trousse : stabilise une créature à 0 PV sans jet de Médecine."""
        e = self._kit_entry()
        if e is None:
            return "Aucune trousse de soins dans le sac."
        msg = ""
        if on_self:
            ch = self.ch
            if ch.pv_actuels == 0:
                msg = self.stabilize().capitalize() + " "
            else:
                msg = "Vous n'êtes pas à 0 PV : la trousse ne fait que panser vos plaies. "
        else:
            msg = "L'allié à 0 PV est stabilisé (sans jet de Médecine). "
        if "Soigneur" in self.chosen_feats() and "stabilis" in norm(msg):   # v58 : don de 2014
            msg += "Don Soigneur : la créature stabilisée regagne aussi 1 PV. "
        return msg + self.spend_healer_kit()

    def spend_healer_kit(self) -> str:
        """Une utilisation de la trousse en moins (retirée du sac quand elle est vide)."""
        e = self._kit_entry()
        if e is None:
            return "Aucune trousse de soins dans le sac."
        e["utilisations"] = int(e.get("utilisations", 0) or 0) + 1
        if e["utilisations"] >= HEALER_KIT_USES:
            e.pop("utilisations", None)
            e["qte"] = int(e.get("qte", 1)) - 1
            if e["qte"] <= 0:
                self.ch.equipement.remove(e)
            return "La trousse est vide (10 utilisations)."
        return "Trousse de soins : {} utilisation{} restante{}.".format(
            self.healer_kit_left(), "s" * (self.healer_kit_left() > 1), "s" * (self.healer_kit_left() > 1))
