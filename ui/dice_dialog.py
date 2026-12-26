"""
Lancer de d20 animé (inspiré de Baldur's Gate 3).

    - d20_icon() / d20_button() : petite icône de d20 (couleur du thème) placée à côté des caractéristiques,
      compétences, jets de sauvegarde, attaques d'arme et sorts d'attaque ;
    - DiceRollDialog : fenêtre centrée sur fond flouté semi-transparent ; grand d20 dessiné aux couleurs du thème ;
      le chiffre défile pendant 2 secondes (cadence décroissante, rotation qui ralentit), puis se fige ;
      20 naturel = vert vif, 1 naturel = rouge vif (résultat brut uniquement) ;
      les bonus / malus sont listés dès l'ouverture avec leur provenance, puis appliqués un par un au total
      seulement une fois le d20 figé ; bouton « Continuer » pour refermer.

Animation non bloquante : un QTimer (≈ 60 images/s) pilote les phases ; aucun thread ni boucle bloquante.
"""
from __future__ import annotations

import html
import math
import random
import time

from PyQt6.QtCore import QPointF, QRectF, QSize, Qt, QTimer
from PyQt6.QtGui import QColor, QFont, QIcon, QLinearGradient, QPainter, QPainterPath, QPen, QPixmap
from PyQt6.QtWidgets import (QDialog, QFrame, QGraphicsDropShadowEffect, QHBoxLayout, QLabel, QPushButton,
                             QToolButton, QVBoxLayout, QWidget)

from core import dice as D
from core import bardic as BI
from . import theme
from .common import make_label
from .dialogs import BlurBackdrop

ROLL_MS = 2000            # durée du défilement du d20
STEP_MS = 380             # délai entre l'application de deux bonus
CRIT_GREEN, CRIT_RED = "#2EE66B", "#FF3B3B"


# ------------------------------------------------------------------------------------------------ dessin du d20
def _hexagon(rect: QRectF, angle: float = 0.0) -> list[QPointF]:
    cx, cy, r = rect.center().x(), rect.center().y(), min(rect.width(), rect.height()) / 2
    return [QPointF(cx + r * math.cos(math.radians(a + angle)), cy + r * math.sin(math.radians(a + angle)))
            for a in (-90, -30, 30, 90, 150, 210)]


def paint_d20(p: QPainter, rect: QRectF, color: str, number: str = "", num_color: str = "#FFFFFF",
              angle: float = 0.0, glow: str = "") -> None:
    """d20 vu de face (hexagone + facettes) en dégradé de la couleur du thème, chiffre au centre."""
    p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    base = QColor(color)
    pts = _hexagon(rect, angle)
    path = QPainterPath()
    path.moveTo(pts[0])
    for pt in pts[1:]:
        path.lineTo(pt)
    path.closeSubpath()
    if glow:                                              # halo critique
        for i, alpha in ((14, 40), (8, 70), (4, 110)):
            g = QColor(glow)
            g.setAlpha(alpha)
            p.setPen(QPen(g, i))
            p.drawPath(path)
    grad = QLinearGradient(rect.topLeft(), rect.bottomRight())
    grad.setColorAt(0.0, base.lighter(150))
    grad.setColorAt(0.55, base)
    grad.setColorAt(1.0, base.darker(190))
    p.fillPath(path, grad)
    # facettes : triangle central + arêtes vers les sommets
    cx, cy = rect.center().x(), rect.center().y()
    r = min(rect.width(), rect.height()) / 2
    inner = [QPointF(cx + 0.55 * r * math.cos(math.radians(a + angle)), cy + 0.55 * r * math.sin(math.radians(a + angle)))
             for a in (-90, 30, 150)]
    edge = base.lighter(185)
    edge.setAlpha(170)
    p.setPen(QPen(edge, max(1.0, r / 55)))
    tri = QPainterPath()
    tri.moveTo(inner[0])
    tri.lineTo(inner[1])
    tri.lineTo(inner[2])
    tri.closeSubpath()
    p.drawPath(tri)
    links = {0: (0, 1, 5), 1: (1, 2, 3), 2: (3, 4, 5)}
    for i, verts in links.items():
        for v in verts:
            p.drawLine(inner[i], pts[v])
    p.setPen(QPen(base.darker(230), max(1.2, r / 40)))
    p.drawPath(path)
    if number:
        f = QFont()
        f.setBold(True)
        f.setPixelSize(int(r * 0.62))
        p.setFont(f)
        p.setPen(QColor(0, 0, 0, 150))
        p.drawText(rect.translated(2, 3), int(Qt.AlignmentFlag.AlignCenter), number)
        p.setPen(QColor(num_color))
        p.drawText(rect, int(Qt.AlignmentFlag.AlignCenter), number)


# ------------------------------------------------------------------------------------------------ dés polyédriques
def _rot(cx: float, cy: float, x: float, y: float, angle: float) -> QPointF:
    a = math.radians(angle)
    dx, dy = x - cx, y - cy
    return QPointF(cx + dx * math.cos(a) - dy * math.sin(a), cy + dx * math.sin(a) + dy * math.cos(a))


def die_outline(sides: int, rect: QRectF, angle: float = 0.0) -> tuple[list[QPointF], list[tuple[QPointF, QPointF]]]:
    """Contour (polygone) et arêtes intérieures d'un dé vu de face : d4, d6, d8, d10, d12 (autres : cercle)."""
    cx, cy = rect.center().x(), rect.center().y()
    r = min(rect.width(), rect.height()) / 2

    def ring(n, radius, start=-90.0):
        return [QPointF(cx + radius * math.cos(math.radians(start + i * 360 / n)),
                        cy + radius * math.sin(math.radians(start + i * 360 / n))) for i in range(n)]
    lines: list[tuple[QPointF, QPointF]] = []
    c = QPointF(cx, cy + r * 0.12)
    if sides == 4:
        pts = ring(3, r * 1.02, -90)
        pts = [QPointF(p.x(), p.y() + r * 0.12) for p in pts]
        lines = [(c, p) for p in pts]
    elif sides == 6:
        k = r * 0.82
        pts = [QPointF(cx - k, cy - k), QPointF(cx + k, cy - k), QPointF(cx + k, cy + k), QPointF(cx - k, cy + k)]
        inner = [QPointF(cx - k * 0.72, cy - k * 0.72), QPointF(cx + k * 0.72, cy - k * 0.72),
                 QPointF(cx + k * 0.72, cy + k * 0.72), QPointF(cx - k * 0.72, cy + k * 0.72)]
        lines = [(inner[i], inner[(i + 1) % 4]) for i in range(4)] + [(pts[i], inner[i]) for i in range(4)]
    elif sides == 8:
        pts = [QPointF(cx, cy - r), QPointF(cx + r * 0.86, cy), QPointF(cx, cy + r), QPointF(cx - r * 0.86, cy)]
        tri = [QPointF(cx, cy - r), QPointF(cx + r * 0.55, cy + r * 0.32), QPointF(cx - r * 0.55, cy + r * 0.32)]
        lines = [(tri[0], tri[1]), (tri[1], tri[2]), (tri[2], tri[0]), (tri[1], pts[1]), (tri[2], pts[3]),
                 (tri[1], pts[2]), (tri[2], pts[2])]
    elif sides == 10:
        pts = [QPointF(cx, cy - r), QPointF(cx + r * 0.95, cy - r * 0.08), QPointF(cx + r * 0.62, cy + r * 0.55),
               QPointF(cx, cy + r), QPointF(cx - r * 0.62, cy + r * 0.55), QPointF(cx - r * 0.95, cy - r * 0.08)]
        mid = [QPointF(cx - r * 0.42, cy + r * 0.3), QPointF(cx + r * 0.42, cy + r * 0.3)]
        lines = [(pts[0], mid[0]), (pts[0], mid[1]), (mid[0], mid[1]), (mid[0], pts[4]), (mid[1], pts[2]),
                 (mid[0], pts[3]), (mid[1], pts[3])]
    elif sides == 12:
        pts = ring(10, r, -90)
        inner = ring(5, r * 0.55, -90)
        lines = [(inner[i], inner[(i + 1) % 5]) for i in range(5)] + [(inner[i], pts[2 * i]) for i in range(5)]
    else:
        pts = ring(24, r * 0.95, -90)
    rot = lambda p: _rot(cx, cy, p.x(), p.y(), angle)   # noqa: E731
    return [rot(p) for p in pts], [(rot(a), rot(b)) for a, b in lines]


