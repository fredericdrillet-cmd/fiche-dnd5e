"""
Choix de construction des classes et sous-classes (v53) — logique pure mélangée à Engine.

Chaque choix fait à la création ou à la montée de niveau est un ensemble de `option_sets()` : l'assistant de montée
de niveau le propose dès que son nombre de choix augmente au niveau gagné (Engine.level_option_keys), et l'onglet
Options permet de le modifier. Les choix « changeables au repos » (2024) sont aussi modifiables à tout moment.

- Rôdeur Chasseur (2014 : 4 choix ; 2024 : 2 choix changeables au repos) — les tuiles suivent l'option choisie ;
- Rôdeur 2014 : ennemis jurés et terrains de prédilection (sauf options de Tasha qui les remplacent) ;
- Barde : Secrets magiques (2014 : sorts de n'importe quelle liste ; 2024 : listes de clerc, druide et magicien) ;
- Occultiste : Arcanum mystique (un sort de niveau 6 à 9, une fois par repos long) ;
- Magicien : Sorts de prédilection (niveau 20), Liaison élémentaire ; sorts offerts des « … érudit » (2024) :
  quota du grimoire augmenté (erudit_bonus) ;
- Moine Kensei : armes de kensei (armes de moine) ;
- compétences, outils et langues au choix des sous-classes (Domaine du Savoir, de la Nature, de l'Ordre, Cavalier,
  Samouraï, Vagabond féerique, Disciple martial, Disciple de la guerre…).
"""
from __future__ import annotations

from typing import Optional

from .rules import norm
from .engine_extras import _batch_memo

HUNTER_2014 = [
    ("chasseur_proie", 3, "Proie du chasseur", {
        "Tueur de colosses": "Une fois par tour, +1d8 dégâts contre une créature déjà blessée.",
        "Tueur de géants": "Réaction : une créature G ou plus à 1,50 m vous attaque — attaquez-la juste après.",
        "Briseur de hordes": "Une fois par tour, une attaque de plus contre une autre créature à 1,50 m de la cible."}),
    ("chasseur_tactique", 7, "Tactique défensive", {
        "Échapper à la horde": "Désavantage aux attaques d'opportunité contre vous.",
        "Défense contre les attaques multiples": "Touché : +4 CA contre les attaques suivantes de cette créature "
                                                 "pendant le tour.",
        "Volonté d'acier": "Avantage aux JS contre l'état effrayé."}),
    ("chasseur_attaque", 11, "Attaque multiple", {
        "Volée": "Action : une attaque à distance contre chaque créature à 3 m d'un point visible.",
        "Attaque tourbillonnante": "Action : une attaque au corps à corps contre chaque créature choisie à 1,50 m."}),
    ("chasseur_defense", 15, "Défense de chasseur supérieure", {
        "Dérobade": "JS de Dextérité pour moitié : aucun dégât en cas de réussite, moitié en cas d'échec.",
        "Résister à la marée": "Réaction : une attaque au corps à corps ratée contre vous vise une autre créature.",
        "Esquive instinctive": "Réaction : dégâts d'une attaque qui vous touche réduits de moitié."}),
]
HUNTER_2024 = [
    ("chasseur_proie", 3, "Proie du chasseur (changeable au repos)", {
        "Tueur de colosses": "Une fois par tour, +1d8 dégâts contre une créature qui a perdu des PV.",
        "Briseur de hordes": "Une fois par tour, une attaque de plus contre une autre créature à 1,50 m de la cible."}),
    ("chasseur_tactique", 7, "Tactiques défensives (changeable au repos)", {
        "Échapper à la horde": "Désavantage aux attaques d'opportunité contre vous.",
        "Défense contre les attaques multiples": "Une créature qui vous touche a le désavantage à ses autres "
                                                 "attaques contre vous ce tour-ci."}),
]
ENEMIES = ["Aberrations", "Bêtes", "Célestes", "Créatures artificielles", "Dragons", "Élémentaires", "Fées",
           "Fiélons", "Géants", "Monstruosités", "Morts-vivants", "Plantes", "Vases",
           "Humanoïdes (deux espèces au choix)"]
TERRAINS = ["Arctique", "Côte", "Désert", "Forêt", "Marais", "Montagne", "Prairie", "Outreterre"]
ELEMENTS = ["Feu", "Froid", "Foudre", "Acide"]
SKILLS_ALL = None                                    # toutes les compétences de la base

