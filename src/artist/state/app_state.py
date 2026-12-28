"""Application state — single source of truth dengan signals."""
import re
from dataclasses import dataclass
from pathlib import Path
from typing import List, Optional

from PyQt5.QtCore import QObject, pyqtSignal

from ..core.file_header import create_output_filename, validate_output_filename


@dataclass
class SourceFile:
    path: str
    name: str
    rate: int
    date: str
    data_count: int
    param_count: int
    ops: str
    fn: str
    additional: Optional[str] = None
    first_time: str = ''
    last_time: str = ''
    crosses_midnight: bool = False


@dataclass
class Options:
    limitter: str = 'space'
    full_time: bool = False
    flutter: bool = False
    original: bool = False


class AppState(QObject):
    """State global aplikasi dengan signals."""

    aircraft_changed = pyqtSignal(str)
    aircraft_list_changed = pyqtSignal(list, dict)   # (list, db_map)
    db_changed = pyqtSignal(str, str)
    db_status_changed = pyqtSignal()
    source_changed = pyqtSignal()
    description_changed = pyqtSignal(str)
    mode_changed = pyqtSignal(str)
    options_changed = pyqtSignal()
    testlog_changed = pyqtSignal()
    root_folder_changed = pyqtSignal(str)
    # Convert signals
    convert_started = pyqtSignal()
    convert_progress = pyqtSignal(int, str)   # (pct, status)
    convert_finished = pyqtSignal(object)     # ConvertOutputResult
    convert_failed = pyqtSignal(str)
    convert_cancelled = pyqtSignal()
    manual_start_changed = pyqtSignal(str)
    manual_end_changed = pyqtSignal(str)

    AIRCRAFT_DB_MAP = {
        'PD1': 'parameter1.art',
        'PD2': 'parameter2.art',
        'AKS': 'parameterAKS.art',
        'TUDM': 'parameterTUDM.art',
        'MTProp-212': 'parameterMTProp-212.art',
    }

    def __init__(self, parent=None):
        super().__init__(parent)

        # ---- Load aircraft & convert defaults dari settings ----
        from ..core.settings import SettingsManager
        mgr = SettingsManager.instance()

        db_map = mgr.get('aircraft.db_map', None)
        if not db_map or not isinstance(db_map, dict) or len(db_map) == 0:
            db_map = dict(self.AIRCRAFT_DB_MAP)
            mgr.set('aircraft.db_map', db_map)
            mgr.save()

        ac_list = mgr.get('aircraft.list', None)
        if not ac_list or not isinstance(ac_list, list):
            ac_list = list(db_map.keys())
            mgr.set('aircraft.list', ac_list)
            mgr.save()

        # Instance-level config (override class constant)
        self._aircraft_list = list(ac_list)
        self._db_map = dict(db_map)
        self._auto_flutter_128 = bool(mgr.get('convert.default_flutter_128', True))

        # Restore last aircraft
        last_ac = mgr.get('aircraft.last_aircraft', '')
        if last_ac and last_ac in self._aircraft_list:
            self._aircraft = last_ac
        elif self._aircraft_list:
            self._aircraft = self._aircraft_list[0]
        else:
            self._aircraft = 'PD1'

        # DB file untuk aircraft awal
        self._db_mode = 'default'
        self._db_file = self._db_map.get(self._aircraft, 'parameter1.art')
        self._db_full_path: Optional[Path] = None
        self._parameter_db = None
        self._parameter_db_status = {
            'ok': False, 'count': 0, 'file': '', 'error': ''
        }

        self._source: Optional[SourceFile] = None
        default_desc = mgr.get('convert.default_description', '') or ''
        self._description = default_desc
        self._saved_description = default_desc
        self._manual_start = '00:00:00'
        self._manual_end = '00:00:00'
        self._saved_manual_start: Optional[str] = None
        self._saved_manual_end: Optional[str] = None

        default_limitter = mgr.get('convert.default_limitter', 'space')
        if default_limitter not in ('space', 'colon'):
            default_limitter = 'space'
        default_full_time = bool(mgr.get('convert.default_full_time', False))
        default_original = bool(mgr.get('convert.default_original', False))

        self._options = Options(
            limitter=default_limitter,
            full_time=default_full_time,
            flutter=False,
            original=default_original,
        )
        self._mode = 'manual'
        if self._options.full_time:
            self._saved_description = self._description
            self._description = 'Fulltime'

        self._flutter_override: Optional[bool] = None
        self._full_time_before_switch = False

        self._testlog_rows: List = []
        self._testlog_path: Optional[str] = None
        self._root_folder: Optional[str] = None

        self._refresh_db_path()
        self._load_parameter_db()

    # ============================================================
    # PARAMETER DB
    # ============================================================

    @staticmethod
    def _resolve_in_dir(directory: Path, filename: str) -> Optional[Path]:
        """Cari file di directory (mendukung exact match dan case-insensitive)."""
        if not directory or not directory.exists():
            return None
        direct = directory / filename
        if direct.exists():
            return direct
        target_lower = filename.lower()
        try:
            for candidate in directory.iterdir():
                if candidate.is_file() and candidate.name.lower() == target_lower:
                    return candidate
        except OSError:
            pass
        return None

    def _refresh_db_path(self):
        """Resolve path parameter DB di mode default.

        Prioritas:
          1. Jika db_file berupa absolute path (mis. dari Settings Aircraft) → gunakan langsung.
          2. USER_PARAMETERS_DIR (config/parameters/) agar hasil edit di tab Parameters dipakai!
          3. PARAMETERS_DIR (resources/parameters/) sebagai fallback read-only.
        """
        if self._db_mode != 'default':
            return

        from ..core.paths import PARAMETERS_DIR, USER_PARAMETERS_DIR

        db_spec = Path(self._db_file)
        if db_spec.is_absolute():
            self._db_full_path = db_spec
            return

        user_match = self._resolve_in_dir(USER_PARAMETERS_DIR, self._db_file)
        if user_match is not None:
            self._db_full_path = user_match
            return

        bundle_match = self._resolve_in_dir(PARAMETERS_DIR, self._db_file)
        if bundle_match is not None:
            self._db_full_path = bundle_match
            return

        self._db_full_path = USER_PARAMETERS_DIR / self._db_file

    def _load_parameter_db(self):
        from ..core.parameter_db import ParameterDB

        if not self._db_full_path:
            self._parameter_db = None
            self._parameter_db_status = {
                'ok': False, 'count': 0, 'file': '',
                'error': 'Path parameter DB tidak di-set'
            }
            self.db_status_changed.emit()
            return

        path = Path(self._db_full_path)
        try:
            db = ParameterDB.from_file(path)
            self._parameter_db = db
            self._parameter_db_status = {
                'ok': True,
                'count': len(db),
                'file': str(path),
                'error': ''
            }
        except FileNotFoundError:
            self._parameter_db = None
            self._parameter_db_status = {
                'ok': False, 'count': 0, 'file': str(path),
                'error': 'File tidak ditemukan: {}'.format(path.name)
            }
        except Exception as e:
            self._parameter_db = None
            self._parameter_db_status = {
                'ok': False, 'count': 0, 'file': str(path),
                'error': 'Gagal baca: {}'.format(e)
            }

        self.db_status_changed.emit()

    def reload_parameter_db(self, saved_path: Optional[str] = None):
        """Reload parameter DB aktif (mis. setelah file .art disimpan di tab Parameters)."""
        if self._db_mode == 'default':
            self._refresh_db_path()

        if saved_path and self._db_full_path:
            try:
                cur_res = Path(self._db_full_path).resolve()
                sav_res = Path(saved_path).resolve()
                # Reload jika path cocok atau nama filenya cocok (case-insensitive)
                if cur_res != sav_res and cur_res.name.lower() != sav_res.name.lower():
                    return
            except OSError:
                pass

        self._load_parameter_db()

    @property
    def parameter_db(self):
        return self._parameter_db

    @property
    def parameter_db_status(self) -> dict:
        return self._parameter_db_status

    @property
    def parameter_db_path(self):
        """Path lengkap ke parameter DB (untuk backup)."""
        return self._db_full_path

    # ============================================================
    # AIRCRAFT
    # ============================================================

    @property
    def aircraft(self) -> str:
        return self._aircraft

    def set_aircraft(self, value: str):
        if self._aircraft == value:
            return
        self._aircraft = value

        if self._db_mode == 'default':
            db_file = self._db_map.get(value, 'parameter1.art')
            self._db_file = db_file
            self._refresh_db_path()
            self._load_parameter_db()
            self.db_changed.emit(self._db_mode, self._db_file)

        # Save last aircraft ke settings
        try:
            from ..core.settings import SettingsManager
            mgr = SettingsManager.instance()
            mgr.set('aircraft.last_aircraft', value)
            mgr.save()
        except Exception:
            pass

        self.aircraft_changed.emit(value)

    def update_aircraft_config(self, aircraft_list, db_map):
        """Update aircraft list + db_map dari settings."""
        if aircraft_list:
            self._aircraft_list = list(aircraft_list)
        if db_map:
            self._db_map = dict(db_map)

        # Emit signal supaya UI update dropdown
        self.aircraft_list_changed.emit(
            self._aircraft_list, self._db_map)

        # Handle current aircraft
        if self._aircraft not in self._db_map:
            if self._aircraft_list:
                self.set_aircraft(self._aircraft_list[0])
        else:
            if self._db_mode == 'default':
                self._db_file = self._db_map.get(
                    self._aircraft, self._db_file)
                self._refresh_db_path()
                self._load_parameter_db()
                self.db_changed.emit(self._db_mode, self._db_file)

    def get_aircraft_list(self):
        """Return list aircraft aktif."""
        return list(getattr(self, '_aircraft_list',
                            self.AIRCRAFT_DB_MAP.keys()))

    def get_db_file_for(self, aircraft: str):
        """Return DB filename untuk aircraft tertentu."""
        map_ = getattr(self, '_db_map', self.AIRCRAFT_DB_MAP)
        return map_.get(aircraft, 'parameter1.art')

    def apply_convert_defaults(self, data: dict):
        """Apply convert defaults dari settings."""
        if 'convert.default_limitter' in data:
            val = data['convert.default_limitter']
            if val in ('space', 'colon'):
                self._options.limitter = val
        if 'convert.default_flutter_128' in data:
            self._auto_flutter_128 = bool(data['convert.default_flutter_128'])
        if 'convert.default_original' in data:
            self._options.original = bool(data['convert.default_original'])
        if 'convert.default_full_time' in data and self._mode == 'manual':
            desired = bool(data['convert.default_full_time'])
            if desired != self._options.full_time:
                self.set_full_time(desired)
                return

        self.options_changed.emit()

    # ============================================================
    # DATABASE
    # ============================================================

    @property
    def db_mode(self) -> str:
        return self._db_mode

    @property
    def db_file(self) -> str:
        return self._db_file

    def set_db_mode_default(self):
        self._db_mode = 'default'
        self._db_file = self._db_map.get(self._aircraft, 'parameter1.art')
        self._refresh_db_path()
        self._load_parameter_db()
        self.db_changed.emit(self._db_mode, self._db_file)

    def set_db_file_external(self, full_path: str):
        p = Path(full_path)
        self._db_mode = 'load'
        self._db_file = p.name
        self._db_full_path = p
        self._load_parameter_db()
        self.db_changed.emit(self._db_mode, self._db_file)

    # ============================================================
    # SOURCE
    # ============================================================

    @property
    def source(self) -> Optional[SourceFile]:
        return self._source

    def set_source(self, source: Optional[SourceFile]):
        self._source = source

        if source is not None:
            if source.rate == 128:
                if self._auto_flutter_128 and \
                   self._flutter_override is not False and \
                   not self._options.flutter:
                    self._options.flutter = True
                    self._options.limitter = 'colon'
                    self.options_changed.emit()
            else:
                if self._options.flutter:
                    self._options.flutter = False
                    self._options.limitter = 'space'
                    self.options_changed.emit()
                self._flutter_override = None

            # Jika Full Time sedang aktif, tampilkan seluruh rentang waktu file baru
            if self._options.full_time and self._mode == 'manual':
                self._apply_source_full_time_bounds()

        self.source_changed.emit()

    def clear_source(self):
        self._source = None
        self.source_changed.emit()

    def _apply_source_full_time_bounds(self):
        """Set manual_start & manual_end ke first_time & last_time file sumber."""
        if self._source is None:
            return
        if self._source.first_time:
            self.set_manual_start(self._source.first_time.split('.')[0])
        if self._source.last_time:
            self.set_manual_end(self._source.last_time.split('.')[0])

    # ============================================================
    # DESCRIPTION
    # ============================================================

    @property
    def description(self) -> str:
        return self._description

    def set_description(self, value: str):
        if self._description == value:
            return
        self._description = value
        self.description_changed.emit(value)

    # ============================================================
    # MANUAL START/END TIME
    # ============================================================

    @property
    def manual_start(self) -> str:
        return self._manual_start

    @property
    def manual_end(self) -> str:
        return self._manual_end

    def set_manual_start(self, value: str):
        """Set start time dalam format 'HH:MM:SS'."""
        if self._manual_start == value:
            return
        self._manual_start = value
        self.manual_start_changed.emit(value)

    def set_manual_end(self, value: str):
        if self._manual_end == value:
            return
        self._manual_end = value
        self.manual_end_changed.emit(value)

    def set_manual_time_from_parts(self, which: str,
                                    h: str, m: str, s: str):
        """Helper — set dari 3 string HH, MM, SS."""
        try:
            hh = int(h) if h else 0
            mm = int(m) if m else 0
            ss = int(s) if s else 0
        except ValueError:
            return
        value = "{:02d}:{:02d}:{:02d}".format(hh, mm, ss)
        if which == 'start':
            self.set_manual_start(value)
        elif which == 'end':
            self.set_manual_end(value)

    # ============================================================
    # OPTIONS
    # ============================================================

    @property
    def options(self) -> Options:
        return self._options

    @property
    def mode(self) -> str:
        return self._mode

    def set_mode(self, mode: str):
        if mode not in ('manual', 'testlog') or self._mode == mode:
            return

        if self._mode == 'manual' and mode == 'testlog':
            self._full_time_before_switch = self._options.full_time
            if self._options.full_time:
                self._options.full_time = False
                self._description = self._saved_description
                self._restore_saved_manual_times()
                self.description_changed.emit(self._description)
                self.options_changed.emit()

        elif self._mode == 'testlog' and mode == 'manual':
            if self._full_time_before_switch:
                self._options.full_time = True
                self._saved_description = self._description
                self._description = 'Fulltime'
                self._saved_manual_start = self._manual_start
                self._saved_manual_end = self._manual_end
                self._apply_source_full_time_bounds()
                self.description_changed.emit(self._description)
                self.options_changed.emit()
                self._full_time_before_switch = False

        self._mode = mode
        self.mode_changed.emit(mode)

    def _restore_saved_manual_times(self):
        if self._saved_manual_start is not None:
            self.set_manual_start(self._saved_manual_start)
            self._saved_manual_start = None
        if self._saved_manual_end is not None:
            self.set_manual_end(self._saved_manual_end)
            self._saved_manual_end = None

    def set_limitter(self, value: str):
        if value in ('space', 'colon') and self._options.limitter != value:
            self._options.limitter = value
            self.options_changed.emit()

    def set_flutter(self, checked: bool, is_user: bool = True):
        if self._options.flutter == checked:
            return
        self._options.flutter = checked
        self._options.limitter = 'colon' if checked else 'space'
        if is_user:
            self._flutter_override = checked
        self.options_changed.emit()

    def set_full_time(self, checked: bool):
        if self._mode != 'manual' or self._options.full_time == checked:
            return

        self._options.full_time = checked
        if checked:
            self._saved_description = self._description
            self._description = 'Fulltime'
            self._saved_manual_start = self._manual_start
            self._saved_manual_end = self._manual_end
            self._apply_source_full_time_bounds()
        else:
            self._description = self._saved_description or ''
            self._restore_saved_manual_times()

        self.description_changed.emit(self._description)
        self.options_changed.emit()

    def set_original(self, checked: bool):
        if self._options.original != checked:
            self._options.original = checked
            self.options_changed.emit()

    # ============================================================
    # TESTLOG
    # ============================================================

    @property
    def testlog_rows(self) -> List:
        return self._testlog_rows

    @property
    def testlog_path(self) -> Optional[str]:
        return self._testlog_path

    def has_testlog(self) -> bool:
        return len(self._testlog_rows) > 0

    def set_testlog(self, rows, path):
        self._testlog_rows = rows
        self._testlog_path = str(path) if path else None
        self.testlog_changed.emit()

    def reload_testlog(self, saved_path: str):
        """Muat ulang TestLog aktif jika file yang disimpan adalah file yang sama."""
        if not self._testlog_path:
            return
        try:
            if Path(self._testlog_path).resolve() != Path(saved_path).resolve():
                return
        except OSError:
            return

        from ..core.testlog_parser import parse_testlog_csv
        try:
            rows = parse_testlog_csv(saved_path)
        except ValueError:      # semua row sudah dihapus
            rows = []
        except OSError:
            return
        self.set_testlog(rows, saved_path)

    def clear_testlog(self):
        self._testlog_rows = []
        self._testlog_path = None
        self.testlog_changed.emit()

    # ============================================================
    # ROOT FOLDER
    # ============================================================

    @property
    def root_folder(self) -> Optional[str]:
        return self._root_folder

    def set_root_folder(self, path: Optional[str]):
        self._root_folder = path
        self.root_folder_changed.emit(path or '')

    # ============================================================
    # BUILD OUTPUT NAME (konsisten dengan create_output_filename)
    # ============================================================

    def build_output_name(self) -> dict:
        if self._source is None:
            return {'valid': False, 'name': '', 'error': 'Belum ada file dipilih'}

        desc = None if self._options.original else (self._description.strip() or None)
        try:
            name = create_output_filename(
                parameter_type=self._aircraft,
                ops=self._source.ops,
                fn=self._source.fn,
                date_of_operation=self._source.date,
                additional=self._source.additional,
                description=desc,
                data_rate=self._source.rate,
            )
        except Exception:
            base = self._source.name.rsplit('.', 1)[0]
            if self._options.original:
                name = "{}_{}.0xl".format(self._aircraft, base)
            else:
                m = re.search(r'_(\d+)$', base)
                stem = base[:len(base) - len(m.group(0))] if m else base
                parts = [self._aircraft, stem]
                if desc:
                    parts.append(desc)
                parts.append(str(self._source.rate))
                name = "_".join(parts) + ".0xl"

        ok, err = validate_output_filename(name)
        if not ok:
            return {'valid': False, 'name': name, 'error': err}

        return {'valid': True, 'name': name, 'error': ''}
