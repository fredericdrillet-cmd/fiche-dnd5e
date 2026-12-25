"""
Déroulés interactifs des mécaniques de sous-classe de niche (v53) : dés animés, choix, messages. La logique et
l'état sont dans core/niche.py.
"""
from __future__ import annotations

import re

from core import dice as D
from core.niche import barbarian_surge_text, spirit_tales, surge_text, tale_title
from .dialogs import ask_choice, ask_int, ask_yes_no


def _roll(win, title: str, formula: str):
    from .dice_dialog import roll_damage_dialog
    r = roll_damage_dialog(win, D.DamageSpec(title, formula, kind="de"))
    return r.total if r is not None else None


def _info(win, title: str, text: str) -> None:
    ask_yes_no(win, title, text, yes="OK", no="Fermer", default_no=False)


# ---------------------------------------------------------------- Ensorceleur, Magie sauvage
def surge_flow(win) -> None:
    """Excès de magie sauvage : d100 animé (deux au niveau 14, au choix), effet appliqué."""
    eng = win.engine
    rolls = [r for r in (_roll(win, "Excès de magie sauvage — d100", "1d100")
                         for _ in range(eng.surge_rolls_count())) if r is not None]
    if not rolls:
        return
    roll = rolls[0]
    if len(rolls) > 1:                                   # Chaos contrôlé : on choisit
        labels = {"{} — {}".format(*surge_text(r)): r for r in rolls}
        picked = ask_choice(win, "Chaos contrôlé", "Choisissez l'effet qui s'applique :", list(labels))
        roll = labels.get(picked, rolls[0])
    _info(win, "🌀 Excès de magie sauvage", eng.apply_surge(roll))
    win.changed()


def house_surge_flow(win) -> None:
    """v53 — règle de la table : d20 après un sort d'ensorceleur (pic sur 1, ou 1 à 10 après Vague de chaos), puis d100
    sur la table maison et application automatique (effets, PV, emplacements… ; sort produit résolu, dégâts lancés)."""
    eng = win.engine
    check = getattr(eng, "surge_check", None)
    eng.surge_check = None
    if not check:
        return
    seuil = check["seuil"]
    r = _roll(win, "Magie sauvage — d20 (pic sur {})".format("1" if seuil == 1 else "1 à {}".format(seuil)), "1d20")
    if r is None:
        return
    if not eng.resolve_surge_check(r):
        win.statusBar().showMessage("Magie sauvage : d20 = {} — pas de pic.".format(r), 6000)
        return
    rolls = [x for x in (_roll(win, "🌀 Pic de magie sauvage — d100", "1d100")
                         for _ in range(eng.surge_rolls_count())) if x is not None]
    if not rolls:
        return
    roll = rolls[0]
    if len(rolls) > 1:                                   # Chaos contrôlé (niveau 14) : on choisit
        labels = {"{} — {}".format(x, eng.surge_row(x)["texte"][:90]): x for x in rolls}
        roll = labels.get(ask_choice(win, "Chaos contrôlé", "Choisissez l'effet qui s'applique :", list(labels)),
                          rolls[0])
    out = eng.apply_house_surge(roll, check["niveau"], check["sort"])
    if 21 <= out["d100"] <= 30:                          # v53 : table du MJ — simple pop-up
        _info(win, "🌀 Pic de magie sauvage", "d100 = {}\n\nLa magie sauvage est imprévisible : le MJ décide de "
              "l'effet.".format(out["d100"]))
        win.changed()
        return
    head = "d100 = {} — niveau de sort {} — DD des effets hors sort : {}".format(out["d100"], out["niveau"], out["dd"])
    lines = list(out["lignes"])
    if out.get("degats_info"):
        lines.append("Dégâts éventuels : {}.".format(out["degats_info"]))
    narrative = "\n\n📜 Effet narratif : à jouer avec le MJ (la fiche n'est pas modifiée)." \
        if eng.surge_is_narrative(out) else ""
    _info(win, "🌀 Pic de magie sauvage", "{}\n\n{}{}{}".format(head, out["texte"], "\n\n✔ " + "\n✔ ".join(lines)
                                                                  if lines else "", narrative))
    if out.get("or"):                                    # n° 57 : 1d100 pièces d'or dans la bourse
        n = _roll(win, "Pic de magie sauvage — pièces d'or", out["or"])
        if n is not None:
            _info(win, "💰 Pic de magie sauvage", eng.surge_add_gold(n))
    if out.get("d20"):                                   # effet à deux branches [1-10] / [11-20]
        d = _roll(win, "Pic de magie sauvage — d20", "1d20")
        if d is not None:
            i = 0 if d <= 10 else 1
            effects = out["d20"].get("effets") or []
            if i < len(effects) and effects[i]:
                eng._add_timed(effects[i])
            _info(win, "🌀 Pic de magie sauvage", "d20 = {} : {}.".format(d, out["d20"]["options"][i]))
    if out.get("question"):
        q = out["question"]
        used = ask_yes_no(win, "🌀 Pic de magie sauvage", q["texte"], yes="Oui", no="Non", default_no=True)
        name = ""
        known = eng.surge_metamagic_names(eng.chosen_metamagic()) if used else []
        if used and known:                               # v54 : laquelle devient gratuite
            name = ask_choice(win, "🌀 Pic de magie sauvage", "Quelle métamagie avez-vous utilisée ?", known)
        _info(win, "🌀 Pic de magie sauvage", eng.surge_metamagic_answer(used, name))
    if out.get("choix_metamagie"):                       # v54 : n° 95 — une métamagie au choix, allégée
        name = ask_choice(win, "🌀 Pic de magie sauvage", "Choisissez une métamagie : utilisable et 1 point de "
                          "sorcellerie de moins jusqu'au repos long.", out["choix_metamagie"])
        if name:
            _info(win, "🌀 Pic de magie sauvage", eng.surge_metamagic_one(name))
    if out.get("choix_type"):                            # v78 : n° 44
        name = ask_choice(win, "🌀 Pic de magie sauvage", "Résistance à quel type de dégâts ? (vulnérable à tous les "
                          "autres)", out["choix_type"])
        if name:
            _info(win, "🌀 Pic de magie sauvage", eng.surge_resist_type(name))
    if out.get("degats_plus"):                           # v78 : n° 51
        n = _roll(win, "Pic de magie sauvage — " + out["degats_plus"]["sort"] + " amplifié", out["degats_plus"]["des"])
        if n is not None:
            _info(win, "🌀 Pic de magie sauvage", eng.surge_extra_text(out["degats_plus"], n))
    if out.get("sort"):
        _surge_spell(win, out)
    elif out.get("degats"):
        _surge_damage(win, out)
    win.changed()


