"""Event stream widget — log per aksi."""
import re
from datetime import datetime
from pathlib import Path
from typing import List, Dict, Any
from PyQt5.QtWidgets import (
    QFrame, QVBoxLayout, QHBoxLayout, QLabel,
    QScrollArea, QWidget, QSizePolicy, QPushButton, QFileDialog,
)
from PyQt5.QtCore import Qt, QTimer, pyqtSignal


COLLAPSED_HEIGHT = 36
EXPANDED_HEIGHT = 180


class EventItem(QFrame):
    _preview_clicked = pyqtSignal(str)

    def __init__(self, event_type: str, icon: str, text: str,
                 timestamp: str = None, actions: List[str] = None,
                 parent=None):
        super().__init__(parent)
        self.setStyleSheet(self._style_for_type(event_type))

        layout = QHBoxLayout(self)
        layout.setContentsMargins(16, 8, 16, 8)
        layout.setSpacing(12)

        ts = timestamp or datetime.now().strftime("%H:%M:%S")
        time_label = QLabel(ts)
        time_label.setStyleSheet(
            "color: #5a6378; font-family: 'Cascadia Code', monospace; "
            "font-size: 10.5px; background: transparent;"
        )
        time_label.setFixedWidth(70)
        layout.addWidget(time_label)

        icon_label = QLabel(icon)
        icon_label.setStyleSheet("font-size: 12px; background: transparent;")
        icon_label.setFixedWidth(20)
        icon_label.setAlignment(Qt.AlignCenter)
        layout.addWidget(icon_label)

        text_label = QLabel(text)
        text_label.setStyleSheet(
            "color: #8b95a8; font-size: 11.5px; background: transparent;"
        )
        text_label.setTextFormat(Qt.RichText)
        text_label.setWordWrap(True)
        layout.addWidget(text_label, 1)

        if actions:
            for action in actions:
                btn = QPushButton(action)
                btn.setProperty('btnSmall', True)
                btn.setCursor(Qt.PointingHandCursor)
                btn.setFixedHeight(22)
                if action == 'Preview':
                    btn.clicked.connect(
                        lambda: self._preview_clicked.emit(text))
                layout.addWidget(btn)

    def _style_for_type(self, event_type: str) -> str:
        border_colors = {
            'success': '#10b981', 'error': '#ef4444', 'warning': '#f59e0b',
            'info': '#3b82f6', 'flutter': '#f43f5e', 'fulltime': '#8b5cf6',
            'batch': '#14b8a6',
        }
        color = border_colors.get(event_type, '#3b82f6')
        return (
            "QFrame {{ background: transparent; border-left: 3px solid {}; "
            "border-radius: 0; }} QFrame:hover {{ background: #1c212b; }}"
        ).format(color)