# (classe, fragment de sous-classe, édition (0 = les deux), niveau, clé, libellé, nombre, options)
SUB_SKILLS = [
    ("Clerc", "savoir", 2014, 1, "savoir_clerc", "Bénédictions du savoir : compétences", 2,
     ["Arcanes", "Histoire", "Nature", "Religion"]),
    ("Clerc", "nature", 2014, 1, "nature_clerc", "Acolyte de la nature : compétence", 1,
     ["Dressage", "Nature", "Survie"]),
    ("Clerc", "ordre", 2014, 1, "ordre_clerc", "Maîtrises de l'Ordre : compétence", 1,
     ["Intimidation", "Persuasion"]),
    ("Guerrier", "cavalier", 2014, 3, "cavalier_comp", "Maîtrise supplémentaire (Cavalier) : compétence", 1,
     ["Dressage", "Histoire", "Perspicacité", "Représentation", "Persuasion", "Une langue (à la place)"]),
    ("Guerrier", "samourai", 2014, 3, "samourai_comp", "Maîtrise supplémentaire (Samouraï) : compétence", 1,
     ["Histoire", "Perspicacité", "Représentation", "Persuasion", "Une langue (à la place)"]),
    ("Guerrier", "archer arcanique", 2014, 3, "archer_comp", "Savoir de l'archer arcanique : compétence", 1,
     ["Arcanes", "Nature"]),
    ("Rôdeur", "vagabond", 0, 3, "vagabond_comp", "Charme de l'autre monde : compétence", 1,
     ["Persuasion", "Représentation", "Tromperie"]),
    ("Guerrier", "maitre de guerre", 2024, 3, "disciple_martial_comp", "Disciple martial : compétence", 1,
     ["Acrobaties", "Athlétisme", "Dressage", "Histoire", "Intimidation", "Perception", "Persuasion",
      "Perspicacité", "Survie"]),
]
ARTISAN_TOOLS = ["Matériel d'alchimiste", "Matériel de brasseur", "Matériel de calligraphe", "Outils de bijoutier",
                 "Outils de bricoleur", "Outils de cartographe", "Outils de charpentier", "Outils de cordonnier",
                 "Outils de forgeron", "Outils de maçon", "Outils de menuisier", "Outils de peintre",
                 "Outils de potier", "Outils de souffleur de verre", "Outils de tanneur", "Outils de tisserand",
                 "Ustensiles de cuisinier"]
SUB_TOOLS = [("Guerrier", "maitre de guerre", 0, 3, "disciple_outil", "Disciple de la guerre : outils d'artisan", 1),
             ("Moine", "kensei", 2014, 3, "kensei_outil", "Voie du kensei : outil", 1),
             ("Roublard", "conspirateur", 2014, 3, "conspirateur_jeu", "Maître des intrigues : type de jeu", 1)]
TOOL_OPTIONS = {"kensei_outil": ["Matériel de calligraphe", "Outils de peintre"],
                "conspirateur_jeu": ["Jeu de dés", "Jeu de cartes", "Échecs des dragons", "Jeu des trois dragons", "Osselets"]}
# sorts mineurs offerts : (classe, fragment, édition, niveau, clé, libellé, nombre, liste, école imposée)
SUB_CANTRIPS = [
    ("Clerc", "nature", 2014, 1, "nature_mineur", "Acolyte de la nature : sort mineur de druide", 1, "Druide", ""),
    ("Clerc", "mort", 2014, 1, "faucheur_mineur", "Faucheur : sort mineur de nécromancie", 1, "", "necromancie"),
    ("Clerc", "arcane", 2014, 1, "arcane_mineurs", "Initié aux arcanes : sorts mineurs de magicien", 2, "Magicien", ""),
    ("Guerrier", "archer arcanique", 2014, 3, "archer_mineur", "Savoir de l'archer arcanique : sort mineur", 1,
     ("Prestidigitation", "Druidisme"), ""),
    ("Barbare", "geant", 2014, 3, "geant_mineur", "Pouvoir des géants : sort mineur", 1, ("Druidisme", "Thaumaturgie"), ""),
    ("Druide", "cercle de la terre", 2014, 2, "terre_mineur", "Sort mineur de druide supplémentaire", 1, "Druide", ""),
]
DIVINE_AFFINITY = {"Bien": "Soins", "Mal": "Blessure", "Loi": "Bénédiction", "Chaos": "Fléau",
                   "Neutralité": "Protection contre le mal et le bien"}
