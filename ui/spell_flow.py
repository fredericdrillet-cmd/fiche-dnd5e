"""
Résolution d'un sort depuis le Combat ou l'onglet Magie (v39), en trois temps :

    1. niveau d'emplacement : fenêtre de choix (niveau de base et niveaux supérieurs disponibles, dégâts recalculés
       pour chacun) ; un seul niveau possible (Magie des pactes) -> choisi d'office ;
    2. lancement (dépense de l'emplacement, concentration, effets) par `MagicTab.cast` ;
    3. résolution : attaque de sort (d20 -> « L'attaque touche-t-elle ? » -> dégâts ; un jet par rayon pour
       Décharge occulte), jet de sauvegarde (fenêtre du DD, effets en cas d'échec / de réussite, puis dégâts),
       dégâts automatiques (Projectile magique) ou soins (appliqués à vous ou à un allié).
"""
from __future__ import annotations

from typing import Callable, Optional

from core.rules import norm
from .dialogs import ask_choice, ask_yes_no
from .dice_dialog import roll_damage_dialog


def slot_choices(engine, spell: dict, class_name: str = "") -> list[tuple[int, str]]:
    """[(niveau, libellé)] des emplacements disponibles, le niveau par défaut (pacte compris) en premier."""
    base = int(spell.get("niveau") or 0)
    levels = engine.slot_levels_from(base)
    default = engine.default_slot_level(spell["nom"], class_name)
    levels = sorted(levels, key=lambda lvl: (lvl != default, lvl))
    count, plvl = engine.pact()
    out = []
    for lvl in levels:
        vals = engine.spell_values(spell["nom"], lvl, class_name) or {}
        what = ("dégâts {} {}".format(vals["degats"], vals.get("type_degats", "")).strip() if vals.get("degats") else
                "soins {}".format(vals["soins"]) if vals.get("soins") else "")
        pact = " (emplacement de Pacte)" if count and lvl == plvl and engine.lowest_free_slot(lvl) == "pacte" else ""
        label = "Niveau {}{}{}{}".format(lvl, pact, " — sort de base" if lvl == base else " — surclassé",
                                         " — " + what if what else "")
        out.append((lvl, label))
    return out


def choose_slot_level(win, engine, spell: dict, class_name: str = "") -> Optional[int]:
    """Fenêtre de choix du niveau d'emplacement ; None si annulé ou plus aucun emplacement."""
    choices = slot_choices(engine, spell, class_name)
    if not choices:
        win.statusBar().showMessage("Aucun emplacement de niveau {} ou plus disponible.".format(spell["niveau"]), 6000)
        return None
    if len(choices) == 1:
        return choices[0][0]
    labels = {label: lvl for lvl, label in choices}
    picked = ask_choice(win, "Lancer {} — niveau d'emplacement".format(spell["nom"]),
                        "Choisissez le niveau de l'emplacement à dépenser (les dégâts et effets sont recalculés) :",
                        list(labels))
    return labels.get(picked) if picked else None


def ask_cast_mode(win, engine, name: str, cls: str = "", ritual_only: bool = False,
                  use_slot: bool = True) -> Optional[str]:
    """v54 : mode de lancement — "" (normal / emplacement), "rituel" (+10 minutes), "rituel_rapide" (Grimoire
    éveillé) ; None si le lancement est impossible (combat, sort non préparé…) ou annulé."""
    spell = engine.db.find_spell(name) or {}
    if not spell.get("niveau") and not ritual_only:
        return ""
    m = engine.cast_modes(name, cls, ritual_only)
    if m["raison"]:
        win.statusBar().showMessage(m["raison"], 8000)
        ask_yes_no(win, "Lancement impossible", m["raison"], yes="Compris", no="Fermer", default_no=False)
        return None
    if not use_slot and not ritual_only:              # sort accordé lancé sans emplacement : pas de question
        return ""
    opts: list[tuple[str, str]] = []
    if m["rituel"]:
        opts.append(("📖 En rituel — +10 minutes d'incantation, sans emplacement", "rituel"))
    if m["rituel_rapide"]:
        opts.append(("📖 Grimoire éveillé — rituel au temps d'incantation normal, sans emplacement "
                     "(1 fois par repos long)", "rituel_rapide"))
    if m["emplacement"] and (not opts or engine.slot_plan(int(spell.get("niveau") or 1))["disponible"]):
        opts.append(("✦ Avec un emplacement de sort", ""))
    if not opts:
        return ""
    if len(opts) == 1:
        label, mode = opts[0]
        if mode == "rituel":
            win.statusBar().showMessage("{} : lancé en rituel (+10 minutes, sans emplacement).".format(
                spell.get("nom", name)), 6000)
        elif m["note"]:
            win.statusBar().showMessage(m["note"], 6000)
        return mode
    picked = ask_choice(win, "Lancer « {} »".format(spell.get("nom", name)),
                        "Sort rituel : comment le lancer ?" + ("\n" + m["note"] if m["note"] else ""),
                        [o[0] for o in opts])
    if not picked:
        return None
    return dict(opts)[picked]


