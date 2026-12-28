"""Slice Configuration card."""
from PyQt5.QtWidgets import (
    QFrame, QVBoxLayout, QHBoxLayout, QLabel,
    QLineEdit, QPushButton, QGridLayout, QSizePolicy,
)
from PyQt5.QtCore import Qt, pyqtSignal

from ...core.time_utils import timeline_seconds
from .time_input import TimeInput


class SliceConfig(QFrame):
    """Panel Slice Configuration."""

    convert_clicked = pyqtSignal()
    exit_clicked = pyqtSignal()

    def __init__(self, state, parent=None):
        super().__init__(parent)
        self.state = state
        self.setProperty('card', True)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 14, 16, 14)
        layout.setSpacing(14)

        # -------- Header --------
        header = QHBoxLayout()
        title = QLabel("SLICE CONFIGURATION")
        title.setProperty('cardTitle', True)
        header.addWidget(title)
        header.addStretch()

        self.validation_label = QLabel("")
        self.validation_label.setStyleSheet(
            "color: #5a6378; font-size: 10px; background: transparent;"
        )
        header.addWidget(self.validation_label)
        layout.addLayout(header)

        # -------- Grid --------
        grid = QGridLayout()
        grid.setHorizontalSpacing(40)
        grid.setVerticalSpacing(14)
        grid.setContentsMargins(0, 0, 0, 0)

        # Row 0: labels
        start_label = QLabel("START TIME")
        start_label.setProperty('subtitle', True)
        grid.addWidget(start_label, 0, 0)

        end_label = QLabel("END TIME")
        end_label.setProperty('subtitle', True)
        grid.addWidget(end_label, 0, 1)

        rate_label = QLabel("RATE (auto)")
        rate_label.setProperty('subtitle', True)
        grid.addWidget(rate_label, 0, 2)

        # Row 1: inputs
        self.start_input = TimeInput(initial=state.manual_start)
        self.start_input.setMinimumWidth(140)
        self.start_input.changed.connect(self._on_start_changed)
        self.start_input.completed.connect(self._on_start_completed)
        grid.addWidget(self.start_input, 1, 0)

        self.end_input = TimeInput(initial=state.manual_end)
        self.end_input.setMinimumWidth(140)
        self.end_input.changed.connect(self._on_end_changed)
        self.end_input.completed.connect(self._on_end_completed)
        grid.addWidget(self.end_input, 1, 1)

        self.rate_input = QLineEdit()
        self.rate_input.setReadOnly(True)
        self.rate_input.setPlaceholderText("—")
        self.rate_input.setStyleSheet("""
            QLineEdit {
                background: #232936;
                border: 1px solid #2a3140;
                border-radius: 6px;
                padding: 8px 10px;
                color: #8b95a8;
                font-size: 12px;
                font-family: 'Cascadia Code', 'Consolas', monospace;
            }
        """)
        self.rate_input.setFixedHeight(34)
        self.rate_input.setMinimumWidth(90)
        grid.addWidget(self.rate_input, 1, 2)

        # Row 2: description label
        desc_label = QLabel("DESCRIPTION")
        desc_label.setProperty('subtitle', True)
        grid.addWidget(desc_label, 2, 0, 1, 3)

        # Row 3: description input
        self.desc_input = QLineEdit()
        self.desc_input.setPlaceholderText(
            "Contoh: AEO Drag Polar F10 S90"
        )
        self.desc_input.setStyleSheet("""
            QLineEdit {
                background: #1c212b;
                border: 1px solid #2a3140;
                border-radius: 6px;
                padding: 8px 10px;
                color: #e8ecf3;
                font-size: 12px;
            }
            QLineEdit:focus { border-color: #3b82f6; }
            QLineEdit:disabled {
                color: #5a6378;
                background: #232936;
            }
        """)
        self.desc_input.setFixedHeight(34)
        self.desc_input.textChanged.connect(self._on_desc_changed)
        grid.addWidget(self.desc_input, 3, 0, 1, 3)

        grid.setColumnStretch(0, 1)
        grid.setColumnStretch(1, 1)
        grid.setColumnStretch(2, 1)
        layout.addLayout(grid)

        # -------- Action bar --------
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
        self.convert_btn.clicked.connect(self._on_convert_btn)
        action_bar.addWidget(self.convert_btn)

        layout.addLayout(action_bar)

        # -------- Signals --------
        self.state.source_changed.connect(self._on_source_changed)
        self.state.description_changed.connect(self._on_state_desc_changed)
        self.state.options_changed.connect(self._on_options_changed)
        self.state.mode_changed.connect(self._on_mode_changed)
        self.state.manual_start_changed.connect(self._on_state_start_changed)
        self.state.manual_end_changed.connect(self._on_state_end_changed)

        self._refresh_from_state()

    # ================================================================
    # STATE SYNC
    # ================================================================

    def _refresh_from_state(self):
        self.start_input.set_value(self.state.manual_start)
        self.end_input.set_value(self.state.manual_end)

        if self.state.source:
            self.rate_input.setText("{} Hz".format(self.state.source.rate))
        else:
            self.rate_input.setText("")

        self.desc_input.blockSignals(True)
        self.desc_input.setText(self.state.description)
        self.desc_input.blockSignals(False)

        full_time = self.state.options.full_time and self.state.mode == 'manual'
        self.start_input.set_disabled(full_time)
        self.end_input.set_disabled(full_time)
        self.desc_input.setDisabled(full_time)

        if full_time:
            self.desc_input.blockSignals(True)
            self.desc_input.setText("Fulltime")
            self.desc_input.blockSignals(False)

        self._validate_time_range()

    # ================================================================
    # VALIDATION
    # ================================================================

    def _validate_time_range(self):
        """Validasi waktu terhadap first/last time file sumber."""
        src = self.state.source

        if src is None:
            self.validation_label.setText("")
            return

        first = getattr(src, 'first_time', '') or ''
        last = getattr(src, 'last_time', '') or ''

        if not first or not last:
            self.validation_label.setText("")
            return

        # Bandingkan HH:MM:SS saja
        first_hms = first.split('.')[0]
        last_hms = last.split('.')[0]
        start = self.state.manual_start
        end = self.state.manual_end

        errors = []

        def pos(t):
            return timeline_seconds(t, first, last, src.crosses_midnight)

        if pos(start) < pos(first):
            errors.append("Start < file start ({})".format(first_hms))
        if pos(end) > pos(last):
            errors.append("End > file end ({})".format(last_hms))
        if pos(start) >= pos(end):
            errors.append("Start harus < End")

        if errors:
            self.validation_label.setText("⚠ " + " · ".join(errors))
            self.validation_label.setStyleSheet(
                "color: #ef4444; font-size: 10px; background: transparent;"
            )
        else:
            self.validation_label.setText(
                "✓ {} → {} (dari file{})".format(
                    first_hms, last_hms,
                    ", lewat tengah malam" if src.crosses_midnight else "")
            )
            self.validation_label.setStyleSheet(
                "color: #10b981; font-size: 10px; background: transparent;"
            )

    # ================================================================
    # UI HANDLERS
    # ================================================================

    def _on_convert_btn(self):
        # Pastikan jam yang sedang diketik ikut terpakai
        if not self._is_full_time():
            self.start_input.commit()
            self.end_input.commit()
        self.convert_clicked.emit()

    def _is_full_time(self) -> bool:
        return self.state.options.full_time and self.state.mode == 'manual'

    def _on_start_changed(self, h, m, s):
        self.state.set_manual_time_from_parts('start', h, m, s)

    def _on_end_changed(self, h, m, s):
        self.state.set_manual_time_from_parts('end', h, m, s)

    def _on_start_completed(self):
        """Auto-tab dari Start's SS ke End's HH."""
        self.end_input.focus_hh()

    def _on_end_completed(self):
        """Auto-tab dari End's SS ke Description."""
        # Skip kalau Full Time (Description disabled)
        if self.state.options.full_time and self.state.mode == 'manual':
            return
        self.desc_input.setFocus()
        self.desc_input.selectAll()

    def _on_desc_changed(self, value):
        if self.state.options.full_time and self.state.mode == 'manual':
            return
        self.state.set_description(value)

    # ================================================================
    # STATE HANDLERS
    # ================================================================

    def _on_source_changed(self):
        if self.state.source:
            self.rate_input.setText("{} Hz".format(self.state.source.rate))
        else:
            self.rate_input.setText("")
        self._validate_time_range()

    def _on_state_desc_changed(self, value):
        if not self.desc_input.hasFocus():
            self.desc_input.blockSignals(True)
            self.desc_input.setText(value)
            self.desc_input.blockSignals(False)

    def _on_state_start_changed(self, value):
        # Sama dengan yang tampil -> jangan ganggu user yang sedang mengetik
        if self.start_input.get_value() != value:
            self.start_input.set_value(value)
        self._validate_time_range()

    def _on_state_end_changed(self, value):
        if self.end_input.get_value() != value:
            self.end_input.set_value(value)
        self._validate_time_range()

    def _on_options_changed(self):
        full_time = self.state.options.full_time and self.state.mode == 'manual'
        self.start_input.set_disabled(full_time)
        self.end_input.set_disabled(full_time)
        self.desc_input.setDisabled(full_time)

        if full_time:
            self.desc_input.blockSignals(True)
            self.desc_input.setText("Fulltime")
            self.desc_input.blockSignals(False)

    def _on_mode_changed(self, mode):
        self._on_options_changed()
        self._validate_time_range()