"""
Assistant de création de personnage niveau 1 (v48, inspiré de Baldur's Gate 3).

Sept étapes, à gauche les pastilles ○ / ✔, à droite le RÉSUMÉ DYNAMIQUE du personnage (mis à jour à chaque choix) :
    1. Race / Sous-race  — illustration, traits et pouvoirs ;
    2. Classe            — dé de vie, maîtrises, sous-classe de niveau 1, style de combat, compétences et expertises ;
    3. Historique        — compétences, langues au choix ;
    4. Caractéristiques  — achat de points, tableau standard / dés, bonus raciaux ;
    5. Sorts             — tours de magie et sorts de niveau 1 de la classe, magie raciale [Sort Racial]
                           (sort mineur au choix du Haut-elfe…) : visible même pour une classe non lanceuse ;
    6. Équipement        — équipement de l'historique offert + paquetage de classe standard OU boutique
                           (budget = or de la classe + or de l'historique) ;
    7. Identité          — nom du personnage, joueur, alignement.
Tout se fait sur une COPIE : « Annuler » ne change rien ; « ✔ Créer le personnage » remplace la fiche. Les choix
encore ouverts sont listés (jamais bloquants) et restent signalés par les pastilles ○ de la fiche.
Les écrans Race, Historique, Caractéristiques et Compétences réutilisent les panneaux de la fiche.
"""
from __future__ import annotations

import html

from PyQt6.QtCore import Qt
from PyQt6.QtGui import QBrush, QColor
from PyQt6.QtWidgets import (QComboBox, QDialog, QFileDialog, QFrame, QGraphicsDropShadowEffect, QGridLayout, QGroupBox,
                             QHBoxLayout, QLabel, QLineEdit, QListWidget, QListWidgetItem, QPlainTextEdit, QPushButton,
                             QScrollArea, QSizeGrip, QStackedWidget, QTextBrowser, QVBoxLayout, QWidget)

from core import rules as R
from core.engine import Engine
from core.rules import ABILITIES
from . import theme
from .common import blocked, fill_combo, make_label, rich_tip
from .game_widgets import clear_layout
from .dialogs import BlurBackdrop
from .class_guide_panel import ClassGuidePanel
from .game_widgets import clear_layout
from .spell_inspector import make_inspector, spell_card_html

# v52 : l'historique se choisit avant la classe, pour connaître ses compétences avant celles de la classe
STEPS = ["Race / Sous-race", "Historique", "Classe", "Compétences", "Caractéristiques", "Sorts et tours de magie",
         "Équipement", "Identité"]                       # v52 : « Compétences » séparée de « Classe »
NO_CHOICE = "— à choisir —"
ALL_CATS = "Toutes catégories"


class WizardHost:
    """Fenêtre « factice » donnée aux panneaux réutilisés : leur moteur est la COPIE de l'assistant."""

    def __init__(self, dialog: "CreationWizard", win, engine):
        self.dialog, self.win, self.engine = dialog, win, engine
        self.db = win.db
        self.settings = win.settings
        self.lazy_refresh = False
        self.free_mode = True
        self.no_dice = True                              # v52 : aucun jet de dés pendant la création

    @property
    def ch(self):
        return self.engine.ch

    def changed(self) -> None:
        self.engine.normalize()
        self.dialog.refresh()

    def mark_dirty(self) -> None:
        self.dialog.refresh_summary()

    def light_changed(self, *_a, **_k) -> None:
        self.dialog.refresh_summary()

    def refresh_warnings(self) -> None:
        self.dialog.refresh_summary()

    def statusBar(self):  # noqa: N802 (nom Qt)
        return self.win.statusBar()

    def open_magic(self, *_a) -> None:
        pass

    def go_to_tab(self, *_a) -> None:
        pass

    def _start_dir(self) -> str:
        return self.win._start_dir() if hasattr(self.win, "_start_dir") else ""


