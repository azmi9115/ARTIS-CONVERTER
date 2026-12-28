"""Main window — skeleton dengan nav tabs."""
import sys
import logging
from pathlib import Path

from PyQt5.QtWidgets import (
    QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QPushButton, QStackedWidget, QLabel, QFrame,
    QApplication, QShortcut, QProgressBar, QMessageBox,
)
from PyQt5.QtCore import Qt, QTimer
from PyQt5.QtGui import QIcon, QFont, QKeySequence

from ..core.paths import RESOURCES_DIR, THEME_DIR, ICONS_DIR
from ..core.settings import SettingsManager
from ..core.file_cache import FileCache
from ..state import AppState
from .pages.converter_page import ConverterPage
from .pages.parameters_page import ParametersPage
from .pages.testlog_page import TestLogPage
from .dialogs.settings_dialog import SettingsDialog
from .dialogs.about_dialog import AboutDialog
from .dialogs.preview_dialog import PreviewDialog
from .widgets.event_stream import EventStream
from .widgets.toast import ToastManager
from .theme import ThemeColors
from .theme_migrator import walk_and_migrate

logger = logging.getLogger(__name__)


class MainWindow(QMainWindow):
    """Main window dengan nav tabs dan stacked pages."""

    def __init__(self):
        super().__init__()
        self.setWindowTitle("ARTISt Converter")
        self.setMinimumSize(1024, 640)

        icon_path = ICONS_DIR / 'owl.ico'
        if icon_path.exists():
            self.setWindowIcon(QIcon(str(icon_path)))

        self.toast_manager = None

        central = QWidget()
        self.setCentralWidget(central)
        layout = QVBoxLayout(central)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        layout.addWidget(self._build_header())

        self.stack = QStackedWidget()
        self.app_state = AppState(self)

        # Pages
        self.converter_page = ConverterPage(self.app_state)
        self.converter_page.event_log.connect(self.log_event)
        self.converter_page.toast.connect(self.show_toast)

        self.testlog_page = TestLogPage()
        self.testlog_page.event_log.connect(self.log_event)
        self.testlog_page.toast.connect(self.show_toast)
        self.testlog_page.testlog_saved.connect(self.app_state.reload_testlog)

        self.parameters_page = ParametersPage()
        self.parameters_page.event_log.connect(self.log_event)
        self.parameters_page.toast.connect(self.show_toast)
        self.parameters_page.db_saved.connect(self._on_parameters_db_saved)

        self.stack.addWidget(self.converter_page)
        self.stack.addWidget(self.testlog_page)
        self.stack.addWidget(self.parameters_page)
        layout.addWidget(self.stack, 1)

        # Event stream
        self.event_stream = EventStream()
        layout.addWidget(self.event_stream)
        self.event_stream.preview_requested.connect(self.open_preview)

        layout.addWidget(self._build_statusbar())

        # Wire AppState → Status Bar (Aircraft & Source)
        self.app_state.aircraft_changed.connect(self._on_status_aircraft_changed)
        self.app_state.source_changed.connect(self._on_status_source_changed)
        self._on_status_aircraft_changed(self.app_state.aircraft)
        self._on_status_source_changed()

        self.toast_manager = ToastManager(self)

        # Font & Event stream initial state
        try:
            mgr = SettingsManager.instance()
            QApplication.instance().setFont(QFont(
                mgr.get('ui.font_family', 'Segoe UI'),
                mgr.get('ui.font_size', 13)
            ))
            self.event_stream._max_events = int(
                mgr.get('behavior.log_history_max', 200)
            )
            if mgr.get('ui.event_stream_default', 'collapsed') == 'expanded':
                self.event_stream.toggle_collapse()
        except Exception as e:
            logger.error(f"Error applying initial settings: {e}")

        self._switch_page('converter')

        try:
            self._update_theme_button(SettingsManager.instance().get('ui.theme', 'dark'))
        except Exception:
            pass

        self.event_stream.add_event('info', 'ⓘ', 'Pilih file sumber dari browser untuk memulai')

        QTimer.singleShot(100, self._initial_theme_migrate)
        self._apply_initial_geometry()
        self._setup_shortcuts()

    def _initial_theme_migrate(self):
        try:
            theme = SettingsManager.instance().get('ui.theme', 'dark')
            walk_and_migrate(self, theme)
        except Exception as e:
            logger.error(f"[init theme] error: {e}")

    def _apply_initial_geometry(self):
        mgr = SettingsManager.instance()
        mode = mgr.get('ui.window_height_mode', 'full')

        screen = QApplication.primaryScreen()
        if not screen:
            return
        avail = screen.availableGeometry()
        center = mgr.get('ui.window_center', True)

        FRAME_EXTRA_H = 42
        FRAME_EXTRA_W = 16

        if mode == 'remember':
            x = mgr.get('ui.window_position_x', -1)
            y = mgr.get('ui.window_position_y', -1)
            w = mgr.get('ui.window_width', 1280)
            h = mgr.get('ui.window_height', 800)
            if x >= 0 and y >= 0 and w > 200 and h > 200:
                self.resize(w, h)
                self.move(x, y)
                return
            mode = 'full'

        if mode == 'custom':
            client_h = min(mgr.get('ui.window_height', 800), avail.height() - FRAME_EXTRA_H)
        else:
            client_h = avail.height() - FRAME_EXTRA_H

        client_w = min(mgr.get('ui.window_width', 1280), avail.width() - FRAME_EXTRA_W)
        client_h = max(400, client_h)
        client_w = max(800, client_w)

        frame_x = avail.x() + (avail.width() - client_w - FRAME_EXTRA_W) // 2 if center else avail.x()
        frame_y = avail.y()

        self.resize(client_w, client_h)
        self.move(frame_x, frame_y)

    def _setup_shortcuts(self):
        QShortcut(QKeySequence("Ctrl+1"), self, lambda: self._switch_page('converter'))
        QShortcut(QKeySequence("Ctrl+2"), self, lambda: self._switch_page('testlog'))
        QShortcut(QKeySequence("Ctrl+3"), self, lambda: self._switch_page('parameters'))
        QShortcut(QKeySequence("Ctrl+S"), self, self._on_save_active)
        QShortcut(QKeySequence("Ctrl+,"), self, self._open_settings)
        QShortcut(QKeySequence("F1"), self, self._open_about)

    def _on_save_active(self):
        current = self.stack.currentWidget()
        if current == self.parameters_page and self.parameters_page.has_unsaved_changes():
            self.parameters_page._on_save()
        elif current == self.testlog_page and self.testlog_page.has_unsaved_changes():
            self.testlog_page._on_save()

    def _open_about(self):
        AboutDialog(self).exec_()

    def _on_status_aircraft_changed(self, aircraft: str):
        if hasattr(self, 'status_aircraft'):
            self.status_aircraft.setText(aircraft or "—")

    def _on_status_source_changed(self):
        if not hasattr(self, 'status_source'):
            return
        src = self.app_state.source
        if src:
            self.status_source.setText(src.name)
            self.status_source.setToolTip(src.path)
        else:
            self.status_source.setText("—")
            self.status_source.setToolTip("")

    def _on_parameters_db_saved(self, saved_path: str):
        """Reload ParameterDB di AppState jika file yang disimpan adalah DB aktif."""
        try:
            self.app_state.reload_parameter_db(saved_path)
        except Exception as e:
            logger.error(f"Reload parameter DB failed: {e}")

    def open_preview(self, file_path):
        """Buka Preview dialog untuk file .0xl (cek cache & folder lokal dulu)."""
        p = Path(file_path)

        if not p.is_absolute():
            cached_path = FileCache.instance().get(p.name)
            if cached_path:
                p = Path(cached_path)
            else:
                mgr = SettingsManager.instance()
                candidates_dirs = []
                if self.app_state.source:
                    candidates_dirs.append(str(Path(self.app_state.source.path).parent))
                candidates_dirs.extend([
                    mgr.get('folders.default_output_folder', ''),
                    mgr.get('folders.last_root_folder', ''),
                ])

                found = None
                # Tahap 1: cek langsung di folder-folder kandidat (cepat, tidak freeze UI)
                for d in candidates_dirs:
                    if not d:
                        continue
                    base = Path(d)
                    if not base.exists():
                        continue
                    candidate = base / p.name
                    if candidate.exists():
                        found = candidate
                        break

                # Tahap 2: cek max kedalaman 3 di folder operasi lokal
                if found is None:
                    for d in candidates_dirs:
                        if not d:
                            continue
                        base = Path(d)
                        if not base.exists():
                            continue
                        for pattern in ('*', '*/*', '*/*/*'):
                            matches = list(base.glob(pattern + '/' + p.name))
                            if matches:
                                found = matches[0]
                                break
                        if found is not None:
                            break

                if found is not None:
                    p = found
                    FileCache.instance().add(p)

        if not p.exists():
            self.show_toast('warning', f"File tidak ditemukan: {file_path}")
            return

        try:
            PreviewDialog(p, self).exec_()
        except Exception as e:
            logger.error(f"Preview gagal: {e}")
            self.show_toast('error', f"Preview gagal: {e}")

    def showEvent(self, event):
        super().showEvent(event)
        if getattr(self, '_frame_adjusted', False):
            return
        self._frame_adjusted = True
        QTimer.singleShot(50, self._adjust_window_frame)

    def _adjust_window_frame(self):
        mgr = SettingsManager.instance()
        mode = mgr.get('ui.window_height_mode', 'full')
        if mode not in ('full', 'custom'):
            return

        frame_geo = self.frameGeometry()
        client_geo = self.geometry()
        offset_top = client_geo.y() - frame_geo.y()
        offset_bottom = frame_geo.bottom() - client_geo.bottom()

        if offset_top <= 0:
            return

        avail = QApplication.primaryScreen().availableGeometry()
        center = mgr.get('ui.window_center', True)
        width = self.width()

        client_y = avail.y() + offset_top
        client_h = max(500, avail.height() - offset_top - offset_bottom)
        x = avail.x() + (avail.width() - width) // 2 if center else avail.x()

        self.setGeometry(x, client_y, width, client_h)

    def closeEvent(self, event):
        mgr = SettingsManager.instance()

        # 1. Cek worker konversi yang sedang berjalan
        if hasattr(self, 'converter_page') and self.converter_page.is_converting():
            reply = QMessageBox.question(
                self,
                "Konversi Sedang Berjalan",
                "Proses konversi masih berjalan.\n\n"
                "Batalkan konversi dan tutup aplikasi?",
                QMessageBox.Yes | QMessageBox.No,
                QMessageBox.No,
            )
            if reply != QMessageBox.Yes:
                event.ignore()
                return
            self.converter_page.stop_workers()

        # 2. Cek unsaved changes di Parameters & TestLog
        if hasattr(self, 'parameters_page') and self.parameters_page.has_unsaved_changes():
            if not self.parameters_page.prompt_save_if_dirty():
                event.ignore()
                return
        if hasattr(self, 'testlog_page') and self.testlog_page.has_unsaved_changes():
            if not self.testlog_page.prompt_save_if_dirty():
                event.ignore()
                return

        # 3. Konfirmasi exit jika setting behavior.confirm_exit aktif
        if mgr.get('behavior.confirm_exit', True):
            reply = QMessageBox.question(
                self,
                "Exit ARTISt Converter",
                "Keluar dari ARTISt Converter?",
                QMessageBox.Yes | QMessageBox.No,
                QMessageBox.No,
            )
            if reply != QMessageBox.Yes:
                event.ignore()
                return

        # Hentikan background analyzer jika ada
        if hasattr(self, 'converter_page'):
            self.converter_page.stop_workers()

        # 4. Simpan posisi/ukuran jendela jika remember aktif
        if (mgr.get('ui.window_height_mode', 'full') == 'remember'
                or mgr.get('ui.remember_window', True)):
            geo = self.geometry()
            mgr.set('ui.window_position_x', geo.x())
            mgr.set('ui.window_position_y', geo.y())
            mgr.set('ui.window_width', geo.width())
            mgr.set('ui.window_height', geo.height())
            mgr.save()

        super().closeEvent(event)

    def _build_header(self) -> QFrame:
        header = QFrame()
        header.setObjectName("HeaderBar")
        layout = QHBoxLayout(header)
        layout.setContentsMargins(16, 0, 16, 0)
        layout.setSpacing(16)

        logo = QLabel("⚡  ARTISt Converter")
        logo.setObjectName("LogoLabel")
        layout.addWidget(logo)

        nav_container = QFrame()
        nav_container.setStyleSheet("""
            QFrame { background: #1c212b; border: 1px solid #2a3140; border-radius: 8px; padding: 3px; }
        """)
        nav_layout = QHBoxLayout(nav_container)
        nav_layout.setContentsMargins(3, 3, 3, 3)
        nav_layout.setSpacing(2)

        self.btn_converter = QPushButton("⚡ Converter")
        self.btn_converter.setProperty('navTab', True)
        self.btn_converter.setCheckable(True)
        self.btn_converter.setChecked(True)
        self.btn_converter.setCursor(Qt.PointingHandCursor)
        nav_layout.addWidget(self.btn_converter)

        self.btn_testlog = QPushButton("📋 TestLog")
        self.btn_testlog.setProperty('navTab', True)
        self.btn_testlog.setCheckable(True)
        self.btn_testlog.setCursor(Qt.PointingHandCursor)
        nav_layout.addWidget(self.btn_testlog)

        self.btn_parameters = QPushButton("📚 Parameters")
        self.btn_parameters.setProperty('navTab', True)
        self.btn_parameters.setCheckable(True)
        self.btn_parameters.setCursor(Qt.PointingHandCursor)
        nav_layout.addWidget(self.btn_parameters)

        self.btn_converter.clicked.connect(lambda: self._switch_page('converter'))
        self.btn_testlog.clicked.connect(lambda: self._switch_page('testlog'))
        self.btn_parameters.clicked.connect(lambda: self._switch_page('parameters'))

        layout.addWidget(nav_container)
        layout.addStretch()

        self.cmd_btn = QPushButton("⌘K")
        self.cmd_btn.setProperty('btnSmall', True)
        self.cmd_btn.setCursor(Qt.PointingHandCursor)
        self.cmd_btn.setToolTip("Command palette (akan datang)")
        self.cmd_btn.setEnabled(False)
        layout.addWidget(self.cmd_btn)

        self.theme_btn = QPushButton("🌙")
        self.theme_btn.setProperty('btnSmall', True)
        self.theme_btn.setCursor(Qt.PointingHandCursor)
        self.theme_btn.clicked.connect(self._toggle_theme)
        layout.addWidget(self.theme_btn)

        self.help_btn = QPushButton("?")
        self.help_btn.setProperty('btnSmall', True)
        self.help_btn.setCursor(Qt.PointingHandCursor)
        self.help_btn.setToolTip("About (F1)")
        self.help_btn.clicked.connect(self._open_about)
        layout.addWidget(self.help_btn)

        self.settings_btn = QPushButton("⚙")
        self.settings_btn.setProperty('btnSmall', True)
        self.settings_btn.setCursor(Qt.PointingHandCursor)
        self.settings_btn.setToolTip("Settings")
        self.settings_btn.clicked.connect(self._open_settings)
        layout.addWidget(self.settings_btn)

        return header

    def _build_statusbar(self) -> QFrame:
        bar = QFrame()
        bar.setObjectName("StatusBar")
        self.status_bar = bar
        layout = QHBoxLayout(bar)
        layout.setContentsMargins(16, 0, 16, 0)
        layout.setSpacing(16)

        dot = QLabel("●")
        dot.setStyleSheet("color: #10b981; font-size: 10px;")
        layout.addWidget(dot)

        self.status_label = QLabel("Ready")
        self.status_label.setProperty('statusText', True)
        layout.addWidget(self.status_label)

        layout.addWidget(self._sep_label())

        ac_label = QLabel("Aircraft: ")
        ac_label.setProperty('statusText', True)
        layout.addWidget(ac_label)

        self.status_aircraft = QLabel("PD1")
        self.status_aircraft.setProperty('statusStrong', True)
        layout.addWidget(self.status_aircraft)

        layout.addWidget(self._sep_label())

        src_label = QLabel("Source: ")
        src_label.setProperty('statusText', True)
        layout.addWidget(src_label)

        self.status_source = QLabel("—")
        self.status_source.setProperty('statusStrong', True)
        layout.addWidget(self.status_source)

        layout.addStretch()

        self.progress_status = QLabel("Idle")
        self.progress_status.setStyleSheet("color: #8b95a8; font-size: 10px; background: transparent;")
        layout.addWidget(self.progress_status)

        self.progress_bar = QProgressBar()
        self.progress_bar.setFixedWidth(120)
        self.progress_bar.setFixedHeight(5)
        self.progress_bar.setTextVisible(False)
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setValue(0)
        self.progress_bar.setStyleSheet("""
            QProgressBar { background: #232936; border: none; border-radius: 3px; }
            QProgressBar::chunk { background: #10b981; border-radius: 3px; }
        """)
        layout.addWidget(self.progress_bar)

        self.progress_pct = QLabel("0%")
        self.progress_pct.setStyleSheet("color: #8b95a8; font-size: 10px; font-family: 'Cascadia Code', monospace; background: transparent;")
        self.progress_pct.setFixedWidth(36)
        layout.addWidget(self.progress_pct)

        return bar

    def set_progress(self, pct: int, text: str = None):
        self.progress_bar.setValue(max(0, min(100, pct)))
        self.progress_pct.setText(f"{pct}%")
        if text is not None:
            self.progress_status.setText(text)

    def _sep_label(self) -> QLabel:
        sep = QLabel("|")
        sep.setStyleSheet("color: #2a3140; font-size: 11px;")
        return sep

    def _switch_page(self, page: str):
        current = self.stack.currentWidget()

        if current == self.parameters_page and page != 'parameters':
            if not self.parameters_page.prompt_save_if_dirty():
                self._sync_nav_buttons()
                return
        if current == self.testlog_page and page != 'testlog':
            if not self.testlog_page.prompt_save_if_dirty():
                self._sync_nav_buttons()
                return

        if page == 'converter':
            self.stack.setCurrentWidget(self.converter_page)
        elif page == 'testlog':
            self.stack.setCurrentWidget(self.testlog_page)
        elif page == 'parameters':
            self.stack.setCurrentWidget(self.parameters_page)

        show_extras = (page == 'converter')
        self.event_stream.setVisible(show_extras)
        self.status_bar.setVisible(show_extras)

        # TestLog & Parameters punya toolbar bertombol di bawah header
        self.toast_manager.set_top_offset(58 if page == 'converter' else 168)

        self._sync_nav_buttons()

    def _open_settings(self):
        dialog = SettingsDialog(self)
        dialog.settings_applied.connect(self._apply_settings)
        dialog.exec_()

        try:
            walk_and_migrate(self, ThemeColors.instance().theme)
        except Exception:
            pass

    def _apply_settings(self, data: dict):
        if any(k in data for k in ('ui.font_family', 'ui.font_size', 'ui.theme')):
            self._reload_stylesheet()
            if 'ui.theme' in data:
                self._update_theme_button(data['ui.theme'])
                try:
                    ThemeColors.instance().emit_changed()
                except Exception:
                    pass

        if any(k in data for k in ('ui.window_height_mode', 'ui.window_height', 'ui.window_center', 'ui.window_width')):
            self._apply_window_geometry_from_settings()

        if 'aircraft.list' in data or 'aircraft.db_map' in data:
            self.app_state.update_aircraft_config(data.get('aircraft.list', []), data.get('aircraft.db_map', {}))

        if any(k.startswith('convert.') for k in data):
            self.app_state.apply_convert_defaults(data)

        if 'behavior.log_history_max' in data:
            self.event_stream._max_events = data['behavior.log_history_max']

        if 'advanced.log_level' in data:
            try:
                from ..utils.logger import apply_log_level
                apply_log_level(data['advanced.log_level'])
            except Exception:
                pass

        if 'ui.event_stream_default' in data:
            default_collapsed = (data['ui.event_stream_default'] == 'collapsed')
            if default_collapsed and not self.event_stream.is_collapsed():
                self.event_stream.toggle_collapse()
            elif not default_collapsed and self.event_stream.is_collapsed():
                self.event_stream.toggle_collapse()

        self.event_stream.add_event('success', '✓', 'Settings applied', '')

    def _reload_stylesheet(self, theme: str = None):
        mgr = SettingsManager.instance()
        if theme is None:
            theme = mgr.get('ui.theme', 'dark')

        font_size = mgr.get('ui.font_size', 13)
        font_family = mgr.get('ui.font_family', 'Segoe UI')

        QApplication.instance().setFont(QFont(font_family, font_size))

        try:
            from ..main import load_stylesheet
            qss = load_stylesheet(font_size=font_size, font_family=font_family, theme=theme)
        except Exception:
            import re
            theme_file = f'{theme}.qss'
            qss = ""
            for p in [THEME_DIR / theme_file, THEME_DIR / 'dark.qss']:
                if p.exists():
                    with open(p, 'r', encoding='utf-8') as f:
                        qss = f.read()
                    break
            if qss:
                qss = re.sub(r'font-family:\s*[^;]+;', f'font-family: "{font_family}", "Arial", sans-serif;', qss)
                scale = max(0.7, min(2.0, font_size / 13.0))
                qss = re.sub(r'font-size:\s*(\d+)px', lambda m: f"font-size: {max(8, round(int(m.group(1)) * scale))}px", qss)

        if qss:
            QApplication.instance().setStyleSheet(qss)

        try:
            walk_and_migrate(self, theme)
        except Exception as e:
            logger.error(f"[ThemeMigrator] error: {e}")

    def _toggle_theme(self):
        mgr = SettingsManager.instance()
        current = mgr.get('ui.theme', 'dark')
        new_theme = 'light' if current == 'dark' else 'dark'

        mgr.set('ui.theme', new_theme)
        mgr.save()

        self._update_theme_button(new_theme)
        self._reload_stylesheet(theme=new_theme)

        try:
            ThemeColors.instance().emit_changed()
        except Exception:
            pass

        self.event_stream.add_event('success', '✓', f"Theme: <b>{new_theme.capitalize()}</b>", '')

    def _update_theme_button(self, theme: str):
        if not hasattr(self, 'theme_btn'):
            return
        if theme == 'light':
            self.theme_btn.setText('☀')
            self.theme_btn.setToolTip("Switch ke Dark theme")
        else:
            self.theme_btn.setText('🌙')
            self.theme_btn.setToolTip("Switch ke Light theme")

    def _apply_window_geometry_from_settings(self):
        mgr = SettingsManager.instance()
        mode = mgr.get('ui.window_height_mode', 'full')

        screen = QApplication.primaryScreen()
        if not screen:
            return
        avail = screen.availableGeometry()
        center = mgr.get('ui.window_center', True)

        FRAME_EXTRA_H = 42
        FRAME_EXTRA_W = 16

        if mode == 'remember':
            x = mgr.get('ui.window_position_x', -1)
            y = mgr.get('ui.window_position_y', -1)
            w = mgr.get('ui.window_width', 1280)
            h = mgr.get('ui.window_height', 800)
            if x >= 0 and y >= 0 and w > 200 and h > 200:
                self.resize(w, h)
                self.move(x, y)
                return
            mode = 'full'

        client_h = min(mgr.get('ui.window_height', 800), avail.height() - FRAME_EXTRA_H) if mode == 'custom' else avail.height() - FRAME_EXTRA_H
        client_w = min(mgr.get('ui.window_width', 1280), avail.width() - FRAME_EXTRA_W)

        client_h = max(400, client_h)
        client_w = max(800, client_w)

        frame_x = avail.x() + (avail.width() - client_w - FRAME_EXTRA_W) // 2 if center else avail.x()
        self.resize(client_w, client_h)
        self.move(frame_x, avail.y())

    def _sync_nav_buttons(self):
        cur = self.stack.currentWidget()
        for btn, page in zip((self.btn_converter, self.btn_testlog, self.btn_parameters), 
                             (self.converter_page, self.testlog_page, self.parameters_page)):
            btn.blockSignals(True)
            btn.setChecked(cur == page)
            btn.blockSignals(False)

    def show_toast(self, toast_type: str, message: str):
        if not self.toast_manager:
            return

        mgr = SettingsManager.instance()
        short_ms = int(mgr.get('ui.toast_duration_short', 3000))
        long_ms = int(mgr.get('ui.toast_duration_long', 6000))

        duration = short_ms
        msg_lower = (message or '').lower()

        if 'job' in msg_lower or toast_type == 'error':
            duration = long_ms
        elif toast_type == 'warning':
            duration = max(short_ms, int((short_ms + long_ms) / 2))
        elif toast_type == 'success':
            duration = max(short_ms, min(long_ms, short_ms + 1000))

        self.toast_manager.show(message, toast_type, duration)

    def log_event(self, event_type: str, icon: str, text: str, actions=None):
        if actions is None and '.0xl' in text:
            actions = ['Preview']
        self.event_stream.add_event(event_type, icon, text, actions)