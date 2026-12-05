"""Onglet « Inventaire & Notes » : équipement (catalogue Equipement/Armes/Armures/Outils), paquetages, charge, outils."""
from __future__ import annotations

from PyQt6.QtCore import Qt, QTimer
from PyQt6.QtWidgets import (QAbstractItemView, QCheckBox, QComboBox, QGridLayout, QGroupBox, QHBoxLayout, QLineEdit,
                             QListWidget, QListWidgetItem, QPlainTextEdit, QPushButton, QSpinBox, QTableWidget,
                             QTabWidget, QVBoxLayout, QWidget, QProgressBar)

from core import rules as R
from core.rules import ABILITIES, norm
from . import theme
from core import weapon_actions as WA
from .game_widgets import ActionChip, clear_layout, use_consumable
from .magic_items_panel import MagicItemsPanel
from .common import CENTER, BaseTab, blocked, cell, fill_combo, indicator_qss, make_label, no_truncate, rich_tip, style_table

ALL_CATEGORIES = "Toutes catégories"
CATEGORIES = [ALL_CATEGORIES, "Équipement", "Vêtements", "Paquetage", "Arme", "Armure", "Bouclier", "Outil"]


class InventoryTab(BaseTab):
    def __init__(self, win):
        super().__init__(win)
        outer = QVBoxLayout(self)
        # Deux sous-onglets : « Équipement » (objets courants, outils, notes) et « Équipement & objets magiques »
        self.sub = QTabWidget()
        outer.addWidget(self.sub)
        page = QWidget()
        root = QHBoxLayout(page)
        # v31 : mannequin d'équipement à gauche (silhouette + 12 cases), le sac et la charge à droite
        from .paperdoll import PaperdollPanel
        self.paperdoll = PaperdollPanel(win)
        root.addWidget(self.paperdoll, 2)
        self.magic_items = MagicItemsPanel(win)
        # v50 : page défilante — rien n'est masqué en fenêtre réduite (case « Sac sans fond » comprise)
        from PyQt6.QtWidgets import QFrame, QScrollArea
        page_scroll = QScrollArea()
        page_scroll.setWidgetResizable(True)
        page_scroll.setFrameShape(QFrame.Shape.NoFrame)
        page.setMinimumSize(1000, 620)
        page_scroll.setWidget(page)
        self.sub.addTab(page_scroll, "🎒 Équipement")
        self.sub.addTab(self.magic_items, "✦ Objets magiques (catalogue)")   # v53 : chercheur ; l'objet va au sac

        # =============================== colonne gauche : inventaire
        left = QVBoxLayout()
        add = QGroupBox("Ajouter un objet")
        ag = QGridLayout(add)
        self.category = QComboBox()
        self.category.addItems(CATEGORIES)
        self.search = QLineEdit()
        self.search.setPlaceholderText("Rechercher…")
        self.item_combo = QComboBox()
        self.qty = QSpinBox()
        self.qty.setRange(1, 999)
        self.add_btn = QPushButton("Ajouter")
        self.pack_btn = QPushButton("Développer le paquetage")
        self.item_info = make_label("", "muted", wrap=True)
        ag.addWidget(make_label("Catégorie"), 0, 0)
        ag.addWidget(self.category, 0, 1)
        ag.addWidget(self.search, 0, 2, 1, 2)
        ag.addWidget(make_label("Objet"), 1, 0)
        ag.addWidget(self.item_combo, 1, 1, 1, 3)
        ag.addWidget(make_label("Quantité"), 2, 0)
        ag.addWidget(self.qty, 2, 1)
        ag.addWidget(self.add_btn, 2, 2)
        ag.addWidget(self.pack_btn, 2, 3)
        ag.addWidget(self.item_info, 3, 0, 1, 4)
        ag.setColumnStretch(1, 1)
        # v53 : l'ajout d'objets passe par la fenêtre « Catalogue » (recherche, catégories, paquetages)
        from PyQt6.QtWidgets import QDialog as _QDialog
        self.catalog_dialog = _QDialog(self)
        self.catalog_dialog.setWindowTitle("🛒 Catalogue d'équipement")
        QVBoxLayout(self.catalog_dialog).addWidget(add)
        self.catalog_dialog.resize(640, 260)
        self.catalog_btn = QPushButton("🛒 Catalogue")
        self.catalog_btn.setToolTip(rich_tip("Catalogue d'équipement", "Ajouter un objet courant, une arme, une armure, "
                                             "un outil ou un paquetage au sac."))
        self.catalog_btn.clicked.connect(self.catalog_dialog.show)
        self.magic_btn = QPushButton("✦ Magiques")
        self.magic_btn.setToolTip(rich_tip("Objets magiques", "Ouvre le sous-onglet « Objets magiques » : cherchez "
                                           "un objet officiel ou créez-en un sur mesure ; il arrive ici, dans le sac."))
        self.magic_btn.clicked.connect(lambda: self.sub.setCurrentIndex(1))
        self.infuse_btn = QPushButton("✨ Infusions")   # v53 : toutes les fiches
        self.infuse_btn.setToolTip(rich_tip("Infusions d'objet", "Appliquer ou retirer une infusion d'artificier sur "
                                            "un objet ordinaire de l'inventaire (bonus appliqués selon le niveau de "
                                            "l'artificier), ou ajouter un élixir expérimental reçu d'un Alchimiste."))
        self.infuse_btn.clicked.connect(self._on_infusions)
        cat_row = QHBoxLayout()
        cat_row.addWidget(self.catalog_btn)
        cat_row.addWidget(self.magic_btn)
        cat_row.addWidget(self.infuse_btn)
        no_truncate(self.catalog_btn, self.magic_btn, self.infuse_btn)
        left.addLayout(cat_row)

        inv = QGroupBox("Équipement porté")
        il = QVBoxLayout(inv)
        # ---- encombrement : jauge, seuils, alerte et « Sac sans fond »
        enc_row = QVBoxLayout()                          # v50 : charge et « Sac sans fond » sur deux lignes
        self.weight = make_label("", "head", wrap=True)
        self.bag = QCheckBox("🎒 Possède un Sac sans fond")
        self.bag.setMinimumHeight(30)
        self.bag.setToolTip(rich_tip("Sac sans fond", "Cochée, la limite de charge est ignorée : aucune alerte de "
                                     "surcharge n'est affichée."))
        enc_row.addWidget(self.weight)
        enc_row.addWidget(self.bag)
        il.addLayout(enc_row)
        self.weight_bar = QProgressBar()
        self.weight_bar.setTextVisible(False)
        self.weight_bar.setFixedHeight(14)
        il.addWidget(self.weight_bar)
        self.weight_warn = make_label("", "muted", wrap=True)
        il.addWidget(self.weight_warn)
        self.table = QTableWidget(0, 4)
        self.table.setHorizontalHeaderLabels(["Objet", "Qté", "Poids", "Catégorie"])
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        style_table(self.table, stretch_col=0)
        il.addWidget(self.table)
        self.table.setVisible(False)                      # v53 : modèle caché ; affichage en tuiles
        from .inventory_grid import FAMILIES, FAMILY_TIPS, InventoryGrid
        filt = QVBoxLayout()                              # v53 : filtres du sac (deux rangées) + recherche
        filt.setSpacing(4)
        filt_rows = [QHBoxLayout(), QHBoxLayout(), QHBoxLayout()]   # v54 : trois rangées, rien de rogné en 1366
        for row in filt_rows:
            row.setSpacing(4)
            filt.addLayout(row)
        self.bag_filter = "tout"
        self.bag_filter_btns = {}
        for n, (key, label) in enumerate(FAMILIES):
            b = QPushButton(label)
            b.setCheckable(True)
            b.setProperty("role", "toggle")
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            b.setToolTip(FAMILY_TIPS[key])
            b.clicked.connect(lambda _=False, k=key: self._on_bag_filter(k))
            filt_rows[min(n // 3, 2)].addWidget(b, 1)
            self.bag_filter_btns[key] = b
        no_truncate(*self.bag_filter_btns.values())
        il.addLayout(filt)
        self.bag_search = QLineEdit()
        self.bag_search.setPlaceholderText("🔍 Chercher dans le sac…")
        self.bag_search.setClearButtonEnabled(True)
        self.bag_search.textChanged.connect(lambda _="": self._refresh_grid())
        il.addWidget(self.bag_search)
        self.grid = InventoryGrid(self)
        il.addWidget(self.grid, 1)
        hint = make_label("Glisser : équiper · double-clic : utiliser · clic droit : menu", "muted", wrap=True)
        hint.setToolTip("Glissez une tuile sur une case du mannequin pour l'équiper (et une case vers le sac pour la "
                        "vider) ; double-clic : utiliser ou équiper ; clic droit : menu.")
        il.addWidget(hint)
        self.del_btn = QPushButton("Retirer la ligne")
        self.bg_btn = QPushButton("📜 Historique")
        self.bg_btn.setToolTip(rich_tip("Équipement de l'historique", "Ajoute au sac l'équipement de départ de "
                                        "votre historique."))
        self.use_btn = QPushButton("🧪 Utiliser / boire")
        self.use_btn.setToolTip(rich_tip("Utiliser un consommable", "Boit la potion (ou applique l'huile, "
                                         "l'antitoxine…) sélectionnée : son effet officiel s'applique aussitôt "
                                         "(soins, état actif dans l'onglet Combat, purge du poison…) et la quantité "
                                         "diminue de 1."))
        self.equip_btn = QPushButton("✨ (Dés)équiper")
        self.equip_btn.setToolTip(rich_tip("Objet magique", "Équipe l'objet magique sélectionné dans sa case du "
                                           "mannequin (arme : main principale ou distance, armure, bouclier : main "
                                           "secondaire, anneau, cape…) ou le retire. Le bonus +X s'applique dès que "
                                           "l'objet est équipé (et harmonisé s'il l'exige)."))
        self.equip_btn.clicked.connect(self._on_equip_magic)
        grid_btns = QGridLayout()                         # v53 : deux rangées, libellés jamais tronqués
        for k, b in enumerate((self.use_btn, self.equip_btn, self.del_btn, self.bg_btn)):
            grid_btns.addWidget(b, k // 2, k % 2)
        no_truncate(self.use_btn, self.equip_btn, self.del_btn, self.bg_btn, self.pack_btn)
        il.addLayout(grid_btns)
        left.addWidget(inv, 1)
        root.addLayout(left, 3)

        # =============================== colonne droite : outils, richesse, notes
        right = QVBoxLayout()
        wbox = QGroupBox("Armes équipées — réglages")
        wbox.setToolTip("Bonus magique, maîtrise, munition et compétences d'arme des armes équipées.")
        self.weapons_grid = QGridLayout(wbox)
        self._weapons_key = None
        right.addWidget(wbox)
        # v53 : infusions de l'artificier (ses objets + celles posées chez un allié, saisies à la main)
        self.inf_box = QGroupBox("Infusions en cours")
        ifl = QVBoxLayout(self.inf_box)
        self.inf_list = QListWidget()
        self.inf_list.setMaximumHeight(120)
        ifl.addWidget(self.inf_list)
        self.inf_warn = make_label("", "warn", wrap=True)
        ifl.addWidget(self.inf_warn)
        irow = QHBoxLayout()
        self.inf_ally_btn = QPushButton("＋ Chez un allié…")
        self.inf_ally_btn.setToolTip(rich_tip("Infusion chez un allié", "Noter une infusion posée sur l'objet d'un "
                                              "autre personnage (texte libre, aucun lien avec sa fiche)."))
        self.inf_del_btn = QPushButton("✖ Retirer")
        self.inf_old_btn = QPushButton("Retirer la plus ancienne")
        self.inf_old_btn.setProperty("role", "danger")
        for b in (self.inf_ally_btn, self.inf_del_btn, self.inf_old_btn):
            irow.addWidget(b)
        irow.addStretch(1)
        ifl.addLayout(irow)
        self.inf_ally_btn.clicked.connect(self._on_ally_infusion)
        self.inf_del_btn.clicked.connect(self._on_del_infusion)
        self.inf_old_btn.clicked.connect(self._on_del_oldest_infusion)
        right.addWidget(self.inf_box)
        tools = QGroupBox("Maîtrises d'outils")
        tl = QVBoxLayout(tools)
        row = QHBoxLayout()
        self.tool_combo = QComboBox()
        self.tool_add = QPushButton("Ajouter")
        self.tool_del = QPushButton("Retirer")
        row.addWidget(self.tool_combo, 1)
        row.addWidget(self.tool_add)
        row.addWidget(self.tool_del)
        tl.addLayout(row)
        self.tool_bg = make_label("", "muted", wrap=True)
        tl.addWidget(self.tool_bg)
        self.tool_list = QListWidget()
        self.tool_list.setMouseTracking(True)
        tl.addWidget(self.tool_list)
        right.addWidget(tools, 3)

        money = QGroupBox("Richesse")
        ml = QHBoxLayout(money)
        self.coins: dict[str, QSpinBox] = {}
        for key, name in (("po", "Or"), ("pa", "Argent"), ("pc", "Cuivre")):
            sp = QSpinBox()
            sp.setRange(0, 99_999_999)
            ml.addWidget(make_label(name))
            ml.addWidget(sp)
            sp.valueChanged.connect(lambda v, k=key: self._on_coin(k, v))
            self.coins[key] = sp
        right.addWidget(money)

        # v33 : « Traits, idéaux, liens, défauts » déplacé dans l'onglet Histoire, Portrait (informations RP) ;
        # l'espace libéré revient aux maîtrises d'outils et aux notes d'équipement
        self.texts: dict[str, QPlainTextEdit] = {}
        box = QGroupBox("Notes d'équipement")
        bl = QVBoxLayout(box)
        ed = QPlainTextEdit()
        ed.setPlaceholderText("Objets prêtés, coffres, montures, biens laissés à l'auberge…")
        bl.addWidget(ed)
        ed.textChanged.connect(lambda k="inventaire": self._on_text(k))
        self.texts["inventaire"] = ed
        right.addWidget(box, 2)
        root.addLayout(right, 2)

        # ---------------- connexions
        self.category.activated.connect(lambda _=0: self._fill_items())
        self.search.textChanged.connect(lambda _="": self._fill_items())
        self.item_combo.activated.connect(lambda _=0: self._update_info())
        self.add_btn.clicked.connect(self._on_add_item)
        self.pack_btn.clicked.connect(self._on_pack)
        self.del_btn.clicked.connect(self._on_del_item)
        self.use_btn.clicked.connect(self._on_use_item)
        self.table.currentCellChanged.connect(lambda r, c, pr, pc: self._update_use_btn())
        self.bag.toggled.connect(self._on_bag)
        self.sub.currentChanged.connect(lambda _=0: self._refresh_visible_sub())
        self.bg_btn.clicked.connect(self._on_bg_gear)
        self.tool_add.clicked.connect(self._on_add_tool)
        self.tool_del.clicked.connect(self._on_del_tool)

    # ------------------------------------------------------------------ catalogue
    def _fill_items(self):
        cat = self.category.currentText()
        text = norm(self.search.text())
        items = [n for n, it in self.db.catalog.items()
                 if (cat == ALL_CATEGORIES or it["categorie"] == cat) and text in norm(n)]
        tips = {n: rich_tip(n, "{} — {} — {}".format(self.db.catalog[n]["description"], self.db.catalog[n]["poids_txt"],
                                                       self.db.catalog[n]["prix"])) for n in items}
        keep = self.item_combo.currentText()
        fill_combo(self.item_combo, items, keep if keep in items else (items[0] if items else ""), tips)
        self._update_info()

    def _update_info(self):
        it = self.db.catalog.get(self.item_combo.currentText())
        self.pack_btn.setEnabled(bool(it) and it["categorie"] == "Paquetage")
        text = "{} — poids {} — prix {}".format(it["description"], it["poids_txt"], it["prix"]) if it else ""
        cmp = self.compare_text(self.item_combo.currentText(), it)
        self.item_info.setText(text + ("\n" + cmp if cmp else ""))

    def compare_text(self, name: str, it) -> str:
        """Comparaison « équipé / survolé » (v31) : Δ de CA pour une armure, de dégâts moyens pour une arme."""
        if not it:
            return ""
        eng = self.engine
        if it["categorie"] == "Armure" and name in self.db.armors:
            c = eng.compare_armor(name)
            bits = ["⚖ Équipée : CA {} → avec celle-ci : CA {} ({:+d})".format(c["ca_avant"], c["ca_apres"],
                                                                           c["delta"])]
            if c["discretion"]:
                bits.append("désavantage en Discrétion")
            if c["force"] and not c["force_ok"]:
                bits.append("Force {} requise : vitesse −3 m".format(c["force"]))
            return " — ".join(bits)
        if it["categorie"] == "Arme" and name in self.db.weapons:
            ranged = norm(str(self.db.weapons[name].get("type", ""))) not in ("cac", "")
            c = eng.compare_weapon(name, ranged)
            if not c:
                return ""
            if not c["actuelle"]:
                return "⚖ Aucune arme équipée : {} ({:.1f} dégâts en moyenne)".format(c["degats_apres"], c["moy_apres"])
            return "⚖ {} : {} ({:.1f}) → {} : {} ({:.1f}, {:+.1f} en moyenne)".format(
                c["actuelle"], c["degats_avant"], c["moy_avant"], name, c["degats_apres"], c["moy_apres"],
                c["delta_moy"]).replace(".", ",")
        return ""

    # ------------------------------------------------------------------ handlers
    def _on_add_item(self):
        name = self.item_combo.currentText()
        if name:
            self.engine.add_item(name, self.qty.value())
            self.changed()

    def _on_pack(self):
        name = self.item_combo.currentText()
        if name:
            self.engine.add_pack(name, expand=True)
            self.changed()

    def _on_bag(self, checked: bool):
        self.ch.sac_sans_fond = bool(checked)
        self.changed()

    def _refresh_visible_sub(self):
        """Sous-onglet « objets magiques » : recalculé seulement quand il est visible (ou s'il était périmé)."""
        if self.sub.currentIndex() == 1 or not self.win.lazy_refresh:
            if getattr(self, "_magic_stale", True):
                with self.engine.batch():
                    self.magic_items.refresh()
                self._magic_stale = False

    def _refresh_encumbrance(self):
        """Jauge de charge : capacité Force × 7,5 kg, seuils de la règle optionnelle, alerte de surcharge."""
        eng, t = self.engine, theme.current()
        enc = eng.encumbrance()
        with blocked(self.bag):
            self.bag.setChecked(enc["sac"])
        self.bag.setStyleSheet(indicator_qss(t))         # v50 : case bien visible quel que soit le thème
        load, cap = enc["poids"], enc["capacite"]
        colors = {"ok": t.good, "encombre": t.accent_text, "lourd": t.warn, "surcharge": t.warn, "sac": t.good}
        color = colors[enc["etat"]]
        if enc["sac"]:
            self.weight.setText("Charge : {} kg — limite ignorée (Sac sans fond)".format(R.fmt_meters(round(load, 2))))
            self.weight_bar.setRange(0, 100)
            self.weight_bar.setValue(0)
        else:
            icon = "⚠ " if enc["etat"] in ("lourd", "surcharge") else ""
            self.weight.setText("{}Charge : {} kg / {} kg (Force {} × 7,5 kg{})".format(
                icon, R.fmt_meters(round(load, 2)), R.fmt_meters(cap), eng.score("Force"),
                " × 2, Puissante carrure" if eng.carry_multiplier() == 2 else ""))
            self.weight_bar.setRange(0, max(1, int(cap * 10)))
            self.weight_bar.setValue(min(int(load * 10), int(cap * 10)))
        self.weight.setStyleSheet("color: {};".format(color))
        self.weight_bar.setStyleSheet(
            "QProgressBar {{ background: {bg}; border: 1px solid {b}; border-radius: 6px; }}"
            "QProgressBar::chunk {{ background: {c}; border-radius: 5px; }}".format(bg=t.input_bg, b=t.border, c=color))
        self.weight_warn.setText("{}  Seuils (règle optionnelle) : encombré > {} kg, lourdement encombré > {} kg."
                                 .format(enc["message"], R.fmt_meters(enc["seuil_encombre"]), R.fmt_meters(enc["seuil_lourd"]))
                                 if not enc["sac"] else enc["message"])
        self.weight_warn.setProperty("role", "warn" if enc["etat"] in ("lourd", "surcharge") else "muted")
        self.weight_warn.style().unpolish(self.weight_warn)
        self.weight_warn.style().polish(self.weight_warn)

    # v45 : les objets magiques sont listés dans l'inventaire principal, après les objets courants
    def _refresh_grid(self) -> None:
        """v53 : tuiles du sac (même ordre que la table : objets courants puis objets magiques)."""
        eng, db, ch = self.engine, self.db, self.ch
        doll = eng.paperdoll()
        worn = {v.get("nom") for v in doll.values()}
        rows = []
        for r, it in enumerate(ch.equipement):
            info = db.catalog.get(it["nom"]) or {}
            rows.append({"nom": it["nom"], "cle": eng.bag_key(name=it["nom"]), "categorie": info.get("categorie", ""), "rarete": "",
                         "qte": int(it.get("qte", 1)), "equipe": it["nom"] in worn, "magique": False, "ligne": r,
                         "tip": self.table.item(r, 0).toolTip() if self.table.item(r, 0) else it["nom"]})
        base = len(ch.equipement)
        for i, entry in enumerate(ch.objets_magiques):
            item = eng.magic_item(entry["nom"]) or {}
            label = eng.magic_display_name(entry)
            rows.append({"nom": label, "cle": eng.bag_key(i), "categorie": item.get("type", ""),
                         "rarete": item.get("rarete", ""), "qte": 1, "equipe": bool(entry.get("equipe")),
                         "magique": True, "ligne": base + i, "epuise": bool(eng.item_state_label(entry)),
                         "tip": self.table.item(base + i, 0).toolTip() if self.table.item(base + i, 0) else label})
        # v53 : filtre par famille (compteurs sur les boutons) et recherche
        from .inventory_grid import FAMILIES, item_family
        for r in rows:
            r["famille"] = item_family(r["nom"], r["categorie"], r["magique"])
        counts = {k: sum(1 for r in rows if r["famille"] == k) for k, _l in FAMILIES}
        counts["tout"] = len(rows)
        for key, label in FAMILIES:
            b = self.bag_filter_btns[key]
            with blocked(b):
                b.setChecked(key == self.bag_filter)
            b.setText("{} ({})".format(label, counts[key]))
            b.setEnabled(key in ("tout", self.bag_filter) or counts[key] > 0)   # famille vide : grisée
        text = norm(self.bag_search.text())
        rows = [r for r in rows if (self.bag_filter == "tout" or r["famille"] == self.bag_filter)
                and (not text or text in norm(r["nom"]))]
        self.grid.set_rows(rows)

    def _on_bag_filter(self, key: str) -> None:
        self.bag_filter = key
        self._refresh_grid()

    def magic_row(self, row: int) -> int:
        """Indice de l'objet magique de la ligne (-1 = objet courant)."""
        n = len(self.ch.equipement)
        return row - n if n <= row < n + len(self.ch.objets_magiques) else -1

    def _on_use_item(self):
        r = self.table.currentRow()
        m = self.magic_row(r)
        if m >= 0:
            use_consumable(self.win, "objet", m)
        else:
            use_consumable(self.win, "equipement", r)

    def _update_use_btn(self):
        from core import mechanics as M
        r = self.table.currentRow()
        m = self.magic_row(r)
        if m >= 0:
            ok = M.is_consumable(self.ch.objets_magiques[m]["nom"])
        else:
            ok = 0 <= r < len(self.ch.equipement) and M.is_consumable(self.ch.equipement[r]["nom"])
        self.use_btn.setEnabled(ok)
        if hasattr(self, "equip_btn"):
            self.equip_btn.setEnabled(m >= 0)
            if m >= 0:
                self.equip_btn.setText("✨ Déséquiper" if self.ch.objets_magiques[m].get("equipe") else "✨ Équiper")

    def _on_evolution(self) -> str:
        """v54 : objet qui évolue (Wildemount, Fizban) — le MJ fait progresser l'objet : état choisi ici."""
        from .dialogs import ask_choice
        m = self.magic_row(self.table.currentRow())
        if m < 0:
            return ""
        entry = self.ch.objets_magiques[m]
        states = self.engine.evolution_states(entry)
        if not states:
            return ""
        picked = ask_choice(self.win, "État de l'objet — {}".format(entry.get("nom", "")),
                            "Le MJ fait évoluer l'objet au fil de la campagne. État actuel : {}.\nLes états sont "
                            "cumulatifs : bonus, tuiles et effets de l'état choisi et des précédents s'appliquent."
                            .format(self.engine.evolution_state(entry)), states)
        msg = self.engine.set_evolution_state(m, picked) if picked else ""
        if msg:
            self.win.statusBar().showMessage(msg, 6000)
            self.changed()
        return msg

    def _on_equip_magic(self) -> bool:
        m = self.magic_row(self.table.currentRow())
        if m < 0:
            return False
        entry = self.ch.objets_magiques[m]
        on = not entry.get("equipe")
        blocked = self.engine.attune_blocked(m) if on else ""
        if blocked:                                      # v53 : plus d'emplacement d'harmonisation
            self.win.statusBar().showMessage(blocked, 8000)
            return False
        if entry.get("base") and on:
            msg = self.engine.equip_magic_gear(m)
        else:
            self.engine.set_equipped(m, on)
            msg = "{} : {}.".format(self.engine.magic_display_name(entry), "équipé" if on else "rangé")
        if self.engine.needs_attunement(entry):          # v53 : équipé = harmonisé
            msg += " Harmonisation : {} / {}{}.".format(self.engine.attuned_count(),
                                                         self.engine.attunement_limit(),
                                                         " (◉ harmonisé)" if on else " (emplacement libéré)")
        self.win.statusBar().showMessage(msg, 6000)
        self.changed()
        return True

    # ------------------------------------------------------------------ v53 : infusions et élixirs
    def _on_infusions(self) -> None:
        from .infusion_dialog import open_infusions
        open_infusions(self.win)
        self.changed()

    def _refresh_infusions(self) -> None:
        eng = self.engine
        show = eng.class_level("Artificier") >= 2
        self.inf_box.setVisible(show)
        if not show:
            return
        st = eng.infusions_in_progress()
        self._inf_rows = st["rows"]
        self.inf_box.setTitle("Infusions en cours : {} / {}".format(len(st["rows"]), st["max"]))
        self.inf_list.clear()
        for r in st["rows"]:
            self.inf_list.addItem("{} — {} ({})".format(r["infusion"], r["objet"] or "objet",
                                                        "moi" if r["type"] == "moi" else r["personnage"] or "allié"))
        if not st["rows"]:
            self.inf_list.addItem("Aucune infusion en cours.")
        old = st["rows"][0] if st["rows"] else None
        self.inf_warn.setText("⚠ Maximum dépassé : l'infusion la plus ancienne prend fin ({} — {}).".format(
            old["infusion"], old["objet"]) if st["depasse"] and old else "")
        self.inf_warn.setVisible(bool(st["depasse"]))
        self.inf_old_btn.setVisible(bool(st["depasse"]))
        self.inf_del_btn.setEnabled(bool(st["rows"]))

    def _remove_infusion_row(self, r: dict) -> None:
        eng = self.engine
        if r["type"] == "allie":
            eng.remove_ally_infusion(r["idx"])
            self.win.statusBar().showMessage("Infusion chez {} retirée.".format(r["personnage"] or "l'allié"), 6000)
        else:
            self.win.statusBar().showMessage(eng.remove_infusion(r["idx"]), 6000)
        self.changed()

    def _on_del_infusion(self) -> None:
        row = self.inf_list.currentRow()
        rows = getattr(self, "_inf_rows", [])
        if 0 <= row < len(rows):
            self._remove_infusion_row(rows[row])

    def _on_del_oldest_infusion(self) -> None:
        rows = getattr(self, "_inf_rows", [])
        if rows:
            self._remove_infusion_row(rows[0])

    def _on_ally_infusion(self) -> None:
        from PyQt6.QtWidgets import QDialog, QGridLayout, QLineEdit
        from core.infusions import infusion_defs
        eng = self.engine
        dlg = QDialog(self)
        dlg.setWindowTitle("Infusion chez un allié")
        g = QGridLayout(dlg)
        combo = QComboBox()
        combo.addItems(eng.known_infusions() or list(infusion_defs()))
        obj, who = QLineEdit(), QLineEdit()
        obj.setPlaceholderText("Objet (ex. Épée longue)")
        who.setPlaceholderText("Nom du personnage")
        for r, (label, wid) in enumerate((("Infusion", combo), ("Objet", obj), ("Personnage", who))):
            g.addWidget(make_label(label), r, 0)
            g.addWidget(wid, r, 1)
        ok = QPushButton("Noter l'infusion")
        ok.clicked.connect(dlg.accept)
        g.addWidget(ok, 3, 1)
        if dlg.exec():
            eng.add_ally_infusion(combo.currentText(), obj.text(), who.text())
            self.changed()

    def _on_give_elixir(self, name: str) -> None:
        msg = self.engine.give_elixir(name)
        if msg:
            self.win.statusBar().showMessage(msg + " Côté allié : « ✨ Infusions d'objet… » > « Élixir reçu ».", 8000)
            self.changed()

    # ------------------------------------------------------------------ v53 : parchemins
    def _scroll_index(self, name: str) -> int:
        return next((i for i, e in enumerate(self.ch.equipement) if e.get("nom") == name), -1)

    def _on_scroll_use(self, name: str) -> None:
        from .dialogs import ask_yes_no
        i = self._scroll_index(name)
        if i < 0 or not ask_yes_no(self.win, "Lire le parchemin", "Lire « {} » ? Le sort est lancé et le parchemin "
                                   "tombe en poussière.".format(name), yes="Lire", no="Annuler"):
            return
        combat = getattr(self.win, "combat_tab", None)
        if combat is not None:
            combat._use_quick({"nom": name, "source": "equipement", "index": i, "genre": "parchemin",
                               "type": "Action", "qte": 1}, "")
        self.changed()

    def _on_scroll_learn(self, name: str) -> None:
        from .dialogs import ask_choice, ask_yes_no
        from .dice_dialog import roll_dice
        eng = self.engine
        spells = eng.scroll_spells(name)
        spell = spells[0] if len(spells) == 1 else (
            ask_choice(self.win, "Apprendre le sort", "Quel sort ce parchemin contient-il ?", spells) if spells else "")
        if not spell:
            return
        sp = self.db.find_spell(spell) or {}
        if not int(sp.get("niveau") or 0) or not eng.can_learn("Magicien", sp.get("nom", "")):
            self.win.statusBar().showMessage("« {} » ne peut pas être recopié dans votre grimoire.".format(spell), 8000)
            return
        po, minutes = eng.scribe_cost(sp)
        if not ask_yes_no(self.win, "Apprendre le sort", "Recopier « {} » dans votre grimoire ?\n\nTest "
                          "d'Arcanes DD {} ; réussi ou non, le parchemin est détruit. En cas de réussite : {} po et {} h "
                          "de travail.".format(spell, 10 + int(sp["niveau"]), po, minutes // 60),
                          yes="Apprendre", no="Annuler"):
            return
        r = roll_dice(self.win, eng.skill_spec("Arcanes"))
        if r is None:
            return
        from .dialogs import ask_yes_no as _info
        _info(self.win, "Apprendre le sort", eng.learn_scroll(self._scroll_index(name), spell, r.total),
              yes="OK", no="Fermer", default_no=False)
        self.changed()

    def _on_scroll_drop(self, name: str) -> None:
        from .dialogs import ask_yes_no
        i = self._scroll_index(name)
        if i >= 0 and ask_yes_no(self.win, "Jeter le parchemin", "Jeter « {} » ? Il sera retiré de l'inventaire."
                                 .format(name), yes="Jeter", no="Annuler"):
            self.engine.consume_one("equipement", i)
            self.changed()

    def _on_scroll_create(self) -> None:
        """Parchemin sur mesure : niveau puis sort ; ajouté au sac (utilisable en emplacement rapide)."""
        from .dialogs import ask_choice
        levels = ["Sort mineur"] + ["Niveau {}".format(n) for n in range(1, 10)]
        lvl = ask_choice(self.win, "Parchemin de sort", "Niveau du sort :", levels)
        if not lvl:
            return
        n = 0 if lvl == "Sort mineur" else int(lvl.split()[-1])
        want = self.engine.sheet_edition == 2024
        names = sorted((s for s, sp in self.db.spells.items() if int(sp.get("niveau") or 0) == n
                        and want == ("(2024)" in s or sp.get("edition") == 2024)), key=norm)
        spell = ask_choice(self.win, "Parchemin de sort", "Sort du parchemin :", names) if names else ""
        if spell:
            created = self.engine.create_spell_scroll(spell)
            self.win.statusBar().showMessage("{} ajouté au sac (glissez-le dans un emplacement rapide pour le lancer "
                                             "en partie).".format(created), 8000)
            self.changed()

    def _on_del_item(self):
        r = self.table.currentRow()
        m = self.magic_row(r)
        if m >= 0:
            self.engine.remove_magic_item(m)
        else:
            self.engine.remove_item(r)
        self.changed()

    def _on_bg_gear(self):
        from .dialogs import add_background_gear_dialog
        if add_background_gear_dialog(self.win, self.engine):
            self.changed()

    def _set_qty(self, row: int, value: int):
        if 0 <= row < len(self.ch.equipement):
            self.ch.equipement[row]["qte"] = value
            QTimer.singleShot(0, self.changed)

    def _free_tools(self) -> bool:
        """v54 : ajout / retrait libre d'outils réservé au Mode libre (comme l'onglet Carac / Compétences)."""
        return not self.guided

    def _on_add_tool(self):
        if not self._free_tools():
            return
        name = self.tool_combo.currentText()
        if name and name not in self.ch.outils:
            self.ch.outils.append(name)
            self.changed()

    def _on_del_tool(self):
        if not self._free_tools():
            return
        row = self.tool_list.currentRow()
        rows = getattr(self, "_tool_rows", [])
        name = rows[row]["nom"] if 0 <= row < len(rows) and rows[row]["retirable"] else ""
        if name in self.ch.outils:
            self.ch.outils.remove(name)
            self.changed()

    def _on_coin(self, key: str, value: int):
        self.ch.pieces[key] = value
        self.win.mark_dirty()

    def _on_text(self, key: str):
        setattr(self.ch, key, self.texts[key].toPlainText())
        self.win.mark_dirty()

    # ------------------------------------------------------------------ rafraîchissement
    def _equipped_slot(self, name: str):
        for key in ("armes_cac", "armes_distance"):
            for i, sl in enumerate(getattr(self.ch, key)):
                if sl.get("nom") == name:
                    return key, i, sl
        return None

    def _weapon_settings(self, r: int, name: str) -> None:
        """v52 : bonus magique, maîtrise forcée et munition de l'arme équipée (anciennement dans « En partie »)."""
        found = self._equipped_slot(name)
        if found is None:
            self.weapons_grid.addWidget(make_label("non équipée", "muted"), r, 0, 1, 2)
            return
        key, i, slot = found
        box = QWidget()
        hl = QHBoxLayout(box)
        hl.setContentsMargins(0, 0, 0, 0)
        hl.setSpacing(4)
        magic = QComboBox()
        magic.addItems(["+0", "+1", "+2", "+3"])
        magic.setCurrentIndex(max(0, min(3, int(slot.get("bonus", 0) or 0))))
        magic.setToolTip(rich_tip("Bonus magique", "Arme +1, +2 ou +3 : s'ajoute au toucher et aux dégâts."))
        magic.activated.connect(lambda idx, k=key, n=i: self._set_weapon(k, n, "bonus", idx))
        prof = QCheckBox("Maîtrisée")
        no_truncate(prof)
        st = self.engine.weapon_stats(slot) or {}
        prof.setChecked(bool(st.get("maitrise", slot.get("maitrise"))))
        prof.setToolTip(rich_tip("Maîtrise de l'arme", "Cochée : votre bonus de maîtrise s'ajoute au toucher. "
                                 "Détectée automatiquement ; décochez ou cochez pour forcer (décision du MJ)."))
        prof.toggled.connect(lambda on, k=key, n=i: self._set_weapon(k, n, "maitrise", bool(on)))
        hl.addWidget(magic)
        hl.addWidget(prof)
        if key == "armes_distance" and self.engine.ammo_kind(self.db.weapons.get(name, {})):
            ammo = QComboBox()
            ammo.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
            ammo.setMinimumContentsLength(14)            # v54 : ne force plus la largeur de la colonne
            ammo.addItem("Munition ordinaire", "")
            for a in self.engine.ammo_options(slot):
                ammo.addItem("{}{} ({})".format(a["nom"], " ✦" if a["magique"] else "", a["qte"]), a["nom"])
            ammo.setCurrentIndex(max(0, ammo.findData(slot.get("munition", ""))))
            ammo.activated.connect(lambda _i, k=key, n=i, c=ammo: self._set_weapon(k, n, "munition",
                                                                                    c.currentData() or ""))
            hl.addWidget(ammo, 1)
        hl.addStretch(1)
        self.weapons_grid.addWidget(box, r, 0, 1, 2)

    def _set_weapon(self, key: str, i: int, field: str, value) -> None:
        getattr(self.ch, key)[i][field] = value
        self.changed()

    def _refresh_weapons(self):
        """Armes de l'inventaire et des emplacements de combat, avec dégâts et compétences d'arme (style BG3)."""
        eng = self.engine
        names = [sl["nom"] for sl in self.ch.armes_cac + self.ch.armes_distance if sl.get("nom")]
        names += [i["nom"] for i in self.ch.equipement if i["nom"] in self.db.weapons]
        names = list(dict.fromkeys(names))
        slots = {sl["nom"]: sl for sl in self.ch.armes_cac + self.ch.armes_distance if sl.get("nom")}
        rows = []
        for n in names:
            slot = slots.get(n, {"nom": n, "bonus": 0, "maitrise": None})
            st = eng.weapon_stats(slot)
            if st:
                rows.append((n, st, eng.weapon_actions(slot)))
        key = tuple((n, st["attaque"], st["degats"], tuple((a["cle"], a["dd"]) for a in acts)) for n, st, acts in rows)
        key += (theme.current().key, repr([(s.get("nom"), s.get("bonus"), s.get("maitrise"), s.get("munition"))
                                           for s in self.ch.armes_cac + self.ch.armes_distance]),
                repr([(i["nom"], i.get("qte")) for i in self.ch.equipement]))
        if key == self._weapons_key:
            return
        self._weapons_key = key
        clear_layout(self.weapons_grid)
        if not rows:
            self.weapons_grid.addWidget(make_label("Aucune arme équipée (glissez-en une sur le mannequin).", "muted"), 0, 0)
            return
        for k, (n, st, acts) in enumerate(rows):
            r = 3 * k                    # v54 : nom + dégâts, réglages dessous, compétences sur plusieurs lignes
            self.weapons_grid.addWidget(make_label(n, "head"), r, 0)
            self.weapons_grid.addWidget(make_label("{} · {} {}".format(R.fmt_bonus(st["attaque"]), st["degats"],
                                                                         st["type_degats"]), "muted", wrap=True), r, 1)
            self._weapon_settings(r + 1, n)              # v52 : réglages de l'arme équipée
            chips = QWidget()
            cl = QVBoxLayout(chips)
            cl.setContentsMargins(0, 0, 0, 0)
            cl.setSpacing(4)
            line, width = None, 0
            for a in acts:                               # v54 : rangées remplies jusqu'à ~320 px (colonne étroite)
                name = a["nom"] if len(a["nom"]) <= 24 else a["nom"].split(" (")[0]   # v54 : nom long abrégé
                label = name + (" (DD {})".format(a["dd"]) if a["dd"] else "")        # (nom complet en infobulle)
                chip = ActionChip(a["icone"], label, WA.tooltip_html(a, theme.current().accent_text))
                w = self._chip_width(chip, label)
                if line is None or width + w > 320:
                    if line is not None:
                        line.addStretch(1)
                    line, width = QHBoxLayout(), 0
                    line.setSpacing(4)
                    cl.addLayout(line)
                line.addWidget(chip)
                width += w + 4
            if line is not None:
                line.addStretch(1)
            self.weapons_grid.addWidget(chips, r + 2, 0, 1, 2)
        self.weapons_grid.setColumnStretch(1, 1)

    @staticmethod
    def _chip_width(chip, label: str) -> int:
        """Largeur voulue d'une pastille de compétence d'arme (estimation si Qt ne la donne pas)."""
        try:
            w = int(chip.sizeHint().width())
        except (AttributeError, TypeError, ValueError):
            w = 0
        return w if w > 0 else 9 * len(label) + 30

    def refresh(self):
        eng, db, ch, t = self.engine, self.db, self.ch, theme.current()
        self._refresh_infusions()                        # v53 : encart de l'artificier
        self._magic_stale = True
        self._refresh_visible_sub()
        self.paperdoll.refresh()
        if self.item_combo.count() == 0:
            self._fill_items()
        self._refresh_weapons()
        self._update_use_btn()
        # inventaire
        cur = self.table.currentRow()
        self.table.setRowCount(len(ch.equipement) + len(ch.objets_magiques))
        for r, it in enumerate(ch.equipement):
            info = db.catalog.get(it["nom"])
            tip = rich_tip(it["nom"], "{} — {} — {}".format(info["description"], info["poids_txt"], info["prix"])
                           if info else "Objet personnalisé (hors catalogue).")
            warn = self.engine.item_proficiency_warning(it["nom"])   # v43 : objet équipé non maîtrisé
            if warn:
                tip = rich_tip("⚠ " + it["nom"], warn)
            self.table.setItem(r, 0, cell(("⚠ " if warn else "") + it["nom"], "left", tip,
                                          theme.current().warn if warn else None))
            spin = self.table.cellWidget(r, 1)            # v52 : case de quantité réutilisée (pas de case fantôme)
            if not isinstance(spin, QSpinBox) or spin.objectName() != "qtySpin":
                spin = QSpinBox()
                spin.setRange(1, 999)
                spin.setAlignment(Qt.AlignmentFlag.AlignCenter)   # v46 : quantités centrées
                spin.setObjectName("qtySpin")
                spin.valueChanged.connect(lambda v, s=spin: self._set_qty(s.property("row"), v))
                self.table.setCellWidget(r, 1, spin)
            spin.setProperty("row", r)
            with blocked(spin):
                spin.setValue(it["qte"])
            w = (info["poids"] * it["qte"]) if info else 0.0
            self.table.setItem(r, 2, cell(("{} kg".format(R.fmt_meters(w)) if w else "—"), "center", tip))
            self.table.setItem(r, 3, cell(info["categorie"] if info else "Divers", "center", tip))
        base_row = len(ch.equipement)
        for i, entry in enumerate(ch.objets_magiques):     # v45 : objets magiques (badge ✨, couleur dorée)
            r = base_row + i
            item = eng.magic_item(entry["nom"]) or {}
            label = eng.magic_display_name(entry)
            gone = eng.item_state_label(entry)           # v52 : détruit / épuisé
            if entry.get("elements") is not None and not gone:
                rules = eng.item_rules(item)
                left = max(0, int(entry["elements"]) - int(entry.get("charges_utilisees", 0)))
                label += " ({} {})".format(left, (rules["elements"] or ("", "éléments"))[1])
            state = ("équipé" + (" — {}".format(entry.get("emplacement", "").replace("_", " "))
                                 if entry.get("emplacement") else "")) if entry.get("equipe") else "non équipé"
            if item.get("lien"):                          # v53 : équipé = harmonisé
                state += ", ◉ harmonisé" if entry.get("harmonise") else ", harmonisation à l'équipement"
            warn = eng.item_proficiency_warning(label) if entry.get("equipe") else ""
            try:                                          # v53 : automatique / proposé au jet / à la main
                from core.automation import report_text
                rep = report_text(eng.item_automation(entry["nom"], entry))
            except Exception:
                rep = ""
            tip = rich_tip(("⚠ " if warn else "✨ ") + label, "{}{}\n{} — {} ({}){}".format(
                warn + "\n" if warn else "", item.get("description", "")[:500], item.get("type", "Objet magique"),
                item.get("rarete", ""), state, "\n\n" + rep if rep else ""))
            name_cell = cell(("⚠ " if warn else "") + "✨ " + label + (" — " + gone if gone else ""), "left", tip,
                             t.warn if warn else (t.muted if gone else theme.rarity_color(item.get("rarete", ""), t, theme.table_bgs(t))),
                             bold=not gone)
            if gone:
                f = name_cell.font()
                f.setStrikeOut(True)
                name_cell.setFont(f)
            self.table.setItem(r, 0, name_cell)
            self.table.removeCellWidget(r, 1)
            self.table.setItem(r, 1, cell("1", "center", tip))
            w = float(item.get("poids") or (db.catalog.get(entry.get("base", ""), {}) or {}).get("poids", 0) or 0)
            self.table.setItem(r, 2, cell("{} kg".format(R.fmt_meters(w)) if w else "—", "center", tip))
            self.table.setItem(r, 3, cell("Objet magique ({})".format(state), "center", tip, t.accent_text))
        if 0 <= cur < self.table.rowCount():
            self.table.selectRow(cur)
        self._refresh_grid()
        self._refresh_encumbrance()

        # outils — v54 : liste de toutes les maîtrises (source), choix limités dans l'onglet Carac / Compétences
        names = [x["nom"] for x in db.tools]
        fill_combo(self.tool_combo, names, self.tool_combo.currentText() or (names[0] if names else ""))
        free = self._free_tools()
        for w in (self.tool_combo, self.tool_add, self.tool_del):
            w.setVisible(free)
        missing = eng.tool_choices_missing()
        self.tool_bg.setText(("Maîtrises d'outils au choix : {} restante{} — à choisir dans l'onglet « Caractéristiques, "
                              "Compétences », encart « Outils et véhicules ».\n".format(missing, "s" * (missing > 1))
                              if missing else "") +
                             ("" if free else "Ajout libre d'outils : Mode libre (Options).\n") +
                             "Chaque outil maîtrisé a sa tuile dans l'onglet En partie (test de l'outil, fabrication).")
        rows = self._tool_rows = eng.tool_rows()
        with blocked(self.tool_list):
            self.tool_list.clear()
            for r in rows:
                tool = next((x for x in db.tools if x["nom"] == r["nom"]), None)
                li = QListWidgetItem("{} — {} {} ({})".format(r["nom"], R.ABBR.get(r["carac"], r["carac"]), r["texte"],
                                                              r["source"]))
                if tool:
                    li.setToolTip(rich_tip(r["nom"], "Utilisation : {}. Prix {} — poids {}.".format(
                        tool.get("utilisation", "—"), tool.get("prix", "—"), tool.get("poids", "—"))))
                self.tool_list.addItem(li)
        for key, sp in self.coins.items():
            with blocked(sp):
                sp.setValue(ch.pieces.get(key, 0))
        for key, ed in self.texts.items():
            if ed.toPlainText() != getattr(ch, key):
                with blocked(ed):
                    ed.setPlainText(getattr(ch, key))
