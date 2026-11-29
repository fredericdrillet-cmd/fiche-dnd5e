"""
Choix d'espèce (v53) — logique pure mélangée à Engine.

Ensembles de choix « espece:… » proposés à l'étape Espèce de l'assistant de création (et à la montée de niveau
quand ils s'agrandissent : Hybride Simic au niveau 5), modifiables dans l'onglet Race :
- lignées 2024 : Elfe (Lignées elfiques), Tieffelin (Héritages fiélons), Gnome (Lignage gnome), Goliath (Ascendance
  gigante) — avec la caractéristique d'incantation (Int, Sag ou Cha) ;
- Kobold (Héritage kobold), Hybride Simic (améliorations aux niveaux 1 et 5), Eladrin (saison, après un repos
  long), Githyanki (Savoir astral, après un repos long).

Les choix produisent des traits « synthétiques » ajoutés aux traits de l'espèce (race_capacities) : les sorts
(*en italique*, niveau requis, 1 fois par repos long, aussi avec les emplacements), les résistances et les actions
sont alors lus par le code habituel (racial_spells, innate_effects, race_actions). Les options non choisies
(Goliath, Gnome) sont retirées des traits.
"""
from __future__ import annotations

import re

from .rules import norm

ABILITIES = ["Intelligence", "Sagesse", "Charisme"]
SLOT_RULE = ("Vous avez toujours ces sorts préparés ; chacun se lance une fois sans emplacement de sort (récupéré "
             "après un repos long), et vous pouvez aussi le lancer avec vos emplacements de sort.")

# espèce : (clé, libellé, {option : texte du trait synthétique})
LINEAGES = {
    "Elfe (2024)": ("lignee_elfe", "Lignée elfique", {
        "Drow": "Tour de magie *Lumières dansantes*. Vision dans le noir portée à 36 m. Niveau 3 : *Lueurs "
                "féeriques* (niveau 3). Niveau 5 : *Ténèbres* (niveau 5). " + SLOT_RULE,
        "Haut elfe": "Tour de magie *Prestidigitation* (remplaçable après un repos long par un tour de magie de "
                     "magicien). Niveau 3 : *Détection de la magie* (niveau 3). Niveau 5 : *Foulée brumeuse* "
                     "(niveau 5). " + SLOT_RULE,
        "Elfe des bois": "Tour de magie *Druidisme*. Votre vitesse passe à 10,50 m. Niveau 3 : *Grande foulée* "
                         "(niveau 3). Niveau 5 : *Passage sans trace* (niveau 5). " + SLOT_RULE}),
    "Tieffelin (2024)": ("heritage_fielon", "Héritage fiélon", {
        "Abyssal": "Tour de magie *Projection empoisonnée*. Vous avez la résistance aux dégâts de poison. Niveau 3 : "
                   "*Rayon empoisonné* (niveau 3). Niveau 5 : *Immobilisation de personne* (niveau 5). " + SLOT_RULE,
        "Chtonien": "Tour de magie *Contact glacial*. Vous avez la résistance aux dégâts nécrotiques. Niveau 3 : "
                    "*Simulacre de vie* (niveau 3). Niveau 5 : *Rayon affaiblissant* (niveau 5). " + SLOT_RULE,
        "Infernal": "Tour de magie *Trait de feu*. Vous avez la résistance aux dégâts de feu. Niveau 3 : "
                    "*Représailles infernales* (niveau 3). Niveau 5 : *Ténèbres* (niveau 5). " + SLOT_RULE}),
    "Gnome": ("lignage_gnome", "Lignage gnome", {
        "Gnome des forêts": "Tour de magie *Illusion mineure*. Sort *Communication avec les animaux*, toujours "
                            "préparé : un nombre de fois égal à votre bonus de maîtrise sans emplacement (récupéré "
                            "après un repos long), et aussi avec vos emplacements de sort.",
        "Gnome des roches": "Tours de magie *Réparation* et *Prestidigitation*. En 10 minutes de Prestidigitation, "
                            "créez un mécanisme d'horlogerie TP (CA 5, 1 PV) qui reproduit un effet du sort ; trois "
                            "au plus, 8 heures chacun."}),
}
# traits des données qui sont des options de lignée (retirés : remplacés par le trait de l'option choisie)
LINEAGE_TRAITS = {"Gnome": {"gnome des forets", "gnome des roches"}}
GOLIATH = "Goliath (2024)"
KOBOLD = {"Ingéniosité": "Maîtrise d'une compétence parmi Arcanes, Escamotage, Investigation, Médecine et Survie.",
          "Défiance": "Avantage aux JS pour éviter ou mettre fin à l'état effrayé.",
          "Sorcellerie draconique": "Un sort mineur de la liste d'ensorceleur (Int, Sag ou Cha)."}