def paint_die(p: QPainter, rect: QRectF, sides: int, color: str, number: str = "", num_color: str = "#FFFFFF",
              angle: float = 0.0, glow: str = "") -> None:
    """Dessine un dé polyédrique (d4 → d12 ; d20 délégué à paint_d20) aux couleurs du thème."""
    if sides == 20:
        paint_d20(p, rect, color, number, num_color, angle, glow)
        return
    p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    base = QColor(color)
    pts, lines = die_outline(sides, rect, angle)
    path = QPainterPath()
    path.moveTo(pts[0])
    for pt in pts[1:]:
        path.lineTo(pt)
    path.closeSubpath()
    r = min(rect.width(), rect.height()) / 2
    if glow:
        for w, alpha in ((12, 40), (7, 80), (3, 120)):
            g = QColor(glow)
            g.setAlpha(alpha)
            p.setPen(QPen(g, w))
            p.drawPath(path)
    grad = QLinearGradient(rect.topLeft(), rect.bottomRight())
    grad.setColorAt(0.0, base.lighter(150))
    grad.setColorAt(0.55, base)
    grad.setColorAt(1.0, base.darker(190))
    p.fillPath(path, grad)
    edge = base.lighter(185)
    edge.setAlpha(160)
    p.setPen(QPen(edge, max(1.0, r / 50)))
    for a, b in lines:
        p.drawLine(a, b)
    p.setPen(QPen(base.darker(230), max(1.2, r / 38)))
    p.drawPath(path)
    if number:
        f = QFont()
        f.setBold(True)
        f.setPixelSize(int(r * (0.5 if sides == 4 else 0.62)))
        p.setFont(f)
        box = rect.translated(0, r * 0.14) if sides == 4 else rect
        p.setPen(QColor(0, 0, 0, 150))
        p.drawText(box.translated(2, 3), int(Qt.AlignmentFlag.AlignCenter), number)
        p.setPen(QColor(num_color))
        p.drawText(box, int(Qt.AlignmentFlag.AlignCenter), number)


def die_icon(sides: int, size: int = 22) -> QIcon:
    pix = QPixmap(size, size)
    pix.fill(QColor(0, 0, 0, 0))
    p = QPainter(pix)
    try:
        paint_die(p, QRectF(1, 1, size - 2, size - 2), sides, theme.current().ornament)
    except TypeError:                                   # environnement de test sans Qt réel
        pass
    p.end()
    return QIcon(pix)


_D20_CACHE: dict = {}


def _d20_pixmap(size: int, color: str) -> QPixmap:
    pix = QPixmap(size, size)
    pix.fill(QColor(0, 0, 0, 0))
    p = QPainter(pix)
    try:
        paint_d20(p, QRectF(1, 1, size - 2, size - 2), color, "20" if size >= 30 else "")
    finally:
        p.end()
    return pix


def d20_icon(size: int = 22, hot: bool = False) -> QIcon:
    """Petit d20 (couleur d'ornement) ; `hot` : version survolée (couleur des boutons du thème, `Theme.dice_hot` :
    rouge en BG3). v54 : l'icône porte aussi sa version survolée (mode Active) — un bouton d20 change de couleur
    sous la souris."""
    t = theme.current()
    key = (size, t.key, hot)                             # v53 : dessiné une fois par taille et par thème
    if key in _D20_CACHE:
        return _D20_CACHE[key]
    try:
        normal = _d20_pixmap(size, t.dice_hot if hot else t.ornament)
        icon = QIcon(normal)
        if not hot:
            icon.addPixmap(_d20_pixmap(size, t.dice_hot), QIcon.Mode.Active)
    except TypeError:                                   # environnement de test sans Qt réel
        return QIcon(QPixmap(size, size))
    _D20_CACHE[key] = icon
    return icon


def hover_d20_column(table, column: int, enabled=lambda row: True) -> None:
    """v54 : colonne de d20 d'un tableau — curseur main et d20 survolé (`Theme.dice_hot`) sous la souris."""
    table.setMouseTracking(True)
    state = {"row": -1}

    def enter(row: int, col: int) -> None:
        old = state["row"]
        if old == row and col == column:
            return
        if old >= 0 and table.item(old, column) is not None and enabled(old):
            table.item(old, column).setIcon(d20_icon(22))
        state["row"] = -1
        if col == column and table.item(row, column) is not None and enabled(row):
            table.item(row, column).setIcon(d20_icon(22, hot=True))
            state["row"] = row
            table.viewport().setCursor(Qt.CursorShape.PointingHandCursor)
        elif not table.property("hand_everywhere"):
            table.viewport().setCursor(Qt.CursorShape.ArrowCursor)
    table.cellEntered.connect(enter)


def refresh_d20_icons(root) -> None:
    """v54 : après un changement de thème, redessine les boutons d20 (couleur au repos et au survol du thème)."""
    from PyQt6.QtWidgets import QPushButton
    try:
        buttons = root.findChildren(QToolButton) + root.findChildren(QPushButton)
        for b in buttons:
            size = b.property("d20_size")
            if size:
                b.setIcon(d20_icon(int(size)))
    except (TypeError, ValueError):                     # faux Qt des tests
        pass


def d20_button(tip: str = "Lancer le d20") -> QToolButton:
    b = QToolButton()
    b.setIcon(d20_icon(22))
    b.setProperty("d20_size", 22)                    # v54 : redessiné au changement de thème (refresh_d20_icons)
    b.setIconSize(QSize(20, 20))
    b.setAutoRaise(True)
    b.setFixedSize(QSize(30, 30))                    # taille fixe : même gabarit dans toutes les lignes
    b.setCursor(Qt.CursorShape.PointingHandCursor)
    b.setToolTip("<qt><b>🎲 {}</b><br/>Ouvre le lancer de d20 animé : bonus et malus détaillés, critiques "
                 "(20 naturel / 1 naturel) mis en évidence.</qt>".format(html.escape(tip)))
    return b


def retain_when_hidden(widget, on: bool) -> None:
    """Masqué -> garde (on=True) ou libère (False) sa place dans la grille : évite les décalages de ligne."""
    try:
        pol = widget.sizePolicy()
        pol.setRetainSizeWhenHidden(bool(on))
        widget.setSizePolicy(pol)
    except (AttributeError, TypeError):
        pass


class D20Widget(QWidget):
    """Grand d20 animé. `kept` : dé retenu (anneau doré + légère mise en avant) ; `dimmed` : dé écarté (grisé)."""

    def __init__(self, size: int = 200):
        super().__init__()
        self.setFixedSize(size, size)
        self.number, self.num_color, self.angle, self.glow = "?", "#FFFFFF", 0.0, ""
        self.kept, self.dimmed = False, False

    def set_state(self, number, num_color: str = "#FFFFFF", angle: float = 0.0, glow: str = "") -> None:
        self.number, self.num_color, self.angle, self.glow = str(number), num_color, angle, glow
        self.update()

    def set_choice(self, kept: bool, dimmed: bool) -> None:
        self.kept, self.dimmed = kept, dimmed
        self.update()

    def paintEvent(self, event):  # noqa: N802
        t = theme.current()
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        m = 18
        if self.kept:                                       # anneau « dé retenu »
            ring = QColor(t.accent_text)
            for width, alpha in ((10, 60), (5, 140), (2, 255)):
                ring.setAlpha(alpha)
                p.setPen(QPen(ring, width))
                p.setBrush(Qt.BrushStyle.NoBrush)
                p.drawEllipse(QRectF(4, 4, self.width() - 8, self.height() - 8))
        if self.dimmed:                                     # dé écarté : grisé et transparent
            p.setOpacity(0.35)
        color = "#7A7A7A" if self.dimmed else t.ornament
        paint_d20(p, QRectF(m, m, self.width() - 2 * m, self.height() - 2 * m), color,
                  self.number, "#D0D0D0" if self.dimmed else self.num_color, self.angle,
                  "" if self.dimmed else self.glow)
        if self.dimmed:                                     # barre diagonale « écarté »
            p.setOpacity(0.8)
            p.setPen(QPen(QColor(t.warn), 4))
            p.drawLine(QPointF(m + 10, self.height() - m - 10), QPointF(self.width() - m - 10, m + 10))
        p.end()