BESTIAL_SOUL = {"Nage": "Vitesse de nage égale à votre vitesse, respiration aquatique.",
                "Escalade": "Vitesse d'escalade égale à votre vitesse, escalade des surfaces difficiles.",
                "Saut": "Après un déplacement de 1,50 m, un saut plus long (test de Force (Athlétisme))."}
COSMIC_PHASES = {"Solaire": "Lumière ; +1d4 feu ou radiant une fois par tour.",
                 "Lunaire": "PV temporaires (1d4 + niveau du sort) à une créature à 9 m.",
                 "Vide": "Téléportation de 3 m après un sort de niveau 1+ (action bonus)."}
DRACONIC_TYPES = ["Acide", "Froid", "Feu", "Foudre", "Poison"]
SCHOLARS_2024 = {"abjurateur": "abjuration", "devin": "divination", "evocateur": "evocation",
                 "illusionniste": "illusion"}


def _school(spell: dict) -> str:
    return norm(spell.get("ecole", "") or "")


class BuildChoicesMixin:
    """Mélangé à Engine."""

    def _chosen(self, key: str, n: int) -> list[str]:
        return list((self.ch.options_classe or {}).get(key, []))[:n]

    def _sub_of(self, cls: str) -> str:
        e = self.ch.find_class(cls)
        return norm(e.get("sous_classe", "")) if e else ""

    def _set(self, key: str, label: str, total: int, options: dict) -> dict:
        return {"key": key, "label": label, "total": total, "options": options,
                "chosen": [c for c in self._chosen(key, total) if c in options]}

    # ------------------------------------------------------------------ ensembles de choix
    @_batch_memo                                         # v54 : appelé ~2000 fois par rafraîchissement
    def build_option_sets(self) -> list[dict]:
        out = []
        ed = getattr(self, "sheet_edition", 2014)
        ranger = self.class_level("Rôdeur")
        if ranger >= 3 and "chasseur" in self._sub_of("Rôdeur"):
            for key, lvl, label, opts in (HUNTER_2024 if ed == 2024 else HUNTER_2014):
                if ranger >= lvl:
                    out.append(self._set(key, label + " (Chasseur)", 1, dict(opts)))
        if ranger and ed != 2024:
            if not self.has_tasha("ennemi favori"):
                n = 1 + (ranger >= 6) + (ranger >= 14)
                out.append(self._set("ennemis_jures", "Ennemis jurés (Rôdeur)", n, {x: "" for x in ENEMIES}))
            if not self.has_tasha("explorateur expert"):
                n = 1 + (ranger >= 6) + (ranger >= 10)
                out.append(self._set("terrains_predilection", "Terrains de prédilection (Rôdeur)", n,
                                     {x: "" for x in TERRAINS}))
        out += self._spell_choice_sets(ed)
        monk = self.class_level("Moine")
        if monk >= 3 and "kensei" in self._sub_of("Moine") and ed != 2024:
            n = 2 + (monk >= 6) + (monk >= 11) + (monk >= 17)
            names = [w["nom"] for w in self.db.weapons.values() if w["nom"] != "Mains nues"
                     and (not {"lourde", "speciale"} & {norm(p) for p in w.get("proprietes", [])}
                          or w["nom"] == "Arc long")]        # l'arc long est explicitement autorisé
            out.append(self._set("armes_kensei", "Armes de kensei (une de corps à corps, une à distance au départ)",
                                 n, {x: "" for x in sorted(names)}))
        wiz = self.class_level("Magicien")
        if wiz >= 2 and "liaison elementaire" in self._sub_of("Magicien"):
            out.append(self._set("element_liaison", "Affinité élémentaire (changeable à chaque niveau)", 1,
                                 {x: "" for x in ELEMENTS}))
        for cls, frag, edition, lvl, key, label, n, opts in SUB_SKILLS:
            if self.class_level(cls) >= lvl and frag in self._sub_of(cls) and edition in (0, ed):
                out.append(self._set(key, label, n, {x: "" for x in opts}))
        out += self._rest_and_creation_sets(ed)
        if self.class_level("Guerrier") >= 7 and "dragon pourpre" in self._sub_of("Guerrier") and (
                (self.ch.competences.get("Persuasion") or {}).get("maitrise") or "Persuasion" in self.ch.competences_historique):
            out.append(self._set("emissaire_comp", "Émissaire royal : compétence (Persuasion déjà maîtrisée)", 1,   # v81
                                 {x: "" for x in ("Dressage", "Perspicacité", "Intimidation", "Représentation")}))
        f = self.ch.find_class("Guerrier")
        if f and f["niveau"] >= 7 and "samourai" in self._sub_of("Guerrier") and \
                self.ch.classes[0]["nom"] in ("Clerc", "Druide", "Magicien", "Moine", "Occultiste", "Paladin"):
            out.append(self._set("courtisan_js", "Courtisan élégant : JS (Sagesse déjà maîtrisée)", 1,
                                 {"Intelligence": "", "Charisme": ""}))
        for cls, frag, edition, lvl, key, label, n in SUB_TOOLS:
            if self.class_level(cls) >= lvl and frag in self._sub_of(cls) and edition in (0, ed):
                out.append(self._set(key, label, n, {x: "" for x in TOOL_OPTIONS.get(key, ARTISAN_TOOLS)}))
        return out

    def _rest_and_creation_sets(self, ed: int) -> list[dict]:
        out = []
        barb = self.class_level("Barbare")
        if barb >= 6 and "bete" in self._sub_of("Barbare") and ed != 2024:
            out.append(self._set("ame_bestiale", "Âme bestiale (changeable après un repos)", 1, dict(BESTIAL_SOUL)))
        if self.college("esprits", 6):                   # v83
            out.append(self._set("seance_spirituelle", "Séance spirituelle : sort appris (changeable après un repos long)", 1,
                                 self.seance_options()))
        rogue = self.class_level("Roublard")
        if rogue >= 3 and "fantome" in self._sub_of("Roublard"):
            opts = {n: "Compétence" for n in self.db.skill_names}
            opts.update({t: "Outil" for t in ARTISAN_TOOLS})
            out.append(self._set("murmures_defunts", "Murmures des défunts (changeable après un repos)", 1, opts))
        sorc = self.class_level("Ensorceleur")
        if sorc >= 1 and "cosmique" in self._sub_of("Ensorceleur"):
            out.append(self._set("phase_cosmique", "Alignement astronomique (après un repos long)", 1,
                                 dict(COSMIC_PHASES)))
        if sorc >= 1 and "ame divine" in self._sub_of("Ensorceleur") and ed != 2024:
            out.append(self._set("affinite_divine", "Affinité divine (sort offert)", 1,
                                 {k: "Sort : " + v for k, v in DIVINE_AFFINITY.items()}))
        if sorc >= 6 and "draconique" in self._sub_of("Ensorceleur") and ed == 2024:
            out.append(self._set("affinite_draconique", "Affinité élémentaire : type de dégâts", 1,
                                 {x: "" for x in DRACONIC_TYPES}))
        e = self.ch.find_class("Druide")
        if e and self.land_terrains(e):
            terr = self.land_terrains(e)
            chosen = self._chosen("terrain_cercle", 1) or ([e["terrain"]] if e.get("terrain") in terr else [])
            out.append({"key": "terrain_cercle", "label": "Terrain du Cercle de la Terre" + (
                " (changeable après un repos long)" if ed == 2024 else " (définitif)"), "total": 1,
                "options": {t: ", ".join(v[:6]) for t, v in terr.items()}, "chosen": [c for c in chosen if c in terr]})
        for cls, frag, edition, lvl, key, label, n, lst, school in SUB_CANTRIPS:
            if self.class_level(cls) >= lvl and frag in self._sub_of(cls) and edition in (0, ed):
                pool = [x for x in self.db.all_spells() if x["nom"] in lst] if isinstance(lst, tuple) else \
                    self.db.spells_for_class(lst) if lst else self.db.all_spells()
                opts = {x["nom"]: "" for x in pool if x["niveau"] == 0 and self.allowed(x)
                        and (not school or school in _school(x))}
                out.append(self._set(key, label, n, opts))
        cleric = self.class_level("Clerc")
        if cleric >= 17 and "arcane" in self._sub_of("Clerc") and ed != 2024:
            opts = {x["nom"]: "Niveau {}".format(x["niveau"]) for x in self.db.spells_for_class("Magicien")
                    if 6 <= x["niveau"] <= 9 and self.allowed(x)}
            out.append(self._set("maitrise_arcanes", "Maîtrise des arcanes (un sort de magicien de niveau 6, 7, 8 et 9)",
                                 4, opts))
        bard = self.class_level("Barde")
        if bard >= 6 and "savoir" in self._sub_of("Barde") and ed == 2024:
            top = (self.caster("Barde") or {}).get("niveau_max", 0)
            opts = {x["nom"]: "Niveau {}".format(x["niveau"]) for lst in ("Clerc", "Druide", "Magicien")
                    for x in self.db.spells_for_class(lst) if x["niveau"] <= top and self.allowed(x)}
            out.append(self._set("decouvertes_magiques", "Découvertes magiques (clerc, druide ou magicien)", 2, opts))
        return out

    def _spell_choice_sets(self, ed: int) -> list[dict]:
        out = []
        bard = self.class_level("Barde")
        if ed != 2024:
            n = 2 * ((bard >= 10) + (bard >= 14) + (bard >= 18))
            if bard >= 6 and "savoir" in self._sub_of("Barde"):
                n += 2                                     # Secrets magiques supplémentaires (Collège du savoir)
            if n:
                top = (self.caster("Barde") or {}).get("niveau_max", 0)
                known = {s.get("nom") for s in self.ch.sorts.get("Barde", [])}   # v83 : pas un sort déjà connu
                mine = (self.ch.options_classe or {}).get("secrets_magiques") or []
                opts = {s["nom"]: "Niveau {} — {}".format(s["niveau"], ", ".join(s.get("classes", [])[:4]))
                        for s in self.db.all_spells() if s["niveau"] <= top and self.allowed(s)
                        and (s["nom"] not in known or s["nom"] in mine)}
                out.append(self._set("secrets_magiques", "Secrets magiques (sorts de n'importe quelle classe)", n,
                                     opts))
        lock = self.class_level("Occultiste")
        for lvl, sl in ((11, 6), (13, 7), (15, 8), (17, 9)):
            if lock >= lvl:
                opts = {s["nom"]: "" for s in self.db.spells_for_class("Occultiste") if s["niveau"] == sl
                        and self.allowed(s)}
                out.append(self._set("arcanum_{}".format(sl), "Arcanum mystique (sort de niveau {})".format(sl), 1,
                                     opts))
        wiz = self.class_level("Magicien")
        if wiz >= 20:
            opts = {s["nom"]: "" for s in self.db.spells_for_class("Magicien") if s["niveau"] == 3 and self.allowed(s)}
            out.append(self._set("sorts_predilection", "Sorts de prédilection (deux sorts de niveau 3)", 2, opts))
        return out

    # ------------------------------------------------------------------ effets des choix
    def build_choice(self, key: str) -> list[str]:
        s = next((x for x in self.build_option_sets() if x["key"] == key), None)
        return list(s["chosen"]) if s else []

    def build_skill_grants(self) -> set[str]:
        out: set[str] = set()
        keys = {k for _c, _f, _e, _l, k, *_ in SUB_SKILLS} | {"murmures_defunts", "emissaire_comp"}
        if self.class_level("Guerrier") >= 7 and "dragon pourpre" in self._sub_of("Guerrier"):
            out.add("Persuasion")                        # Émissaire royal
        for s in self.build_option_sets():
            if s["key"] in keys:
                out |= {c for c in s["chosen"] if c in set(self.db.skill_names)}
        return out

    def build_tool_grants(self) -> list[str]:
        keys = {k for _c, _f, _e, _l, k, _lab, _n in SUB_TOOLS} | {"murmures_defunts"}
        return [t for s in self.build_option_sets() if s["key"] in keys for t in s["chosen"]
                if t in ARTISAN_TOOLS or t in TOOL_OPTIONS["conspirateur_jeu"]]

    def kensei_weapons(self) -> list[str]:
        return self.build_choice("armes_kensei")

    def tile_choice_ok(self, t: dict) -> bool:
        """Tuile réservée à une option (« choix » : (clé, option)) : visible si l'option est choisie, ou si rien
        n'est encore choisi (anciennes fiches)."""
        need = t.get("choix")
        if not need:
            return True
        s = next((x for x in self.build_option_sets() if x["key"] == need[0]), None)
        if s is None:
            return False
        return not s["chosen"] or need[1] in s["chosen"]

    def build_granted_spells(self) -> list[dict]:
        """Sorts des choix (format de granted_spells) : Secrets magiques, Arcanum, Sorts de prédilection, sorts
        offerts des « … érudit »."""
        from . import rules as R
        out = []

        def add(name, source, usage, cat, carac, key="", limit="", recover="repos long"):
            spell = self.db.find_spell(name)
            if not spell:
                return
            m = self.mod(carac)
            if key:
                usage = "{} — {} / 1 restant".format(usage, max(0, 1 - self.resource_used(key)))
            out.append({"nom": spell["nom"], "niveau": spell["niveau"], "sort": spell, "usage": usage,
                        "source": source, "categorie": cat, "emplacement": not key or bool(limit), "limite": limit,
                        "cle": key, "cible": "", "carac": carac, "dc": R.spell_save_dc(self.prof, m),
                        "attaque": R.spell_attack_bonus(self.prof, m), "recover": recover})
        for name in self.build_choice("secrets_magiques"):
            add(name, "Secrets magiques", "Sort de barde connu (vos emplacements)", "Barde", "Charisme")
        for sl in (6, 7, 8, 9):
            for name in self.build_choice("arcanum_{}".format(sl)):
                add(name, "Arcanum mystique", "1 fois sans emplacement / repos long", "Occultiste", "Charisme",
                    key="arcanum:{}".format(sl), limit="")
        for cls, frag, edition, lvl, key, label, n, lst, school in SUB_CANTRIPS:
            for name in self.build_choice(key):
                add(name, label.split(" :")[0], "Sort mineur connu (à volonté)", cls,
                    "Sagesse" if cls in ("Clerc", "Druide", "Barbare") else "Intelligence")
        for name in self.build_choice("maitrise_arcanes"):
            add(name, "Maîtrise des arcanes", "Sort de domaine, toujours préparé (vos emplacements)", "Clerc", "Sagesse")
        for name in self.build_choice("decouvertes_magiques"):
            add(name, "Découvertes magiques", "Toujours préparé (vos emplacements)", "Barde", "Charisme")
        for aff in self.build_choice("affinite_divine"):
            add(DIVINE_AFFINITY[aff], "Affinité divine ({})".format(aff), "Sort d'ensorceleur connu (vos emplacements)",
                "Ensorceleur", "Charisme")
        for name in self.build_choice("sorts_predilection"):
            add(name, "Sorts de prédilection", "Toujours préparé ; 1 fois au niveau 3 sans emplacement / repos court",
                "Magicien", "Intelligence", key="predilection:" + norm(name).replace(" ", "_"), limit="1",
                recover="repos court")
        return out

    def erudit_bonus(self) -> int:
        """Sorts offerts au grimoire par « … érudit » (2024) : 2 au niveau 3, puis 1 à chaque nouveau niveau
        d'emplacements (5, 7… 17) — sorts de l'école de la sous-classe, ajoutés au quota du grimoire."""
        wiz = self.class_level("Magicien")
        if getattr(self, "sheet_edition", 2014) != 2024 or wiz < 3 or not any(
                k in self._sub_of("Magicien") for k in SCHOLARS_2024):
            return 0
        return 2 + sum(1 for k in (5, 7, 9, 11, 13, 15, 17) if wiz >= k)

    def erudit_school(self) -> str:
        return next((v for k, v in SCHOLARS_2024.items() if k in self._sub_of("Magicien")), "")

    def build_trackers(self) -> list[dict]:
        return [{"key": s["cle"], "label": s["nom"], "total": 1, "kind": "sursaut", "recover": s["recover"],
                 "where": "interne", "de": "", "info": s["usage"]} for s in self.build_granted_spells() if s["cle"]]

    def build_extra_lists(self, class_name: str) -> list[str]:
        """Listes de sorts supplémentaires : Secrets magiques 2024 (barde 10 : clerc, druide, magicien)."""
        if class_name == "Barde" and getattr(self, "sheet_edition", 2014) == 2024 and self.class_level("Barde") >= 10:
            return ["Clerc", "Druide", "Magicien"]
        if class_name == "Ensorceleur" and getattr(self, "sheet_edition", 2014) != 2024 and \
                "ame divine" in self._sub_of("Ensorceleur"):
            return ["Clerc"]                             # Magie divine : liste de clerc
        return []

    def build_choice_text(self) -> Optional[str]:
        """Résumé des choix de construction (infobulle, fiche)."""
        rows = ["{} : {}".format(s["label"], ", ".join(s["chosen"])) for s in self.build_option_sets()
                if s["chosen"]]
        return "\n".join(rows) or None
