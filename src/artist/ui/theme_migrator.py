"""Theme migrator — replace warna + refresh widget."""
from PyQt5.QtWidgets import QWidget

from .theme import ThemeColors


DARK_TO_LIGHT = {
    '#0f1218': '#f5f7fa',
    '#161a22': '#ffffff',
    '#1c212b': '#f0f2f5',
    '#232936': '#e8ecf0',
    '#181d26': '#ebeef2',
    '#131720': '#f7fafc',
    '#1e3a5f': '#dbeafe',
    '#2a3140': '#d1d8e0',
    '#353d4f': '#b8c2ce',
    '#e8ecf3': '#1a202c',
    '#8b95a8': '#4a5568',
    '#5a6378': '#718096',
    '#f59e0b': '#d97706',
    '#ef4444': '#dc2626',
    '#fda4af': '#be123c',
    '#f43f5e': '#e11d48',
    '#8b5cf6': '#7c3aed',
    '#14b8a6': '#0d9488',
}

LIGHT_TO_DARK = {v: k for k, v in DARK_TO_LIGHT.items()}


def _migrate_css(css: str, target_theme: str) -> str:
    if not css:
        return css

    mapping = DARK_TO_LIGHT if target_theme == 'light' else LIGHT_TO_DARK

    for old, new in mapping.items():
        css = css.replace(old, new)
        css = css.replace(old.upper(), new.upper())
        css = css.replace(old.lower(), new.lower())

    return css


def _migrate_widget_css(widget: QWidget, target_theme: str):
    css = widget.styleSheet()
    if not css:
        return

    if not hasattr(widget, '_original_css'):
        widget._original_css = css

    new_css = _migrate_css(widget._original_css, target_theme)

    if widget.styleSheet() != new_css:
        widget.setStyleSheet(new_css)


def walk_and_migrate(root: QWidget, target_theme: str):
    """Walk widget tree, migrate CSS + call refresh_theme()."""
    all_widgets = [root] if isinstance(root, QWidget) else []
    all_widgets.extend(root.findChildren(QWidget))

    for w in all_widgets:
        _migrate_widget_css(w, target_theme)

    # Update ThemeColors singleton state dulu
    try:
        ThemeColors.instance().emit_changed()
    except Exception:
        pass

    # Baru panggil refresh_theme() di semua widget yang punya
    for w in all_widgets:
        if hasattr(w, 'refresh_theme'):
            try:
                w.refresh_theme()
            except Exception as e:
                import traceback
                print("[refresh_theme] {}: {}".format(type(w).__name__, e))