# ------------------------------------------------------------------------------------------------ fenêtre
class DiceRollDialog(QDialog):
    def __init__(self, parent, spec: D.RollSpec, rng=None):
        super().__init__(parent)
        self.spec = spec
        self.result = D.roll_d20(spec, rng)          # tirage fait d'emblée : l'animation ne fait que le révéler
        self._rng = random.Random()
        self.phase = "roll"                           # roll -> apply -> done
        self.applied = 0
        self.running_total = 0
        self._start = time.monotonic()
        self._next_change = 0.0
        self._last_step = 0.0
        t = theme.current()

        self.setWindowFlags(Qt.WindowType.Dialog | Qt.WindowType.FramelessWindowHint)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setModal(True)
        self.setStyleSheet("DiceRollDialog { background: transparent; background-image: none; }")
        outer = QVBoxLayout(self)
        outer.setContentsMargins(26, 26, 26, 30)
        card = QFrame()
        card.setObjectName("dialogCard")
        shadow = QGraphicsDropShadowEffect(card)
        shadow.setBlurRadius(40)
        shadow.setOffset(0, 8)
        shadow.setColor(QColor(0, 0, 0, 180))
        card.setGraphicsEffect(shadow)
        lay = QVBoxLayout(card)
        lay.setContentsMargins(30, 22, 30, 22)
        lay.setSpacing(8)
        outer.addWidget(card)

        lay.addWidget(make_label("🎲  " + spec.title, "title", align=Qt.AlignmentFlag.AlignCenter))
        for line in spec.mode_lines():
            lay.addWidget(make_label(line, "warn" if "Désavantage" in line or "Échec" in line else "head",
                                     wrap=True, align=Qt.AlignmentFlag.AlignCenter))
        # un d20 (jet normal) ou deux d20 côte à côte (avantage / désavantage), chacun avec sa propre animation
        row = QHBoxLayout()
        row.addStretch(1)
        count = len(self.result.d20s)
        self.dice: list[D20Widget] = []
        self.captions: list[QLabel] = []
        self._numbers = [0] * count
        self._next = [0.0] * count
        self._spin = [1.0 if i == 0 else -0.8 for i in range(count)]        # sens / vitesse de rotation propres
        for i in range(count):
            col = QVBoxLayout()
            die = D20Widget(210 if count == 1 else 180)
            cap = make_label("Dé {}".format(i + 1) if count > 1 else "", "muted", align=Qt.AlignmentFlag.AlignCenter)
            col.addWidget(die)
            col.addWidget(cap)
            row.addLayout(col)
            if i == 0 and count > 1:
                row.addSpacing(24)
            self.dice.append(die)
            self.captions.append(cap)
        row.addStretch(1)
        lay.addLayout(row)
        self.die = self.dice[0]
        self.other = make_label("", "head", wrap=True, align=Qt.AlignmentFlag.AlignCenter)
        lay.addWidget(self.other)
        self.crit = make_label("", "head", align=Qt.AlignmentFlag.AlignCenter)
        lay.addWidget(self.crit)

        # bonus / malus listés dès l'ouverture (atténués), appliqués un par un après l'arrêt du d20
        box = QFrame()
        bl = QVBoxLayout(box)
        bl.setContentsMargins(0, 4, 0, 4)
        bl.addWidget(make_label("Bonus et malus de ce jet", "head"))
        self.term_labels: list[QLabel] = []
        if not spec.terms:
            bl.addWidget(make_label("Aucun bonus ni malus.", "muted"))
        for term in spec.terms:
            lab = make_label("⏳  " + term.text(), "muted")
            self.term_labels.append(lab)
            bl.addWidget(lab)
        lay.addWidget(box)
        self.total = make_label("Total : …", "stat", align=Qt.AlignmentFlag.AlignCenter)
        lay.addWidget(self.total)
        if spec.note:
            lay.addWidget(make_label(spec.note, "muted", wrap=True, align=Qt.AlignmentFlag.AlignCenter))
        # v52 : le jet part dans le mode de l'état du personnage ; le MJ peut imposer un autre mode (relance)
        self.reroll_mode = None
        modes = QHBoxLayout()
        modes.addStretch(1)
        self.mode_btns = {}
        for mode, label in (("", "Normal"), ("avantage", "Avantage"), ("désavantage", "Désavantage")):
            b = QPushButton(("● " if spec.mode == mode else "") + label)
            b.setProperty("role", "ghost")
            b.setToolTip("Relancer ce jet {}.".format("sans avantage ni désavantage" if not mode else "avec " + mode))
            b.setEnabled(spec.mode != mode and spec.mode != "échec")
            b.clicked.connect(lambda _=False, m=mode: self._reroll(m))
            self.mode_btns[mode] = b
            modes.addWidget(b)
        # v52 : inspiration — 2024 : relancer le d20 et garder le nouveau ; 2014 : avantage à ce jet
        eng = None if getattr(spec, "entity", False) else getattr(parent, "engine", None)   # v54 : créature
        self.inspire_btn = None
        self._eng = eng
        if eng is not None and getattr(eng.ch, "inspiration", False) is True and spec.kind != "degats":
            heroic = eng.rule_active("inspiration_heroique")
            self.inspire_btn = QPushButton("🌟 " + ("Relancer (inspiration héroïque)" if heroic
                                                   else "Avantage (inspiration)"))
            self.inspire_btn.setToolTip("Dépense votre inspiration : " + (
                "relancez le d20 et gardez le nouveau résultat." if heroic else "relancez ce jet avec avantage."))
            self.inspire_btn.clicked.connect(lambda _=False, h=heroic: self._inspire(h))
            modes.addWidget(self.inspire_btn)
        self.cover_btns = []                              # v52 : abri sur un JS de Dextérité (sort de zone)
        self.cover = 0
        if spec.kind == "sauvegarde" and "Dextérité" in spec.title:
            for value, label in ((2, "Abri important +2"), (5, "Abri supérieur +5")):
                b = QPushButton("🧱 " + label)
                b.setProperty("role", "ghost")
                b.setToolTip("Abri entre vous et l'origine de l'effet : +{} au JS de Dextérité.".format(value))
                b.clicked.connect(lambda _=False, v=value, t=label: self._apply_cover(v, t))
                self.cover_btns.append(b)
                modes.addWidget(b)
        self.luck_btn = None                              # v52 : don Chanceux (points de chance)
        if eng is not None and hasattr(eng, "luck_left") and spec.kind in ("test", "competence", "sauvegarde",
                                                                            "attaque", "sort"):
            left = eng.luck_left()
            if isinstance(left, int) and left > 0:
                old = eng.sheet_edition != 2024
                self.luck_btn = QPushButton("🍀 Chanceux ({})".format(left))
                self.luck_btn.setToolTip("Dépense un point de chance : " + (
                    "lancez un d20 de plus et gardez le meilleur de tous." if old else "avantage à ce jet."))
                self.luck_btn.clicked.connect(lambda _=False: self._luck())
                modes.addWidget(self.luck_btn)
        self.frag_btn = None                              # v54 : Potion de possibilités (fragments)
        if eng is not None and hasattr(eng, "possibility_left") and spec.kind in ("test", "competence", "sauvegarde",
                                                                                   "attaque", "sort"):
            left = eng.possibility_left()
            if isinstance(left, int) and left > 0:
                self.frag_btn = QPushButton("{} ({})".format(
                    "🍀 Faveur" if eng.possibility_name().startswith("Faveur") else "🔮 Fragment", left))
                self.frag_btn.setToolTip("Dépense un fragment de possibilité : un d20 de plus, vous gardez le "
                                         "meilleur (après l'avantage ou le désavantage du jet d'origine).")
                self.frag_btn.clicked.connect(lambda _=False: self._fragment())
                modes.addWidget(self.frag_btn)
        self.favor_btn = None                             # v53 : Favori des dieux (Âme divine) — après le jet
        if eng is not None and hasattr(eng, "favored_left") and spec.kind in ("attaque", "sauvegarde") \
                and eng.favored_left():
            self.favor_btn = QPushButton("✨ +2d4 Favori des dieux")
            self.favor_btn.setToolTip("Jet raté : ajoutez 2d4 au total (une fois par repos court).")
            self.favor_btn.clicked.connect(lambda _=False: self._favor())
            modes.addWidget(self.favor_btn)
        self.class_btns = {}                              # v55 : relances de classe (Inflexible, Coup de chance…)
        acts = eng.after_roll_actions(spec.kind, spec.mode, spec.title) if eng is not None and hasattr(eng, "after_roll_actions") \
            and spec.mode != "échec" else []
        for o in acts:
            b = QPushButton("{} {}".format(o["icone"], o["nom"]))
            b.setToolTip(o["aide"])
            b.clicked.connect(lambda _=False, opt=o: self._class_after(opt))
            self.class_btns[o["id"]] = b
            modes.addWidget(b)
        self.numbers_btn = None                           # v55 : Chance du nombre (Hobgobelin) — jet raté
        nl = eng.numbers_luck(spec.kind) if eng is not None and hasattr(eng, "numbers_luck") else None
        if nl is not None and spec.mode != "échec":
            self.numbers_btn = QPushButton("🎖 {} ({})".format(nl["nom"], nl["reste"]))
            self.numbers_btn.setToolTip("Jet raté : + le nombre d'alliés que vous voyez à 9 m ou moins "
                                        "(maximum +{}).".format(nl["max"]))
            self.numbers_btn.clicked.connect(lambda _=False: self._numbers())
            modes.addWidget(self.numbers_btn)
        self.bardic_btn = None                            # v54 : inspiration bardique reçue — après avoir vu le d20
        self.bardic_keep_btn = None
        self._modes = modes
        if eng is not None and hasattr(eng, "bardic_available_for") and eng.bardic_available_for(spec.kind):
            held = eng.bardic_held()
            self.bardic_btn = QPushButton("🎵 + Inspiration bardique (d{})".format(held["de"]))
            self.bardic_btn.setToolTip("Lancez votre dé d'inspiration bardique et ajoutez-le au total ({}). {}".format(
                "quand le jet échoue" if eng.sheet_edition == 2024 else "après avoir vu le d20, avant que le MJ "
                "annonce le résultat", BI.COLLEGE_HELP.get(held.get("college", ""), "")))
            self.bardic_btn.clicked.connect(lambda _=False: self._bardic())
            modes.addWidget(self.bardic_btn)
        self.dephase_btn = None                           # v53 : Déphasage chronal (Chronurgie)
        if eng is not None and hasattr(eng, "dephasing_left") and spec.kind in ("test", "competence",
                                                                                 "sauvegarde", "attaque") \
                and eng.dephasing_left():
            self.dephase_btn = QPushButton("⏳ Relancer (Déphasage chronal)")
            self.dephase_btn.setToolTip("Réaction : relancez le d20 et gardez le nouveau résultat ({} restant{}).".format(
                eng.dephasing_left(), "s" * (eng.dephasing_left() > 1)))
            self.dephase_btn.clicked.connect(lambda _=False: self._dephase())
            modes.addWidget(self.dephase_btn)
        modes.addStretch(1)
        lay.addLayout(modes)
        buttons = QHBoxLayout()
        buttons.addStretch(1)
        self.skip_btn = QPushButton("Passer l'animation")
        self.skip_btn.setProperty("role", "ghost")
        self.close_btn = QPushButton("Continuer")
        self.close_btn.setEnabled(False)
        self.close_btn.setMinimumWidth(130)
        buttons.addWidget(self.skip_btn)
        buttons.addWidget(self.close_btn)
        lay.addLayout(buttons)
        self.skip_btn.clicked.connect(self.finish_now)
        self.close_btn.clicked.connect(self.accept)
        self._accent = t.accent_text
        for die in self.dice:
            die.set_state("?")

        self.timer = QTimer(self)
        self.timer.setInterval(16)                   # ≈ 60 images par seconde
        self.timer.timeout.connect(self._tick)

    # ------------------------------------------------------------------ animation
    def start(self) -> None:
        self._start = time.monotonic()
        self.timer.start()

    def _tick(self) -> None:
        elapsed = (time.monotonic() - self._start) * 1000
        if self.phase == "roll":
            if elapsed >= ROLL_MS:
                self._freeze()
                self._last_step = elapsed
                return
            progress = elapsed / ROLL_MS
            ease = 1 - (1 - progress) ** 3
            for i, die in enumerate(self.dice):               # chaque dé défile indépendamment
                if elapsed >= self._next[i]:                  # cadence : très rapide puis de plus en plus lente
                    self._next[i] = elapsed + 40 + 220 * progress ** 2 + self._rng.randint(0, 25)
                    self._numbers[i] = self._rng.randint(1, 20)
                die.set_state(self._numbers[i] or "?", "#FFFFFF", angle=720 * self._spin[i] * ease)
        elif self.phase == "apply" and elapsed - self._last_step >= STEP_MS:
            self._last_step = elapsed
            self._apply_next()

    def _freeze(self) -> None:
        """Le d20 se fige : résultat brut affiché (vert / rouge en cas de critique), puis application des bonus."""
        r = self.result
        kept = self.kept_index()
        for i, (die, value) in enumerate(zip(self.dice, r.d20s)):
            color = CRIT_GREEN if value == 20 else CRIT_RED if value == 1 else "#FFFFFF"
            die.set_state(value, color, 0.0, glow=color if value in (1, 20) and i == kept else "")
            if len(self.dice) > 1:
                die.set_choice(kept=i == kept, dimmed=i != kept)
                self.captions[i].setText("<b style='color:{}'>✔ Retenu</b>".format(self._accent) if i == kept
                                         else "<span style='color:gray'>✖ Écarté</span>")
        if getattr(self.spec, "luck_dice", None):        # v52 : don Chanceux 2014 ; v54 : fragment
            self.other.setText("{} : {} — on garde le meilleur → <b>{}</b>".format(
                html.escape(getattr(self.spec, "luck_label", "Chanceux")), ", ".join(str(x) for x in r.d20s),
                r.natural))
        elif len(r.d20s) == 3:                           # v72 : Précision elfique
            self.other.setText("Précision elfique : {}, {} et {} — on garde le meilleur → <b>{}</b>".format(*r.d20s, r.natural))
        elif len(r.d20s) == 2:
            rule = "on garde le meilleur" if self.spec.mode == "avantage" else "on garde le moins bon"
            self.other.setText("{} : {} et {} — {} → <b>{}</b>".format(
                self.spec.mode.capitalize(), r.d20s[0], r.d20s[1], rule, r.natural))
        if r.critical == "succes":
            self.crit.setText("<span style='color:{}'>✨ 20 naturel — réussite critique !</span>".format(CRIT_GREEN))
        elif r.critical == "echec":
            self.crit.setText("<span style='color:{}'>💀 1 naturel — échec critique !</span>".format(CRIT_RED))
        self.running_total = r.natural
        self.total.setText("Total : {}".format(self.running_total))
        self.phase = "apply" if self.spec.terms else "done"
        if self.phase == "done":
            self._done()

    def kept_index(self) -> int:
        """Indice du dé retenu : le meilleur avec avantage, le moins bon avec désavantage (le premier si égalité)."""
        return self.result.d20s.index(self.result.natural)

    def _apply_next(self) -> None:
        if self.applied >= len(self.spec.terms):
            self._done()
            return
        i = self.applied
        term, value = self.spec.terms[i], self.result.term_values[i]
        self.running_total += value
        shown = "{} → {:+d}".format(term.text(), value) if term.dice else term.text()
        self.term_labels[i].setText("<b style='color:{}'>✔  {}</b>".format(self._accent, html.escape(shown)))
        self.term_labels[i].setProperty("role", "")
        self.total.setText("Total : {}".format(self.running_total))
        self.applied += 1
        if self.applied >= len(self.spec.terms):
            self._done()

    def _done(self) -> None:
        self.phase = "done"
        if self.timer.isActive():
            self.timer.stop()
        r = self.result
        text = "Total : {}".format(r.total)
        if getattr(r, "adjust", ""):
            text += "  — " + r.adjust
        if r.auto_fail:
            text += "  — échec automatique"
        self.total.setText(text)
        self.close_btn.setEnabled(True)
        self.close_btn.setFocus()
        self.skip_btn.setEnabled(False)

    def finish_now(self) -> None:
        """Saute l'animation (bouton « Passer l'animation » ; utilisé aussi par les tests)."""
        if self.phase == "roll":
            self._freeze()
        while self.phase == "apply":
            self._apply_next()

    def _apply_cover(self, value: int, label: str) -> None:
        """Ajoute le bonus d'abri au total déjà tiré (le d20 ne change pas)."""
        if self.cover:
            return
        self.finish_now()
        self.cover = value
        self.result.total += value
        self.result.adjust = (self.result.adjust + " ; " if self.result.adjust else "") + label
        self._done()
        for b in self.cover_btns:
            b.setEnabled(False)

    def _favor(self) -> None:
        """Favori des dieux : +2d4 au total déjà tiré."""
        import random as _random
        self.finish_now()
        bonus = _random.randint(1, 4) + _random.randint(1, 4)
        self._eng.spend_favored()
        self.result.total += bonus
        self.result.adjust = (self.result.adjust + " ; " if self.result.adjust else "") + \
            "Favori des dieux +{} (2d4)".format(bonus)
        self._done()
        self.favor_btn.setEnabled(False)

    def _class_after(self, opt: dict) -> None:
        """Capacité de classe après le jet : relance (le nouveau résultat s'impose), sans désavantage, d20 → 20 ou
        +bonus par point (moteur AFTER_ROLL)."""
        self.finish_now()
        points = 1
        if opt["effet"] == "points" and opt["max"] > 1:
            from .dialogs import ask_int
            points = ask_int(self, opt["nom"], "Combien de points dépenser ? (+{} au jet par point)".format(
                opt["bonus"]), 1, 1, opt["max"])
            if points is None:
                return
        use = self._eng.use_after_roll(opt["id"], self.spec.kind, self.spec.mode, points, self.spec.title)
        if not use["ok"]:
            return
        for b in self.class_btns.values():
            b.setEnabled(False)
        if use["effet"] == "relance":
            self._reroll(self.spec.mode)
            return
        if use["effet"] == "relance_avantage":
            self._reroll("avantage")
            return
        if use["effet"] == "sans_desavantage":
            self._reroll("")
            return
        bonus = 20 - self.result.natural if use["effet"] == "vingt" else use["bonus"]
        label = "{} : d20 {} → 20".format(use["text"], self.result.natural) if use["effet"] == "vingt" else use["text"]
        self.result.total += bonus
        self.result.adjust = (self.result.adjust + " ; " if self.result.adjust else "") + label
        self._done()

    def _numbers(self) -> None:
        """Chance du nombre : + le nombre d'alliés vus à 9 m ou moins, demandé au joueur."""
        from .dialogs import ask_int
        self.finish_now()
        nl = self._eng.numbers_luck(self.spec.kind)
        if nl is None:
            return
        n = ask_int(self, nl["nom"], "Combien d'alliés voyez-vous à 9 m ou moins ? (bonus maximal +{})".format(
            nl["max"]), 1, 1, 20)
        if n is None:
            return
        use = self._eng.use_numbers_luck(n, self.spec.kind)
        if not use["bonus"]:
            return
        self.result.total += use["bonus"]
        self.result.adjust = (self.result.adjust + " ; " if self.result.adjust else "") + use["text"]
        self._done()
        self.numbers_btn.setEnabled(False)

    def _bardic(self) -> None:
        """Inspiration bardique : le dé s'ajoute au total déjà tiré (variantes de collège dans core/bardic.py)."""
        self.finish_now()
        use = self._eng.use_bardic(self.spec.kind)
        if not use["text"]:
            return
        self.result.total += use["bonus"]
        self.result.adjust = (self.result.adjust + " ; " if self.result.adjust else "") + use["text"]
        self._done()
        if use["note"]:
            self.other.setText(html.escape(use["note"], quote=False))
        self.bardic_btn.setEnabled(False)
        if use["eloquence"]:                              # Éloquence : échec malgré le dé -> on garde l'inspiration
            self.bardic_keep_btn = QPushButton("↩ Raté quand même : garder le dé (Éloquence)")
            self.bardic_keep_btn.setToolTip("Inspiration infaillible : si le jet échoue malgré le dé, "
                                            "l'inspiration bardique n'est pas perdue.")
            self.bardic_keep_btn.clicked.connect(lambda _=False: self._bardic_keep())
            self._modes.insertWidget(max(0, self._modes.count() - 1), self.bardic_keep_btn)
        self.bardic_used = use

    def _bardic_keep(self) -> None:
        msg = self._eng.keep_bardic_after_fail()
        if msg:
            self.other.setText(html.escape(msg, quote=False))
        if self.bardic_keep_btn is not None:
            self.bardic_keep_btn.setEnabled(False)

    def _dephase(self) -> None:
        self._eng.spend_dephasing()
        self.dephased = True
        self._reroll(self.spec.mode)

    def _fragment(self) -> None:
        self.fragment_name = self._eng.possibility_name()   # v62 : ou Faveur de la fortune
        if not self._eng.spend_possibility():
            return
        self.fragment = True
        self._reroll(self.spec.mode)

    def _luck(self) -> None:
        if not self._eng.spend_luck():
            return
        self.lucky = True
        if self._eng.sheet_edition == 2024:
            self._reroll("" if self.spec.desavantage else "avantage")
        else:
            self._reroll(self.spec.mode)

    def _inspire(self, heroic: bool) -> None:
        self._eng.ch.inspiration = False
        self.inspired = True
        self._reroll(self.spec.mode if heroic else "avantage")

    def _reroll(self, mode: str) -> None:
        """Relance demandée dans un autre mode (avantage / désavantage / normal) : décision du MJ."""
        self.reroll_mode = mode
        if self.timer.isActive():
            self.timer.stop()
        self.done(2)

    def _fit_height(self) -> None:
        fit_dialog_height(self)

    def showEvent(self, event):  # noqa: N802
        super().showEvent(event)
        self._fit_height()
        parent = self.parentWidget()
        if parent is not None:
            self.move(parent.frameGeometry().center() - self.rect().center())
        self.start()


