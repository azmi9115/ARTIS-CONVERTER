"""Settings Tabs — 7 kategori dengan load/collect."""
from PyQt5.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit,
    QComboBox, QCheckBox, QSpinBox, QRadioButton, QButtonGroup,
    QScrollArea, QFrame, QPushButton, QMessageBox,
)
from PyQt5.QtCore import Qt

from ..widgets.settings_widgets import (
    SettingsSection, SettingRow, PathSelector,
    KeyValueEditor,
)

from ..theme import C

# ============================================================
# HELPER WIDGETS (sama seperti sebelumnya)
# ============================================================

def _make_scroll(widget: QWidget) -> QScrollArea:
    from ..theme import C
    scroll = QScrollArea()
    scroll.setWidgetResizable(True)
    scroll.setFrameShape(QFrame.NoFrame)
    scroll.setStyleSheet("""
        QScrollArea {{ background: {}; border: none; }}
        QScrollArea > QWidget > QWidget {{ background: {}; }}
    """.format(C('bg_1'), C('bg_1')))
    scroll.setWidget(widget)
    return scroll


def _content_widget() -> tuple:
    from ..theme import C
    w = QWidget()
    w.setObjectName("TabContent")
    w.setStyleSheet("""
        QWidget#TabContent {{ background: {}; }}
    """.format(C('bg_1')))
    layout = QVBoxLayout(w)
    layout.setContentsMargins(24, 24, 24, 24)
    layout.setSpacing(20)
    return w, layout


def _styled_combo(items):
    cb = QComboBox()
    cb.addItems(items)
    cb.setStyleSheet("""
        QComboBox {{
            background: {};
            border: 1px solid {};
            border-radius: 6px;
            padding: 6px 10px;
            color: {};
            font-size: 12px;
            min-width: 140px;
        }}
        QComboBox:focus {{ border-color: {}; }}
        QComboBox QAbstractItemView {{
            background: {};
            color: {};
            selection-background-color: {};
            selection-color: #ffffff;
            border: 1px solid {};
        }}
    """.format(
        C('bg_2'), C('border'), C('text_1'),
        C('accent'),
        C('bg_2'), C('text_1'), C('bg_select'), C('border'),
    ))
    return cb


def _styled_checkbox(text):
    cb = QCheckBox(text)
    cb.setCursor(Qt.PointingHandCursor)
    cb.setStyleSheet("""
        QCheckBox {{
            color: {}; font-size: 12px; spacing: 8px;
            background: transparent;
        }}
        QCheckBox:hover {{ color: {}; }}
        QCheckBox::indicator {{
            width: 14px; height: 14px;
            border: 1px solid {};
            border-radius: 3px;
            background: {};
        }}
        QCheckBox::indicator:checked {{
            background: {};
            border-color: {};
        }}
    """.format(
        C('text_2'), C('text_1'),
        C('border_light'), C('bg_1'),
        C('accent'), C('accent'),
    ))
    return cb


def _styled_spin(min_v, max_v, default, suffix=''):
    sp = QSpinBox()
    sp.setRange(min_v, max_v)
    sp.setValue(default)
    if suffix:
        sp.setSuffix(suffix)
    sp.setStyleSheet("""
        QSpinBox {{
            background: {};
            border: 1px solid {};
            border-radius: 6px;
            padding: 6px 8px;
            color: {};
            font-size: 12px;
            min-width: 100px;
        }}
        QSpinBox:focus {{ border-color: {}; }}
    """.format(C('bg_2'), C('border'), C('text_1'), C('accent')))
    return sp


def _make_radio(text):
    rb = QRadioButton(text)
    rb.setStyleSheet("""
        QRadioButton {{
            color: {}; font-size: 12px; spacing: 8px;
            background: transparent;
        }}
        QRadioButton:hover {{ color: {}; }}
        QRadioButton::indicator {{
            width: 14px; height: 14px;
            border: 1px solid {};
            border-radius: 7px;
            background: {};
        }}
        QRadioButton::indicator:checked {{
            background: {}; border-color: {};
        }}
    """.format(
        C('text_2'), C('text_1'),
        C('border_light'), C('bg_1'),
        C('accent'), C('accent'),
    ))
    return rb


