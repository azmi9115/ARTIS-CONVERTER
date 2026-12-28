"""Preview Dialog — viewer untuk file .0xl dengan batasan memori."""
import os
import re
from pathlib import Path
from PyQt5.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QFrame, QTextEdit, QTableWidget, QTableWidgetItem, QHeaderView,
    QAbstractItemView, QTabWidget, QApplication,
)
from PyQt5.QtCore import Qt
from PyQt5.QtGui import QFont

from ..theme import C


class PreviewDialog(QDialog):
    """Preview file .0xl — Raw Text + Table View (limited)."""

    MAX_ROWS = 100   # Batasan untuk performa & hemat memori
    MAX_LINES = 100

    def __init__(self, file_path, parent=None):
        super().__init__(parent)
        self._file_path = Path(file_path)
        self.setWindowTitle("Preview: {}".format(self._file_path.name))
        self.setMinimumSize(1000, 650)
        self.setModal(False)

        self.setStyleSheet("QDialog {{ background: {}; }}".format(C('bg_0')))

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        layout.addWidget(self._build_header())

        # Tabs
        self.tabs = QTabWidget()
        self.tabs.setStyleSheet("""
            QTabWidget::pane {{
                border: 1px solid {};
                border-radius: 6px;
                background: {};
            }}
            QTabBar::tab {{
                background: {};
                color: {};
                padding: 8px 20px;
                border: 1px solid {};
                border-bottom: none;
                border-top-left-radius: 6px;
                border-top-right-radius: 6px;
                margin-right: 2px;
            }}
            QTabBar::tab:selected {{
                background: {};
                color: {};
                border-bottom: 2px solid {};
            }}
        """.format(
            C('border'), C('bg_1'),
            C('bg_2'), C('text_2'), C('border'),
            C('bg_1'), C('text_1'), C('accent')
        ))

        # ---- Tab 1: Raw Text ----
        self.raw_text = QTextEdit()
        self.raw_text.setReadOnly(True)
        # No wrap — horizontal scroll, mirip Notepad++
        self.raw_text.setLineWrapMode(QTextEdit.NoWrap)
        self.raw_text.setStyleSheet("""
            QTextEdit {{
                background: {};
                color: {};
                border: none;
                padding: 10px;
                selection-background-color: {};
                selection-color: #ffffff;
                font-family: 'Consolas', 'Cascadia Code', monospace;
                font-size: 12px;
            }}
        """.format(C('bg_1'), C('text_1'), C('bg_select')))

        # ---- Tab 2: Table ----
        self.table = QTableWidget()
        self.table.verticalHeader().setVisible(False)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.setAlternatingRowColors(True)
        self.table.setStyleSheet("""
            QTableWidget {{
                background: {};
                alternate-background-color: {};
                gridline-color: {};
                border: none;
                color: {};
                font-family: 'Consolas', 'Cascadia Code', monospace;
                font-size: 12px;
            }}
            QTableWidget::item {{ padding: 4px 8px; }}
            QHeaderView::section {{
                background: {};
                color: {};
                border: none;
                border-bottom: 1px solid {};
                border-right: 1px solid {};
                padding: 4px 8px;
                font-size: 11px;
                font-weight: bold;
                font-family: 'Consolas', 'Cascadia Code', monospace;
            }}
        """.format(
            C('bg_1'), C('bg_2'), C('border'), C('text_1'),
            C('bg_3'), C('text_1'), C('border'), C('border')
        ))

        self.tabs.addTab(self.raw_text, "Raw Text")
        self.tabs.addTab(self.table, "Table View")

        layout.addWidget(self.tabs, 1)

        layout.addWidget(self._build_footer())

        # Load
        self._load_file()

    # ============================================================
    # HEADER & FOOTER
    # ============================================================

    def _build_header(self) -> QFrame:
        bar = QFrame()
        bar.setFixedHeight(50)
        bar.setStyleSheet("""
            QFrame {{
                background: {};
                border-bottom: 1px solid {};
            }}
        """.format(C('bg_1'), C('border')))
        h = QHBoxLayout(bar)
        h.setContentsMargins(20, 0, 16, 0)
        h.setSpacing(12)

        # Label file name — preserve original case
        title = QLabel(self._file_path.name)
        title.setTextInteractionFlags(Qt.TextSelectableByMouse)
        title.setStyleSheet(
            "color: {}; font-size: 14px; font-weight: bold; "
            "background: transparent;".format(C('text_1')))
        h.addWidget(title)

        h.addStretch()

        # File size
        try:
            size = self._file_path.stat().st_size
            size_str = "{:.1f} KB".format(size / 1024)
        except OSError:
            size_str = "—"

        size_label = QLabel(size_str)
        size_label.setStyleSheet(
            "color: {}; font-size: 11px; background: transparent;".format(
                C('text_3')))
        h.addWidget(size_label)

        return bar

    def _build_footer(self) -> QFrame:
        bar = QFrame()
        bar.setFixedHeight(56)
        bar.setStyleSheet("""
            QFrame {{
                background: {};
                border-top: 1px solid {};
            }}
        """.format(C('bg_1'), C('border')))
        h = QHBoxLayout(bar)
        h.setContentsMargins(20, 0, 20, 0)
        h.setSpacing(10)

        copy_btn = QPushButton("📋  Copy Path")
        copy_btn.setCursor(Qt.PointingHandCursor)
        copy_btn.setStyleSheet(self._btn_style('default'))
        copy_btn.clicked.connect(self._on_copy_path)
        h.addWidget(copy_btn)

        open_btn = QPushButton("📂  Open Folder")
        open_btn.setCursor(Qt.PointingHandCursor)
        open_btn.setStyleSheet(self._btn_style('default'))
        open_btn.clicked.connect(self._on_open_folder)
        h.addWidget(open_btn)

        h.addStretch()

        close_btn = QPushButton("Close")
        close_btn.setCursor(Qt.PointingHandCursor)
        close_btn.setStyleSheet(self._btn_style('primary'))
        close_btn.clicked.connect(self.accept)
        h.addWidget(close_btn)

        return bar

    def _btn_style(self, kind):
        if kind == 'primary':
            return """
                QPushButton {{
                    background: {}; color: white;
                    border: 1px solid {};
                    border-radius: 6px;
                    padding: 8px 20px;
                    font-size: 12px; font-weight: bold;
                }}
                QPushButton:hover {{ background: {}; }}
            """.format(C('accent'), C('accent'), C('accent_hover'))
        return """
            QPushButton {{
                background: {}; color: {};
                border: 1px solid {};
                border-radius: 6px;
                padding: 8px 20px;
                font-size: 12px;
            }}
            QPushButton:hover {{ color: {}; background: {}; }}
        """.format(C('bg_3'), C('text_2'), C('border'),
                   C('text_1'), C('bg_2'))

    # ============================================================
    # LOAD FILE (STREAMING — O(1) MEMORY)
    # ============================================================

    @staticmethod
    def _count_lines_streaming(path: Path) -> int:
        """Hitung total baris secara streaming tanpa memuat seluruh file ke RAM."""
        newlines = 0
        size = 0
        last_byte = b''
        with open(path, 'rb') as f:
            while True:
                chunk = f.read(1024 * 1024)
                if not chunk:
                    break
                size += len(chunk)
                newlines += chunk.count(b'\n')
                last_byte = chunk[-1:]
        if size == 0:
            return 0
        return newlines + (0 if last_byte == b'\n' else 1)

    @staticmethod
    def _parse_data_row(line: str, expected_cols: int):
        """Parse baris data .0xl → [irig_time, val1, val2, ...].

        Mendukung format waktu 'HH MM SS.mmm' (space) maupun 'HH:MM:SS.mmm' (colon),
        serta tahan terhadap nilai panjang dengan spasi tunggal antar kolom.
        """
        stripped = line.strip()
        if not stripped:
            return []

        # Cek IRIG time dengan spasi: "HH MM SS.mmm"
        m = re.match(r'^(\d{2}\s+\d{2}\s+\d{2}\.\d+)\s+(.*)$', stripped)
        if m:
            time_col = m.group(1)
            rest = m.group(2).split()
            return [time_col] + rest

        # Cek IRIG time dengan titik dua: "HH:MM:SS.mmm"
        m = re.match(r'^(\d{2}:\d{2}:\d{2}\.\d+)\s+(.*)$', stripped)
        if m:
            time_col = m.group(1)
            rest = m.group(2).split()
            return [time_col] + rest

        # Fallback: split berdasarkan >= 2 spasi, lalu fallback split whitespace
        parts = re.split(r'\s{2,}', stripped)
        if expected_cols > 0 and len(parts) < expected_cols:
            parts = stripped.split()
        return parts

    def _load_file(self):
        # Baca maksimal MAX_LINES + 20 baris saja (hemat memori untuk file besar)
        read_limit = max(self.MAX_LINES, self.MAX_ROWS + 15)
        head_lines = []
        try:
            with open(self._file_path, 'r', encoding='utf-8', errors='replace') as f:
                for _ in range(read_limit):
                    line = f.readline()
                    if not line:
                        break
                    head_lines.append(line.rstrip('\r\n'))
            total_lines = self._count_lines_streaming(self._file_path)
        except Exception as e:
            self.raw_text.setPlainText("Gagal baca file: {}".format(e))
            return

        # ---- 1. Raw Text (Batasan MAX_LINES baris) ----
        if total_lines > self.MAX_LINES:
            display_text = "\n".join(head_lines[:self.MAX_LINES])
            display_text += "\n\n" + "=" * 50
            display_text += "\n[PREVIEW LIMIT] Menampilkan {} dari {} baris.".format(
                self.MAX_LINES, total_lines)
            display_text += "\n" + "=" * 50

            self.tabs.setTabText(0, "Raw Text ({} dari {})".format(
                self.MAX_LINES, total_lines))
            self.raw_text.setPlainText(display_text)
        else:
            self.raw_text.setPlainText("\n".join(head_lines))
            self.tabs.setTabText(0, "Raw Text ({} baris)".format(total_lines))

        # ---- 2. Table View (Auto-detect Normal vs Flutter) ----
        if len(head_lines) < 2:
            return

        def split_fixed(line):
            return re.split(r'\s{2,}', line.strip())

        # Deteksi format:
        # Jika 4 baris pertama mengandung "File Name" / "Date Of Operation" → Normal Format.
        # Jika tidak → Flutter Format (1 baris header parameter).
        is_flutter = True
        for line in head_lines[:4]:
            if "File Name" in line or "Date Of Operation" in line:
                is_flutter = False
                break

        if is_flutter:
            headers_raw = split_fixed(head_lines[0])
            column_count = len(headers_raw)
            headers = headers_raw
            data_start = 1
            header_height = 36
        else:
            if len(head_lines) < 9:
                return

            numbers = split_fixed(head_lines[5])
            symbols = split_fixed(head_lines[6])
            units = split_fixed(head_lines[7])

            # Fix offset: unit row punya kolom pertama kosong
            if len(units) < len(numbers):
                units = [''] + units

            column_count = max(len(numbers), len(symbols), len(units))
            headers = []
            for i in range(column_count):
                num = numbers[i] if i < len(numbers) else ''
                sym = symbols[i] if i < len(symbols) else ''
                unit = units[i] if i < len(units) else ''
                headers.append("{}\n{}\n{}".format(num, sym, unit))

            data_start = 8
            header_height = 72

        # Lewati baris kosong pemisah antara header dan data (mis. leading \n dari stream)
        while data_start < len(head_lines) and not head_lines[data_start].strip():
            data_start += 1

        # Populate table
        self.table.blockSignals(True)
        self.table.setColumnCount(column_count)

        for i, h in enumerate(headers):
            item = QTableWidgetItem(h)
            item.setTextAlignment(Qt.AlignCenter)
            self.table.setHorizontalHeaderItem(i, item)

        # Set tinggi header
        self.table.horizontalHeader().setFixedHeight(header_height)
        self.table.horizontalHeader().setMinimumSectionSize(70)

        # Data rows (batasan MAX_ROWS, abaikan baris kosong)
        total_data = max(0, total_lines - data_start)
        data_lines = [
            ln for ln in head_lines[data_start:]
            if ln.strip()
        ][:self.MAX_ROWS]

        self.table.setRowCount(len(data_lines))

        for r, line in enumerate(data_lines):
            parts = self._parse_data_row(line, column_count)
            for c in range(min(len(parts), column_count)):
                item = QTableWidgetItem(parts[c].strip())
                item.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
                self.table.setItem(r, c, item)

        self.table.blockSignals(False)

        # Resize columns
        self.table.horizontalHeader().setSectionResizeMode(
            QHeaderView.ResizeToContents)
        self.table.horizontalHeader().setStretchLastSection(True)

        # Update Tab label Table View
        if total_data > self.MAX_ROWS:
            self.tabs.setTabText(1, "Table View ({} dari {} rows)".format(
                self.MAX_ROWS, total_data))
        else:
            self.tabs.setTabText(1, "Table View ({} rows)".format(total_data))

    # ============================================================
    # ACTIONS
    # ============================================================

    def _on_copy_path(self):
        QApplication.clipboard().setText(str(self._file_path))

    def _on_open_folder(self):
        import subprocess
        import sys
        folder = str(self._file_path.parent)
        try:
            if sys.platform == 'win32':
                os.startfile(folder)
            else:
                subprocess.Popen(['xdg-open', folder])
        except Exception:
            pass