def _surge_spell(win, out: dict) -> None:
    """Sort produit par le pic : sans emplacement, sans concentration ; sur vous, ses bonus s'appliquent."""
    eng = win.engine
    name, level = out["sort"], out["sort_niveau"]
    on_self = out.get("cible") == "soi" or (out.get("cible") == "choix" and ask_yes_no(
        win, "Pic de magie sauvage — " + name, "Sur quelle créature lancez-vous {} ?".format(name),
        yes="Sur moi", no="Sur une autre créature", default_no=False))
    buffs = eng.buff_options(name)
    if on_self and out.get("ca_bonus"):                  # n° 75 : Armure de mage améliorée, CA appliquée
        _info(win, "🌀 Pic de magie sauvage", eng.surge_mage_armor(out["ca_bonus"]))
        return
    if on_self and buffs:
        eng._add_timed(buffs[0])                         # pas de concentration (règle des pics)
        win.statusBar().showMessage("Pic : {} actif sur vous, sans concentration.".format(name), 8000)
        return
    if out["d100"] == 33:                                # projectile magique : missiles doublés, moitié sur vous
        _surge_magic_missile(win, level)
        return
    if out["d100"] == 74:                                # flammes : dégâts doublés si l'attaque touche
        res = eng.spell_resolution(name, level, "Ensorceleur")
        combat = getattr(win, "combat_tab", None)
        flow = getattr(combat, "_attack_flow", None)
        if res and res.get("attaque") is not None and res.get("degats") is not None and flow is not None:
            dmg = res["degats"]
            dmg.formula = eng.double_dice(dmg.formula)
            dmg.title = (dmg.title or name) + " — dégâts doublés (pic)"
            flow(res["attaque"], dmg)
            return
    if out.get("degats"):                                # dégâts propres à la table (Boule de feu 2d6 / niveau…)
        _surge_damage(win, out, name)
        return
    if out.get("sans_degats"):
        _info(win, "Pic de magie sauvage — " + name, "Le sort ne fait pas de dégâts : les créatures prises ont le "
              "désavantage à tous leurs jets (chatouilles).")
        return
    from .spell_flow import resolve_spell
    combat = getattr(win, "combat_tab", None)
    resolve_spell(win, eng, name, level, "Ensorceleur", getattr(combat, "_attack_flow", None))
    if out.get("double"):
        win.statusBar().showMessage("Pic : {} — double (missiles doublés, la moitié sur vous / dégâts doublés au "
                                    "toucher).".format(name), 10000)


