"""Custom Mode card — limitter, Full Time, Flutter, Original."""
from PyQt5.QtWidgets import (
    QFrame, QVBoxLayout, QHBoxLayout, QLabel,
    QRadioButton, QCheckBox, QButtonGroup,
)
from PyQt5.QtCore import Qt


class CustomMode(QFrame):
    """Panel Custom Mode."""

    def __init__(self, state, parent=None):
        super().__init__(parent)
        self.state = state
        self.setProperty('card', True)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 14, 16, 14)
        layout.setSpacing(10)

        header = QHBoxLayout()
        title = QLabel("CUSTOM MODE")
        title.setProperty('cardTitle', True)
        header.addWidget(title)
        header.addStretch()

        self.hint_label = QLabel("berlaku di semua mode")
        self.hint_label.setStyleSheet(
            "color: #5a6378; font-size: 10px; background: transparent;"
        )
        header.addWidget(self.hint_label)
        layout.addLayout(header)

        row = QHBoxLayout()
        row.setSpacing(16)

        self.radio_space = QRadioButton('Space " "')
        self.radio_colon = QRadioButton('Colon ":"')
        self.radio_space.setChecked(True)

        self._style_radio(self.radio_space)
        self._style_radio(self.radio_colon)

        self.limitter_group = QButtonGroup(self)
        self.limitter_group.addButton(self.radio_space, 0)
        self.limitter_group.addButton(self.radio_colon, 1)

        self.radio_space.toggled.connect(self._on_limitter_changed)

        row.addWidget(self.radio_space)
        row.addWidget(self.radio_colon)
        row.addStretch()

        self.cb_full_time = QCheckBox("Full Time")
        self.cb_flutter = QCheckBox("Flutter Format")
        self.cb_original = QCheckBox("Original Filename")

        for cb in (self.cb_full_time, self.cb_flutter, self.cb_original):
            self._style_checkbox(cb)
            row.addWidget(cb)

        self.cb_full_time.toggled.connect(self._on_full_time_toggled)
        self.cb_flutter.toggled.connect(self._on_flutter_toggled)
        self.cb_original.toggled.connect(self._on_original_toggled)

        layout.addLayout(row)

        self.state.options_changed.connect(self._sync_from_state)
        self.state.mode_changed.connect(self._on_mode_changed)

        self._sync_from_state()

    def _style_radio(self, radio):
        radio.setCursor(Qt.PointingHandCursor)
        radio.setStyleSheet("""
            QRadioButton {
                color: #8b95a8; font-size: 12px; spacing: 8px;
                background: transparent; padding: 4px 0;
            }
            QRadioButton:hover { color: #e8ecf3; }
            QRadioButton:disabled { color: #5a6378; }
            QRadioButton::indicator {
                width: 14px; height: 14px;
                border: 1px solid #353d4f;
                border-radius: 7px;
                background: transparent;
            }
            QRadioButton::indicator:hover { border-color: #3b82f6; }
            QRadioButton::indicator:checked {
                background: #3b82f6;
                border-color: #3b82f6;
            }
        """)

    def _style_checkbox(self, cb):
        cb.setCursor(Qt.PointingHandCursor)
        cb.setStyleSheet("""
            QCheckBox {
                color: #8b95a8; font-size: 12px; spacing: 8px;
                background: transparent; padding: 4px 0;
            }
            QCheckBox:hover { color: #e8ecf3; }
            QCheckBox:disabled { color: #5a6378; }
            QCheckBox::indicator {
                width: 14px; height: 14px;
                border: 1px solid #353d4f;
                border-radius: 3px;
                background: transparent;
            }
            QCheckBox::indicator:hover { border-color: #3b82f6; }
            QCheckBox::indicator:checked {
                background: #3b82f6;
                border-color: #3b82f6;
            }
        """)

    def _sync_from_state(self):
        opts = self.state.options
        is_manual = self.state.mode == 'manual'

        self.radio_space.blockSignals(True)
        self.radio_colon.blockSignals(True)
        if opts.limitter == 'colon':
            self.radio_colon.setChecked(True)
        else:
            self.radio_space.setChecked(True)
        self.radio_space.blockSignals(False)
        self.radio_colon.blockSignals(False)

        self.cb_flutter.blockSignals(True)
        self.cb_flutter.setChecked(opts.flutter)
        self.cb_flutter.blockSignals(False)

        self.cb_full_time.blockSignals(True)
        self.cb_full_time.setChecked(opts.full_time and is_manual)
        self.cb_full_time.blockSignals(False)
        self.cb_full_time.setDisabled(not is_manual)

        self.cb_original.blockSignals(True)
        self.cb_original.setChecked(opts.original)
        self.cb_original.blockSignals(False)

        if is_manual:
            self.hint_label.setText("berlaku di Manual")
        else:
            self.hint_label.setText("Full Time hanya di Manual")

    def _on_limitter_changed(self, checked):
        if not checked:
            return
        if self.radio_space.isChecked():
            self.state.set_limitter('space')
        else:
            self.state.set_limitter('colon')

    def _on_flutter_toggled(self, checked):
        self.state.set_flutter(checked, is_user=True)

    def _on_full_time_toggled(self, checked):
        self.state.set_full_time(checked)

    def _on_original_toggled(self, checked):
        self.state.set_original(checked)

    def _on_mode_changed(self, mode):
        self._sync_from_state()