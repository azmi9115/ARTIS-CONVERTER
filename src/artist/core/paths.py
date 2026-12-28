"""Portable path resolution untuk aplikasi."""
import os
import sys
from pathlib import Path


def get_app_dir() -> Path:
    """Folder aplikasi (portable).

    Frozen (.exe via PyInstaller)  → folder tempat .exe berada
    Script mode                     → root project (naik 3 level dari file ini)
    """
    if getattr(sys, 'frozen', False):
        return Path(sys.executable).parent
    # src/artist/core/paths.py → 3 level ke atas
    return Path(__file__).resolve().parent.parent.parent.parent


def get_bundle_dir() -> Path:
    """Folder bundled resources (read-only).

    Frozen → sys._MEIPASS (folder _internal)
    Script → root project
    """
    if getattr(sys, 'frozen', False):
        return Path(sys._MEIPASS)
    return Path(__file__).resolve().parent.parent.parent.parent


# ============================================================
# Standar folder (bisa diakses dari mana saja)
# ============================================================
APP_DIR = get_app_dir()
BUNDLE_DIR = get_bundle_dir()

CONFIG_DIR = APP_DIR / 'config'
LOGS_DIR = APP_DIR / 'logs'
OUTPUT_DIR_DEFAULT = APP_DIR / 'output'
RESOURCES_DIR = BUNDLE_DIR / 'resources'
PARAMETERS_DIR = RESOURCES_DIR / 'parameters'   # bundle (read-only)
USER_PARAMETERS_DIR = CONFIG_DIR / 'parameters' # user-editable
ICONS_DIR = RESOURCES_DIR / 'icons'
THEME_DIR = RESOURCES_DIR / 'theme'


def ensure_directories():
    """Buat semua folder runtime yang dibutuhkan."""
    for d in [CONFIG_DIR, LOGS_DIR, OUTPUT_DIR_DEFAULT, USER_PARAMETERS_DIR]:
        d.mkdir(parents=True, exist_ok=True)

    # Copy default parameters dari bundle ke user folder (kalau belum ada)
    _ensure_user_parameters()


def check_writable():
    """Raise OSError jika folder config atau logs tidak bisa ditulis."""
    ensure_directories()
    for folder in (CONFIG_DIR, LOGS_DIR):
        probe = folder / '.cek_tulis_{}'.format(os.getpid())
        with open(probe, 'w'):
            pass
        probe.unlink()


def _ensure_user_parameters():
    """Copy file .art dari bundle ke user folder untuk edit."""
    if not PARAMETERS_DIR.exists():
        return
    for src in PARAMETERS_DIR.glob('*.art'):
        dst = USER_PARAMETERS_DIR / src.name
        if not dst.exists():
            import shutil
            try:
                shutil.copy2(str(src), str(dst))
            except OSError:
                pass