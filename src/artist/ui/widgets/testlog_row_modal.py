"""Modal untuk Add/Edit TestLog row — theme aware."""
from PyQt5.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit, QPushButton,
)
from PyQt5.QtCore import Qt, QTimer

from ...core.testlog_parser import _is_valid_time
from ...core.time_utils import looks_like_midnight_range
from .time_input import TimeInput
from ..theme import C


class TestLogRowModal(QDialog):

    def __init__(self, parent=None, row=None, title="Tambah Row"):
        super().__init__(parent)
        self.setWindowTitle(title)
        self.setMinimumWidth(500)
        self.setModal(True)

        self._result: dict = None
        self._row = row

        self.setStyleSheet("""
            QDialog {{ background: {}; }}
            QLabel {{
                color: {};
                font-size: 10px;
                font-weight: bold;
                letter-spacing: 1px;
                background: transparent;
            }}
            QLineEdit {{
                background: {};
                border: 1px solid {};
                border-radius: 6px;
                padding: 8px 10px;
                color: {};
                font-size: 12px;
            }}
            QLineEdit:focus {{ border-color: {}; }}
            QLineEdit[invalid="true"] {{ border-color: {}; }}
        """.format(
            C('bg_1'), C('text_3'),
            C('bg_2'), C('border'), C('text_1'),
            C('accent'), C('danger'),
        ))

        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(14)

        time_row = QHBoxLayout()
        time_row.setSpacing(20)

        left = QVBoxLayout()
        left.setSpacing(6)
        left.addWidget(QLabel("START TIME *"))
        self.start_input = TimeInput(initial='00:00:00')
        self.start_input.changed.connect(self._on_field_changed)
        self.start_input.completed.connect(self._on_start_completed)
        left.addWidget(self.start_input)
        time_row.addLayout(left, 1)

        right = QVBoxLayout()
        right.setSpacing(6)
        right.addWidget(QLabel("END TIME *"))
        self.end_input = TimeInput(initial='00:00:00')
        self.end_input.changed.connect(self._on_field_changed)
        self.end_input.completed.connect(self._on_end_completed)
        right.addWidget(self.end_input)
        time_row.addLayout(right, 1)

        layout.addLayout(time_row)

        self.time_warning = QLabel("")
        self.time_warning.setStyleSheet(
            "color: {}; font-size: 10px; font-weight: normal; "
            "letter-spacing: 0; background: transparent;".format(C('danger')))
        self.time_warning.hide()
        layout.addWidget(self.time_warning)

        layout.addWidget(QLabel("DESCRIPTION *"))
        self.desc_input = QLineEdit()
        self.desc_input.setPlaceholderText("Contoh: Trim check & Flap")
        self.desc_input.textChanged.connect(self._on_field_changed)
        layout.addWidget(self.desc_input)

        layout.addStretch()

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

        if row:
            # Jam yang tidak terbaca dikosongkan supaya wajib diisi ulang
            self.start_input.set_value(row.start if _is_valid_time(row.start) else '::')
            self.end_input.set_value(row.end if _is_valid_time(row.end) else '::')
            self.desc_input.setText(row.description)

        self._validate()
        QTimer.singleShot(50, self.start_input.focus_hh)

    # ============================================================

    def _btn_style(self, kind: str) -> str:
        if kind == 'primary':
            return """
                QPushButton {{
                    background: {}; color: white;
                    border: 1px solid {}; border-radius: 6px;
                    padding: 8px 20px; font-size: 12px; font-weight: bold;
                }}
                QPushButton:hover:enabled {{ background: {}; }}
                QPushButton:disabled {{
                    background: {}; color: {};
                    border-color: {};
                }}
            """.format(C('accent'), C('accent'), C('accent_hover'),
                       C('bg_3'), C('text_3'), C('border'))
        return """
            QPushButton {{
                background: {}; color: {};
                border: 1px solid {}; border-radius: 6px;
                padding: 8px 20px; font-size: 12px;
            }}
            QPushButton:hover {{ color: {}; background: {}; }}
        """.format(C('bg_3'), C('text_2'), C('border'),
                   C('text_1'), C('bg_2'))

    def _set_invalid(self, widget, invalid: bool):
        widget.setProperty('invalid', 'true' if invalid else 'false')
        widget.style().unpolish(widget)
        widget.style().polish(widget)

    # ============================================================

    def _on_start_completed(self):
        self.end_input.focus_hh()

    def _on_end_completed(self):
        self.desc_input.setFocus()
        self.desc_input.selectAll()

    def _on_field_changed(self, *args):
        self._validate()

    def _validate(self) -> bool:
        errors = []
        note = ''

        start_complete = self.start_input.is_complete()
        end_complete = self.end_input.is_complete()
        desc = self.desc_input.text().strip()

        if not start_complete:
            errors.append("Start time belum lengkap")
        if not end_complete:
            errors.append("End time belum lengkap")
        if not desc:
            errors.append("Description wajib diisi")

        if start_complete and end_complete:
            start = self.start_input.get_value()
            end = self.end_input.get_value()
            if looks_like_midnight_range(start, end):
                note = "Rentang melewati tengah malam ({} → {})".format(start, end)
            elif start >= end:
                errors.append(
                    "Start ({}) harus < End ({})".format(start, end))

        self._set_invalid(self.desc_input, not desc)

        if errors:
            self.time_warning.setText("⚠ " + " · ".join(errors))
            self.time_warning.show()
            self.save_btn.setEnabled(False)
            return False

        self.time_warning.setText("ⓘ " + note if note else "")
        self.time_warning.setVisible(bool(note))
        self.save_btn.setEnabled(True)
        return True

    def _on_save(self):
        if not self._validate():
            return

        self._result = {
            'start': self.start_input.get_value(),
            'end': self.end_input.get_value(),
            'description': self.desc_input.text().strip(),
        }
        self.accept()

    def get_result(self) -> dict:
        return self._result