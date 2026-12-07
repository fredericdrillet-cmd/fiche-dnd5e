"""
Jets de dés de la table — calculés côté serveur par le moteur (`core/`), jamais par le navigateur.

Chaque jet part d'une demande {kind, ...} envoyée par une fiche (intégrée ou détachée) ; le moteur construit le
RollSpec (mêmes bonus, avantages, planchers que l'application bureau : Talent fiable, Chanceux du halfelin,
critique du Champion…), `core.dice` tire les dés, et le résultat devient une entrée du chat commun :

    [Aragorn] Athlétisme (Force) (1d20+5) : [14] + 5 = 19

Types de jets : ability, skill, save, initiative, death, weapon_attack, weapon_damage, spell_attack, spell_damage,
free (formule libre « 2d6+3 »), hit_die (dé de vie : soigne le personnage).
Les jets qui modifient la fiche (initiative, jet contre la mort, dé de vie) renvoient aussi le personnage modifié.
"""
from __future__ import annotations

import random
from typing import Optional

from core import dice as D
from core import rules as R
from core.rules import ABILITIES, norm

from .dnd_engine import ActionError, load_character

STATEFUL = ("initiative", "death", "hit_die")       # jets qui modifient la fiche
MODES = {"": "", "normal": "", "avantage": "avantage", "desavantage": "désavantage", "désavantage": "désavantage"}


def _num(v: int) -> str:
    return "+ {}".format(v) if v >= 0 else "- {}".format(-v)


def _formula_d20(spec: D.RollSpec) -> str:
    base = "2d20" if spec.mode in ("avantage", "désavantage") else "1d20"
    flat = spec.flat
    dice = "".join(t.dice for t in spec.terms if t.dice)
    return base + ("{:+d}".format(flat) if flat else "") + dice


def _force_mode(spec: D.RollSpec, mode: str) -> None:
    """Le joueur impose l'avantage ou le désavantage (décision du MJ), comme dans la fenêtre de dés du bureau."""
    mode = MODES.get(norm(mode or ""), "") if mode else ""
    if mode == "avantage":
        spec.avantage = list(spec.avantage) + ["Décision du MJ"]
    elif mode == "désavantage":
        spec.desavantage = list(spec.desavantage) + ["Décision du MJ"]
    D.sync_mode(spec)


def d20_entry(spec: D.RollSpec, who: str, rng=None) -> tuple[dict, D.RollResult]:
    res = D.roll_d20(spec, rng)
    if len(res.d20s) > 1:
        dice_txt = "[{} → {}]".format(", ".join(str(x) for x in res.d20s), res.natural)
    else:
        dice_txt = "[{}]".format(res.natural)
    parts, mods = [dice_txt], []
    for term, value in zip(spec.terms, res.term_values):
        if term.dice:
            parts.append("{} ({} {})".format(_num(value), term.label, term.dice))
        else:
            parts.append(_num(value))
        mods.append({"label": term.label, "value": value, "dice": term.dice})
    formula = _formula_d20(spec)
    title = spec.title
    total_txt = str(res.total)
    if res.auto_fail:
        total_txt += " (échec automatique)"
    text = "[{}] {} ({}) : {} = {}".format(who, title, formula, " ".join(parts), total_txt)
    notes = spec.mode_lines() + ([res.adjust] if res.adjust else []) + ([spec.note] if spec.note else [])
    entry = {"type": "dice", "roll_kind": spec.kind, "label": title, "formula": formula,
             "dice": [{"faces": 20, "value": v, "kept": i == res.d20s.index(res.natural)}
                      for i, v in enumerate(res.d20s)],
             "modifiers": mods, "total": res.total, "mode": spec.mode,
             "crit": res.critical == "succes", "fumble": res.critical == "echec" or res.auto_fail,
             "text": text, "notes": [n for n in notes if n]}
    return entry, res


