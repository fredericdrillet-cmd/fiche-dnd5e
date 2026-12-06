"""Panneau « Compétences » (intégré à l'onglet Caractéristiques & Compétences) : maîtrise, expertise, valeur finale dynamique, jets de sauvegarde, valeurs passives."""
from __future__ import annotations

from PyQt6.QtCore import Qt
from PyQt6.QtGui import QBrush, QColor
from PyQt6.QtWidgets import QAbstractItemView, QGroupBox, QHBoxLayout, QTableWidget, QVBoxLayout

from core import rules as R
from core.rules import ABILITIES
from . import theme
from .dice_dialog import d20_icon, hover_d20_column, roll_dice
from .common import BaseTab, adv_badge, blocked, calc_tip, cell, check_item, make_label, rich_tip, style_table


def fit_table_height(table) -> None:
    """Hauteur exacte pour afficher toutes les lignes (la page entière défile, pas la table)."""
    try:
        h = table.horizontalHeader().height() + table.verticalHeader().length() + 2 * table.frameWidth() + 4
        table.setFixedHeight(int(h))
    except TypeError:                   # environnement de test sans Qt
        pass


class SkillsTab(BaseTab):
    def __init__(self, win, compact: bool = False):
        super().__init__(win)
        self.compact = compact          # intégré à la vue « Caractéristiques & Compétences » : tables sans défilement
        root = QHBoxLayout(self)
        if compact:
            root.setContentsMargins(0, 0, 0, 0)

        left = self.skills_box = QGroupBox("Compétences")
        ll = QVBoxLayout(left)
        self.status = make_label("", "muted", wrap=True)
        ll.addWidget(self.status)
        from .class_options import OptionSetsPanel           # v54 : maîtrise de remplacement (doublons)
        self.dup_panel = OptionSetsPanel(lambda: self.engine, lambda: self.changed(), keys=lambda: {
            s["key"] for s in self.engine.option_sets() if s["key"].startswith("doublon:")})
        ll.addWidget(self.dup_panel)
        self.table = QTableWidget(0, 8)
        self.table.setHorizontalHeaderLabels(["Maîtrise", "Expertise", "Compétence", "Carac.", "Bonus", "Source",
                                              "Av. / Désav.", "Jet"])
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.NoSelection)
        style_table(self.table, stretch_col=2, row_h=26 if compact else 32)     # v51 : lignes compactes
        self.table.setCursor(Qt.CursorShape.PointingHandCursor)
        self.table.cellClicked.connect(self._on_skill_click)      # clic n'importe où sur la ligne
        ll.addWidget(self.table)
        # v53 : outils et véhicules maîtrisés — bonus, expertise (outils de voleur du Roublard), jet
        self.tools_box = QGroupBox("Outils et véhicules")
        tl = QVBoxLayout(self.tools_box)
        # v54 : maîtrises d'outils au choix (classe, historique, espèce) — nombre limité, indiqué
        self.tool_panel = OptionSetsPanel(lambda: self.engine, lambda: self.changed(), keys=lambda: {
            s["key"] for s in self.engine.option_sets() if s["key"].startswith("outil:")})
        tl.addWidget(self.tool_panel)
        self.tools_table = QTableWidget(0, 6)
        self.tools_table.setHorizontalHeaderLabels(["Outil / véhicule", "Carac.", "Bonus", "Expertise", "Source",
                                                    "Jet"])
        self.tools_table.setSelectionMode(QAbstractItemView.SelectionMode.NoSelection)
        style_table(self.tools_table, stretch_col=0, row_h=26 if compact else 30)
        self.tools_table.cellClicked.connect(self._on_tool_click)
        self.tools_table.setCursor(Qt.CursorShape.PointingHandCursor)   # v54 : comme les compétences
        tl.addWidget(self.tools_table)
        from PyQt6.QtWidgets import QComboBox, QPushButton, QWidget
        self.tool_free_note = make_label("", "muted", wrap=True)
        tl.addWidget(self.tool_free_note)
        self.tool_add_w = QWidget()
        add_row = QHBoxLayout(self.tool_add_w)
        add_row.setContentsMargins(0, 0, 0, 0)
        self.tool_add_combo = QComboBox()
        self.tool_add_btn = QPushButton("Maîtriser")
        self.tool_add_btn.clicked.connect(self._on_tool_add)
        self.tool_del_btn = QPushButton("Retirer")
        self.tool_del_btn.clicked.connect(self._on_tool_del)
        add_row.addWidget(self.tool_add_combo, 1)
        add_row.addWidget(self.tool_add_btn)
        add_row.addWidget(self.tool_del_btn)
        tl.addWidget(self.tool_add_w)
        root.addWidget(left, 3)

        right = QVBoxLayout()
        sbox = QGroupBox("Jets de sauvegarde")
        sl = QVBoxLayout(sbox)
        self.saves = QTableWidget(6, 5)
        self.saves.setHorizontalHeaderLabels(["Maîtrise", "Caractéristique", "Bonus", "Av. / Désav.", "Jet"])
        self.saves.setSelectionMode(QAbstractItemView.SelectionMode.NoSelection)
        style_table(self.saves, stretch_col=1, row_h=26 if compact else 32)
        self.saves.setCursor(Qt.CursorShape.PointingHandCursor)
        self.saves.cellClicked.connect(self._on_save_click)
        sl.addWidget(self.saves)
        for table, col in ((self.table, self.ROLL_COL), (self.tools_table, 5), (self.saves, self.SAVE_ROLL_COL)):
            table.setProperty("hand_everywhere", True)
            hover_d20_column(table, col)                 # v54 : d20 éclairé sous la souris
        if compact:
            fit_table_height(self.saves)
        right.addWidget(sbox)
        right.addWidget(self.tools_box)                # v54 : sous les jets de sauvegarde (plus de défilement)
        if getattr(win, "no_dice", False) is True:       # v53 : assistant — colonnes utiles seulement, sans coupure
            for c in (5, 6, 7):
                self.table.setColumnHidden(c, True)
            for c in (3, 4):
                self.saves.setColumnHidden(c, True)
        pbox = QGroupBox("Valeurs passives")
        pl = QVBoxLayout(pbox)
        self.passive = make_label("", "stat")
        self.legend = make_label(
            "Cliquez n'importe où sur une ligne pour cocher / décocher la maîtrise ; cliquez dans la colonne "
            "« Expertise » pour l'expertise.\nMaîtrise : + bonus de maîtrise (niveau global).\nExpertise (réservée aux compétences maîtrisées) : "
            "bonus de maîtrise doublé.\nLes compétences de l'historique sont cochées automatiquement ; les lignes "
            "surlignées sont celles proposées par votre classe de départ.", "muted", wrap=True)
        pl.addWidget(self.passive)
        if compact:                                       # v51 : légende réduite à l'essentiel (gain de hauteur)
            self.legend.setText("Clic sur une ligne : maîtrise · colonne « Expertise » : expertise · « Jet » : d20.")
            pl.setContentsMargins(12, 4, 12, 4)
            right.addWidget(self.legend)                  # v54 : sous les outils (place libre à droite)
        else:
            pl.addWidget(self.legend)
        ll.addWidget(pbox)                                # v54 : sous les compétences (colonne de droite moins haute)
        ll.addStretch(1)                                  # la hauteur libre va en bas, pas au texte des maîtrises
        right.addStretch(1)
        root.addLayout(right, 2)
        if getattr(win, "no_dice", False) is True:        # v52 : assistant de création — pas de jet de dés
            self.table.setColumnHidden(self.ROLL_COL, True)
            for c in (1, 5):                             # v54 : pas de d20 pour les outils ; nom lisible
                self.tools_table.setColumnHidden(c, True)
            self.saves.setColumnHidden(self.SAVE_ROLL_COL, True)
            self.legend.setText("Clic sur une ligne : maîtrise · colonne « Expertise » : expertise.")

    # ------------------------------------------------------------------ v53 : outils
    def _on_tool_click(self, row: int, col: int) -> None:
        rows = getattr(self, "_tool_rows", [])
        if not 0 <= row < len(rows):
            return
        r = rows[row]
        if col == 5:
            roll_dice(self.win, self.engine.tool_check_spec(r["nom"]))
            return
        if col == 3:
            if not r["expertise_possible"]:
                self.win.statusBar().showMessage("Expertise d'outil : seulement les outils de voleur du Roublard "
                                                 "(2014) ; l'Artificier 6 double la maîtrise de tous ses outils.", 8000)
                return
            msg = self.engine.set_tool_expertise(r["nom"], not r["expertise"])
            if msg:
                self.win.statusBar().showMessage(msg, 6000)
            self.changed()

    def _free_tools(self) -> bool:
        """v54 : ajout libre d'outils réservé au Mode libre (hors assistant de création)."""
        if getattr(self.win, "no_dice", False) is True:
            return False
        return not self.guided

    def _on_tool_add(self) -> None:
        if not self._free_tools():
            return
        name = self.tool_add_combo.currentText()
        if name and name not in self.ch.outils:
            self.ch.outils.append(name)
            self.changed()

    def _on_tool_del(self) -> None:
        rows = [r for r in getattr(self, "_tool_rows", []) if r["retirable"]]
        name = self.tool_add_combo.currentText()
        target = next((r["nom"] for r in rows if r["nom"] == name), rows[-1]["nom"] if rows else "")
        if target:
            self.ch.outils = [x for x in self.ch.outils if x != target]
            self.ch.outils_expertise = [x for x in (self.ch.outils_expertise or []) if x != target]
            self.changed()

    def _refresh_tools(self) -> None:
        from core.tools import GAMES, INSTRUMENTS
        eng = self.engine
        rows = self._tool_rows = eng.tool_rows()
        t = self.tools_table
        t.setRowCount(len(rows))
        for i, r in enumerate(rows):
            t.setItem(i, 0, cell(r["nom"]))
            t.setItem(i, 1, cell(r["carac"], "center"))
            t.setItem(i, 2, cell(r["texte"], "center", bold=True))
            t.setItem(i, 3, cell("✔" if r["expertise"] else ("○" if r["expertise_possible"] else "—"), "center"))
            t.setItem(i, 4, cell(r["source"], "center"))
            t.setItem(i, 5, self._roll_cell("Test de {} ({})".format(r["nom"], r["carac"])))
        self.tool_panel.refresh()
        free = self._free_tools()
        self.tool_add_w.setVisible(free)
        missing = eng.tool_choices_missing()
        note = "Maîtrises d'outils au choix : {} restante{}. ".format(missing, "s" * (missing > 1)) if missing else ""
        if not free and getattr(self.win, "no_dice", False) is not True:
            note += "Les autres maîtrises viennent de la classe, de l'historique, de l'espèce et des dons ; " \
                    "ajout libre en Mode libre (Options)."
        self.tool_free_note.setText(note.strip())
        self.tool_free_note.setVisible(bool(note))
        names = [x["nom"] for x in self.db.tools] + list(INSTRUMENTS) + list(GAMES)
        owned = {r["nom"] for r in rows}
        with blocked(self.tool_add_combo):
            cur = self.tool_add_combo.currentText()
            self.tool_add_combo.clear()
            self.tool_add_combo.addItems([n for n in names if n not in owned] + [r["nom"] for r in rows
                                                                                 if r["retirable"]])
            if cur:
                idx = self.tool_add_combo.findText(cur)
                if idx >= 0:
                    self.tool_add_combo.setCurrentIndex(idx)
        if self.compact:
            fit_table_height(t)

    # ------------------------------------------------------------------ handlers
    def _on_skill_click(self, row: int, col: int):
        """
        Zone de clic élargie : la colonne « Expertise » bascule l'expertise ; un clic partout ailleurs sur la ligne
        (case, nom, caractéristique, bonus, source) bascule la maîtrise.
        """
        names = self.db.skill_names
        if not 0 <= row < len(names):
            return
        if col == self.ROLL_COL:                         # colonne « Jet » : lancer de d20 animé
            roll_dice(self.win, self.engine.skill_spec(names[row]))
            return
        st = self.ch.competences.setdefault(names[row], {"maitrise": False, "expertise": False})
        if self.guided:                                  # v52 : seulement compléter un choix manquant
            eng = self.engine
            if col == 1:
                ok = st.get("maitrise") and not st.get("expertise") and eng.expertise_missing() > 0
            else:
                ok = not st.get("maitrise") and eng.skills_missing() > 0
            if not ok:
                self.guided_refuse("la maîtrise ou l'expertise")
                return
        if col == 1:
            if not st.get("maitrise"):
                return                                   # l'expertise exige la maîtrise
            st["expertise"] = not st.get("expertise")
        else:
            name = names[row]
            if not st.get("maitrise") and name in self.engine.other_skill_grants():   # v54 : déjà maîtrisée
                try:
                    self.win.statusBar().showMessage("{} est déjà maîtrisée (don, espèce ou aptitude) : cochez une "
                                                     "autre compétence.".format(name), 8000)
                except (AttributeError, TypeError):
                    pass
                return
            if st.get("maitrise") and name in self.ch.competences_historique:   # v52 : confirmation
                from .dialogs import ask_yes_no
                parent = getattr(self.win, "dialog", self.win)     # assistant : fenêtre de l'assistant
                if not ask_yes_no(parent, "Compétence d'historique",
                                  "{} vous est accordée par votre historique ({}).\n\nLa retirer quand même ? "
                                  "Faites-le seulement si votre MJ l'a remplacée par une autre compétence.".format(
                                      name, self.ch.historique or "historique"),
                                  yes="La retirer", no="La garder"):
                    return
            st["maitrise"] = not st.get("maitrise")
            if not st["maitrise"]:
                st["expertise"] = False
        self.changed()

    def _on_save_click(self, row: int, col: int):
        if not 0 <= row < len(ABILITIES):
            return
        if col == self.SAVE_ROLL_COL:
            roll_dice(self.win, self.engine.save_spec(ABILITIES[row]))
            return
        if self.guided or getattr(self.win, "no_dice", False) is True:   # v52 : fixées par la classe (création,
            self.win.statusBar().showMessage(                             # Mode guidé)
                "Les jets de sauvegarde maîtrisés sont ceux de votre classe de départ : ils ne se choisissent pas.",
                8000)
            return
        ab = ABILITIES[row]
        if ab in self.engine.resilient_saves():         # maîtrise imposée par un don : non modifiable
            return
        self.ch.sauvegardes[ab] = not self.ch.sauvegardes.get(ab, False)
        self.changed()

    # ------------------------------------------------------------------ rafraîchissement
    ROLL_COL, SAVE_ROLL_COL = 7, 4

    def _roll_cell(self, tip: str):
        it = cell("", "center", "<qt><b>🎲 {}</b><br/>Ouvre le lancer de d20 animé.</qt>".format(tip))
        if getattr(self, "_icon_key", None) != theme.current().key:
            self._icon, self._icon_key = d20_icon(22), theme.current().key
        it.setIcon(self._icon)
        return it

    @staticmethod
    def _calc_tip(title: str, row: dict) -> str:
        """Détail du calcul (source → valeur) + avantages / désavantages et leur origine."""
        notes = []
        if row.get("avantage"):
            notes.append("▲ Avantage : " + ", ".join(row["avantage"]))
        if row.get("desavantage"):
            notes.append("▼ Désavantage : " + ", ".join(row["desavantage"]))
        if row.get("echec"):
            notes.append("✖ Échec automatique : " + ", ".join(row["echec"]))
        if row.get("avantage") and row.get("desavantage"):
            notes.append("Avantage et désavantage s'annulent (PHB).")
        total = R.fmt_bonus(row["bonus"]) + "".join(" " + d for d in row.get("des", []))
        return calc_tip(title, row.get("detail", []), total, notes)

    def refresh(self):
        self._refresh_tools()                             # v53 : outils et véhicules
        self.dup_panel.refresh()
        n = self.engine.missing_in("caracteristiques", "Compétences")
        exp = self.engine.expertise_missing()             # v53 : maîtrises et expertises comptées à part
        parts = []
        if n - exp > 0:
            pg = self.engine.skill_pick_progress()      # v53 : dont les choix libres de l'espèce
            left_race = pg["espece_total"] - pg["espece"]
            parts.append("○ {} maîtrise{} à choisir{}".format(n - exp, "s" * (n - exp > 1),
                                                             " (dont {} de l'espèce)".format(left_race)
                                                             if left_race else ""))
        if exp:
            parts.append("○ {} expertise{} à choisir".format(exp, "s" * (exp > 1)))
        self.skills_box.setTitle("Compétences" + ("  — " + " · ".join(parts) if parts else ""))
        for w in (self.table, self.saves):               # v52 : Mode guidé
            w.setToolTip(self.GUIDED_TIP if self.guided else "")
        if getattr(self.win, "no_dice", False) is True:   # assistant de création : sauvegardes de la classe
            self.saves.setToolTip("Jets de sauvegarde maîtrisés : ceux de votre classe de départ (non modifiables).")
        eng, t = self.engine, theme.current()
        rows = eng.skill_rows()
        self.table.setUpdatesEnabled(False)
        st = eng.class_skill_status()
        options = set(st["options"])
        self.table.setRowCount(len(rows))
        for r, row in enumerate(rows):
            name = row["nom"]
            self.table.setItem(r, 0, check_item(row["maitrise"], True, "Maîtrise — cliquez sur la ligne"))
            self.table.setItem(r, 1, check_item(row["expertise"], row["maitrise"],
                                                "Expertise (bonus de maîtrise doublé)" if row["maitrise"]
                                                else "L'expertise exige la maîtrise"))
            src = []
            if row["historique"]:
                src.append("Historique")
            if name in options:
                src.append("Classe")
            if row["expertise"]:
                src.append("Expertise")
            tip = self._calc_tip(name, row)
            badge, role = adv_badge(row["etat"])
            bonus_txt = R.fmt_bonus(row["bonus"]) + ("".join(" " + d for d in row["des"]) if row["des"] else "")
            items = [cell(name, "left", tip),
                     cell(R.ABBR.get(row["carac"], row["carac"]), "center", tip),
                     cell(bonus_txt, "center", tip, color=t.accent_text, bold=True),
                     cell(", ".join(src), "left", tip),
                     cell(badge, "center", tip, color=getattr(t, role) if role else None, bold=True)]
            items.append(self._roll_cell("Lancer le d20 : " + name))
            for col, it in enumerate(items, start=2):
                if name in options:
                    it.setBackground(QBrush(QColor(t.highlight)))
                self.table.setItem(r, col, it)

        for r, s in enumerate(eng.save_rows()):
            tip = self._calc_tip("Jet de sauvegarde de " + s["carac"], s)
            badge, role = adv_badge(s["etat"])
            self.saves.setItem(r, 0, check_item(s["maitrise"], not s["auto"],
                                                "Maîtrise accordée par un don" if s["auto"] else "Maîtrise du jet de sauvegarde"))
            self.saves.setItem(r, 1, cell(s["carac"], "left", tip))
            self.saves.setItem(r, 2, cell(R.fmt_bonus(s["bonus"]) + "".join(" " + d for d in s["des"]), "center", tip,
                                          color=t.accent_text, bold=True))
            self.saves.setItem(r, 3, cell(badge, "center", tip, color=getattr(t, role) if role else None, bold=True))
            self.saves.setItem(r, 4, self._roll_cell("Lancer le jet de sauvegarde de " + s["carac"]))

        self.table.setUpdatesEnabled(True)
        if self.compact:
            fit_table_height(self.table)
            fit_table_height(self.saves)
        # v53 : maîtrises de classe et choix libres de l'espèce (Polyvalence du demi-elfe…) comptés à part
        pg = eng.skill_pick_progress()
        n_cls, n_race, race_n, extra = pg["classe"], pg["espece"], pg["espece_total"], pg["trop"]
        warn = "  ⚠ {} compétence{} de trop".format(extra, "s" * (extra > 1)) if extra > 0 else ""
        off = eng.off_list_skills()                      # v52 : hors liste de classe (avertissement, sans blocage)
        if off:
            warn += "  ⚠ hors des compétences de {} : {}".format(eng.first_class(), ", ".join(off))
        allowed = eng.expertise_allowed()
        have = allowed - eng.expertise_missing()
        race_txt = "\nChoix libres de l'espèce ({}) : {}/{} — n'importe quelle compétence.".format(
            eng.ch.race, n_race, race_n) if race_n else ""
        if pg.get("multi_total"):                       # v53 : compétence des classes ajoutées en multiclassage
            race_txt += "\nMulticlassage ({}) : {}/{}.".format(", ".join(
                "{} : {}".format(c, "toutes" if len(o) >= len(self.db.skill_names) else ", ".join(o))
                for c, _n, o in eng.multiclass_skill_picks()), pg["multi"], pg["multi_total"])
        self.status.setText("Maîtrises de classe ({}) : {}/{} choisies parmi {}.{}{}{}".format(
            eng.first_class(), n_cls, st["nombre"], ", ".join(st["options"]) or "—", race_txt, warn,
            "\nExpertises : {}/{} — colonne « Expertise », parmi les compétences que vous maîtrisez.".format(
                have, allowed) if allowed else ""))
        self.passive.setText("Perception {}   ·   Investigation {}   ·   Perspicacité {}".format(   # v54 : une ligne
            eng.passive_perception(), eng.passive_skill("Investigation"), eng.passive_skill("Perspicacité")))
