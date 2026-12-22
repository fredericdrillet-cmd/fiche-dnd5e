"""
Bestiaire du MJ (carte tactique de l'interface web) : data/bestiaire_mj.json.

Base : le bestiaire aidedd.org (traduction du SRD et des Basic Rules) fourni par l'utilisateur, nettoyé
(noms « Chauve - souris » -> « Chauve-souris », PV moyens calculés, champs vides retirés), complété par les créatures
du moteur qui n'y sont pas (bestiaire des formes sauvages, familiers et invocations à FP fixe ; les esprits dont les
statistiques dépendent du niveau du sort ou de la classe ne sont pas des monstres à poser et sont laissés de côté).

Le fichier n'est pas une donnée de règles du moteur (NOT_RULES_DATA) : seule l'interface web le lit.

Usage : python tools/build_bestiaire_mj.py CHEMIN/monstres_aidedd.json [--check]
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from core.rules import norm  # noqa: E402

OUT = ROOT / "data" / "bestiaire_mj.json"
ABS = ("FOR", "DEX", "CON", "INT", "SAG", "CHA")
EN_AB = ("str", "dex", "con", "int", "wis", "cha")
XP = {"0": 10, "1/8": 25, "1/4": 50, "1/2": 100, "1": 200, "2": 450, "3": 700, "4": 1100, "5": 1800, "6": 2300,
      "7": 2900, "8": 3900, "9": 5000, "10": 5900, "11": 7200, "12": 8400, "13": 10000, "14": 11500, "15": 13000,
      "16": 15000, "17": 18000, "18": 20000, "19": 22000, "20": 25000, "21": 33000, "22": 41000, "23": 50000,
      "24": 62000, "25": 75000, "26": 90000, "27": 105000, "28": 120000, "29": 135000, "30": 155000}
SPEEDS = {"walk": "", "fly": "vol", "swim": "nage", "climb": "escalade", "burrow": "creusement"}


def key(name: str) -> str:
    """Clé de comparaison des noms : sans accents, casse, espaces ni tirets."""
    return re.sub(r"[^a-z0-9]", "", norm(name))


def slug(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", norm(name)).strip("_")


def clean_name(name: str) -> str:
    """« Gobelin - chef » -> « Gobelin-chef », « Dragon d ' or , adulte » -> « Dragon d'or, adulte »."""
    name = re.sub(r"\s+-\s+", "-", (name or "").strip())
    whole = re.fullmatch(r"\(\s*(.*?)\s*\)", name)       # « ( svirfnebelin ) » -> « Svirfnebelin »
    if whole:
        name = whole.group(1)
        name = name[:1].upper() + name[1:]
    return re.sub(r"\s+,", ",", re.sub(r"\s*'\s*", "'", name))


# Morceaux d'une capacité coupés au mauvais point dans le fichier aidedd (« … un jet de sauvegarde de » puis une
# « capacité » nommée « Constitution DD 13 ») : ils sont recollés à la précédente.
_FRAGMENT = re.compile(r"^(DD \d|(Force|Dextérité|Constitution|Intelligence|Sagesse|Charisme)( \([^)]*\))? DD \d|"
                       r"En cas d|(Le|La|Les) \w+ (ne|peut|est)\b)")


def merge_fragments(items: list) -> list:
    """Recolle les morceaux (traits [nom, texte] ou actions {nom, texte}) au texte de la capacité précédente."""
    out: list = []
    for it in items or []:
        pair = isinstance(it, (list, tuple))
        name, text = (it[0], it[1]) if pair else (it.get("nom", ""), it.get("texte", ""))
        if out and _FRAGMENT.match(name or "") and not (not pair and it.get("toucher") is not None):
            prev = out[-1]
            sep = "" if name.endswith(")") else "."
            joined = "{} {}{} {}".format((prev[1] if isinstance(prev, list) else prev.get("texte", "")).rstrip(),
                                         name, sep, text).strip()
            if isinstance(prev, list):
                prev[1] = joined
            else:
                prev["texte"] = joined
            continue
        out.append([name, text] if pair else dict(it))
    return out


def avg_hp(formula: str) -> int:
    """PV moyens d'une formule « 18d10+36 » (arrondi inférieur, comme le Monster Manual)."""
    m = re.fullmatch(r"\s*(\d+)d(\d+)\s*(?:([+-])\s*(\d+))?\s*", formula or "")
    if not m:
        n = re.match(r"\s*(\d+)", formula or "")
        return int(n.group(1)) if n else 1
    n, d = int(m.group(1)), int(m.group(2))
    bonus = int(m.group(4) or 0) * (-1 if m.group(3) == "-" else 1)
    return max(1, int(n * (d + 1) / 2) + bonus)