def damage_entry(title: str, formula: str, who: str, damage_type: str = "", note: str = "", kind: str = "degats",
                 crit: bool = False, rng=None) -> dict:
    if crit:
        formula = D.critical_formula(formula)
        if "critique" not in norm(title):
            title += " (critique)"
    spec = D.DamageSpec(title, formula, damage_type, note, kind)
    res = D.roll_damage(spec, rng)
    groups, _flat = D.parse_damage(formula)
    shown = "[{}]".format(", ".join(str(v * sign) for _f, v, sign in res.dice)) if res.dice else ""
    detail = " ".join(x for x in (shown, _num(res.flat) if res.flat else "") if x)
    suffix = " {}".format(damage_type) if damage_type else ""
    text = "[{}] {} ({}) : {} = {}{}".format(who, title, formula.replace(" ", ""), detail or "0", res.total, suffix)
    return {"type": "dice", "roll_kind": kind, "label": title, "formula": formula.replace(" ", ""),
            "dice": [{"faces": f, "value": v * sign} for f, v, sign in res.dice],
            "modifiers": [{"label": "fixe", "value": res.flat, "dice": ""}] if res.flat else [],
            "total": res.total, "mode": "", "crit": crit, "fumble": False, "text": text,
            "notes": [n for n in (damage_type, note) if n]}


def _weapon_slot(ch, req: dict) -> dict:
    key = req.get("key")
    if key not in ("armes_cac", "armes_distance"):
        raise ActionError("Emplacement d'arme inconnu.")
    slots = getattr(ch, key)
    try:
        i = int(req.get("index", 0))
    except (TypeError, ValueError):
        raise ActionError("Emplacement d'arme inconnu.")
    if not 0 <= i < len(slots) or not slots[i].get("nom"):
        raise ActionError("Aucune arme dans cet emplacement.")
    return slots[i]


def _slot_level(req: dict) -> int:
    try:
        return max(0, min(9, int(req.get("slot_level") or 0)))
    except (TypeError, ValueError):
        return 0


