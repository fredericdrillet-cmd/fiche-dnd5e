"""v84 — audit des quinze domaines divins jusqu'au niveau 20 (règles 2014) : ce qui n'avait qu'un texte.

- Lumière : le sort mineur offert ; Tombe : Épargner les mourants (« Stabilisation » dans la bibliothèque) à 9 m par une
  action bonus ; Vie : Guérisseur béni (`blessed_heal`) et Guérison suprême (`supreme_heal`, dés de soins au maximum) ;
- Nature : Frappe divine de froid, de feu ou de foudre au choix ; Tempête : Frappe de l'éclair (`lightning_push`) ;
- Mort : Destruction inéluctable (`pierces`, `pierces_tile`), Faucheur (`reaper` : une seconde cible à 1,50 m) ;
- Ordre : Courroux de l'ordre (marque posée par la Frappe divine) ; Paix : Lien enhardissant (1d4 à un jet par tour) ;
- Savoir : Savoir des âges (maîtrise de la compétence choisie, 10 minutes).
Ce qui touche une autre créature (soins, recul, seconde cible) est appliqué par le site."""
from __future__ import annotations

from .rules import norm

BOND = "lien_enhardissant"
D20_KINDS = ("test", "competence", "sauvegarde", "attaque", "sort")
STRIKES = (("froid", "froid"), ("feu", "feu"), ("foudre", "foudre"))


