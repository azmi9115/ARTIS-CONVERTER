"""ARTISt Converter — entry point."""
import sys
import logging
from pathlib import Path

# ============================================================
# Setup sys.path SEBELUM import apapun dari package 'artist'
# ============================================================
if not getattr(sys, 'frozen', False):
    _src_dir = Path(__file__).resolve().parent.parent  # → <project>/src
    if str(_src_dir) not in sys.path:
        sys.path.insert(0, str(_src_dir))

# ============================================================
# Import package artist
# ============================================================
from PyQt5.QtWidgets import QApplication, QMessageBox
from PyQt5.QtCore import Qt
from PyQt5.QtGui import QFont

from artist.core.paths import APP_DIR, THEME_DIR, check_writable
from artist.utils.logger import setup_logging
from artist.ui.main_window import MainWindow

logger = logging.getLogger(__name__)


def load_stylesheet(font_size: int = 13, font_family: str = 'Segoe UI',
                    theme: str = 'dark') -> str:
    """Load theme QSS dengan font size + family replacement."""
    import re

    theme_file = '{}.qss'.format(theme)
    qss_paths = [
        THEME_DIR / theme_file,
        Path(__file__).parent / 'ui' / 'style' / theme_file,
        THEME_DIR / 'dark.qss',
        Path(__file__).parent / 'ui' / 'style' / 'dark.qss',
    ]

    qss = ""
    for p in qss_paths:
        if p.exists():
            with open(p, 'r', encoding='utf-8') as f:
                qss = f.read()
            break

    if not qss:
        return ""

    # ---- Replace font-family ----
    family_replacement = '"{}", "Arial", sans-serif'.format(font_family)
    qss = re.sub(
        r'font-family:\s*[^;]+;',
        'font-family: {};'.format(family_replacement),
        qss
    )

    # ---- Scale font-size ----
    base = 13.0
    scale = max(0.7, min(2.0, font_size / base))

    def _size_repl(m):
        size = int(m.group(1))
        return "font-size: {}px".format(max(8, round(size * scale)))

    qss = re.sub(r'font-size:\s*(\d+)px', _size_repl, qss)
    return qss


def main():
    # High DPI
    QApplication.setAttribute(Qt.AA_EnableHighDpiScaling, True)
    QApplication.setAttribute(Qt.AA_UseHighDpiPixmaps, True)

    app = QApplication(sys.argv)
    app.setApplicationName("ARTISt Converter")
    app.setOrganizationName("ARTISt")
    app.setApplicationVersion("2.0.0")

    try:
        check_writable()
        setup_logging()
    except OSError as e:
        QMessageBox.critical(
            None, "ARTISt Converter",
            "Folder aplikasi tidak bisa ditulis:\n{}\n\n"
            "Pengaturan, parameter, dan log disimpan di folder itu. Pindahkan "
            "seluruh folder aplikasi ke lokasi yang bisa ditulis (misalnya "
            "D:\\ atau Documents), lalu jalankan lagi.\n\n{}".format(APP_DIR, e))
        sys.exit(1)

    logger.info("=" * 60)
    logger.info("ARTISt Converter V2.0 — Starting")
    logger.info("=" * 60)

    from artist.core.settings import SettingsManager
    mgr = SettingsManager.instance()
    font_size = mgr.get('ui.font_size', 13)
    font_family = mgr.get('ui.font_family', 'Segoe UI')
    theme = mgr.get('ui.theme', 'dark')

    app.setFont(QFont(font_family, font_size))

    qss = load_stylesheet(font_size=font_size, font_family=font_family, theme=theme)
    if qss:
        app.setStyleSheet(qss)
        logger.info(f"Theme '{theme}' loaded (font: {font_family} {font_size}pt)")
    else:
        logger.warning("Theme file not found")

    window = MainWindow()
    window.show()

    logger.info("Main window shown")

    exit_code = app.exec_()
    logger.info(f"Application exit with code: {exit_code}")
    sys.exit(exit_code)


if __name__ == '__main__':
    main()