# ============================================================
# TAB 1 — GENERAL
# ============================================================

class GeneralTab(QWidget):
    section = 'general'

    def __init__(self, mgr):
        super().__init__()
        self.mgr = mgr

        from ..theme import C

        content, layout = _content_widget()

        sec = SettingsSection(
            "TENTANG APLIKASI",
            "ARTISt Converter V2.0 — konversi file Magali (.txt) ke format .0xl.")
        layout.addWidget(sec)

        version_row = QWidget()
        vr = QHBoxLayout(version_row)
        vr.setContentsMargins(0, 0, 0, 0)
        lbl = QLabel("Version")
        lbl.setStyleSheet(
            "color: {}; font-size: 12px;".format(C('text_1')))
        vr.addWidget(lbl)
        vr.addStretch()
        val = QLabel("2.0.0")
        val.setStyleSheet(
            "color: {}; font-size: 12px; font-family: monospace;".format(
                C('text_2')))
        vr.addWidget(val)
        sec.add_widget(version_row)

        info = QLabel(
            "Konfigurasi lebih lanjut ada di tab lain:\n\n"
            "• Aircraft — binding aircraft ke parameter DB\n"
            "• Folders — folder default & history\n"
            "• Convert — default options untuk convert\n"
            "• UI — tampilan, font, tema\n"
            "• Behavior — perilaku aplikasi\n"
            "• Advanced — logging, cache")
        info.setStyleSheet("""
            color: {};
            font-size: 11px;
            background: {};
            border: 1px solid {};
            border-radius: 6px;
            padding: 16px;
        """.format(C('text_3'), C('bg_2'), C('border')))
        info.setWordWrap(True)
        layout.addWidget(info)

        layout.addStretch()

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.addWidget(_make_scroll(content))

    def load_from_mgr(self):
        pass   # tidak ada setting di tab General

    def collect_data(self) -> dict:
        return {}


# ============================================================
# TAB 2 — AIRCRAFT
# ============================================================

class AircraftTab(QWidget):
    section = 'aircraft'

    def __init__(self, mgr):
        super().__init__()
        self.mgr = mgr

        content, layout = _content_widget()

        sec1 = SettingsSection(
            "DATABASE MAPPING",
            "Daftar aircraft + file parameter database (.art) yang terkait.\n"
            "Aircraft yang muncul di dropdown Converter diambil dari tabel ini.")
        layout.addWidget(sec1)

        self.db_map_editor = KeyValueEditor(
            key_label="Aircraft",
            value_label="File DB (.art)",
            value_mode='file_art')
        sec1.add_widget(self.db_map_editor)

        sec2 = SettingsSection("DEFAULT")
        layout.addWidget(sec2)

        self.last_aircraft_combo = _styled_combo(["PD1"])
        sec2.add_widget(SettingRow(
            "Aircraft terakhir", self.last_aircraft_combo,
            hint="Aircraft yang otomatis ter-select saat app dibuka"))

        layout.addStretch()

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.addWidget(_make_scroll(content))

    def load_from_mgr(self):
        db_map = self.mgr.get('aircraft.db_map', {})
        self.db_map_editor.set_data(db_map)

        # Aircraft list = keys dari db_map
        ac_list = list(db_map.keys())

        self.last_aircraft_combo.clear()
        self.last_aircraft_combo.addItems(ac_list)
        current = self.mgr.get('aircraft.last_aircraft', 'PD1')
        if current in ac_list:
            self.last_aircraft_combo.setCurrentText(current)
        elif ac_list:
            self.last_aircraft_combo.setCurrentText(ac_list[0])

    def collect_data(self) -> dict:
        db_map = self.db_map_editor.get_data()
        ac_list = list(db_map.keys())

        last_ac = self.last_aircraft_combo.currentText()
        if ac_list and last_ac not in ac_list:
            last_ac = ac_list[0]

        return {
            'aircraft.list': ac_list,
            'aircraft.db_map': db_map,
            'aircraft.last_aircraft': last_ac,
        }


