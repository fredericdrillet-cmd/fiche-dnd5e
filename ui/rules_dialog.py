"""
Fenêtre « Règles de la table » (v52) : mode d'édition du personnage (2014, 2024, libre) et règles optionnelles.

Les choix s'appliquent au personnage ouvert (ils sont enregistrés dans sa sauvegarde). La case « Utiliser ces réglages
pour les nouveaux personnages » les mémorise aussi dans les préférences.
"""
from __future__ import annotations

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (QCheckBox, QComboBox, QDialog, QFrame, QGroupBox, QHBoxLayout, QPushButton, QScrollArea,
                             QVBoxLayout, QWidget)

from core import editions as E
from core import house_rules as HR
from core.settings import save_settings
from .common import make_label


class RulesDialog(QDialog):
    def __init__(self, win):
        super().__init__(win)
        self.win = win
        self.setWindowTitle("Règles de la table")
        self.setMinimumWidth(640)
        eng = win.engine
        self._mode = eng.edition_mode
        self._rules = dict(eng.house_rules())

        root = QVBoxLayout(self)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        inner = QWidget()
        lay = QVBoxLayout(inner)
        scroll.setWidget(inner)
        root.addWidget(scroll, 1)

        lay.addWidget(make_label("Édition des règles", "title"))
        box = QGroupBox("Contenu proposé pour ce personnage")
        bl = QVBoxLayout(box)
        self.mode_combo = QComboBox()
        for key, text in E.MODES.items():
            if key != E.MODE_LIBRE or self._mode == E.MODE_LIBRE:      # une seule édition par fiche (mode libre masqué)
                self.mode_combo.addItem(text, key)
        self.mode_combo.setCurrentIndex(max(0, self.mode_combo.findData(self._mode)))
        self.mode_combo.currentIndexChanged.connect(self._on_mode)
        bl.addWidget(self.mode_combo)
        self.mode_help = make_label("", "muted", wrap=True)
        bl.addWidget(self.mode_help)
        self.problems = make_label("", "warning", wrap=True)
        bl.addWidget(make_label("Changer d'édition remplace les classes et sous-classes de la fiche par leur version "
                                "de l'autre édition (niveaux conservés). Les sous-classes absentes de l'autre "
                                "édition sont à choisir de nouveau.", "muted", wrap=True))
        bl.addWidget(self.problems)
        lay.addWidget(box)

        lay.addWidget(make_label("Règles optionnelles", "title"))
        self.checks: dict[str, QCheckBox] = {}
        for cat in dict.fromkeys(r.categorie for r in HR.RULES):
            gb = QGroupBox(cat)
            gl = QVBoxLayout(gb)
            for rule in (r for r in HR.RULES if r.categorie == cat):
                cb = QCheckBox(rule.nom)
                cb.setChecked(self._rules.get(rule.cle, False))
                cb.setToolTip(rule.description)
                self.checks[rule.cle] = cb
                gl.addWidget(cb)
                gl.addWidget(make_label("{} — {}".format(rule.description, rule.origine), "muted", wrap=True))
            lay.addWidget(gb)

        row = QHBoxLayout()
        reset = QPushButton("Valeurs par défaut du mode")
        reset.clicked.connect(self._reset)
        row.addWidget(reset)
        row.addStretch(1)
        lay.addLayout(row)
        self.as_default = QCheckBox("Utiliser ces réglages pour les nouveaux personnages")
        lay.addWidget(self.as_default)

        buttons = QHBoxLayout()
        buttons.addStretch(1)
        cancel = QPushButton("Annuler")
        cancel.clicked.connect(self.reject)
        ok = QPushButton("Appliquer")
        ok.setDefault(True)
        ok.clicked.connect(self.accept)
        buttons.addWidget(cancel)
        buttons.addWidget(ok)
        root.addLayout(buttons)
        self._update_help()

    # ------------------------------------------------------------------ interactions
    def _current_mode(self) -> str:
        return E.normalize_mode(self.mode_combo.currentData())

    def _on_mode(self, _index: int = 0) -> None:
        self._update_help()

    def _update_help(self) -> None:
        mode = self._current_mode()
        self.mode_help.setText(E.MODE_HELP[mode])
        problems = E.validate_classes(self.win.engine.ch.classes, mode)
        self.problems.setText("\n".join("⚠ " + p for p in problems))

    def _reset(self) -> None:
        for key, value in HR.defaults_for(self._current_mode()).items():
            self.checks[key].setChecked(value)

    def selected_rules(self) -> dict[str, bool]:
        return {key: cb.isChecked() for key, cb in self.checks.items()}

    def accept(self) -> None:
        eng = self.win.engine
        eng.set_edition_mode(self._current_mode())
        eng.ch.regles_optionnelles = self.selected_rules()
        if self.as_default.isChecked():
            self.win.settings["edition_defaut"] = eng.edition_mode
            self.win.settings["regles_defaut"] = dict(eng.ch.regles_optionnelles)
            save_settings(self.win.settings)
        if hasattr(self.win, "changed"):
            self.win.changed()
        self.done(1)                                   # = QDialog.accept() (Accepted)