def _surge_magic_missile(win, level: int) -> None:
    """n° 33 : deux fois plus de fléchettes ; la moitié vous touche (dégâts appliqués à vos PV)."""
    from .dice_dialog import roll_damage_dialog
    eng = win.engine
    n = eng.magic_missile_darts(level)
    roll_damage_dialog(win, D.DamageSpec("Pic — Projectile magique : {} fléchettes sur vos cibles".format(n),
                                         "{}d4+{}".format(n, n), "force"))
    mine = roll_damage_dialog(win, D.DamageSpec("Pic — Projectile magique : {} fléchettes sur VOUS".format(n),
                                                "{}d4+{}".format(n, n), "force"))
    if mine is not None:
        _info(win, "🌀 Pic de magie sauvage", "Projectile magique : {}".format(eng.take_damage(mine.total, "force",
                                                                                              True)))


def _surge_damage(win, out: dict, spell_name: str = "") -> None:
    from .dice_dialog import roll_damage_dialog
    eng = win.engine
    save = ""
    if out.get("js"):
        save = " — JS de {} DD {}, moitié en cas de réussite".format(out["js"], out["dd"])
    elif spell_name:
        sp = eng.db.find_spell(spell_name) or {}
        caster = next((c for c in eng.casters() if c["classe"] == "Ensorceleur"), None)
        if sp.get("test") and caster:
            save = " — {} DD {}".format(sp["test"], caster["dc"])
    title = "Pic de magie sauvage{}{}".format(" — " + spell_name if spell_name else "", save)
    r = roll_damage_dialog(win, D.DamageSpec(title, out["degats"], out.get("type", "")))
    if r is not None and out.get("soin_egal"):
        total = ask_int(win, "Pic de magie sauvage", "Somme des dégâts réellement infligés (vous regagnez autant de "
                        "PV) :", r.total, 0, 999)
        if total:
            win.statusBar().showMessage("Pic : +{} PV.".format(eng.heal(total)), 8000)


def run_pending_surge(win) -> None:
    """À appeler après la résolution d'un sort : d20 de magie sauvage s'il est dû."""
    if getattr(win.engine, "surge_check", None):
        house_surge_flow(win)


def dm_surge_flow(win) -> None:
    """Le MJ demande un jet : d20, sur un 1, excès."""
    r = _roll(win, "Magie sauvage — d20 (1 : excès)", "1d20")
    if r is None:
        return
    if r == 1:
        surge_flow(win)
    else:
        win.statusBar().showMessage("Magie sauvage : d20 = {} — pas d'excès.".format(r), 6000)


# ---------------------------------------------------------------- Barbare, Magie sauvage
def barbarian_surge_flow(win) -> None:
    eng = win.engine
    rolls = [r for r in (_roll(win, "Accès sauvage — d8", "1d8") for _ in range(eng.surge_d8_count()))
             if r is not None]
    if not rolls:
        return
    roll = rolls[0]
    if len(rolls) > 1:                                   # Sauvagerie contrôlée
        options = range(1, 9) if rolls[0] == rolls[1] else rolls
        labels = {"{} — {}".format(r, barbarian_surge_text(r)): r for r in options}
        picked = ask_choice(win, "Sauvagerie contrôlée", "Choisissez l'effet :" + (
            " (deux résultats identiques : choix libre)" if rolls[0] == rolls[1] else ""), list(labels))
        roll = labels.get(picked, rolls[0])
    _info(win, "🌀 Accès sauvage", eng.set_barbarian_surge(roll))
    dmg = eng.barbarian_surge_damage(roll)               # v53 : dégâts de l'effet (JS de la cible)
    if dmg:
        from .dice_dialog import roll_damage_dialog
        roll_damage_dialog(win, D.DamageSpec("Accès sauvage ({}) — JS de {} DD {}{}".format(
            roll, dmg[2], eng.barbarian_surge_dc(), " (à la fin du tour)" if roll == 3 else ""), dmg[0], dmg[1]))
    win.changed()


