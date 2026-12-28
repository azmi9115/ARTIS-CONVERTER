"""About Dialog."""
from PyQt5.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QFrame, QWidget
)
from PyQt5.QtCore import Qt

from ..theme import C


class AboutDialog(QDialog):

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("About ARTISt Converter")
        self.setFixedSize(500, 460)
        self.setModal(True)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        # ---- Header ----
        header = QFrame()
        header.setFixedHeight(140)
        header.setStyleSheet("""
            QFrame {{
                background: {};
                border-bottom: 1px solid {};
            }}
        """.format(C('bg_1'), C('border')))
        hl = QVBoxLayout(header)
        hl.setContentsMargins(30, 20, 30, 20)
        hl.setSpacing(4)

        logo = QLabel("⚡")
        logo.setStyleSheet("font-size: 48px; background: transparent;")
        logo.setAlignment(Qt.AlignCenter)
        hl.addWidget(logo)

        title = QLabel("ARTISt Converter")
        title.setStyleSheet(
            "color: {}; font-size: 20px; font-weight: bold; "
            "background: transparent;".format(C('text_1')))
        title.setAlignment(Qt.AlignCenter)
        hl.addWidget(title)

        layout.addWidget(header)

        # ---- Body ----
        body = QWidget()
        bl = QVBoxLayout(body)
        bl.setContentsMargins(30, 24, 30, 24)
        bl.setSpacing(12)

        version = QLabel("Version 2.0.0")
        version.setStyleSheet(
            "color: {}; font-size: 12px; background: transparent;".format(
                C('text_2')))
        version.setAlignment(Qt.AlignCenter)
        bl.addWidget(version)

        desc = QLabel(
            "Software converter file Magali (.txt) ke format .0xl\n"
            "untuk keperluan flight test data processing.")
        desc.setStyleSheet(
            "color: {}; font-size: 12px; background: transparent;".format(
                C('text_1')))
        desc.setAlignment(Qt.AlignCenter)
        desc.setWordWrap(True)
        bl.addWidget(desc)

        bl.addSpacing(10)

        # Detail
        info_box = QFrame()
        info_box.setStyleSheet("""
            QFrame {{
                background: {};
                border: 1px solid {};
                border-radius: 8px;
            }}
        """.format(C('bg_2'), C('border')))
        il = QVBoxLayout(info_box)
        il.setContentsMargins(16, 12, 16, 12)
        il.setSpacing(8)

        for label, value in [
            ("Engine", "Python 3.8 + PyQt5 5.15"),
            ("Compatible", "Windows 7 SP1 / Windows 10+"),
            ("Developer", "PT. Dirgantara Indonesia"),
        ]:
            row = QHBoxLayout()
            lbl = QLabel(label)
            lbl.setStyleSheet(
                "color: {}; font-size: 11px; background: transparent;".format(
                    C('text_3')))
            row.addWidget(lbl)
            row.addStretch()
            val = QLabel(value)
            val.setStyleSheet(
                "color: {}; font-size: 11px; background: transparent;".format(
                    C('text_1')))
            row.addWidget(val)
            il.addLayout(row)

        bl.addWidget(info_box)

        copyright_label = QLabel("© 2026 PT. Dirgantara Indonesia")
        copyright_label.setStyleSheet(
            "color: {}; font-size: 10px; background: transparent;".format(
                C('text_3')))
        copyright_label.setAlignment(Qt.AlignCenter)
        bl.addWidget(copyright_label)

        bl.addStretch()

        # ---- Footer ----
        footer = QFrame()
        footer.setFixedHeight(60)
        footer.setStyleSheet("""
            QFrame {{
                background: {};
                border-top: 1px solid {};
            }}
        """.format(C('bg_1'), C('border')))
        fl = QHBoxLayout(footer)
        fl.setContentsMargins(20, 0, 20, 0)
        fl.addStretch()

        close_btn = QPushButton("Close")
        close_btn.setCursor(Qt.PointingHandCursor)
        close_btn.setStyleSheet("""
            QPushButton {{
                background: {};
                color: white;
                border: none;
                border-radius: 6px;
                padding: 8px 24px;
                font-size: 12px;
                font-weight: bold;
            }}
            QPushButton:hover {{ background: {}; }}
        """.format(C('accent'), C('accent_hover')))
        close_btn.clicked.connect(self.accept)
        fl.addWidget(close_btn)

        layout.addWidget(body, 1)
        layout.addWidget(footer)

        # Apply dialog bg
        self.setStyleSheet("QDialog {{ background: {}; }}".format(C('bg_1')))