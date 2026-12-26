"""v70 — capacités de sous-classe décidées au moment où l'attaque touche (vérification des 152 sous-classes) : elles
n'avaient qu'une tuile à cliquer à part. `OnHitMixin.on_hit_options` les propose comme cases de « L'attaque
touche-t-elle ? », seulement avec l'arme qui convient.

RIDERS : id de l'action → {arme : « tout » (tout jet d'attaque, sorts compris), « arme » (arme ou mains nues), « cac »,
« mains », « kensei » (arme, pas les mains nues), « arc », « feu » (arme à feu), « psy » (lames psychiques) ; groupe
(une seule case du groupe) ; tour (une fois par tour) ; exige (case qui doit aussi être cochée) ; seconde (le dé frappe
d'autres créatures : {n : combien, 0 = toutes ; r : cases autour de la cible ; qui ; seule : pas la cible elle-même ;
des : dés propres}) ; soin (PV regagnés = le dé) ; sang (rien contre un mort-vivant ou une créature artificielle) ; ca (le dé s'ajoute à la CA) ; recul (« de » : 1,50 m + 0,30 m par
point du dé) ; marque (état du jeton, fin) ; note}. Les clés `seconde`, `soin`, `ca`, `recul`, `marque` et `note` sont
appliquées par le site (web/attack.py) ; dans l'exe, le libellé les rappelle."""
from __future__ import annotations

import re
from typing import Optional

from . import dice as D
from .rules import norm

RIDERS: dict[str, dict] = {
    # Barde, collège des Épées : une fioriture par tour
    "cap:fioriture_defensive": {"arme": "arme", "groupe": "fioriture", "tour": "fioriture", "ca": True},
    "cap:fioriture_tranchante": {"arme": "arme", "groupe": "fioriture", "tour": "fioriture",
                                 "seconde": {"n": 1, "r": 1, "qui": "ennemis"}},
    "cap:fioriture_mobile": {"arme": "arme", "groupe": "fioriture", "tour": "fioriture", "recul": "de"},
    "cap:frappe_martyr": {"arme": "arme", "soin": True},
    "cap:effroi_toucher": {"arme": "tout"},
    "cap:traversee_enfers": {"arme": "tout", "marque": ("banni", "f")},
    "cap:lame_sang": {"arme": "cac"},
    "cap:lame_sanguine": {"arme": "arme", "marque": ("saignante", "f"), "sang": True},
    "cap:frappe_precise": {"arme": "kensei"},
    "cap:projection_devastatrice": {"arme": "mains", "marque": ("a_terre", ""), "remplace": True},
    "cap:fracas_ossements": {"arme": "mains"},
    "cap:marionnette_sanguine": {"arme": "mains"},
    "cap:paume_vibratoire": {"arme": "mains"},
    "cap:paume_fremissante": {"arme": "mains"},
    "cap:decharge_conductrice": {"arme": "mains", "seconde": {"n": 2, "r": 2, "qui": "ennemis", "seule": True}},
    "cap:poussee_telekinetique": {"arme": "arme", "exige": "psi_frappe", "groupe": "psi_poussee",
                                  "variantes": ("à terre", "repoussée de 3 m")},
    "rupture": {"arme": "psy", "exige": "sournoise"},
    "cap:dechirer_esprit": {"arme": "psy", "exige": "sournoise"},
}
# Tir arcanique : les flèches qui se choisissent quand le tir touche (perforante et chercheuse se tirent sans jet)
SHOTS = {"tir:fleche-explosive": {"seconde": {"n": 0, "r": 2, "qui": "tous"}},
         "tir:fleche-de-saisie": {"marque": ("vitesse_3", "")},
         "tir:fleche-bannissante": {}, "tir:fleche-charmeuse": {}, "tir:fleche-affaiblissante": {},
         "tir:fleche-d-ombre": {}}
# Tir ciblé (Pistoléro) : un dé d'Attaque sournoise en moins contre un effet
AIMED = (("jambe", "jambe : vitesse divisée par deux", "", ""),
         ("bras", "bras : JS de Force ou lâche un objet", "Force", "lâche un objet qu'elle tient"),
         ("tete", "tête : JS de Constitution ou désavantage à ses attaques", "Constitution",
          "désavantage aux jets d'attaque jusqu'à la fin de son prochain tour"))
