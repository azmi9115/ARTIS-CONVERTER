"""Settings manager — single source of truth untuk semua konfigurasi.

Struktur JSON:
    {
      "version": 2,
      "general": {...},
      "aircraft": {...},
      "folders": {...},
      "convert": {...},
      "ui": {...},
      "behavior": {...},
      "advanced": {...}
    }

Access via dot notation:
    mgr.get('ui.theme')              # 'dark'
    mgr.set('folders.last_root_folder', 'D:/...')
"""
import copy
import json
from pathlib import Path
from typing import Any, Dict, Optional

from .paths import CONFIG_DIR


# ============================================================
# SCHEMA DEFAULT
# ============================================================

DEFAULT_SCHEMA: Dict[str, Any] = {
    "version": 2,

    "general": {
        # Reserved untuk future
    },

    "aircraft": {
        "list": ["PD1", "PD2", "AKS", "TUDM", "MTProp-212"],
        "db_map": {
            "PD1": "parameter1.art",
            "PD2": "parameter2.art",
            "AKS": "parameterAKS.art",
            "TUDM": "parameterTUDM.art",
            "MTProp-212": "parameterMTProp-212.art",
        },
        "last_aircraft": "PD1",
        "default_db_mode": "default",
    },

    "folders": {
        "last_root_folder": "",
        "last_testlog_root": "",
        "last_testlog_operation": "",
        "last_testlog_file": "",
        "last_parameter_file": "",
        "last_import_folder": "",
        "default_output_mode": "source",   # 'source' | 'custom'
        "default_output_folder": "",
        "recent_folders": [],
    },

    "convert": {
        "default_limitter": "space",       # 'space' | 'colon'
        "default_flutter_128": True,
        "default_full_time": False,
        "default_original": False,
        "default_description": "",
        "auto_backup_parlist": True,
        "backup_mode": "per_session",      # 'per_session' | 'per_convert' | 'never'
        "auto_save_timelog": True,
        "timelog_format": "csv",           # 'csv' | 'txt'
    },

    "ui": {
        "theme": "dark",                    # 'dark' | 'light' | 'system'
        "font_family": "Segoe UI",
        "font_size": 13,
        "window_width": 1280,
        "window_height_mode": "full",      # 'full' | 'custom' | 'remember'
        "window_height": 800,
        "window_center": True,
        "window_position_x": -1,
        "window_position_y": -1,
        "remember_window": True,
        "event_stream_default": "collapsed",  # 'collapsed' | 'expanded'
        "toast_duration_short": 3000,
        "toast_duration_long": 6000,
    },

    "behavior": {
        "confirm_exit": True,
        "confirm_overwrite": True,
        "auto_load_last_testlog": True,
        "auto_load_last_operation": True,
        "validate_before_convert": True,
        "batch_skip_invalid": True,
        "log_history_max": 200,
        "cache_time_metadata": True,
        "cache_max_entries": 500,
    },

    "advanced": {
        "log_level": "INFO",
        "log_retention_days": 30,
        "language": "id",
    },
}


# ============================================================
# MIGRATION MAP — flat (v1) → nested (v2)
# ============================================================

MIGRATION_MAP = {
    'last_root_folder': 'folders.last_root_folder',
    'last_testlog_root': 'folders.last_testlog_root',
    'last_testlog_folder': 'folders.last_testlog_root',   # alias
    'last_testlog_operation': 'folders.last_testlog_operation',
    'last_testlog_file': 'folders.last_testlog_file',
    'last_parameter_file': 'folders.last_parameter_file',
    'last_import_folder': 'folders.last_import_folder',
}


# ============================================================
# SETTINGS MANAGER
# ============================================================

