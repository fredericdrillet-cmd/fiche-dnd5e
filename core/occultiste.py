"""v89 — audit des quatorze patrons de l'occultiste jusqu'au niveau 20 (règles 2014) : ce qui n'avait qu'un texte.

- Maléfice : +1d6 nécrotique à toute attaque qui touche la cible maudite, Décharge occulte comprise ;
- Lame maudite : Malédiction de la Lame (bonus de maîtrise aux dégâts, critique sur 19-20, PV à sa mort), Maître des maléfices ;
- Fiélon : Bénédiction du ténébreux ; Traversée des enfers, dont les dégâts tombent au retour ;
- Céleste : Âme rayonnante (Charisme aux dégâts de feu et radiants d'un sort) ;
- Moissonneur : Toucher de la faucheuse, Moisson d'âmes, Avatar de la Mort (résistance nécrotique ignorée) ;
- Mort-vivant : Touché par la tombe, Carapace nécrotique (immunité en Forme d'effroi).
Ce qui touche une autre créature est appliqué par le site (web/patrons.py)."""
from __future__ import annotations

from typing import Optional

from .rules import norm

# sorts de concentration qui marquent une créature : {sort : (marque de la carte, armes seulement)}
HEXES = {"malefice": ("malefice_cible", False), "marque du chasseur": ("marque_chasseur", True)}
CURSE = "malediction_lame"
REAP = "cap:toucher_faucheuse"
REAPED = ("contact glacial", "glas", "piqure sapeuse")
RADIANT = ("radiant", "feu")


