"""
v54 — Bloc « Créatures » de l'onglet En partie, sous les tuiles du personnage : une rangée compacte par créature
active de la ménagerie (compagnon, familier, monture, créatures d'un sort regroupées : 8 loups = une rangée).

Chaque rangée : PV de chaque créature (modifiables, dégâts avec PV temporaires d'abord ; une créature de sort
disparaît à 0 PV), CA, qui agit quand, ses attaques (jet animé ; ou toutes les créatures du groupe d'un coup), une
tuile Sauvegarde et une tuile Tests et compétences. Les créatures « Congédié » (onglet Familiers / Invocations) n'y figurent pas ; sans créature, le bloc est masqué :
rien ne change.
"""
from __future__ import annotations

from PyQt6.QtWidgets import (QDialog, QDialogButtonBox, QGridLayout, QGroupBox, QHBoxLayout, QPushButton, QSpinBox,
                             QVBoxLayout, QWidget)

from core import dice as D
from core import rules as R
from .common import make_label, rich_tip
from .dialogs import ask_choice, ask_int, ask_yes_no
from .dice_dialog import roll_damage_dialog, roll_dice
from .game_widgets import clear_layout

ABILITIES = ("Force", "Dextérité", "Constitution", "Intelligence", "Sagesse", "Charisme")