KOBOLD_SKILLS = ["Arcanes", "Escamotage", "Investigation", "Médecine", "Survie"]
SIMIC_1 = {"Raie manta": "En tombant : 30 m de chute en moins pour les dégâts, 60 cm à l'horizontale par 30 cm.",
           "Grimpeur agile": "Vitesse d'escalade égale à votre vitesse de marche.",
           "Adaptation aquatique": "Respiration aquatique et vitesse de nage égale à votre vitesse de marche."}
SIMIC_5 = {"Appendices de saisie": "Attaque à mains nues 1d6 + For contondants, puis empoignade (action bonus).",
           "Carapace": "+1 CA sans armure lourde.",
           "Crachat d'acide": "Action, 9 m : JS de Dextérité ou 2d10 acide (3d10 au niveau 11, 4d10 au niveau 17) ; "
                              "mod. de Constitution fois par repos long."}
SEASONS = {"Automne": "Pas féerique : jusqu'à deux créatures à 3 m sont charmées 1 minute (JS de Sagesse).",
           "Hiver": "Pas féerique : une créature à 1,50 m du départ est effrayée jusqu'à la fin de votre prochain "
                    "tour (JS de Sagesse).",
           "Printemps": "Pas féerique : vous pouvez téléporter une créature consentante à 1,50 m à la place.",
           "Été": "Pas féerique : dégâts de feu (mod. de la caractéristique choisie) aux créatures à 1,50 m de "
                  "l'arrivée."}


def _goliath_options(race: dict) -> dict:
    return {c["nom"]: c.get("description", "") for c in race.get("capacites", [])
            if re.search(r"\(geants? ", norm(c.get("nom", "")))}


