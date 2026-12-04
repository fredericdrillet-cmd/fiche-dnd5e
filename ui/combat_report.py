"""
Bilan de fin de combat (v54) : résumé chiffré (PV, dégâts et soins reçus, jets d'attaque, ressources dépensées) et
déroulé chronologique du combat pour le PJ (journal + historique des lancers depuis le début du combat).
Bouton « Copier » : texte brut à coller dans la discussion de la table.
"""
from __future__ import annotations

from PyQt6.QtWidgets import QApplication, QDialog, QHBoxLayout, QPlainTextEdit, QPushButton, QVBoxLayout

from .dialogs import BlurBackdrop
from .common import make_label


def report_text(report: dict, end_lines: list[str]) -> str:
    rounds = int(report.get("rounds", 0))
    out = ["🏁 Combat terminé" + (" — {} round{}".format(rounds, "s" * (rounds > 1)) if rounds else ""), "",
           "Résumé"]
    out += ["• " + x for x in report.get("resume", [])]
    out += ["• " + x for x in end_lines if x and x != "Combat terminé."]
    if report.get("deroule"):
        out += ["", "Déroulé"]
        out += ["  " + x for x in report["deroule"]]
    return "\n".join(out)


class CombatReportDialog(QDialog):
    def __init__(self, parent, report: dict, end_lines: list[str]):
        super().__init__(parent)
        self.setWindowTitle("🏁 Fin du combat")
        self.text = report_text(report, end_lines)
        lay = QVBoxLayout(self)
        rounds = int(report.get("rounds", 0))
        lay.addWidget(make_label("🏁 Combat terminé" + (" — {} round{}".format(rounds, "s" * (rounds > 1))
                                                        if rounds else ""), "title"))
        self.view = QPlainTextEdit()
        self.view.setReadOnly(True)
        self.view.setPlainText(self.text)
        self.view.setMinimumSize(560, 420)
        lay.addWidget(self.view, 1)
        row = QHBoxLayout()
        row.addStretch(1)
        self.copy_btn = QPushButton("📋 Copier")
        self.copy_btn.setProperty("role", "ghost")
        self.copy_btn.setToolTip("Copie le bilan en texte brut (à coller dans la discussion de la table).")
        self.copy_btn.clicked.connect(self.copy)
        self.close_btn = QPushButton("Fermer")
        self.close_btn.clicked.connect(self.accept)
        row.addWidget(self.copy_btn)
        row.addWidget(self.close_btn)
        lay.addLayout(row)

    def copy(self) -> None:
        clip = QApplication.clipboard()
        if clip is not None:
            clip.setText(self.text)
        self.copy_btn.setText("✔ Copié")


def show_combat_report(win, report: dict, end_lines: list[str]) -> None:
    backdrop = BlurBackdrop(win)
    try:
        CombatReportDialog(win, report, end_lines).exec()
    finally:
        backdrop.dispose()
