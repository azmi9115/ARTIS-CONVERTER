"""Reusable widgets untuk Settings Dialog."""
from PyQt5.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit,
    QComboBox, QCheckBox, QSpinBox, QPushButton, QFrame,
    QScrollArea, QFileDialog, QRadioButton, QButtonGroup,
    QTableWidget, QTableWidgetItem, QHeaderView, QAbstractItemView,
    QSizePolicy,
)
from PyQt5.QtCore import Qt, pyqtSignal
from PyQt5.QtGui import QColor, QFont

from ..theme import C


# ============================================================
# SECTION HEADER
# ============================================================

class SettingsSection(QFrame):
    """Section dengan title + content area."""

    def __init__(self, title: str, description: str = '', parent=None):
        super().__init__(parent)
        from ..theme import C

        self.setStyleSheet("""
            QFrame {{ background: transparent; border: none; }}
        """)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(12)

        # Title
        title_label = QLabel(title.upper())
        title_label.setStyleSheet("""
            color: {};
            font-size: 10px;
            font-weight: bold;
            letter-spacing: 1px;
            background: transparent;
        """.format(C('text_3')))
        layout.addWidget(title_label)

        if description:
            desc = QLabel(description)
            desc.setStyleSheet("""
                color: {};
                font-size: 11px;
                background: transparent;
            """.format(C('text_3')))
            desc.setWordWrap(True)
            layout.addWidget(desc)

        self.content = QVBoxLayout()
        self.content.setContentsMargins(0, 4, 0, 0)
        self.content.setSpacing(10)
        layout.addLayout(self.content)

        divider = QFrame()
        divider.setFixedHeight(1)
        divider.setStyleSheet("background: {};".format(C('border')))
        layout.addWidget(divider)

    def add_widget(self, widget: QWidget):
        self.content.addWidget(widget)

    def add_layout(self, layout):
        self.content.addLayout(layout)


# ============================================================
# SETTING ROW (label + control)
# ============================================================

class SettingRow(QWidget):
    """Satu baris setting: label di kiri, control di kanan."""

    def __init__(self, label: str, control: QWidget,
                 hint: str = '', parent=None):
        super().__init__(parent)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(16)

        # Label + hint
        left = QVBoxLayout()
        left.setSpacing(2)

        lbl = QLabel(label)
        lbl.setStyleSheet("""
            color: {};
            font-size: 12px;
            background: transparent;
        """.format(C('text_1')))
        left.addWidget(lbl)

        if hint:
            hint_lbl = QLabel(hint)
            hint_lbl.setStyleSheet("""
                color: {};
                font-size: 10px;
                background: transparent;
            """.format(C('text_3')))
            hint_lbl.setWordWrap(True)
            left.addWidget(hint_lbl)

        layout.addLayout(left, 2)
        layout.addWidget(control, 3)


# ============================================================
# PATH SELECTOR (line edit + browse button)
# ============================================================