class CreaturePanel(QGroupBox):
    def __init__(self, tab):
        super().__init__("🐾 Créatures — vos invocations, compagnons et familiers actifs")
        self.tab = tab
        self.lay = QVBoxLayout(self)
        self.lay.setSpacing(6)
        self._key = None
        self.shown = False
        self.setVisible(False)
        from PyQt6.QtWidgets import QSizePolicy
        self.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Minimum)   # v54 : rangées lisibles

    @property
    def engine(self):
        return self.tab.engine

    @property
    def win(self):
        return self.tab.win

    # ------------------------------------------------------------------ affichage
    def refresh(self) -> None:
        rows = self.engine.creature_rows()
        key = tuple((r["cle"], r["nom"], r["ca"], r["tour"], r.get("monture"), tuple((m["uid"], m["pv"], m["pv_max"], m["pv_temp"], m["statut"])
                                                                   for m in r["membres"]),
                     tuple((a["nom"], a["bonus"], a["degats"]) for a in r["attaques"]),
                     tuple(a["nom"] for a in r.get("actions", []))) for r in rows)
        self.shown = bool(rows)
        self.setVisible(self.shown)
        if key == self._key:
            return
        self._key = key
        clear_layout(self.lay)
        for r in rows:
            self.lay.addWidget(self._row(r))

    def _row(self, r: dict) -> QWidget:
        box = QWidget()
        v = QVBoxLayout(box)
        v.setContentsMargins(0, 2, 0, 2)
        v.setSpacing(3)
        title = "{}{}".format(r["nom"], " ×{}".format(r["nombre"]) if r["nombre"] > 1 else "")
        head = QHBoxLayout()
        head.addWidget(make_label(title, "head"))
        head.addWidget(make_label("CA {} · {} · {}".format(r["ca"], r["origine"], r["tour"]), "muted", wrap=True), 1)
        v.addLayout(head)
        hp = QHBoxLayout()
        for i, m in enumerate(r["membres"], start=1):
            spin = QSpinBox()
            spin.setRange(0, max(1, m["pv_max"]))
            spin.setValue(m["pv"])
            spin.setPrefix("#{} ".format(i) if r["nombre"] > 1 else "PV ")
            spin.setSuffix(" / {}{}{}".format(m["pv_max"], " (+{} temp.)".format(m["pv_temp"]) if m["pv_temp"] else "",
                                              " — " + m["statut"] if m["statut"] != "Actif" else ""))
            spin.setToolTip(rich_tip(m["nom"], "Points de vie actuels{}. Une créature appelée par un sort disparaît "
                                               "à 0 PV.".format(" — " + m["statut"] if m["statut"] != "Actif" else "")))
            spin.valueChanged.connect(lambda val, uid=m["uid"]: self._on_hp(uid, val))
            hp.addWidget(spin)
        dmg = QPushButton("💥 Dégâts…")
        dmg.setToolTip(rich_tip("Dégâts subis", "Retire des PV (les PV temporaires d'abord)."))
        dmg.clicked.connect(lambda _=False, row=r: self._on_damage(row))
        hp.addWidget(dmg)
        hp.addStretch(1)
        v.addLayout(hp)
        acts = QHBoxLayout()
        if r.get("chevauchable"):                        # v54 : combat monté — une seule monture à la fois
            ride = QPushButton("🐎 Descendre" if r.get("monture") else "🐎 En selle")
            ride.setToolTip(rich_tip("Combat monté", "Monter ou descendre coûte la moitié de votre vitesse "
                                                     "(1,5 m pour le Cavalier). Une seule monture à la fois."))
            ride.clicked.connect(lambda _=False, row=r: self._on_ride(row))
            acts.addWidget(ride)
        if r.get("monture") == "Contrôlée":
            for name, why in (("Foncer", "vitesse doublée pour ce tour"), ("Se désengager", "pas d'attaque "
                              "d'opportunité contre elle"), ("Esquiver", "les attaques contre elle ont un désavantage")):
                b = QPushButton(name)
                b.setToolTip(rich_tip(name, "Action de la monture contrôlée : " + why + "."))
                b.clicked.connect(lambda _=False, n=name, w=why, row=r: self.win.statusBar().showMessage(
                    "{} : {} ({}).".format(row["nom"], n, w), 8000))
                acts.addWidget(b)
        for a in r["attaques"]:
            if a["bonus"] is not None:
                text = "⚔ {} {} · {}".format(a["nom"], R.fmt_bonus(int(a["bonus"] or 0)), a["degats"] or "—")
            else:
                sv = a.get("save") or {}
                text = ("✦ {} · DD {}".format(a["nom"], sv.get("dc", "?")) if sv else "✦ " + a["nom"]) + \
                    (" · " + a["degats"] if a["degats"] else "")
            if a["tuile"] or r.get("cout"):
                text += " (votre ordre)"
            btn = QPushButton(text)
            btn.setToolTip(rich_tip(a["nom"], a.get("description", "") or text))
            btn.clicked.connect(lambda _=False, row=r, act=a: self._on_attack(row, act))
            acts.addWidget(btn)
        save = QPushButton("🛡 Sauvegarde")
        save.setToolTip(rich_tip("Jet de sauvegarde", "Choisissez la caractéristique : le jet part aussitôt (pour un "
                                                      "groupe, un jet par créature en un clic)."))
        save.clicked.connect(lambda _=False, row=r: self._on_save(row))
        acts.addWidget(save)
        tests = QPushButton("🎲 Tests et compétences")
        tests.clicked.connect(lambda _=False, row=r: self._on_tests(row))
        acts.addWidget(tests)
        acts.addStretch(1)
        v.addLayout(acts)
        extra = r.get("actions") or []                    # v54 : actions du familier (il n'attaque pas)
        for start in range(0, len(extra), 4):             # quatre par ligne : tient en 1366 × 768
            line = QHBoxLayout()
            for a in extra[start:start + 4]:
                b = QPushButton("{} {}".format(a["icone"], a["nom"]))
                b.setToolTip(rich_tip("{} ({})".format(a["nom"], a["type"]), a["effet"]))
                b.clicked.connect(lambda _=False, row=r, act=a: self._on_creature_action(row, act))
                line.addWidget(b)
            line.addStretch(1)
            v.addLayout(line)
        if r.get("monture"):
            for txt in self.engine.mount_reminders():
                v.addWidget(make_label("🐎 " + txt, "muted", wrap=True))
        return box

    def _on_ride(self, row: dict) -> None:
        if row.get("monture"):
            self._done(self.engine.mount_toggle(row["uid"]))
            return
        mode = ask_choice(self.win, "En selle — {}".format(row["nom"]), "Comment la montez-vous ?",
                          ["Contrôlée (agit à votre initiative : Foncer, Se désengager, Esquiver)",
                           "Indépendante (sa propre initiative, garde ses attaques)"])
        if mode:
            self._done(self.engine.mount_toggle(row["uid"], mode.split(" (")[0]))

    def _done(self, msg: str = "") -> None:
        if msg:
            self.win.statusBar().showMessage(msg, 8000)
        self._key = None
        self.tab.changed()

    # ------------------------------------------------------------------ PV
    def _on_hp(self, uid: str, value: int) -> None:
        msg = self.engine.creature_set_hp(uid, value)
        if msg and "disparaît" in msg:                   # la rangée change : reconstruite après le signal
            from PyQt6.QtCore import QTimer
            QTimer.singleShot(0, lambda: self._done(msg))
        else:
            self.tab.changed()

    def _pick_member(self, row: dict, title: str) -> str:
        if row["nombre"] == 1:
            return row["membres"][0]["uid"]
        labels = ["#{} {} — {} / {} PV".format(i, m["nom"], m["pv"], m["pv_max"])
                  for i, m in enumerate(row["membres"], start=1)]
        picked = ask_choice(self.win, title, "Quelle créature ?", labels)
        return row["membres"][labels.index(picked)]["uid"] if picked else ""

    def _on_damage(self, row: dict) -> None:
        uid = self._pick_member(row, "Dégâts subis")
        if not uid:
            return
        amount = ask_int(self.win, "Dégâts subis", "Combien de dégâts ?", 1, 1, 999)
        if amount:
            self._done(self.engine.creature_damage(uid, amount))

    # ------------------------------------------------------------------ attaques
    def _on_attack(self, row: dict, act: dict) -> None:
        if act["tuile"]:                                 # compagnon : votre action / action bonus est dépensée
            self.tab._on_turn_tile(act["tuile"])
            return
        if row["nombre"] > 1 and act["bonus"] is not None:
            how = ask_choice(self.win, "{} — {}".format(row["nom"], act["nom"]), "Qui attaque ?",
                             ["Une seule créature (dés animés)",
                              "Les {} ensemble, même cible (résultat groupé)".format(row["nombre"])])
            if not how:
                return
            if how.startswith("Les"):
                ac = ask_int(self.win, "CA de la cible", "Quelle est la CA de la cible ?", 13, 1, 40)
                if ac is None:
                    return
                res = self.engine.creature_group_attack([m["uid"] for m in row["membres"]], act["index"], ac)
                ask_yes_no(self.win, "{} ×{} — {}".format(row["nom"], row["nombre"], act["nom"]),
                           "\n".join(res["lignes"] + ["", "{} touche(s) — {} dégâts {} au total.".format(
                               res["touches"], res["degats"], act["type"])]), yes="OK", no="Fermer",
                           default_no=False)
                return
        eng = self.engine
        inst = eng.menagerie_get(row["uid"])
        if inst is None:
            return
        if row.get("cout"):                              # ordre sans tuile (Lance-flammes, Réparation…) : coût dépensé
            eng.spend_economy(row["cout"])
            self.tab.changed()
        sh = eng.entity_sheet(inst)
        a = sh["actions"][act["index"]]
        save = eng.creature_action_save(a)
        crit = False
        if act["bonus"] is not None:
            r = roll_dice(self.win, eng.entity_attack_spec(inst, a))
            if r is None:
                return
            if r.critical == "echec":
                self.win.statusBar().showMessage("1 naturel : l'attaque rate automatiquement.", 8000)
                return
            crit = r.critical == "succes"
            if not a.get("damage_dice"):
                return
            if not ask_yes_no(self.win, "L'attaque touche-t-elle ?", "{} — {}\n\nd20 = {} → total {}{}. Comparez à la "
                              "CA de la cible.".format(sh["nom"], a["name"], r.natural, r.total,
                                                       " — 20 naturel : dés de dégâts doublés" if crit else ""),
                              yes="Oui : lancer les dégâts", no="Non", default_no=False):
                return
        if a.get("damage_dice"):
            formula = D.critical_formula(str(a["damage_dice"])) if crit else str(a["damage_dice"])
            spec = D.DamageSpec("{} — {}{}".format(sh["nom"], a["name"], " (critique)" if crit else ""), formula,
                                (a.get("damage_type") or "").lower())
            spec.save = save
            roll_damage_dialog(self.win, spec)
        elif save:
            from .dice_dialog import show_save_info
            show_save_info(self.win, save)

    # ------------------------------------------------------------------ jets
    def _on_save(self, row: dict) -> None:
        eng = self.engine
        inst = eng.menagerie_get(row["uid"])
        if inst is None:
            return
        saves = eng.entity_sheet(inst)["sauvegardes"]
        labels = ["{} ({})".format(ab, R.fmt_bonus(saves.get(ab, 0))) for ab in ABILITIES if ab in saves]
        picked = ask_choice(self.win, "Jet de sauvegarde — {}".format(row["nom"]), "Quelle caractéristique ?", labels)
        if not picked:
            return
        ability = picked.split(" (")[0]
        if row["nombre"] == 1:
            roll_dice(self.win, eng.entity_check_spec(inst, ability, True))
            return
        dc = ask_int(self.win, "DD de la sauvegarde", "DD à battre (0 = sans DD : totaux seuls) ?", 0, 0, 40)
        if dc is None:
            return
        res = eng.creature_group_saves([m["uid"] for m in row["membres"]], ability)
        lines = ["{} : d20 {} → {}{}".format(n, d, t, (" ✓ réussite" if t >= dc else " ✗ échec") if dc else "")
                 for n, d, t in res]
        if dc:
            lines += ["", "{} réussite(s), {} échec(s) contre DD {}.".format(
                sum(t >= dc for _n, _d, t in res), sum(t < dc for _n, _d, t in res), dc)]
        ask_yes_no(self.win, "{} ×{} — sauvegarde de {}".format(row["nom"], row["nombre"], ability),
                   "\n".join(lines), yes="OK", no="Fermer", default_no=False)

    def _on_creature_action(self, row: dict, act: dict) -> None:
        """v54 : action d'un familier — rappel de l'effet ; Se cacher / Chercher ouvrent ses tests."""
        self.win.statusBar().showMessage("{} : {} — {}".format(row["nom"], act["nom"], act["effet"]), 12000)
        if act["nom"] in ("Se cacher", "Chercher"):
            self._on_tests(row)

    def _on_tests(self, row: dict) -> None:
        eng = self.engine
        inst = eng.menagerie_get(row["uid"])
        if inst is None:
            return
        sh = eng.entity_sheet(inst)
        dlg = QDialog(self.win)
        dlg.setWindowTitle("{} — tests et compétences".format(sh["nom"]))
        lay = QVBoxLayout(dlg)
        if row["nombre"] > 1:
            lay.addWidget(make_label("Mêmes valeurs pour les {} créatures du groupe.".format(row["nombre"]), "muted"))
        grid = QGridLayout()
        for r_, ab in enumerate(a for a in ABILITIES if a in sh["tests"]):
            grid.addWidget(make_label(ab, "head"), r_, 0)
            t = QPushButton("Test {}".format(R.fmt_bonus(sh["tests"][ab])))
            t.clicked.connect(lambda _=False, a=ab: roll_dice(self.win, eng.entity_check_spec(inst, a)))
            grid.addWidget(t, r_, 1)
            s = QPushButton("Sauvegarde {}".format(R.fmt_bonus(sh["sauvegardes"].get(ab, 0))))
            s.clicked.connect(lambda _=False, a=ab: roll_dice(self.win, eng.entity_check_spec(inst, a, True)))
            grid.addWidget(s, r_, 2)
        lay.addLayout(grid)
        if sh["competences"]:
            lay.addWidget(make_label("Compétences", "head"))
            skills = QGridLayout()
            for i, (name, val) in enumerate(sorted(sh["competences"].items())):
                b = QPushButton("{} {}".format(name, R.fmt_bonus(val)))
                b.clicked.connect(lambda _=False, n=name: roll_dice(self.win, eng.entity_skill_spec(inst, n)))
                skills.addWidget(b, i // 3, i % 3)
            lay.addLayout(skills)
        if sh.get("perception_passive"):
            lay.addWidget(make_label("Perception passive : {}".format(sh["perception_passive"]), "muted"))
        box = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        box.rejected.connect(dlg.reject)
        lay.addWidget(box)
        dlg.exec()


def offer_dismiss(win, title: str) -> list[str]:
    """v54 : fin du combat / repos court — une case par créature temporaire à faire disparaître."""
    eng = win.engine
    temps = eng.temporary_creatures()
    if not temps:
        return []
    from PyQt6.QtWidgets import QCheckBox
    dlg = QDialog(win)
    dlg.setWindowTitle(title)
    lay = QVBoxLayout(dlg)
    lay.addWidget(make_label("Ces créatures ont-elles disparu ? Cochez celles à retirer.", "head", wrap=True))
    boxes = []
    for m in temps:
        box = QCheckBox("{} — {}".format(m.get("nom", ""), m.get("sort_nom") or ""))
        lay.addWidget(box)
        boxes.append((box, m["uid"]))
    buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
    buttons.accepted.connect(dlg.accept)
    buttons.rejected.connect(dlg.reject)
    lay.addWidget(buttons)
    if dlg.exec() != 1:
        return []
    gone = eng.dismiss_creatures([uid for box, uid in boxes if box.isChecked()])
    if gone:
        win.statusBar().showMessage("Créatures retirées : " + ", ".join(gone) + ".", 8000)
    return gone


def show_long_rest_creatures(win) -> None:
    """v54 : fin du repos long — créatures désinvoquées et rappel des morts-vivants animés."""
    info = getattr(win.engine, "last_rest_creatures", None) or {}
    lines = []
    if info.get("desinvoquees"):
        lines.append("Créatures désinvoquées : " + ", ".join(info["desinvoquees"]) + ".")
    if info.get("morts_vivants"):
        lines.append("Morts-vivants animés ({}) : le contrôle dure 24 heures — relancez Animation des morts ou "
                     "Création de mort-vivant pour le garder.".format(", ".join(info["morts_vivants"])))
    if lines:
        ask_yes_no(win, "🐾 Créatures après le repos long", "\n\n".join(lines), yes="OK", no="Fermer",
                   default_no=False)
    win.engine.last_rest_creatures = {}
