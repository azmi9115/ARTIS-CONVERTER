"""TestLog editor table — table + toolbar + multi-select."""
from PyQt5.QtWidgets import (
    QFrame, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QTableWidget, QTableWidgetItem, QHeaderView, QAbstractItemView,
    QApplication,
)
from PyQt5.QtCore import Qt, pyqtSignal
from PyQt5.QtGui import QColor, QBrush

from ..theme import C

ROW_HEIGHT = 38


class TestLogEditorTable(QFrame):
    """Tabel editor untuk TestLog rows."""

    add_requested = pyqtSignal()
    edit_requested = pyqtSignal(int)
    delete_requested = pyqtSignal(int)
    bulk_delete_requested = pyqtSignal(list)
    selection_changed = pyqtSignal(int)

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
        tb = QHBoxLayout(toolbar)
        tb.setContentsMargins(20, 10, 20, 10)
        tb.setSpacing(8)

        self.select_all_btn = QPushButton("☑  Select All")
        self.select_all_btn.setProperty('btnSmall', True)
        self.select_all_btn.setCursor(Qt.PointingHandCursor)
        self.select_all_btn.setToolTip("Select All / Deselect All (Ctrl+A)")
        self.select_all_btn.clicked.connect(self._toggle_select_all)
        tb.addWidget(self.select_all_btn)

        self.add_btn = QPushButton("＋  Tambah")
        self.add_btn.setProperty('btnPrimary', True)
        self.add_btn.setProperty('btnSmall', True)
        self.add_btn.setCursor(Qt.PointingHandCursor)
        self.add_btn.clicked.connect(self.add_requested.emit)
        tb.addWidget(self.add_btn)

        tb.addStretch()

        hint = QLabel("Ctrl+Click multi · Shift+Click range")
        hint.setStyleSheet(
            "color: #5a6378; font-size: 10px; background: transparent;")
        tb.addWidget(hint)

        layout.addWidget(toolbar)

        # ---- Bulk bar ----
        self.bulk_bar = QFrame()
        self.bulk_bar.setStyleSheet("""
            QFrame {
                background: rgba(59, 130, 246, 0.08);
                border-bottom: 1px solid #3b82f6;
            }
        """)
        bb = QHBoxLayout(self.bulk_bar)
        bb.setContentsMargins(20, 8, 20, 8)
        bb.setSpacing(10)

        self.bulk_label = QLabel("0 row terpilih")
        self.bulk_label.setStyleSheet(
            "color: #93c5fd; font-size: 12px; background: transparent;")
        bb.addWidget(self.bulk_label)

        bb.addStretch()

        self.bulk_delete_btn = QPushButton("🗑  Hapus Terpilih")
        self.bulk_delete_btn.setProperty('btnSmall', True)
        self.bulk_delete_btn.setProperty('btnDanger', True)
        self.bulk_delete_btn.setCursor(Qt.PointingHandCursor)
        self.bulk_delete_btn.clicked.connect(
            lambda: self.bulk_delete_requested.emit(
                self.get_selected_indexes()))
        bb.addWidget(self.bulk_delete_btn)

        self.bulk_bar.hide()
        layout.addWidget(self.bulk_bar)

        # ---- Table ----
        self.table = QTableWidget()
        # Install event filter untuk Ctrl+A / Escape di table
        self.table.installEventFilter(self)
        self.table.setColumnCount(6)
        self.table.setHorizontalHeaderLabels([
            "Sel", "#", "Start Time", "End Time", "Description", "Aksi"
        ])
        self.table.verticalHeader().setVisible(False)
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
        header.setSectionResizeMode(2, QHeaderView.Fixed)
        header.setSectionResizeMode(3, QHeaderView.Fixed)
        header.setSectionResizeMode(4, QHeaderView.Stretch)
        header.setSectionResizeMode(5, QHeaderView.Fixed)
        self.table.setColumnWidth(0, 44)
        self.table.setColumnWidth(1, 50)
        self.table.setColumnWidth(2, 120)
        self.table.setColumnWidth(3, 120)
        self.table.setColumnWidth(5, 130)

        self.table.itemChanged.connect(self._on_item_changed)
        self.table.cellClicked.connect(self._on_cell_clicked)

        layout.addWidget(self.table, 1)

        # State
        self._selected = set()
        self._rows = []
        self._issues_by_idx = {}       # idx → list of issues
        self._last_clicked_row = None

    # ============================================================
    # PUBLIC
    # ============================================================

    def populate(self, rows, issues=None):
        """Isi table.

        Args:
            rows: List[TestLogRow]
            issues: List[ValidationIssue] (opsional)
        """
        self._rows = list(rows)

        # Build issue map
        self._issues_by_idx = {}
        if issues:
            for issue in issues:
                self._issues_by_idx.setdefault(issue.row_index, []).append(issue)

        self.table.blockSignals(True)
        self.table.setRowCount(len(rows))

        for r, row in enumerate(rows):
            row_issues = self._issues_by_idx.get(r, [])
            has_error = any(i.is_error for i in row_issues)
            has_warning = any(not i.is_error for i in row_issues)

            # Sel
            chk = QTableWidgetItem()
            chk.setFlags(Qt.ItemIsUserCheckable | Qt.ItemIsEnabled |
                         Qt.ItemIsSelectable)
            chk.setCheckState(
                Qt.Checked if r in self._selected else Qt.Unchecked)
            chk.setTextAlignment(Qt.AlignCenter)
            self.table.setItem(r, 0, chk)

            # #
            num = QTableWidgetItem(str(r + 1))
            num.setForeground(QBrush(QColor(C('text_3'))))
            num.setTextAlignment(Qt.AlignCenter)
            num.setFlags(Qt.ItemIsEnabled | Qt.ItemIsSelectable)
            self.table.setItem(r, 1, num)

            # Start Time
            start_item = QTableWidgetItem(row.start)
            start_item.setFlags(Qt.ItemIsEnabled | Qt.ItemIsSelectable)
            start_item.setForeground(QBrush(QColor(C('text_1'))))
            if has_error:
                start_item.setForeground(QBrush(QColor(C('danger'))))
            self.table.setItem(r, 2, start_item)

            # End Time
            end_item = QTableWidgetItem(row.end)
            end_item.setFlags(Qt.ItemIsEnabled | Qt.ItemIsSelectable)
            end_item.setForeground(QBrush(QColor(C('text_1'))))
            if has_error:
                end_item.setForeground(QBrush(QColor('#ef4444')))
            self.table.setItem(r, 3, end_item)

            # Description
            desc_text = row.description or '—'
            desc_item = QTableWidgetItem(desc_text)
            desc_item.setFlags(Qt.ItemIsEnabled | Qt.ItemIsSelectable)
            if has_warning and not has_error:
                desc_item.setForeground(QBrush(QColor('#f59e0b')))
            self.table.setItem(r, 4, desc_item)

            # Actions
            actions = self._make_action_widget(r)
            self.table.setCellWidget(r, 5, actions)
            self.table.setRowHeight(r, ROW_HEIGHT)

        self.table.blockSignals(False)
        self._update_bulk_bar()

    def get_selected_indexes(self):
        return sorted(self._selected)

    def clear_selection(self):
        self._selected.clear()
        self._last_clicked_row = None
        self._refresh_checkboxes()

    def set_selection(self, indexes):
        self._selected = set(indexes)
        self._refresh_checkboxes()

    def select_row_by_index(self, index: int):
        """Select + highlight satu row.

        Args:
            index: index row di tabel (0-based) — BUKAN original index
        """
        if not (0 <= index < self.table.rowCount()):
            return

        # Set selection = hanya row ini
        self._selected = {index}
        self._refresh_checkboxes()

        # Set current cell + highlight
        self.table.blockSignals(True)
        self.table.clearSelection()
        self.table.setCurrentCell(index, 1)   # kolom 1 = "#"
        self.table.selectRow(index)
        item = self.table.item(index, 1)
        if item:
            self.table.scrollToItem(item)
        self.table.blockSignals(False)

    def _toggle_select_all(self):
        """Toggle: Select All ↔ Deselect All."""
        total = self.table.rowCount()
        if total == 0:
            return

        if len(self._selected) == total:
            # Deselect all
            self._selected.clear()
        else:
            # Select all
            self._selected = set(range(total))

        self._refresh_checkboxes()

    def _select_all_visible(self):
        """Legacy — dipakai Ctrl+A. Selalu select all."""
        for i in range(len(self._rows)):
            self._selected.add(i)
        self._refresh_checkboxes()

    # ============================================================
    # INTERNAL
    # ============================================================

    def _make_action_widget(self, row_idx: int):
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
        edit_btn.clicked.connect(lambda: self.edit_requested.emit(row_idx))
        lo.addWidget(edit_btn)

        del_btn = QPushButton("✕")
        del_btn.setFixedSize(28, 24)
        del_btn.setCursor(Qt.PointingHandCursor)
        del_btn.setToolTip("Hapus")
        del_btn.setStyleSheet(self._action_btn_style(danger=True))
        del_btn.clicked.connect(lambda: self.delete_requested.emit(row_idx))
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

    def _refresh_checkboxes(self):
        self.table.blockSignals(True)
        for r in range(self.table.rowCount()):
            item = self.table.item(r, 0)
            if item:
                item.setCheckState(
                    Qt.Checked if r in self._selected else Qt.Unchecked)
        self.table.blockSignals(False)
        self._update_bulk_bar()

    def _rebuild_from_checkboxes(self):
        self._selected.clear()
        for r in range(self.table.rowCount()):
            item = self.table.item(r, 0)
            if item and item.checkState() == Qt.Checked:
                self._selected.add(r)
        self._update_bulk_bar()

    def _update_bulk_bar(self):
        n = len(self._selected)
        if n > 0:
            self.bulk_label.setText("{} row terpilih".format(n))
            self.bulk_bar.show()
        else:
            self.bulk_bar.hide()

        total = self.table.rowCount()
        if total > 0 and n == total:
            self.select_all_btn.setText("☐  Deselect All")
        else:
            self.select_all_btn.setText("☑  Select All")

        self.selection_changed.emit(n)

    # ============================================================
    # EVENTS
    # ============================================================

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
        if item.checkState() == Qt.Checked:
            self._selected.add(row)
        else:
            self._selected.discard(row)
        self._update_bulk_bar()

    def _on_cell_clicked(self, row, col):
        if col == 0:
            self._last_clicked_row = row
            return

        modifiers = QApplication.keyboardModifiers()
        shift = bool(modifiers & Qt.ShiftModifier)
        ctrl = bool(modifiers & Qt.ControlModifier)

        if shift and self._last_clicked_row is not None:
            a = min(self._last_clicked_row, row)
            b = max(self._last_clicked_row, row)
            self.table.blockSignals(True)
            for r in range(a, b + 1):
                it = self.table.item(r, 0)
                if it:
                    it.setCheckState(Qt.Checked)
            self.table.blockSignals(False)
            self._rebuild_from_checkboxes()

        elif ctrl:
            it = self.table.item(row, 0)
            if it:
                new = (Qt.Unchecked if it.checkState() == Qt.Checked
                       else Qt.Checked)
                it.setCheckState(new)
            self._last_clicked_row = row
            self._rebuild_from_checkboxes()

        else:
            self.table.blockSignals(True)
            for r in range(self.table.rowCount()):
                it = self.table.item(r, 0)
                if it:
                    it.setCheckState(
                        Qt.Checked if r == row else Qt.Unchecked)
            self.table.blockSignals(False)
            self._last_clicked_row = row
            self._rebuild_from_checkboxes()

    def refresh_theme(self):
        """Re-populate table via parent."""
        try:
            parent = self.parent()
            while parent:
                if hasattr(parent, '_refresh'):
                    parent._refresh()
                    return
                parent = parent.parent()
        except Exception:
            pass