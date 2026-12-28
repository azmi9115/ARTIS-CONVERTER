"""Converter page — halaman utama konversi MAGALI → .0xl."""
from pathlib import Path
from typing import List, Optional, Set, Tuple
from PyQt5.QtCore import Qt, QTimer, pyqtSignal
from PyQt5.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QFrame,
    QLabel, QComboBox, QPushButton, QScrollArea,
    QFileDialog, QMessageBox,
)

from ...core.converter import (
    ConvertJob, assign_unique_output_names, compute_job_output_name,
    compute_job_output_path,
)
from ...core.file_header import validate_output_filename
from ...core.filename_parser import parse_magali_filename
from ...core.settings import SettingsManager
from ...core.time_utils import adjust_time, check_time_range, validate_time_format
from ...workers.analyze_worker import AnalyzeWorker
from ..widgets.file_tree import FileTree
from ..widgets.file_info import FileInfoPanel
from ..widgets.output_preview import OutputPreview


class ConverterPage(QWidget):

    event_log = pyqtSignal(str, str, str)   # (type, icon, text)
    toast = pyqtSignal(str, str)            # (type, message)
    source_loaded = pyqtSignal(object)      # SourceFile

    def __init__(self, state, parent=None):
        super().__init__(parent)
        self.state = state
        self._worker = None
        self._analyze_worker: Optional[AnalyzeWorker] = None
        self._analyze_req_id = 0
        self._backed_up_pairs: Set[Tuple[str, str]] = set()
        self._timelog_warned = False
        self._is_converting = False

        root = QHBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        root.addWidget(self._build_sidebar())
        root.addWidget(self._build_workspace(), 1)

        # Wire up state signals
        self.state.aircraft_changed.connect(self._on_aircraft_changed)
        self.state.db_changed.connect(self._on_db_changed)
        self.state.aircraft_list_changed.connect(
            self._on_aircraft_list_changed)
        self.state.source_changed.connect(self._on_source_changed)
        self.state.description_changed.connect(self._on_description_changed)
        self.state.options_changed.connect(self._on_options_changed)
        self.state.testlog_changed.connect(self._on_testlog_state_changed)
        self.state.db_status_changed.connect(self._on_db_status_changed)

        # Initial sync
        self._on_aircraft_changed(self.state.aircraft)
        self._on_db_changed(self.state.db_mode, self.state.db_file)
        self._on_db_status_changed()

        # Auto-load root folder terakhir (sesuai behavior settings)
        self._autoload_last_folder()

    def _autoload_last_folder(self):
        """Load folder terakhir + restore TestLog terakhir sesuai behavior settings."""
        from ...utils.config import get_last_testlog_file

        mgr = SettingsManager.instance()
        auto_op = mgr.get('behavior.auto_load_last_operation', True)
        auto_tl = mgr.get('behavior.auto_load_last_testlog', True)

        if auto_op:
            loaded = self.file_tree.autoload_last_folder()
            if loaded:
                root = self.file_tree._root_path
                if root:
                    self.event_log.emit('info', '📁',
                        "Folder terakhir dimuat: <b>{}</b>".format(root.name))

        # Restore TestLog terakhir (kalau auto_load_last_testlog aktif & file valid)
        if auto_tl:
            last_testlog = get_last_testlog_file()
            if last_testlog:
                self.event_log.emit('info', '📋',
                    "Restore TestLog terakhir: <b>{}</b>".format(
                        Path(last_testlog).name))
                self._load_testlog_file(Path(last_testlog))

    # ================================================================
    # SIDEBAR
    # ================================================================

    def _build_sidebar(self):
        sidebar = QFrame()
        sidebar.setFixedWidth(280)
        sidebar.setStyleSheet("""
            QFrame {
                background: #161a22;
                border-right: 1px solid #2a3140;
            }
        """)

        layout = QVBoxLayout(sidebar)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(16)

        # ---------------- Aircraft ----------------
        layout.addWidget(self._make_section_title("AIRCRAFT"))

        self.aircraft_combo = QComboBox()
        # Populate dari state (baca settings.json via AppState)
        ac_list = self.state.get_aircraft_list()
        if ac_list:
            self.aircraft_combo.addItems(ac_list)
        self.aircraft_combo.setCurrentText(self.state.aircraft)
        self.aircraft_combo.currentTextChanged.connect(self._on_aircraft_ui_change)
        layout.addWidget(self.aircraft_combo)

        self.aircraft_hint = QLabel("DB aktif: Parameter1.art")
        self.aircraft_hint.setStyleSheet(
            "color: #5a6378; font-size: 10px; padding-left: 2px;"
        )
        layout.addWidget(self.aircraft_hint)

        # ---------------- Database ----------------
        layout.addWidget(self._make_section_title("DATABASE"))

        self.db_combo = QComboBox()
        self.db_combo.addItems([
            "Default (system)",
            "Load external...",
        ])
        self.db_combo.currentIndexChanged.connect(self._on_db_combo_changed)
        layout.addWidget(self.db_combo)

        self.db_info = QLabel("📄 Parameter1.art · dari sistem")
        self.db_info.setStyleSheet(
            "color: #5a6378; font-size: 10px; padding-left: 2px;"
        )
        self.db_info.setWordWrap(True)
        layout.addWidget(self.db_info)

        # ---------------- TestLog ----------------
        layout.addWidget(self._make_section_title("TESTLOG"))

        self.import_tl_btn = QPushButton("📥 Import CSV")
        self.import_tl_btn.setProperty('btnSmall', True)
        self.import_tl_btn.setCursor(Qt.PointingHandCursor)
        self.import_tl_btn.clicked.connect(self._on_import_testlog)
        layout.addWidget(self.import_tl_btn)

        self.testlog_info = QLabel("Belum ada TestLog")
        self.testlog_info.setStyleSheet(
            "color: #5a6378; font-size: 10px; padding-left: 2px;"
        )
        layout.addWidget(self.testlog_info)

        # ---------------- File Browser ----------------
        layout.addWidget(self._make_section_title("FILE BROWSER"))

        self.file_tree = FileTree()
        self.file_tree.file_selected.connect(self._on_file_selected)
        self.file_tree.operation_selected.connect(self._on_operation_selected)
        self.file_tree.status_message.connect(self._on_tree_status)
        layout.addWidget(self.file_tree, 1)

        return sidebar

    def _make_section_title(self, text):
        lbl = QLabel(text)
        lbl.setProperty('subtitle', True)
        return lbl

    # ================================================================
    # WORKSPACE
    # ================================================================

    def _build_workspace(self):
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        scroll.setVerticalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        scroll.setStyleSheet("""
            QScrollArea { background: #0f1218; border: none; }
            QScrollArea > QWidget > QWidget { background: #0f1218; }
        """)

        container = QWidget()
        container.setMinimumWidth(600)
        layout = QVBoxLayout(container)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(16)

        # 1. File Info
        self.file_info_panel = FileInfoPanel()
        layout.addWidget(self.file_info_panel)

        # 2. Output Preview
        self.output_preview = OutputPreview()
        layout.addWidget(self.output_preview)

        # 3. Processing Mode
        from ..widgets.mode_selector import ModeSelector
        self.mode_selector = ModeSelector(self.state)
        layout.addWidget(self.mode_selector)

        # 4. Custom Mode
        from ..widgets.custom_mode import CustomMode
        self.custom_mode = CustomMode(self.state)
        layout.addWidget(self.custom_mode)

        # 5a. Slice Config (Manual)
        from ..widgets.slice_config import SliceConfig
        self.slice_config = SliceConfig(self.state)
        self.slice_config.convert_clicked.connect(self._on_convert)
        self.slice_config.exit_clicked.connect(self._on_exit)
        layout.addWidget(self.slice_config)

        # 5b. TestLog Config
        from ..widgets.testlog_config import TestLogConfig
        self.testlog_config = TestLogConfig(self.state)
        self.testlog_config.convert_clicked.connect(self._on_convert)
        self.testlog_config.exit_clicked.connect(self._on_exit)
        self.testlog_config.hide()
        layout.addWidget(self.testlog_config)

        layout.addStretch()

        scroll.setWidget(container)

        # Sync visibility awal
        self.state.mode_changed.connect(self._on_mode_switch)
        self._on_mode_switch(self.state.mode)

        return scroll

    def _on_mode_switch(self, mode):
        """Switch panel bawah antara Manual & TestLog."""
        if not hasattr(self, 'slice_config'):
            return
        if mode == 'manual':
            self.slice_config.show()
            self.testlog_config.hide()
        else:
            self.slice_config.hide()
            self.testlog_config.show()

    # ================================================================
    # HANDLERS — UI EVENTS
    # ================================================================

    def _on_aircraft_ui_change(self, value):
        self.state.set_aircraft(value)

    def _on_db_combo_changed(self, index):
        """Handler untuk Database combo box."""
        if index == 0:
            # Default
            self.state.set_db_mode_default()

        elif index == 1:
            # Load external → buka file dialog
            from ...core.paths import PARAMETERS_DIR, USER_PARAMETERS_DIR

            # Default start folder: config/parameters/ (user), fallback resources/parameters/
            if USER_PARAMETERS_DIR.exists():
                start_dir = str(USER_PARAMETERS_DIR)
            elif PARAMETERS_DIR.exists():
                start_dir = str(PARAMETERS_DIR)
            else:
                start_dir = str(Path.home())

            filename, _ = QFileDialog.getOpenFileName(
                self,
                "Load External Database",
                start_dir,
                "Parameter Files (*.art *.csv);;All Files (*)",
            )

            if filename:
                # Kirim FULL PATH ke state (bukan cuma nama)
                self.state.set_db_file_external(filename)
                self.event_log.emit('info', '📥',
                    "External DB dimuat: <b>{}</b>".format(Path(filename).name))
            else:
                # Cancel → revert ke Default
                self.db_combo.blockSignals(True)
                self.db_combo.setCurrentIndex(0)
                self.db_combo.blockSignals(False)
                self.state.set_db_mode_default()


    def _on_import_testlog(self):
        """Manual import — langsung buka explorer dengan folder terakhir."""
        from pathlib import Path
        from ...utils.config import (
            get_last_testlog_file,
            get_last_import_folder,
        )

        # Priority starting location:
        # 1. Folder dari TestLog terakhir
        # 2. Folder import terakhir
        # 3. Folder source file
        # 4. Home
        last_file = get_last_testlog_file()
        start_dir = None

        if last_file:
            start_dir = str(Path(last_file).parent)
        else:
            start_dir = get_last_import_folder()
            if not start_dir and self.state.source:
                start_dir = str(Path(self.state.source.path).parent)
            if not start_dir:
                start_dir = str(Path.home())

        # Buka file dialog — langsung ke folder terakhir
        filename, _ = QFileDialog.getOpenFileName(
            self,
            "Import TestLog CSV",
            start_dir,
            "CSV Files (*.csv);;All Files (*)",
        )

        if not filename:
            return

        self._load_testlog_file(Path(filename))
    def _load_testlog_file(self, path):
        """Load TestLog dari path — shared helper.

        Dipakai oleh:
        - Manual import (_on_import_testlog)
        - Auto-load saat folder operasi diklik (_on_operation_selected)
        - Restore dari config saat startup

        Args:
            path: Path ke file CSV TestLog
        """
        from pathlib import Path
        from html import escape
        from ...core.testlog_parser import convertible_rows, read_testlog
        from ...utils.config import set_last_testlog_file

        path = Path(path)
        try:
            doc = read_testlog(path)
            rows = convertible_rows(doc)
        except Exception as e:
            self.event_log.emit('error', '❌',
                "Gagal baca TestLog: {}".format(e))
            self.toast.emit('error', "Gagal baca TestLog")
            return False

        # Set state
        self.state.set_testlog(rows, path)

        # PERSIST ke config — konsisten untuk auto & manual
        set_last_testlog_file(str(path))

        # Emit event & toast
        self.event_log.emit('success', '✓',
            "TestLog dimuat: <b>{}</b> · {} sequences".format(
                path.name, len(rows)))
        skipped = doc.unreadable_rows()
        if skipped:
            shown = "; ".join("baris {} ({} → {} {})".format(
                r.line_no, escape(r.start or '—'), escape(r.end or '—'),
                escape(r.description)) for r in skipped[:5])
            if len(skipped) > 5:
                shown += "; dan {} lainnya".format(len(skipped) - 5)
            self.event_log.emit('warning', '⚠',
                "<b>{} baris TestLog dilewati</b>, jamnya tidak terbaca: {}".format(
                    len(skipped), shown))
            self.toast.emit('warning', "TestLog: {} sequences, {} baris dilewati".format(
                len(rows), len(skipped)))
        else:
            self.toast.emit('success',
                "TestLog: {} sequences".format(len(rows)))

        return True

    def _on_testlog_state_changed(self):
        """Update UI info label saat TestLog berubah (via signal).

        Ini bikin auto-update konsisten, tidak peduli siapa yang
        trigger state.testlog.set_testlog().
        """
        if self.state.has_testlog():
            n = len(self.state.testlog_rows)
            path_str = self.state.testlog_path or ''
            fname = Path(path_str).name if path_str else ''

            text = "✓ {} sequences".format(n)
            if fname:
                text += " · {}".format(fname)

            self.testlog_info.setText(text)
            self.testlog_info.setStyleSheet(
                "color: #10b981; font-size: 10px; padding-left: 2px;"
            )
            self.testlog_info.setToolTip(path_str)
        else:
            self.testlog_info.setText("Belum ada TestLog")
            self.testlog_info.setStyleSheet(
                "color: #5a6378; font-size: 10px; padding-left: 2px;"
            )
            self.testlog_info.setToolTip("")

        # TestLogConfig menyetel ulang tombolnya; saat converting harus tetap Cancel
        if self._is_converting:
            self.testlog_config.convert_btn.setEnabled(True)
            self.testlog_config.convert_btn.setText("✘  Cancel")

    def _on_file_selected(self, magali_file):
        path = magali_file.path

        # Validasi nama file dulu sebelum mulai background scan
        try:
            parse_magali_filename(path.name)
        except Exception as e:
            self.event_log.emit('error', '❌',
                "Nama file tidak valid: {}".format(e))
            self.toast.emit('error', "Nama file tidak valid")
            self.file_info_panel.clear()
            return

        # Batalkan analisa sebelumnya jika masih berjalan
        if self._analyze_worker and self._analyze_worker.isRunning():
            self._analyze_worker.cancel()

        self._analyze_req_id += 1
        req_id = self._analyze_req_id

        self.file_info_panel.set_loading(path.name)
        self.event_log.emit('info', '⏳',
            "Membaca file: <b>{}</b>".format(path.name))

        worker = AnalyzeWorker(req_id, magali_file, parent=self)
        worker.finished_ok.connect(self._on_file_analyzed)
        worker.failed.connect(self._on_file_analyze_failed)
        self._analyze_worker = worker
        worker.start()

    def _on_file_analyzed(self, req_id: int, magali_file, meta: dict):
        # Abaikan hasil lama jika user sudah klik file lain
        if req_id != self._analyze_req_id:
            return

        path = magali_file.path
        try:
            info = parse_magali_filename(path.name)
        except Exception as e:
            self.event_log.emit('error', '❌',
                "Nama file tidak valid: {}".format(e))
            self.toast.emit('error', "Nama file tidak valid")
            self.file_info_panel.clear()
            return

        from ...state import SourceFile
        source = SourceFile(
            path=str(path),
            name=path.name,
            rate=info.data_rate,
            date=info.date_of_operation,
            data_count=meta['data_count'],
            param_count=meta['param_count'],
            ops=info.ops,
            fn=info.fn,
            additional=info.additional,
            first_time=meta.get('first_time', ''),
            last_time=meta.get('last_time', ''),
            crosses_midnight=meta.get('crosses_midnight', False),
        )

        self.state.set_source(source)

        # ---- AUTO-SET START/END dari first/last time ----
        # Jika Full Time sedang aktif di mode Manual, tampilkan rentang penuh file
        # dan simpan (+1s / -1s) sebagai fallback saat Full Time dimatikan.
        first_t = meta.get('first_time', '')
        last_t = meta.get('last_time', '')
        default_start = adjust_time(first_t, +1) if first_t else ''
        default_end = adjust_time(last_t, -1) if last_t else ''

        if self.state.options.full_time and self.state.mode == 'manual':
            if first_t:
                self.state.set_manual_start(first_t.split('.')[0])
                self.state._saved_manual_start = default_start
            if last_t:
                self.state.set_manual_end(last_t.split('.')[0])
                self.state._saved_manual_end = default_end
        else:
            if default_start:
                self.state.set_manual_start(default_start)
            if default_end:
                self.state.set_manual_end(default_end)

        self.event_log.emit('success', '✓',
            "File dimuat: <b>{}</b> · {} Hz · {} baris".format(
                path.name, source.rate, meta['data_count']))
        self.toast.emit('success',
            "{} ({} Hz)".format(path.name, source.rate))

        self.source_loaded.emit(source)

    def _on_file_analyze_failed(self, req_id: int, magali_file, error: str):
        if req_id != self._analyze_req_id:
            return
        self.event_log.emit('error', '❌',
            "Gagal baca file: {}".format(error))
        self.toast.emit('error', "Gagal baca file: {}".format(error))
        self.file_info_panel.clear()

    def _on_tree_status(self, status_type, message):
        self.toast.emit(status_type, message)
        if status_type == 'success':
            self.event_log.emit('success', '✓', message)
        elif status_type == 'error':
            self.event_log.emit('error', '❌', message)


    def _on_operation_selected(self, op):
        """Auto-load TestLog saat folder operasi diklik."""
        from ...core.testlog_finder import find_testlog_csvs

        csv_files = find_testlog_csvs(op.path)

        if not csv_files:
            self.testlog_info.setText("Tidak ada TestLog di folder")
            self.testlog_info.setStyleSheet(
                "color: #5a6378; font-size: 10px; padding-left: 2px;"
            )
            self.state.clear_testlog()
            return

        # Ambil file pertama (alfabetis) — deterministic
        target = csv_files[0]

        # Kalau >1 file, log info bahwa ada yang lain
        if len(csv_files) > 1:
            self.event_log.emit('info', '📋',
                "Ditemukan {} TestLog di folder, load <b>{}</b>".format(
                    len(csv_files), target.name))
        else:
            self.event_log.emit('info', '📋',
                "Auto-load TestLog dari folder operasi")

        # Load via shared helper — konsisten dengan manual import
        self._load_testlog_file(target.path)

        # Update tooltip dengan info file lain
        if len(csv_files) > 1:
            others = ", ".join(f.name for f in csv_files[1:4])
            if len(csv_files) > 4:
                others += "..."
            self.testlog_info.setToolTip(
                "File: {}\n\nFile lain di folder:\n{}".format(
                    target.name, others)
            )
    
    # ================================================================
    # HANDLERS — STATE SIGNALS
    # ================================================================

    def _on_aircraft_changed(self, aircraft):
        if self.aircraft_combo.currentText() != aircraft:
            self.aircraft_combo.blockSignals(True)
            self.aircraft_combo.setCurrentText(aircraft)
            self.aircraft_combo.blockSignals(False)

        # Update hint DB
        db_file = self.state.get_db_file_for(aircraft)
        self.aircraft_hint.setText("DB aktif: {}".format(db_file))

        # Refresh output preview (aircraft prefix berubah)
        self._refresh_output_preview()

    def _on_aircraft_list_changed(self, ac_list, db_map):
        """Rebuild aircraft dropdown saat list berubah (dari settings)."""
        current = self.state.aircraft

        self.aircraft_combo.blockSignals(True)
        self.aircraft_combo.clear()
        if ac_list:
            self.aircraft_combo.addItems(ac_list)
            if current in ac_list:
                self.aircraft_combo.setCurrentText(current)
            else:
                self.aircraft_combo.setCurrentText(ac_list[0])
        self.aircraft_combo.blockSignals(False)

        # Update hint
        db_file = db_map.get(self.state.aircraft, 'Parameter1.art')
        self.aircraft_hint.setText("DB aktif: {}".format(db_file))

        # Refresh output preview
        self._refresh_output_preview()


        # Status hint akan di-update oleh _on_db_status_changed

    def _on_db_status_changed(self):
        """Update hint saat status parameter DB berubah."""
        status = self.state.parameter_db_status

        if status['ok']:
            text = "DB aktif: {} · {} entri".format(
                self.state.db_file, status['count'])
            color = '#5a6378'   # muted normal
            tooltip = "Path: {}\n{} entries loaded".format(
                status['file'], status['count'])
        else:
            text = "⚠ {}".format(status['error'])
            color = '#ef4444'   # red
            tooltip = "File: {}\nError: {}".format(
                status['file'], status['error'])

        self.aircraft_hint.setText(text)
        self.aircraft_hint.setStyleSheet(
            "color: {}; font-size: 10px; padding-left: 2px;".format(color))
        self.aircraft_hint.setToolTip(tooltip)

        # Log event saat status berubah (bukan startup pertama)
        # (opsional — bisa diaktifkan kalau mau)

    def _on_db_changed(self, mode, db_file):
        """Sync combo box — TIDAK update hint (dilakukan oleh db_status_changed)."""
        self.db_combo.blockSignals(True)
        if mode == 'default':
            self.db_combo.setCurrentIndex(0)
            self.db_info.setText("📄 {} · dari sistem".format(db_file))
        else:
            self.db_combo.setCurrentIndex(1)
            self.db_info.setText("📄 {} · eksternal".format(db_file))
        self.db_combo.blockSignals(False)

    def _on_source_changed(self):
        source = self.state.source
        self.file_info_panel.update_from_source(source)
        self._refresh_output_preview()

    def _on_description_changed(self, value):
        self._refresh_output_preview()

    def _on_options_changed(self):
        self._refresh_output_preview()

    def _refresh_output_preview(self):
        result = self.state.build_output_name()
        self.output_preview.update_preview(result, self.state.options)

    def _on_convert(self):
        """Handle Convert / Cancel button click — validasi nama file, time range, dan overwrite."""
        if self._is_converting:
            self._on_cancel_convert()
            return

        # ---- Validasi dasar ----
        if self.state.source is None:
            self.toast.emit('error', 'Pilih file sumber terlebih dahulu')
            return

        status = self.state.parameter_db_status
        if not status['ok']:
            self.toast.emit('error',
                'Parameter DB tidak valid: {}'.format(status['error']))
            return

        mgr = SettingsManager.instance()
        do_validate = bool(mgr.get('behavior.validate_before_convert', True))

        # ---- Dispatch by mode ----
        if self.state.mode == 'manual':
            # Validasi nama file output (karakter ilegal Windows)
            out_preview = self.state.build_output_name()
            if not out_preview.get('valid'):
                msg = "Nama file output tidak valid: {}".format(
                    out_preview.get('error', ''))
                self.toast.emit('error', msg)
                self.event_log.emit('error', '❌', msg)
                return

            # Validasi time range manual (tidak perlu cek start<end jika Full Time)
            if do_validate and not self.state.options.full_time:
                ok, err = self._validate_time(
                    self.state.manual_start, self.state.manual_end)
                if not ok:
                    msg = "Time range invalid: {}".format(err)
                    self.toast.emit('error', msg)
                    self.event_log.emit('error', '❌', msg)
                    return

            self._start_single_convert()

        elif self.state.mode == 'testlog':
            rows = self.testlog_config.get_selected_rows()
            if not rows:
                self.toast.emit('error', 'Pilih minimal 1 sequence')
                return

            if len(rows) == 1:
                if do_validate:
                    ok, err = self._validate_time(rows[0].start, rows[0].end)
                    if not ok:
                        msg = 'Row "{}" invalid: {}'.format(
                            (rows[0].description or '')[:40], err)
                        self.toast.emit('error', msg)
                        self.event_log.emit('error', '❌', msg)
                        return
                self._start_testlog_single_convert()
            else:
                self._start_batch_convert_with_validation(rows)

    def _validate_time(self, start: str, end: str):
        """Validasi time range (00:00:00-23:59:59 dan start < end pada garis waktu file)."""
        if not start or not end:
            return False, "Start atau End kosong"

        if not validate_time_format(start) or not validate_time_format(end):
            return False, "Format harus HH:MM:SS (00:00:00–23:59:59)"

        src = self.state.source
        if src is None:
            return check_time_range(start, end)
        return check_time_range(
            start, end, src.first_time, src.last_time, src.crosses_midnight)

    def _resolve_output_dir(self, magali_path: Path) -> Path:
        """Tentukan folder output sesuai Settings (source vs custom)."""
        mgr = SettingsManager.instance()
        mode = mgr.get('folders.default_output_mode', 'source')
        if mode == 'custom':
            custom_dir = (mgr.get('folders.default_output_folder', '') or '').strip()
            if custom_dir:
                return Path(custom_dir)
        return magali_path.parent

    def _confirm_overwrite_jobs(self, jobs: List[ConvertJob]) -> bool:
        """Cek apakah file output sudah ada jika setting confirm_overwrite aktif."""
        mgr = SettingsManager.instance()
        if not mgr.get('behavior.confirm_overwrite', True):
            return True

        existing = []
        for job in jobs:
            try:
                out_path = compute_job_output_path(job)
                if out_path.exists():
                    existing.append(out_path.name)
            except Exception:
                continue

        if not existing:
            return True

        if len(existing) == 1:
            text = "File output sudah ada:\n\n{}\n\nTimpa file tersebut?".format(
                existing[0]
            )
        else:
            lines = ["Ditemukan {} file output yang sudah ada:".format(len(existing)), ""]
            for name in existing[:8]:
                lines.append("  • {}".format(name))
            if len(existing) > 8:
                lines.append("  ... dan {} file lainnya".format(len(existing) - 8))
            lines.extend(["", "Timpa semua file yang sudah ada?"])
            text = "\n".join(lines)

        reply = QMessageBox.question(
            self,
            "Konfirmasi Overwrite",
            text,
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No,
        )
        return reply == QMessageBox.Yes

    def _validate_jobs_filenames(self, jobs: List[ConvertJob], rows=None) -> bool:
        """Validasi nama file output semua job agar tidak gagal karena karakter ilegal.

        rows: TestLogRow asal tiap job (jika ada), untuk disebut di pesan error.
        """
        errors = []
        for i, job in enumerate(jobs):
            try:
                # Nama utuh, bukan Path.name: '/' di deskripsi akan memotong Path.name
                name = compute_job_output_name(job)
                ok, err = validate_output_filename(name)
            except Exception as e:
                ok, err, name = False, str(e), job.description
            if ok:
                continue
            if rows:
                errors.append('TestLog baris #{} "{}": {}'.format(
                    rows[i].index + 1, rows[i].description, err))
            else:
                errors.append('Nama output invalid "{}": {}'.format(name, err))

        for msg in errors:
            self.event_log.emit('error', '❌', msg)
        if errors:
            more = " (+{} baris lain)".format(len(errors) - 1) if len(errors) > 1 else ""
            self.toast.emit('error', errors[0] + more)
        return not errors

    def _make_base_job(self) -> ConvertJob:
        """Buat ConvertJob dasar dari state + settings."""
        magali_path = Path(self.state.source.path)
        is_full_time = bool(
            self.state.options.full_time and self.state.mode == 'manual'
        )
        return ConvertJob(
            magali_path=magali_path,
            output_dir=self._resolve_output_dir(magali_path),
            parameter_db=self.state.parameter_db,
            aircraft=self.state.aircraft,
            start_time=self.state.manual_start,
            end_time=self.state.manual_end,
            description=self.state.description,
            limitter=self.state.options.limitter,
            use_original=self.state.options.original,
            flutter_format=self.state.options.flutter,
            full_time=is_full_time,
        )

    def _start_single_convert(self):
        """Single convert — Manual mode."""
        job = self._make_base_job()
        if not self._validate_jobs_filenames([job]):
            return
        if not self._confirm_overwrite_jobs([job]):
            return
        self._run_worker_single(job)

    def _start_testlog_single_convert(self):
        """Single convert — TestLog mode, 1 row selected."""
        job = self._make_base_job()
        job.full_time = False
        rows = self.testlog_config.get_selected_rows()
        if rows:
            row = rows[0]
            job.start_time = row.start
            job.end_time = row.end
            job.description = row.description
        if not self._validate_jobs_filenames([job], rows[:1]):
            return
        if not self._confirm_overwrite_jobs([job]):
            return
        self._run_worker_single(job)

    def _start_batch_convert_with_validation(self, rows):
        """Batch convert — pre-validate semua row sesuai behavior settings."""
        from ...workers.batch_worker import BatchWorker

        mgr = SettingsManager.instance()
        do_validate = bool(mgr.get('behavior.validate_before_convert', True))
        skip_invalid = bool(mgr.get('behavior.batch_skip_invalid', True))

        # Kategorikan
        valid_rows = []
        invalid_rows = []
        for row in rows:
            if do_validate:
                ok, err = self._validate_time(row.start, row.end)
            else:
                ok, err = True, ''
            if ok:
                valid_rows.append(row)
            else:
                invalid_rows.append((row, err))

        # Handle row invalid sesuai setting batch_skip_invalid
        if invalid_rows:
            if not skip_invalid:
                msg = "Batch dibatalkan: ditemukan {} row invalid (batch_skip_invalid=False)".format(
                    len(invalid_rows)
                )
                self.toast.emit('error', msg)
                self.event_log.emit('error', '❌', msg)
                return

            msg_lines = [
                "Ditemukan {} row invalid:".format(len(invalid_rows)),
                "",
            ]
            for r, err in invalid_rows[:8]:
                desc = (r.description or '')[:35]
                msg_lines.append("  • {} → {} : {}".format(r.start, r.end, desc))
            if len(invalid_rows) > 8:
                msg_lines.append("  ... dan {} row lainnya".format(
                    len(invalid_rows) - 8))
            msg_lines.append("")
            msg_lines.append(
                "Lanjut proses {} row yang valid saja?".format(len(valid_rows)))
            msg_lines.append("(row invalid akan di-skip)")

            reply = QMessageBox.question(
                self,
                "Row Invalid Terdeteksi",
                "\n".join(msg_lines),
                QMessageBox.Yes | QMessageBox.No,
                QMessageBox.No,
            )
            if reply != QMessageBox.Yes:
                return

        if not valid_rows:
            self.toast.emit('error', 'Tidak ada row valid untuk diproses')
            self.event_log.emit('error', '❌', 'Semua row invalid, batch dibatalkan')
            return

        # Build jobs
        base = self._make_base_job()
        jobs = []
        for row in valid_rows:
            job = ConvertJob(
                magali_path=base.magali_path,
                output_dir=base.output_dir,
                parameter_db=base.parameter_db,
                aircraft=base.aircraft,
                start_time=row.start,
                end_time=row.end,
                description=row.description,
                limitter=base.limitter,
                use_original=base.use_original,
                flutter_format=base.flutter_format,
                full_time=False,
            )
            jobs.append(job)

        if not self._validate_jobs_filenames(jobs, valid_rows):
            return
        n_renamed = assign_unique_output_names(jobs)
        if not self._confirm_overwrite_jobs(jobs):
            return

        if n_renamed:
            self.event_log.emit('info', '·',
                "{} nama output kembar diberi akhiran _2, _3, dst.".format(n_renamed))

        # Log info invalid rows di event stream
        for r, err in invalid_rows:
            self.event_log.emit('warning', '⚠',
                "Skip row <b>{}</b>: {}".format(
                    (r.description or '')[:40], err))

        self._worker = BatchWorker(jobs)
        self._worker.status.connect(self._on_worker_status)
        self._worker.progress.connect(self._on_worker_progress)
        self._worker.job_finished.connect(self._on_batch_job_finished)
        self._worker.job_failed.connect(self._on_batch_job_failed)
        self._worker.all_finished.connect(self._on_batch_finished)
        self._worker.cancelled.connect(self._on_convert_cancelled)
        self._worker.start()

        self.event_log.emit('info', '📦',
            "<b>Batch convert</b> dimulai · {} jobs".format(len(jobs)))
        self._set_convert_running(True)

    def _run_worker_single(self, job):
        """Jalankan single convert worker."""
        from ...workers.convert_worker import ConvertWorker

        self._last_job = job                # ← simpan untuk TIMELOG
        self._worker = ConvertWorker(job)
        self._worker.status.connect(self._on_worker_status)
        self._worker.progress.connect(self._on_worker_progress)
        self._worker.finished_ok.connect(self._on_convert_finished)
        self._worker.failed.connect(self._on_convert_failed)
        self._worker.cancelled.connect(self._on_convert_cancelled)
        self._worker.start()

        self.event_log.emit('info', '⏳',
            "Convert dimulai · <b>{}</b>".format(job.magali_path.name))
        self._set_convert_running(True)

    @staticmethod
    def _style_action_btn(btn: QPushButton, is_cancel: bool):
        btn.setProperty('btnDanger', is_cancel)
        btn.setProperty('btnSuccess', not is_cancel)
        btn.setStyleSheet("")
        btn.style().unpolish(btn)
        btn.style().polish(btn)

    def _set_convert_running(self, running: bool):
        """Ubah tombol Convert (Manual & TestLog) menjadi Cancel saat running."""
        if running:
            self._timelog_warned = False
        self._is_converting = running

        # Lock mode selector & table selection saat konversi berjalan
        self.mode_selector.setEnabled(not running)
        self.testlog_config.table.setEnabled(not running)
        self.testlog_config.select_all_btn.setEnabled(not running)
        self.testlog_config.clear_btn.setEnabled(not running)

        for btn in (self.slice_config.convert_btn, self.testlog_config.convert_btn):
            if running:
                btn.setEnabled(True)
                btn.setText("✘  Cancel")
                self._style_action_btn(btn, is_cancel=True)
            else:
                self._style_action_btn(btn, is_cancel=False)

        if not running:
            self.slice_config.convert_btn.setText("✔  Convert")
            self.testlog_config._update_counter()

        # Window progress
        win = self.window()
        if hasattr(win, 'set_progress'):
            if running:
                win.set_progress(0, "Starting...")
            else:
                win.set_progress(0, "Idle")

    def is_converting(self) -> bool:
        """Return True jika worker convert sedang berjalan."""
        return bool(self._worker and self._worker.isRunning())

    def stop_workers(self):
        """Batalkan dan tunggu semua background worker berhenti dengan aman."""
        if self._worker and self._worker.isRunning():
            self._worker.cancel()
            self._worker.wait(5000)
        if self._analyze_worker and self._analyze_worker.isRunning():
            self._analyze_worker.cancel()
            self._analyze_worker.wait(3000)

    def _on_cancel_convert(self):
        """Batalkan convert yang sedang berjalan."""
        if hasattr(self, '_worker') and self._worker and self._worker.isRunning():
            self._worker.cancel()
            self.event_log.emit('warning', '⚠', 'Membatalkan convert...')

    # ============================================================
    # Worker event handlers
    # ============================================================

    def _on_worker_progress(self, pct):
        win = self.window()
        if hasattr(win, 'set_progress'):
            win.set_progress(pct)

    def _on_worker_status(self, text):
        win = self.window()
        if hasattr(win, 'set_progress'):
            win.set_progress(
                win.progress_bar.value(), text)

    _EMPTY_STATUS = 'WARNING: 0 baris, file tidak dibuat'

    @staticmethod
    def _empty_message(job) -> str:
        rng = " di {} → {}".format(job.start_time, job.end_time) if job else ""
        return ("<b>0 baris data</b>{} · file tidak dibuat, "
                "file lama (jika ada) tidak diubah".format(rng))

    @staticmethod
    def _timelog_status(result) -> str:
        problems = []
        if result.mismatched_rows:
            problems.append('{} baris beda jumlah kolom (mulai baris {})'.format(
                result.mismatched_rows, result.first_mismatch_line))
        if result.broken_rows:
            problems.append('{} baris terpotong dilewati (mulai baris {})'.format(
                result.broken_rows, result.first_broken_line))
        return 'WARNING: ' + '; '.join(problems) if problems else 'OK'

    @staticmethod
    def _data_warnings(result) -> list:
        """Peringatan mutu data untuk event log; kosong jika tidak ada masalah."""
        messages = []
        if result.mismatched_rows:
            messages.append(
                "<b>{} baris</b> jumlah kolomnya beda dari header, mulai baris ke-{} "
                "file sumber · nilainya bisa masuk ke parameter yang salah".format(
                    result.mismatched_rows, result.first_mismatch_line))
        if result.broken_rows:
            messages.append(
                "<b>{} baris</b> terpotong dan tidak ikut dikonversi, mulai baris ke-{} "
                "file sumber".format(result.broken_rows, result.first_broken_line))
        return messages

    def _on_convert_finished(self, result):
        """Single convert selesai."""
        self._set_convert_running(False)

        job = getattr(self, '_last_job', None)

        if result.selected_rows == 0:
            if job is not None:
                self._append_timelog(job, result, self._EMPTY_STATUS)
            self.event_log.emit('warning', '⚠', self._empty_message(job))
            self.toast.emit('warning', "0 baris data — file tidak dibuat")
            win = self.window()
            if hasattr(win, 'set_progress'):
                win.set_progress(0, "No data")
            return

        if job is not None:
            self._ensure_parlist_backup(result.output_path.parent)
            self._append_timelog(job, result, self._timelog_status(result))

        # SIMPAN KE CACHE PREVIEW
        from ...core.file_cache import FileCache
        FileCache.instance().add(result.output_path)

        # Event log dengan timing
        self.event_log.emit('success', '✓',
            "<b>Convert sukses</b> → {} · {} baris · {:.2f}s".format(
                result.output_path.name,
                result.selected_rows,
                result.elapsed_sec))

        # Toast dengan durasi
        warnings = self._data_warnings(result)
        for message in warnings:
            self.event_log.emit('warning', '⚠', message)
        if result.mismatched_rows:
            self.toast.emit('warning',
                "{} baris beda jumlah kolom — cek hasil".format(result.mismatched_rows))
        elif warnings:
            self.toast.emit('warning',
                "{} baris terpotong dilewati — cek hasil".format(result.broken_rows))
        else:
            toast_msg = "Sukses 1 job → {:.2f}s".format(result.elapsed_sec)
            self.toast.emit('success', toast_msg)

        win = self.window()
        if hasattr(win, 'set_progress'):
            win.set_progress(100, "Done")
            QTimer.singleShot(2000,
                lambda: win.set_progress(0, "Idle"))

    def _on_convert_failed(self, error):
        """Single convert gagal."""
        self._set_convert_running(False)
        self.event_log.emit('error', '❌',
            "Convert gagal: {}".format(error))
        self.toast.emit('error', "Convert gagal: {}".format(error))
        win = self.window()
        if hasattr(win, 'set_progress'):
            win.set_progress(0, "Failed")

    def _on_convert_cancelled(self):
        """Convert dibatalkan user."""
        self._set_convert_running(False)
        self.event_log.emit('warning', '⚠', 'Convert dibatalkan')
        self.toast.emit('warning', 'Convert dibatalkan')
        win = self.window()
        if hasattr(win, 'set_progress'):
            win.set_progress(0, "Cancelled")

    # ============================================================
    # Batch handlers
    # ============================================================

    def _on_batch_job_finished(self, idx, total, job, result):
        """Satu job batch selesai."""
        if result.selected_rows == 0:
            self._append_timelog(job, result, self._EMPTY_STATUS)
            self.event_log.emit('warning', '⚠',
                "[{}/{}] <b>{}</b>: {}".format(
                    idx + 1, total, job.description or job.start_time,
                    self._empty_message(job)))
            return

        self._ensure_parlist_backup(result.output_path.parent)
        self._append_timelog(job, result, self._timelog_status(result))

        # SIMPAN KE CACHE PREVIEW
        from ...core.file_cache import FileCache
        FileCache.instance().add(result.output_path)

        # Format log dibuat persis sama dengan single convert
        self.event_log.emit('success', '✓',
            "[{}/{}] <b>Convert sukses</b> → {} <span style=\"color:#8b95a8;\">({:.2f}s · {} baris)</span>".format(
                idx + 1, total,
                result.output_path.name,
                result.elapsed_sec,
                result.selected_rows))
        for message in self._data_warnings(result):
            self.event_log.emit('warning', '⚠', "[{}/{}] {}".format(
                idx + 1, total, message))

    def _on_batch_job_failed(self, idx, total, job, error):
        """Satu job batch gagal."""
        desc = job.description or job.start_time
        self.event_log.emit('error', '❌',
            "[{}/{}] Gagal <b>{}</b>: {}".format(
                idx + 1, total, desc, error))

        # Tulis ke TIMELOG dengan status FAILED jika auto_save_timelog aktif
        mgr = SettingsManager.instance()
        if not mgr.get('convert.auto_save_timelog', True):
            return
        try:
            from ...core.timelog_writer import append_timelog_entry
            self._report_timelog(append_timelog_entry(
                output_dir=Path(job.output_dir),
                start_time=job.start_time,
                end_time=job.end_time,
                description=job.description,
                output_file='—',
                rate=0,
                aircraft=job.aircraft,
                duration_sec=0.0,
                status='FAILED: {}'.format(error[:80]),
                timelog_format=mgr.get('convert.timelog_format', 'csv'),
            ))
        except Exception:
            pass

    def _on_batch_finished(self, successes, failures, total_elapsed):
        """Semua batch job selesai — dengan summary timing."""
        self._set_convert_running(False)
        n_empty = sum(1 for _, _, r in successes if r.selected_rows == 0)
        n_check = sum(1 for _, _, r in successes if self._data_warnings(r))
        n_ok = len(successes) - n_empty - n_check
        n_fail = len(failures)
        n_total = len(successes) + n_fail

        # Hitung statistik waktu
        if successes:
            per_job = [r.elapsed_sec for _, _, r in successes]
            avg_sec = sum(per_job) / len(per_job)
            min_sec = min(per_job)
            max_sec = max(per_job)
        else:
            avg_sec = min_sec = max_sec = 0.0

        # Format total time
        if total_elapsed < 60:
            total_str = "{:.2f}s".format(total_elapsed)
        else:
            m = int(total_elapsed // 60)
            s = total_elapsed - m * 60
            total_str = "{}m {:.2f}s".format(m, s)

        # Summary di event log
        summary = (
            "<b>Batch selesai</b> · {} jobs · "
            "{:.2f}s total".format(n_total, total_elapsed)
        )
        if n_fail or n_empty or n_check:
            self.event_log.emit('warning', '⚠', summary)
        else:
            self.event_log.emit('success', '✓', summary)

        detail = (
            "Sukses: <b>{}</b> · Perlu dicek: <b>{}</b> · Kosong: <b>{}</b> · Gagal: <b>{}</b> · "
            "Avg: <b>{:.2f}s</b> · Min: {:.2f}s · Max: {:.2f}s".format(
                n_ok, n_check, n_empty, n_fail, avg_sec, min_sec, max_sec)
        )
        self.event_log.emit('info', '·', detail)

        # Toast dengan info lengkap
        if n_fail == 0 and n_empty == 0 and n_check == 0:
            toast_msg = "Success {} Job(s) → {}".format(n_ok, total_str)
            toast_type = 'success'
        else:
            parts = ["{} sukses".format(n_ok)]
            if n_check:
                parts.append("{} perlu dicek".format(n_check))
            if n_empty:
                parts.append("{} kosong".format(n_empty))
            if n_fail:
                parts.append("{} gagal".format(n_fail))
            toast_msg = "Selesai: {} → {}".format(", ".join(parts), total_str)
            toast_type = 'warning'

        # print("[TOAST-DEBUG] Batch toast:", toast_msg)   # ← debug
        self.toast.emit(toast_type, toast_msg)

        # Reset progress
        win = self.window()
        if hasattr(win, 'set_progress'):
            win.set_progress(100, "Batch done")
            from PyQt5.QtCore import QTimer
            QTimer.singleShot(2500,
                lambda: win.set_progress(0, "Idle"))

    # ============================================================
    # Helper — backup & timelog
    # ============================================================

    def _ensure_parlist_backup(self, output_dir):
        """Backup parlist sesuai setting auto_backup_parlist dan backup_mode."""
        mgr = SettingsManager.instance()
        if not mgr.get('convert.auto_backup_parlist', True):
            return

        mode = mgr.get('convert.backup_mode', 'per_session')
        if mode == 'never':
            return

        param_path = getattr(self.state, 'parameter_db_path', None)
        if not param_path:
            return

        pair = (str(Path(output_dir).resolve()), str(Path(param_path).resolve()))
        if mode == 'per_session' and pair in self._backed_up_pairs:
            return

        from ...core.parlist_backup import backup_parlist
        res = backup_parlist(param_path, output_dir, mode=mode)
        if res and mode == 'per_session':
            self._backed_up_pairs.add(pair)

    def _append_timelog(self, job, result, status='OK'):
        """Append TIMELOG entry sesuai setting auto_save_timelog & timelog_format."""
        mgr = SettingsManager.instance()
        if not mgr.get('convert.auto_save_timelog', True):
            return

        from ...core.timelog_writer import append_timelog_entry
        self._report_timelog(append_timelog_entry(
            output_dir=result.output_path.parent,
            start_time=job.start_time,
            end_time=job.end_time,
            description=job.description,
            output_file=result.output_path.name if result.selected_rows else '—',
            rate=result.data_rate,
            aircraft=job.aircraft,
            duration_sec=result.elapsed_sec,
            status=status,
            timelog_format=mgr.get('convert.timelog_format', 'csv'),
        ))

    def _report_timelog(self, path):
        """Beri tahu jika riwayat tidak masuk ke TIMELOG utama (sekali per konversi)."""
        if self._timelog_warned or (path is not None and path.stem == 'TIMELOG'):
            return
        self._timelog_warned = True
        if path is None:
            message = "Riwayat konversi tidak tercatat: TIMELOG tidak bisa ditulis"
        else:
            message = "TIMELOG sedang dibuka program lain, riwayat dicatat di {}".format(path.name)
        self.event_log.emit('warning', '⚠', message)
        self.toast.emit('warning', message)

    def _on_exit(self):
        """Delegasikan penutupan ke MainWindow.closeEvent (satu pintu untuk konfirmasi & cleanup)."""
        self.window().close()