class EventStream(QFrame):
    preview_requested = pyqtSignal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setStyleSheet("""
            QFrame {
                background: #161a22;
                border-top: 1px solid #2a3140;
            }
        """)

        self._collapsed = True
        self._events: List[Dict[str, Any]] = []
        self._max_events = 200

        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)

        main_layout.addWidget(self._build_header())

        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setFrameShape(QFrame.NoFrame)
        self.scroll.setStyleSheet(
            "QScrollArea { background: #161a22; border: none; }"
        )

        self.body_widget = QWidget()
        self.body_layout = QVBoxLayout(self.body_widget)
        self.body_layout.setContentsMargins(0, 8, 0, 8)
        self.body_layout.setSpacing(0)
        self.body_layout.addStretch()

        self.scroll.setWidget(self.body_widget)
        main_layout.addWidget(self.scroll, 1)

        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self._apply_collapse_state()

    def _build_header(self) -> QFrame:
        header = QFrame()
        header.setFixedHeight(COLLAPSED_HEIGHT)
        header.setCursor(Qt.PointingHandCursor)
        header.setStyleSheet("""
            QFrame {
                background: #161a22;
                border-bottom: 1px solid #2a3140;
            }
        """)

        layout = QHBoxLayout(header)
        layout.setContentsMargins(16, 0, 16, 0)
        layout.setSpacing(12)

        self.title_label = QLabel("EVENT STREAM")
        self.title_label.setStyleSheet("""
            color: #5a6378; font-size: 10px; font-weight: bold;
            letter-spacing: 1px; background: transparent;
        """)
        layout.addWidget(self.title_label)

        self.meta_label = QLabel("0 events")
        self.meta_label.setStyleSheet(
            "color: #8b95a8; font-size: 11px; background: transparent;"
        )
        layout.addWidget(self.meta_label)

        layout.addStretch()

        clear_btn = QPushButton("Clear")
        clear_btn.setProperty('btnSmall', True)
        clear_btn.setCursor(Qt.PointingHandCursor)
        clear_btn.clicked.connect(self.clear)
        layout.addWidget(clear_btn)

        save_btn = QPushButton("Save Log")
        save_btn.setProperty('btnSmall', True)
        save_btn.setCursor(Qt.PointingHandCursor)
        save_btn.clicked.connect(self._on_save_log)
        layout.addWidget(save_btn)

        self.toggle_label = QLabel("▶")
        self.toggle_label.setStyleSheet(
            "color: #5a6378; font-size: 10px; background: transparent;"
        )
        layout.addWidget(self.toggle_label)

        header.mousePressEvent = lambda e: self.toggle_collapse()
        return header

    def _apply_collapse_state(self):
        if self._collapsed:
            self.setFixedHeight(COLLAPSED_HEIGHT)
            self.scroll.hide()
            self.toggle_label.setText("▶")
        else:
            self.setFixedHeight(EXPANDED_HEIGHT)
            self.scroll.show()
            self.toggle_label.setText("▼")

    def toggle_collapse(self):
        self._collapsed = not self._collapsed
        self._apply_collapse_state()
        if not self._collapsed:
            QTimer.singleShot(
                50,
                lambda: self.scroll.verticalScrollBar().setValue(
                    self.scroll.verticalScrollBar().maximum()
                )
            )

    def is_collapsed(self) -> bool:
        return self._collapsed

    def add_event(self, event_type: str, icon: str, text: str,
                  actions: List[str] = None):
        ts = datetime.now().strftime("%H:%M:%S")
        item = EventItem(event_type, icon, text, timestamp=ts, actions=actions)
        item._preview_clicked.connect(self._on_preview_item)

        self.body_layout.insertWidget(self.body_layout.count() - 1, item)

        self._events.append({
            'timestamp': ts, 'type': event_type, 'icon': icon, 'text': text,
        })

        while len(self._events) > self._max_events:
            self._events.pop(0)

        while self.body_layout.count() - 1 > self._max_events:
            widget = self.body_layout.itemAt(0).widget()
            if widget:
                widget.deleteLater()
            self.body_layout.removeItem(self.body_layout.itemAt(0))

        count = self.body_layout.count() - 1
        self.meta_label.setText(
            "{} event{}".format(count, 's' if count != 1 else '')
        )

        if not self._collapsed:
            QTimer.singleShot(
                50,
                lambda: self.scroll.verticalScrollBar().setValue(
                    self.scroll.verticalScrollBar().maximum()
                )
            )

    def clear(self):
        while self.body_layout.count() > 1:
            widget = self.body_layout.itemAt(0).widget()
            if widget:
                widget.deleteLater()
            self.body_layout.removeItem(self.body_layout.itemAt(0))
        self._events.clear()
        self.meta_label.setText("0 events")

    def _on_save_log(self):
        """Simpan isi event stream ke file teks."""
        if not self._events:
            return
        default_name = "event_log_{}.txt".format(
            datetime.now().strftime("%Y%m%d_%H%M%S")
        )
        filename, _ = QFileDialog.getSaveFileName(
            self,
            "Save Event Log",
            str(Path.home() / default_name),
            "Text Files (*.txt);;Log Files (*.log);;All Files (*)",
        )
        if not filename:
            return
        try:
            lines = []
            for ev in self._events:
                plain_text = re.sub(r'<[^>]+>', '', ev.get('text', ''))
                lines.append("[{}] [{}] {}".format(
                    ev.get('timestamp', ''),
                    ev.get('type', 'info').upper(),
                    plain_text,
                ))
            with open(filename, 'w', encoding='utf-8', newline='\n') as f:
                f.write('\n'.join(lines) + '\n')
            self.add_event('success', '✓', "Log disimpan: <b>{}</b>".format(Path(filename).name))
        except OSError as e:
            self.add_event('error', '❌', "Gagal simpan log: {}".format(e))

    def _on_preview_item(self, event_text):
        # PERBAIKAN REGEX: [^<]+ agar menerima spasi di nama file
        match = re.search(r'→\s*([^<]+\.0xl)', event_text)
        if not match:
            return
        filename = match.group(1).strip()
        self.preview_requested.emit(filename)