class SettingsManager:
    """Singleton manager untuk aplikasi settings.

    Usage:
        mgr = SettingsManager.instance()
        theme = mgr.get('ui.theme')
        mgr.set('ui.theme', 'light')
        mgr.save()
    """

    _instance: Optional['SettingsManager'] = None

    def __init__(self, path: Optional[Path] = None):
        self._path = Path(path) if path else (CONFIG_DIR / 'settings.json')
        self._data: Dict[str, Any] = {}
        self._load()

    # ============================================================
    # SINGLETON
    # ============================================================

    @classmethod
    def instance(cls) -> 'SettingsManager':
        if cls._instance is None:
            cls._instance = cls()
        return cls._instance

    @classmethod
    def reset_instance(cls):
        """Reset singleton (untuk testing)."""
        cls._instance = None

    # ============================================================
    # LOAD / SAVE
    # ============================================================

    def _load(self):
        """Load dari file + migrate jika perlu."""
        if self._path.exists():
            try:
                with open(self._path, 'r', encoding='utf-8') as f:
                    raw = json.load(f)
            except (json.JSONDecodeError, OSError):
                raw = {}
        else:
            raw = {}

        # Detect versi
        if 'version' not in raw or raw.get('version', 1) < 2:
            raw = self._migrate_v1_to_v2(raw)

        # Deep merge dengan default (missing keys diisi default)
        self._data = self._deep_merge(
            copy.deepcopy(DEFAULT_SCHEMA), raw)

        # Save hasil (biar file di disk sudah dalam format v2)
        self.save()

    def save(self):
        """Simpan ke file."""
        self._path.parent.mkdir(parents=True, exist_ok=True)
        try:
            with open(self._path, 'w', encoding='utf-8') as f:
                json.dump(self._data, f, indent=2, ensure_ascii=False)
        except OSError:
            pass

    def _migrate_v1_to_v2(self, raw: Dict) -> Dict:
        """Migrasi config lama (flat) ke nested v2."""
        # Cek apakah ini v1 (flat)
        if 'version' in raw and raw.get('version', 1) >= 2:
            return raw  # sudah v2

        nested = copy.deepcopy(DEFAULT_SCHEMA)
        nested['version'] = 2

        for flat_key, value in raw.items():
            if flat_key in ('version',):
                continue
            if flat_key in MIGRATION_MAP:
                self._set_nested(nested, MIGRATION_MAP[flat_key], value)
            # Unknown keys di-drop (mungkin config lama yang tidak dipakai lagi)

        return nested

    def _deep_merge(self, base: Dict, override: Dict) -> Dict:
        """Merge override ke base secara recursive."""
        for key, value in override.items():
            if (key in base and isinstance(base[key], dict)
                    and isinstance(value, dict)):
                self._deep_merge(base[key], value)
            else:
                base[key] = value
        return base

    def _set_nested(self, data: Dict, dotted_key: str, value):
        parts = dotted_key.split('.')
        node = data
        for p in parts[:-1]:
            if p not in node or not isinstance(node[p], dict):
                node[p] = {}
            node = node[p]
        node[parts[-1]] = value

    # ============================================================
    # GET / SET
    # ============================================================

    def get(self, key: str, default: Any = None) -> Any:
        """Get nilai dengan dot notation.

        Kalau tidak ada, coba default dari schema.
        Kalau default param diberikan dan key tidak ada, return default param.
        """
        parts = key.split('.')
        node = self._data
        for p in parts:
            if isinstance(node, dict) and p in node:
                node = node[p]
            else:
                if default is not None:
                    return default
                return self.get_default(key)
        return node

    def set(self, key: str, value: Any):
        """Set nilai (belum disimpan ke disk sampai .save())."""
        self._set_nested(self._data, key, value)

    def get_default(self, key: str) -> Any:
        """Ambil nilai default dari schema (bukan dari user config)."""
        parts = key.split('.')
        node = DEFAULT_SCHEMA
        for p in parts:
            if isinstance(node, dict) and p in node:
                node = node[p]
            else:
                return None
        return copy.deepcopy(node)

    def reset_key(self, key: str):
        """Reset satu key ke default."""
        self.set(key, self.get_default(key))

    def reset_section(self, section: str):
        """Reset semua key dalam satu section (mis. 'ui')."""
        default = self.get_default(section)
        if isinstance(default, dict):
            self._data[section] = default

    def reset_all(self):
        """Reset semua ke default."""
        self._data = copy.deepcopy(DEFAULT_SCHEMA)

    # ============================================================
    # HELPERS
    # ============================================================

    def to_dict(self) -> Dict:
        """Return copy dari seluruh data."""
        return copy.deepcopy(self._data)

    def section(self, name: str) -> Dict:
        """Ambil satu section sebagai dict."""
        v = self.get(name, {})
        return v if isinstance(v, dict) else {}

    @property
    def path(self) -> Path:
        return self._path