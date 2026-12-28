"""Output preview panel — theme aware."""
from PyQt5.QtWidgets import (
    QFrame, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QApplication,
)
from PyQt5.QtCore import Qt

from ..theme import C


class OutputPreview(QFrame):

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("OutputPreviewCard")

        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 14, 16, 14)
        layout.setSpacing(10)

        # Header
        header = QHBoxLayout()
        title = QLabel("📁 OUTPUT PREVIEW")
        title.setProperty('cardTitle', True)
        header.addWidget(title)
        header.addStretch()

        self.status_label = QLabel("○ Menunggu file")
        header.addWidget(self.status_label)

        layout.addLayout(header)

        # Output box
        out_line = QHBoxLayout()
        out_line.setSpacing(10)

        out_label = QLabel("OUTPUT")
        out_label.setFixedWidth(60)
        out_line.addWidget(out_label)

        self.output_box = QFrame()
        box_layout = QHBoxLayout(self.output_box)
        box_layout.setContentsMargins(10, 8, 6, 8)
        box_layout.setSpacing(6)

        self.output_label = QLabel("—")
        self.output_label.setWordWrap(True)
        self.output_label.setTextInteractionFlags(Qt.TextSelectableByMouse)
        box_layout.addWidget(self.output_label, 1)

        self.copy_btn = QPushButton("📋")
        self.copy_btn.setProperty('btnSmall', True)
        self.copy_btn.setCursor(Qt.PointingHandCursor)
        self.copy_btn.setFixedWidth(36)
        self.copy_btn.setToolTip("Copy nama file")
        self.copy_btn.clicked.connect(self._on_copy)
        box_layout.addWidget(self.copy_btn)

        out_line.addWidget(self.output_box, 1)
        layout.addLayout(out_line)

        # Info boxes (dimulai hidden)
        self.flutter_info = self._make_info_box(
            "🎨", "Flutter Format aktif — Kolom dipisah dengan titik dua (:).",
            'flutter')
        layout.addWidget(self.flutter_info)

        self.fulltime_info = self._make_info_box(
            "⏱", "Full Time aktif — Seluruh rentang data akan dikonversi.",
            'fulltime')
        layout.addWidget(self.fulltime_info)

        self.error_info = self._make_info_box(
            "⚠", "", 'danger')
        layout.addWidget(self.error_info)

        # State untuk refresh
        self._out_label_color_key = 'text_3'
        self._box_border_color_key = 'border'
        self._status_text = "○ Menunggu file"
        self._status_color_key = 'text_3'

        self._apply_all_styles()

    # ============================================================
    # STYLE HELPERS
    # ============================================================

    def _apply_all_styles(self):
        # Card style
        self.setStyleSheet("""
            QFrame#OutputPreviewCard {{
                background: {};
                border: 1px solid {};
                border-radius: 10px;
            }}
        """.format(C('bg_1'), C('accent')))

        # Output label
        self.output_box.setStyleSheet("""
            QFrame {{
                background: {};
                border: 1px solid {};
                border-radius: 6px;
            }}
        """.format(C('bg_2'), C(self._box_border_color_key)))

        self.output_label.setStyleSheet(
            "QLabel {{ color: {}; font-size: 11.5px; "
            "font-family: 'Cascadia Code', 'Consolas', monospace; "
            "background: transparent; }}".format(
                C(self._out_label_color_key)))

        # Status label
        self.status_label.setStyleSheet(
            "color: {}; font-size: 10px; background: transparent;".format(
                C(self._status_color_key)))

        # Info boxes
        self._restyle_info_box(self.flutter_info, 'flutter')
        self._restyle_info_box(self.fulltime_info, 'fulltime')
        self._restyle_info_box(self.error_info, 'danger')

    def _restyle_info_box(self, box, kind):
        """Update info box style sesuai theme + kind."""
        if kind == 'flutter':
            bg = C('bg_2')
            border = C('flutter')
            text = C('rose_text')
        elif kind == 'fulltime':
            bg = C('bg_2')
            border = C('fulltime')
            text = C('fulltime')
        elif kind == 'danger':
            bg = C('bg_2')
            border = C('danger')
            text = C('danger')
        else:
            return

        box.setStyleSheet("""
            QFrame {{
                background: {};
                border: 1px solid {};
                border-radius: 6px;
            }}
        """.format(bg, border))

        if hasattr(box, '_text_label'):
            box._text_label.setStyleSheet(
                "background: transparent; color: {}; font-size: 11px;".format(text))

    def _make_info_box(self, icon, text, kind):
        box = QFrame()
        box.hide()

        layout = QHBoxLayout(box)
        layout.setContentsMargins(10, 8, 10, 8)
        layout.setSpacing(8)

        icon_label = QLabel(icon)
        icon_label.setStyleSheet("background: transparent; font-size: 12px;")
        layout.addWidget(icon_label)

        text_label = QLabel(text)
        text_label.setWordWrap(True)
        layout.addWidget(text_label, 1)

        box._text_label = text_label
        return box

    def _set_out_label(self, text, color_key):
        self.output_label.setText(text)
        self._out_label_color_key = color_key
        self._apply_all_styles()

    def _set_box_border(self, color_key):
        self._box_border_color_key = color_key
        self._apply_all_styles()

    def _set_status(self, text, color_key):
        self._status_text = text
        self._status_color_key = color_key
        self.status_label.setText(text)
        self._apply_all_styles()

    # ============================================================
    # PUBLIC
    # ============================================================

    def update_preview(self, result, options):
        if not result['valid']:
            self._set_out_label(result['name'] or "—", 'text_3')
            self._set_box_border('danger' if result.get('error') else 'border')
            self._set_status(
                "✗ Invalid" if result.get('error') else "○ Menunggu file",
                'danger' if result.get('error') else 'text_3')
            if result.get('error'):
                self.error_info._text_label.setText(result['error'])
                self.error_info.show()
            else:
                self.error_info.hide()
        else:
            self._set_out_label(result['name'], 'text_1')
            self._set_box_border('success')
            self._set_status("✓ Valid", 'success')
            self.error_info.hide()

        if options and options.flutter:
            self.flutter_info.show()
        else:
            self.flutter_info.hide()

        if options and options.full_time:
            self.fulltime_info.show()
        else:
            self.fulltime_info.hide()

    def refresh_theme(self):
        """Re-apply theme."""
        self._apply_all_styles()

    def _on_copy(self):
        text = self.output_label.text()
        if text and text != "—":
            QApplication.clipboard().setText(text)