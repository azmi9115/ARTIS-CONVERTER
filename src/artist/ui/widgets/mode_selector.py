"""Processing Mode segmented control."""
from PyQt5.QtWidgets import (
    QFrame, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
)
from PyQt5.QtCore import Qt


class ModeSelector(QFrame):
    """Segmented control Manual / TestLog."""

    def __init__(self, state, parent=None):
        super().__init__(parent)
        self.state = state
        self.setProperty('card', True)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 14, 16, 14)
        layout.setSpacing(10)

        title = QLabel("PROCESSING MODE")
        title.setProperty('cardTitle', True)
        layout.addWidget(title)

        # Container dengan background gelap
        container = QFrame()
        container.setStyleSheet("""
            QFrame#ModeSegment {
                background: #1c212b;
                border: 1px solid #2a3140;
                border-radius: 8px;
            }
        """)
        container.setObjectName("ModeSegment")

        hbox = QHBoxLayout(container)
        hbox.setContentsMargins(4, 4, 4, 4)
        hbox.setSpacing(4)

        self.btn_manual = QPushButton("✏️  Manual")
        self.btn_manual.setCheckable(True)
        self.btn_manual.setCursor(Qt.PointingHandCursor)
        self.btn_manual.setMinimumHeight(36)
        self.btn_manual.clicked.connect(lambda: self._on_mode('manual'))
        hbox.addWidget(self.btn_manual, 1)

        self.btn_testlog = QPushButton("📋  TestLog")
        self.btn_testlog.setCheckable(True)
        self.btn_testlog.setCursor(Qt.PointingHandCursor)
        self.btn_testlog.setMinimumHeight(36)
        self.btn_testlog.clicked.connect(lambda: self._on_mode('testlog'))
        hbox.addWidget(self.btn_testlog, 1)

        layout.addWidget(container)

        # Wire state
        self.state.mode_changed.connect(self._sync_from_state)

        # Initial render
        self._sync_from_state(self.state.mode)

    # ============================================================
    # STYLE — toggled explicitly (bukan via :checked pseudo-state)
    # ============================================================

    def _style_active(self) -> str:
        return """
            QPushButton {
                padding: 10px;
                border: none;
                border-radius: 6px;
                background: #3b82f6;
                color: #ffffff;
                font-weight: bold;
                font-size: 12px;
            }
        """

    def _style_inactive(self) -> str:
        return """
            QPushButton {
                padding: 10px;
                border: none;
                border-radius: 6px;
                background: transparent;
                color: #8b95a8;
                font-weight: 500;
                font-size: 12px;
            }
            QPushButton:hover {
                color: #e8ecf3;
                background: #232936;
            }
        """

    # ============================================================
    # EVENTS
    # ============================================================

    def _on_mode(self, mode):
        self.state.set_mode(mode)

    def _sync_from_state(self, mode):
        """Update visual state — panggil setiap mode berubah."""
        # Block signals untuk hindari recursion
        self.btn_manual.blockSignals(True)
        self.btn_testlog.blockSignals(True)

        # Set checked state
        self.btn_manual.setChecked(mode == 'manual')
        self.btn_testlog.setChecked(mode == 'testlog')

        # Force style update — ini kunci fix-nya
        if mode == 'manual':
            self.btn_manual.setStyleSheet(self._style_active())
            self.btn_testlog.setStyleSheet(self._style_inactive())
        else:
            self.btn_manual.setStyleSheet(self._style_inactive())
            self.btn_testlog.setStyleSheet(self._style_active())

        # Re-enable signals
        self.btn_manual.blockSignals(False)
        self.btn_testlog.blockSignals(False)