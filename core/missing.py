"""
Choix manquants (v28) : tout ce que le joueur doit encore décider pour que sa fiche soit complète.

`missing_choices()` renvoie une liste d'éléments {onglet, encart, message, nombre} :
    - onglet  : clé de l'onglet où le choix se corrige (classes, caracteristiques, race, combat, magie, progression) ;
    - encart  : nom de l'encart concerné (pour le titre « … — 2 à choisir ») ;
    - nombre  : combien de choix restent (≥ 1).
Seuls les OUBLIS sont comptés ici (moins que le permis) ; les EXCÈS et prérequis non remplis restent dans
`warnings()` (incohérences). Rien n'est jamais bloqué : la fiche reste libre, les manques sont signalés.
"""
from __future__ import annotations

import re

from . import rules as R
from .engine_extras import _batch_memo
from .rules import ABILITIES, norm

NUMBERS = {"un": 1, "une": 1, "deux": 2, "trois": 3, "quatre": 4}


def _count_word(text: str) -> int:
    """« Deux au choix » -> 2 ; « 1 au choix » -> 1 ; « Au choix » -> 1."""
    t = norm(text)
    m = re.search(r"(\d+)", t)
    if m:
        return int(m.group(1))
    for word, n in NUMBERS.items():
        if re.search(r"\b" + word + r"\b", t):
            return n
    return 1


def background_language_picks(text: str) -> int:
    """Langues au choix d'un historique : « Deux de votre choix », « Commun, +2 » (v54), « Deux langues, dont une
    exotique », « celle de la tribu de captivité »."""
    t = norm(text)
    if "choix" in t:
        return _count_word(t)
    m = re.search(r"\+\s*(\d+)", t)
    if m:
        return int(m.group(1))
    m = re.match(r"(une|deux|trois|quatre) langues?\b", t)
    if m:
        return NUMBERS.get(m.group(1), 1)
    return 1 if "celle de" in t else 0


def race_skill_rule(description: str, skill_names) -> tuple[int, list[str]]:
    """v52 — compétences d'un trait d'espèce : (nombre à choisir, compétences acquises d'office).
    « deux compétences au choix / parmi… », « maîtrise au choix de A, B ou C », « A, B ou C » : un choix ;
    « maîtrise de la Perception », « des compétences Représentation et Persuasion » : acquises d'office.
    Écartés : maîtrise temporaire (change à chaque repos long), « bonus de maîtrise » sur un test (Savoir de
    l'artificier, Connaissance de la pierre), compétence citée dans un DD (Mimétisme), option à choisir (Kobold)."""
    d = norm(description)
    d = re.sub(r"bonus de maitrise|comme maitrisant|perception des vibrations", " ", d)
    if "maitris" not in d or ("repos long" in d and ("jusqu" in d or "chaque repos" in d)):
        return 0, []
    if "choisissez une option" in d:
        return 0, []
    names = {norm(n): n for n in skill_names}
    found = [names[k] for k in names if re.search(r"\b" + re.escape(k) + r"\b", d)]
    m = re.search(r"(\d+|une|un|deux|trois|quatre) competences? (?:de votre choix|au choix|parmi)", d)
    if m:
        return _count_word(m.group(1)), []
    if re.search(r"maitrise au choix|competence au choix|competence de votre choix", d):
        return 1, []
    keys = [k for k in names if re.search(r"\b" + re.escape(k) + r"\b", d)]
    if len(keys) >= 2 and re.search(r"(?:{}) ou (?:{})".format("|".join(map(re.escape, keys)),
                                                             "|".join(map(re.escape, keys))), d):
        return 1, []                                     # « Intuition, Perception ou Survie »
    if "test" in d and not re.search(r"maitrise (?:de|des|du)|maitrisez", d):
        return 0, []                                     # compétence seulement citée dans un test / un DD
    return 0, found


