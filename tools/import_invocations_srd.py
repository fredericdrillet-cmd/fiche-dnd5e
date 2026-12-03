"""
v54 — Créatures des sorts de convocation absentes de data/Familiers_Invocations.json, importées du bestiaire SRD 5.1
(CC BY 4.0) du projet GrimoireMJ (data/srd/monstres.json), converties au format de la ménagerie.

Écrit data/Invocations_SRD.json (fichier ajouté, aucun fichier existant n'est réécrit) :
    {"entites_supplementaires": [...],   # nouvelles entités (format Familiers_Invocations.json)
     "liens_sources": {id: [source]}}     # sources de sort ajoutées à des entités existantes (au chargement)

Usage : python tools/import_invocations_srd.py CHEMIN/GrimoireMJ/data/srd/monstres.json [--check]
"""
from __future__ import annotations

import json
import re
import sys
from fractions import Fraction
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from core.rules import norm  # noqa: E402

OUT = ROOT / "data" / "Invocations_SRD.json"
AB = {"FOR": "str", "DEX": "dex", "CON": "con", "INT": "int", "SAG": "wis", "CHA": "cha"}
SPEEDS = {"vol": "fly", "nage": "swim", "escalade": "climb", "creusement": "burrow", "fouissement": "burrow"}

BEAST_NOTE = ("Esprits fées sous forme de bêtes : 1 bête FP 2, 2 FP 1, 4 FP 1/2 ou 8 FP 1/4 (nombre ×2 au niveau 5, "
              "×3 au niveau 7, ×4 au niveau 9). Disparaissent à 0 PV.")
CONJURED = "Amicales envers le lanceur et ses compagnons, initiative de groupe, obéissent aux ordres verbaux."


def cr(x: str) -> float:
    try:
        return float(Fraction(str(x)))
    except (ValueError, ZeroDivisionError):
        return 99.0


def is_type(m: dict, prefix: str) -> bool:
    return norm(m["type"]).startswith(norm(prefix))


# (sort, niveau minimal, filtre, note, type d'entité, durée, contrôle, niveau minimal propre à une créature)
SPELLS = [
    ("Invocation d'animaux", 3, lambda m: is_type(m, "Bête") and 0.25 <= cr(m["fp"]) <= 2, BEAST_NOTE, "summons"),
    ("Invocation d'êtres des bois", 4, lambda m: is_type(m, "Fée") and cr(m["fp"]) <= 2 and "guenaude" not in
     norm(m["nom"]), "Fées : 1 FP 2, 2 FP 1, 4 FP 1/2 ou 8 FP 1/4 (×2 au niveau 6, ×3 au niveau 8).", "summons"),
    ("Invocation de fée", 6, lambda m: is_type(m, "Fée") and cr(m["fp"]) <= 6,
     "Une fée de FP 6 ou moins (FP plus élevé avec un emplacement supérieur).", "summons"),
    ("Invocation d'élémentaires mineurs", 4, lambda m: is_type(m, "Élémentaire") and cr(m["fp"]) <= 2,
     "Élémentaires : 1 FP 2, 2 FP 1, 4 FP 1/2 ou 8 FP 1/4 (×2 au niveau 6, ×3 au niveau 8).", "summons"),
    ("Invocation d'élémentaire", 5, lambda m: is_type(m, "Élémentaire") and cr(m["fp"]) <= 5,
     "Un élémentaire de FP 5 ou moins (FP plus élevé avec un emplacement supérieur).", "summons"),
    ("Invocation de céleste", 7, lambda m: is_type(m, "Céleste") and cr(m["fp"]) <= 5,
     "Un céleste de FP 4 ou moins (FP 5 avec un emplacement de niveau 9).", "summons"),
    ("Convocation de démons mineurs", 3, lambda m: "demon" in norm(m["type"]) and cr(m["fp"]) <= 1,
     "Démons tirés au hasard : 2 FP 1, 4 FP 1/2 ou 8 FP 1/4 (×2 au niveau 6, ×3 au niveau 8). Hostiles si le "
     "cercle de sang est franchi.", "summons"),
    ("Appel de destrier", 2, lambda m: m["nom_vo"] in ("Warhorse", "Pony", "Camel", "Elk", "Mastiff"),
     "Esprit (céleste, fée ou fiélon) sous la forme choisie ; Intelligence 6, comprend une langue.", "mount"),
    ("Appel de destrier supérieur", 4, lambda m: m["nom_vo"] in ("Griffon", "Pegasus", "Dire Wolf", "Rhinoceros",
                                                                 "Saber-Toothed Tiger"),
     "Destrier (céleste, fée ou fiélon) sous la forme choisie ; Intelligence 6, comprend une langue.", "mount"),
]
LEVEL_MIN = {("Invocation de céleste", "Unicorn"): 9}
CONC = {"Appel de destrier": False, "Appel de destrier supérieur": False}


