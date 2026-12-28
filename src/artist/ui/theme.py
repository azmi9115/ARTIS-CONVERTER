"""Theme colors — palette per theme."""
from PyQt5.QtCore import QObject, pyqtSignal
from PyQt5.QtGui import QColor


def theme_color(key: str, fallback: str = '#000000') -> QColor:
    """Return QColor untuk theme aktif."""
    return QColor(C(key, fallback))

DARK = {
    'bg_0': '#0f1218',
    'bg_1': '#161a22',
    'bg_2': '#1c212b',
    'bg_3': '#232936',
    'bg_alt': '#181d26',
    'bg_sidebar': '#131720',
    'bg_select': '#1e3a5f',
    'border': '#2a3140',
    'border_light': '#353d4f',
    'text_1': '#e8ecf3',
    'text_2': '#8b95a8',
    'text_3': '#5a6378',
    'accent': '#3b82f6',
    'accent_hover': '#2563eb',
    'success': '#10b981',
    'warning': '#f59e0b',
    'danger': '#ef4444',
    'teal': '#14b8a6',
    'flutter': '#f43f5e',
    'fulltime': '#8b5cf6',
    'rose_text': '#fda4af',
}

LIGHT = {
    'bg_0': '#f5f7fa',
    'bg_1': '#ffffff',
    'bg_2': '#f0f2f5',
    'bg_3': '#e8ecf0',
    'bg_alt': '#ebeef2',
    'bg_sidebar': '#f7fafc',
    'bg_select': '#dbeafe',
    'border': '#d1d8e0',
    'border_light': '#b8c2ce',
    'text_1': '#1a202c',
    'text_2': '#4a5568',
    'text_3': '#718096',
    'accent': '#3b82f6',
    'accent_hover': '#2563eb',
    'success': '#10b981',
    'warning': '#d97706',
    'danger': '#dc2626',
    'teal': '#0d9488',
    'flutter': '#e11d48',
    'fulltime': '#7c3aed',
    'rose_text': '#be123c',
}

PALETTES = {'dark': DARK, 'light': LIGHT}


class ThemeColors(QObject):
    """Singleton untuk akses warna theme."""
    theme_changed = pyqtSignal(str)

    _instance = None

    def __init__(self):
        super().__init__()

    @classmethod
    def instance(cls) -> 'ThemeColors':
        if cls._instance is None:
            cls._instance = cls()
        return cls._instance

    @classmethod
    def reset_instance(cls):
        cls._instance = None

    @property
    def theme(self) -> str:
        from ..core.settings import SettingsManager
        return SettingsManager.instance().get('ui.theme', 'dark')

    @property
    def palette(self):
        return PALETTES.get(self.theme, DARK)

    def c(self, key: str, fallback: str = '#000000') -> str:
        """Get warna by key."""
        return self.palette.get(key, fallback)

    def emit_changed(self):
        """Notify semua listener theme berubah."""
        self.theme_changed.emit(self.theme)


def C(key: str, fallback: str = '#000000') -> str:
    """Shortcut: get warna dari theme aktif."""
    return ThemeColors.instance().c(key, fallback)