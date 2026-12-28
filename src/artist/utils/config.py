"""Config helper — backward-compatible wrapper untuk SettingsManager.

Semua fungsi di sini tetap dipakai oleh kode existing.
Internally pakai SettingsManager untuk nested storage.
"""
from pathlib import Path
from typing import Optional, Dict, Any

from ..core.settings import SettingsManager


# ============================================================
# LEGACY FLAT API (backward compat)
# ============================================================

def load_config() -> Dict[str, Any]:
    """Legacy: return dict dengan flat keys.

    Dipakai oleh kode yang belum dimigrasi ke SettingsManager.
    """
    mgr = SettingsManager.instance()
    return {
        'last_root_folder': mgr.get('folders.last_root_folder', ''),
        'last_testlog_root': mgr.get('folders.last_testlog_root', ''),
        'last_testlog_operation': mgr.get(
            'folders.last_testlog_operation', ''),
        'last_testlog_file': mgr.get('folders.last_testlog_file', ''),
        'last_parameter_file': mgr.get('folders.last_parameter_file', ''),
        'last_import_folder': mgr.get('folders.last_import_folder', ''),
    }


def save_config(config: Dict[str, Any]):
    """Legacy: simpan dict dengan flat keys ke nested structure.

    Only known keys are processed. Unknown keys di-skip.
    """
    mgr = SettingsManager.instance()

    key_map = {
        'last_root_folder': 'folders.last_root_folder',
        'last_testlog_root': 'folders.last_testlog_root',
        'last_testlog_folder': 'folders.last_testlog_root',  # alias
        'last_testlog_operation': 'folders.last_testlog_operation',
        'last_testlog_file': 'folders.last_testlog_file',
        'last_parameter_file': 'folders.last_parameter_file',
        'last_import_folder': 'folders.last_import_folder',
    }

    for flat_key, nested_key in key_map.items():
        if flat_key in config:
            mgr.set(nested_key, config[flat_key])

    mgr.save()


# ============================================================
# SPECIFIC GETTERS / SETTERS (dipakai langsung oleh kode)
# ============================================================

def get_last_root_folder() -> Optional[str]:
    path = SettingsManager.instance().get('folders.last_root_folder', '')
    if path and Path(path).exists():
        return path
    return None


def set_last_root_folder(folder):
    mgr = SettingsManager.instance()
    mgr.set('folders.last_root_folder', str(folder))
    mgr.save()


def get_last_import_folder() -> Optional[str]:
    """Folder terakhir untuk import file dialog."""
    mgr = SettingsManager.instance()

    # Priority 1: folder dari last testlog file
    testlog_file = get_last_testlog_file()
    if testlog_file:
        return str(Path(testlog_file).parent)

    # Priority 2: last import folder
    folder = mgr.get('folders.last_import_folder', '')
    if folder and Path(folder).exists():
        return folder

    # Priority 3: last root folder
    return get_last_root_folder()


def set_last_import_folder(folder):
    mgr = SettingsManager.instance()
    mgr.set('folders.last_import_folder', str(folder))
    mgr.save()


def get_last_testlog_file() -> Optional[str]:
    path = SettingsManager.instance().get('folders.last_testlog_file', '')
    if path and Path(path).exists():
        return path
    return None


def set_last_testlog_file(path):
    """Simpan path TestLog + update folder parent."""
    mgr = SettingsManager.instance()
    p = Path(path)
    mgr.set('folders.last_testlog_file', str(p))
    mgr.set('folders.last_import_folder', str(p.parent))
    mgr.save()


# ============================================================
# OTHER SETTINGS (convenience)
# ============================================================

def get_setting(key: str, default=None):
    """Generic getter — pakai dot notation."""
    return SettingsManager.instance().get(key, default)


def set_setting(key: str, value):
    """Generic setter — pakai dot notation, auto-save."""
    mgr = SettingsManager.instance()
    mgr.set(key, value)
    mgr.save()