def fit_dialog_height(dialog) -> None:
    """v54 : textes repliés (DD, réserve de PV) — hauteur calculée à la largeur réelle pour que rien ne se
    chevauche (fenêtre des dés et fenêtre des dégâts)."""
    dialog.adjustSize()
    try:
        lay = dialog.layout()
        lay.activate()
        need = lay.totalHeightForWidth(dialog.width()) if lay.hasHeightForWidth() else -1
        if need > dialog.height():
            dialog.resize(dialog.width(), need)
    except (AttributeError, TypeError):
        pass


def with_mode(spec, mode: str):
    """Copie du jet dans le mode imposé (décision du MJ)."""
    import dataclasses
    label = {"": "jet normal", "avantage": "avantage", "désavantage": "désavantage"}[mode]
    note = ((spec.note + " — ") if spec.note else "") + "Mode imposé : {}.".format(label)
    return dataclasses.replace(spec, mode=mode, note=note)


def mode_text(spec, result) -> str:
    if spec.mode in ("avantage", "désavantage") and len(result.d20s) > 1:
        return "{} ({} et {})".format(spec.mode, *result.d20s[:2])
    return spec.mode


def dice_blocked(win) -> bool:
    """v52 : pas de jet de dés dans l'assistant de création (la fiche n'est pas encore créée)."""
    return getattr(win, "no_dice", False) is True


