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
# v54 : Féral (Changeforme) — forme de métamorphose choisie : (effet actif pendant la métamorphose, texte)
FERAL = "feral"
FERAL_FORMS = {
    "Peau de bête": ("peau_de_bete", "Pendant la métamorphose : +1d6 PV temporaires supplémentaires et +1 à la CA."),
    "Longues dents": ("longues_dents", "Pendant la métamorphose, par une action bonus à chaque tour : attaque à mains "
                                       "nues avec vos crocs, 1d6 + votre modificateur de Force dégâts perforants."),
    "Pas rapides": ("pas_rapides", "Pendant la métamorphose : +3 m de vitesse ; par une réaction, quand une créature "
                                   "termine son tour à 1,50 m ou moins de vous, déplacement de 3 m sans provoquer "
                                   "d'attaque d'opportunité."),
    "Chasse sauvage": ("chasse_sauvage", "Pendant la métamorphose : avantage aux tests de Sagesse, et aucune créature à "
                                         "9 m ou moins n'a l'avantage à ses jets d'attaque contre vous (sauf si vous "
                                         "êtes neutralisé)."),
}
# v54 : Tieffelin (Guide de l'aventurier de la Côte des Épées) — l'Héritage infernal (par défaut) peut être remplacé
# par une variante ; avant, la fiche recevait les sorts des quatre variantes et le vol en même temps
TIEFLING_SCAG = "tieffelin feral"
TIEFLING_TRAIT = "heritage infernal (variante au choix)"
TIEFLING_DEFAULT = "Héritage infernal"
TIEFLING_VARIANTS = {
    "Héritage infernal": "*Thaumaturgie* (sort mineur), *Représailles infernales* (niv. 3, 1/repos long, lancé "
                         "comme un sort de niveau 2), *Ténèbres* (niv. 5, 1/repos long). Charisme.",
    "Langue du diable": "*Moquerie cruelle* (sort mineur), *Charme-personne* (niv. 3, 1/repos long, lancé comme un "
                        "sort de niveau 2), *Discours captivant* (niv. 5, 1/repos long). Charisme.",
    "Feu infernal": "*Thaumaturgie* (sort mineur), *Mains brûlantes* (niv. 3, 1/repos long, lancé comme un sort de "
                    "niveau 2), *Ténèbres* (niv. 5, 1/repos long). Charisme.",
    "Ailé": "Des ailes de chauve-souris : vous avez une vitesse de vol de 9 mètres tant que vous ne portez pas "
            "d'armure lourde (aucun sort).",
}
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
        if norm(race) == "aasimar (multivers)":         # v54 : révélation céleste, choix définitif
            opts = {c["nom"]: c.get("description", "") for c in data.get("capacites", [])
                    if c.get("nom") in ("Âme radieuse", "Consumation radieuse", "Linceul nécrotique")}
            out.append(self._rset("revelation", "Révélation céleste (choix définitif)", 1, opts))
        if norm(race) == FERAL:
            out.append(self._rset("forme_ferale", "Forme de métamorphose", 1,
                                  {k: v[1] for k, v in FERAL_FORMS.items()}))
        if norm(race) == TIEFLING_SCAG:                 # v54 : variante du Guide de la Côte des Épées
            s = self._rset("variante_tieffelin", "Variante de tieffelin (remplace l'Héritage infernal)", 1,
                           dict(TIEFLING_VARIANTS))
            s["chosen"] = s["chosen"] or [TIEFLING_DEFAULT]      # sans choix : la règle de base
            out.append(s)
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
        if norm(race) == FERAL and self.race_choice("forme_ferale"):   # v54 : la forme choisie remplace la liste
            pick = self.race_choice("forme_ferale")[0]
            out = [c for c in out if norm(c.get("nom", "")) != "formes de metamorphose"]
            out.append({"nom": "Forme de métamorphose : " + pick, "description": FERAL_FORMS[pick][1]})
        if norm(race) == TIEFLING_SCAG:                  # v54 : seule la variante choisie (sorts ou vol)
            pick = (self.race_choice("variante_tieffelin") or [TIEFLING_DEFAULT])[0]
            out = [c for c in out if norm(c.get("nom", "")) != TIEFLING_TRAIT]
            out.append({"nom": "Héritage infernal (variante) : " + pick, "description": TIEFLING_VARIANTS[pick]})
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

    def feral_effect(self) -> str:
        """Effet activé par la Métamorphose du Féral : celui de la forme choisie (Peau de bête : +1 CA…)."""
        pick = self.race_choice("forme_ferale") if norm(self.ch.race) == FERAL else []
        return FERAL_FORMS[pick[0]][0] if pick else "metamorphose_ferale"

    def race_spell_ability_choice(self) -> str:
        race = self.ch.race
        if race in LINEAGES:
            pick = self.race_choice("carac_" + LINEAGES[race][0])
            return pick[0] if pick else ""
        if norm(race) == "kobold":
            pick = self.race_choice("carac_kobold")
            return pick[0] if pick else ""
        return ""

    def background_option_sets(self) -> list[dict]:
        """v54 : compétences au choix de l'historique (Hanté, Enquêteur, Agent de faction)."""
        bg = self.db.backgrounds.get(self.ch.historique) or {}
        c = bg.get("competences_choix")
        if not c:
            return []
        fixed = {bg.get("competence_1"), bg.get("competence_2")}
        opts = {o: "" for o in c["options"] if o not in fixed}
        key = "historique:competences"
        chosen = [x for x in (self.ch.options_classe or {}).get(key, []) if x in opts][:c["n"]]
        return [{"key": key, "label": "Historique ({}) : compétence{} au choix".format(
            self.ch.historique, "s" * (c["n"] > 1)), "total": c["n"], "options": opts, "chosen": chosen}]

    # ------------------------------------------------------------------ v54 : maîtrises en double
    def duplicate_skills(self) -> list[str]:
        """Compétences accordées d'office par deux sources (espèce, historique, aptitudes de classe) : la règle
        permet d'en choisir une autre à la place (Manuel des joueurs 2014 ; appliqué aussi en 2024)."""
        bg = self.db.backgrounds.get(self.ch.historique) or {}
        sources = [{self.db.canonical_skill(bg[k]) for k in ("competence_1", "competence_2") if bg.get(k)},
                   set(self._race_skill_names()), set(self.class_skill_grants()) | set(self.subclass_skill_grants())]
        return sorted({x for i, a in enumerate(sources) for b in sources[i + 1:] for x in a & b if x})

    def duplicate_tools(self) -> list[str]:
        """Outils accordés d'office par la classe de départ ET l'historique (Roublard + Criminel : outils de
        voleur ; Druide + Ermite : matériel d'herboriste)."""
        from .tools import CLASS_TOOLS, _key
        if not self.ch.classes:
            return []
        cls = {_key(t): t for t in CLASS_TOOLS.get(self.ch.classes[0]["nom"], [])}
        raw = (self.db.backgrounds.get(self.ch.historique) or {}).get("outil_maitrise", "") or ""
        out = []
        for part in re.split(r",| et ", raw):
            k = _key(part.strip())
            if not k or "choix" in k or "type" in k:
                continue
            hit = next((v for ck, v in cls.items() if ck == k or ck in k or k in ck), None)
            if hit and hit not in out:
                out.append(hit)
        return out

    def duplicate_option_sets(self) -> list[dict]:
        """Choix « Maîtrise de remplacement » pour chaque compétence ou outil en double."""
        out = []
        dup = self.duplicate_skills()
        if dup:
            have = {n for n, st in self.ch.competences.items() if st.get("maitrise")}
            key = "doublon:competences"
            chosen = [x for x in (self.ch.options_classe or {}).get(key, []) if x in self.db.skill_names][:len(dup)]
            opts = {n: "" for n in self.db.skill_names if n not in have or n in chosen}
            out.append({"key": key, "label": "Compétence de remplacement ({} en double)".format(", ".join(dup)),
                        "total": len(dup), "options": opts, "chosen": [c for c in chosen if c in opts]})
        dup = self.duplicate_tools()
        if dup:
            from .tools import GAMES, INSTRUMENTS, _key
            key = "doublon:outils"
            have = {_key(t) for t in self.class_tools()} | {_key(t) for t in self._raw_tool_sources()}
            pool = [t["nom"] for t in self.db.tools] + list(INSTRUMENTS) + list(GAMES)
            chosen = [x for x in (self.ch.options_classe or {}).get(key, []) if x in pool][:len(dup)]
            opts = {n: "" for n in dict.fromkeys(pool) if _key(n) not in have or n in chosen}
            out.append({"key": key, "label": "Outil de remplacement ({} en double)".format(", ".join(dup)),
                        "total": len(dup), "options": opts, "chosen": [c for c in chosen if c in opts]})
        return out

    def duplicate_choice(self, key: str) -> list[str]:
        return list((self.ch.options_classe or {}).get("doublon:" + key, []))

    def race_skill_grants(self) -> set[str]:
        out = set(self.race_choice("kobold_comp")) if self.race_choice("kobold") == ["Ingéniosité"] else set()
        bg = {x for s in self.background_option_sets() for x in s["chosen"]}   # v54 : historique au choix
        dup = {x for x in self.duplicate_choice("competences") if x in set(self.db.skill_names)}   # v54 : doublon
        return out | set(self.race_choice("savoir_astral")) | bg | dup

    def race_choice_modifiers(self) -> list[tuple[str, dict]]:
        out = []
        if "Carapace" in self.race_choice("simic") and \
                (self.db.armors.get(self.ch.armure.get("nom", "")) or {}).get("categorie") != "lourde":
            out.append(("Hybride Simic : Carapace", {"ca": 1}))
        if self.race_choice("lignee_elfe") == ["Elfe des bois"]:
            out.append(("Lignée elfique : Elfe des bois", {"vitesse_bonus": 1.5}))
        return out
