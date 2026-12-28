"""File tree widget — recursive scan folder operasi."""
from pathlib import Path
from typing import Optional, List
from PyQt5.QtWidgets import (
    QFrame, QVBoxLayout, QHBoxLayout, QPushButton, QLabel,
    QTreeWidget, QTreeWidgetItem, QFileDialog, QHeaderView,
    QAbstractItemView,
)
from PyQt5.QtCore import Qt, pyqtSignal
from PyQt5.QtGui import QColor

from ...core.scanner import scan_root_directory, MagaliFile, FocusFolder
from ...core.exceptions import DirectoryScanError
from ...utils.config import (
    get_last_root_folder,
    set_last_root_folder,
)

from ..theme import C


class FileTree(QFrame):

    file_selected = pyqtSignal(object)       # MagaliFile
    operation_selected = pyqtSignal(object)  # OperationFolder
    status_message = pyqtSignal(str, str)    # (type, message)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._operations = []
        self._root_path = None

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(8)

        # Toolbar
        toolbar = QHBoxLayout()
        toolbar.setSpacing(6)

        self.browse_btn = QPushButton("📂 Browse")
        self.browse_btn.setProperty('btnSmall', True)
        self.browse_btn.setCursor(Qt.PointingHandCursor)
        self.browse_btn.setToolTip("Pilih root folder operasi")
        self.browse_btn.clicked.connect(self._on_browse)
        toolbar.addWidget(self.browse_btn, 1)

        self.refresh_btn = QPushButton("↻  Scan Ulang")
        self.refresh_btn.setProperty('btnSmall', True)
        self.refresh_btn.setCursor(Qt.PointingHandCursor)
        self.refresh_btn.setToolTip("Scan ulang folder yang sama")
        self.refresh_btn.setEnabled(False)
        self.refresh_btn.clicked.connect(self._on_refresh)
        toolbar.addWidget(self.refresh_btn)

        layout.addLayout(toolbar)

        # Path label
        self.path_label = QLabel("Belum ada folder dipilih")
        self.path_label.setStyleSheet(
            "color: #5a6378; font-size: 10px; padding: 0 2px;"
        )
        self.path_label.setWordWrap(True)
        layout.addWidget(self.path_label)

        # Info label
        self.info_label = QLabel("")
        self.info_label.setStyleSheet(
            "color: #5a6378; font-size: 10px; padding: 0 2px;"
        )
        layout.addWidget(self.info_label)

        # Tree
        self.tree = QTreeWidget()
        self.tree.setHeaderHidden(True)
        self.tree.setIndentation(14)
        self.tree.setAnimated(False)

        # ----- HORIZONTAL SCROLL SETUP -----
        # Enable horizontal scrollbar saat konten lebar
        self.tree.setHorizontalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        self.tree.setHorizontalScrollMode(QAbstractItemView.ScrollPerPixel)
        self.tree.setVerticalScrollMode(QAbstractItemView.ScrollPerPixel)

        # Header: stretch off, resize ke contents
        header = self.tree.header()
        header.setStretchLastSection(False)
        header.setSectionResizeMode(0, QHeaderView.ResizeToContents)

        # Word wrap: matikan agar tiap item 1 baris (horiz scroll jalan)
        self.tree.setWordWrap(False)
        self.tree.setTextElideMode(Qt.ElideNone)

        self.tree.setStyleSheet("""
            QTreeWidget {
                background: #1c212b;
                border: 1px solid #2a3140;
                border-radius: 8px;
                outline: none;
                padding: 4px;
            }
            QTreeWidget::item {
                padding: 3px 4px;
                border: none;
                color: #8b95a8;
                font-size: 11.5px;
            }
            QTreeWidget::item:hover {
                background: #232936;
                color: #e8ecf3;
            }
            QTreeWidget::item:selected {
                background: #1e3a5f;
                color: #e8ecf3;
            }
        """)
        self.tree.itemClicked.connect(self._on_item_clicked)
        layout.addWidget(self.tree, 1)

    # ================================================================
    # AUTO-LOAD LAST FOLDER
    # ================================================================

    def autoload_last_folder(self):
        last = get_last_root_folder()
        if last:
            self.load_root(last)
            return True
        return False

    # ================================================================
    # TOOLBAR ACTIONS
    # ================================================================

    def _on_browse(self):
        start_dir = str(self._root_path) if self._root_path else str(Path.home())
        folder = QFileDialog.getExistingDirectory(
            self, "Pilih Root Folder Operasi", start_dir
        )
        if folder:
            self.load_root(folder)

    def _on_refresh(self):
        if self._root_path and self._root_path.exists():
            self.load_root(str(self._root_path))
            self.status_message.emit('info', 'Folder di-scan ulang')

    # ================================================================
    # LOAD ROOT
    # ================================================================

    def load_root(self, root_path):
        root_path = Path(root_path)
        if not root_path.exists():
            return

        self._root_path = root_path
        self.path_label.setText("📁 " + root_path.name)
        self.path_label.setToolTip(str(root_path))

        try:
            self._operations = scan_root_directory(root_path)
        except DirectoryScanError as e:
            self._operations = []
            self.status_message.emit('error', str(e))
            return

        self._rebuild_tree()

        n_ops = len(self._operations)
        n_files = sum(len(op.all_magali_files) for op in self._operations)

        self.info_label.setText(
            "{} operasi · {} file".format(n_ops, n_files)
        )

        self.refresh_btn.setEnabled(True)
        set_last_root_folder(str(root_path))

        self.status_message.emit(
            'success',
            "Ditemukan {} operasi, {} file MAGALI".format(n_ops, n_files)
        )

    # ================================================================
    # TREE BUILDING
    # ================================================================

    def _rebuild_tree(self):
        self.tree.clear()

        for op in self._operations:
            op_item = QTreeWidgetItem([op.name])
            op_item.setData(0, Qt.UserRole, ('operation', op))
            op_item.setExpanded(True)

            font = op_item.font(0)
            font.setBold(True)
            op_item.setFont(0, font)
            op_item.setForeground(0, QColor(C('text_1')))

            self._populate_operation(op_item, op)
            self.tree.addTopLevelItem(op_item)

        # Auto-resize kolom ke konten setelah render
        self.tree.header().resizeSections(QHeaderView.ResizeToContents)

    def _populate_operation(self, parent_item, op):
        """Populate tree untuk satu folder operasi.

        Struktur:
          OPSxxx_FNxxx_DDMMYYYY
          └─ 05 Export Data
             ├─ [direct .txt files]
             ├─ [semua subfolder kecuali Export Parameter List]
        """
        export_item = QTreeWidgetItem(["📁 05 Export Data"])
        export_item.setExpanded(True)
        export_item.setForeground(0, QColor(C('text_2')))
        parent_item.addChild(export_item)

        # Direct files di 05 Export Data
        for magali in op.direct_files:
            mf_item = QTreeWidgetItem(["📄 " + magali.name])
            mf_item.setData(0, Qt.UserRole, ('file', magali))
            mf_item.setToolTip(0, magali.name)
            if magali.rate == 128:
                mf_item.setForeground(0, QColor(C('rose_text')))
            export_item.addChild(mf_item)

        # Focus folders (semua subfolder kecuali yang di-exclude)
        for ff in op.focus_folders:
            best = self._find_best_file(ff.name, ff.magali_files)

            if best:
                label = "📁 {}  ·  {}".format(ff.name, self._short_name(best.name))
                tooltip = "Klik untuk auto-select:\n{}".format(best.name)
            else:
                label = "📁 {}  ·  (kosong)".format(ff.name)
                tooltip = "Tidak ada file .txt valid"

            ff_item = QTreeWidgetItem([label])
            ff_item.setData(0, Qt.UserRole, ('focus_folder', (ff, op)))
            ff_item.setExpanded(True)
            ff_item.setToolTip(0, tooltip)
            if best:
                ff_item.setForeground(0, QColor(C('text_1')))
            else:
                ff_item.setForeground(0, QColor(C('text_3')))

            for magali in ff.magali_files:
                mf_item = QTreeWidgetItem(["📄 " + magali.name])
                mf_item.setData(0, Qt.UserRole, ('file', magali))
                mf_item.setToolTip(0, magali.name)
                if magali.rate == 128:
                    mf_item.setForeground(0, QColor(C('rose_text')))
                ff_item.addChild(mf_item)

            export_item.addChild(ff_item)

    def _short_name(self, filename: str) -> str:
        """Ambil bagian singkat dari nama file untuk label."""
        base = filename.rsplit('.', 1)[0]
        parts = base.split('_')
        if len(parts) >= 2:
            return "_".join(parts[-2:])
        return base

    def _find_best_file(self, folder_name: str,
                        magali_files: List[MagaliFile]) -> Optional[MagaliFile]:
        """Cari file terbaik untuk auto-select berdasarkan nama folder.

        Rules (matching by prefix / substring):
          01 Flight Physic → Merge file, fallback _10
          02 Load          → _64
          03 Flutter       → _128
          lainnya          → file pertama
        """
        if not magali_files:
            return None

        name_lower = folder_name.lower()

        # Flight Physic
        if 'flight physic' in name_lower or folder_name.startswith('01'):
            merge_files = [f for f in magali_files
                           if 'merge' in f.name.lower()]
            if merge_files:
                return merge_files[0]
            rate_10 = [f for f in magali_files if f.rate == 10]
            if rate_10:
                return rate_10[0]
            return magali_files[0]

        # Load
        if 'load' in name_lower or folder_name.startswith('02'):
            rate_64 = [f for f in magali_files if f.rate == 64]
            return rate_64[0] if rate_64 else magali_files[0]

        # Flutter
        if 'flutter' in name_lower or folder_name.startswith('03'):
            rate_128 = [f for f in magali_files if f.rate == 128]
            return rate_128[0] if rate_128 else magali_files[0]

        # Default: file pertama
        return magali_files[0]

    # ================================================================
    # CLICK HANDLERS
    # ================================================================

    def _on_item_clicked(self, item, column):
        data = item.data(0, Qt.UserRole)
        if not data:
            return

        kind, payload = data

        if kind == 'file':
            self.file_selected.emit(payload)

        elif kind == 'operation':
            self.operation_selected.emit(payload)

        elif kind == 'focus_folder':
            ff, op = payload
            best = self._find_best_file(ff.name, ff.magali_files)
            if not best:
                self.status_message.emit(
                    'warning',
                    "Tidak ada file .txt valid di {}".format(ff.name))
                return

            self._highlight_child(item, best.name)
            self.file_selected.emit(best)

    def _highlight_child(self, parent_item, filename: str):
        """Cari & highlight child item berdasarkan filename."""
        for i in range(parent_item.childCount()):
            child = parent_item.child(i)
            child_data = child.data(0, Qt.UserRole)
            if child_data and child_data[0] == 'file':
                if child_data[1].name == filename:
                    self.tree.setCurrentItem(child)
                    self.tree.scrollToItem(child)
                    return

    def refresh_theme(self):
        """Re-render tree saat theme berubah."""
        if self._root_path:
            self._rebuild_tree()