def speed(text: str) -> dict:
    out = {}
    for part in [p.strip() for p in text.split(",") if p.strip()]:
        m = re.match(r"(?:(\w+)\s+)?(\d+(?:[.,]\d+)?)\s*m", part)
        if not m:
            continue
        kind = SPEEDS.get(norm(m.group(1) or ""), "walk")
        out.setdefault(kind, m.group(2).replace(",", ".") + "m")
    return out


def avg(formula: str) -> int:
    total = 0.0
    for sign, n, f, flat in re.findall(r"([+-]?)\s*(?:(\d*)d(\d+)|(\d+))", formula.replace(" ", "")):
        v = (int(n or 1) * (int(f) + 1) / 2) if f else int(flat)
        total += -v if sign == "-" else v
    return max(1, int(total))


def clean(text: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", re.sub(r"<br\s*/?>", " ", text or ""))).strip()


def split_list(text) -> list[str]:
    if isinstance(text, list):
        return text
    return [x.strip() for x in re.split(r";", text or "") if x.strip()]


def action(a: dict) -> dict:
    out = {"name": a["nom"], "description": clean(a.get("texte", "")), "activation": "action", "uses": None,
           "attack_type": "none", "attack_bonus": None, "range": "", "damage_dice": "", "damage_type": "",
           "extra_damage_dice": "", "extra_damage_type": "", "save": None}
    if a.get("toucher") is not None:
        rng = a.get("portee", "")
        ranged = norm(rng).startswith("distance")
        out.update(attack_type="ranged" if ranged else "melee", attack_bonus=int(a["toucher"]),
                   range=re.sub(r"^(corps à corps|distance)\s*(allonge)?\s*", "", rng).replace(" ", ""))
        reach = re.sub(r"^corps à corps\s*", "", re.sub(r"^distance", "portée", rng))
        hit = "Attaque d'arme {} : {:+d} au toucher, {}. Touché : {} ({}) dégâts {}{}".format(
            "à distance" if ranged else "au corps à corps", int(a["toucher"]), reach,
            avg(a.get("degats", "1")), a.get("degats", ""), a.get("type", ""), clean(a.get("texte", "")))
        out["description"] = hit if hit.endswith(".") else hit + "."
    if a.get("degats"):
        out["damage_dice"] = a["degats"]
        out["damage_type"] = (a.get("type") or "").capitalize()
    if a.get("dd") and a.get("sauvegarde"):
        out["save"] = {"ability": a["sauvegarde"], "dc": int(a["dd"]),
                       "on_success": "moitié des dégâts" if a.get("moitie") else ""}
    return out


def entity(m: dict, eid: str, kind: str) -> dict:
    stats = dict(zip(("str", "dex", "con", "int", "wis", "cha"), m["stats"]))
    skills = {}
    for part in [p.strip() for p in (m.get("competences") or "").split(",") if p.strip()]:
        mm = re.match(r"(.+?)\s*([+-]\d+)$", part)
        if mm:
            skills[mm.group(1).strip()] = int(mm.group(2))
    pp = re.search(r"Perception passive (\d+)", m.get("sens", ""))
    senses = re.sub(r",?\s*Perception passive \d+", "", m.get("sens", "")).strip(" ,") or "Aucun sens particulier"
    return {"id": eid, "name": m["nom"], "name_en": m["nom_vo"], "entity_type": kind, "source": "SRD",
            "category": "conjured", "type": m["type"], "size": m["taille"], "alignment": m["alignement"],
            "cr": m["fp"], "ac": m["ca"], "ac_note": m.get("ca_note", ""), "hp_formula": m["pv"],
            "hp_base": avg(m["pv"]), "speed": speed(m.get("vitesse", "")), "stats": stats,
            "saves": {AB[k]: v for k, v in (m.get("sauvegardes") or {}).items() if k in AB}, "skills": skills,
            "senses": senses, "passive_perception": int(pp.group(1)) if pp else 10 + (stats["wis"] - 10) // 2,
            "damage_vulnerabilities": split_list(m.get("vulnerabilites")),
            "damage_resistances": split_list(m.get("resistances")),
            "damage_immunities": split_list(m.get("immunites")),
            "condition_immunities": [x.strip() for x in re.split(r"[;,]", m.get("immunites_etats") or "")
                                     if x.strip()] if isinstance(m.get("immunites_etats"), str)
            else list(m.get("immunites_etats") or []),
            "languages": m.get("langues", "") or "Aucune",
            "traits": [{"name": n, "description": clean(d)} for n, d in m.get("traits", [])],
            "actions": [action(a) for a in m.get("actions", [])],
            "reactions": [{"name": r[0], "description": clean(r[1])} if isinstance(r, list) else
                          {"name": r.get("nom", ""), "description": clean(r.get("texte", ""))}
                          for r in m.get("reactions", []) or []],
            "summon_info": {"origin": "spell", "sources": [], "concentration": True, "duration": "",
                            "control": CONJURED},
            "scaling": None}


def build(srd_path: Path) -> dict:
    srd = json.loads(srd_path.read_text(encoding="utf-8"))
    base = json.loads((ROOT / "data" / "Familiers_Invocations.json").read_text(encoding="utf-8"))
    existing = {e["name_en"]: e for e in base if e.get("name_en")}
    spells = {}
    for p in sorted((ROOT / "data").glob("Magie*.json")):
        d = json.loads(p.read_text(encoding="utf-8"))
        for key, val in d.items():
            if key.startswith("sorts_niveau"):
                for s in val:
                    spells[s["nom"]] = s
    new, links = {}, {}
    for name, lvl, keep, note, kind in SPELLS:
        sp = spells.get(name, {})
        conc = CONC.get(name, True)
        duration = sp.get("duree", "") or ("Concentration, jusqu'à 1 heure" if conc else "")
        for m in sorted((x for x in srd if keep(x)), key=lambda x: norm(x["nom"])):
            src = {"name": name, "kind": "spell", "level_min": LEVEL_MIN.get((name, m["nom_vo"]), lvl),
                   "book": "PHB" if name not in ("Convocation de démons mineurs", "Appel de destrier supérieur")
                   else "XGtE", "notes": note}
            old = existing.get(m["nom_vo"]) or existing.get(re.sub(r"\s*\(.*\)$", "", m["nom_vo"]))
            if old is not None:
                if not any(s["name"] == name for s in (old.get("summon_info") or {}).get("sources", [])):
                    links.setdefault(old["id"], []).append(src)
                continue
            eid = "srd_" + re.sub(r"[^a-z0-9]+", "_", norm(m["nom"])).strip("_")
            ent = new.get(eid) or entity(m, eid, kind)
            if not any(s["name"] == name for s in ent["summon_info"]["sources"]):
                ent["summon_info"]["sources"].append(src)
            if not ent["summon_info"]["duration"]:
                ent["summon_info"].update(concentration=conc, duration=duration)
            new[eid] = ent
    return {"source": "SRD 5.1 (CC BY 4.0) — bestiaire du projet GrimoireMJ (data/srd/monstres.json)",
            "entites_supplementaires": sorted(new.values(), key=lambda e: e["id"]),
            "liens_sources": dict(sorted(links.items()))}


def main(argv: list[str]) -> int:
    if not argv or argv[0].startswith("-"):
        print(__doc__)
        return 2
    data = build(Path(argv[0]))
    text = json.dumps(data, ensure_ascii=False, indent=1) + "\n"
    if "--check" in argv:
        same = OUT.exists() and OUT.read_text(encoding="utf-8") == text
        print("à jour" if same else "à régénérer")
        return 0 if same else 1
    OUT.write_text(text, encoding="utf-8")
    print("{} : {} entités, {} liens".format(OUT.name, len(data["entites_supplementaires"]),
                                             len(data["liens_sources"])))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