def apply_table_defaults(ch, settings: dict) -> None:
    """Nouveau personnage : édition et règles de la table par défaut (préférences)."""
    ch.edition_mode = E.normalize_mode(settings.get("edition_defaut"))
    ch.regles_optionnelles = HR.clean(settings.get("regles_defaut"))


class EditionChoiceDialog(QDialog):
    """v54 — Nouveau personnage : les deux éditions côte à côte (espèces, classes et sous-classes, historiques, dons,
    sorts, points clés), un bouton « Créer » par édition. `choice` : MODE_2014 / MODE_2024, ou None (annulé)."""

    def __init__(self, parent, db, default: str = E.MODE_2014):
        super().__init__(parent)
        from core.edition_overview import edition_overview
        self.choice = None
        self.setWindowTitle("Nouveau personnage — quelle édition ?")
        self.setMinimumWidth(940)
        root = QVBoxLayout(self)
        root.addWidget(make_label("Créer un personnage de niveau 1", "title"))
        root.addWidget(make_label("Choisissez l'édition des règles. Elle s'applique à toute la fiche : seules les "
                                  "espèces, classes, historiques, dons et sorts de cette édition sont proposés.",
                                  "muted", wrap=True))
        row = QHBoxLayout()
        self.buttons = {}
        for mode in (E.MODE_2014, E.MODE_2024):
            row.addWidget(self._card(mode, edition_overview(db, mode), mode == default), 1)
        root.addLayout(row, 1)
        foot = QHBoxLayout()
        foot.addWidget(make_label("Vous pourrez changer plus tard dans Options › Règles de la table (mode libre : "
                                  "les deux éditions mélangées).", "muted", wrap=True), 1)
        cancel = QPushButton("Annuler")
        cancel.setProperty("role", "ghost")
        cancel.clicked.connect(self.reject)
        foot.addWidget(cancel)
        root.addLayout(foot)
        self.buttons[default].setDefault(True)
        self._fit_height()

    def _fit_height(self) -> None:
        """Textes repliés : la hauteur dépend de la largeur réelle (police, mise à l'échelle Windows). On la recalcule
        à l'affichage, avec une marge, pour que rien ne soit coupé ; jamais plus haut que l'écran."""
        try:
            lay = self.layout()
            lay.activate()
            width = max(self.width(), 940, self.fontMetrics().averageCharWidth() * 110)   # grande police : plus large
            need = lay.totalHeightForWidth(width) if lay.hasHeightForWidth() else lay.totalSizeHint().height()
            need = max(need, lay.totalMinimumSize().height()) + 24
            screen = self.screen()
            if screen is not None:
                need = min(need, screen.availableGeometry().height() - 60)
            self.setMinimumHeight(need)
            self.resize(width, need)
        except Exception:
            pass

    def showEvent(self, event) -> None:
        super().showEvent(event)
        self._fit_height()

    def _card(self, mode: str, info: dict, recommended: bool) -> QWidget:
        box = QGroupBox("Édition {}{}".format(mode, " — choix habituel de la table" if recommended else ""))
        lay = QVBoxLayout(box)
        stats = [(info["especes"], "espèces"), (len(info["classes"]), "classes"), (info["historiques"], "historiques"),
                 (info["dons"], "dons"), (info["sorts"], "sorts")]
        # espaces insécables : une coupure de ligne ne tombe qu'après un « · », jamais au milieu d'un chiffre
        lay.addWidget(make_label(" · ".join("<b>{}</b>\u00a0{}".format(n, w) for n, w in stats)
                                 .replace(" · ", "\u00a0· "), wrap=True))
        lay.addWidget(make_label("<ul style='margin-left:-20px'>{}</ul>".format(
            "".join("<li>{}</li>".format(p) for p in info["points"])), wrap=True))
        lay.addWidget(make_label("Classes (nombre de sous-classes)", "head"))
        names = ["{} ({})".format(c, n) for c, n in info["classes"]]
        per = (len(names) + 2) // 3                       # trois colonnes : la carte reste compacte
        cols = QHBoxLayout()
        for k in range(3):
            cols.addWidget(make_label("<br/>".join(names[k * per:(k + 1) * per])), 1, Qt.AlignmentFlag.AlignTop)
        lay.addLayout(cols)
        lay.addSpacing(6)
        lay.addStretch(1)
        btn = QPushButton("Créer un personnage {} ▶".format(mode))
        btn.clicked.connect(lambda _=False, m=mode: self._pick(m))
        lay.addWidget(btn)
        self.buttons[mode] = btn
        return box

    def _pick(self, mode: str) -> None:
        self.choice = mode
        self.accept()


def ask_edition(win, parent=...):
    """Nouveau personnage : édition 2014 ou 2024 (None = annulé). Valeur proposée : préférence de la table.
    v54 : fenêtre comparative ; `parent=None` l'ouvre seule (premier lancement, avant la fenêtre principale)."""
    default = E.normalize_mode((getattr(win, "settings", {}) or {}).get("edition_defaut"))
    if default not in (E.MODE_2014, E.MODE_2024):
        default = E.MODE_2014
    dialog = EditionChoiceDialog(win if parent is ... else parent, win.db, default)
    dialog.exec()
    return dialog.choice
