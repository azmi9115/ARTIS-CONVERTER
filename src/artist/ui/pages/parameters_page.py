"""Parameters Page — CRUD untuk parameter DB."""
from pathlib import Path
from PyQt5.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QFrame, QLabel,
    QPushButton, QFileDialog, QMessageBox, QApplication,
)
from PyQt5.QtCore import Qt, pyqtSignal

from ...core.parameter_manager import ParameterManager, Parameter
from ...core.paths import USER_PARAMETERS_DIR
from ...utils.config import load_config, save_config
from ..widgets.parameter_table import ParameterTable
from ..widgets.parameter_modal import ParameterModal


class ParametersPage(QWidget):

    event_log = pyqtSignal(str, str, str)   # (type, icon, text)
    toast = pyqtSignal(str, str)            # (type, message)
    db_saved = pyqtSignal(str)              # full path file .art yang disimpan

    def __init__(self, parent=None):
        super().__init__(parent)

        self.manager = ParameterManager()
        self._search = ''
        self._unit_filter = 'all'
        self._mode_filter = 'all'

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        # ---- Sub-header ----
        layout.addWidget(self._build_subheader())

        # ---- Table ----
        self.table = ParameterTable()
        self.table.add_requested.connect(self._on_add)
        self.table.edit_requested.connect(self._on_edit)
        self.table.delete_requested.connect(self._on_delete)
        self.table.bulk_delete_requested.connect(self._on_bulk_delete)
        self.table.bulk_change_unit_requested.connect(self._on_bulk_change_unit)
        self.table.search_changed.connect(self._on_search)
        self.table.unit_filter_changed.connect(self._on_unit_filter)
        self.table.mode_filter_changed.connect(self._on_mode_filter)
        # Enable keyboard focus untuk Ctrl+A
        self.setFocusPolicy(Qt.StrongFocus)
        self.table.sort_changed.connect(lambda _: self._refresh())
        layout.addWidget(self.table, 1)

        # ---- Status bar ----
        layout.addWidget(self._build_statusbar())

        # ---- Load default ----
        self._load_default()

    # ============================================================
    # UI BUILD
    # ============================================================

    def _build_subheader(self) -> QFrame:
        from ..theme import C

        bar = QFrame()
        bar.setFixedHeight(48)
        self._subheader_bar = bar

        h = QHBoxLayout(bar)
        h.setContentsMargins(20, 0, 20, 0)
        h.setSpacing(12)

        # ---- Buttons di kiri ----
        self.open_btn = QPushButton("📂  Open")
        self.open_btn.setProperty('btnSmall', True)
        self.open_btn.setCursor(Qt.PointingHandCursor)
        self.open_btn.clicked.connect(self._on_open)
        h.addWidget(self.open_btn)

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

        self.import_btn = QPushButton("📥  Import")
        self.import_btn.setProperty('btnSmall', True)
        self.import_btn.setCursor(Qt.PointingHandCursor)
        self.import_btn.clicked.connect(self._on_import)
        h.addWidget(self.import_btn)

        h.addStretch()

        # ---- Badge di kanan ----
        self.file_badge = QLabel("Parameter1.art · 0 entries")
        h.addWidget(self.file_badge)

        self._apply_subheader_style()
        return bar

    def _apply_subheader_style(self):
        from ..theme import C

        self._subheader_bar.setStyleSheet("""
            QFrame {{
                background: {};
                border-bottom: 1px solid {};
            }}
        """.format(C('bg_1'), C('border')))

        self._apply_badge_style()

    def _apply_badge_style(self):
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

    def _build_statusbar(self) -> QFrame:
        bar = QFrame()
        bar.setFixedHeight(26)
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

        self.status_file = QLabel("—")
        self.status_file.setStyleSheet(
            "color: #e8ecf3; font-size: 11px; background: transparent;")
        h.addWidget(self.status_file)

        sep2 = QLabel("|")
        sep2.setStyleSheet("color: #2a3140; background: transparent;")
        h.addWidget(sep2)

        self.status_info = QLabel("—")
        self.status_info.setStyleSheet(
            "color: #8b95a8; font-size: 11px; background: transparent;")
        h.addWidget(self.status_info)

        h.addStretch()
        return bar

    # ============================================================
    # INITIAL LOAD
    # ============================================================

    def _load_default(self):
        """Load Parameter1.art dari user folder (atau bundle)."""
        config = load_config()
        last_file = config.get('last_parameter_file', '')

        # Coba load file terakhir
        if last_file:
            p = Path(last_file)
            if p.exists():
                try:
                    self.manager.load(p)
                    self._refresh()
                    return
                except Exception:
                    pass

        # Fallback ke Parameter1.art di user folder
        default_path = USER_PARAMETERS_DIR / 'Parameter1.art'
        if default_path.exists():
            try:
                self.manager.load(default_path)
                config['last_parameter_file'] = str(default_path)
                save_config(config)
            except Exception as e:
                self.event_log.emit('error', '❌',
                    "Gagal load default: {}".format(e))
                return

        self._refresh()

    # ============================================================
    # REFRESH / RENDER
    # ============================================================

    def _refresh(self):
        """Re-filter + re-render table."""
        # Filter
        filtered = self.manager.filter_entries(
            search=self._search,
            unit=self._unit_filter,
            mode=self._mode_filter,
        )

        # Sort
        sort_col, sort_asc = self.table.get_sort_state()
        filtered = self.manager.sort_filtered(filtered, sort_col, sort_asc)

        # Stats
        stats = self.manager.get_stats()
        stats['dup_map'] = self.manager.get_duplicate_map()

        # Populate table
        self.table.populate(filtered, stats,
                            self.manager.get_unique_units())

        # Update header badge
        fname = self.manager.source_file.name if self.manager.source_file else '—'
        self.file_badge.setText("{} · {} entries".format(
            fname, self.manager.count))

        # Dirty indicator
        self._apply_badge_style()

        # Save button
        self.save_btn.setEnabled(self.manager.dirty)

        # Status
        visible = len(filtered)
        total = self.manager.count
        self.status_file.setText(fname)
        self.status_info.setText(
            "Menampilkan {} dari {} entri".format(visible, total))
        if self.manager.dirty:
            self.status_text.setText("Ada perubahan belum disimpan")
            self.status_dot.setStyleSheet(
                "color: #f59e0b; font-size: 10px; background: transparent;")
        else:
            self.status_text.setText("Ready")
            self.status_dot.setStyleSheet(
                "color: #10b981; font-size: 10px; background: transparent;")

    # ============================================================
    # FILTER HANDLERS
    # ============================================================

    def _on_search(self, text):
        self._search = text
        self._refresh()

    def _on_unit_filter(self, unit):
        self._unit_filter = unit
        self._refresh()

    def _on_mode_filter(self, mode):
        self._mode_filter = mode
        self._refresh()

    # ============================================================
    # CRUD HANDLERS
    # ============================================================

    def _on_add(self):
        existing = {p.key for p in self.manager.entries}
        modal = ParameterModal(
            parent=self, title="Tambah Parameter",
            existing_keys=existing)
        if modal.exec_() == modal.Accepted:
            param = modal.get_parameter()
            if param:
                self.manager.add(param)
                self.event_log.emit('success', '✓',
                    "Ditambahkan: <b>{}</b>".format(param.key))
                self.toast.emit('success',
                    "Ditambahkan: {}".format(param.key))

                # Auto-sort by key ascending
                self.table.set_sort_state('key', ascending=True)
                self._refresh()

                # Auto-select new param
                self.table.select_parameter_by_ref(param)

    def _on_edit(self, orig_idx):
        if not (0 <= orig_idx < len(self.manager.entries)):
            return
        old = self.manager.entries[orig_idx]
        existing = {p.key for p in self.manager.entries}
        existing.discard(old.key)

        modal = ParameterModal(
            parent=self, parameter=old,
            title="Edit Parameter", existing_keys=existing)
        if modal.exec_() == modal.Accepted:
            new_param = modal.get_parameter()
            if new_param:
                self.manager.update(orig_idx, new_param)
                self.event_log.emit('success', '✓',
                    "Diperbarui: <b>{}</b>".format(new_param.key))
                self.toast.emit('success',
                    "Diperbarui: {}".format(new_param.key))

                # Auto-sort by key ascending
                self.table.set_sort_state('key', ascending=True)
                self._refresh()

                # Auto-select edited param
                self.table.select_parameter_by_ref(new_param)

    def _on_delete(self, orig_idx):
        if not (0 <= orig_idx < len(self.manager.entries)):
            return
        p = self.manager.entries[orig_idx]

        reply = QMessageBox.question(
            self, "Hapus Parameter",
            "Hapus parameter berikut?\n\n"
            "Key: {}\nSymbol: {}\nPar Num: {}\nUnit: {}".format(
                p.key, p.symbol, p.par_num, p.unit),
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No,
        )
        if reply == QMessageBox.Yes:
            self.manager.remove(orig_idx)
            self.table.clear_selection()
            self.event_log.emit('success', '✓',
                "Dihapus: <b>{}</b>".format(p.key))
            self.toast.emit('success', "Dihapus: {}".format(p.key))
            self._refresh()

    def _on_bulk_delete(self, indexes):
        if not indexes:
            return
        reply = QMessageBox.question(
            self, "Hapus {} Entri".format(len(indexes)),
            "Yakin ingin menghapus {} parameter terpilih?".format(len(indexes)),
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No,
        )
        if reply == QMessageBox.Yes:
            n = self.manager.remove_many(indexes)
            self.table.clear_selection()
            self.event_log.emit('success', '✓',
                "<b>{}</b> parameter dihapus".format(n))
            self.toast.emit('success', "{} dihapus".format(n))
            self._refresh()

    def _on_bulk_change_unit(self, indexes):
        if not indexes:
            return
        from PyQt5.QtWidgets import QInputDialog
        units = self.manager.get_unique_units()
        hint = ", ".join(units[:8])
        if len(units) > 8:
            hint += ", ..."

        new_unit, ok = QInputDialog.getText(
            self, "Ubah Unit",
            "Ubah unit untuk {} entri terpilih.\n\n"
            "Unit yang tersedia: {}\n\nMasukkan unit baru:".format(
                len(indexes), hint),
        )
        if not ok:
            return
        new_unit = new_unit.strip()
        for idx in indexes:
            if 0 <= idx < len(self.manager.entries):
                self.manager.entries[idx].unit = new_unit
        self.manager.dirty = True
        self.event_log.emit('success', '✓',
            "<b>{}</b> entri diubah ke '{}'".format(len(indexes), new_unit))
        self.toast.emit('success',
            "{} entri diubah".format(len(indexes)))
        self._refresh()

    # ============================================================
    # FILE HANDLERS
    # ============================================================

    def _on_open(self):
        start_dir = str(USER_PARAMETERS_DIR)
        if self.manager.source_file:
            start_dir = str(self.manager.source_file.parent)

        filename, _ = QFileDialog.getOpenFileName(
            self, "Open Parameter File", start_dir,
            "Parameter Files (*.art *.csv);;All Files (*)",
        )
        if not filename:
            return

        if self.manager.dirty:
            reply = QMessageBox.question(
                self, "Unsaved Changes",
                "Ada perubahan belum disimpan. Lanjutkan tanpa save?",
                QMessageBox.Yes | QMessageBox.No,
                QMessageBox.No,
            )
            if reply != QMessageBox.Yes:
                return

        try:
            self.manager.load(filename)
            self._search = ''
            self._unit_filter = 'all'
            self._mode_filter = 'all'
            self.table.search_input.clear()
            self.table.unit_filter.setCurrentIndex(0)
            self.table.mode_filter.setCurrentIndex(0)
            self.table.clear_selection()

            # Simpan config
            config = load_config()
            config['last_parameter_file'] = str(filename)
            save_config(config)

            self._refresh()
            self.event_log.emit('success', '✓',
                "Loaded: <b>{}</b> · {} entries".format(
                    Path(filename).name, self.manager.count))
            self.toast.emit('success',
                "Loaded: {}".format(Path(filename).name))
        except Exception as e:
            self.event_log.emit('error', '❌',
                "Gagal load: {}".format(e))
            self.toast.emit('error', "Gagal load file")

    def _on_save(self):
        if not self.manager.dirty:
            return
        if not self.manager.source_file:
            return self._on_save_as()
        try:
            self.manager.save()
            self.db_saved.emit(str(self.manager.source_file))
            self.event_log.emit('success', '✓',
                "Saved: <b>{}</b>".format(self.manager.source_file.name))
            self.toast.emit('success',
                "Saved: {}".format(self.manager.source_file.name))
            self._refresh()
        except Exception as e:
            self.event_log.emit('error', '❌',
                "Gagal save: {}".format(e))
            self.toast.emit('error', "Gagal save")

    def _on_save_as(self):
        start_dir = str(USER_PARAMETERS_DIR)
        filename, _ = QFileDialog.getSaveFileName(
            self, "Save Parameter File", start_dir,
            "Parameter Files (*.art);;CSV Files (*.csv)",
        )
        if not filename:
            return
        try:
            self.manager.save(filename)
            self.db_saved.emit(str(filename))
            config = load_config()
            config['last_parameter_file'] = str(filename)
            save_config(config)
            self._refresh()
            self.toast.emit('success',
                "Saved as: {}".format(Path(filename).name))
        except Exception as e:
            self.toast.emit('error', "Gagal save: {}".format(e))

    def _on_export(self):
        if self.manager.count == 0:
            self.toast.emit('warning', 'Tidak ada data untuk export')
            return

        default_name = (self.manager.source_file.stem
                        if self.manager.source_file else 'parameters')
        from datetime import datetime
        default_name += '_export_{}.csv'.format(
            datetime.now().strftime('%Y%m%d_%H%M%S'))

        start_dir = str(USER_PARAMETERS_DIR)
        filename, _ = QFileDialog.getSaveFileName(
            self, "Export Parameter", str(Path(start_dir) / default_name),
            "CSV Files (*.csv)",
        )
        if not filename:
            return

        try:
            content = self.manager.serialize_csv()
            with open(filename, 'w', encoding='utf-8', newline='') as f:
                f.write(content)
            self.event_log.emit('success', '✓',
                "Exported {} entries → <b>{}</b>".format(
                    self.manager.count, Path(filename).name))
            self.toast.emit('success',
                "Exported: {}".format(Path(filename).name))
        except Exception as e:
            self.toast.emit('error', "Export gagal: {}".format(e))

    def _on_import(self):
        start_dir = str(USER_PARAMETERS_DIR)
        filename, _ = QFileDialog.getOpenFileName(
            self, "Import Parameter", start_dir,
            "Parameter Files (*.art *.csv);;All Files (*)",
        )
        if not filename:
            return

        try:
            new_entries = self.manager.parse_csv(filename)
        except Exception as e:
            self.toast.emit('error', "Gagal baca: {}".format(e))
            return

        if not new_entries:
            self.toast.emit('warning', 'File kosong / format invalid')
            return

        reply = QMessageBox.question(
            self, "Import Parameter",
            "File berisi {} entries.\n\n"
            "Pilih:\n"
            "• Yes = GANTI semua data saat ini\n"
            "• No  = Cancel".format(len(new_entries)),
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.Yes,
        )
        if reply != QMessageBox.Yes:
            return

        self.manager.replace_all(new_entries)
        self.table.clear_selection()
        self._refresh()
        self.event_log.emit('success', '✓',
            "Imported {} entries dari <b>{}</b>".format(
                len(new_entries), Path(filename).name))
        self.toast.emit('success',
            "Imported: {} entries".format(len(new_entries)))

    def has_unsaved_changes(self) -> bool:
        return self.manager.dirty

    def prompt_save_if_dirty(self) -> bool:
        """Tampilkan prompt Save/Discard/Cancel jika ada perubahan.

        Returns:
            True  → boleh lanjut (save sukses, atau user pilih Discard)
            False → user pilih Cancel (jangan lanjut)
        """
        if not self.manager.dirty:
            return True

        reply = QMessageBox.question(
            self,
            "Perubahan Belum Disimpan",
            "Ada perubahan pada Parameter DB yang belum disimpan.\n\n"
            "Simpan sebelum pindah halaman?",
            QMessageBox.Save | QMessageBox.Discard | QMessageBox.Cancel,
            QMessageBox.Save,
        )

        if reply == QMessageBox.Save:
            self._on_save()
            # Cek lagi — kalau user cancel Save As dialog, tetap dirty
            return not self.manager.dirty

        if reply == QMessageBox.Discard:
            return True

        return False  # Cancel


    def keyPressEvent(self, event):
        """Ctrl+A → select all visible."""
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
            self._apply_subheader_style()
        except Exception:
            pass