class RaceChoicesMixin:
    """Mélangé à Engine."""

    def _rc(self, key: str, n: int = 1) -> list[str]:
        return list((self.ch.options_classe or {}).get("espece:" + key, []))[:n]

    def _rset(self, key: str, label: str, total: int, options: dict) -> dict:
        return {"key": "espece:" + key, "label": label, "total": total, "options": options,
                "chosen": [c for c in self._rc(key, total) if c in options]}

    def race_option_sets(self) -> list[dict]:
        out = []
        race = self.ch.race
        data = self.db.races.get(race) or {}
        lvl = self.total_level
        if race in LINEAGES and (race != "Gnome" or str(data.get("edition", "")) == "2024"):
            key, label, opts = LINEAGES[race]
            out.append(self._rset(key, label, 1, {k: v.split(SLOT_RULE)[0] for k, v in opts.items()}))
            out.append(self._rset("carac_" + key, label + " : caractéristique d'incantation", 1,
                                  {a: "" for a in ABILITIES}))
        if race == GOLIATH:
            out.append(self._rset("ascendance_gigante", "Ascendance gigante (bonus de maîtrise fois / repos long)", 1,
                                  _goliath_options(data)))
        if norm(race) == "kobold":
            out.append(self._rset("kobold", "Héritage kobold", 1, dict(KOBOLD)))
            pick = self._rc("kobold")
            if pick == ["Ingéniosité"]:
                out.append(self._rset("kobold_comp", "Ingéniosité : compétence", 1, {s: "" for s in KOBOLD_SKILLS}))
            elif pick == ["Sorcellerie draconique"]:
                opts = {s["nom"]: "" for s in self.db.spells_for_class("Ensorceleur") if s["niveau"] == 0
                        and self.allowed(s)}
                out.append(self._rset("kobold_sort", "Sorcellerie draconique : sort mineur", 1, opts))
                out.append(self._rset("carac_kobold", "Sorcellerie draconique : caractéristique", 1,
                                      {a: "" for a in ABILITIES}))
        if norm(race) == "hybride simic":
            opts = dict(SIMIC_1)
            if lvl >= 5:
                opts.update(SIMIC_5)
            out.append(self._rset("simic", "Améliorations simic (une au niveau 1, une de plus au niveau 5)",
                                  1 + (lvl >= 5), opts))
        if norm(race) == "eladrin":
            out.append(self._rset("saison", "Saison de l'eladrin (après un repos long)", 1, dict(SEASONS)))
        if norm(race) == "githyanki":
            out.append(self._rset("savoir_astral", "Savoir astral : compétence (après un repos long)", 1,
                                  {s: "" for s in self.db.skill_names}))
        return out

    # ------------------------------------------------------------------ effets
    def race_choice(self, key: str) -> list[str]:
        s = next((x for x in self.race_option_sets() if x["key"] == "espece:" + key), None)
        return list(s["chosen"]) if s else []

    def race_choice_traits(self, traits: list[dict]) -> list[dict]:
        """Traits de l'espèce après les choix : options non choisies retirées, traits des options ajoutés."""
        race = self.ch.race
        data = self.db.races.get(race) or {}
        out = list(traits)
        if race == GOLIATH:
            opts = _goliath_options(data)
            pick = self.race_choice("ascendance_gigante")
            out = [c for c in out if c.get("nom") not in opts or (pick and c.get("nom") in pick)]
            for i, c in enumerate(out):                  # l'option choisie : bonus de maîtrise fois / repos long
                if c.get("nom") in pick:
                    out[i] = dict(c, description=c.get("description", "") + " Utilisable un nombre de fois égal à "
                                  "votre bonus de maîtrise ; utilisations récupérées après un repos long.")
        if race in LINEAGES and (race != "Gnome" or str(data.get("edition", "")) == "2024"):
            key, label, opts = LINEAGES[race]
            drop = LINEAGE_TRAITS.get(race, set())
            out = [c for c in out if norm(c.get("nom", "")) not in drop]
            for pick in self.race_choice(key):
                out.append({"nom": "{} : {}".format(label, pick), "description": opts[pick]})
        if norm(race) == "kobold" and self.race_choice("kobold") == ["Sorcellerie draconique"]:
            for name in self.race_choice("kobold_sort"):
                out.append({"nom": "Sorcellerie draconique", "description": "Tour de magie *{}*.".format(name)})
        if norm(race) == "hybride simic":                 # v53 : vitesses d'escalade / de nage des améliorations
            for pick in self.race_choice("simic"):
                if pick in SIMIC_1:
                    out.append({"nom": "Amélioration simic : " + pick, "description": SIMIC_1[pick]})
        if norm(race) == "hybride simic" and "Crachat d'acide" in self.race_choice("simic"):
            lvl = self.total_level
            dice = "4d10" if lvl >= 17 else "3d10" if lvl >= 11 else "2d10"
            out.append({"nom": "Crachat d'acide", "description": (
                "Par une action, une créature à 9 m fait un jet de sauvegarde de Dextérité (DD 8 + votre bonus de "
                "maîtrise + votre modificateur de Constitution) ou subit {} dégâts d'acide. Utilisable un nombre "
                "de fois égal à votre modificateur de Constitution (minimum 1) par repos long.").format(dice)})
        return out

    def race_spell_ability_choice(self) -> str:
        race = self.ch.race
        if race in LINEAGES:
            pick = self.race_choice("carac_" + LINEAGES[race][0])
            return pick[0] if pick else ""
        if norm(race) == "kobold":
            pick = self.race_choice("carac_kobold")
            return pick[0] if pick else ""
        return ""

    def race_skill_grants(self) -> set[str]:
        out = set(self.race_choice("kobold_comp")) if self.race_choice("kobold") == ["Ingéniosité"] else set()
        return out | set(self.race_choice("savoir_astral"))

    def race_choice_modifiers(self) -> list[tuple[str, dict]]:
        out = []
        if "Carapace" in self.race_choice("simic") and \
                (self.db.armors.get(self.ch.armure.get("nom", "")) or {}).get("categorie") != "lourde":
            out.append(("Hybride Simic : Carapace", {"ca": 1}))
        if self.race_choice("lignee_elfe") == ["Elfe des bois"]:
            out.append(("Lignée elfique : Elfe des bois", {"vitesse_bonus": 1.5}))
        return out
