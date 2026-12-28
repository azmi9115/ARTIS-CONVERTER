"""TestLog Configuration panel — multi-select table."""
from PyQt5.QtWidgets import (
    QFrame, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QTableWidget, QTableWidgetItem, QHeaderView, QAbstractItemView,
    QSizePolicy,
)
from PyQt5.QtCore import Qt, pyqtSignal
from PyQt5.QtGui import QColor


class TestLogConfig(QFrame):
    """Panel TestLog Configuration."""

    convert_clicked = pyqtSignal()
    exit_clicked = pyqtSignal()

    def __init__(self, state, parent=None):
        super().__init__(parent)
        self.state = state
        self._selected = set()   # set of row indexes

        self.setProperty('card', True)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 14, 16, 14)
        layout.setSpacing(12)

        # ---- Header ----
        header = QHBoxLayout()
        title = QLabel("TESTLOG CONFIGURATION")
        title.setProperty('cardTitle', True)
        header.addWidget(title)
        header.addStretch()

        self.counter_label = QLabel("0 / 0 dipilih")
        self.counter_label.setStyleSheet(
            "color: #5a6378; font-size: 14px; background: transparent;"
        )
        header.addWidget(self.counter_label)
        layout.addLayout(header)

        # ---- Toolbar ----
        toolbar = QHBoxLayout()
        toolbar.setSpacing(8)

        self.select_all_btn = QPushButton("Select All")
        self.select_all_btn.setProperty('btnSmall', True)
        self.select_all_btn.setCursor(Qt.PointingHandCursor)
        self.select_all_btn.clicked.connect(self._toggle_select_all)
        toolbar.addWidget(self.select_all_btn)

        self.clear_btn = QPushButton("Clear")
        self.clear_btn.setProperty('btnSmall', True)
        self.clear_btn.setCursor(Qt.PointingHandCursor)
        self.clear_btn.clicked.connect(self._clear_selection)
        toolbar.addWidget(self.clear_btn)

        toolbar.addStretch()

        hint = QLabel("Klik baris untuk memilih · Select All / Clear")
        hint.setStyleSheet(
            "color: #5a6378; font-size: 10px; background: transparent;"
        )
        toolbar.addWidget(hint)
        layout.addLayout(toolbar)

        # ---- Info (empty state) ----
        self.info_label = QLabel("")
        self.info_label.setStyleSheet("""
            color: #5a6378;
            font-size: 11px;
            border: 1px dashed #2a3140;
            border-radius: 6px;
            padding: 30px;
            background: #1c212b;
        """)
        self.info_label.setAlignment(Qt.AlignCenter)
        self.info_label.hide()
        layout.addWidget(self.info_label)

        # ---- Table ----
        self.table = QTableWidget()
        self.table.setColumnCount(5)
        self.table.setHorizontalHeaderLabels(
            ["Sel", "#", "Start Time", "End Time", "Description"]
        )
        self.table.verticalHeader().setVisible(False)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.setAlternatingRowColors(True)
        self.table.setStyleSheet("""
            QTableWidget {
                background: #1c212b;
                alternate-background-color: #181d26;
                gridline-color: #232936;
                border: 1px solid #2a3140;
                border-radius: 6px;
                color: #8b95a8;
                selection-background-color: #1e3a5f;
                selection-color: #e8ecf3;
            }
            QTableWidget::item {
                padding: 6px 10px;
                border: none;
            }
            QTableWidget::item:selected {
                background: #1e3a5f;
                color: #e8ecf3;
            }
            QHeaderView::section {
                background: #232936;
                color: #5a6378;
                border: none;
                border-bottom: 1px solid #2a3140;
                padding: 8px 10px;
                font-size: 10px;
                font-weight: bold;
            }
        """)

        header_view = self.table.horizontalHeader()
        header_view.setSectionResizeMode(0, QHeaderView.Fixed)
        header_view.setSectionResizeMode(1, QHeaderView.Fixed)
        header_view.setSectionResizeMode(2, QHeaderView.ResizeToContents)
        header_view.setSectionResizeMode(3, QHeaderView.ResizeToContents)
        header_view.setSectionResizeMode(4, QHeaderView.Stretch)
        self.table.setColumnWidth(0, 44)
        self.table.setColumnWidth(1, 44)

        self.table.cellClicked.connect(self._on_cell_clicked)
        self.table.itemChanged.connect(self._on_item_changed)

        self.table.setMinimumHeight(220)
        layout.addWidget(self.table)

        # ---- Action bar ----
        action_bar = QHBoxLayout()
        action_bar.setContentsMargins(0, 8, 0, 0)
        action_bar.setSpacing(10)

        self.exit_btn = QPushButton("✘ Exit")
        self.exit_btn.setProperty('btnDanger', True)
        self.exit_btn.setCursor(Qt.PointingHandCursor)
        self.exit_btn.setMinimumHeight(38)
        self.exit_btn.clicked.connect(self.exit_clicked.emit)
        action_bar.addWidget(self.exit_btn)

        action_bar.addStretch()

        self.convert_btn = QPushButton("✔ Convert")
        self.convert_btn.setProperty('btnSuccess', True)
        self.convert_btn.setCursor(Qt.PointingHandCursor)
        self.convert_btn.setMinimumHeight(38)
        self.convert_btn.setMinimumWidth(150)
        self.convert_btn.setEnabled(False)
        self.convert_btn.clicked.connect(self.convert_clicked.emit)
        action_bar.addWidget(self.convert_btn)

        layout.addLayout(action_bar)

        # ---- State signals ----
        self.state.testlog_changed.connect(self._on_testlog_changed)

        self._refresh()

    # ================================================================
    # PUBLIC
    # ================================================================

    def get_selected_indexes(self):
        return sorted(self._selected)

    def get_selected_rows(self):
        return [self.state.testlog_rows[i] for i in sorted(self._selected)
                if 0 <= i < len(self.state.testlog_rows)]

    # ================================================================
    # REFRESH
    # ================================================================

    def _on_testlog_changed(self):
        # Reset selection saat TestLog baru dimuat
        self._selected.clear()
        self._refresh()

    def _refresh(self):
        rows = self.state.testlog_rows
        n = len(rows)

        # Kosong?
        if n == 0:
            self.table.setRowCount(0)
            self.table.hide()
            self.info_label.setText(
                "Belum ada TestLog.\n\n"
                "Klik folder operasi di tree (auto-load) atau gunakan\n"
                "tombol Import CSV di sidebar."
            )
            self.info_label.show()
            self._update_counter()
            return

        self.info_label.hide()
        self.table.show()

        # Populate
        self.table.blockSignals(True)
        self.table.setRowCount(n)

        for i, row in enumerate(rows):
            # Checkbox
            chk = QTableWidgetItem()
            chk.setFlags(
                Qt.ItemIsUserCheckable | Qt.ItemIsEnabled | Qt.ItemIsSelectable
            )
            chk.setCheckState(
                Qt.Checked if i in self._selected else Qt.Unchecked
            )
            chk.setTextAlignment(Qt.AlignCenter)
            self.table.setItem(i, 0, chk)

            # Number
            num = QTableWidgetItem(str(i + 1))
            num.setFlags(Qt.ItemIsEnabled | Qt.ItemIsSelectable)
            num.setForeground(QColor('#5a6378'))
            num.setTextAlignment(Qt.AlignCenter)
            self.table.setItem(i, 1, num)

            # Start
            start = QTableWidgetItem(row.start)
            start.setFlags(Qt.ItemIsEnabled | Qt.ItemIsSelectable)
            self.table.setItem(i, 2, start)

            # End
            end = QTableWidgetItem(row.end)
            end.setFlags(Qt.ItemIsEnabled | Qt.ItemIsSelectable)
            self.table.setItem(i, 3, end)

            # Description
            desc = QTableWidgetItem(row.description)
            desc.setFlags(Qt.ItemIsEnabled | Qt.ItemIsSelectable)
            self.table.setItem(i, 4, desc)

        self.table.blockSignals(False)
        self._update_counter()

    def _update_counter(self):
        n = len(self._selected)
        total = len(self.state.testlog_rows)
        self.counter_label.setText(
            "{} / {} dipilih".format(n, total)
        )

        # Action button
        if n == 0:
            self.convert_btn.setEnabled(False)
            self.convert_btn.setText("✔ Convert")
        elif n == 1:
            self.convert_btn.setEnabled(True)
            self.convert_btn.setText("✔ Convert")
        else:
            self.convert_btn.setEnabled(True)
            self.convert_btn.setText("✔✔ Batch ({})".format(n))

        # Select All button label
        if n == total and total > 0:
            self.select_all_btn.setText("Deselect All")
        else:
            self.select_all_btn.setText("Select All")

    # ================================================================
    # EVENTS
    # ================================================================

    def _on_cell_clicked(self, row, col):
        if col == 0:
            # Qt handle checkbox langsung
            return
        # Toggle checkbox row
        chk = self.table.item(row, 0)
        if chk is None:
            return
        new_state = (
            Qt.Unchecked if chk.checkState() == Qt.Checked else Qt.Checked
        )
        chk.setCheckState(new_state)

    def _on_item_changed(self, item):
        if item is None or item.column() != 0:
            return
        row = item.row()
        if item.checkState() == Qt.Checked:
            self._selected.add(row)
        else:
            self._selected.discard(row)
        self._update_counter()

    def _toggle_select_all(self):
        total = len(self.state.testlog_rows)
        if len(self._selected) == total and total > 0:
            self._selected.clear()
        else:
            self._selected = set(range(total))
        self._refresh()

    def _clear_selection(self):
        self._selected.clear()
        self._refresh()