def galvanize_bonus_flow(win) -> None:
    """Magie galvanisante (bonus) : sur vous, +1d3 aux jets d'attaque et tests pendant 10 minutes."""
    eng = win.engine
    if ask_yes_no(win, "Magie galvanisante", "Quelle créature touchez-vous ?", yes="Moi", no="Un allié",
                  default_no=False):
        eng._add_timed("magie_galvanisante")
        _info(win, "Magie galvanisante", "Pendant 10 minutes, vous ajoutez 1d3 à vos jets d'attaque et tests de "
              "caractéristique (proposé à chaque jet).")
    else:
        _info(win, "Magie galvanisante", "L'allié touché ajoute 1d3 à ses jets d'attaque et tests de "
              "caractéristique pendant 10 minutes.")
    win.changed()


def galvanize_slot_flow(win) -> None:
    """Magie galvanisante (emplacement) : d3 animé ; sur vous, un emplacement dépensé de niveau ≤ d3 revient."""
    eng = win.engine
    n = _roll(win, "Magie galvanisante — d3", "1d3")
    if n is None:
        return
    if ask_yes_no(win, "Magie galvanisante", "1d3 = {}. Quelle créature récupère un emplacement (niveau {} ou moins, "
                  "une fois par repos long) ?".format(n, n), yes="Moi", no="Un allié", default_no=False):
        _info(win, "Magie galvanisante", eng.galvanize_slot(n))
    else:
        _info(win, "Magie galvanisante", "L'allié récupère un emplacement de sort dépensé de niveau {} ou moins "
              "(une fois par repos long).".format(n))
    win.changed()


# ---------------------------------------------------------------- Barde, Esprits
def tale_roll_flow(win) -> None:
    eng = win.engine
    die = next((t.get("de") or "d6" for t in eng.resource_trackers() if t["key"] == "inspiration"), "d6")
    count = 2 if eng.spirits_bard_level() >= 14 else 1
    rolls = [r for r in (_roll(win, "Récits d'outre-tombe — 1{}".format(die), "1" + die) for _ in range(count))
             if r is not None]
    if not rolls:
        return
    tales = spirit_tales()
    roll = rolls[0]
    if len(rolls) > 1:                                   # Lien mystique
        options = range(1, len(tales) + 1) if rolls[0] == rolls[1] else rolls
        labels = {"{} — {}".format(r, tale_title(tales[r - 1])): r for r in options if r <= len(tales)}
        picked = ask_choice(win, "Lien mystique", "Choisissez le récit :", list(labels))
        roll = labels.get(picked, rolls[0])
    _info(win, "👻 Récits d'outre-tombe", eng.set_tale(roll) + "\n\n" + tales[roll - 1] if tales else "")
    win.changed()


def tell_tale_flow(win, tale: dict) -> None:
    """Le récit est conféré : texte affiché, dés du récit lancés (dé d'inspiration compris)."""
    eng = win.engine
    _info(win, "👻 " + tale["titre"], tale["texte"] + "\n\nDD des sorts de barde : {}.".format(
        8 + eng.prof + eng.mod("Charisme")))
    dice = re.findall(r"\b\d+d\d+\b", tale["texte"])
    if re.search(r"d[ée] d'inspiration", tale["texte"], re.I):
        dice.append("1" + next((t.get("de") or "d6" for t in eng.resource_trackers() if t["key"] == "inspiration"),
                               "d6"))
    for formula in dice:
        _roll(win, "{} — {}".format(tale["titre"], formula), formula)


# ---------------------------------------------------------------- Divination, Abjuration
def portent_choice(win, spec):
    """Avant un d20 : remplacer par un dé de présage ? Renvoie le jet (éventuellement forcé) ou None (annulé)."""
    import dataclasses
    eng = getattr(win, "engine", None)
    if eng is None or not hasattr(eng, "portents") or not eng.portents():
        return spec
    labels = {"Lancer le d20 normalement": 0}
    labels.update({"Dé de présage : {}".format(v): v for v in eng.portents()})
    picked = ask_choice(win, "Présage", "{} — utiliser un dé de présage à la place du d20 ?".format(spec.title),
                        list(labels))
    if not picked:
        return None
    v = labels.get(picked, 0)
    if not v:
        return spec
    eng.use_portent(v)
    return dataclasses.replace(spec, forced_d20=v, mode="", note=((spec.note + " — ") if spec.note else "")
                               + "Présage : d20 remplacé par {}.".format(v))