# Manœuvres décidées au toucher dont la règle n'est pas « le dé aux dégâts »
MANEUVERS_ALSO = {"Attaque balayage": {"seconde": {"n": 1, "r": 1, "qui": "ennemis", "seule": True}},
                  "Frappe agrippante": {"lutte": True}}
MANEUVERS_FX = {"Distraction": {"marque": ("lueur_mystique", "d")}}
# « Ajoutez le dé aux dégâts », mais pas à un coup ordinaire (réaction, ordre à un allié, action bonus avant l'attaque)
MANEUVERS_NOT = ("Riposte", "Commandement", "Garde préparée", "Attaque avec feinte", "Lancer rapide")
EXTRA = ("seconde", "sang", "soin", "temp", "ca", "recul", "marque", "lutte", "remplace", "repli", "continu")


class HitRidersMixin:
    def rider_weapon_fits(self, kind: str, slot: Optional[dict], psy: bool = False) -> bool:
        if kind == "tout":
            return True
        if kind == "psy" or psy:
            return kind in ("psy", "arme") and psy
        if not slot:
            return False
        name = slot.get("nom", "")
        w = self.db.weapons.get(name) or self.model_weapon(name) or {}
        if kind == "arme":
            return True
        if kind == "mains":
            return name == "Mains nues"
        if kind == "kensei":
            mine = {norm(x) for x in self.kensei_weapons()}   # v88 : ses armes de kensei (toute arme si rien n'est choisi)
            return name != "Mains nues" and (not mine or norm(name) in mine)
        if kind == "cac":
            return name == "Mains nues" or w.get("type") == "cac"
        low = norm(name)
        if kind == "arc":
            return low.startswith("arc ") or norm(slot.get("modele", "")).startswith("arc ")
        return any(x in low for x in ("pistolet", "mousquet", "fusil", "revolver", "tromblon", "arme a feu"))

    def table_riders(self, slot: Optional[dict], acts: dict, psy: bool = False) -> list[dict]:
        """Cases de RIDERS, du Tir arcanique et du Tir ciblé pour cette arme."""
        out = []
        for a in acts.values():
            aid = a["id"]
            row = RIDERS.get(aid)
            shot = SHOTS.get(aid)
            if shot is not None:
                row = dict(shot, arme="arc", groupe="tir", tour="tir_arcanique")
            if not row or not a.get("disponible") or not self.rider_weapon_fits(row["arme"], slot, psy):
                continue
            turn = row.get("tour") or ("touche:" + aid if a.get("par_tour") else "")
            if turn and self.per_turn_used(turn):
                continue
            formula = str(a.get("formule") or "").strip()
            dice = D.has_dice(formula)
            sec = row.get("seconde") or {}
            text = self._short_text(re.sub(r"^[^:.]{0,110}?\b(?:touch\w+|frappe à mains nues[^:.]{0,40}|attaque d'arme réussie)[^:.]{0,30}:\s*", "",
                                           a.get("description", "")), 170)
            out.append({"key": aid, "label": "{} — {}".format(a["nom"], text), "dice": formula if dice and not sec.get("seule") else "",
                        "type": a.get("type_degats", "") if dice else "", "cout": self.class_action_state(a).get("cout_txt", ""),
                        "action": aid, "niveau": 0, "groupe": row.get("groupe", ""), "sans_des": not dice or bool(sec.get("seule")),
                        **({"tour": turn} if turn else {}), **({"exige": row["exige"]} if row.get("exige") else {}),
                        **{k: row[k] for k in EXTRA if row.get(k)}})
            if sec:
                out[-1]["seconde"] = dict(sec, des=formula, type=a.get("type_degats", ""))
            if row.get("variantes"):                      # un effet au choix : une case chacun
                base = out.pop()
                sv = self.action_save(a) or {}
                out += [dict(base, key="{}:{}".format(aid, i), echec=v, label="{} — JS de {} DD {} ou {}".format(
                    a["nom"], sv.get("carac", "Force"), sv.get("dd", "?"), v)) for i, v in enumerate(row["variantes"])]
            if aid == "cap:lame_sanguine" and self.class_level("Rôdeur") >= 11:
                out[-1]["soin"] = True
        aimed = acts.get("cap:tir_cible")
        if aimed and aimed.get("disponible") and not self.per_turn_used("touche:cap:tir_cible") and \
                self.rider_weapon_fits("feu", slot):
            dc = 8 + self.prof + self.mod("Dextérité")
            for key, label, carac, fail in AIMED:
                out.append({"key": "tir_cible:" + key, "label": "Tir ciblé, " + label, "dice": "", "cout": "1d6 d'Attaque sournoise",
                            "action": "", "niveau": 0, "groupe": "tir_cible", "exige": "sournoise", "moins_sournoise": 1,
                            "tour": "touche:cap:tir_cible",
                            **({"save": {"dd": dc, "carac": carac, "succes": "", "echec": fail, "reussite": "aucun effet",
                                         "calcul": "8 + maîtrise + mod. de Dextérité", "source": "Tir ciblé"}} if carac else
                               {"marque": ("ralenti", "tf")})})
        return out

    def cunning_riders(self, acts: dict) -> list[dict]:
        """v71 — Roublard 2024 : Frappe malicieuse et Coups vicieux, choisis quand l'Attaque sournoise touche. Chaque
        effet retire des d6 à l'Attaque sournoise ; un seul par coup, deux dès le niveau 11 (`lot`)."""
        most = 2 if self.class_level("Roublard") >= 11 else 1
        out = []
        for a in acts.values():
            n = int(a.get("des_sournoise") or 0)
            if not n:
                continue
            sv = self.action_save(a)
            name = a["nom"].split(" : ")[-1]
            text = "JS de {} DD {} ou {}".format(sv["carac"], sv["dd"], sv["echec"]) if sv else \
                "déplacez-vous de la moitié de votre vitesse, sans attaque d'opportunité"
            out.append({"key": a["id"], "label": "Frappe malicieuse, {} — {}".format(name.lower(), text), "dice": "",
                        "cout": "{}d6 d'Attaque sournoise".format(n), "action": "", "niveau": 0, "exige": "sournoise",
                        "moins_sournoise": n, "groupe": "malicieuse", "lot": most,
                        **({"save": dict(sv, source="Frappe malicieuse ({})".format(name.lower()))} if sv else {"repli": True})})
        return out

    @staticmethod
    def _cunning_limit(options: list[dict], chosen: list[str]) -> list[str]:
        """Au plus `lot` cases du groupe « malicieuse » : les suivantes sont ignorées."""
        rows = [o for o in options if o.get("groupe") == "malicieuse" and o["key"] in chosen]
        drop = {o["key"] for o in rows[rows[0]["lot"]:]} if rows else set()
        return [k for k in chosen if k not in drop]

    def maneuver_riders(self, acts: dict) -> list[dict]:
        """Attaque balayage, Frappe agrippante et la feinte déjà préparée (son dé est déjà dépensé)."""
        out = []
        for a in acts.values():
            row = MANEUVERS_ALSO.get(a["nom"]) if a["id"].startswith("manoeuvre:") else None
            if not row or not a.get("disponible"):
                continue
            opt = {"key": "man:" + a["nom"], "label": "Manœuvre : {} — {}".format(a["nom"], {
                "Attaque balayage": "une autre créature à 1,50 m de la cible subit le dé",
                "Frappe agrippante": "tenter d'agripper la cible (action bonus)"}[a["nom"]]), "dice": "",
                "cout": "1 dé de supériorité", "action": a["id"], "niveau": 0, "groupe": "manoeuvre", "sans_des": True}
            opt.update(row)
            if row.get("seconde"):
                opt["seconde"] = dict(row["seconde"], des=a.get("formule") or "", type="")
            out.append(opt)
        if self.etat.get("feinte"):
            a = acts.get("manoeuvre:attaque-avec-feinte") or {}
            out.append({"key": "man:Attaque avec feinte", "label": "Manœuvre : Attaque avec feinte", "dice": a.get("formule") or "",
                        "cout": "dé déjà dépensé", "action": "", "niveau": 0, "groupe": "manoeuvre", "feinte": True,
                        "coche": True})
        return out

    def flourish_ac(self) -> int:
        return int(self.etat.get("fioriture_ca", 0) or 0) if "fioriture_defensive" in self.ch.effets_actifs else 0

    def set_flourish(self, value: int) -> None:
        """Fioriture défensive : le dé lancé s'ajoute à la CA jusqu'au début du prochain tour."""
        self.etat["fioriture_ca"] = max(0, int(value))
        self.add_effect("fioriture_defensive")