def from_aidedd(m: dict) -> dict:
    out = {"id": slug(clean_name(m["nom"])), "nom": clean_name(m["nom"]), "taille": m["taille"], "type": m["type"],
           "alignement": m.get("alignement", ""), "ca": int(m["ca"]), "ca_note": m.get("ca_note", ""),
           "pv": m["pv"].replace(" ", ""), "pv_moy": avg_hp(m["pv"].replace(" ", "")), "vitesse": m.get("vitesse", ""),
           "stats": list(m["stats"]), "fp": str(m["fp"]), "xp": int(m.get("xp") or XP.get(str(m["fp"]), 0)),
           "sauvegardes": dict(m.get("sauvegardes") or {}), "competences": m.get("competences", ""),
           "sens": m.get("sens", ""), "langues": m.get("langues", ""),
           "traits": merge_fragments([[t[0], t[1]] for t in m.get("traits") or []]),
           "actions": merge_fragments(list(m.get("actions") or [])),
           "origine": "aidedd"}
    for k in ("resistances", "immunites", "immunites_etats", "vulnerabilites", "description"):
        if m.get(k):
            out[k] = m[k]
    if m.get("reactions"):
        out["reactions"] = merge_fragments(list(m["reactions"]))
    if m.get("legendaire"):
        out["legendaire"] = dict(m["legendaire"], actions=merge_fragments(m["legendaire"].get("actions") or []))
    return out


def _reach(a: dict) -> str:
    rng = (a.get("range") or "").replace("m", "").strip().replace(".", ",")
    if a.get("attack_type") == "melee":
        return f"corps à corps allonge {rng or '1,5'} m"
    if a.get("attack_type") == "ranged":
        return f"à distance portée {rng} m"
    if a.get("attack_type") in ("melee_or_ranged", "both"):
        return f"corps à corps ou à distance {rng} m"
    return ""


def from_entity(e: dict) -> dict:
    sp = e.get("speed") or {}
    speed = ", ".join(((SPEEDS.get(k, k) + " ") if SPEEDS.get(k, k) else "") + v.replace("m", " m")
                      for k, v in sp.items() if v)
    actions = []
    for a in e.get("actions") or []:
        act = {"nom": a["name"], "texte": a.get("description", "")}
        if a.get("attack_bonus") is not None and a.get("attack_type") not in (None, "none", ""):
            act["toucher"] = int(a["attack_bonus"])
            act["portee"] = _reach(a)
        if a.get("damage_dice"):
            act["degats"] = a["damage_dice"].replace(" ", "")
            act["type"] = (a.get("damage_type") or "").lower()
        if a.get("save"):
            act["dd"], act["sauvegarde"] = a["save"].get("dc"), (a["save"].get("ability") or "").upper()
        actions.append(act)
    cr = str(e.get("cr"))
    hp = (e.get("hp_formula") or str(e.get("hp_base") or 1)).replace(" ", "")
    out = {"id": slug(e["name"]), "nom": e["name"], "taille": e.get("size", "M"), "type": e.get("type", ""),
           "alignement": e.get("alignment", ""), "ca": int(e.get("ac") or 10), "ca_note": e.get("ac_note", ""),
           "pv": hp, "pv_moy": int(e.get("hp_base") or avg_hp(hp)), "vitesse": speed,
           "stats": [int((e.get("stats") or {}).get(k, 10)) for k in EN_AB], "fp": cr, "xp": XP.get(cr, 0),
           "sauvegardes": {k.upper().replace("WIS", "SAG").replace("STR", "FOR").replace("CHA", "CHA"): v
                           for k, v in (e.get("saves") or {}).items()},
           "competences": ", ".join(f"{k} {v:+d}" for k, v in (e.get("skills") or {}).items()),
           "sens": ", ".join(x for x in (e.get("senses") or "",
                                         f"Perception passive {e['passive_perception']}"
                                         if e.get("passive_perception") else "") if x),
           "langues": e.get("languages", ""),
           "traits": [[t["name"], t.get("description", "")] for t in e.get("traits") or []],
           "actions": actions, "origine": "moteur"}
    for src, dst in (("damage_resistances", "resistances"), ("damage_immunities", "immunites"),
                     ("condition_immunities", "immunites_etats"), ("damage_vulnerabilities", "vulnerabilites")):
        if e.get(src):
            out[dst] = ", ".join(e[src]) if isinstance(e[src], list) else str(e[src])
    if e.get("reactions"):
        out["reactions"] = [{"nom": r["name"], "texte": r.get("description", "")} for r in e["reactions"]]
    return out


