"""Settings Dialog — 7 tab kategori dengan load/collect."""
from PyQt5.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QStackedWidget, QFrame, QListWidget, QListWidgetItem,
    QMessageBox, QWidget, QSizePolicy,
)
from PyQt5.QtCore import Qt, pyqtSignal
from PyQt5.QtGui import QColor

from ...core.settings import SettingsManager
from .settings_tabs import (
    GeneralTab, AircraftTab, FoldersTab, ConvertTab,
    UITab, BehaviorTab, AdvancedTab,
)

from ..theme import C


class SettingsDialog(QDialog):
    """Dialog pengaturan aplikasi — 7 kategori."""

    # Signal untuk MainWindow tahu ada setting baru yang perlu di-apply
    settings_applied = pyqtSignal(dict)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Settings")
        self.setModal(True)
        self.setMinimumSize(900, 620)
        self.resize(960, 680)

        self.mgr = SettingsManager.instance()

        from ..theme import C
        self.setStyleSheet("""
            QDialog {{ background: {}; }}
        """.format(C('bg_0')))

        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)

        main_layout.addWidget(self._build_titlebar())

        body = QHBoxLayout()
        body.setContentsMargins(0, 0, 0, 0)
        body.setSpacing(0)
        body.addWidget(self._build_sidebar())
        body.addWidget(self._build_content_stack(), 1)
        main_layout.addLayout(body, 1)

        main_layout.addWidget(self._build_footer())

        # Simpan theme awal untuk restore kalau cancel
        self._original_theme = self.mgr.get('ui.theme', 'dark')

        # Initial tab + load
        self._switch_tab(0)
        self._load_all_tabs()

        # Recalculate sidebar height setelah QSS apply (deferred)
        from PyQt5.QtCore import QTimer
        QTimer.singleShot(0, self._fit_sidebar_height)

        # Migrate inline CSS sesuai theme aktif (deferred)
        QTimer.singleShot(50, self._initial_theme_migrate)

    def _initial_theme_migrate(self):
        """Apply theme migrator ke seluruh dialog saat first open."""
        try:
            theme = self.mgr.get('ui.theme', 'dark')
            from ..theme_migrator import walk_and_migrate
            walk_and_migrate(self, theme)
        except Exception as e:
            import traceback
            print("[SettingsDialog init migrate] error:", e)
            traceback.print_exc()

    # ============================================================
    # TITLE BAR
    # ============================================================

    def _build_titlebar(self) -> QFrame:
        from ..theme import C

        bar = QFrame()
        bar.setFixedHeight(56)
        bar.setStyleSheet("""
            QFrame {{
                background: {};
                border-bottom: 1px solid {};
            }}
        """.format(C('bg_1'), C('border')))
        h = QHBoxLayout(bar)
        h.setContentsMargins(20, 0, 16, 0)
        h.setSpacing(12)

        title = QLabel("⚙  Settings")
        title.setStyleSheet("""
            color: {}; font-size: 15px; font-weight: bold;
            background: transparent;
        """.format(C('text_1')))
        h.addWidget(title)
        h.addStretch()

        close_btn = QPushButton("✕")
        close_btn.setFixedSize(30, 30)
        close_btn.setCursor(Qt.PointingHandCursor)
        close_btn.setAutoDefault(False)
        close_btn.setDefault(False)
        close_btn.setStyleSheet("""
            QPushButton {{
                background: transparent; color: {};
                border: none; font-size: 14px; border-radius: 4px;
            }}
            QPushButton:hover {{ background: {}; color: {}; }}
        """.format(C('text_2'), C('bg_3'), C('text_1')))
        close_btn.clicked.connect(self.reject)
        h.addWidget(close_btn)
        return bar

    # ============================================================
    # SIDEBAR
    # ============================================================

    def _build_sidebar(self) -> QFrame:
        from ..theme import C

        sidebar = QFrame()
        sidebar.setFixedWidth(200)
        sidebar.setStyleSheet("""
            QFrame {{
                background: {};
                border-right: 1px solid {};
            }}
        """.format(C('bg_sidebar'), C('border')))

        layout = QVBoxLayout(sidebar)
        layout.setContentsMargins(10, 12, 10, 12)
        layout.setSpacing(4)

        self.nav_list = QListWidget()
        self.nav_list.setFrameShape(QFrame.NoFrame)
        self.nav_list.setStyleSheet("""
            QListWidget {{
                background: transparent; outline: none; border: none;
            }}
            QListWidget::item {{
                padding: 10px 14px; color: {};
                font-size: 12.5px; border-radius: 6px; margin: 1px 0;
            }}
            QListWidget::item:hover {{
                background: {}; color: {};
            }}
            QListWidget::item:selected {{
                background: {}; color: #ffffff; font-weight: bold;
            }}
        """.format(C('text_2'), C('bg_2'), C('text_1'), C('accent')))

        tabs = [
            ("⚙", "General"),
            ("✈", "Aircraft"),
            ("📁", "Folders"),
            ("🔄", "Convert"),
            ("🎨", "UI"),
            ("⚡", "Behavior"),
            ("🔧", "Advanced"),
        ]
        for icon, name in tabs:
            item = QListWidgetItem(f"  {icon}   {name}")
            self.nav_list.addItem(item)

        total_h = 0
        for i in range(self.nav_list.count()):
            total_h += self.nav_list.sizeHintForRow(i)
        total_h += 8

        self.nav_list.setFixedHeight(total_h)
        self.nav_list.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.nav_list.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.nav_list.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Fixed)

        self.nav_list.currentRowChanged.connect(self._switch_tab)
        layout.addWidget(self.nav_list)
        layout.addStretch()
        return sidebar

    # ============================================================
    # CONTENT STACK
    # ============================================================

    def _build_content_stack(self) -> QStackedWidget:
        from ..theme import C
        self.stack = QStackedWidget()
        self.stack.setStyleSheet("""
            QStackedWidget {{ background: {}; }}
        """.format(C('bg_1')))

        self.tabs = self._make_tabs()
        for tab in self.tabs:
            self.stack.addWidget(tab)

        return self.stack

    def _make_tabs(self):
        """Instantiate 7 tab."""
        return [
            GeneralTab(self.mgr),
            AircraftTab(self.mgr),
            FoldersTab(self.mgr),
            ConvertTab(self.mgr),
            UITab(self.mgr),
            BehaviorTab(self.mgr),
            AdvancedTab(self.mgr),
        ]

    def _switch_tab(self, index: int):
        if index < 0 or index >= self.stack.count():
            return
        self.stack.setCurrentIndex(index)
        if self.nav_list.currentRow() != index:
            self.nav_list.blockSignals(True)
            self.nav_list.setCurrentRow(index)
            self.nav_list.blockSignals(False)

    # ============================================================
    # LOAD / COLLECT
    # ============================================================

    def _load_all_tabs(self):
        """Load data dari mgr ke setiap tab widget."""
        for tab in self.tabs:
            try:
                tab.load_from_mgr()
            except Exception as e:
                # Debug: tampilkan error di console (bukan silent)
                import traceback
                print("[Settings] load_from_mgr failed for {}: {}".format(
                    type(tab).__name__, e))
                traceback.print_exc()

        # Hubungkan referensi untuk Advanced tab reset
        for tab in self.tabs:
            tab._dialog_ref = self

    def _collect_all_tabs(self) -> dict:
        """Collect data dari semua tab → dict flat."""
        result = {}
        for tab in self.tabs:
            try:
                data = tab.collect_data()
                if data:
                    result.update(data)
            except Exception:
                pass
        return result

    # ============================================================
    # FOOTER
    # ============================================================

    def _build_footer(self) -> QFrame:
        from ..theme import C

        bar = QFrame()
        bar.setFixedHeight(60)
        bar.setStyleSheet("""
            QFrame {{
                background: {};
                border-top: 1px solid {};
            }}
        """.format(C('bg_sidebar'), C('border')))
        h = QHBoxLayout(bar)
        h.setContentsMargins(20, 0, 20, 0)
        h.setSpacing(10)

        reset_tab_btn = QPushButton("↻  Reset tab ini")
        reset_tab_btn.setCursor(Qt.PointingHandCursor)
        reset_tab_btn.setStyleSheet(self._btn_style('default'))
        reset_tab_btn.setAutoDefault(False)
        reset_tab_btn.setDefault(False)
        reset_tab_btn.clicked.connect(self._on_reset_tab)
        h.addWidget(reset_tab_btn)

        h.addStretch()

        cancel_btn = QPushButton("Batal")
        cancel_btn.setCursor(Qt.PointingHandCursor)
        cancel_btn.setStyleSheet(self._btn_style('default'))
        cancel_btn.setAutoDefault(False)
        cancel_btn.setDefault(False)
        cancel_btn.clicked.connect(self.reject)
        h.addWidget(cancel_btn)

        apply_btn = QPushButton("✓  Apply")
        apply_btn.setCursor(Qt.PointingHandCursor)
        apply_btn.setStyleSheet(self._btn_style('primary'))
        apply_btn.setAutoDefault(False)
        apply_btn.setDefault(False)
        apply_btn.clicked.connect(self._on_apply)
        h.addWidget(apply_btn)

        return bar

    def _btn_style(self, kind: str) -> str:
        from ..theme import C

        if kind == 'primary':
            return """
                QPushButton {{
                    background: {}; color: white;
                    border: 1px solid {};
                    border-radius: 6px;
                    padding: 8px 22px;
                    font-size: 12px; font-weight: bold;
                    min-width: 100px;
                }}
                QPushButton:hover {{ background: {}; }}
            """.format(C('accent'), C('accent'), C('accent_hover'))

        return """
            QPushButton {{
                background: {}; color: {};
                border: 1px solid {};
                border-radius: 6px;
                padding: 8px 20px;
                font-size: 12px;
            }}
            QPushButton:hover {{ color: {}; background: {}; }}
        """.format(C('bg_3'), C('text_2'), C('border'),
                   C('text_1'), C('bg_2'))

    # ============================================================
    # ACTIONS
    # ============================================================

    def _on_reset_tab(self):
        idx = self.stack.currentIndex()
        tab = self.tabs[idx]
        section = getattr(tab, 'section', None)
        if not section:
            return

        tab_name = self.nav_list.currentItem().text().strip()
        reply = QMessageBox.question(
            self, "Reset Tab",
            "Reset semua setting di tab '{}' ke default?".format(tab_name),
            QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
        if reply != QMessageBox.Yes:
            return

        self.mgr.reset_section(section)
        self.mgr.save()
        self._reload_tabs()

    def _reload_tabs(self):
        """Rebuild semua tab dari state mgr saat ini."""
        while self.stack.count() > 0:
            w = self.stack.widget(0)
            self.stack.removeWidget(w)
            w.deleteLater()

        self.tabs = self._make_tabs()
        for tab in self.tabs:
            self.stack.addWidget(tab)

        self._load_all_tabs()
        self._switch_tab(self.nav_list.currentRow())

    def _on_apply(self):
        """Collect data → set ke mgr → save → emit signal."""
        data = self._collect_all_tabs()

        # Setiap key → mgr
        for key, value in data.items():
            self.mgr.set(key, value)
        self.mgr.save()

        # Emit signal untuk MainWindow apply
        self.settings_applied.emit(data)
        self.accept()

    def show_tab(self, index: int):
        """Buka dialog ke tab tertentu (0-6)."""
        self._switch_tab(index)

    def _fit_sidebar_height(self):
        """Recalculate sidebar height setelah widget dirender.

        Dipanggil setelah QSS apply supaya sizeHintForRow akurat.
        """
        if not hasattr(self, 'nav_list'):
            return

        total_h = 0
        for i in range(self.nav_list.count()):
            total_h += self.nav_list.sizeHintForRow(i)
        total_h += 8

        # Pastikan minimal 300px
        total_h = max(300, total_h)

        self.nav_list.setFixedHeight(total_h)
        self.nav_list.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)

    def _preview_theme(self, theme: str):
        """Preview theme live (sebelum Apply)."""
        try:
            parent = self.parent()
            if parent and hasattr(parent, '_reload_stylesheet'):
                parent._reload_stylesheet(theme=theme)
                if hasattr(parent, '_update_theme_button'):
                    parent._update_theme_button(theme)
        except Exception:
            pass

        # Migrate dialog sendiri + semua children (tabs)
        try:
            from ..theme_migrator import walk_and_migrate
            walk_and_migrate(self, theme)
        except Exception as e:
            import traceback
            print("[preview_theme] error:", e)
            traceback.print_exc()

        # Refresh dialog sendiri
        try:
            self.refresh_theme()
        except Exception:
            pass

    def _restore_original_theme(self):
        """Restore theme kalau user cancel."""
        try:
            parent = self.parent()
            if parent and hasattr(parent, '_reload_stylesheet'):
                parent._reload_stylesheet(theme=self._original_theme)
                if hasattr(parent, '_update_theme_button'):
                    parent._update_theme_button(self._original_theme)
        except Exception:
            pass

    def reject(self):
        """Cancel dialog — restore theme original."""
        self._restore_original_theme()
        super().reject()

    def refresh_theme(self):
        """Rebuild dialog UI saat theme berubah (saat preview)."""
        # Re-apply sidebar & titlebar style
        try:
            # Sidebar
            sidebar = self.nav_list.parent()
            if sidebar:
                sidebar.setStyleSheet("""
                    QFrame {{
                        background: {};
                        border-right: 1px solid {};
                    }}
                """.format(C('bg_sidebar'), C('border')))

            self.nav_list.setStyleSheet("""
                QListWidget {{
                    background: transparent; outline: none; border: none;
                }}
                QListWidget::item {{
                    padding: 10px 14px; color: {};
                    font-size: 12.5px; border-radius: 6px; margin: 1px 0;
                }}
                QListWidget::item:hover {{
                    background: {}; color: {};
                }}
                QListWidget::item:selected {{
                    background: {}; color: #ffffff; font-weight: bold;
                }}
            """.format(C('text_2'), C('bg_2'), C('text_1'), C('accent')))

            # Background dialog
            self.setStyleSheet("QDialog {{ background: {}; }}".format(C('bg_0')))

            # Reload semua tab agar widget inline CSS juga update
            # (dilakukan oleh migrator global)
        except Exception:
            pass