class SituationDialog(QDialog):
    """v53 : « Situation particulière ? » — avantages sous condition à cocher avant le d20 (décochés)."""

    def __init__(self, parent, title: str, options: list[dict]):
        super().__init__(parent)
        from PyQt6.QtWidgets import QCheckBox, QVBoxLayout
        from .common import indicator_qss, rich_tip
        self.setWindowTitle("Situation particulière ?")
        self.setStyleSheet(indicator_qss(theme.current()))
        lay = QVBoxLayout(self)
        lay.addWidget(make_label(title, "head", wrap=True))
        lay.addWidget(make_label("Cochez ce qui s'applique à ce jet (avantage) :", "muted", wrap=True))
        self.checks = []
        for o in options:
            cb = QCheckBox(o["label"])
            cb.setToolTip(rich_tip(o["source"], "Avantage {}.".format(o.get("detail") or o["label"])))
            lay.addWidget(cb)
            self.checks.append((cb, o["source"]))
        row = QHBoxLayout()
        row.addStretch(1)
        cancel = QPushButton("Annuler")
        cancel.setProperty("role", "ghost")
        cancel.clicked.connect(self.reject)
        ok = QPushButton("🎲 Lancer")
        ok.setDefault(True)
        ok.clicked.connect(self.accept)
        row.addWidget(cancel)
        row.addWidget(ok)
        lay.addLayout(row)

    def chosen(self) -> list[str]:
        return [src for cb, src in self.checks if cb.isChecked()]