class CreationWizard(QDialog):
    def __init__(self, win, edition: str = ""):
        super().__init__(win)
        self.win = win
        self.engine = Engine(win.db, Engine.new_character(win.db))
        from .rules_dialog import apply_table_defaults                 # v52 : édition et règles de la table
        apply_table_defaults(self.engine.ch, getattr(win, "settings", {}) or {})
        if edition:                                                    # édition choisie à la création (une par fiche)
            self.engine.set_edition_mode(edition)
        self.host = WizardHost(self, win, self.engine)
        self.step = 0
        self.equip_mode = "paquetage"
        self.opt_class, self.opt_bg = "A", "A"                         # v54 : options d'équipement 2024
        self.picks: dict[str, str] = {}
        self.kit_options: dict[int, int] = {}                          # v54 : paquetage 2014 ligne par ligne
        self.kit_picks: dict[str, str] = {}
        self.class_gold = self.engine.starting_gold()["moyenne"]
        self.cart: dict[str, int] = {}
        self.spell_widgets: dict = {}
        self.inspector = None
        self.inspected = ""
        # v50 : vraie fenêtre (barre de titre, boutons Réduire / Agrandir / Fermer) : maximisable et redimensionnable
        self.setWindowFlags(Qt.WindowType.Window | Qt.WindowType.WindowTitleHint | Qt.WindowType.WindowSystemMenuHint
                            | Qt.WindowType.WindowMinMaxButtonsHint | Qt.WindowType.WindowCloseButtonHint)
        self.setWindowTitle("Création de personnage — niveau 1")
        self.setModal(True)
        self.setMinimumSize(900, 600)
        self._fit_to_screen()

        outer = QVBoxLayout(self)
        outer.setContentsMargins(8, 8, 8, 8)
        card = QFrame()
        card.setObjectName("dialogCard")
        shadow = QGraphicsDropShadowEffect(card)
        shadow.setBlurRadius(38)
        shadow.setOffset(0, 8)
        shadow.setColor(QColor(0, 0, 0, 175))
        card.setGraphicsEffect(shadow)
        lay = QVBoxLayout(card)
        lay.setContentsMargins(24, 20, 24, 18)
        lay.setSpacing(10)
        outer.addWidget(card)
        head = QHBoxLayout()
        head.addWidget(make_label("⚜  Création de personnage — niveau 1", "title"))
        head.addStretch(1)
        self.full_btn = QPushButton("⛶ Plein écran")
        self.full_btn.setProperty("role", "ghost")
        self.full_btn.setToolTip("Agrandir la fenêtre à tout l'écran (ou revenir à la taille normale).")
        self.full_btn.clicked.connect(self.toggle_maximized)
        head.addWidget(self.full_btn)
        lay.addLayout(head)

        body = QHBoxLayout()
        self.step_list = QListWidget()
        self.step_list.setFixedWidth(228)
        self.step_list.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.step_list.currentRowChanged.connect(self._on_step_clicked)
        body.addWidget(self.step_list)
        self.pages = QStackedWidget()
        page_col = QVBoxLayout()                          # v52 : aide de l'étape (Aides pour débuter)
        self.step_help = make_label("", "muted", wrap=True)
        self.step_help.setVisible(False)
        page_col.addWidget(self.step_help)
        page_col.addWidget(self.pages, 1)
        body.addLayout(page_col, 1)
        right = QVBoxLayout()
        right.addWidget(make_label("Résumé du personnage", "head"))
        self.summary = QTextBrowser()
        self.summary.setMinimumWidth(270)
        self.summary.setMaximumWidth(320)
        right.addWidget(self.summary, 1)
        body.addLayout(right)
        lay.addLayout(body, 1)

        self._build_pages()

        buttons = QHBoxLayout()
        self.cancel_btn = QPushButton("Annuler")
        self.cancel_btn.setProperty("role", "ghost")
        self.cancel_btn.clicked.connect(self.reject)
        self.prev_btn = QPushButton("◀ Précédent")
        self.prev_btn.clicked.connect(lambda: self.go(self.step - 1))
        self.next_btn = QPushButton("Suivant ▶")
        self.next_btn.clicked.connect(lambda: self.go(self.step + 1))
        self.create_btn = QPushButton("✔ Créer le personnage")
        self.create_btn.clicked.connect(self._on_create)
        buttons.addWidget(self.cancel_btn)
        buttons.addStretch(1)
        for b in (self.prev_btn, self.next_btn, self.create_btn):
            b.setMinimumWidth(140)
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            buttons.addWidget(b)
        buttons.addWidget(QSizeGrip(card), 0, Qt.AlignmentFlag.AlignBottom | Qt.AlignmentFlag.AlignRight)
        lay.addLayout(buttons)
        self.go(0)

    @property
    def ch(self):
        return self.engine.ch

    def _fit_to_screen(self) -> None:
        """Taille de départ adaptée à l'écran (85 %), jamais plus grande que lui."""
        screen = self.screen() if hasattr(self, "screen") else None
        geo = screen.availableGeometry() if screen is not None else None
        try:
            sw, sh = int(geo.width()), int(geo.height())
        except (AttributeError, TypeError, ValueError):
            sw, sh = 1600, 1000
        self.resize(max(900, min(1400, int(sw * 0.85))), max(600, min(900, int(sh * 0.88))))

    def toggle_maximized(self) -> None:
        if self.isMaximized() is True:
            self.showNormal()
            self.full_btn.setText("⛶ Plein écran")
        else:
            self.showMaximized()
            self.full_btn.setText("🗗 Taille normale")

    # ------------------------------------------------------------------ construction
    def _scroll(self, widget: QWidget) -> QScrollArea:
        area = QScrollArea()
        area.setWidgetResizable(True)
        area.setFrameShape(QFrame.Shape.NoFrame)
        area.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)   # v53 : la page suit la largeur
        area.setWidget(widget)
        return area

    def _page(self) -> tuple[QWidget, QVBoxLayout]:
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(4, 4, 12, 4)
        return w, lay

    def _build_pages(self) -> None:
        from .abilities_tab import AbilitiesTab
        from .race_tab import RaceTab
        from .skills_tab import SkillsTab
        # 1. race
        from .class_options import OptionSetsPanel
        self.race_panel = RaceTab(self.host)
        self.race_panel.bg_box.setVisible(False)
        self.race_panel.lang_box.setVisible(False)
        self.race_panel.cards_mode = True                 # v53 : cartes seules
        for wdg in (self.race_panel.race, self.race_panel.sub, self.race_panel.sub_label, self.race_panel.race_label):
            wdg.setVisible(False)
        self.race_panel.portrait.set_side(290)           # v53 : portrait en grand, colonne Race plus large
        self.race_panel.setMinimumWidth(470)
        self.race_panel.setMaximumWidth(520)
        w = QWidget()                                     # v53 : cartes à gauche, fiche de l'espèce à droite
        lay = QHBoxLayout(w)
        lay.setContentsMargins(0, 0, 0, 0)
        from .card_picker import CardPicker               # v53 : cartes d'espèce, de classe et d'historique
        left = QVBoxLayout()
        left.addWidget(make_label("Espèce — cliquez une carte", "head"))
        self.race_cards = CardPicker(self.pick_family, icon=84, cell=(124, 146), height=300)
        left.addWidget(self.race_cards, 3)
        self.variant_head = make_label("", "head")
        left.addWidget(self.variant_head)
        self.variant_cards = CardPicker(self.pick_variant, icon=64, cell=(124, 122), height=150)
        left.addWidget(self.variant_cards, 2)
        lay.addLayout(left, 1)
        lay.addWidget(self.race_panel)                    # v54 : sa colonne Race défile (petit écran)
        self.race_choices = QGroupBox("Choix de l'espèce")
        rc = QVBoxLayout(self.race_choices)
        self.race_color_panel = OptionSetsPanel(lambda: self.engine, self.host.changed, keys=lambda: {
            s["key"] for s in self.engine.option_sets() if s["key"] == "ascendance_raciale"
            or s["key"].startswith("espece:")}, stacked=True)      # v53 : lignées et options d'espèce
        rc.addWidget(self.race_color_panel)
        self.race_feat_row = QHBoxLayout()
        self.race_feat_label = make_label("", "head")
        self.race_feat_combo = QComboBox()
        self.race_feat_combo.setMinimumWidth(320)
        self.race_feat_combo.activated.connect(lambda _=0: self.set_race_feat(self.race_feat_combo.currentText()))
        self.race_feat_row.addWidget(self.race_feat_label)
        self.race_feat_row.addWidget(self.race_feat_combo, 1)
        rc.addLayout(self.race_feat_row)
        self.race_feat_panel = OptionSetsPanel(lambda: self.engine, self.host.changed,
                                               keys=lambda: self._feat_keys(self._race_feat()))
        rc.addWidget(self.race_feat_panel)
        self.race_panel.race_lay.insertWidget(1, self.race_choices)   # juste sous le choix de la race
        self.pages.addWidget(w)
        # 2. historique
        self.bg_panel = RaceTab(self.host)
        self.bg_panel.race_box.setVisible(False)
        self.bg_panel.add_inv.setVisible(False)          # l'équipement de l'historique est ajouté à l'étape 7
        self.bg_panel.bg.setVisible(False)               # v53 : cartes seules
        try:                                              # fiche puis langues, à droite (absent du faux Qt)
            from PyQt6.QtWidgets import QBoxLayout
            self.bg_panel.layout().setDirection(QBoxLayout.Direction.TopToBottom)
        except (ImportError, AttributeError):
            pass
        w = QWidget()                                     # v53 : grande grille de cartes à gauche
        lay = QHBoxLayout(w)
        lay.setContentsMargins(0, 0, 0, 0)
        left = QVBoxLayout()
        left.addWidget(make_label("Historique — cliquez une carte", "head"))
        self.bg_cards = CardPicker(self.pick_background, icon=64, cell=(124, 122), height=300)
        left.addWidget(self.bg_cards, 1)
        lay.addLayout(left, 1)                            # v54 : moitié cartes, moitié fiche + langues
        right_w = QWidget()                               # v54 : colonne défilante — langues jamais écrasées
        right = QVBoxLayout(right_w)
        right.setContentsMargins(0, 0, 4, 0)
        right_w.setMinimumWidth(300)                     # fiche et langues occupent toute la colonne (pas de vide)
        self.bg_panel.lang_list.setMinimumHeight(150)
        self.bg_panel.bg_view.setMinimumHeight(140)
        right.addWidget(self.bg_panel, 1)
        self.bg_choices = QGroupBox("Choix du don d'origine")
        bc = QVBoxLayout(self.bg_choices)
        self.bg_feat_panel = OptionSetsPanel(lambda: self.engine, self.host.changed,
                                             keys=lambda: self._feat_keys(self.engine.origin_feat()))
        bc.addWidget(self.bg_feat_panel)
        right.addWidget(self.bg_choices)
        lay.addWidget(self._scroll(right_w), 1)
        self.pages.addWidget(w)
        # 3. classe (après l'historique)
        w, lay = self._page()
        lay.addWidget(make_label("Classe — cliquez une carte", "head"))
        self.class_combo = QComboBox()                    # v53 : conservé pour la logique, caché (cartes seules)
        self.class_combo.setVisible(False)
        self.class_cards = CardPicker(lambda n: self._on_class(n), icon=76, cell=(132, 128), height=150,
                                      fit_rows=True)           # 13 classes visibles, cadre à leur hauteur
        lay.addWidget(self.class_cards)
        self.class_info = make_label("", "muted", wrap=True)
        lay.addWidget(self.class_info)
        self.guide = ClassGuidePanel()                    # v49 : fiche pédagogique de la classe et des sous-classes
        self.guide.subs.itemClicked.connect(lambda it: self.set_target_subclass(it.data(Qt.ItemDataRole.UserRole)))
        lay.addWidget(self.guide)
        self.choice_grid = QGridLayout()
        lay.addLayout(self.choice_grid)
        from .class_options import OptionSetsPanel           # v52 : Ordre divin, Ordre primitif… du niveau 1
        self.options_head = make_label("✦ Choix de classe", "head")
        lay.addWidget(self.options_head)
        self.options_panel = OptionSetsPanel(lambda: self.engine, self.host.changed, keys=lambda: {
            s["key"] for s in self.engine.option_sets() if not s["key"].startswith("don:")
            and s["key"] != "ascendance_raciale" and not s["key"].startswith(("espece:", "doublon:", "outil:"))})   # étape Race
        lay.addWidget(self.options_panel)
        self.style_desc = make_label("", "muted", wrap=True)   # v52 : texte du style de combat choisi
        lay.addWidget(self.style_desc)
        lay.addStretch(1)
        self.pages.addWidget(self._scroll(w))
        # 4. compétences (v52 : étape à part)
        w, lay = self._page()
        self.skill_errors = make_label("", "warn", wrap=True)
        lay.addWidget(self.skill_errors)
        self.skills_panel = SkillsTab(self.host, compact=True)
        lay.addWidget(self.skills_panel)
        lay.addStretch(1)
        self.pages.addWidget(self._scroll(w))
        # 4. caractéristiques
        self.abilities_panel = AbilitiesTab(self.host)
        self.abilities_panel.set_columns(3)               # v53 : 3 × 2, rien ne sort à droite
        self.pages.addWidget(self._scroll(self.abilities_panel))
        # 5. sorts
        w, self.spells_lay = self._page()
        self.pages.addWidget(self._scroll(w))
        # 6. équipement
        w, lay = self._page()
        modes = QHBoxLayout()
        self.kit_btn = QPushButton("🎒 Équipement de classe (choix du Manuel)")
        self.shop_btn = QPushButton("🪙 Boutique (acheter avec l'or de départ)")
        for b, mode in ((self.kit_btn, "paquetage"), (self.shop_btn, "boutique")):
            b.setCheckable(True)
            b.setProperty("role", "toggle")
            b.clicked.connect(lambda _=False, m=mode: self.set_equip_mode(m))
            modes.addWidget(b)
        modes.addStretch(1)
        lay.addLayout(modes)
        # v54 : équipement de départ 2024 — option de classe (A/B/C) et d'historique (A/B), objets au choix
        self.eq24_box = QWidget()
        g24 = QGridLayout(self.eq24_box)
        g24.setContentsMargins(0, 0, 0, 0)
        self.opt_class_combo, self.opt_bg_combo = QComboBox(), QComboBox()
        self.opt_class_combo.activated.connect(lambda _=0: self._set_option("classe"))
        self.opt_bg_combo.activated.connect(lambda _=0: self._set_option("historique"))
        g24.addWidget(make_label("Classe", "head"), 0, 0)
        g24.addWidget(self.opt_class_combo, 0, 1)
        g24.addWidget(make_label("Historique", "head"), 1, 0)
        g24.addWidget(self.opt_bg_combo, 1, 1)
        g24.setColumnStretch(1, 1)
        self.picks_box = QWidget()
        self.picks_lay = QGridLayout(self.picks_box)
        self.picks_lay.setContentsMargins(0, 0, 0, 0)
        g24.addWidget(self.picks_box, 2, 0, 1, 2)
        g24.addWidget(make_label("Armure, bouclier et armes sont équipés automatiquement ; l'or obtenu peut se "
                                 "dépenser dans la boutique ci-dessous (le reste va dans la bourse).", "muted",
                                 wrap=True), 3, 0, 1, 2)
        lay.addWidget(self.eq24_box)
        self.bg_items_label = make_label("", "", wrap=True)
        lay.addWidget(self.bg_items_label)
        self.kit_label = make_label("", "", wrap=True)
        lay.addWidget(self.kit_label)
        self.kit_box = QWidget()                          # v54 : choix (a) / (b) de chaque ligne du Manuel
        self.kit_lay = QGridLayout(self.kit_box)
        self.kit_lay.setContentsMargins(0, 0, 0, 0)
        lay.addWidget(self.kit_box)
        self.shop_box = QWidget()
        sl = QVBoxLayout(self.shop_box)
        sl.setContentsMargins(0, 0, 0, 0)
        gold = QHBoxLayout()
        self.gold_label = make_label("", "head")
        self.roll_gold_btn = QPushButton("🎲 Lancer l'or de départ")
        self.avg_gold_btn = QPushButton("Moyenne")
        self.avg_gold_btn.setProperty("role", "ghost")
        self.roll_gold_btn.clicked.connect(self.roll_gold)
        self.avg_gold_btn.clicked.connect(self.average_gold)
        gold.addWidget(self.gold_label, 1)
        gold.addWidget(self.roll_gold_btn)
        gold.addWidget(self.avg_gold_btn)
        sl.addLayout(gold)
        flt = QHBoxLayout()
        self.shop_cat = QComboBox()
        self.shop_cat.addItems([ALL_CATS, "Arme", "Armure", "Bouclier", "Vêtements", "Équipement", "Paquetage", "Outil"])
        self.shop_search = QLineEdit()
        self.shop_search.setPlaceholderText("Rechercher un objet…")
        self.shop_cat.currentIndexChanged.connect(lambda _=0: self._fill_shop())
        self.shop_search.textChanged.connect(lambda _="": self._fill_shop())
        flt.addWidget(self.shop_cat)
        flt.addWidget(self.shop_search, 1)
        sl.addLayout(flt)
        lists = QHBoxLayout()
        col1, col2 = QVBoxLayout(), QVBoxLayout()
        col1.addWidget(make_label("Boutique (double-clic : acheter)", "muted"))
        self.shop_list = QListWidget()
        self.shop_list.setMinimumHeight(260)
        self.shop_list.itemDoubleClicked.connect(lambda it: self.buy(it.data(Qt.ItemDataRole.UserRole)))
        col1.addWidget(self.shop_list)
        col2.addWidget(make_label("Panier (double-clic : retirer 1)", "muted"))
        self.cart_list = QListWidget()
        self.cart_list.itemDoubleClicked.connect(lambda it: self.unbuy(it.data(Qt.ItemDataRole.UserRole)))
        col2.addWidget(self.cart_list)
        self.budget_label = make_label("", "head", wrap=True)
        col2.addWidget(self.budget_label)
        lists.addLayout(col1, 3)
        lists.addLayout(col2, 2)
        sl.addLayout(lists)
        lay.addWidget(self.shop_box)
        lay.addStretch(1)
        self.pages.addWidget(self._scroll(w))
        # 7. identité
        w, lay = self._page()
        grid = QGridLayout()
        self.name_edit, self.player_edit = QLineEdit(), QLineEdit()
        self.name_edit.setPlaceholderText("Nom du personnage")
        self.player_edit.setPlaceholderText("Nom du joueur")
        self.align_combo = QComboBox()
        self.align_combo.addItems(R.ALIGNMENTS)
        self.name_edit.textEdited.connect(lambda t: self._set_identity("nom", t))
        self.player_edit.textEdited.connect(lambda t: self._set_identity("joueur", t))
        self.align_combo.activated.connect(lambda _=0: self._set_identity("alignement",
                                                                          self.align_combo.currentText()))
        for r, (label, wid) in enumerate((("Nom du personnage", self.name_edit), ("Joueur", self.player_edit),
                                          ("Alignement (facultatif)", self.align_combo))):
            grid.addWidget(make_label(label, "head"), r, 0)
            grid.addWidget(wid, r, 1)
        grid.setColumnStretch(1, 1)
        lay.addLayout(grid)
        lay.addWidget(make_label("En Mode guidé, le nom est fixé à la création (Mode libre dans Options pour le "
                                 "changer ensuite).", "muted", wrap=True))
        # v49 : portrait et histoire (repris dans l'onglet « Histoire, Portrait », modifiables à tout moment)
        ident = QHBoxLayout()
        pcol = QVBoxLayout()
        self.portrait = QLabel("Aucun portrait")
        self.portrait.setProperty("role", "portrait")
        self.portrait.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.portrait.setFixedSize(180, 240)
        self.portrait_btn = QPushButton("[ Importer un portrait ]")
        self.portrait_btn.clicked.connect(self._on_import_portrait)
        self.portrait_clear = QPushButton("Retirer")
        self.portrait_clear.setProperty("role", "ghost")
        self.portrait_clear.clicked.connect(lambda: self.set_portrait(""))
        pcol.addWidget(self.portrait, 0, Qt.AlignmentFlag.AlignHCenter)
        pcol.addWidget(self.portrait_btn)
        pcol.addWidget(self.portrait_clear)
        pcol.addStretch(1)
        ident.addLayout(pcol)
        bcol = QVBoxLayout()
        bcol.addWidget(make_label("Passé du personnage (backstory)", "head"))
        self.story = QPlainTextEdit()
        self.story.setPlaceholderText("Origines, famille, événements marquants, motivations, secrets…")
        self.story.setMinimumHeight(220)
        self.story.textChanged.connect(lambda: self._set_identity("histoire", self.story.toPlainText()))
        bcol.addWidget(self.story, 1)
        ident.addLayout(bcol, 1)
        lay.addLayout(ident)
        self.remaining = make_label("", "", wrap=True)
        lay.addWidget(self.remaining)
        lay.addStretch(1)
        self.pages.addWidget(self._scroll(w))

    # ------------------------------------------------------------------ navigation
    def go(self, step: int) -> None:
        self.step = max(0, min(len(STEPS) - 1, step))
        self.pages.setCurrentIndex(self.step)
        self._refresh_step_help()
        self.refresh()

    def _refresh_step_help(self) -> None:
        from . import common as _common
        glossary = _common.GLOSSARY
        text = glossary.step_help.get(STEPS[self.step], "") if glossary and _common.BEGINNER() else ""
        self.step_help.setText(("💡 " + text) if text else "")
        self.step_help.setVisible(bool(text))

    def _on_step_clicked(self, row: int) -> None:
        if 0 <= row < len(STEPS) and row != self.step:
            self.go(row)

    def step_done(self) -> list[bool]:
        miss = self.engine.missing_choices()

        def none(pred) -> bool:
            return not any(pred(m) for m in miss)
        class_ok = none(lambda m: (m["onglet"], m["encart"]) in (("combat", "Style de combat"),
                                                                 ("classes", "Sous-classe"),
                                                                 ("classes", "Options de classe")))
        skills_ok = none(lambda m: (m["onglet"], m["encart"]) == ("caracteristiques", "Compétences")) and \
            not self.engine.skill_choice_errors()
        race_feat = self._feat_keys(self._race_feat())
        race_ok = bool(self.ch.race) and none(lambda m: m["onglet"] == "race" and m["encart"] != "Langues" or
                                              (m["onglet"], m["encart"]) == ("progression", "Emplacements débloqués"))
        race_ok = race_ok and not any(len(s["chosen"]) < s["total"] for s in self.engine.option_sets()
                                      if s["key"] in race_feat)
        bg_ok = none(lambda m: (m["onglet"], m["encart"]) == ("race", "Langues")) and not any(
            len(s["chosen"]) < s["total"] for s in self.engine.option_sets()
            if s["key"] in self._feat_keys(self.engine.origin_feat()))
        return [race_ok, bg_ok, class_ok, skills_ok,
                none(lambda m: m["onglet"] == "caracteristiques" and m["encart"] != "Compétences"),
                none(lambda m: m["onglet"] == "magie"),
                self.equip_mode == "paquetage" and not self.engine.uses_2024_equipment() or
                self.engine.cart_total(self.cart) <= self.budget(),
                bool(self.ch.nom.strip()) and bool(self.ch.joueur.strip()) and bool(self.ch.portrait)]

    def refresh(self) -> None:
        """Rafraîchit la page visible, les pastilles et le résumé."""
        refreshers = [self._refresh_race, self._refresh_background, self._refresh_class, self._refresh_skills,
                      self.abilities_panel.refresh, self._build_spells, self._refresh_equipment,
                      self._refresh_identity]
        refreshers[self.step]()
        self._refresh_step_list()
        self.prev_btn.setEnabled(self.step > 0)
        errors = self.engine.skill_choice_errors() if self.step == STEPS.index("Compétences") else []
        self.next_btn.setEnabled(self.step < len(STEPS) - 1 and not errors)   # v52 : compétences hors classe
        self.refresh_summary()

    # ------------------------------------------------------------------ v52 : choix de l'espèce et du don d'origine
    def _feat_keys(self, feat: str) -> set:
        """Clés des choix d'un don (Initié à la magie, Doué…) : libellés « Nom du don : … »."""
        if not feat:
            return set()
        return {s["key"] for s in self.engine.option_sets() if s["key"].startswith("don:")
                and s["label"].startswith(feat + " :")}

    def _race_slot(self) -> dict | None:
        return next((s for s in self.engine.asi_slots() if s.get("classe") == "Race"), None)   # Humain variant

    def _race_feat(self) -> str:
        slot = self._race_slot()
        return (self.ch.ameliorations.get(slot["id"]) or {}).get("don", "") if slot else ""

    def set_race_feat(self, name: str) -> None:
        slot = self._race_slot()
        if slot is None:
            return
        name = name.lstrip("✔⚠ ").strip()
        if name == NO_CHOICE or not name:
            self.ch.ameliorations.pop(slot["id"], None)
        else:
            self.ch.ameliorations[slot["id"]] = {"mode": "don", "don": name}
        self.host.changed()

    def pick_race(self, name: str) -> None:
        """v53 : carte d'espèce cliquée."""
        if name and name != self.ch.race:
            self.engine.change_race(name)
            self.host.changed()

    def pick_family(self, title: str) -> None:
        """v53 : carte de famille (Elfe, Nain…) : son espèce de base, ou la première variante ; variantes dessous."""
        from core.race_families import families
        members = next((m for t, m in families(self.engine.race_options()) if t == title), [title])
        if self.ch.race not in members:
            self.pick_race(members[0])
        else:
            self._refresh_race()

    def pick_variant(self, key: str) -> None:
        """v53 : variante cliquée — « race » ou « race|sous-race » (Haut-elfe, Elfe des bois…)."""
        race, _, subrace = key.partition("|")
        if race != self.ch.race:
            self.engine.change_race(race)
        if subrace != (self.ch.sous_race or ""):
            self.ch.sous_race = subrace
            self.engine.apply_race_languages()
            self.engine.apply_race_skills()
        self.host.changed()

    def pick_background(self, name: str) -> None:
        if name and name != self.ch.historique:
            self.ch.historique = name
            self.engine.apply_background()
            self.host.changed()

    def _refresh_race(self) -> None:
        from .card_picker import race_pixmap
        eng = self.engine
        from core.race_families import families
        groups = families(eng.race_options())
        def tip(r):
            return rich_tip(r, ((eng.db.races.get(r) or {}).get("description") or "")[:500])
        self.race_cards.set_items([(t, race_pixmap(m[0], 96), tip(m[0]) if len(m) == 1 else rich_tip(
            t, "Variantes : " + ", ".join(m))) for t, m in groups])
        current = next(((t, m) for t, m in groups if self.ch.race in m), None)
        self.race_cards.select(current[0] if current else "")
        rows = []                                         # variantes : sous-races puis espèces apparentées
        for r in (current[1] if current else []):
            subs = eng.db.subraces_of(r)
            if subs:
                rows += [("{}|{}".format(r, s["nom"]), s["nom"], race_pixmap(r, 72, s["nom"]),
                          rich_tip(s["nom"], s.get("description", "")[:500])) for s in subs]
            else:
                rows.append((r, r, race_pixmap(r, 72), tip(r)))
        show = len(rows) > 1
        self.variant_head.setVisible(show)
        self.variant_cards.setVisible(show)
        if show:
            self.variant_head.setText("Variante de {} — {}".format(current[0], "choisissez-en une"))
            self.variant_cards.set_items([(k, pix, tp) for k, _label, pix, tp in rows],
                                         labels={k: lab for k, lab, _p, _t in rows})
            self.variant_cards.select("{}|{}".format(self.ch.race, self.ch.sous_race) if self.ch.sous_race
                                      else self.ch.race)
        self.race_panel.refresh()
        eng = self.engine
        self.race_color_panel.refresh()
        slot = self._race_slot()
        for w in (self.race_feat_label, self.race_feat_combo):
            w.setVisible(slot is not None)
        if slot is not None:
            self.race_feat_label.setText("✦ " + slot["label"])
            feats = sorted(eng.feat_options(), key=lambda n: (eng.feat_status(n)[0] != "ok", n))
            labels = ["{} {}".format("✔" if eng.feat_status(n)[0] == "ok" else "⚠", n) for n in feats]
            cur = self._race_feat()
            fill_combo(self.race_feat_combo, [NO_CHOICE] + labels,
                       next((lab for lab, n in zip(labels, feats) if n == cur), NO_CHOICE),
                       {lab: rich_tip(n, (eng.db.feats.get(n) or {}).get("description", ""))
                        for lab, n in zip(labels, feats)})
        self.race_feat_panel.refresh()
        self.race_choices.setVisible(bool(self.race_color_panel.sets()) or slot is not None)

    def _refresh_background(self) -> None:
        from .card_picker import background_pixmap
        eng = self.engine
        self.bg_cards.set_items([(b, background_pixmap(b), "") for b in eng.background_options()])
        self.bg_cards.select(self.ch.historique)
        self.bg_panel.refresh()
        self.bg_feat_panel.refresh()
        self.bg_choices.setVisible(bool(self.bg_feat_panel.sets()))
        feat = self.engine.origin_feat()
        self.bg_choices.setTitle("Choix du don d'origine — {}".format(feat) if feat else "Choix du don d'origine")

    def _refresh_step_list(self) -> None:
        done = self.step_done()
        with blocked(self.step_list):
            self.step_list.clear()
            for i, name in enumerate(STEPS):
                self.step_list.addItem("{} {}. {}".format("✔" if done[i] else "○", i + 1, name))
            self.step_list.setCurrentRow(self.step)

    # ------------------------------------------------------------------ résumé dynamique
    def summary_html(self) -> str:
        eng, ch, t = self.engine, self.ch, theme.current()
        cls = ch.classes[0] if ch.classes else {}
        rows = [("Nom", ch.nom or "—"), ("Joueur", ch.joueur or "—"),
                ("Race", ch.race + (" — {}".format(ch.sous_race) if ch.sous_race else "")),
                ("Classe", "{} {}{}".format(cls.get("nom", ""), cls.get("niveau", 1),
                                            " — {}".format(cls["sous_classe"]) if cls.get("sous_classe") else "")),
                ("Historique", ch.historique or "—")]
        out = ["<h3 style='color:{}'>{}</h3><table cellpadding='2'>".format(t.accent_text, html.escape(
            ch.nom or "Nouveau personnage"))]
        out += ["<tr><td><b>{}</b></td><td>{}</td></tr>".format(html.escape(a), html.escape(b)) for a, b in rows]
        out.append("</table><p><b>Caractéristiques</b><br/>" + " · ".join(
            "{} {} ({})".format(R.ABBR[ab], eng.score(ab), R.fmt_bonus(eng.mod(ab))) for ab in ABILITIES) + "</p>")
        out.append("<p>PV {} · CA {} · Vitesse {} · Initiative {}</p>".format(
            eng.hp_max(), eng.armor_class()[0], eng.speed_text(), R.fmt_bonus(eng.initiative())))
        skills = sorted(n for n, s in ch.competences.items() if s.get("maitrise"))
        out.append("<p><b>Compétences</b> : {}</p>".format(html.escape(", ".join(skills)) or "—"))
        spells = [s["nom"] for lst in ch.sorts.values() for s in lst]
        racial = [r["nom"] + " [Sort Racial]" for r in eng.racial_spells() if r["debloque"]]
        if spells or racial:
            out.append("<p><b>Sorts</b> : {}</p>".format(html.escape(", ".join(spells + racial))))
        if self.engine.uses_2024_equipment():                     # v54 : options 2024
            self._valid_options()
            out.append("<p><b>Équipement</b> : classe ({}), historique ({}){}</p>".format(
                self.opt_class, self.opt_bg, " — {:g} po dépensés sur {} po".format(
                    self.engine.cart_total(self.cart), self.budget()) if self.cart else ""))
        elif self.equip_mode == "boutique":
            out.append("<p><b>Équipement</b> : boutique — {:g} po dépensés sur {} po</p>".format(
                self.engine.cart_total(self.cart), self.budget()))
        else:
            out.append("<p><b>Équipement</b> : paquetage de {}</p>".format(html.escape(cls.get("nom", ""))))
        miss = eng.missing_choices()
        if miss:
            out.append("<p style='color:{}'><b>○ Choix restants</b><br/>{}</p>".format(
                t.ornament, "<br/>".join(html.escape(m["message"]) for m in miss)))
        return "".join(out)

    def refresh_summary(self) -> None:
        self.summary.setHtml(self.summary_html())

    # ------------------------------------------------------------------ étape 3 : classe (v52 : après l'historique)
    def _on_class(self, name: str) -> None:
        if name and self.ch.classes and name != self.ch.classes[0]["nom"]:
            self.engine.change_class(0, name)
            self.class_gold = self.engine.starting_gold(name)["moyenne"]
            self.cart = {}
            self.opt_class, self.picks = "A", {}
            self.kit_options, self.kit_picks = {}, {}
            self.engine.__dict__["_sous_classe_visee"] = ""
        self.host.changed()

    def _refresh_class(self) -> None:
        eng, db = self.engine, self.engine.db
        cls = self.ch.classes[0]["nom"]
        tips = {n: rich_tip(n, "Dé de vie {} — sauvegardes : {}".format(
            db.start_info(n)["de_vie"], ", ".join(db.start_info(n)["sauvegardes"]))) for n in db.class_names()}
        fill_combo(self.class_combo, db.class_names(), cls, tips)
        from .card_picker import class_pixmap
        self.class_cards.set_items([(n, class_pixmap(n), tips.get(n, "")) for n in db.class_names()])
        self.class_cards.select(cls)
        self._fit_page(self.class_cards.parentWidget().layout())   # v53 : textes repliés sans chevauchement
        info = db.start_info(cls)
        self.class_info.setText("Dé de vie : {} — PV au niveau 1 : {} — Jets de sauvegarde : {}<br/>Armures : {} — "
                                "Armes : {}".format(info["de_vie"], eng.hp_max(), ", ".join(info["sauvegardes"]),
                                                    ", ".join(info["armures"]) or "aucune",
                                                    ", ".join(info["armes"]) or "aucune"))
        entry = self.ch.classes[0]
        self.guide.set_class(eng, cls, entry.get("sous_classe") or self.engine.__dict__.get("_sous_classe_visee", ""))
        clear_layout(self.choice_grid)
        self.options_panel.refresh()
        self.options_head.setVisible(bool(self.options_panel.sets()))
        row = 0
        if self.engine.subclass_level(cls) <= 1 and db.subclasses(cls):     # Clerc, Ensorceleur, Occultiste
            combo = QComboBox()
            subs = [s["nom"] for s in db.subclasses(cls)]
            fill_combo(combo, [NO_CHOICE] + subs, entry.get("sous_classe") or NO_CHOICE, tips=db.subclass_tips(cls))
            combo.activated.connect(lambda _=0, c=combo: self.set_subclass(c.currentText()))
            self.choice_grid.addWidget(make_label("◆ Sous-classe (niveau 1)", "head"), row, 0)
            self.choice_grid.addWidget(combo, row, 1)
            row += 1
        for slot in eng.fighting_style_slots():
            if not slot["debloque"]:
                continue
            combo = QComboBox()
            opts = eng.style_options(slot["id"])
            fill_combo(combo, [NO_CHOICE] + opts, self.ch.styles_combat.get(slot["id"]) or NO_CHOICE,
                       {o: rich_tip(o, db.style_description(cls, o)) for o in opts})   # v52 : texte au survol
            combo.activated.connect(lambda _=0, c=combo, sid=slot["id"]: self.set_style(sid, c.currentText()))
            self.choice_grid.addWidget(make_label("⚔ Style de combat", "head"), row, 0)
            self.choice_grid.addWidget(combo, row, 1)
            row += 1
        if self.engine.subclass_level(cls) > 1 and db.subclasses(cls):   # v49 : sous-classe VISÉE (aperçu)
            combo = QComboBox()
            subs = [s["nom"] for s in db.subclasses(cls)]
            target = self.engine.__dict__.get("_sous_classe_visee", "")
            fill_combo(combo, ["— aucune pour l'instant —"] + subs, target if target in subs else
                       "— aucune pour l'instant —")
            combo.activated.connect(lambda _=0, c=combo: self.set_target_subclass(c.currentText()))
            target_lab = make_label("◇ Sous-classe visée (niveau {})".format(self.engine.subclass_level(cls)),
                                    "muted")               # v54 : court — le libellé long élargissait la page
            target_lab.setToolTip("Adapte les recommandations de caractéristiques (⭐ principale, ✦ secondaire) ; "
                                  "la sous-classe se choisit au niveau requis.")
            combo.setToolTip(target_lab.toolTip())
            self.choice_grid.addWidget(target_lab, row, 0)
            self.choice_grid.addWidget(combo, row, 1)
            row += 1
        self.choice_grid.setColumnStretch(1, 1)
        chosen = [(s, self.ch.styles_combat.get(s["id"])) for s in eng.fighting_style_slots() if s["debloque"]]
        texts = ["<b>⚔ {}</b> : {}".format(html.escape(name), html.escape(db.style_description(cls, name)))
                 for _s, name in chosen if name]
        if not texts and chosen:
            texts = ["Choisissez un style de combat : survolez la liste pour lire chaque style. " + " · ".join(
                "<b>{}</b>".format(html.escape(o)) for o in eng.style_options(chosen[0][0]["id"]))]
        self.style_desc.setText("<br/>".join(texts))
        self.style_desc.setVisible(bool(texts))

    def _refresh_skills(self) -> None:
        """v52 : étape Compétences — erreurs (hors liste de classe, trop de cases) qui bloquent « Suivant »."""
        self.skills_panel.refresh()
        errors = self.engine.skill_choice_errors()
        self.skill_errors.setText("<br/>".join("⚠ " + html.escape(e) for e in errors) +
                                  ("<br/>Les compétences de l'historique ne comptent pas." if errors else ""))
        self.skill_errors.setVisible(bool(errors))

    def set_target_subclass(self, name: str) -> None:
        """Sous-classe visée (choisie plus tard, au niveau requis) : sert aux recommandations ⭐ / ✦."""
        cls = self.ch.classes[0]["nom"]
        subs = [s["nom"] for s in self.engine.db.subclasses(cls)]
        if name and name == self.engine.__dict__.get("_sous_classe_visee") and not self.guide.sub:
            name = ""                                     # second clic : fiche repliée, sous-classe visée effacée
        if self.engine.subclass_level(cls) <= 1 and name in subs:
            self.ch.classes[0]["sous_classe"] = name       # niveau 1 : c'est le vrai choix
        self.engine.__dict__["_sous_classe_visee"] = name if name in subs else ""
        self.host.changed()

    def set_subclass(self, name: str) -> None:
        self.ch.classes[0]["sous_classe"] = "" if name == NO_CHOICE else name
        self.host.changed()

    def set_style(self, sid: str, name: str) -> None:
        if name == NO_CHOICE:
            self.ch.styles_combat.pop(sid, None)
        else:
            self.ch.styles_combat[sid] = name
        self.host.changed()

    # ------------------------------------------------------------------ étape 5 : sorts
    def _build_spells(self) -> None:
        eng = self.engine
        lay = self.spells_lay
        clear_layout(lay)
        self.spell_widgets = {}
        cls = self.ch.classes[0]["nom"]
        plan = eng.level_spell_plan(eng, cls)
        if plan:
            lay.addWidget(make_label("Sorts de {} au niveau 1".format(cls), "head"))
            for kind, label in (("mineurs", "Tours de magie"), ("sorts", "Sorts de niveau 1")):
                quota = plan["mineurs"] if kind == "mineurs" else (plan["connus"] or plan["grimoire"] or
                                                                   plan["prepares"])
                if not quota or not quota[1]:
                    continue
                lay.addWidget(make_label("{} : {} / {}".format(label, quota[0], quota[1]), "head"))
                row = QHBoxLayout()
                avail, mine = QListWidget(), QListWidget()
                for lst in (avail, mine):
                    lst.setMinimumHeight(240)          # v53 : cartes de sorts
                opts = [sp for sp in eng.level_spell_options(eng, cls) if (sp["niveau"] == 0) == (kind == "mineurs")]
                owned = [eng.db.find_spell(s["nom"]) or {"nom": s["nom"], "niveau": 1}
                         for s in self.ch.sorts.get(cls, [])]
                owned = [sp for sp in owned if (sp.get("niveau", 1) == 0) == (kind == "mineurs")]
                from . import icons as IC                # v53 : cartes de sorts
                for lst, rows in ((avail, opts), (mine, owned)):
                    IC.card_grid(lst)
                    for sp in rows:
                        it = QListWidgetItem("{} ({})".format(sp["nom"], sp.get("ecole", "")))
                        it.setData(Qt.ItemDataRole.UserRole, sp["nom"])
                        IC.spell_card(it, eng.db, sp)
                        lst.addItem(it)
                avail.itemDoubleClicked.connect(lambda it, c=cls: self.learn(c, it.data(Qt.ItemDataRole.UserRole)))
                mine.itemDoubleClicked.connect(lambda it, c=cls: self.unlearn(c, it.data(Qt.ItemDataRole.UserRole)))
                for lst in (avail, mine):                 # v49 : clic simple = fiche détaillée
                    lst.itemClicked.connect(lambda it: self.inspect(it.data(Qt.ItemDataRole.UserRole)))
                verb = "Préparer" if eng.prepares_from_list(plan) and kind == "sorts" else "Apprendre le sort"
                learn_btn = QPushButton("✚ " + verb)
                learn_btn.clicked.connect(lambda _=False, a=avail, c=cls: self._learn_current(c, a))
                drop_btn = QPushButton("✖ Retirer")
                drop_btn.setProperty("role", "ghost")
                drop_btn.clicked.connect(lambda _=False, m=mine, c=cls: self._drop_current(c, m))
                c1, c2 = QVBoxLayout(), QVBoxLayout()
                c1.addWidget(make_label("Disponibles (clic : fiche ; double-clic ou bouton : {})".format(
                    verb.lower()), "muted"))
                c1.addWidget(avail)
                c1.addWidget(learn_btn)
                c2.addWidget(make_label("Choisis (double-clic ou bouton : retirer)", "muted"))
                c2.addWidget(mine)
                c2.addWidget(drop_btn)
                row.addLayout(c1, 3)
                row.addLayout(c2, 2)
                lay.addLayout(row)
                self.spell_widgets[kind] = (avail, mine)
            lay.addWidget(make_label("Fiche du sort", "head"))
            self.inspector = make_inspector()
            self.inspector.setHtml(spell_card_html(eng.db.find_spell(self.inspected) if self.inspected else None))
            lay.addWidget(self.inspector)
        else:
            lay.addWidget(make_label("{} ne lance pas de sorts au niveau 1.".format(cls), "muted", wrap=True))
        # magie raciale (toutes classes)
        slots = eng.racial_choice_slots()
        racial = eng.racial_spells()
        if slots or racial:
            lay.addWidget(make_label("✦ Magie raciale — [Sort Racial] (disponible quelle que soit la classe)", "head"))
        for s in slots:
            combo = QComboBox()
            opts = eng.racial_choice_options(s["cle"])
            fill_combo(combo, [NO_CHOICE] + [o["nom"] for o in opts], s["choix"] or NO_CHOICE,
                       {o["nom"]: rich_tip(o["nom"], o.get("description", "")) for o in opts})
            combo.activated.connect(lambda _=0, c=combo, k=s["cle"]: self.set_racial(k, c.currentText()))
            r = QHBoxLayout()
            r.addWidget(make_label("{} — sort mineur de la liste du {} :".format(s["source"], s["liste"].lower())))
            r.addWidget(combo, 1)
            lay.addLayout(r)
        for r in racial:
            lay.addWidget(make_label("{} {} [Sort Racial] — {}{} ({})".format(
                "✦" if r["debloque"] else "🔒", r["nom"], r["usage"], "" if r["debloque"] else
                " — à partir du niveau {}".format(r["niveau_requis"]), r["source"]), "", wrap=True))
        # v52 : manifestations occultes du niveau 1 (Occultiste 2024)
        total = eng.manifestation_slots()["total"]
        if total:
            lay.addWidget(make_label("✦ Manifestations occultes — {} / {}".format(len(self.ch.manifestations), total),
                                     "head"))
            for i in range(total):
                cur = self.ch.manifestations[i] if i < len(self.ch.manifestations) else ""
                opts = [m["nom"] for m in eng.level_invocation_options(eng)]
                names = ([cur] if cur else []) + [n for n in opts if n != cur]
                combo = QComboBox()
                fill_combo(combo, [NO_CHOICE] + names, cur or NO_CHOICE,
                           {n: rich_tip(n, (eng.db.manifestations.get(n) or {}).get("description", ""))
                            for n in names})
                combo.activated.connect(lambda _=0, idx=i, c=combo: self.set_manifestation(idx, c.currentText()))
                lay.addWidget(combo)
        if not plan and not slots and not racial and not total:
            lay.addWidget(make_label("Aucun sort à choisir : passez à l'étape suivante.", "muted"))
        lay.addStretch(1)
        self._fit_page(lay)                              # v53 : la page défilante suit la hauteur des cartes

    @staticmethod
    def _fit_page(lay) -> None:
        """Hauteur minimale de la page = celle de son contenu, calculée une fois les widgets en place."""
        def fit() -> None:
            try:
                lay.activate()
                lay.parentWidget().setMinimumHeight(lay.totalMinimumSize().height())
            except (AttributeError, TypeError, RuntimeError):
                pass
        try:
            from PyQt6.QtCore import QTimer
            QTimer.singleShot(0, fit)
        except (AttributeError, TypeError):
            pass

    def set_manifestation(self, index: int, name: str) -> None:
        """v52 : manifestation occulte choisie à la création (une seule fois chacune)."""
        cur = list(self.ch.manifestations)
        while len(cur) <= index:
            cur.append("")
        cur[index] = "" if name == NO_CHOICE else name
        seen = []
        for x in cur:
            if x and x not in seen:
                seen.append(x)
        self.ch.manifestations = seen
        self.host.changed()

    def inspect(self, name: str) -> str:
        """Clic simple : fiche détaillée du sort (école, incantation, portée, composantes, durée, texte)."""
        self.inspected = name or ""
        text = spell_card_html(self.engine.db.find_spell(name) if name else None)
        if self.inspector is not None:
            self.inspector.setHtml(text)
        return text

    def _learn_current(self, cls: str, lst) -> bool:
        it = lst.currentItem()
        name = it.data(Qt.ItemDataRole.UserRole) if it is not None else self.inspected
        return bool(name) and self.learn(cls, name)

    def _drop_current(self, cls: str, lst) -> None:
        it = lst.currentItem()
        if it is not None:
            self.unlearn(cls, it.data(Qt.ItemDataRole.UserRole))

    def learn(self, cls: str, name: str) -> bool:
        ok = self.engine.level_learn_spell(self.engine, cls, name)
        self.host.changed()
        return ok

    def unlearn(self, cls: str, name: str) -> None:
        self.ch.sorts[cls] = [s for s in self.ch.sorts.get(cls, []) if s["nom"] != name or s.get("accorde")]
        self.host.changed()

    def set_racial(self, key: str, name: str) -> None:
        self.engine.set_racial_choice(key, "" if name == NO_CHOICE else name)
        self.host.changed()

    # ------------------------------------------------------------------ étape 6 : équipement
    def budget(self) -> int:
        if self.engine.uses_2024_equipment():                     # v54 : montants fixes des options 2024
            self._valid_options()
            return self.engine.starting_gold_2024(self.opt_class, self.opt_bg)
        return int(self.class_gold) + self.engine.background_gold()

    def _valid_options(self) -> None:
        """Options 2024 retenues existantes (la classe ou l'historique a pu changer)."""
        for attr, kind in (("opt_class", "classe"), ("opt_bg", "historique")):
            opts = self.engine.starting_options_2024(kind)
            if opts and getattr(self, attr) not in opts:
                setattr(self, attr, next(iter(opts)))

    def set_option(self, kind: str, letter: str) -> None:
        """v54 : option d'équipement 2024 de la classe ou de l'historique."""
        setattr(self, "opt_class" if kind == "classe" else "opt_bg", letter)
        self._trim_cart()
        self.refresh()

    def _set_option(self, kind: str) -> None:
        combo = self.opt_class_combo if kind == "classe" else self.opt_bg_combo
        letter = combo.currentData() if hasattr(combo, "currentData") else None
        if not letter:
            letter = (combo.currentText() or "(A)")[1:2]
        self.set_option(kind, letter)

    def set_kit_option(self, line: int, option: int) -> None:
        """v54 : option (a) / (b) / (c) d'une ligne du paquetage 2014."""
        self.kit_options[line] = option
        self.refresh()

    def set_kit_pick(self, key: str, name: str) -> None:
        self.kit_picks[key] = name
        self.refresh()

    def _refresh_kit_lines(self) -> None:
        eng = self.engine
        clear_layout(self.kit_lay)
        r = 0
        for i, line in enumerate(eng.kit_lines()):
            j = self.kit_options.get(i, 0)
            if len(line["options"]) > 1:
                combo = QComboBox()
                combo.addItems(line["options"])
                combo.setCurrentIndex(j if 0 <= j < len(line["options"]) else 0)
                combo.activated.connect(lambda idx, n=i: self.set_kit_option(n, idx))
                self.kit_lay.addWidget(make_label("Choix {}".format(i + 1), "head"), r, 0)
                self.kit_lay.addWidget(combo, r, 1)
                r += 1
            gens = line["generiques"][j] if 0 <= j < len(line["generiques"]) else []
            for key, kind, label in gens:
                opts = eng.kit_generic_options(kind)
                if not opts:
                    continue
                combo = QComboBox()
                combo.addItems(opts)
                from core.creation import KIT_GENERIC_DEFAULT
                cur = self.kit_picks.get(key) or eng.resolve_item(KIT_GENERIC_DEFAULT[kind])
                if cur in opts:
                    combo.setCurrentIndex(opts.index(cur))
                combo.activated.connect(lambda _=0, k=key, c=combo: self.set_kit_pick(k, c.currentText()))
                self.kit_lay.addWidget(make_label("  " + label[:1].upper() + label[1:], "muted"), r, 0)
                self.kit_lay.addWidget(combo, r, 1)
                r += 1
        self.kit_lay.setColumnStretch(1, 1)

    def set_pick(self, key: str, name: str) -> None:
        self.picks[key] = name
        self.refresh_summary()

    def _refresh_equipment_2024(self) -> None:
        eng = self.engine
        self._valid_options()
        for combo, kind, cur in ((self.opt_class_combo, "classe", self.opt_class),
                                 (self.opt_bg_combo, "historique", self.opt_bg)):
            opts = eng.starting_options_2024(kind)
            labels = [eng.starting_option_label(kind, k) for k in opts]
            with blocked(combo):
                combo.clear()
                for k, lab in zip(opts, labels):
                    combo.addItem(lab, k)
                if cur in opts:
                    combo.setCurrentIndex(list(opts).index(cur))
            combo.setEnabled(bool(opts))
        clear_layout(self.picks_lay)
        for r, slot in enumerate(eng.starting_choice_slots(self.opt_class, self.opt_bg)):
            combo = QComboBox()
            combo.addItems(slot["options"])
            cur = self.picks.get(slot["cle"]) or slot["options"][0]
            self.picks.setdefault(slot["cle"], cur)
            if cur in slot["options"]:
                combo.setCurrentIndex(slot["options"].index(cur))
            combo.activated.connect(lambda _=0, k=slot["cle"], c=combo: self.set_pick(k, c.currentText()))
            self.picks_lay.addWidget(make_label(slot["label"], "head", wrap=True), r, 0)
            self.picks_lay.addWidget(combo, r, 1)
        self.gold_label.setText("Or des options choisies : {} po".format(self.budget()))

    def set_equip_mode(self, mode: str) -> None:
        self.equip_mode = mode
        self.refresh()

    def roll_gold(self, rng=None) -> int:
        self.class_gold = self.engine.roll_starting_gold(rng=rng)
        self._trim_cart()
        self.refresh()
        return self.class_gold

    def average_gold(self) -> None:
        self.class_gold = self.engine.starting_gold()["moyenne"]
        self._trim_cart()
        self.refresh()

    def _trim_cart(self) -> None:
        """Budget réduit (nouveau jet) : on retire des achats jusqu'à rentrer dans le budget."""
        while self.cart and self.engine.cart_total(self.cart) > self.budget():
            last = list(self.cart)[-1]
            self.unbuy(last, refresh=False)

    def buy(self, name: str) -> bool:
        price = next((i["prix"] for i in self.engine.shop_items() if i["nom"] == name), None)
        if price is None:
            return False
        if self.engine.cart_total(self.cart) + price > self.budget() + 1e-6:
            self.win.statusBar().showMessage("Budget insuffisant pour {} ({:g} po).".format(name, price), 6000)
            return False
        self.cart[name] = self.cart.get(name, 0) + 1
        self.refresh()
        return True

    def unbuy(self, name: str, refresh: bool = True) -> None:
        if name in self.cart:
            self.cart[name] -= 1
            if self.cart[name] <= 0:
                del self.cart[name]
        if refresh:
            self.refresh()

    def _fill_shop(self) -> None:
        cat = self.shop_cat.currentText()
        items = self.engine.shop_items("" if cat == ALL_CATS else cat, self.shop_search.text())
        left = self.budget() - self.engine.cart_total(self.cart)
        with blocked(self.shop_list):
            self.shop_list.clear()
            for i in items:
                it = QListWidgetItem("{} — {} ({})".format(i["nom"], i["prix_txt"], i["categorie"]))
                it.setData(Qt.ItemDataRole.UserRole, i["nom"])
                it.setToolTip(rich_tip(i["nom"], "{} — {}".format(i["description"], i["poids_txt"])))
                if i["prix"] > left + 1e-6:
                    it.setForeground(QBrush(QColor(theme.current().locked)))
                self.shop_list.addItem(it)

    def _refresh_equipment(self) -> None:
        eng = self.engine
        is24 = eng.uses_2024_equipment()
        for wdg in (self.kit_btn, self.shop_btn, self.bg_items_label, self.roll_gold_btn, self.avg_gold_btn):
            wdg.setVisible(not is24)
        self.eq24_box.setVisible(is24)
        if is24:
            self.kit_label.setVisible(False)
            self.kit_box.setVisible(False)
            self.shop_box.setVisible(True)
            self._refresh_equipment_2024()
            self._refresh_cart()
            return
        with blocked(self.kit_btn, self.shop_btn):
            self.kit_btn.setChecked(self.equip_mode == "paquetage")
            self.shop_btn.setChecked(self.equip_mode == "boutique")
        bg_items = eng.background_items()
        self.bg_items_label.setText("<b>Équipement de l'historique ({}) — offert :</b> {} ; or : {} po".format(
            html.escape(self.ch.historique), html.escape(", ".join("{} ×{}".format(n, q) if q > 1 else n
                                                                     for q, n in bg_items)) or "—",
            eng.background_gold()))
        kit = eng.class_kit(options=self.kit_options, picks=self.kit_picks)
        self.kit_box.setVisible(self.equip_mode == "paquetage")
        if self.equip_mode == "paquetage":
            self._refresh_kit_lines()
        self.kit_label.setVisible(self.equip_mode == "paquetage")
        self.kit_label.setText("<b>Paquetage de {} :</b> {}<br/><i>Armure, bouclier et armes sont équipés "
                               "automatiquement.</i>".format(html.escape(self.ch.classes[0]["nom"]), html.escape(
                                   ", ".join("{} ×{}".format(n, q) if q > 1 else n for q, n in kit)) or "—"))
        self.shop_box.setVisible(self.equip_mode == "boutique")
        g = eng.starting_gold()
        self.gold_label.setText("Or de départ — {} : {} po (moyenne {} po) + historique {} po = budget {} po".format(
            g["formule"], self.class_gold, g["moyenne"], eng.background_gold(), self.budget()))
        self._refresh_cart()

    def _refresh_cart(self) -> None:
        eng = self.engine
        self._fill_shop()
        with blocked(self.cart_list):
            self.cart_list.clear()
            prices = {i["nom"]: i["prix"] for i in eng.shop_items()}
            for n, q in self.cart.items():
                it = QListWidgetItem("{} ×{} — {:g} po".format(n, q, prices.get(n, 0) * q))
                it.setData(Qt.ItemDataRole.UserRole, n)
                self.cart_list.addItem(it)
        spent = eng.cart_total(self.cart)
        self.budget_label.setText("Dépensé : {:g} po — reste {:g} po (versé dans la bourse)".format(
            spent, self.budget() - spent))

    # ------------------------------------------------------------------ étape 7 : identité
    def _set_identity(self, attr: str, value: str) -> None:
        setattr(self.ch, attr, value)
        self.refresh_summary()
        self._refresh_step_list()                         # v52 : coche de l'étape Identité tout de suite

    def _on_import_portrait(self) -> bool:
        from .rp_tab import IMAGE_FILTER
        path, _ = QFileDialog.getOpenFileName(self, "Importer un portrait", self.host._start_dir(), IMAGE_FILTER)
        return self.import_portrait(path) if isinstance(path, str) and path else False

    def import_portrait(self, path: str) -> bool:
        """Image réduite et encodée comme dans l'onglet Histoire, Portrait (même cadre 3:4)."""
        from .rp_tab import image_to_b64
        try:
            data = image_to_b64(path)
        except (OSError, ValueError) as exc:
            self.win.statusBar().showMessage("Portrait illisible : {}".format(exc), 8000)
            return False
        if not data:
            return False
        self.set_portrait(data)
        return True

    def set_portrait(self, data: str) -> None:
        self.ch.portrait = data or ""
        self._show_portrait()
        self.refresh_summary()
        self._refresh_step_list()

    def _show_portrait(self) -> None:
        from PyQt6.QtGui import QPixmap
        from .rp_tab import b64_to_pixmap
        pix = b64_to_pixmap(self.ch.portrait) if self.ch.portrait else None
        if pix is None or pix.isNull() is True:
            self.portrait.setPixmap(QPixmap())
            self.portrait.setText("Aucun portrait")
        else:
            self.portrait.setText("")
            self.portrait.setPixmap(pix.scaled(172, 232, Qt.AspectRatioMode.KeepAspectRatio,
                                               Qt.TransformationMode.SmoothTransformation))
        self.portrait_clear.setEnabled(bool(self.ch.portrait))

    def _refresh_identity(self) -> None:
        with blocked(self.story):
            if self.story.toPlainText() != self.ch.histoire:
                self.story.setPlainText(self.ch.histoire)
        self._show_portrait()
        with blocked(self.name_edit, self.player_edit, self.align_combo):
            if self.name_edit.text() != self.ch.nom:
                self.name_edit.setText(self.ch.nom)
            if self.player_edit.text() != self.ch.joueur:
                self.player_edit.setText(self.ch.joueur)
            fill_combo(self.align_combo, R.ALIGNMENTS, self.ch.alignement)
        miss = self.engine.missing_choices()
        t = theme.current()
        self.remaining.setText("<p style='color:{}'><b>○ Choix encore ouverts</b> (vous pourrez les faire sur la fiche, "
                               "pastilles ○) :<br/>{}</p>".format(t.ornament, "<br/>".join(
                                   html.escape(m["message"]) for m in miss)) if miss else
                               "<p style='color:{}'>✔ Tous les choix du niveau 1 sont faits.</p>".format(t.good))

    # ------------------------------------------------------------------ validation
    def finalize(self) -> dict:
        """Applique l'équipement (paquetage ou boutique) sur la copie ; renvoie le résumé de l'équipement."""
        if not self.ch.nom.strip():
            self.ch.nom = "Sans nom"
        if self.engine.uses_2024_equipment():                     # v54 : options 2024 + boutique
            self._valid_options()
            res = self.engine.apply_starting_equipment_2024(self.opt_class, self.opt_bg, self.cart, self.picks)
        else:
            res = self.engine.apply_starting_equipment(self.equip_mode, self.class_gold, self.cart,
                                                       self.kit_options, self.kit_picks)
        self.ch.pv_actuels = self.engine.hp_max()
        return res

    INCOMPLETE_TITLE = "Création de personnage incomplète"
    INCOMPLETE_TEXT = ("Il semble que certains choix essentiels (compétences, équipements ou sorts) n'aient pas encore "
                       "été finalisés. Souhaitez-vous tout de même générer ce personnage en l'état ? (Vous pourrez "
                       "ajuster les détails ultérieurement via le Mode Libre si nécessaire).")

    def incomplete_items(self) -> list[str]:
        """Choix essentiels encore ouverts (compétences, sorts, caractéristiques, langues…) et équipement."""
        items = [m["message"] for m in self.engine.missing_choices()]
        if self.equip_mode == "boutique" and not self.cart and not self.engine.uses_2024_equipment():
            items.append("Équipement : aucun achat dans la boutique")
        if not self.ch.nom.strip():
            items.append("Identité : nom du personnage")
        return items

    def first_incomplete_step(self) -> int:
        done = self.step_done()
        return next((i for i, ok in enumerate(done) if not ok), self.step)

    def confirm_incomplete(self) -> bool:
        """v50 : modale « Création de personnage incomplète » — True = « Valider malgré tout »."""
        from .dialogs import ask_yes_no
        items = self.incomplete_items()
        if not items:
            return True
        return ask_yes_no(self, self.INCOMPLETE_TITLE, self.INCOMPLETE_TEXT + "\n\nÀ finaliser :\n• " +
                          "\n• ".join(items[:12]), yes="Valider malgré tout", no="Poursuivre la création",
                          default_no=True)

    def _on_create(self) -> None:
        if not self.confirm_incomplete():                 # « Poursuivre la création » : retour à l'étape incomplète
            self.go(self.first_incomplete_step())
            return
        try:
            self.result_equipment = self.finalize()
        except ValueError as exc:
            self.win.statusBar().showMessage(str(exc), 8000)
            self.go(5)
            return
        self.accept()