class PathSelector(QWidget):
    """Input path dengan tombol Browse."""

    changed = pyqtSignal(str)

    def __init__(self, mode: str = 'dir', placeholder: str = '',
                 parent=None):
        super().__init__(parent)
        self._mode = mode  # 'dir' atau 'file'

        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(6)

        self.input = QLineEdit()
        self.input.setPlaceholderText(placeholder or "(belum dipilih)")
        self.input.setMinimumWidth(320)   # ← anti-clip
        self.input.setStyleSheet("""
            QLineEdit {
                background: #1c212b;
                border: 1px solid #2a3140;
                border-radius: 6px;
                padding: 8px 10px;
                color: #e8ecf3;
                font-size: 11px;
                font-family: 'Cascadia Code', 'Consolas', monospace;
            }
            QLineEdit:focus { border-color: #3b82f6; }
        """)
        self.input.textChanged.connect(self.changed.emit)
        layout.addWidget(self.input, 1)

        browse_btn = QPushButton("📂")
        browse_btn.setFixedWidth(38)
        browse_btn.setCursor(Qt.PointingHandCursor)
        browse_btn.setStyleSheet("""
            QPushButton {
                background: #232936;
                color: #e8ecf3;
                border: 1px solid #2a3140;
                border-radius: 6px;
                padding: 8px;
                font-size: 12px;
            }
            QPushButton:hover { background: #1c212b; }
        """)
        browse_btn.clicked.connect(self._browse)
        layout.addWidget(browse_btn)

    def _browse(self):
        from pathlib import Path
        current = self.input.text().strip()
        start = current if current and Path(current).exists() else str(Path.home())

        if self._mode == 'dir':
            path = QFileDialog.getExistingDirectory(
                self, "Pilih Folder", start)
        else:
            path, _ = QFileDialog.getOpenFileName(
                self, "Pilih File", start)
        if path:
            self.input.setText(path)

    def value(self) -> str:
        return self.input.text().strip()

    def set_value(self, v: str):
        self.input.setText(v or '')


# ============================================================
# KEY-VALUE EDITOR (untuk aircraft → db_map)
# ============================================================