class MissingChoicesMixin:
    """Mélangé à Engine."""

    # ------------------------------------------------------------------ compétences
    def race_skill_picks(self) -> int:
        """Compétences au choix accordées par l'espèce (Demi-elfe : 2, Humain variant : 1, Kenku : 2…)."""
        return sum(race_skill_rule(c.get("description", ""), self.db.skill_names)[0]
                   for c in self.race_capacities())

    def multiclass_skill_picks(self) -> list[tuple[str, int, list]]:
        """v53 — compétences à choisir en ajoutant une classe (multiclassage) : Barde 1 (toutes), Rôdeur et
        Roublard 1 (dans leur liste) — [(classe, nombre, options)]."""
        from .rules import MULTICLASS_SKILLS
        out = []
        for e in self.ch.classes[1:]:
            rule = MULTICLASS_SKILLS.get(e["nom"])
            if rule:
                opts = list(self.db.skill_names) if rule[1] is None else \
                    list(self.db.start_info(e["nom"]).get("competences") or [])
                out.append((e["nom"], rule[0], opts))
        return out

    def skill_pick_progress(self) -> dict:
        """v53 — avancement des maîtrises à cocher : classe (dans sa liste) et choix libres de l'espèce
        (Polyvalence du demi-elfe…) séparés : {classe, classe_total, espece, espece_total, trop}."""
        st = self.class_skill_status()
        race_n = int(self.race_skill_picks() or 0)
        multi_n = sum(n for _, n, _o in self.multiclass_skill_picks())
        in_list = [n for n in st["choisies"] if n in st["options"]]
        n_cls = min(len(in_list), st["nombre"])
        n_multi = min(len(st["choisies"]) - n_cls, multi_n)
        n_race = min(len(st["choisies"]) - n_cls - n_multi, race_n)
        return {"classe": n_cls, "classe_total": st["nombre"], "espece": n_race, "espece_total": race_n,
                "multi": n_multi, "multi_total": multi_n,
                "trop": max(0, len(st["choisies"]) - st["nombre"] - race_n - multi_n)}

    def skill_pick_refusal(self, name: str) -> str:
        """v55 : pourquoi la maîtrise de `name` ne peut pas être cochée ("" : elle peut l'être). Une maîtrise se
        coche dans la liste de la classe tant qu'il en reste à choisir, dans celle de la classe ajoutée
        (multiclassage), ou n'importe où avec un choix libre restant (espèce, Barde en multiclassage…)."""
        if (self.ch.competences.get(name) or {}).get("maitrise"):
            return ""
        if self.skills_missing() <= 0:
            return "Toutes vos maîtrises de compétence sont déjà choisies."
        st, pg = self.class_skill_status(), self.skill_pick_progress()
        if pg["espece_total"] - pg["espece"] > 0:
            return ""
        if name in st["options"] and pg["classe"] < st["nombre"]:
            return ""
        if pg["multi"] < pg["multi_total"] and any(name in opts for _c, _n, opts in self.multiclass_skill_picks()):
            return ""
        lists = [self.first_class()] if pg["classe"] < st["nombre"] else []
        lists += [c for c, _n, _o in self.multiclass_skill_picks()] if pg["multi"] < pg["multi_total"] else []
        return "{} ne fait pas partie des compétences {}.".format(
            name, "de " + " / ".join(lists) if lists else "proposées")

    def skills_missing(self) -> int:
        """Maîtrises de compétences encore à cocher : classe + choix de l'espèce, hors historique et race fixes."""
        if not self.ch.classes:
            return 0
        st = self.class_skill_status()
        fixed = set(self.ch.competences_historique) | set(self._acquis().get("competences", [])) | \
            self.other_skill_grants()                    # v54 : accordée ailleurs = pas un choix
        have = [n for n, s in self.ch.competences.items() if s.get("maitrise") and n not in fixed]
        expected = st["nombre"] + self.race_skill_picks() + sum(n for _, n, _o in self.multiclass_skill_picks())
        return max(0, expected - len(have))

    def expertise_allowed(self) -> int:
        """Expertises accordées : 2 par aptitude « Expertise » débloquée (Roublard 1 et 6, Barde 3 et 10…)."""
        n = 0
        for e in self.ch.classes:
            for f in self.features(e):
                if f["debloque"] and norm(f["nom"]).startswith("expertise"):
                    n += 2
        return n + self.class_extra_expertise()          # v52 : Explorateur habile, Érudit (2024)

    def expertise_missing(self) -> int:
        have = sum(1 for s in self.ch.competences.values() if s.get("maitrise") and s.get("expertise"))
        have += len(getattr(self.ch, "outils_expertise", None) or [])   # v53 : outils de voleur (Roublard 2014)
        return max(0, self.expertise_allowed() - have)

    # ------------------------------------------------------------------ langues
    def language_grants(self) -> list[tuple[str, int]]:
        """Langues « au choix » accordées : [(source, nombre)] — espèce, historique, dons et aptitudes de classe
        (« deux langues de votre choix », don Connaissance ancestrale, Prodige…)."""
        out = []
        langs = list(self.db.race_languages(self.ch.race)) + list((self.subrace() or {}).get("langues", []))
        n = sum(_count_word(x) for x in langs if "choix" in norm(x))
        if n and getattr(self, "sheet_edition", 2014) == 2024:
            n = 2                                        # v54 : 2024 — Commun + deux langues de la table standard
        if n:
            out.append(("Espèce ({})".format(self.ch.race), n))
        bg = self.db.backgrounds.get(self.ch.historique) or {}
        n = background_language_picks(bg.get("langues", "") or "")
        if n:
            out.append(("Historique ({})".format(self.ch.historique), n))
        rx = re.compile(r"(\d+|une|un|deux|trois|quatre) langues? (?:de votre choix|au choix)")
        for feat in self.chosen_feats():
            m = rx.search(norm(str(self.db.feats.get(feat, {}).get("description", ""))))
            if m:
                out.append(("Don : " + feat, _count_word(m.group(1))))
        other = re.compile(r"(?:lire et ecrire le \w+|le \w+),? ou une autre langue de votre choix")
        skills = set(self.db.skill_names)
        skill_taken = any(c in skills for s in self.build_option_sets() if s["key"] in ("cavalier_comp", "samourai_comp")
                          for c in s["chosen"])
        for e in self.ch.classes:
            for f in self.features(e):
                if not (f["debloque"] and self.feature_allowed(f["nom"])):
                    continue
                d = norm(f["description"])
                if "ou apprenez une langue" in d and skill_taken:
                    continue                             # v53 : Cavalier / Samouraï — compétence choisie, pas langue
                m = rx.search(d)
                if m:
                    out.append(("{} : {}".format(e["nom"], f["nom"]), _count_word(m.group(1))))
                elif other.search(d):                    # v53 : Géant / Draconique, ou une autre langue
                    out.append(("{} : {}".format(e["nom"], f["nom"]), 1))
        return out

    def language_picks(self) -> int:
        return sum(n for _src, n in self.language_grants())

    def languages_fixed(self) -> set:
        known = {norm(n) for n in self.db.language_names()}
        langs = list(self.db.race_languages(self.ch.race)) + list((self.subrace() or {}).get("langues", []))
        bg_text = (self.db.backgrounds.get(self.ch.historique) or {}).get("langues", "") or ""
        fixed = {norm(x) for x in langs if "choix" not in norm(x)}
        fixed |= {norm(x.strip()) for x in re.split(r",|;| et ", bg_text) if x.strip() and "choix" not in norm(x)
                  and norm(x.strip()) in known}
        return fixed

    def languages_known(self) -> int:
        have = {norm(x) for x in self.ch.langues_liste}
        have |= {norm(p.strip()) for p in re.split(r";|,", self.ch.langues or "") if p.strip()}
        return len(have)

    def languages_allowed(self) -> int:
        """Nombre total de langues accordées : langues fixes (espèce, historique) + langues au choix."""
        return len(self.languages_fixed()) + self.language_picks()

    def languages_missing(self) -> int:
        if not self.language_picks():
            return 0
        return max(0, self.languages_allowed() - self.languages_known())

    def languages_excess(self) -> int:
        allowed = self.languages_allowed()
        return max(0, self.languages_known() - allowed) if allowed else 0

    # ------------------------------------------------------------------ synthèse
    @_batch_memo
    def missing_choices(self) -> list[dict]:
        ch, out = self.ch, []

        def add(tab: str, box: str, n: int, message: str) -> None:
            if n > 0:
                out.append({"onglet": tab, "encart": box, "nombre": int(n), "message": message})

        # caractéristiques
        if ch.methode == "des":
            n = sum(1 for ab in ABILITIES if ch.des_affectation.get(ab, -1) < 0)
            add("caracteristiques", "Caractéristiques", n,
                "{} valeur{} tirée{} à assigner".format(n, "s" * (n > 1), "s" * (n > 1)))
        rule = self.race_rule()
        if rule["libres"]:
            picks = [p for p in ch.bonus_libres[:len(rule["libres"])] if p]
            n = len(rule["libres"]) - len(picks)
            add("caracteristiques", "Bonus raciaux de caractéristiques", n,
                "{} bonus racia{} libre{} à attribuer".format(n, "ux" if n > 1 else "l", "s" * (n > 1)))
        n = self.skills_missing()
        add("caracteristiques", "Compétences", n,
            "{} compétence{} à choisir (classe{})".format(n, "s" * (n > 1),
                                                         ", espèce" if self.race_skill_picks() else ""))
        n = self.expertise_missing()
        add("caracteristiques", "Compétences", n, "{} expertise{} à attribuer".format(n, "s" * (n > 1)))
        n = self.racial_choices_missing()                # v48 : sort mineur racial au choix (Haut-elfe…)
        add("magie", "Sorts raciaux", n, "{} sort{} mineur{} racia{} à choisir".format(
            n, "s" * (n > 1), "s" * (n > 1), "ux" if n > 1 else "l"))
        # classes
        for e in ch.classes:
            need = self.subclass_level(e["nom"])
            if e["niveau"] >= need and not e.get("sous_classe") and self.db.subclasses(e["nom"]):
                add("classes", "Sous-classe", 1, "{} : sous-classe à choisir (niveau {} atteint)".format(e["nom"], need))
        # race, historique, langues
        n = self.languages_missing()
        add("race", "Langues", n, "{} langue{} au choix à ajouter".format(n, "s" * (n > 1)))
        # combat : styles de combat, modèle d'armure
        for slot in self.fighting_style_slots():
            if slot["debloque"] and slot["id"] not in ch.styles_combat:
                what = "Modèle d'armure" if slot["kind"] == "modele" else "Style de combat"
                add("combat", "Style de combat", 1, "{} à choisir ({})".format(what, slot["classe"]))
        for st in self.option_sets():                   # runes, options de Tir arcanique, choix des dons (v52)
            n = st["total"] - len(st["chosen"])
            if st["key"] == "ascendance_raciale":       # v52 : choix de l'espèce (étape Race de l'assistant)
                add("race", "Ascendance draconique", n, "Couleur du dragon ancestral à choisir")
            elif st["key"].startswith("espece:"):        # v53 : lignées, héritages et options d'espèce
                add("race", "Choix de l'espèce", n, "{} : {} à choisir".format(st["label"], n))
            elif st["key"].startswith("outil:"):         # v54 : outils au choix (encart des outils, Compétences)
                add("caracteristiques", "Compétences", n, "Outils — {} : {} à choisir".format(st["label"], n))
            elif st["key"].startswith("doublon:"):       # v54 : maîtrise de remplacement (onglet Compétences)
                add("caracteristiques", "Compétences", n, "{} : {} à choisir".format(st["label"], n))
            elif st["key"].startswith("don:"):
                add("progression", "Choix des dons", n, "{} : {} à choisir".format(st["label"], n))
            else:
                add("classes", "Options de classe", n, "{} : {} à choisir".format(st["label"], n))   # v52
        # magie
        for cls, name, src in self.spell_duplicates():   # v53 : sort déjà connu autrement (Poigne électrique…)
            add("magie", "Sorts", 1, "{} : « {} » est déjà connu par {} — remplacez-le par un autre sort".format(
                cls, name, src))
        for c in self.casters():
            cnt = self.spell_counts(c["classe"])
            n = c["mineurs_max"] - cnt["mineurs"]
            add("magie", "Sorts", n, "{} : {} sort{} mineur{} à choisir".format(c["classe"], n, "s" * (n > 1),
                                                                                  "s" * (n > 1)))
            if c["connus_max"] is not None:
                n = c["connus_max"] - cnt["sorts"]
                add("magie", "Sorts", n, "{} : {} sort{} connu{} à choisir".format(c["classe"], n, "s" * (n > 1),
                                                                                   "s" * (n > 1)))
            if c["classe"] == "Magicien":
                n = 6 + 2 * (c["niveau"] - 1) - cnt["sorts"]
                add("magie", "Sorts", n, "Magicien : {} sort{} à inscrire dans le grimoire".format(n, "s" * (n > 1)))
            if c["prepares_max"] is not None:
                n = min(c["prepares_max"], cnt["sorts"] if c["classe"] == "Magicien" else c["prepares_max"]) \
                    - cnt["prepares"]
                add("magie", "Sorts", n, "{} : {} sort{} à préparer".format(c["classe"], n, "s" * (n > 1)))
        if self.class_level("Occultiste") >= 3 and not ch.pacte and self.pact_available():
            add("magie", "Pacte", 1, "Occultiste : faveur de pacte à choisir")
        slots_m = self.manifestation_slots()
        n = slots_m["total"] - len(ch.manifestations)
        add("magie", "Manifestations occultes", n, "{} manifestation{} occulte{} à choisir".format(
            n, "s" * (n > 1), "s" * (n > 1)))
        n = self.ritual_book_missing()                   # v37 : Livre des secrets anciens
        add("magie", "Manifestations occultes", n, "Livre des secrets anciens : {} rituel{} de niveau 1 à "
            "inscrire".format(n, "s" * (n > 1)))
        # progression : améliorations de caractéristiques et dons
        for slot in self.asi_slots():
            c = ch.ameliorations.get(slot["id"], {})
            mode = c.get("mode", "aucun")
            incomplete = (mode in ("", "aucun") or (mode == "don" and not c.get("don"))
                          or (mode == "plus2" and not c.get("a1"))
                          or (mode == "plus1x2" and not (c.get("a1") and c.get("a2") and c["a1"] != c["a2"])))
            if incomplete:
                add("progression", "Emplacements débloqués", 1, "{} : {} à choisir".format(
                    slot["label"], "don" if slot.get("don_seul") else "amélioration ou don"))
        return out

    def missing_by_tab(self) -> dict[str, int]:
        counts: dict[str, int] = {}
        for m in self.missing_choices():
            counts[m["onglet"]] = counts.get(m["onglet"], 0) + m["nombre"]
        return counts

    def missing_in(self, tab: str, box: str) -> int:
        return sum(m["nombre"] for m in self.missing_choices() if m["onglet"] == tab and m["encart"] == box)

