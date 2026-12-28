"""File information panel — theme aware."""
from PyQt5.QtWidgets import (
    QFrame, QGridLayout, QLabel, QVBoxLayout, QHBoxLayout,
)

from ..theme import C


class InfoItem(QFrame):

    def __init__(self, label, parent=None):
        super().__init__(parent)
        self.setStyleSheet("""
            QFrame {{
                background: {};
                border: 1px solid {};
                border-radius: 6px;
            }}
        """.format(C('bg_2'), C('border')))

        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 10, 12, 10)
        layout.setSpacing(4)

        self.label_widget = QLabel(label.upper())
        layout.addWidget(self.label_widget)

        self.value_widget = QLabel("—")
        self.value_widget.setWordWrap(True)
        layout.addWidget(self.value_widget)

        # Simpan state untuk refresh
        self._value_text = "—"
        self._mono = False
        self._color_key = 'text_1'

        self._apply_all_styles()

    def _apply_all_styles(self):
        # Label style
        self.label_widget.setStyleSheet(
            "color: {}; font-size: 10px; font-weight: bold; "
            "letter-spacing: 1px; background: transparent;".format(C('text_3')))

        # Value style
        family = ("'Cascadia Code', 'Consolas', monospace"
                  if self._mono else "inherit")
        self.value_widget.setStyleSheet(
            "QLabel {{ color: {}; font-size: 13px; font-weight: 500; "
            "font-family: {}; background: transparent; }}".format(
                C(self._color_key), family))

        # Frame style
        self.setStyleSheet("""
            QFrame {{
                background: {};
                border: 1px solid {};
                border-radius: 6px;
            }}
        """.format(C('bg_2'), C('border')))

    def set_value(self, text, mono=False, color_key=None):
        self._value_text = text
        self._mono = mono
        self._color_key = color_key or 'text_1'
        self.value_widget.setText(text)
        self._apply_all_styles()

    def refresh_theme(self):
        """Re-apply style saat theme berubah."""
        self._apply_all_styles()


class FileInfoPanel(QFrame):

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setProperty('card', True)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 14, 16, 14)
        layout.setSpacing(10)

        header = QHBoxLayout()

        title = QLabel("FILE INFORMATION")
        title.setProperty('cardTitle', True)
        header.addWidget(title)
        header.addStretch()

        self.status_label = QLabel("○ Belum ada file dipilih")
        header.addWidget(self.status_label)

        layout.addLayout(header)

        grid = QGridLayout()
        grid.setSpacing(12)

        self.item_name = InfoItem("File Name")
        self.item_date = InfoItem("Date of OPS")
        self.item_data = InfoItem("Number of Data")
        self.item_param = InfoItem("Number of Parameter")
        self.item_rate = InfoItem("Rate")

        grid.addWidget(self.item_name, 0, 0)
        grid.addWidget(self.item_date, 0, 1)
        grid.addWidget(self.item_data, 0, 2)
        grid.addWidget(self.item_param, 0, 3)
        grid.addWidget(self.item_rate, 0, 4)

        for i in range(5):
            grid.setColumnStretch(i, 1)

        layout.addLayout(grid)

        # State
        self._status_text = "○ Belum ada file dipilih"
        self._status_color_key = 'text_3'

        self._apply_status_style()

    def _apply_status_style(self):
        self.status_label.setStyleSheet(
            "color: {}; font-size: 10px; background: transparent;".format(
                C(self._status_color_key)))

    def _set_status(self, text, color_key):
        self._status_text = text
        self._status_color_key = color_key
        self.status_label.setText(text)
        self._apply_status_style()

    def clear(self):
        self.item_name.set_value("—", mono=True)
        self.item_date.set_value("—")
        self.item_data.set_value("—")
        self.item_param.set_value("—")
        self.item_rate.set_value("—")
        self._set_status("○ Belum ada file dipilih", 'text_3')

    def set_loading(self, filename):
        self.item_name.set_value(filename, mono=True)
        self.item_date.set_value("...")
        self.item_data.set_value("...")
        self.item_param.set_value("...")
        self.item_rate.set_value("...")
        self._set_status("⟳ Membaca file...", 'warning')

    def update_from_source(self, source):
        if source is None:
            self.clear()
            return

        self.item_name.set_value(source.name, mono=True)
        self.item_date.set_value(source.date)
        self.item_data.set_value(
            "{:,}".format(source.data_count).replace(',', '.'))
        self.item_param.set_value(str(source.param_count))

        rate_color = 'flutter' if source.rate == 128 else 'accent'
        self.item_rate.set_value(
            "{} Hz".format(source.rate), mono=True, color_key=rate_color)

        self._set_status("✓ Ready", 'success')

    def refresh_theme(self):
        """Re-apply theme ke semua info item."""
        self._apply_status_style()
        for item in (self.item_name, self.item_date, self.item_data,
                     self.item_param, self.item_rate):
            item.refresh_theme()