class OccultisteMixin:
    """Mélangé à Engine, en premier."""

    hit_marks: Optional[dict] = None                      # carte, en combat : {marque : la cible la porte ?} ; marque absente : inconnu

    def patron(self, frag: str, lvl: int = 1) -> int:
        """Niveau d'occultiste si le patron porte `frag` (règles 2014) et que l'aptitude de niveau `lvl` est acquise, sinon 0."""
        if self.sheet_edition == 2024 or not self.class_level("Occultiste"):
            return 0
        n = self._sub_level("Occultiste", frag)
        return n if n >= lvl else 0

    # ------------------------------------------------------------------ au toucher
    def hex_spell(self) -> str:
        """« malefice » ou « marque du chasseur » si la concentration le tient, sinon ''."""
        name = norm(str(self.ch.concentration or "").replace(" (2024)", ""))
        return name if name in HEXES else ""

    def on_hit_options(self, slot=None, riders=None, crit: bool = False, psy: bool = False) -> list[dict]:
        out = super().on_hit_options(slot, riders, crit, psy)
        name, known = self.hex_spell(), self.hit_marks or {}
        if name:
            mark, arms = HEXES[name]
            key = "conc:" + name
            if not slot and not arms and not any(o["key"] == key for o in out):
                out.append({"key": key, "label": "Maléfice (nécrotiques)", "dice": "1d6", "cout": "sort de concentration actif",
                            "action": "", "niveau": 0, "type": ""})
            if mark in known:                             # la carte sait qui est maudit
                out = [dict(o, coche=True) if o["key"] == key else o for o in out if o["key"] != key or known[mark]]
        if self.patron("lame maudite") and known.get(CURSE, True):
            out.append({"key": CURSE, "label": "Malédiction de la Lame maudite" + (
                "" if CURSE in known else " (si c'est la créature maudite ; un 19 naturel est alors un critique)"),
                "dice": str(self.prof), "cout": "", "action": "", "niveau": 0, "coche": CURSE in known})
        if self.patron("mort-vivant", 6) and not self.per_turn_used("touche_tombe"):
            form = "forme_effroi" in self.ch.effets_actifs
            out.append({"key": "touche_tombe", "label": "Touché par la tombe — les dégâts deviennent nécrotiques" + (
                ", avec un dé de dégâts de plus (Forme d'effroi)" if form else ""), "dice": "", "cout": "une fois par tour", "action": "",
                "niveau": 0, "tour": "touche_tombe", "convertit": "nécrotique", "de_plus": form})
        if self.hit_marks is not None:                    # Traversée des enfers : les dégâts tombent au retour
            out = [dict(o, dice="", sans_des=True) if o["key"] == "cap:traversee_enfers" else o for o in out]
        return out

    def cursed_crit(self, marks) -> bool:
        """Malédiction de la Lame : critique sur 19-20 contre la créature maudite."""
        return bool((marks or {}).get(CURSE)) and bool(self.patron("lame maudite"))

    def curse_bonus(self) -> int:
        return self.prof if self.patron("lame maudite") else 0

    # ------------------------------------------------------------------ sorts
    def spell_damage_bonus(self, spell: dict) -> list[tuple[str, int]]:
        out = super().spell_damage_bonus(spell)
        if self.patron("le celeste", 6) and any(t in norm(str(spell.get("type_degats") or "")) for t in RADIANT):
            out.append(("Âme rayonnante (Charisme, une seule cible)", max(0, self.mod("Charisme"))))
        return out

    def reaper(self, spell: dict, level: int = 0) -> bool:
        if self.etat.get("faucheuse") and self.reap_spell(spell):
            return True
        return super().reaper(spell, level)

    def reap_spell(self, spell: dict) -> bool:
        """Ce sort mineur nécrotique à cible unique peut-il profiter du Toucher de la faucheuse ?"""
        return bool(self.patron("moissonneur")) and not int(spell.get("niveau") or 0) and \
            norm(str(spell.get("nom") or "").replace(" (2024)", "")) in REAPED

    def pierces(self, spell_name: str) -> str:
        if "avatar_mort" in self.ch.effets_actifs and self.patron("moissonneur", 14):
            return "nécrotique"
        return super().pierces(spell_name)

    # ------------------------------------------------------------------ défenses
    def subclass_modifiers(self) -> list[tuple[str, dict]]:
        out = super().subclass_modifiers()
        if self.patron("mort-vivant", 10) and "forme_effroi" in self.ch.effets_actifs:
            out.append(("Carapace nécrotique", {"immunites": ["nécrotique"]}))
        return out

    # ------------------------------------------------------------------ morts
    def dark_blessing(self) -> int:
        """Bénédiction du ténébreux : PV temporaires quand vous réduisez une créature hostile à 0 PV ; 0 sinon."""
        lvl = self.patron("le fielon")
        if not lvl:
            return 0
        n = max(1, self.mod("Charisme") + lvl)
        self.apply_temp_hp(n)
        return n

    def curse_heal(self) -> int:
        """Malédiction de la Lame : PV regagnés à la mort de la créature maudite."""
        lvl = self.patron("lame maudite")
        return self.heal(max(1, lvl + self.mod("Charisme"))) if lvl and not self.at_zero() else 0

    def soul_harvest(self) -> str:
        """Moisson d'âmes (6) : l'emplacement de pacte (ou les PV temporaires) ; '' si rien."""
        if not self.patron("moissonneur", 6) or self.at_zero():
            return ""
        res = self.use_class_action("cap:moisson_ames")
        return str(res.get("message") or "Moisson d'âmes.") if res.get("ok") else ""

    # ------------------------------------------------------------------ tuiles
    def use_class_action(self, action_id: str, slot_level: int = 0, choice: str = "") -> dict:
        res = super().use_class_action(action_id, slot_level, choice)
        if res.get("ok") and action_id == REAP and self.patron("moissonneur"):
            self.etat["faucheuse"] = 1
            res["message"] = "Toucher de la faucheuse : votre prochain sort mineur nécrotique de ce tour (Contact glacial, Glas, Piqûre " \
                             "sapeuse) vise aussi une seconde créature à 1,50 m de la première."
        return res

    def reap_done(self) -> None:
        self.etat.pop("faucheuse", None)

    def new_round(self) -> list[str]:
        self.reap_done()
        return super().new_round()

    def subclass_after_rest(self, long: bool) -> None:
        super().subclass_after_rest(long)
        self.reap_done()