def ask_situation(win, spec):
    """v53 : propose les avantages sous condition du personnage pour ce jet. Renvoie le jet (éventuellement avec
    avantage), ou None si le joueur annule. Sans avantage possible : le jet tel quel, sans fenêtre."""
    eng = getattr(win, "engine", None)
    if eng is None or not hasattr(eng, "situational_options"):
        return spec
    try:
        options = eng.situational_options(spec)
    except Exception:                                    # jamais bloquant pour un lancer de dés
        return spec
    if not options:
        return spec
    dlg = SituationDialog(win, spec.title, options)
    if not dlg.exec():
        return None
    return eng.apply_situational(spec, dlg.chosen())


def roll_dice(win, spec) -> "D.RollResult | None":
    """Ouvre la fenêtre de lancer (fond flouté semi-transparent) et renvoie le résultat."""
    if spec is None or dice_blocked(win):
        return None
    D.sync_mode(spec)                                    # v54 : désavantage ajouté après coup -> deux d20
    eng = getattr(win, "engine", None)
    if getattr(spec, "entity", False):                   # v54 : créature — ni Chanceux, ni Présage, ni avantages
        eng = None                                       # sous condition du personnage (Yuan-Ti sur sa monture)
    if eng is not None and hasattr(eng, "prepare_d20_spec"):
        spec = eng.prepare_d20_spec(spec)               # v52 : Chanceux du Halfelin
    if eng is not None and hasattr(eng, "tides_advantage"):
        eng.tides_advantage(spec)                       # v55 : Marées du chaos — avantage, puis l'état disparaît
    if getattr(spec, "kind", "") in ("test", "competence", "sauvegarde", "attaque") and spec.mode != "échec" \
            and eng is not None:
        from .niche_flows import portent_choice
        spec = portent_choice(win, spec)                # v53 : Présage (dés gardés au repos long)
        if spec is None:
            return None
        if not getattr(spec, "forced_d20", 0):
            spec = ask_situation(win, spec)             # v53 : avantages sous condition (si le personnage en a)
        if spec is None:
            return None
    while True:
        backdrop = BlurBackdrop(win, tint="rgba(0, 0, 0, 90)")
        dialog = DiceRollDialog(win, spec)
        try:
            dialog.exec()
        finally:
            backdrop.dispose()
        if getattr(dialog, "reroll_mode", None) is None:
            break
        if getattr(dialog, "fragment", False) is True:   # v54 : fragment — d20 retenu + 1 d20, on garde le meilleur
            import dataclasses
            note = ((spec.note + " — ") if spec.note else "") + dialog.fragment_name + " : d20 de plus."
            spec = dataclasses.replace(spec, luck_dice=[dialog.result.natural], luck_label=dialog.fragment_name,
                                       note=note)
            continue
        if getattr(dialog, "lucky", False) is True:      # v52 : don Chanceux
            import dataclasses
            note = ((spec.note + " — ") if spec.note else "") + "Point de chance dépensé."
            if eng is not None and eng.sheet_edition == 2024:
                spec = dataclasses.replace(spec, mode=dialog.reroll_mode, note=note)
            else:                                        # 2014 : les d20 déjà lancés + 1, on garde le meilleur
                spec = dataclasses.replace(spec, luck_dice=list(dialog.result.d20s), note=note)
            continue
        if getattr(dialog, "dephased", False) is True:   # v53 : Déphasage chronal — relance, nouveau résultat
            import dataclasses
            spec = dataclasses.replace(spec, note=((spec.note + " — ") if spec.note else "") + "Déphasage chronal : relance.")
            continue
        if getattr(dialog, "inspired", False) is True:   # v52 : relance par l'inspiration
            import dataclasses
            spec = dataclasses.replace(spec, mode=dialog.reroll_mode, note=((spec.note + " — ") if spec.note else "")
                                       + "Inspiration dépensée : relance.")
            continue
        spec = with_mode(spec, dialog.reroll_mode)        # relance : seul le dernier jet compte
    r = dialog.result
    if eng is not None and hasattr(eng, "record_roll"):    # v52 : historique des lancers (Ctrl+H)
        eng.record_roll(spec.title, spec.kind, r.total, "d20 = {}{}".format(
            r.natural, " (critique)" if r.critical == "succes" else " (échec critique)" if r.critical else ""),
            mode_text(spec, r), list(r.d20s))
    win.statusBar().showMessage("🎲 {} : d20 = {}{} → total {}".format(
        spec.title, r.natural, " (critique !)" if r.critical == "succes" else " (échec critique)" if r.critical else "",
        r.total), 8000)
    return r


# ================================================================================================ dés de dégâts
DMG_ROLL_MS = 1400


