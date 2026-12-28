"""TestLog Page — maintenance editor untuk TestLog CSV.

Navigasi:
  1. Pilih archive folder (root berisi OPSxxx_FNxxx_DDMMYYYY)
  2. Pilih operation → auto-load file CSV pertama dari 04 TestLog/
  3. Klik file lain → load file tersebut
"""
from pathlib import Path
from typing import List, Optional
from PyQt5.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QFrame, QLabel,
    QPushButton, QFileDialog, QMessageBox, QListWidget,
    QListWidgetItem, QSplitter, QInputDialog,
)
from PyQt5.QtCore import Qt, pyqtSignal
from PyQt5.QtGui import QColor

from ...core.testlog_manager import TestLogManager
from ...core.scanner import scan_root_directory, OperationFolder
from ...core.testlog_finder import find_testlog_csvs
from ...core.paths import CONFIG_DIR
from ...utils.config import load_config, save_config
from ..widgets.testlog_editor_table import TestLogEditorTable
from ..widgets.testlog_row_modal import TestLogRowModal


class TestLogPage(QWidget):

    event_log = pyqtSignal(str, str, str)
    toast = pyqtSignal(str, str)
    testlog_saved = pyqtSignal(str)         # full path CSV yang disimpan

    def __init__(self, parent=None):
        super().__init__(parent)

        self.manager = TestLogManager()
        self._root_folder: Optional[Path] = None
        self._operations: List[OperationFolder] = []
        self._current_op: Optional[OperationFolder] = None
        self._current_files: List = []      # List[TestLogFile]

        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        layout.addWidget(self._build_sidebar())
        layout.addWidget(self._build_main(), 1)

        self.setFocusPolicy(Qt.StrongFocus)

        # Restore last session
        self._restore_last()

    # ============================================================
    # SIDEBAR
    # ============================================================

    def _build_sidebar(self) -> QFrame:
        sidebar = QFrame()
        sidebar.setFixedWidth(320)
        sidebar.setStyleSheet("""
            QFrame#TestLogSidebar {
                background: #161a22;
                border-right: 1px solid #2a3140;
            }
        """)
        sidebar.setObjectName("TestLogSidebar")

        layout = QVBoxLayout(sidebar)
        layout.setContentsMargins(14, 14, 14, 14)
        layout.setSpacing(10)

        # ---- Toolbar row ----
        tb = QHBoxLayout()
        tb.setSpacing(6)

        self.browse_btn = QPushButton("📂  Browse")
        self.browse_btn.setProperty('btnSmall', True)
        self.browse_btn.setCursor(Qt.PointingHandCursor)
        self.browse_btn.setToolTip("Pilih folder archive operation")
        self.browse_btn.clicked.connect(self._on_browse)
        tb.addWidget(self.browse_btn, 1)

        self.refresh_btn = QPushButton("↻")
        self.refresh_btn.setProperty('btnSmall', True)
        self.refresh_btn.setCursor(Qt.PointingHandCursor)
        self.refresh_btn.setFixedWidth(34)
        self.refresh_btn.setToolTip("Scan ulang folder yang sama")
        self.refresh_btn.setEnabled(False)
        self.refresh_btn.clicked.connect(self._on_refresh)
        tb.addWidget(self.refresh_btn)

        layout.addLayout(tb)

        # ---- Folder label ----
        self.folder_label = QLabel("Belum ada folder dipilih")
        self.folder_label.setStyleSheet(
            "color: #5a6378; font-size: 10px; padding: 0 2px;")
        self.folder_label.setWordWrap(True)
        layout.addWidget(self.folder_label)

        # ---- Operations section ----
        op_title = QLabel("OPERATIONS")
        op_title.setProperty('subtitle', True)
        layout.addWidget(op_title)

        self.op_list = QListWidget()
        self._style_list(self.op_list)
        self.op_list.itemClicked.connect(self._on_operation_clicked)
        layout.addWidget(self.op_list, 2)

        # ---- Files section ----
        self.files_title = QLabel("TESTLOG FILES")
        self.files_title.setProperty('subtitle', True)
        layout.addWidget(self.files_title)

        self.file_list = QListWidget()
        self._style_list(self.file_list)
        self.file_list.itemClicked.connect(self._on_file_clicked)
        layout.addWidget(self.file_list, 2)

        return sidebar

    def _style_list(self, w: QListWidget):
        w.setStyleSheet("""
            QListWidget {
                background: #1c212b;
                border: 1px solid #2a3140;
                border-radius: 6px;
                padding: 4px;
                outline: none;
            }
            QListWidget::item {
                padding: 6px 8px;
                border: none;
                color: #8b95a8;
                font-size: 11px;
                font-family: 'Cascadia Code', 'Consolas', monospace;
                border-radius: 4px;
            }
            QListWidget::item:hover {
                background: #232936;
                color: #e8ecf3;
            }
            QListWidget::item:selected {
                background: #1e3a5f;
                color: #e8ecf3;
            }
        """)

    # ============================================================
    # MAIN PANEL
    # ============================================================

    def _build_main(self) -> QWidget:
        main = QWidget()
        layout = QVBoxLayout(main)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        layout.addWidget(self._build_subheader())

        self.table = TestLogEditorTable()
        self.table.add_requested.connect(self._on_add)
        self.table.edit_requested.connect(self._on_edit)
        self.table.delete_requested.connect(self._on_delete)
        self.table.bulk_delete_requested.connect(self._on_bulk_delete)
        layout.addWidget(self.table, 1)

        layout.addWidget(self._build_statusbar())
        return main

    def _build_subheader(self) -> QFrame:
        bar = QFrame()
        bar.setFixedHeight(48)
        self._subheader_bar = bar
        bar.setStyleSheet("""
            QFrame {
                background: #161a22;
                border-bottom: 1px solid #2a3140;
            }
        """)
        h = QHBoxLayout(bar)
        h.setContentsMargins(20, 0, 20, 0)
        h.setSpacing(8)

        self.save_btn = QPushButton("💾  Save")
        self.save_btn.setProperty('btnSmall', True)
        self.save_btn.setProperty('btnPrimary', True)
        self.save_btn.setCursor(Qt.PointingHandCursor)
        self.save_btn.setEnabled(False)
        self.save_btn.clicked.connect(self._on_save)
        h.addWidget(self.save_btn)

        self.export_btn = QPushButton("📤  Export")
        self.export_btn.setProperty('btnSmall', True)
        self.export_btn.setCursor(Qt.PointingHandCursor)
        self.export_btn.clicked.connect(self._on_export)
        h.addWidget(self.export_btn)

        self.validate_btn = QPushButton("✓  Validate")
        self.validate_btn.setProperty('btnSmall', True)
        self.validate_btn.setCursor(Qt.PointingHandCursor)
        self.validate_btn.clicked.connect(self._on_validate)
        h.addWidget(self.validate_btn)

        self.merge_btn = QPushButton("🔗  Merge")
        self.merge_btn.setProperty('btnSmall', True)
        self.merge_btn.setCursor(Qt.PointingHandCursor)
        self.merge_btn.setToolTip("Gabung TestLog lain ke file ini")
        self.merge_btn.clicked.connect(self._on_merge)
        h.addWidget(self.merge_btn)

        h.addStretch()

        self.file_badge = QLabel("Belum ada file")
        self.file_badge.setStyleSheet("""
            background: #232936;
            border: 1px solid #2a3140;
            border-radius: 20px;
            padding: 5px 14px;
            color: #8b95a8;
            font-size: 11.5px;
        """)
        h.addWidget(self.file_badge)

        return bar

    def _build_statusbar(self) -> QFrame:
        bar = QFrame()
        bar.setFixedHeight(26)
        self._statusbar_bar = bar
        bar.setStyleSheet("""
            QFrame {
                background: #161a22;
                border-top: 1px solid #2a3140;
            }
        """)
        h = QHBoxLayout(bar)
        h.setContentsMargins(16, 0, 16, 0)
        h.setSpacing(12)

        self.status_dot = QLabel("●")
        self.status_dot.setStyleSheet(
            "color: #10b981; font-size: 10px; background: transparent;")
        h.addWidget(self.status_dot)

        self.status_text = QLabel("Ready")
        self.status_text.setStyleSheet(
            "color: #8b95a8; font-size: 11px; background: transparent;")
        h.addWidget(self.status_text)

        sep = QLabel("|")
        sep.setStyleSheet("color: #2a3140; background: transparent;")
        h.addWidget(sep)

        self.status_stats = QLabel("—")
        self.status_stats.setStyleSheet(
            "color: #8b95a8; font-size: 11px; background: transparent;")
        h.addWidget(self.status_stats)

        h.addStretch()
        return bar

    # ============================================================
    # RESTORE / SCAN
    # ============================================================

    def _restore_last(self):
        """Restore session sebelumnya sesuai behavior settings."""
        from ...core.settings import SettingsManager
        mgr = SettingsManager.instance()
        auto_op = mgr.get('behavior.auto_load_last_operation', True)
        auto_tl = mgr.get('behavior.auto_load_last_testlog', True)

        if not auto_op and not auto_tl:
            return

        config = load_config()
        root = config.get('last_testlog_root') or config.get('last_testlog_folder', '')

        if root and Path(root).exists():
            self._scan_root(Path(root))

            # Restore selected operation jika auto_load_last_operation aktif
            if auto_op:
                last_op = config.get('last_testlog_operation', '')
                if last_op:
                    for i in range(self.op_list.count()):
                        item = self.op_list.item(i)
                        if item.data(Qt.UserRole) == last_op:
                            self.op_list.setCurrentItem(item)
                            self._on_operation_clicked(item)
                            break

    def _on_browse(self):
        start = str(self._root_folder) if self._root_folder else str(Path.home())
        folder = QFileDialog.getExistingDirectory(
            self, "Pilih Folder Archive Operation", start)
        if folder:
            self._scan_root(Path(folder))

    def _on_refresh(self):
        if self._root_folder and self._root_folder.exists():
            self._scan_root(self._root_folder)
            self.toast.emit('info', 'Folder di-scan ulang')

    def _scan_root(self, root: Path):
        """Scan root folder untuk operations."""
        self._root_folder = root
        self.folder_label.setText("📁 " + root.name)
        self.folder_label.setToolTip(str(root))

        try:
            self._operations = scan_root_directory(root)
        except Exception as e:
            self._operations = []
            self.toast.emit('error', "Scan gagal: {}".format(e))
            return

        # Fill operations list
        self.op_list.clear()
        for op in self._operations:
            has_testlog = op.has_testlog
            csv_count = len(find_testlog_csvs(op.path)) if has_testlog else 0

            label = op.name
            if has_testlog:
                label += "  ·  {} csv".format(csv_count) if csv_count else "  ·  04 TestLog"
            else:
                label += "  ·  (no TestLog)"

            item = QListWidgetItem(label)
            item.setData(Qt.UserRole, op.name)
            item.setToolTip(str(op.path))

            if not has_testlog or csv_count == 0:
                item.setForeground(QColor('#5a6378'))
            else:
                item.setForeground(QColor('#8b95a8'))

            self.op_list.addItem(item)

        # Reset files
        self.file_list.clear()
        self.files_title.setText("TESTLOG FILES")
        self._current_files = []
        self._current_op = None

        # Save config
        config = load_config()
        config['last_testlog_root'] = str(root)
        # Hapus key lama
        config.pop('last_testlog_folder', None)
        save_config(config)

        self.refresh_btn.setEnabled(True)
        self.toast.emit('success',
            "Ditemukan {} operation".format(len(self._operations)))
        self.event_log.emit('success', '✓',
            "Scan archive: <b>{}</b> · {} operation".format(
                root.name, len(self._operations)))

    # ============================================================
    # OPERATION & FILE SELECTION
    # ============================================================

    def _on_operation_clicked(self, item: QListWidgetItem):
        op_name = item.data(Qt.UserRole)
        op = next((o for o in self._operations if o.name == op_name), None)
        if not op:
            return

        # Save prompt if dirty dari file sebelumnya
        if self.manager.dirty:
            if not self.prompt_save_if_dirty():
                # Restore selection ke operation & file lama
                self._restore_operation_selection()
                self._restore_file_selection()
                return

        self._current_op = op

        # Scan TestLog CSV files
        self._current_files = find_testlog_csvs(op.path)

        # Update file list
        self.file_list.clear()
        self.files_title.setText(
            "TESTLOG FILES ({})".format(len(self._current_files)))

        if not self._current_files:
            empty = QListWidgetItem("(tidak ada file CSV)")
            empty.setForeground(QColor('#5a6378'))
            empty.setFlags(Qt.NoItemFlags)
            self.file_list.addItem(empty)

            self._clear_testlog_display()
            self.toast.emit('warning',
                "Tidak ada TestLog di {}".format(op.name))
            return

        for f in self._current_files:
            size_kb = f.size / 1024 if f.size else 0
            label = "📋  {}  ·  {:.0f} KB".format(f.name, size_kb)
            it = QListWidgetItem(label)
            it.setData(Qt.UserRole, str(f.path))
            it.setToolTip(str(f.path))
            self.file_list.addItem(it)

        # Save config
        config = load_config()
        config['last_testlog_operation'] = op.name
        save_config(config)

        # Auto-select first file
        first = self.file_list.item(0)
        if first:
            self.file_list.setCurrentItem(first)
            self._load_csv(Path(first.data(Qt.UserRole)))

    def _on_file_clicked(self, item: QListWidgetItem):
        path = item.data(Qt.UserRole)
        if not path:
            return

        if self.manager.dirty:
            if not self.prompt_save_if_dirty():
                self._restore_file_selection()
                return

        self._load_csv(Path(path))

    def _load_csv(self, path: Path):
        """Load TestLog CSV."""
        try:
            self.manager.load(path)
            self.table.clear_selection()
            self._refresh()

            # Save last file
            config = load_config()
            config['last_testlog_file'] = str(path)
            save_config(config)

            self.event_log.emit('success', '✓',
                "Loaded: <b>{}</b> · {} rows".format(
                    path.name, self.manager.count))
            n_bad = len(self.manager.unreadable_rows())
            if n_bad:
                self.event_log.emit('warning', '⚠',
                    "<b>{} baris</b> jamnya tidak terbaca · tetap disimpan, tetapi "
                    "tidak ikut dikonversi sampai diperbaiki".format(n_bad))
                self.toast.emit('warning',
                    "{} baris jamnya tidak terbaca".format(n_bad))
            else:
                self.toast.emit('success',
                    "Loaded: {}".format(path.name))
        except Exception as e:
            self.event_log.emit('error', '❌',
                "Gagal load: {}".format(e))
            self.toast.emit('error', "Gagal load TestLog: {}".format(e))

    def _clear_testlog_display(self):
        """Clear table when no file available."""
        try:
            self.manager = TestLogManager()
        except Exception:
            pass
        self.table.populate([], [])
        self.file_badge.setText("Tidak ada file")
        self.file_badge.setStyleSheet("""
            background: #232936; border: 1px solid #2a3140;
            border-radius: 20px; padding: 5px 14px;
            color: #5a6378; font-size: 11.5px;
        """)
        self.save_btn.setEnabled(False)
        self.status_stats.setText("—")
        self.status_text.setText("Ready")

    def _restore_operation_selection(self):
        """Restore operation list selection ke _current_op."""
        if not self._current_op:
            return
        target_name = self._current_op.name
        for i in range(self.op_list.count()):
            it = self.op_list.item(i)
            if it.data(Qt.UserRole) == target_name:
                self.op_list.blockSignals(True)
                self.op_list.setCurrentItem(it)
                self.op_list.blockSignals(False)
                return

    def _restore_file_selection(self):
        """Restore file list selection dari state manager saat ini."""
        if not self.manager.source_file:
            return
        target = str(self.manager.source_file)
        for i in range(self.file_list.count()):
            it = self.file_list.item(i)
            if it.data(Qt.UserRole) == target:
                self.file_list.blockSignals(True)
                self.file_list.setCurrentItem(it)
                self.file_list.blockSignals(False)
                return

    # ============================================================
    # REFRESH
    # ============================================================

    def _refresh(self):
        """Re-render table + stats."""
        issues = self.manager.validate_all()
        self.table.populate(self.manager.rows, issues)

        fname = self.manager.source_file.name if self.manager.source_file else '—'
        count = self.manager.count
        self.file_badge.setText("{} · {} rows".format(fname, count))

        self._apply_file_badge_style()

        self.save_btn.setEnabled(self.manager.dirty)

        stats = self.manager.get_stats()
        parts = ["<b>{}</b> total".format(stats['total'])]
        if stats['valid'] > 0:
            parts.append("<span style='color:#10b981'><b>{}</b> valid</span>".format(
                stats['valid']))
        if stats['warning'] > 0:
            parts.append("<span style='color:#f59e0b'><b>{}</b> warning</span>".format(
                stats['warning']))
        if stats['invalid'] > 0:
            parts.append("<span style='color:#ef4444'><b>{}</b> invalid</span>".format(
                stats['invalid']))
        self.status_stats.setText("  ·  ".join(parts))

        if self.manager.dirty:
            self.status_text.setText("Ada perubahan belum disimpan")
            self.status_dot.setStyleSheet(
                "color: #f59e0b; font-size: 10px; background: transparent;")
        else:
            self.status_text.setText("Ready")
            self.status_dot.setStyleSheet(
                "color: #10b981; font-size: 10px; background: transparent;")

    # ============================================================
    # CRUD (unchanged from previous)
    # ============================================================

    def _on_add(self):
        if not self.manager.source_file and self.manager.count == 0:
            reply = QMessageBox.question(
                self, "Belum Ada File",
                "Belum ada TestLog yang di-load.\n"
                "Buat TestLog baru?",
                QMessageBox.Yes | QMessageBox.No,
                QMessageBox.Yes,
            )
            if reply != QMessageBox.Yes:
                return

        modal = TestLogRowModal(parent=self, title="Tambah Row")
        if modal.exec_() == modal.Accepted:
            r = modal.get_result()
            if r:
                new_row = self.manager.add(
                    r['start'], r['end'], r['description'])
                # Auto-sort
                self.manager.sort_by_start()
                # Refresh table dulu
                self._refresh()
                # Select new row (setelah sort, index berubah)
                new_index = new_row.index
                self.table.select_row_by_index(new_index)

                self.event_log.emit('success', '✓',
                    "Row ditambahkan: {} → {}".format(
                        r['start'], r['end']))
                self.toast.emit('success',
                    "Row ditambahkan (row #{})".format(new_index + 1))

    def _on_edit(self, row_idx):
        if not (0 <= row_idx < self.manager.count):
            return
        target_row = self.manager.rows[row_idx]
        modal = TestLogRowModal(
            parent=self, row=target_row, title="Edit Row")
        if modal.exec_() == modal.Accepted:
            r = modal.get_result()
            if r:
                self.manager.update(
                    row_idx, r['start'], r['end'], r['description'])
                # Auto-sort
                self.manager.sort_by_start()
                # Refresh table
                self._refresh()
                # Select edited row (setelah sort, index berubah)
                new_index = target_row.index
                self.table.select_row_by_index(new_index)

                self.toast.emit('success',
                    "Row diperbarui (row #{})".format(new_index + 1))

    def _on_delete(self, row_idx):
        if not (0 <= row_idx < self.manager.count):
            return
        row = self.manager.rows[row_idx]
        reply = QMessageBox.question(
            self, "Hapus Row",
            "Hapus row ini?\n\n{} → {}\n{}".format(
                row.start, row.end, row.description),
            QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
        if reply == QMessageBox.Yes:
            self.manager.remove(row_idx)
            self.table.clear_selection()
            self._refresh()
            self.toast.emit('success', "Row dihapus")

    def _on_bulk_delete(self, indexes):
        if not indexes:
            return
        reply = QMessageBox.question(
            self, "Hapus {} Row".format(len(indexes)),
            "Yakin ingin menghapus {} row terpilih?".format(len(indexes)),
            QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
        if reply == QMessageBox.Yes:
            n = self.manager.remove_many(indexes)
            self.table.clear_selection()
            self._refresh()
            self.event_log.emit('success', '✓',
                "<b>{}</b> row dihapus".format(n))
            self.toast.emit('success', "{} row dihapus".format(n))

    # ============================================================
    # SAVE / EXPORT
    # ============================================================

    def _on_save(self):
        if not self.manager.dirty:
            return
        if not self.manager.source_file:
            return self._on_save_as()
        try:
            self.manager.save()
            self.testlog_saved.emit(str(self.manager.source_file))
            self._refresh()
            self.event_log.emit('success', '✓',
                "Saved: <b>{}</b>".format(self.manager.source_file.name))
            self.toast.emit('success',
                "Saved: {}".format(self.manager.source_file.name))
        except Exception as e:
            self.toast.emit('error', "Gagal save: {}".format(e))

    def _on_save_as(self):
        start = str(self._root_folder) if self._root_folder else str(Path.home())
        filename, _ = QFileDialog.getSaveFileName(
            self, "Save TestLog As", start, "CSV Files (*.csv)")
        if not filename:
            return
        try:
            self.manager.save(filename)
            self.testlog_saved.emit(str(filename))
            self._refresh()
            self.toast.emit('success', "Saved as")
        except Exception as e:
            self.toast.emit('error', "Gagal save: {}".format(e))

    def _on_export(self):
        if self.manager.count == 0:
            self.toast.emit('warning', 'Tidak ada data')
            return

        from datetime import datetime
        default_name = 'testlog_export_{}.csv'.format(
            datetime.now().strftime('%Y%m%d_%H%M%S'))
        start = str(self._root_folder) if self._root_folder else str(Path.home())

        filename, _ = QFileDialog.getSaveFileName(
            self, "Export TestLog",
            str(Path(start) / default_name), "CSV Files (*.csv)")
        if not filename:
            return
        try:
            with open(filename, 'w', encoding='utf-8', newline='') as f:
                f.write(self.manager.serialize_csv())
            self.toast.emit('success',
                "Exported: {}".format(Path(filename).name))
        except Exception as e:
            self.toast.emit('error', "Export gagal: {}".format(e))

    # ============================================================
    # VALIDATE / MERGE
    # ============================================================

    def _on_validate(self):
        if self.manager.count == 0:
            self.toast.emit('warning', 'Tidak ada data untuk divalidasi')
            return

        issues = self.manager.validate_all()
        errors = [i for i in issues if i.is_error]
        warnings = [i for i in issues if not i.is_error]

        self._refresh()

        if not issues:
            self.toast.emit('success', '✓ Semua row valid')
            self.event_log.emit('success', '✓',
                "Validasi OK · {} rows valid".format(self.manager.count))
            return

        lines = ["Hasil Validasi:", ""]
        if errors:
            lines.append("ERROR ({}):".format(len(errors)))
            for i in errors[:10]:
                lines.append("  • Row #{}: {}".format(i.row_index + 1, i.message))
            if len(errors) > 10:
                lines.append("  ... dan {} error lainnya".format(len(errors) - 10))
            lines.append("")
        if warnings:
            lines.append("WARNING ({}):".format(len(warnings)))
            for i in warnings[:10]:
                lines.append("  • Row #{}: {}".format(i.row_index + 1, i.message))
            if len(warnings) > 10:
                lines.append("  ... dan {} warning lainnya".format(len(warnings) - 10))

        msg_box = QMessageBox(self)
        msg_box.setWindowTitle("Validasi TestLog")
        msg_box.setIcon(QMessageBox.Warning if errors else QMessageBox.Information)
        msg_box.setText("Ditemukan {} error dan {} warning".format(
            len(errors), len(warnings)))
        msg_box.setDetailedText("\n".join(lines))
        msg_box.exec_()

        self.event_log.emit(
            'error' if errors else 'warning',
            '⚠' if errors else '·',
            "Validasi: {} error, {} warning".format(len(errors), len(warnings)))

    def _on_merge(self):
        if not self.manager.source_file:
            self.toast.emit('warning', 'Load TestLog utama dulu')
            return

        start = str(self._root_folder) if self._root_folder else str(Path.home())
        filename, _ = QFileDialog.getOpenFileName(
            self, "Pilih TestLog untuk Merge", start, "CSV Files (*.csv)")
        if not filename:
            return

        if Path(filename) == self.manager.source_file:
            self.toast.emit('warning', 'File sama — tidak bisa merge')
            return

        reply = QMessageBox.question(
            self, "Merge TestLog",
            "Gabung {} ke dalam TestLog ini?\n\n"
            "Rows akan di-append dan di-sort by start time.".format(
                Path(filename).name),
            QMessageBox.Yes | QMessageBox.No, QMessageBox.Yes)
        if reply != QMessageBox.Yes:
            return

        try:
            n = self.manager.merge_with(filename)
            self.manager.sort_by_start()
            self._refresh()
            self.event_log.emit('success', '✓',
                "Merged <b>{}</b> · {} rows di-append".format(
                    Path(filename).name, n))
            self.toast.emit('success', "Merged: {} rows".format(n))
        except Exception as e:
            self.toast.emit('error', "Merge gagal: {}".format(e))

    # ============================================================
    # PROMPTS
    # ============================================================

    def has_unsaved_changes(self) -> bool:
        return self.manager.dirty

    def prompt_save_if_dirty(self) -> bool:
        if not self.manager.dirty:
            return True

        reply = QMessageBox.question(
            self,
            "Perubahan Belum Disimpan",
            "Ada perubahan pada TestLog yang belum disimpan.\n\n"
            "Simpan sebelum lanjut?",
            QMessageBox.Save | QMessageBox.Discard | QMessageBox.Cancel,
            QMessageBox.Save,
        )

        if reply == QMessageBox.Save:
            self._on_save()
            return not self.manager.dirty
        if reply == QMessageBox.Discard:
            return True
        return False

    # ============================================================
    # KEYBOARD
    # ============================================================

    def keyPressEvent(self, event):
        if (event.key() == Qt.Key_A and
                event.modifiers() & Qt.ControlModifier):
            self.table._select_all_visible()
            event.accept()
            return
        if event.key() == Qt.Key_Escape:
            self.table.clear_selection()
            event.accept()
            return
        super().keyPressEvent(event)

    def refresh_theme(self):
        """Re-apply theme saat theme berubah."""
        try:
            from ..theme import C
            # Subheader
            if hasattr(self, '_subheader_bar'):
                self._subheader_bar.setStyleSheet("""
                    QFrame {{
                        background: {};
                        border-bottom: 1px solid {};
                    }}
                """.format(C('bg_1'), C('border')))

            # Statusbar
            if hasattr(self, '_statusbar_bar'):
                self._statusbar_bar.setStyleSheet("""
                    QFrame {{
                        background: {};
                        border-top: 1px solid {};
                    }}
                """.format(C('bg_1'), C('border')))

            # File badge
            self._apply_file_badge_style()
        except Exception:
            pass

    def _apply_file_badge_style(self):
        from ..theme import C

        if self.manager.dirty:
            border = C('warning')
            color = C('warning')
        else:
            border = C('border')
            color = C('text_2')

        self.file_badge.setStyleSheet("""
            background: {};
            border: 1px solid {};
            border-radius: 20px;
            padding: 5px 14px;
            color: {};
            font-size: 11.5px;
        """.format(C('bg_3'), border, color))