def roll(data: dict, req: dict, rng: Optional[random.Random] = None) -> tuple[Optional[dict], dict]:
    """Effectue un jet pour le personnage `data`. Renvoie (personnage modifié ou None, entrée de chat)."""
    eng, ch = load_character(data)
    who = ch.nom or "Sans nom"
    kind = str(req.get("kind", ""))
    changed = False
    mode = str(req.get("mode", "") or "")

    def d20(spec) -> tuple[dict, D.RollResult]:
        spec = eng.prepare_d20_spec(spec)
        _force_mode(spec, mode)
        return d20_entry(spec, who, rng)

    with eng.batch():
        if kind == "ability":
            ab = req.get("ability")
            if ab not in ABILITIES:
                raise ActionError("Caractéristique inconnue.")
            entry, _ = d20(eng.ability_check_spec(ab))
        elif kind == "skill":
            name = req.get("skill")
            if name not in {r["nom"] for r in eng.skill_rows()}:
                raise ActionError("Compétence inconnue.")
            entry, _ = d20(eng.skill_spec(name))
        elif kind == "save":
            ab = req.get("ability")
            if ab not in ABILITIES:
                raise ActionError("Caractéristique inconnue.")
            entry, _ = d20(eng.save_spec(ab))
        elif kind == "initiative":
            entry, res = d20(eng.initiative_spec())
        elif kind == "death":
            entry, res = d20(eng.death_save_spec())
        elif kind == "weapon_attack":
            spec = eng.weapon_attack_spec(_weapon_slot(ch, req))
            if spec is None:
                raise ActionError("Arme inconnue.")
            entry, _ = d20(spec)
        elif kind == "weapon_damage":
            spec = eng.weapon_damage_spec(_weapon_slot(ch, req), offhand=bool(req.get("offhand")))
            if spec is None:
                raise ActionError("Cette arme n'inflige pas de dégâts chiffrés.")
            entry = damage_entry(spec.title, spec.formula, who, spec.damage_type, spec.note, spec.kind,
                                 bool(req.get("crit")), rng)
        elif kind == "spell_attack":
            spec = eng.spell_attack_spec(str(req.get("spell", "")), str(req.get("classe", "")), _slot_level(req))
            if spec is None:
                raise ActionError("Ce sort ne demande pas de jet d'attaque.")
            entry, _ = d20(spec)
        elif kind == "spell_damage":
            name = str(req.get("spell", ""))
            sp = eng.db.find_spell(name)
            if not sp:
                raise ActionError("Sort inconnu.")
            if sp.get("niveau"):
                vals = eng.spell_values(sp["nom"], _slot_level(req), str(req.get("classe", ""))) or {}
                heal = bool(vals.get("soins")) and not vals.get("degats")
                formula = vals.get("soins") if heal else vals.get("degats")
                title = "{} — {} (niv. {})".format("Soins" if heal else "Dégâts", sp["nom"], vals.get("niveau", ""))
                dtype = "" if heal else (vals.get("type_degats") or sp.get("type_degats", ""))
            else:
                st = eng.cantrip_stats(sp["nom"]) or {}
                formula, heal = st.get("degats", ""), False
                title, dtype = "Dégâts — " + sp["nom"], st.get("type_degats", "")
            if not formula or not D.has_dice(formula):
                raise ActionError("Pas de formule de dégâts pour ce sort.")
            entry = damage_entry(title, formula, who, dtype, "", "soins" if heal else "degats",
                                 bool(req.get("crit")) and not heal, rng)
        elif kind == "free":
            formula = D.free_formula(str(req.get("formula", ""))[:60])
            if not formula:
                raise ActionError("Formule invalide (ex. 1d20+5, 2d6+3, d%).")
            label = str(req.get("label", "") or "Jet libre")[:80]
            entry = damage_entry(label, formula, who, "", "", "de", False, rng)
        elif kind == "hit_die":
            die = str(req.get("die", ""))
            res = eng.spend_hit_die(die)
            if not res:
                raise ActionError("Plus de dé de vie de ce type.")
            changed = True
            entry = {"type": "dice", "roll_kind": "soins", "label": "Dé de vie " + die,
                     "formula": "1{}{:+d}".format(die, res["con"]),
                     "dice": [{"faces": int(die.lstrip("d") or 0), "value": res["jet"]}],
                     "modifiers": [{"label": "Constitution", "value": res["con"], "dice": ""}],
                     "total": res["gain"], "mode": "", "crit": False, "fumble": False,
                     "text": "[{}] Dé de vie (1{}{:+d}) : [{}] {} = {} PV récupéré(s)".format(
                         who, die, res["con"], res["jet"], _num(res["con"]), res["gain"]),
                     "notes": []}
        else:
            raise ActionError("Type de jet inconnu.")

        if kind == "initiative":
            eng.record_initiative(res.total)
            changed = True
            entry["notes"] = entry["notes"] + list(getattr(eng, "_last_initiative_msgs", []) or [])
        elif kind == "death":
            if ch.pv_actuels != 0:
                raise ActionError("Les jets contre la mort ne se font qu'à 0 PV.")
            entry["notes"] = entry["notes"] + [eng.apply_death_save(res.natural, res.total)]
            changed = True
        if changed:
            eng.record_roll(entry["label"], entry["roll_kind"], entry["total"], entry["text"], entry.get("mode", ""),
                            [d["value"] for d in entry["dice"]])
            eng.normalize()

    entry.update(character_name=who, author=ch.joueur or who)
    return (ch.to_dict() if changed else None), entry


def engine_roll_entry(roll: dict, who: str) -> dict:
    """Jet produit par une action de la fiche (tuile « En partie » : attaque, sort, capacité) -> entrée de chat."""
    detail = roll.get("detail", "")
    text = "[{}] {} : {} = {}".format(who, roll.get("titre", "Jet"), detail, roll.get("total", ""))
    return {"type": "dice", "roll_kind": "action", "label": roll.get("titre", ""), "formula": "",
            "dice": [], "modifiers": [], "total": roll.get("total"), "mode": "", "crit": bool(roll.get("crit")),
            "fumble": bool(roll.get("fail")), "text": text, "notes": list(roll.get("notes") or []),
            "character_name": who}


__all__ = ["roll", "engine_roll_entry", "d20_entry", "damage_entry", "R"]
