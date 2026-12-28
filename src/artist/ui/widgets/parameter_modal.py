"""Modal untuk Add/Edit parameter — theme aware."""
from PyQt5.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit,
    QPushButton, QComboBox,
)
from PyQt5.QtCore import Qt

from ...core.parameter_manager import Parameter
from ..theme import C


class ParameterModal(QDialog):
    """Dialog untuk Add/Edit parameter."""

    def __init__(self, parent=None, parameter: Parameter = None,
                 title: str = "Tambah Parameter",
                 existing_keys: set = None):
        super().__init__(parent)
        self.setWindowTitle(title)
        self.setMinimumWidth(480)
        self.setModal(True)

        self._existing_keys = existing_keys or set()
        self._result_param: Parameter = None

        self.setStyleSheet("""
            QDialog {{ background: {}; }}
            QLabel {{
                color: {};
                font-size: 10px;
                font-weight: bold;
                letter-spacing: 1px;
                background: transparent;
            }}
            QLineEdit, QComboBox {{
                background: {};
                border: 1px solid {};
                border-radius: 6px;
                padding: 8px 10px;
                color: {};
                font-size: 12px;
                font-family: 'Cascadia Code', 'Consolas', monospace;
            }}
            QLineEdit:focus, QComboBox:focus {{
                border-color: {};
            }}
            QLineEdit[invalid="true"] {{
                border-color: {};
            }}
            QComboBox QAbstractItemView {{
                background: {};
                color: {};
                selection-background-color: {};
                selection-color: #ffffff;
                border: 1px solid {};
            }}
        """.format(
            C('bg_1'), C('text_3'),
            C('bg_2'), C('border'), C('text_1'),
            C('accent'), C('danger'),
            C('bg_2'), C('text_1'), C('bg_select'), C('border'),
        ))

        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(14)

        # Key
        layout.addWidget(self._make_label("KEY *"))
        self.key_input = QLineEdit()
        self.key_input.setPlaceholderText("Contoh: 13010, ACW_kg, TIME")
        self.key_input.textChanged.connect(self._validate)
        layout.addWidget(self.key_input)

        self.key_warning = QLabel("")
        self.key_warning.setStyleSheet(
            "color: {}; font-size: 10px; font-weight: normal; "
            "letter-spacing: 0; background: transparent;".format(C('warning')))
        self.key_warning.hide()
        layout.addWidget(self.key_warning)

        # Symbol
        layout.addWidget(self._make_label("SYMBOL *"))
        self.symbol_input = QLineEdit()
        self.symbol_input.setPlaceholderText("Contoh: DALH, %MAC")
        layout.addWidget(self.symbol_input)

        # Par Num + Unit
        row = QHBoxLayout()
        row.setSpacing(12)

        left = QVBoxLayout()
        left.setSpacing(6)
        left.addWidget(self._make_label("PARAMETER NUMBER *"))
        self.parnum_input = QLineEdit()
        self.parnum_input.setPlaceholderText("Contoh: 13010")
        left.addWidget(self.parnum_input)
        row.addLayout(left, 1)

        right = QVBoxLayout()
        right.setSpacing(6)
        right.addWidget(self._make_label("UNIT"))
        self.unit_combo = QComboBox()
        self.unit_combo.setEditable(True)
        self.unit_combo.lineEdit().setPlaceholderText("DEG, LBS, G, N/A...")
        right.addWidget(self.unit_combo)
        row.addLayout(right, 1)

        layout.addLayout(row)
        layout.addStretch()

        # Buttons
        btn_row = QHBoxLayout()
        btn_row.addStretch()

        cancel_btn = QPushButton("Batal")
        cancel_btn.setStyleSheet(self._btn_style('default'))
        cancel_btn.setCursor(Qt.PointingHandCursor)
        cancel_btn.setAutoDefault(False)
        cancel_btn.setDefault(False)
        cancel_btn.clicked.connect(self.reject)
        btn_row.addWidget(cancel_btn)

        self.save_btn = QPushButton("Simpan")
        self.save_btn.setStyleSheet(self._btn_style('primary'))
        self.save_btn.setCursor(Qt.PointingHandCursor)
        self.save_btn.setAutoDefault(False)
        self.save_btn.setDefault(False)
        self.save_btn.clicked.connect(self._on_save)
        btn_row.addWidget(self.save_btn)

        layout.addLayout(btn_row)

        if parameter:
            self.key_input.setText(parameter.key)
            self.symbol_input.setText(parameter.symbol)
            self.parnum_input.setText(parameter.par_num)
            self.unit_combo.setCurrentText(parameter.unit)

        self.key_input.setFocus()

    # ============================================================

    def _make_label(self, text: str) -> QLabel:
        return QLabel(text)

    def _btn_style(self, kind: str) -> str:
        if kind == 'primary':
            return """
                QPushButton {{
                    background: {}; color: #ffffff;
                    border: 1px solid {}; border-radius: 6px;
                    padding: 8px 20px; font-size: 12px; font-weight: bold;
                }}
                QPushButton:hover {{ background: {}; }}
            """.format(C('accent'), C('accent'), C('accent_hover'))
        return """
            QPushButton {{
                background: {}; color: {};
                border: 1px solid {}; border-radius: 6px;
                padding: 8px 20px; font-size: 12px;
            }}
            QPushButton:hover {{ color: {}; background: {}; }}
        """.format(C('bg_3'), C('text_2'), C('border'),
                   C('text_1'), C('bg_2'))

    # ============================================================

    def _validate(self) -> bool:
        key = self.key_input.text().strip()
        has_warning = False

        if key and key in self._existing_keys:
            self.key_warning.setText("⚠ Key ini sudah ada di database")
            self.key_warning.show()
            self.key_input.setProperty('invalid', 'false')
            self.key_input.style().unpolish(self.key_input)
            self.key_input.style().polish(self.key_input)
            has_warning = True
        else:
            self.key_warning.hide()
            self.key_input.setProperty('invalid', 'false')
            self.key_input.style().unpolish(self.key_input)
            self.key_input.style().polish(self.key_input)

        return not has_warning

    def _on_save(self):
        key = self.key_input.text().strip()
        symbol = self.symbol_input.text().strip()
        parnum = self.parnum_input.text().strip()
        unit = self.unit_combo.currentText().strip()

        ok = True
        for field, value in ((self.key_input, key),
                             (self.symbol_input, symbol),
                             (self.parnum_input, parnum)):
            if not value:
                field.setProperty('invalid', 'true')
                field.style().unpolish(field)
                field.style().polish(field)
                ok = False
            else:
                field.setProperty('invalid', 'false')
                field.style().unpolish(field)
                field.style().polish(field)

        if not ok:
            return

        self._result_param = Parameter(key, symbol, parnum, unit)
        self.accept()

    def get_parameter(self) -> Parameter:
        return self._result_param