_ATTACK = re.compile(r"^(?P<nom>[^.]+)\.\s*\+(?P<tch>\d+),\s*(?P<rng>[\d,]+) m,\s*(?P<deg>[\dd+\- ]+)\s*(?P<type>\w+)?")


def from_beast(b: dict) -> dict:
    """Bête du bestiaire des formes sauvages (format du moteur, normalize_beast)."""
    actions = []
    for line in b["actions"]:
        m = _ATTACK.match(line)
        if m:
            actions.append({"nom": m["nom"].strip(), "texte": "", "toucher": int(m["tch"]),
                            "portee": f"corps à corps allonge {m['rng']} m", "degats": m["deg"].replace(" ", ""),
                            "type": (m["type"] or "").rstrip("s")})
        else:
            actions.append({"nom": line.rstrip("."), "texte": ""})
    pv = re.search(r"\(([^)]+)\)", b["pv"])
    formula = pv.group(1).replace(" ", "") if pv else b["pv"]
    ca = re.match(r"(\d+)\s*(?:\((.*)\))?", str(b["ca"]))
    size = b["taille"]
    kind = re.match(r"(.*?) de taille", b["type"])
    return {"id": slug(b["nom"]), "nom": b["nom"], "taille": size, "type": kind.group(1) if kind else "Bête",
            "alignement": "sans alignement", "ca": int(ca.group(1)), "ca_note": ca.group(2) or "",
            "pv": formula, "pv_moy": avg_hp(formula), "vitesse": b["vitesse"],
            "stats": [int(b["carac"][k][0]) for k in ABS], "fp": b["fp_txt"], "xp": b["px"] or XP.get(b["fp_txt"], 0),
            "sauvegardes": {}, "competences": b.get("competences", ""), "sens": b.get("sens", ""),
            "langues": b.get("langues", ""), "traits": [[t.rstrip("."), ""] for t in b["traits"]],
            "actions": actions, "origine": "moteur"}


def build(aidedd_path: Path) -> dict:
    from core.data_loader import Database
    raw = json.loads(aidedd_path.read_text(encoding="utf-8"))
    monsters = [from_aidedd(m) for m in raw]
    seen = {key(m["nom"]) for m in monsters}
    db = Database(ROOT / "data")
    extra = []
    for b in db.beasts.values():
        if key(b["nom"]) not in seen:
            extra.append(from_beast(b))
            seen.add(key(b["nom"]))
    for e in db.entities.values():                  # FP fixe seulement (pas d'esprit qui dépend du niveau)
        if e.get("cr") in (None, "") or e.get("entity_type") == "class_companion" or "(" in e["name"]:
            continue
        k = key(e["name"])
        if k in seen or key(e["name"].split("/")[-1]) in seen:
            continue
        extra.append(from_entity(e))
        if "/" in e["name"]:                        # « Grenouille / Crapaud » : la grenouille est déjà là
            extra[-1]["nom"] = e["name"].split("/")[-1].strip()
            extra[-1]["id"] = slug(extra[-1]["nom"])
        seen.add(k)
    monsters += extra
    ids = set()
    for m in monsters:                              # identifiants uniques
        base, n = m["id"], 2
        while m["id"] in ids:
            m["id"], n = f"{base}_{n}", n + 1
        ids.add(m["id"])
    monsters.sort(key=lambda m: norm(m["nom"]))
    return {"bestiaire_mj": {"source": "aidedd.org (traduction du SRD 5.1 et des Basic Rules) et créatures du moteur",
                             "nombre": len(monsters), "monstres": monsters}}


def main(argv: list[str]) -> int:
    paths = [a for a in argv if not a.startswith("--")]
    if not paths:
        print(__doc__)
        return 2
    data = build(Path(paths[0]))
    text = json.dumps(data, ensure_ascii=False, indent=1) + "\n"
    if "--check" in argv:
        same = OUT.exists() and OUT.read_text(encoding="utf-8") == text
        print("à jour" if same else "à régénérer")
        return 0 if same else 1
    OUT.write_text(text, encoding="utf-8")
    print(f"{OUT.name} : {data['bestiaire_mj']['nombre']} monstres")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