class DieWidget(QWidget):
    """Dé polyédrique animé (d4, d6, d8, d10, d12, d20) ; `best` : face maximale (halo vert)."""

    def __init__(self, sides: int, size: int = 110):
        super().__init__()
        self.sides = sides
        self.setFixedSize(size, size + 30)              # place réservée au libellé « d6 » (jamais tronqué)
        self.number, self.num_color, self.angle, self.glow = "?", "#FFFFFF", 0.0, ""

    def set_state(self, number, num_color: str = "#FFFFFF", angle: float = 0.0, glow: str = "") -> None:
        self.number, self.num_color, self.angle, self.glow = str(number), num_color, angle, glow
        self.update()

    def paintEvent(self, event):  # noqa: N802
        t = theme.current()
        p = QPainter(self)
        m = max(8, self.width() // 9)
        side = self.width() - 2 * m
        paint_die(p, QRectF(m, m, side, side), self.sides, t.ornament, self.number, self.num_color, self.angle,
                  self.glow)
        p.setPen(QColor(t.muted))
        f = QFont()
        f.setPixelSize(14)
        f.setBold(True)
        p.setFont(f)
        p.drawText(QRectF(0, self.height() - 28, self.width(), 26), int(Qt.AlignmentFlag.AlignCenter),
                   "d{}".format(self.sides))
        p.end()


def flat_text(spec, flat: int) -> str:
    """v46 : bonus fixe EXPLIQUÉ (caractéristique, objet magique, style…) au lieu d'un chiffre brut."""
    calc = getattr(spec, "calcul", "") or ""
    labels = getattr(spec, "flat_labels", []) or []
    if labels and sum(v for _, v in labels) == flat:
        text = "Bonus fixe : " + D.flat_breakdown(labels, flat)
    else:
        text = "Bonus fixe : {:+d}".format(flat) if flat else "Aucun bonus fixe."
    return text + ("\nCalcul : " + calc if calc else "")


class DamageRollDialog(QDialog):
    """
    Lancer de dégâts / soins / dé de ressource : un dé animé par dé de la formule (2d6 -> deux d6 côte à côte),
    défilement ≈ 1,4 s puis arrêt, somme des dés + bonus fixe = total. Non bloquant (QTimer).
    """

    def __init__(self, parent, spec: D.DamageSpec, rng=None):
        super().__init__(parent)
        self.spec = spec
        hero = None if getattr(spec, "entity", False) else getattr(parent, "engine", None)
        if hero is not None and hasattr(hero, "damage_die_min"):   # v83 : Fréquence résonnante
            spec.de_min = max(spec.de_min, hero.damage_die_min(spec.title, spec.damage_type, spec.kind))
        self.result = D.roll_damage(spec, rng)
        self._rng = random.Random()
        self.phase = "roll"
        self._start = time.monotonic()
        t = theme.current()
        self._accent = t.accent_text
        self.setWindowFlags(Qt.WindowType.Dialog | Qt.WindowType.FramelessWindowHint)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setModal(True)
        self.setStyleSheet("DamageRollDialog { background: transparent; background-image: none; }")
        outer = QVBoxLayout(self)
        outer.setContentsMargins(26, 26, 26, 30)
        card = QFrame()
        card.setObjectName("dialogCard")
        shadow = QGraphicsDropShadowEffect(card)
        shadow.setBlurRadius(40)
        shadow.setOffset(0, 8)
        shadow.setColor(QColor(0, 0, 0, 180))
        card.setGraphicsEffect(shadow)
        lay = QVBoxLayout(card)
        lay.setContentsMargins(30, 22, 30, 26)
        lay.setSpacing(10)
        card.setMinimumWidth(420)
        outer.addWidget(card)
        icon = {"soins": "💚", "de": "🎲", "pv_temp": "🛡", "reserve": "💤"}.get(spec.kind, "💥")
        self._wrapped = [make_label("{}  {}".format(icon, spec.title), "title", align=Qt.AlignmentFlag.AlignCenter)]
        lay.addWidget(self._wrapped[0])
        kind_txt = {"soins": "Soins", "de": "Dé", "pv_temp": "PV temporaires",
                    "reserve": "Réserve de PV"}.get(spec.kind, "Dégâts")
        self._wrapped.append(make_label("{} : {}{}".format(kind_txt, spec.formula, " " + spec.damage_type
                                                           if spec.damage_type else ""), "head",
                                        align=Qt.AlignmentFlag.AlignCenter))
        lay.addWidget(self._wrapped[1])
        self.save_info = getattr(spec, "save", None) or {}
        banner = D.save_banner(self.save_info)
        if banner:                                        # v54 : DD du sort, à annoncer au MJ
            self.dd_label = make_label("🛡  {}".format(banner), "stat", wrap=True, align=Qt.AlignmentFlag.AlignCenter)
            self.dd_label.setStyleSheet("color: {};".format(self._accent))
            self.dd_label.setToolTip("Annoncez ce DD au MJ : chaque cible fait son jet de sauvegarde.")
            lay.addWidget(self.dd_label)
        # un dé animé par dé de la formule — taille adaptée au nombre de dés, 6 par ligne au plus
        n = len(self.result.dice)
        size = 120 if n <= 3 else 92 if n <= 6 else 70
        grid = QVBoxLayout()
        self.dice: list[DieWidget] = []
        per_row = 6
        for start in range(0, n, per_row):
            row = QHBoxLayout()
            row.addStretch(1)
            for sides, _, _ in self.result.dice[start:start + per_row]:
                w = DieWidget(sides, size)
                w.set_state("?")
                self.dice.append(w)
                row.addWidget(w)
            row.addStretch(1)
            grid.addLayout(row)
        lay.addLayout(grid)
        self._numbers = [0] * n
        self._next = [0.0] * n
        self._spin = [(1 if i % 2 == 0 else -1) * (0.8 + 0.1 * (i % 3)) for i in range(n)]
        self.sum_label = make_label("", "head", wrap=True, align=Qt.AlignmentFlag.AlignCenter)
        lay.addWidget(self.sum_label)
        flat = self.result.flat
        self.flat_label = make_label(flat_text(spec, flat), "muted", wrap=True, align=Qt.AlignmentFlag.AlignCenter)
        lay.addWidget(self.flat_label)
        self.total = make_label("Total : …", "stat", align=Qt.AlignmentFlag.AlignCenter)
        lay.addWidget(self.total)
        self._wrapped.append(self.total)
        self.save_label = None                            # v54 : dégâts sur un échec / une réussite du JS
        if banner:
            self.save_label = make_label("Échec : … · Réussite : …", "head", wrap=True,
                                         align=Qt.AlignmentFlag.AlignCenter)
            lay.addWidget(self.save_label)
        if spec.kind == "reserve":                        # v54 : Sommeil, Couleurs dansantes (2014)
            lay.addWidget(make_label(POOL_HELP, "", wrap=True, align=Qt.AlignmentFlag.AlignCenter))
        for lab in self._wrapped:                         # v52 : textes longs à la ligne plutôt que tronqués
            lab.setWordWrap(True)
        self._card = card
        if spec.note:
            lay.addWidget(make_label(spec.note, "muted", wrap=True, align=Qt.AlignmentFlag.AlignCenter))
        buttons = QHBoxLayout()
        buttons.addStretch(1)
        self.torrent_btn = None                           # v53 : Torrent arcanique (Magie sauvage 18)
        if getattr(spec, "torrent", False):
            self.torrent_btn = QPushButton("🌀 Torrent arcanique")
            self.torrent_btn.setToolTip("Un dé a donné son maximum : relancez-en un et ajoutez le nouveau résultat "
                                        "(une fois par tour).")
            self.torrent_btn.setEnabled(False)
            self.torrent_btn.clicked.connect(lambda _=False: self._torrent())
            buttons.addWidget(self.torrent_btn)
        self.bardic_btn = None                            # v54 : Inspiration martiale (Vaillance) reçue
        eng = None if getattr(spec, "entity", False) else getattr(parent, "engine", None)
        self._eng = eng
        if eng is not None and spec.kind == "degats" and hasattr(eng, "bardic_available_for") \
                and eng.bardic_available_for("degats"):
            self.bardic_btn = QPushButton("🎵 + Inspiration (Vaillance, d{})".format(eng.bardic_held()["de"]))
            self.bardic_btn.setToolTip("Inspiration martiale : ajoutez votre dé d'inspiration bardique aux dégâts "
                                       "de cette attaque qui touche (l'inspiration est consommée).")
            self.bardic_btn.clicked.connect(lambda _=False: self._bardic())
            buttons.addWidget(self.bardic_btn)
        self.skip_btn = QPushButton("Passer l'animation")
        self.skip_btn.setProperty("role", "ghost")
        self.close_btn = QPushButton("Continuer")
        self.close_btn.setEnabled(False)
        self.close_btn.setMinimumWidth(130)
        buttons.addWidget(self.skip_btn)
        buttons.addWidget(self.close_btn)
        lay.addLayout(buttons)
        self.skip_btn.clicked.connect(self.finish_now)
        self.close_btn.clicked.connect(self.accept)
        self.timer = QTimer(self)
        self.timer.setInterval(16)
        self.timer.timeout.connect(self._tick)

    def start(self) -> None:
        self._start = time.monotonic()
        self.timer.start()

    def _tick(self) -> None:
        elapsed = (time.monotonic() - self._start) * 1000
        if self.phase != "roll":
            return
        if elapsed >= DMG_ROLL_MS:
            self._freeze()
            return
        progress = elapsed / DMG_ROLL_MS
        ease = 1 - (1 - progress) ** 3
        for i, (die, (sides, _, _)) in enumerate(zip(self.dice, self.result.dice)):
            if elapsed >= self._next[i]:
                self._next[i] = elapsed + 35 + 200 * progress ** 2 + self._rng.randint(0, 25)
                self._numbers[i] = self._rng.randint(1, sides)
            die.set_state(self._numbers[i] or "?", "#FFFFFF", angle=540 * self._spin[i] * ease)

    def _freeze(self) -> None:
        r = self.result
        for die, (sides, value, sign) in zip(self.dice, r.dice):
            best = value == sides
            color = CRIT_GREEN if best else CRIT_RED if value == 1 and sides > 2 else "#FFFFFF"
            die.set_state(("-" if sign < 0 else "") + str(value), color, 0.0, glow=CRIT_GREEN if best else "")
        parts = " + ".join(("−" if sign < 0 else "") + str(v) for _, v, sign in r.dice) or "0"
        self.sum_label.setText("Dés : {} = <b>{}</b>".format(parts, r.dice_sum))
        if r.flat or getattr(self.spec, "calcul", ""):
            self.flat_label.setText("<b style='color:{}'>✔ {}</b>".format(self._accent, html.escape(
                flat_text(self.spec, r.flat))))
        word = {"soins": "PV regagnés", "de": "", "pv_temp": "PV temporaires",
                "reserve": "PV de créatures affectés"}.get(self.spec.kind, "dégâts")
        typed = D.typed_text(getattr(self.spec, "parts", []) or [], r)     # v52 : « 9 tranchants + 3 poison »
        self.total.setText(("Total : {} dégâts — {}".format(r.total, typed) if typed else
                            "Total : {} {}".format(r.total, word if self.spec.kind != "degats" else
                                                   "dégâts" + (" " + self.spec.damage_type if self.spec.damage_type
                                                               else ""))).rstrip())
        self._show_save()
        self.phase = "done"
        if self.timer.isActive():
            self.timer.stop()
        self.close_btn.setEnabled(True)
        self.close_btn.setFocus()
        self.skip_btn.setEnabled(False)
        if self.torrent_btn is not None:
            self.torrent_btn.setEnabled(any(v == sides and sign > 0 for sides, v, sign in r.dice))
        self._fit_text()

    def _show_save(self) -> None:
        """v54 : « Échec : 28 dégâts · Réussite : 14 dégâts (moitié, arrondie à l'inférieur) »."""
        if self.save_label is None:
            return
        self.save_label.setText("<br/>".join("<b>{}</b> : {}".format(k, html.escape(v, quote=False))
                                             for k, v in D.save_outcomes(self.save_info, self.result.total)))

    def _torrent(self) -> None:
        """Torrent arcanique : un dé au maximum est relancé, le nouveau résultat s'ajoute aux dégâts."""
        r = self.result
        sides = next((f for f, v, sign in r.dice if v == f and sign > 0), 0)
        if not sides:
            return
        extra = random.randint(1, sides)
        r.total += extra
        eng = getattr(self.parent(), "engine", None)
        if eng is not None and hasattr(eng, "mark_per_turn"):
            eng.mark_per_turn("torrent_arcanique")
        self.total.setText(self.total.text() + "  (+{} Torrent arcanique : d{} relancé)".format(extra, sides))
        self._show_save()
        self.torrent_btn.setEnabled(False)

    def _bardic(self) -> None:
        """Vaillance : le dé d'inspiration bardique s'ajoute aux dégâts."""
        self.finish_now()
        use = self._eng.use_bardic("degats")
        if not use["text"]:
            return
        self.result.total += use["bonus"]
        self.total.setText(self.total.text() + "  (+{} inspiration bardique)".format(use["bonus"]))
        self._show_save()
        self.bardic_btn.setEnabled(False)
        self._fit_text()

    def _fit_text(self) -> None:
        """v52 : la fenêtre s'élargit pour le total détaillé (plusieurs dés et types de dégâts), sans rien tronquer."""
        try:
            fm = self.total.fontMetrics()
            need = max(fm.horizontalAdvance(self.total.text()), 0) + 80
            screen = self.screen().availableGeometry().width() if self.screen() is not None else 1400
            self._card.setMinimumWidth(int(min(max(420, need), screen * 0.8)))
            self._fit_height()
            parent = self.parentWidget()
            if parent is not None:
                self.move(parent.frameGeometry().center() - self.rect().center())
        except (AttributeError, TypeError):
            pass

    def _fit_height(self) -> None:
        fit_dialog_height(self)

    def finish_now(self) -> None:
        if self.phase == "roll":
            self._freeze()

    def showEvent(self, event):  # noqa: N802
        super().showEvent(event)
        self.adjustSize()
        parent = self.parentWidget()
        if parent is not None:
            self.move(parent.frameGeometry().center() - self.rect().center())
        self.start()


POOL_HELP = ("<b>Comment répartir la réserve :</b> on part de la créature qui a le <b>moins</b> de PV actuels, "
             "puis la suivante, jusqu'à la plus élevée. Chaque créature affectée retire ses PV du total ; on "
             "s'arrête dès que la suivante a plus de PV qu'il n'en reste.")


def show_save_info(win, save: dict, total=None) -> None:
    """v54 : fenêtre d'un jet de sauvegarde imposé sans dés à lancer (DD à annoncer, effets échec / réussite)."""
    if not save or not save.get("carac"):
        return
    from .dialogs import ask_yes_no
    ask_yes_no(win, "Jet de sauvegarde — DD {}".format(save.get("dd", "?")), D.save_info_text(save, total),
               yes="OK", no="Fermer", default_no=False)


def roll_damage_dialog(win, spec) -> "D.DamageResult | None":
    """Ouvre l'animation multi-dés (fond flouté) et renvoie le résultat ; None si la formule n'a pas de dé."""
    if spec is None or not D.has_dice(spec.formula) or dice_blocked(win):
        return None
    eng0 = getattr(win, "engine", None)              # v53 : Torrent arcanique — dégâts d'un sort, une fois par tour
    if eng0 is not None and spec.kind == "degats" and hasattr(eng0, "wild_sorcerer_level") \
            and eng0.wild_sorcerer_level() >= 18 and not eng0.per_turn_used("torrent_arcanique"):
        title = spec.title.split(" — ", 1)[-1].split(" (")[0]
        if eng0.db.find_spell(title):
            spec.torrent = True
    backdrop = BlurBackdrop(win, tint="rgba(0, 0, 0, 90)")
    dialog = DamageRollDialog(win, spec)
    try:
        dialog.exec()
    finally:
        backdrop.dispose()
    dialog.finish_now()
    r = dialog.result
    word = {"soins": "PV regagnés", "de": "", "pv_temp": "PV temporaires",
                "reserve": "PV de créatures affectés"}.get(spec.kind, "dégâts")
    eng = getattr(win, "engine", None)
    if eng is not None and hasattr(eng, "record_roll"):    # v52 : historique des lancers (Ctrl+H)
        eng.record_roll(spec.title, spec.kind, r.total, "{} → {} {}".format(
            spec.formula, r.total, word if spec.kind != "degats" else ("dégâts " + spec.damage_type).strip()),
            "", [v for _, v, _ in r.dice])
    typed = D.typed_text(getattr(spec, "parts", []) or [], r)
    win.statusBar().showMessage("🎲 {} : {} → {} {}".format(spec.title, spec.formula, r.total,
                                                          "(" + typed + ")" if typed else word).strip(), 12000)
    return r


def roll_initiative(win) -> "D.RollResult | None":
    """v45 — jet d'initiative : 1d20 + modificateur d'initiative (Dextérité, Alerte, aptitudes, effets) dans la
    fenêtre de dés animée (détail du calcul affiché) ; le résultat est gardé sur la fiche et rappelé dans la barre
    d'état."""
    eng = win.engine
    spec = eng.initiative_spec()
    r = roll_dice(win, spec)
    if r is None:
        return None
    eng.record_initiative(r.total)
    detail = " ".join(t.text() for t in spec.terms)
    win.statusBar().showMessage("🎲 Initiative : d20 = {} {} = {}".format(r.natural, detail, r.total), 12000)
    reminders = eng.initiative_reminders()               # v52 : rappels de l'initiative
    tab = getattr(win, "combat_tab", None)
    if reminders and tab is not None and hasattr(tab, "show_turn_banner"):
        tab.show_turn_banner("🎲 Initiative : {}".format(r.total), ["• " + m for m in reminders])
    if hasattr(win, "changed"):
        win.changed()
    return r
