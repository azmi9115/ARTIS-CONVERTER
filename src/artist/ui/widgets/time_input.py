"""HH:MM:SS input widget — dengan auto-tab chain."""
from PyQt5.QtWidgets import QWidget, QHBoxLayout, QLineEdit, QLabel
from PyQt5.QtCore import Qt, pyqtSignal, QEvent, QTimer
from PyQt5.QtGui import QIntValidator


def _input_style():
    """Generate input style sesuai theme aktif."""
    from ..theme import C
    return """
        QLineEdit {{
            background: {};
            border: 1px solid {};
            border-radius: 6px;
            padding: 8px 4px;
            color: {};
            font-size: 12px;
            font-family: 'Cascadia Code', 'Consolas', monospace;
        }}
        QLineEdit:focus {{ border-color: {}; }}
        QLineEdit:disabled {{
            color: {};
            background: {};
        }}
    """.format(C('bg_2'), C('border'), C('text_1'),
               C('accent'), C('text_3'), C('bg_3'))

def _sep_style():
    from ..theme import C
    return """
        color: {};
        font-size: 13px;
        font-weight: bold;
        background: transparent;
    """.format(C('text_3'))


class _DigitField(QLineEdit):
    """QLineEdit yang select-all saat fokus masuk."""

    def focusInEvent(self, event):
        super().focusInEvent(event)
        # Select all setelah event loop selesai (agar tidak langsung hilang)
        QTimer.singleShot(0, self.selectAll)


class TimeInput(QWidget):
    """Widget input HH:MM:SS dengan auto-tab.

    Signals:
        changed(h, m, s) — emit saat user selesai ubah suatu field
        completed()      — emit saat field SS selesai diisi (2 digit)
    """

    changed = pyqtSignal(str, str, str)
    completed = pyqtSignal()

    def __init__(self, initial='00:00:00', parent=None):
        super().__init__(parent)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(4)

        self.hh = self._make_field(max_value=23, placeholder='HH')
        self.mm = self._make_field(max_value=59, placeholder='MM')
        self.ss = self._make_field(max_value=59, placeholder='SS')

        layout.addWidget(self.hh, 1)
        layout.addWidget(self._make_label(':'))
        layout.addWidget(self.mm, 1)
        layout.addWidget(self._make_label(':'))
        layout.addWidget(self.ss, 1)

        for field in (self.hh, self.mm, self.ss):
            field.textChanged.connect(self._on_field_text_changed)
            field.editingFinished.connect(self._on_field_editing_finished)

        self.set_value(initial)

    # ================================================================
    # BUILD
    # ================================================================

    def _make_field(self, max_value, placeholder):
        field = _DigitField()
        field.setMaxLength(2)
        field.setPlaceholderText(placeholder)
        field.setAlignment(Qt.AlignCenter)
        field.setValidator(QIntValidator(0, max_value, self))
        field.setStyleSheet(_input_style())
        field.setFixedHeight(34)
        field.setMinimumWidth(38)
        return field

    def _make_label(self, text):
        label = QLabel(text)
        label.setStyleSheet(_sep_style())
        label.setAlignment(Qt.AlignCenter)
        label.setFixedWidth(8)
        return label

    # ================================================================
    # EVENTS
    # ================================================================

    def _on_field_text_changed(self, text):
        sender = self.sender()
        if len(text) == 2:
            if sender == self.hh:
                self.mm.setFocus()
            elif sender == self.mm:
                self.ss.setFocus()
            elif sender == self.ss:
                # Chain selesai — emit completed
                self.completed.emit()

    def _on_field_editing_finished(self):
        """Normalize nilai saat user selesai edit suatu field."""
        self._normalize_fields()
        # Emit changed dengan nilai saat ini
        self.changed.emit(self.hh.text(), self.mm.text(), self.ss.text())

    def _normalize_fields(self):
        """Normalize semua field ke format 2 digit."""
        for field, max_v in ((self.hh, 23), (self.mm, 59), (self.ss, 59)):
            text = field.text().strip()
            if not text:
                continue
            try:
                v = int(text)
                if v > max_v:
                    v = max_v
                normalized = "{:02d}".format(v)
                if field.text() != normalized:
                    field.blockSignals(True)
                    field.setText(normalized)
                    field.blockSignals(False)
            except ValueError:
                field.blockSignals(True)
                field.clear()
                field.blockSignals(False)

    # ================================================================
    # PUBLIC
    # ================================================================

    def set_value(self, value):
        """Set nilai dari string 'HH:MM:SS'. Tidak emit signal."""
        parts = (value or '00:00:00').split(':')
        if len(parts) != 3:
            parts = ['00', '00', '00']

        for field, val in zip((self.hh, self.mm, self.ss), parts):
            field.blockSignals(True)
            field.setText(val)
            field.blockSignals(False)

    def get_value(self):
        """Return 'HH:MM:SS'."""
        try:
            h = int(self.hh.text() or 0)
            m = int(self.mm.text() or 0)
            s = int(self.ss.text() or 0)
            return "{:02d}:{:02d}:{:02d}".format(h, m, s)
        except ValueError:
            return '00:00:00'

    def focus_hh(self):
        """Fokus ke field HH (dipakai untuk auto-tab chain)."""
        self.hh.setFocus()

    def set_disabled(self, disabled):
        for field in (self.hh, self.mm, self.ss):
            field.setDisabled(disabled)

    def is_complete(self) -> bool:
        """Cek apakah semua field (HH, MM, SS) terisi."""
        return bool(
            self.hh.text().strip() and
            self.mm.text().strip() and
            self.ss.text().strip()
        )