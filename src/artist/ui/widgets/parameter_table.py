"""Parameter table widget — table + toolbar + filter + multi-select."""
from PyQt5.QtWidgets import (
    QFrame, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit,
    QPushButton, QComboBox, QTableWidget, QTableWidgetItem,
    QHeaderView, QAbstractItemView, QApplication, QShortcut,
)
from PyQt5.QtCore import Qt, pyqtSignal
from PyQt5.QtGui import QColor, QBrush, QKeySequence

from ..theme import C

ROW_HEIGHT = 38   # cukup untuk button 26px + padding


class ParameterTable(QFrame):
    """Table dengan toolbar, filter, stats, dan multi-select."""

    # Signals
    add_requested = pyqtSignal()
    edit_requested = pyqtSignal(int)
    delete_requested = pyqtSignal(int)
    bulk_delete_requested = pyqtSignal(list)
    bulk_change_unit_requested = pyqtSignal(list)
    selection_changed = pyqtSignal(int)
    search_changed = pyqtSignal(str)
    unit_filter_changed = pyqtSignal(str)
    mode_filter_changed = pyqtSignal(str)
    sort_changed = pyqtSignal(str)

    def __init__(self, parent=None):
        super().__init__(parent)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        # ---- Toolbar ----
        toolbar = QFrame()
        toolbar.setStyleSheet("""
            QFrame {
                background: #161a22;
                border-bottom: 1px solid #2a3140;
            }
        """)
        tb_layout = QHBoxLayout(toolbar)
        tb_layout.setContentsMargins(20, 12, 20, 12)
        tb_layout.setSpacing(10)

        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText("🔍  Cari key, symbol, par num, atau unit… (Ctrl+F)")
        self.search_input.setMinimumWidth(240)
        self.search_input.setMaximumWidth(420)
        self.search_input.setStyleSheet("""
            QLineEdit {
                background: #1c212b; border: 1px solid #2a3140;
                border-radius: 6px; padding: 8px 12px;
                color: #e8ecf3; font-size: 12px;
            }
            QLineEdit:focus { border-color: #3b82f6; }
        """)
        self.search_input.textChanged.connect(self._on_search)
        tb_layout.addWidget(self.search_input)

        # Shortcut Ctrl+F untuk fokus ke kotak pencarian
        self._search_shortcut = QShortcut(QKeySequence("Ctrl+F"), self)
        self._search_shortcut.activated.connect(self._focus_search)

        self.unit_filter = QComboBox()
        self.unit_filter.setMinimumWidth(120)
        self.unit_filter.addItem("Semua unit", "all")
        self.unit_filter.currentIndexChanged.connect(self._on_unit_filter)
        tb_layout.addWidget(self.unit_filter)

        self.mode_filter = QComboBox()
        self.mode_filter.setMinimumWidth(160)
        self.mode_filter.addItem("Semua entri", "all")
        self.mode_filter.addItem("Hanya duplikat", "duplicates")
        self.mode_filter.addItem("Hanya unit kosong", "empty")
        self.mode_filter.currentIndexChanged.connect(self._on_mode_filter)
        tb_layout.addWidget(self.mode_filter)

        # ---- Toggle Select All / Deselect All ----
        self.select_all_btn = QPushButton("☑  Select All")
        self.select_all_btn.setProperty('btnSmall', True)
        self.select_all_btn.setCursor(Qt.PointingHandCursor)
        self.select_all_btn.setToolTip("Select All / Deselect All (Ctrl+A)")
        self.select_all_btn.clicked.connect(self._toggle_select_all)
        tb_layout.addWidget(self.select_all_btn)

        self.add_btn = QPushButton("＋  Tambah")
        self.add_btn.setProperty('btnPrimary', True)
        self.add_btn.setProperty('btnSmall', True)
        self.add_btn.setCursor(Qt.PointingHandCursor)
        self.add_btn.clicked.connect(self.add_requested.emit)
        tb_layout.addWidget(self.add_btn)

        tb_layout.addStretch()

        self.stats_label = QLabel("")
        self.stats_label.setStyleSheet(
            "color: #8b95a8; font-size: 11px; background: transparent;"
        )
        tb_layout.addWidget(self.stats_label)

        layout.addWidget(toolbar)

        # ---- Bulk bar ----
        self.bulk_bar = QFrame()
        self.bulk_bar.setStyleSheet("""
            QFrame {
                background: rgba(59, 130, 246, 0.08);
                border-bottom: 1px solid #3b82f6;
            }
        """)
        bb_layout = QHBoxLayout(self.bulk_bar)
        bb_layout.setContentsMargins(20, 8, 20, 8)
        bb_layout.setSpacing(10)

        self.bulk_label = QLabel("0 entri terpilih")
        self.bulk_label.setStyleSheet(
            "color: #93c5fd; font-size: 12px; background: transparent;"
        )
        bb_layout.addWidget(self.bulk_label)

        bb_layout.addStretch()

        self.bulk_unit_btn = QPushButton("Ubah Unit")
        self.bulk_unit_btn.setProperty('btnSmall', True)
        self.bulk_unit_btn.setCursor(Qt.PointingHandCursor)
        self.bulk_unit_btn.clicked.connect(
            lambda: self.bulk_change_unit_requested.emit(
                self.get_selected_indexes()))
        bb_layout.addWidget(self.bulk_unit_btn)

        self.bulk_delete_btn = QPushButton("🗑  Hapus Terpilih")
        self.bulk_delete_btn.setProperty('btnSmall', True)
        self.bulk_delete_btn.setProperty('btnDanger', True)
        self.bulk_delete_btn.setCursor(Qt.PointingHandCursor)
        self.bulk_delete_btn.clicked.connect(
            lambda: self.bulk_delete_requested.emit(
                self.get_selected_indexes()))
        bb_layout.addWidget(self.bulk_delete_btn)

        self.bulk_bar.hide()
        layout.addWidget(self.bulk_bar)


        # ---- Table ----
        self.tb_table = QFrame()

        tb = QHBoxLayout(self.tb_table)
        tb.setContentsMargins(20, 0, 20, 0)
        tb.setSpacing(8)
        # tb.addStretch()

        # ---- Table ----
        self.table = QTableWidget()
        # Install event filter untuk Ctrl+A / Escape di table
        self.table.installEventFilter(self)
        self.table.setColumnCount(7)

        self.table.setHorizontalHeaderLabels([
            "Sel", "#", "Key", "Symbol", "Par Number", "Unit", "Aksi"
        ])
        self.table.verticalHeader().setVisible(False)
        # Fix 1: row height yang cukup untuk button + padding
        self.table.verticalHeader().setDefaultSectionSize(ROW_HEIGHT)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.setAlternatingRowColors(True)
        self.table.setStyleSheet("""
            QTableWidget {
                background: #0f1218;
                alternate-background-color: #131720;
                gridline-color: #232936;
                border: none;
                color: #8b95a8;
                font-size: 12px;
            }
            QTableWidget::item {
                padding: 4px 10px;
                border: none;
            }
            QTableWidget::item:selected {
                background: #1e3a5f;
                color: #e8ecf3;
            }
            QHeaderView::section {
                background: #1c212b;
                color: #5a6378;
                border: none;
                border-bottom: 1px solid #2a3140;
                padding: 10px 12px;
                font-size: 10px;
                font-weight: bold;
                letter-spacing: 1px;
            }
            QHeaderView::section:hover {
                color: #e8ecf3;
                background: #232936;
            }
        """)

        header = self.table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.Fixed)
        header.setSectionResizeMode(1, QHeaderView.Fixed)
        header.setSectionResizeMode(2, QHeaderView.Interactive)
        header.setSectionResizeMode(3, QHeaderView.Interactive)
        header.setSectionResizeMode(4, QHeaderView.Interactive)
        header.setSectionResizeMode(5, QHeaderView.Fixed)
        header.setSectionResizeMode(6, QHeaderView.Fixed)
        self.table.setColumnWidth(0, 44)
        self.table.setColumnWidth(1, 50)
        self.table.setColumnWidth(2, 180)
        self.table.setColumnWidth(3, 180)
        self.table.setColumnWidth(4, 180)
        self.table.setColumnWidth(5, 100)
        self.table.setColumnWidth(6, 130)

        # FIX 1: Turn off horizontal scrollbar completely
        self.table.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)

        # FIX 2: Lock the absolute width of the table. 
        # Total columns = 864px. +2px buffer handles the outer borders perfectly.
        total_width = 864 + 2
        self.table.setFixedWidth(total_width)

        header.setSectionsClickable(True)
        header.sectionClicked.connect(self._on_header_clicked)

        self.table.itemChanged.connect(self._on_item_changed)
        self.table.cellClicked.connect(self._on_cell_clicked)

        # FIX 3: Keep layout centered using spacers on both sides
        tb.addStretch(1)
        tb.addWidget(self.table)
        tb.addStretch(1)
        
        layout.addWidget(self.tb_table,1)
        

        # State
        self._selected = set()
        self._sort_column = 'index'
        self._sort_asc = True
        self._current_entries = []
        self._last_clicked_row = None

    # ============================================================
    # PUBLIC — Populate
    # ============================================================

    def populate(self, filtered_entries, stats: dict, unit_list: list):
        self._current_entries = filtered_entries

        # Stats
        stats_parts = ["<b>{}</b> total".format(stats['total'])]
        stats_parts.append("<b>{}</b> unit".format(stats['units']))
        if stats['dup_keys'] > 0:
            stats_parts.append(
                "<span style='color:#f59e0b'><b>{}</b> key duplikat "
                "({} entri)</span>".format(
                    stats['dup_keys'], stats['dup_entries']))
        if stats['empty_unit'] > 0:
            stats_parts.append(
                "<span style='color:#f59e0b'><b>{}</b> tanpa unit</span>".format(
                    stats['empty_unit']))
        self.stats_label.setText("  ·  ".join(stats_parts))

        # Unit filter
        current_unit = self.unit_filter.currentData() or 'all'
        self.unit_filter.blockSignals(True)
        self.unit_filter.clear()
        self.unit_filter.addItem("Semua unit", "all")
        for u in unit_list:
            self.unit_filter.addItem(u, u)
        idx = self.unit_filter.findData(current_unit)
        if idx >= 0:
            self.unit_filter.setCurrentIndex(idx)
        self.unit_filter.blockSignals(False)

        # Fill rows
        dup_map = stats.get('dup_map', {})
        self.table.blockSignals(True)
        self.table.setRowCount(len(filtered_entries))

        for row, (orig_idx, p) in enumerate(filtered_entries):
            # Sel
            chk = QTableWidgetItem()
            chk.setFlags(Qt.ItemIsUserCheckable | Qt.ItemIsEnabled |
                         Qt.ItemIsSelectable)
            chk.setCheckState(
                Qt.Checked if orig_idx in self._selected else Qt.Unchecked)
            chk.setTextAlignment(Qt.AlignCenter)
            self.table.setItem(row, 0, chk)

            # #
            num = QTableWidgetItem(str(row + 1))
            num.setForeground(QBrush(QColor(C('text_3'))))
            num.setTextAlignment(Qt.AlignCenter)
            num.setFlags(Qt.ItemIsEnabled | Qt.ItemIsSelectable)
            self.table.setItem(row, 1, num)

            # Key
            is_dup = (p.key.strip() in dup_map) if dup_map else False
            key_item = QTableWidgetItem(p.key)
            key_item.setFlags(Qt.ItemIsEnabled | Qt.ItemIsSelectable)
            key_item.setForeground(QBrush(
                QColor(C('warning')) if is_dup else QColor(C('text_1'))))
            self.table.setItem(row, 2, key_item)

            # Symbol
            sym_item = QTableWidgetItem(p.symbol)
            sym_item.setFlags(Qt.ItemIsEnabled | Qt.ItemIsSelectable)
            self.table.setItem(row, 3, sym_item)

            # Par Num
            par_item = QTableWidgetItem(p.par_num)
            par_item.setFlags(Qt.ItemIsEnabled | Qt.ItemIsSelectable)
            self.table.setItem(row, 4, par_item)

            # Unit
            unit_item = QTableWidgetItem(p.unit or '—')
            unit_item.setForeground(QBrush(QColor(C('text_3'))))
            unit_item.setFlags(Qt.ItemIsEnabled | Qt.ItemIsSelectable)
            self.table.setItem(row, 5, unit_item)

            # Actions
            actions_widget = self._make_action_widget(orig_idx)
            self.table.setCellWidget(row, 6, actions_widget)
            # Set row height lagi setelah setCellWidget (Qt kadang reset)
            self.table.setRowHeight(row, ROW_HEIGHT)

        self.table.blockSignals(False)
        self._update_bulk_bar()

    def _make_action_widget(self, orig_idx: int):
        """Buat widget dengan tombol Edit + Hapus."""
        w = QFrame()
        w.setStyleSheet("background: transparent;")
        lo = QHBoxLayout(w)
        lo.setContentsMargins(2, 2, 2, 2)
        lo.setSpacing(4)

        edit_btn = QPushButton("✎")
        edit_btn.setFixedSize(28, 24)
        edit_btn.setCursor(Qt.PointingHandCursor)
        edit_btn.setToolTip("Edit")
        edit_btn.setStyleSheet(self._action_btn_style())
        edit_btn.clicked.connect(lambda: self.edit_requested.emit(orig_idx))
        lo.addWidget(edit_btn)

        del_btn = QPushButton("✕")
        del_btn.setFixedSize(28, 24)
        del_btn.setCursor(Qt.PointingHandCursor)
        del_btn.setToolTip("Hapus")
        del_btn.setStyleSheet(self._action_btn_style(danger=True))
        del_btn.clicked.connect(lambda: self.delete_requested.emit(orig_idx))
        lo.addWidget(del_btn)

        return w

    def _action_btn_style(self, danger: bool = False):
        if danger:
            return """
                QPushButton {
                    background: transparent; color: #8b95a8;
                    border: 1px solid #2a3140; border-radius: 4px;
                    font-size: 11px; padding: 0;
                }
                QPushButton:hover {
                    color: #ef4444; border-color: #ef4444;
                    background: rgba(239, 68, 68, 0.1);
                }
            """
        return """
            QPushButton {
                background: transparent; color: #8b95a8;
                border: 1px solid #2a3140; border-radius: 4px;
                font-size: 11px; padding: 0;
            }
            QPushButton:hover {
                color: #e8ecf3; border-color: #353d4f;
                background: #232936;
            }
        """

    # ============================================================
    # SELECTION
    # ============================================================

    def get_selected_indexes(self):
        return sorted(self._selected)

    def clear_selection(self):
        self._selected.clear()
        self._last_clicked_row = None
        self._refresh_checkboxes()

    def set_selection(self, indexes):
        self._selected = set(indexes)
        self._refresh_checkboxes()

    def set_sort_state(self, column: str, ascending: bool = True):
        """Set sort state secara programatik (untuk auto-sort)."""
        self._sort_column = column
        self._sort_asc = ascending

    def select_parameter_by_ref(self, param) -> bool:
        """Select row yang mengandung Parameter instance tertentu.

        Args:
            param: Parameter object (by reference)

        Returns:
            True kalau berhasil select
        """
        for row, (orig_idx, p) in enumerate(self._current_entries):
            if p is param:
                # Set selection
                self._selected = {orig_idx}
                self._refresh_checkboxes()

                # Highlight row + scroll
                self.table.blockSignals(True)
                self.table.clearSelection()
                self.table.setCurrentCell(row, 2)   # kolom 2 = Key
                self.table.selectRow(row)
                item = self.table.item(row, 1)
                if item:
                    self.table.scrollToItem(item)
                self.table.blockSignals(False)
                return True
        return False

    def _focus_search(self):
        self.search_input.setFocus()
        self.search_input.selectAll()

    def _toggle_select_all(self):
        """Toggle: Select All ↔ Deselect All untuk baris yang sedang tampil (orig_idx)."""
        if not self._current_entries:
            return

        visible_indexes = {orig_idx for orig_idx, _ in self._current_entries}
        if visible_indexes.issubset(self._selected):
            # Deselect semua baris yang sedang tampil
            self._selected.difference_update(visible_indexes)
        else:
            # Select semua baris yang sedang tampil (gunakan orig_idx, bukan row index!)
            self._selected.update(visible_indexes)

        self._refresh_checkboxes()

    def _select_all_visible(self):
        """Legacy — dipakai Ctrl+A."""
        for orig_idx, _ in self._current_entries:
            self._selected.add(orig_idx)
        self._refresh_checkboxes()

    def _refresh_checkboxes(self):
        self.table.blockSignals(True)
        for row in range(self.table.rowCount()):
            item = self.table.item(row, 0)
            if not item:
                continue
            if row < len(self._current_entries):
                orig_idx = self._current_entries[row][0]
                item.setCheckState(
                    Qt.Checked if orig_idx in self._selected
                    else Qt.Unchecked)
        self.table.blockSignals(False)
        self._update_bulk_bar()

    def _rebuild_selected_from_checkboxes(self):
        """Rebuild self._selected dari state checkbox aktual."""
        self._selected.clear()
        for row in range(self.table.rowCount()):
            item = self.table.item(row, 0)
            if not item:
                continue
            if item.checkState() == Qt.Checked and row < len(self._current_entries):
                self._selected.add(self._current_entries[row][0])
        self._update_bulk_bar()

    def _update_bulk_bar(self):
        n = len(self._selected)
        if n > 0:
            self.bulk_label.setText("{} entri terpilih".format(n))
            self.bulk_bar.show()
        else:
            self.bulk_bar.hide()

        # Update Select All button label berdasarkan entri yang sedang tampil
        visible_indexes = {orig_idx for orig_idx, _ in self._current_entries}
        if visible_indexes and visible_indexes.issubset(self._selected):
            self.select_all_btn.setText("☐  Deselect All")
        else:
            self.select_all_btn.setText("☑  Select All")

        self.selection_changed.emit(n)

    # ============================================================
    # EVENTS
    # ============================================================

    def _on_search(self, text):
        self.search_changed.emit(text)

    def _on_unit_filter(self, index):
        val = self.unit_filter.currentData() or 'all'
        self.unit_filter_changed.emit(val)

    def _on_mode_filter(self, index):
        val = self.mode_filter.currentData() or 'all'
        self.mode_filter_changed.emit(val)

    def _on_header_clicked(self, col):
        col_map = {1: 'index', 2: 'key', 3: 'symbol',
                   4: 'par_num', 5: 'unit'}
        key = col_map.get(col)
        if not key:
            return
        if self._sort_column == key:
            self._sort_asc = not self._sort_asc
        else:
            self._sort_column = key
            self._sort_asc = True
        self.sort_changed.emit(key)

    def _on_cell_clicked(self, row, col):
        """Handle click dengan Ctrl/Shift modifier."""
        if row >= len(self._current_entries):
            return

        # Kolom 0: checkbox handle sendiri
        if col == 0:
            self._last_clicked_row = row
            return

        modifiers = QApplication.keyboardModifiers()
        shift = bool(modifiers & Qt.ShiftModifier)
        ctrl = bool(modifiers & Qt.ControlModifier)

        if shift and self._last_clicked_row is not None:
            # Range select
            a = min(self._last_clicked_row, row)
            b = max(self._last_clicked_row, row)
            self.table.blockSignals(True)
            for r in range(a, b + 1):
                it = self.table.item(r, 0)
                if it:
                    it.setCheckState(Qt.Checked)
            self.table.blockSignals(False)
            self._rebuild_selected_from_checkboxes()

        elif ctrl:
            # Toggle current row
            it = self.table.item(row, 0)
            if it:
                new = (Qt.Unchecked
                       if it.checkState() == Qt.Checked else Qt.Checked)
                it.setCheckState(new)
            self._last_clicked_row = row
            self._rebuild_selected_from_checkboxes()

        else:
            # Single select: clear others, check only this
            self.table.blockSignals(True)
            for r in range(self.table.rowCount()):
                it = self.table.item(r, 0)
                if it:
                    it.setCheckState(
                        Qt.Checked if r == row else Qt.Unchecked)
            self.table.blockSignals(False)
            self._last_clicked_row = row
            self._rebuild_selected_from_checkboxes()

    def eventFilter(self, obj, event):
        """Tangkap Ctrl+A / Escape di table sebelum QTableWidget handle."""
        if obj is self.table:
            if event.type() == event.KeyPress:
                if (event.key() == Qt.Key_A and
                        event.modifiers() & Qt.ControlModifier):
                    self._select_all_visible()
                    return True
                if event.key() == Qt.Key_Escape:
                    self.clear_selection()
                    return True
        return super().eventFilter(obj, event)

    def _on_item_changed(self, item):
        if item.column() != 0:
            return
        row = item.row()
        if row >= len(self._current_entries):
            return
        orig_idx = self._current_entries[row][0]
        if item.checkState() == Qt.Checked:
            self._selected.add(orig_idx)
        else:
            self._selected.discard(orig_idx)
        self._update_bulk_bar()

    def get_sort_state(self):
        return (self._sort_column, self._sort_asc)

    def refresh_theme(self):
        """Re-populate table untuk update warna item."""
        # Trigger re-render dari parent
        try:
            parent = self.parent()
            while parent:
                if hasattr(parent, '_refresh'):
                    parent._refresh()
                    return
                parent = parent.parent()
        except Exception:
            pass