def projected_ward_flow(win) -> None:
    eng = win.engine
    w = eng.ward()
    if not w["active"] or w["pv"] <= 0:
        win.statusBar().showMessage("Votre Égide arcanique n'a plus de PV.", 6000)
        return
    n = ask_int(win, "Égide projetée", "Dégâts subis par la créature protégée :", 1, 1, 999)
    if n is None:
        return
    took, rest = eng.ward_absorb(n)
    _info(win, "🛡 Égide projetée", "L'égide absorbe {} dégât(s) ({} PV restants).{}".format(
        took, eng.ward()["pv"], " La créature subit les {} restants.".format(rest) if rest else ""))
    win.changed()


# ---------------------------------------------------------------- Graviturgie, Crépuscule, Fantôme, Écho
def density_flow(win) -> None:
    eng = win.engine
    labels = {"Sur moi : poids divisé par deux (+3 m, désavantage en Force)": "densite_legere",
              "Sur moi : poids doublé (−3 m, avantage en Force)": "densite_lourde",
              "Sur une autre créature ou un objet": ""}
    picked = ask_choice(win, "Ajustement de densité", "Cible et effet (concentration, 1 minute) :", list(labels))
    if not picked:
        return
    key = labels[picked]
    old = eng.break_concentration() if eng.ch.concentration else ""
    eng.ch.concentration = "Ajustement de densité"
    if key:
        eng.add_effect(key)
        eng.ch.concentration_effet = key
    win.statusBar().showMessage("Ajustement de densité{}{}.".format(
        " : effet actif sur vous" if key else " sur une autre cible", " (concentration sur {} rompue)".format(old)
        if old else ""), 6000)
    win.changed()


def twilight_end_turn(win) -> None:
    eng = win.engine
    if "sanctuaire_crepuscule" not in eng.ch.effets_actifs:
        return
    lvl = eng.class_level("Clerc")
    labels = {"PV temporaires pour moi (1d6 + {})".format(lvl): "moi",
              "PV temporaires pour un allié (lancer les dés)": "allie",
              "Mettre fin à charmé / effrayé sur moi": "etat", "Rien": ""}
    picked = ask_choice(win, "Sanctuaire du crépuscule", "Une créature termine son tour dans la sphère :", list(labels))
    what = labels.get(picked or "Rien", "")
    if what in ("moi", "allie"):
        r = _roll(win, "Sanctuaire du crépuscule — PV temporaires", "1d6+{}".format(lvl))
        if r is not None and what == "moi":
            eng.apply_temp_hp(r)
            win.statusBar().showMessage("Sanctuaire du crépuscule : {} PV temporaires.".format(r), 6000)
    elif what == "etat":
        eng.ch.effets_actifs = [k for k in eng.ch.effets_actifs if k not in ("charme", "effraye")]
        win.statusBar().showMessage("Sanctuaire du crépuscule : charmé / effrayé retirés.", 6000)
    win.changed()


def wails_flow(win) -> None:
    """Après les dégâts d'une Attaque sournoise : Lamentations sépulcrales sur une 2e cible ?"""
    eng = win.engine
    if eng.phantom_level() < 3:
        return
    use_left, trinket = eng.wails_left(), eng.phantom_level() >= 9 and eng.soul_trinkets() > 0
    if not use_left and not trinket:
        return
    labels = {"Non": ""}
    if use_left:
        labels["Oui — dépenser une utilisation"] = "use"
    if trinket:
        labels["Oui — détruire une babiole d'âme ({})".format(eng.soul_trinkets())] = "babiole"
    picked = ask_choice(win, "Lamentations sépulcrales", "Une seconde créature à 9 m de la première subit {} "
                        "dégâts nécrotiques{} :".format(eng.wails_dice(), " (et la première aussi : Intime du "
                                                        "trépas)" if eng.phantom_level() >= 17 else ""), list(labels))
    how = labels.get(picked or "Non", "")
    if not how:
        return
    if how == "use":
        eng.set_resource_used("cap:plaintes_tombe", eng.resource_used("cap:plaintes_tombe") + 1)
    else:
        eng.spend_soul_trinket()
    _roll(win, "Lamentations sépulcrales — nécrotiques", eng.wails_dice())
    win.changed()