def counter_flow(win, engine, name: str, level: int) -> str:
    """Niveau du sort visé, puis annulation d'office, test de caractéristique (DD 10 + niveau) ou DD du JS (2024)."""
    from .dialogs import ask_int
    from .dice_dialog import roll_dice
    target = ask_int(win, name, "Niveau du sort (ou de l'effet) visé :", max(1, level), 0, 9)
    if target is None:
        return ""
    info = engine.counter_info(name, level, target)
    if info["dd"]:
        r = roll_dice(win, engine.counter_check_spec(name, info["dd"], info["carac"]))
        text = engine.counter_result(name, r.total, info["dd"]) if r is not None else info["texte"]
    else:
        text = info["texte"]
        ask_yes_no(win, name, text, yes="OK", no="Fermer", default_no=False)
    win.statusBar().showMessage(text, 12000)
    return text


def resolve_spell(win, engine, name: str, level: int, class_name: str = "",
                  attack_flow: Optional[Callable] = None) -> str:
    """Jets du sort lancé au niveau `level`. Renvoie le mode de résolution (attaque, sauvegarde…)."""
    if engine.counter_kind(name):                        # v52 : Contresort, Dissipation de la magie
        counter_flow(win, engine, name, level)
        return "contre"
    res = engine.spell_resolution(name, level, class_name)
    if not res:
        return ""
    mode = res["mode"]
    maxed = engine.apply_max_damage(res) if hasattr(engine, "apply_max_damage") else ""
    if maxed:                                             # v54 : Potion de puissance maximale / Pic de magie sauvage
        win.statusBar().showMessage("{} : dés de dégâts au maximum pour {}.".format(maxed, res["nom"]), 10000)
    if mode == "reserve":                                 # v52 : Sommeil, Couleurs dansantes (2014)
        r = roll_damage_dialog(win, res["reserve"])
        if r is not None:
            win.statusBar().showMessage("{} : {} PV de créatures affectés, par PV actuels croissants.".format(
                res["nom"], r.total), 12000)
        return mode
    if mode == "attaque" and res["attaque"] is not None:
        if attack_flow is None:
            return mode
        if res["rayons"] and res["rayons"] > 1 and res["rayon_degats"] is not None:   # un jet d'attaque par rayon
            for i in range(res["rayons"]):
                spec = res["attaque"]
                spec.title = "{} — rayon {} / {}".format(res["nom"], i + 1, res["rayons"])
                attack_flow(spec, (res.get("rayon_premier") if i == 0 else None) or res["rayon_degats"])
        else:
            attack_flow(res["attaque"], res["degats"])
        if res.get("explosion") is not None:            # v54 : Couteau de glace — explosion à JS, touché ou non
            roll_damage_dialog(win, res["explosion"])
    elif mode == "sauvegarde":
        dd = "DD {} de sauvegarde de {}".format(res["dd"], res["carac"]) if res["dd"] else \
            "Jet de sauvegarde de {}".format(res["carac"])
        text = "{} — {}{}.\n\nÉchec : {}\nRéussite : {}\n\n{}".format(
            res["nom"], dd, " (niveau {})".format(res["niveau"]) if res["niveau"] else "", res["echec"], res["reussite"],
            {"moitie": "Succès = 1/2 dégâts", "aucun": "Succès = 0 dégât",
             "toujours": "Dégâts même en cas de succès"}.get(res.get("succes", ""), ""))
        if res["degats"] is not None:
            if ask_yes_no(win, "Jet de sauvegarde — " + dd, text + "\n\nLes cibles font leur jet. Lancer les dégâts ?",
                          yes="Lancer les dégâts", no="Fermer", default_no=False):
                spec = res["degats"]
                if not getattr(spec, "save", None):      # v54 : sinon DD et demi-dégâts affichés par la fenêtre
                    spec.note = "Échec : dégâts complets. Réussite : {}".format(res["reussite"].lower())
                r = roll_damage_dialog(win, spec)
                if r is not None:                         # v40 : demi-dégâts affichés pour les cibles qui réussissent
                    full = r.total
                    if res.get("succes") == "moitie":
                        text = "{} : échec = {} dégâts, réussite = {} (moitié).".format(res["nom"], full, full // 2)
                    elif res.get("succes") == "toujours":
                        text = "{} : {} dégâts, que le jet réussisse ou non.".format(res["nom"], full)
                    else:
                        text = "{} : échec = {} dégâts, réussite = aucun dégât.".format(res["nom"], full)
                    win.statusBar().showMessage(text, 12000)
        else:
            ask_yes_no(win, "Jet de sauvegarde — " + dd, text, yes="OK", no="Fermer", default_no=False)
    elif mode == "automatique" and res["degats"] is not None:
        roll_damage_dialog(win, res["degats"])
    elif mode == "soins" and res["soins"] is not None:
        r = roll_damage_dialog(win, res["soins"])
        if r is not None:
            picked = ask_choice(win, res["nom"], "Soins : {} PV. Qui est soigné ?".format(r.total),
                                ["Vous-même", "Un allié (rien n'est appliqué à votre fiche)"])
            if picked and norm(picked).startswith("vous"):
                gained = engine.heal(r.total)
                win.statusBar().showMessage("{} : +{} PV.".format(res["nom"], gained), 8000)
    return mode