def run_creation(win) -> bool:
    """Ouvre l'assistant ; « Créer le personnage » remplace la fiche (non enregistrée : à sauvegarder).
    v54 : si la fenêtre principale est encore cachée (premier lancement), le choix d'édition et l'assistant
    s'ouvrent seuls (fenêtres indépendantes, bouton dans la barre des tâches), sans voile flou."""
    from .rules_dialog import ask_edition
    standalone = not _visible(win)
    edition = ask_edition(win, None) if standalone else ask_edition(win)   # v52 : 2014 ou 2024
    if edition is None:
        return False
    backdrop = None if standalone else BlurBackdrop(win)
    dialog = CreationWizard(win, edition)
    if standalone:
        try:                                               # sans parent visible : fenêtre de premier plan
            dialog.setParent(None, dialog.windowFlags())
        except Exception:
            pass
    try:
        ok = dialog.exec() == 1
    finally:
        if backdrop is not None:
            backdrop.dispose()
    if not ok:
        return False
    apply_creation(win, dialog)
    return True


def _visible(win) -> bool:
    try:
        return bool(win.isVisible())
    except Exception:
        return True


def apply_creation(win, dialog: "CreationWizard") -> None:
    win.engine = dialog.engine
    if hasattr(win, "reset_history"):                  # v52 : nouvelle fiche, historique neuf
        win.reset_history()
    win.path, win._dirty = None, True
    win.refresh_all()
    if hasattr(win, "schedule_autosave"):
        win.schedule_autosave()
    win.statusBar().showMessage("{} créé : {} {} — pensez à le sauvegarder (Fichier > Sauvegarder).".format(
        win.engine.ch.nom, win.engine.ch.race, win.engine.ch.classes[0]["nom"]), 10000)