def echo_destroyed_flow(win) -> None:
    eng = win.engine
    if eng.potential_left() and ask_yes_no(win, "Récupération du potentiel", "Votre écho est détruit après avoir "
                                           "subi des dégâts : gagner 2d6 + {} PV temporaires ?".format(
                                               eng.mod("Constitution")), yes="Oui", no="Non", default_no=False):
        r = _roll(win, "Récupération du potentiel", "2d6{:+d}".format(eng.mod("Constitution")))
        if r is not None:
            eng.apply_temp_hp(max(0, r))
            eng.set_resource_used("cap:recuperation_potentiel", eng.resource_used("cap:recuperation_potentiel") + 1)
    win.changed()


def start_turn(win) -> None:
    """Début du tour : régénération de la magie sauvage (+5 PV)."""
    eng = win.engine
    if "ms_regeneration" in eng.ch.effets_actifs:
        win.statusBar().showMessage("Magie sauvage : +{} PV.".format(eng.heal(5)), 6000)


# ---------------------------------------------------------------- v53 : Récupération arcanique / naturelle
def slot_recovery_flow(win, kind: str, spend_tile: bool = False) -> None:
    """Choix des emplacements à récupérer (somme des niveaux ≤ moitié du niveau, aucun de niveau 6+) ; si tout tient
    dans la limite, récupération directe et simple information. `spend_tile` : utilisation décomptée ici (repos
    court) ; sinon la tuile l'a déjà été."""
    from core.slot_recovery import RECOVERIES
    eng = win.engine
    name = RECOVERIES[kind][3]
    tid = eng.recovery_tile_id(kind)
    spent = eng.recovery_spent_levels()
    if not spent:
        if not spend_tile:                               # rien à récupérer : l'utilisation est rendue
            eng.set_resource_used(tid, max(0, eng.resource_used(tid) - 1))
        _info(win, name, "Aucun emplacement de sort dépensé (niveau 1 à 5) : rien à récupérer.")
        return
    if spend_tile:
        eng.set_resource_used(tid, eng.resource_used(tid) + 1)
    auto = eng.recovery_auto(kind)
    if auto is not None:
        _info(win, name, eng.recover_slots(kind, auto))
        win.changed()
        return
    budget, picked = eng.recovery_budget(kind), []
    while True:
        left = budget - sum(picked)
        pool = list(spent)
        for p in picked:
            pool.remove(p)
        opts = sorted({lvl for lvl in pool if lvl <= left})
        if not opts:
            break
        labels = {"Emplacement de niveau {}".format(lvl): lvl for lvl in opts}
        done = "✔ Terminer ({} niveau{} choisi{})".format(sum(picked), "s" * (sum(picked) > 1),
                                                         "s" * (sum(picked) > 1))
        pick = ask_choice(win, name, "Encore {} niveau{} à récupérer. Choisissez un emplacement :".format(
            left, "x" if left > 1 else ""), list(labels) + ([done] if picked else []))
        if not pick or pick == done:
            break
        picked.append(labels[pick])
    _info(win, name, eng.recover_slots(kind, picked))
    win.changed()


def song_of_rest_flow(win) -> None:
    """Chant reposant (Barde 2014) : un dé, ajouté à vos soins de dés de vie ; les alliés ajoutent ce nombre aux
    leurs (soin à saisir sur leur fiche)."""
    eng = win.engine
    die = eng.song_of_rest_die()
    if not die:
        return
    n = _roll(win, "Chant reposant — 1d{}".format(die), "1d{}".format(die))
    if n is None:
        return
    healed = eng.heal(n) if eng.spent_hit_dice_this_rest() else 0
    _info(win, "🎶 Chant reposant", "1d{} = {}.\n\n{}Chaque allié qui a dépensé au moins un dé de vie pendant ce "
          "repos regagne {} PV de plus (à ajouter comme un soin sur sa fiche).".format(
              die, n, "Vous regagnez {} PV (vous avez dépensé des dés de vie).\n\n".format(healed) if healed else
              "Vous n'avez pas dépensé de dé de vie : pas de bonus pour vous.\n\n", n))
    win.changed()