class KeyValueEditor(QFrame):
    """Editor tabel key-value (2 kolom)."""

    changed = pyqtSignal()

    def __init__(self, key_label: str = 'Key',
                 value_label: str = 'Value',
                 value_mode: str = 'text', parent=None):
        
        self._value_mode = value_mode   # 'text' | 'file_art' | 'file_dir'
        super().__init__(parent)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(6)

        self.table = QTableWidget()
        self.table.setColumnCount(2)
        self.table.setHorizontalHeaderLabels([key_label, value_label])
        self.table.verticalHeader().setVisible(False)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        if self._value_mode == 'text':
            self.table.setEditTriggers(
                QAbstractItemView.DoubleClicked |
                QAbstractItemView.EditKeyPressed |
                QAbstractItemView.AnyKeyPressed)
        else:
            # Kolom Key tetap editable, kolom Value tidak
            self.table.setEditTriggers(
                QAbstractItemView.DoubleClicked |
                QAbstractItemView.EditKeyPressed |
                QAbstractItemView.AnyKeyPressed)
        self.table.setAlternatingRowColors(True)
        self.table.setMinimumHeight(160)
        self.table.setStyleSheet("""
            QTableWidget {
                background: #1c212b;
                alternate-background-color: #181d26;
                gridline-color: #232936;
                border: 1px solid #2a3140;
                border-radius: 6px;
                color: #e8ecf3;
                font-size: 11px;
                font-family: 'Cascadia Code', 'Consolas', monospace;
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
        # Row height lebih besar + no padding di item (untuk editor tanpa clip)
        self.table.verticalHeader().setDefaultSectionSize(50)
        self.table.verticalHeader().setMinimumSectionSize(50)

        header = self.table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.Stretch)
        header.setSectionResizeMode(1, QHeaderView.Stretch)
        self.table.itemChanged.connect(self._on_item_changed)
        self.table.cellClicked.connect(self._on_cell_clicked)
        layout.addWidget(self.table)

        # Buttons
        btn_row = QHBoxLayout()
        btn_row.setSpacing(6)

        add_btn = QPushButton("＋  Tambah")
        add_btn.setProperty('btnSmall', True)
        add_btn.setCursor(Qt.PointingHandCursor)
        add_btn.setStyleSheet(self._btn_style())
        add_btn.clicked.connect(self._add_row)
        btn_row.addWidget(add_btn)

        del_btn = QPushButton("✕  Hapus")
        del_btn.setProperty('btnSmall', True)
        del_btn.setCursor(Qt.PointingHandCursor)
        del_btn.setStyleSheet(self._btn_style(danger=True))
        del_btn.clicked.connect(self._remove_row)
        btn_row.addWidget(del_btn)

        btn_row.addStretch()
        layout.addLayout(btn_row)

    def _btn_style(self, danger: bool = False):
        if danger:
            return """
                QPushButton {
                    background: #232936; color: #8b95a8;
                    border: 1px solid #2a3140;
                    border-radius: 5px;
                    padding: 5px 10px;
                    font-size: 11px;
                }
                QPushButton:hover {
                    color: #ef4444; border-color: #ef4444;
                }
            """
        return """
            QPushButton {
                background: #232936; color: #e8ecf3;
                border: 1px solid #2a3140;
                border-radius: 5px;
                padding: 5px 10px;
                font-size: 11px;
            }
            QPushButton:hover { background: #1c212b; }
        """

    def _add_row(self):
        row = self.table.rowCount()
        self.table.insertRow(row)
        self.table.setItem(row, 0, QTableWidgetItem(""))
        self.table.setItem(row, 1, QTableWidgetItem(""))
        self.table.setCurrentCell(row, 0)
        self.table.editItem(self.table.item(row, 0))
        self.changed.emit()

    def _remove_row(self):
        row = self.table.currentRow()
        if row >= 0:
            self.table.removeRow(row)
            self.changed.emit()

    def _on_item_changed(self, item):
        self.changed.emit()

    def _on_cell_clicked(self, row, col):
        """Kalau Value column diklik & mode file → buka dialog."""
        if col != 1:
            return
        if self._value_mode == 'text':
            return

        # Ambil nilai sekarang sebagai starting point
        current = ''
        item = self.table.item(row, 1)
        if item:
            current = item.text().strip()

        from pathlib import Path

        # Default: software parameter path
        try:
            from ...core.paths import USER_PARAMETERS_DIR
            start_dir = str(USER_PARAMETERS_DIR) \
                if USER_PARAMETERS_DIR.exists() else str(Path.home())
        except Exception:
            start_dir = str(Path.home())

        # Override kalau ada file existing yang valid
        if current:
            p = Path(current)
            if p.exists():
                start_dir = str(p.parent if p.is_file() else p)

        if self._value_mode == 'file_art':
            path, _ = QFileDialog.getOpenFileName(
                self, "Pilih File Parameter DB",
                start_dir,
                "Parameter Files (*.art *.csv);;All Files (*)")
        elif self._value_mode == 'file_dir':
            path = QFileDialog.getExistingDirectory(
                self, "Pilih Folder", start_dir)
        else:
            return

        if not path:
            return

        # Set cell value
        if item is None:
            item = QTableWidgetItem("")
            self.table.setItem(row, 1, item)
        item.setText(path)
        self.changed.emit()

    def set_data(self, data: dict):
        """Set dari dict."""
        self.table.blockSignals(True)
        self.table.setRowCount(0)
        for k, v in data.items():
            row = self.table.rowCount()
            self.table.insertRow(row)
            self.table.setItem(row, 0, QTableWidgetItem(str(k)))
            self.table.setItem(row, 1, QTableWidgetItem(str(v)))
        self.table.blockSignals(False)

    def get_data(self) -> dict:
        result = {}
        for row in range(self.table.rowCount()):
            k_item = self.table.item(row, 0)
            v_item = self.table.item(row, 1)
            if not k_item or not v_item:
                continue
            k = k_item.text().strip()
            v = v_item.text().strip()
            if k:
                result[k] = v
        return result

    def refresh_theme(self):
        """Update QTableWidgetItem colors."""
        from ..theme import C
        from PyQt5.QtGui import QColor, QBrush

        self.table.blockSignals(True)       # ganti warna bukan perubahan data
        for row in range(self.table.rowCount()):
            for col in range(self.table.columnCount()):
                item = self.table.item(row, col)
                if item:
                    item.setForeground(QBrush(QColor(C('text_1'))))
        self.table.blockSignals(False)
        self.table.viewport().update()

# ============================================================
# LIST EDITOR (untuk aircraft list, dll)
# ============================================================

class ListEditor(QFrame):
    """Editor list of strings."""

    changed = pyqtSignal()

    def __init__(self, placeholder: str = 'Tambahkan item...',
                 parent=None):
        super().__init__(parent)
        self._placeholder = placeholder

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(6)

        # Input row
        input_row = QHBoxLayout()
        input_row.setSpacing(6)

        self.input = QLineEdit()
        self.input.setPlaceholderText(placeholder)
        self.input.setStyleSheet("""
            QLineEdit {
                background: #1c212b;
                border: 1px solid #2a3140;
                border-radius: 6px;
                padding: 6px 10px;
                color: #e8ecf3;
                font-size: 12px;
            }
            QLineEdit:focus { border-color: #3b82f6; }
        """)
        self.input.returnPressed.connect(self._add_item)
        input_row.addWidget(self.input, 1)

        add_btn = QPushButton("＋")
        add_btn.setFixedWidth(38)
        add_btn.setCursor(Qt.PointingHandCursor)
        add_btn.setStyleSheet("""
            QPushButton {
                background: #232936; color: #e8ecf3;
                border: 1px solid #2a3140;
                border-radius: 6px;
                padding: 6px;
                font-size: 13px;
                font-weight: bold;
            }
            QPushButton:hover { background: #1c212b; }
        """)
        add_btn.clicked.connect(self._add_item)
        input_row.addWidget(add_btn)

        layout.addLayout(input_row)

        # List
        from PyQt5.QtWidgets import QListWidget, QListWidgetItem
        self.list = QListWidget()
        self.list.setMinimumHeight(120)
        self.list.setStyleSheet("""
            QListWidget {
                background: #1c212b;
                border: 1px solid #2a3140;
                border-radius: 6px;
                padding: 4px;
                outline: none;
            }
            QListWidget::item {
                padding: 6px 10px;
                color: #e8ecf3;
                font-size: 12px;
                border-radius: 4px;
            }
            QListWidget::item:selected {
                background: #1e3a5f;
            }
        """)
        self.list.itemChanged.connect(self.changed.emit)
        layout.addWidget(self.list)

        # Remove button
        remove_btn = QPushButton("✕  Hapus Terpilih")
        remove_btn.setProperty('btnSmall', True)
        remove_btn.setCursor(Qt.PointingHandCursor)
        remove_btn.setStyleSheet("""
            QPushButton {
                background: #232936; color: #8b95a8;
                border: 1px solid #2a3140;
                border-radius: 5px;
                padding: 5px 10px;
                font-size: 11px;
            }
            QPushButton:hover {
                color: #ef4444; border-color: #ef4444;
            }
        """)
        remove_btn.clicked.connect(self._remove_selected)
        layout.addWidget(remove_btn)

    def _add_item(self):
        from PyQt5.QtWidgets import QListWidgetItem
        text = self.input.text().strip()
        if not text:
            return
        item = QListWidgetItem(text)
        item.setFlags(item.flags() | Qt.ItemIsEditable)
        self.list.addItem(item)
        self.input.clear()
        self.changed.emit()

    def _remove_selected(self):
        for item in self.list.selectedItems():
            self.list.takeItem(self.list.row(item))
        self.changed.emit()

    def set_data(self, items):
        from PyQt5.QtWidgets import QListWidgetItem
        self.list.blockSignals(True)
        self.list.clear()
        for s in items:
            item = QListWidgetItem(str(s))
            item.setFlags(item.flags() | Qt.ItemIsEditable)
            self.list.addItem(item)
        self.list.blockSignals(False)

    def get_data(self):
        return [self.list.item(i).text() for i in range(self.list.count())]
    
    def refresh_theme(self):
        """Update QListWidgetItem colors."""
        from ..theme import C
        from PyQt5.QtGui import QColor, QBrush

        for i in range(self.list.count()):
            item = self.list.item(i)
            if item:
                item.setForeground(QBrush(QColor(C('text_1'))))