# ============================================================
# TAB 3 — FOLDERS
# ============================================================

class FoldersTab(QWidget):
    section = 'folders'

    def __init__(self, mgr):
        super().__init__()
        self.mgr = mgr

        content, layout = _content_widget()

        sec1 = SettingsSection(
            "RIWAYAT FOLDER",
            "Folder terakhir yang pernah dibuka.")
        layout.addWidget(sec1)

        self.root_folder = PathSelector(mode='dir')
        sec1.add_widget(SettingRow(
            "Converter root", self.root_folder))

        self.testlog_root = PathSelector(mode='dir')
        sec1.add_widget(SettingRow(
            "TestLog archive", self.testlog_root))

        # ---- Parameter DB dengan Default button ----
        param_row = QWidget()
        param_hl = QHBoxLayout(param_row)
        param_hl.setContentsMargins(0, 0, 0, 0)
        param_hl.setSpacing(6)

        self.parameter_file = PathSelector(mode='file')
        param_hl.addWidget(self.parameter_file, 1)

        from PyQt5.QtWidgets import QPushButton
        default_btn = QPushButton("Default")
        default_btn.setCursor(Qt.PointingHandCursor)
        default_btn.setToolTip("Set ke folder parameter software")
        from ..theme import C
        default_btn.setStyleSheet("""
            QPushButton {{
                background: {};
                color: {};
                border: 1px solid {};
                border-radius: 6px;
                padding: 8px 14px;
                font-size: 11px;
                min-width: 70px;
            }}
            QPushButton:hover {{ background: {}; }}
        """.format(C('bg_3'), C('text_1'), C('border'), C('bg_2')))
        default_btn.clicked.connect(self._on_default_parameter)
        param_hl.addWidget(default_btn)

        sec1.add_widget(SettingRow("Parameter DB", param_row))

        # ---- Output ----
        sec2 = SettingsSection(
            "OUTPUT FILE",
            "Di mana file .0xl hasil convert disimpan.")
        layout.addWidget(sec2)

        self.output_mode_group = QButtonGroup(self)
        self.rb_source = _make_radio("Di folder source (default)")
        self.rb_custom = _make_radio("Folder custom")
        self.output_mode_group.addButton(self.rb_source, 0)
        self.output_mode_group.addButton(self.rb_custom, 1)
        sec2.add_widget(self.rb_source)
        sec2.add_widget(self.rb_custom)

        self.output_folder = PathSelector(mode='dir')
        sec2.add_widget(self.output_folder)

        # ---- Reset ----
        sec3 = SettingsSection("RESET")
        layout.addWidget(sec3)

        from PyQt5.QtWidgets import QPushButton as _PB
        clear_btn = _PB("🗑  Bersihkan riwayat folder")
        clear_btn.setCursor(Qt.PointingHandCursor)
        clear_btn.setStyleSheet("""
            QPushButton {{
                background: {}; color: {};
                border: 1px solid {};
                border-radius: 6px;
                padding: 8px 14px;
                font-size: 12px;
            }}
            QPushButton:hover {{
                background: {};
                border-color: {};
            }}
        """.format(C('bg_3'), C('danger'), C('border'),
                   C('bg_2'), C('danger')))
        clear_btn.clicked.connect(self._on_clear_history)
        sec3.add_widget(clear_btn)

        layout.addStretch()

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.addWidget(_make_scroll(content))

    def _on_default_parameter(self):
        """Set parameter DB ke folder software."""
        from pathlib import Path
        try:
            from ...core.paths import USER_PARAMETERS_DIR, PARAMETERS_DIR
        except Exception:
            return

        # Cari Parameter1.art di user folder dulu, kemudian bundle
        for base in [USER_PARAMETERS_DIR, PARAMETERS_DIR]:
            if not base or not base.exists():
                continue
            f = base / 'Parameter1.art'
            if f.exists():
                self.parameter_file.set_value(str(f))
                return

        # Fallback: set ke folder saja
        if USER_PARAMETERS_DIR.exists():
            self.parameter_file.set_value(str(USER_PARAMETERS_DIR))

    def _on_clear_history(self):
        reply = QMessageBox.question(
            self, "Bersihkan Riwayat",
            "Hapus riwayat folder?\n\n"
            "Aplikasi tidak akan auto-load folder terakhir.",
            QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
        if reply == QMessageBox.Yes:
            self.root_folder.set_value('')
            self.testlog_root.set_value('')
            self.parameter_file.set_value('')

    def load_from_mgr(self):
        self.root_folder.set_value(
            self.mgr.get('folders.last_root_folder', ''))
        self.testlog_root.set_value(
            self.mgr.get('folders.last_testlog_root', ''))
        self.parameter_file.set_value(
            self.mgr.get('folders.last_parameter_file', ''))

        mode = self.mgr.get('folders.default_output_mode', 'source')
        if mode == 'custom':
            self.rb_custom.setChecked(True)
        else:
            self.rb_source.setChecked(True)

        self.output_folder.set_value(
            self.mgr.get('folders.default_output_folder', ''))

    def collect_data(self) -> dict:
        return {
            'folders.last_root_folder': self.root_folder.value(),
            'folders.last_testlog_root': self.testlog_root.value(),
            'folders.last_parameter_file': self.parameter_file.value(),
            'folders.default_output_mode': (
                'custom' if self.rb_custom.isChecked() else 'source'),
            'folders.default_output_folder': self.output_folder.value(),
        }


# ============================================================
# TAB 4 — CONVERT
# ============================================================

class ConvertTab(QWidget):
    section = 'convert'

    def __init__(self, mgr):
        super().__init__()
        self.mgr = mgr

        content, layout = _content_widget()

        sec1 = SettingsSection(
            "DEFAULT CONVERT OPTIONS",
            "Nilai default saat aplikasi dibuka.")
        layout.addWidget(sec1)

        self.limitter_combo = _styled_combo(["Space", "Colon"])
        sec1.add_widget(SettingRow("Time Limitter", self.limitter_combo))

        self.cb_flutter = _styled_checkbox(
            "Flutter Format otomatis untuk rate 128 Hz")
        sec1.add_widget(self.cb_flutter)

        self.cb_full_time = _styled_checkbox("Full Time")
        sec1.add_widget(self.cb_full_time)

        self.cb_original = _styled_checkbox("Original Filename")
        sec1.add_widget(self.cb_original)

        sec2 = SettingsSection("BACKUP & TIMELOG")
        layout.addWidget(sec2)

        self.cb_auto_backup = _styled_checkbox(
            "Auto-backup parameter DB")
        sec2.add_widget(self.cb_auto_backup)

        self.backup_mode_combo = _styled_combo([
            "Per session", "Per convert", "Never"])
        sec2.add_widget(SettingRow(
            "Backup mode", self.backup_mode_combo))

        self.cb_auto_timelog = _styled_checkbox("Auto-save TIMELOG")
        sec2.add_widget(self.cb_auto_timelog)

        self.timelog_format_combo = _styled_combo(["CSV", "TXT"])
        sec2.add_widget(SettingRow(
            "TIMELOG format", self.timelog_format_combo))

        layout.addStretch()

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.addWidget(_make_scroll(content))

    def load_from_mgr(self):
        # Limitter
        limitter = self.mgr.get('convert.default_limitter', 'space')
        self.limitter_combo.setCurrentText(
            "Colon" if limitter == 'colon' else "Space")

        self.cb_flutter.setChecked(
            self.mgr.get('convert.default_flutter_128', True))
        self.cb_full_time.setChecked(
            self.mgr.get('convert.default_full_time', False))
        self.cb_original.setChecked(
            self.mgr.get('convert.default_original', False))

        self.cb_auto_backup.setChecked(
            self.mgr.get('convert.auto_backup_parlist', True))

        bmode_map = {
            'per_session': 0, 'per_convert': 1, 'never': 2,
        }
        bmode = self.mgr.get('convert.backup_mode', 'per_session')
        self.backup_mode_combo.setCurrentIndex(bmode_map.get(bmode, 0))

        self.cb_auto_timelog.setChecked(
            self.mgr.get('convert.auto_save_timelog', True))

        fmt = self.mgr.get('convert.timelog_format', 'csv')
        self.timelog_format_combo.setCurrentText(
            'CSV' if fmt == 'csv' else 'TXT')

    def collect_data(self) -> dict:
        """Collect convert settings."""
        return {
            'convert.default_limitter': (
                'colon' if self.limitter_combo.currentText() == 'Colon'
                else 'space'),
            'convert.default_flutter_128': self.cb_flutter.isChecked(),
            'convert.default_full_time': self.cb_full_time.isChecked(),
            'convert.default_original': self.cb_original.isChecked(),
            'convert.auto_backup_parlist': self.cb_auto_backup.isChecked(),
            'convert.backup_mode': [
                'per_session', 'per_convert', 'never'
            ][self.backup_mode_combo.currentIndex()],
            'convert.auto_save_timelog': self.cb_auto_timelog.isChecked(),
            'convert.timelog_format': (
                'csv' if self.timelog_format_combo.currentText() == 'CSV'
                else 'txt'),
        }


# ============================================================
# TAB 5 — UI
# ============================================================

class UITab(QWidget):
    section = 'ui'

    def __init__(self, mgr):
        super().__init__()
        self.mgr = mgr

        content, layout = _content_widget()

        # ---- Theme ----
        sec1 = SettingsSection("THEME")
        layout.addWidget(sec1)

        self.theme_combo = _styled_combo(["Dark", "Light"])
        self.theme_combo.setToolTip("Pilih tema aplikasi")
        self.theme_combo.currentIndexChanged.connect(self._on_theme_preview)
        sec1.add_widget(SettingRow(
            "Tema", self.theme_combo,
            hint="Preview langsung — Apply untuk menyimpan"))

        # ---- Font ----
        sec2 = SettingsSection("FONT")
        layout.addWidget(sec2)

        self.font_family_combo = _styled_combo([
            "Segoe UI", "Consolas", "Cascadia Code", "Arial", "Tahoma"])
        self.font_family_combo.setEditable(True)
        sec2.add_widget(SettingRow(
            "Font Family", self.font_family_combo))

        self.font_size_spin = _styled_spin(10, 18, 13, ' pt')
        sec2.add_widget(SettingRow("Font Size", self.font_size_spin))

        # ---- Window ----
        sec3 = SettingsSection(
            "JENDELA", "Perilaku jendela saat dibuka.")
        layout.addWidget(sec3)

        self.window_mode_combo = _styled_combo([
            "Full height", "Custom height", "Remember last"])
        sec3.add_widget(SettingRow(
            "Window startup", self.window_mode_combo))

        self.window_height_spin = _styled_spin(400, 3000, 800, ' px')
        sec3.add_widget(SettingRow(
            "Custom height", self.window_height_spin))

        self.cb_center = _styled_checkbox(
            "Center window horizontally")
        sec3.add_widget(self.cb_center)

        self.cb_remember_pos = _styled_checkbox(
            "Ingat posisi jendela terakhir")
        sec3.add_widget(self.cb_remember_pos)

        # ---- Event Stream ----
        sec4 = SettingsSection("EVENT STREAM")
        layout.addWidget(sec4)

        self.event_default_combo = _styled_combo(["Collapsed", "Expanded"])
        sec4.add_widget(SettingRow(
            "Default state", self.event_default_combo))

        layout.addStretch()

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.addWidget(_make_scroll(content))

    def _on_theme_preview(self, index):
        """Live preview theme."""
        theme = 'dark' if index == 0 else 'light'
        self._preview_theme = theme
        if hasattr(self, '_dialog_ref') and self._dialog_ref:
            try:
                self._dialog_ref._preview_theme(theme)
            except Exception:
                pass

    def load_from_mgr(self):
        theme_map = {'dark': 0, 'light': 1}
        self.theme_combo.setCurrentIndex(
            theme_map.get(self.mgr.get('ui.theme', 'dark'), 0))

        self.font_family_combo.setCurrentText(
            self.mgr.get('ui.font_family', 'Segoe UI'))
        self.font_size_spin.setValue(
            self.mgr.get('ui.font_size', 13))

        wmode_map = {'full': 0, 'custom': 1, 'remember': 2}
        self.window_mode_combo.setCurrentIndex(
            wmode_map.get(self.mgr.get('ui.window_height_mode', 'full'), 0))
        self.window_height_spin.setValue(
            self.mgr.get('ui.window_height', 800))
        self.cb_center.setChecked(
            self.mgr.get('ui.window_center', True))
        self.cb_remember_pos.setChecked(
            self.mgr.get('ui.remember_window', True))

        ev_map = {'collapsed': 0, 'expanded': 1}
        self.event_default_combo.setCurrentIndex(
            ev_map.get(self.mgr.get('ui.event_stream_default', 'collapsed'), 0))

    def collect_data(self) -> dict:
        return {
            'ui.theme': ['dark', 'light'][
                self.theme_combo.currentIndex()],
            'ui.font_family': self.font_family_combo.currentText().strip() or 'Segoe UI',
            'ui.font_size': self.font_size_spin.value(),
            'ui.window_height_mode': ['full', 'custom', 'remember'][
                self.window_mode_combo.currentIndex()],
            'ui.window_height': self.window_height_spin.value(),
            'ui.window_center': self.cb_center.isChecked(),
            'ui.remember_window': self.cb_remember_pos.isChecked(),
            'ui.event_stream_default': ['collapsed', 'expanded'][
                self.event_default_combo.currentIndex()],
        }

# ============================================================
# TAB 6 — BEHAVIOR
# ============================================================

class BehaviorTab(QWidget):
    section = 'behavior'

    def __init__(self, mgr):
        super().__init__()
        self.mgr = mgr

        content, layout = _content_widget()

        # ---- Konfirmasi ----
        sec1 = SettingsSection("KONFIRMASI")
        layout.addWidget(sec1)

        self.cb_confirm_exit = _styled_checkbox(
            "Konfirmasi saat keluar aplikasi")
        sec1.add_widget(self.cb_confirm_exit)

        self.cb_confirm_overwrite = _styled_checkbox(
            "Konfirmasi saat overwrite file output")
        sec1.add_widget(self.cb_confirm_overwrite)

        # ---- Auto-load ----
        sec2 = SettingsSection(
            "AUTO-LOAD", "Otomatis restore state saat app dibuka.")
        layout.addWidget(sec2)

        self.cb_auto_testlog = _styled_checkbox(
            "Auto-load TestLog terakhir")
        sec2.add_widget(self.cb_auto_testlog)

        self.cb_auto_operation = _styled_checkbox(
            "Auto-load operation terakhir")
        sec2.add_widget(self.cb_auto_operation)

        # ---- Validasi ----
        sec3 = SettingsSection("VALIDASI")
        layout.addWidget(sec3)

        self.cb_validate = _styled_checkbox(
            "Validasi time range sebelum convert")
        sec3.add_widget(self.cb_validate)

        self.cb_skip_invalid = _styled_checkbox(
            "Skip invalid row di batch")
        sec3.add_widget(self.cb_skip_invalid)

        # ---- Cache ----
        sec4 = SettingsSection("CACHE")
        layout.addWidget(sec4)

        self.cb_cache_time = _styled_checkbox(
            "Cache first/last time file MAGALI")
        sec4.add_widget(self.cb_cache_time)

        self.log_max_spin = _styled_spin(50, 2000, 200)
        sec4.add_widget(SettingRow(
            "Max entries event stream", self.log_max_spin))

        layout.addStretch()

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.addWidget(_make_scroll(content))

    def load_from_mgr(self):
        """Load behavior settings dari manager."""
        self.cb_confirm_exit.setChecked(
            self.mgr.get('behavior.confirm_exit', True))
        self.cb_confirm_overwrite.setChecked(
            self.mgr.get('behavior.confirm_overwrite', True))
        self.cb_auto_testlog.setChecked(
            self.mgr.get('behavior.auto_load_last_testlog', True))
        self.cb_auto_operation.setChecked(
            self.mgr.get('behavior.auto_load_last_operation', True))
        self.cb_validate.setChecked(
            self.mgr.get('behavior.validate_before_convert', True))
        self.cb_skip_invalid.setChecked(
            self.mgr.get('behavior.batch_skip_invalid', True))
        self.cb_cache_time.setChecked(
            self.mgr.get('behavior.cache_time_metadata', True))
        self.log_max_spin.setValue(
            self.mgr.get('behavior.log_history_max', 200))

    def collect_data(self) -> dict:
        """Collect behavior settings."""
        return {
            'behavior.confirm_exit': self.cb_confirm_exit.isChecked(),
            'behavior.confirm_overwrite': self.cb_confirm_overwrite.isChecked(),
            'behavior.auto_load_last_testlog': self.cb_auto_testlog.isChecked(),
            'behavior.auto_load_last_operation': self.cb_auto_operation.isChecked(),
            'behavior.validate_before_convert': self.cb_validate.isChecked(),
            'behavior.batch_skip_invalid': self.cb_skip_invalid.isChecked(),
            'behavior.cache_time_metadata': self.cb_cache_time.isChecked(),
            'behavior.log_history_max': self.log_max_spin.value(),
        }

# ============================================================
# TAB 7 — ADVANCED
# ============================================================

class AdvancedTab(QWidget):
    section = 'advanced'

    def __init__(self, mgr):
        super().__init__()
        self.mgr = mgr

        content, layout = _content_widget()

        sec1 = SettingsSection("LOGGING")
        layout.addWidget(sec1)

        self.log_level_combo = _styled_combo([
            "DEBUG", "INFO", "WARNING", "ERROR"])
        sec1.add_widget(SettingRow(
            "Log level", self.log_level_combo,
            hint="DEBUG = verbose, ERROR = hanya error"))

        self.log_retention_spin = _styled_spin(1, 365, 30, ' hari')
        sec1.add_widget(SettingRow(
            "Retensi log", self.log_retention_spin))

        sec2 = SettingsSection(
            "RESET", "Tindakan di bawah tidak bisa dibatalkan.")
        layout.addWidget(sec2)

        reset_btn = QPushButton("⚠  Reset semua settings ke default")
        reset_btn.setCursor(Qt.PointingHandCursor)
        from ..theme import C
        reset_btn.setStyleSheet("""
            QPushButton {{
                background: {}; color: {};
                border: 1px solid {};
                border-radius: 6px;
                padding: 8px 14px;
                font-size: 12px;
            }}
            QPushButton:hover {{
                background: {};
            }}
        """.format(C('bg_3'), C('danger'), C('danger'), C('bg_2')))
        reset_btn.clicked.connect(self._on_reset_all)
        sec2.add_widget(reset_btn)

        layout.addStretch()

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.addWidget(_make_scroll(content))

    def _on_reset_all(self):
        reply = QMessageBox.question(
            self, "Reset Semua Settings",
            "Yakin ingin mereset SEMUA settings ke default?\n\n"
            "Semua preferensi Anda akan hilang.",
            QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
        if reply == QMessageBox.Yes:
            self.mgr.reset_all()
            self.mgr.save()
            # Signal ke dialog untuk reload semua tab
            if hasattr(self, '_dialog_ref'):
                self._dialog_ref._reload_tabs()

    def load_from_mgr(self):
        self.log_level_combo.setCurrentText(
            self.mgr.get('advanced.log_level', 'INFO'))
        self.log_retention_spin.setValue(
            self.mgr.get('advanced.log_retention_days', 30))

    def collect_data(self) -> dict:
        return {
            'advanced.log_level': self.log_level_combo.currentText(),
            'advanced.log_retention_days': self.log_retention_spin.value(),
        }