class ClercMixin:
    """Mélangé à Engine, en premier."""

    def domain(self, frag: str, lvl: int = 1) -> int:
        """Niveau de clerc si le domaine porte `frag` et que l'aptitude de niveau `lvl` est acquise, sinon 0."""
        n = self._sub_level("Clerc", frag)
        return n if n >= lvl else 0

    def cleric_spell(self, spell: dict) -> bool:
        n = norm(spell.get("nom", ""))
        return "Clerc" in (spell.get("classes") or []) or len(self.ch.classes) == 1 or any(
            norm(s.get("nom", "")) == n for s in self.ch.sorts.get("Clerc", []))

    # ------------------------------------------------------------------ soins
    def supreme_heal(self) -> bool:
        """Guérison suprême (Vie 17) : chaque dé de soins d'un sort vaut son maximum."""
        return bool(self.domain("domaine de la vie", 17))

    def blessed_heal(self, spell: dict, level: int = 0) -> int:
        """Guérisseur béni (Vie 6) : PV que vous regagnez en soignant une autre créature avec un sort de niveau 1+."""
        lvl = int(spell.get("niveau") or 0)
        return 2 + max(lvl, int(level or 0)) if lvl and self.domain("domaine de la vie", 6) else 0

    def mortality_circle(self) -> bool:
        """Cercle de mortalité (Tombe 1) : dés de soins au maximum pour une créature à 0 PV."""
        return bool(self.domain("tombe"))

    def spell_resolution(self, name: str, slot_level: int = 0, class_name: str = ""):
        out = super().spell_resolution(name, slot_level, class_name)
        if out and out.get("soins") is not None and self.supreme_heal():
            out["soins"].maximise = True
            out["soins"].note = "Guérison suprême : chaque dé vaut son maximum."
        return out

    # ------------------------------------------------------------------ dégâts
    def pierces(self, spell_name: str) -> str:
        """Destruction inéluctable (Mort 6) : les sorts de clerc ignorent la résistance aux dégâts nécrotiques."""
        spell = self.db.find_spell(spell_name) if spell_name and self.domain("domaine de la mort", 6) else None
        return "nécrotique" if spell and self.cleric_spell(spell) else super().pierces(spell_name)

    def pierces_tile(self, action_id: str) -> str:
        return "nécrotique" if str(action_id).startswith("conduit:") and self.domain("domaine de la mort", 6) else ""

    def reaper(self, spell: dict, level: int = 0) -> bool:
        """Faucheur (Mort 1, amélioré au niveau 17) : ce sort de nécromancie à une seule cible peut en viser deux,
        à 1,50 m ou moins l'une de l'autre."""
        lvl = int(spell.get("niveau") or 0)
        if not self.domain("domaine de la mort", 17 if lvl else 1) or not norm(spell.get("ecole", "")).startswith("necromancie"):
            return False
        return lvl <= 5 and norm(re_edition(spell.get("nom", ""))) in REAPED

    def lightning_push(self) -> float:
        """Frappe de l'éclair (Tempête 6) : mètres dont recule une créature G ou moins blessée par votre foudre."""
        return 3.0 if self.domain("tempete", 6) else 0.0

    def on_hit_options(self, slot, *args, **kw) -> list[dict]:
        out = []
        for o in super().on_hit_options(slot, *args, **kw):
            if o.get("key") != "frappe_divine":
                out.append(o)
            elif self.domain("nature") and self.sheet_edition != 2024:
                out += [dict(o, key="frappe_divine" + (":" + k if k != "froid" else ""), groupe="frappe_divine",
                             label="Frappe divine ({})".format(t), type=t) for k, t in STRIKES]
            elif self.domain("domaine de l'ordre", 17):
                out.append(dict(o, label="Frappe divine et Courroux de l'ordre — la prochaine attaque d'un allié qui la "
                                "touche inflige 2d8 psychiques", marque=("courroux_ordre", "d")))
            else:
                out.append(o)
        return out

    # ------------------------------------------------------------------ états
    def bond_ready(self) -> bool:
        return BOND in (self.ch.effets_actifs or []) and not self.per_turn_used(BOND)

    def niche_modifiers(self) -> list[tuple[str, dict]]:
        out = super().niche_modifiers()
        if self.bond_ready():
            out.append(("Lien enhardissant", {"attaque": ["+1d4"], "tests": {"*": ["+1d4"]}, "js": {"*": ["+1d4"]}}))
        return out

    def tides_advantage(self, spec) -> bool:
        """Le d4 du Lien enhardissant sert au premier d20 du tour (appelé par chaque jet, comme Marées du chaos)."""
        done = super().tides_advantage(spec)
        if spec is not None and getattr(spec, "kind", "") in D20_KINDS and self.bond_ready() and \
                any(t.dice and "Lien enhardissant" in t.label for t in spec.terms):
            self.mark_per_turn(BOND)
            done = True
        return done

    def build_skill_grants(self) -> set[str]:
        out = super().build_skill_grants()
        known = (self.ch.etat_classe or {}).get("savoir_ages")
        return out | {known} if known in set(self.db.skill_names) and "savoir_ages" in self.ch.effets_actifs else out

    # ------------------------------------------------------------------ sorts et tuiles
    def quick_spell(self, spell: dict) -> bool:
        """Épargner les mourants (Tombe) : lancé par une action bonus."""
        return bool(self.domain("tombe")) and norm(re_edition(spell.get("nom", ""))) in SPARE

    def cleric_granted_spells(self) -> list[dict]:
        out = []
        for ok, name, src, usage in ((self.domain("lumiere"), "Lumière", "Domaine de la Lumière", "Sort mineur connu (à volonté)"),
                                     (self.domain("tombe"), "Stabilisation", "Cercle de mortalité",
                                      "Épargner les mourants : action bonus, portée 9 m (à volonté)")):
            sp = self.db.find_spell(name) if ok and self.sheet_edition != 2024 else None
            if sp:
                out.append({"nom": sp["nom"], "niveau": 0, "usage": usage, "source": src, "sort": sp, "categorie": "Clerc",
                            "emplacement": False, "limite": "", "cle": "", "cible": "", "classe": "Clerc", "carac": "Sagesse"})
        return out

    def channel_actions(self, base: dict) -> list[dict]:
        out = super().channel_actions(base)
        for a in out:
            if a["id"] == "conduit:savoir-des-ages":
                now = (self.ch.etat_classe or {}).get("savoir_ages") if "savoir_ages" in self.ch.effets_actifs else ""
                a.update(choix="forme", effet="savoir_ages", options_effet=[
                    {"nom": n, "effet": "savoir_ages", "description": "Maîtrise pendant 10 minutes."} for n in self.db.skill_names
                    if n == now or not (self.ch.competences.get(n) or {}).get("maitrise")] + [
                    {"nom": "Un outil", "effet": "savoir_ages", "description": "Ajoutez votre bonus de maîtrise (+{}) aux tests "
                     "avec l'outil choisi.".format(self.prof)}])
        return out

    def use_class_action(self, action_id: str, slot_level: int = 0, choice: str = "") -> dict:
        res = super().use_class_action(action_id, slot_level, choice)
        if res.get("ok") and action_id == "conduit:savoir-des-ages" and "savoir_ages" in self.ch.effets_actifs:
            self.ch.etat_classe["savoir_ages"] = choice
        if res.get("ok") and action_id == "cap:courroux_tempete" and res.get("degats") is not None:
            res["degats"].damage_type = "tonnerre" if norm(choice) == "tonnerre" else "foudre"
        return res


# Sorts de nécromancie qui ne visent qu'une créature (niveaux 0 à 5)
REAPED = {"contact glacial", "glas", "piqure sapeuse", "blessure", "frayeur", "rayon empoisonne", "cecite/surdite",
          "rayon affaiblissant", "malediction", "fletrissement", "contagion", "deluge d'energie negative", "enervation"}
SPARE = {"stabilisation", "epargner les mourants"}


def re_edition(name: str) -> str:
    return str(name or "").replace(" (2024)", "")
