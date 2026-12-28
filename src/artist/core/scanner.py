"""Recursive scanner untuk struktur folder operasi."""
import re
from pathlib import Path
from typing import List, Optional
from dataclasses import dataclass, field

from .exceptions import DirectoryScanError


# Pattern nama folder operasi: OPSxxx_FNxxx_DDMMYYYY
_OPERATION_FOLDER_PATTERN = re.compile(
    r"^OPS\d+_FN\d+_\d{8}$",
    re.IGNORECASE,
)

TESTLOG_FOLDER_NAME = "04 TestLog"
EXPORT_DATA_FOLDER_NAME = "05 Export Data"

# File .txt pattern yang valid (MAGALI)
_MAGALI_FILE_PATTERN = re.compile(
    r"^OPS\d+_FN\d+_\d{8}(?:_[^_]+)*_(10|64|128)\.txt$",
    re.IGNORECASE,
)


@dataclass
class MagaliFile:
    """File MAGALI yang ditemukan."""
    path: Path
    rate: int

    @property
    def name(self) -> str:
        return self.path.name


@dataclass
class FocusFolder:
    """Folder di dalam 05 Export Data."""
    name: str
    path: Path
    magali_files: List[MagaliFile] = field(default_factory=list)

    @property
    def has_files(self) -> bool:
        return len(self.magali_files) > 0


@dataclass
class OperationFolder:
    """Satu folder operasi (OPSxxx_FNxxx_DDMMYYYY)."""
    name: str
    path: Path
    testlog_folder: Optional[Path] = None
    export_data_folder: Optional[Path] = None
    focus_folders: List[FocusFolder] = field(default_factory=list)
    direct_files: List[MagaliFile] = field(default_factory=list)

    @property
    def has_testlog(self) -> bool:
        return self.testlog_folder is not None and self.testlog_folder.exists()

    @property
    def all_magali_files(self) -> List[MagaliFile]:
        result = []
        for ff in self.focus_folders:
            result.extend(ff.magali_files)
        result.extend(self.direct_files)
        return result


def _detect_rate(filename: str) -> Optional[int]:
    """Deteksi rate dari nama file. Return None jika tidak valid."""
    match = _MAGALI_FILE_PATTERN.match(filename)
    if not match:
        return None
    return int(match.group(1))


def _is_excluded_folder(name: str) -> bool:
    """Cek apakah folder harus di-exclude dari tree.

    Exclude:
    - Folder "00 Export Parameter List"
    - Folder apapun yang mengandung "Export Parameter List"
    """
    return 'export parameter list' in name.lower()


def _scan_focus_folder(folder_path: Path, folder_name: str) -> FocusFolder:
    """Scan satu focus folder untuk file MAGALI (non-recursive)."""
    ff = FocusFolder(name=folder_name, path=folder_path)

    if not folder_path.exists() or not folder_path.is_dir():
        return ff

    try:
        for item in sorted(folder_path.iterdir()):
            if not item.is_file():
                continue
            if item.suffix.lower() != '.txt':
                continue

            rate = _detect_rate(item.name)
            if rate is not None:
                ff.magali_files.append(MagaliFile(path=item, rate=rate))
    except PermissionError:
        pass

    return ff


def _scan_direct_files(folder_path: Path) -> List[MagaliFile]:
    """Scan .txt files langsung di folder (tidak recursive)."""
    files = []
    if not folder_path.exists() or not folder_path.is_dir():
        return files

    try:
        for item in sorted(folder_path.iterdir()):
            if not item.is_file():
                continue
            if item.suffix.lower() != '.txt':
                continue
            rate = _detect_rate(item.name)
            if rate is not None:
                files.append(MagaliFile(path=item, rate=rate))
    except PermissionError:
        pass

    return files


def scan_operation_folder(operation_path: Path) -> OperationFolder:
    """Scan satu folder operasi."""
    operation_path = Path(operation_path)
    op = OperationFolder(name=operation_path.name, path=operation_path)

    # 04 TestLog (untuk auto-import, tidak ditampilkan)
    testlog = operation_path / TESTLOG_FOLDER_NAME
    if testlog.exists() and testlog.is_dir():
        op.testlog_folder = testlog

    # 05 Export Data
    export_data = operation_path / EXPORT_DATA_FOLDER_NAME
    if export_data.exists() and export_data.is_dir():
        op.export_data_folder = export_data

        # Scan SEMUA subfolder — kecuali yang di-exclude
        try:
            for item in sorted(export_data.iterdir()):
                if not item.is_dir():
                    continue

                # Skip "00 Export Parameter List" dkk
                if _is_excluded_folder(item.name):
                    continue

                ff = _scan_focus_folder(item, item.name)
                op.focus_folders.append(ff)
        except PermissionError:
            pass

        # Scan direct .txt files di 05 Export Data
        op.direct_files = _scan_direct_files(export_data)

    return op


def scan_root_directory(root_dir: Path) -> List[OperationFolder]:
    """Scan root directory untuk semua folder operasi."""
    root_dir = Path(root_dir)

    if not root_dir.exists():
        raise DirectoryScanError(f"Directory tidak ditemukan: {root_dir}")
    if not root_dir.is_dir():
        raise DirectoryScanError(f"Path bukan directory: {root_dir}")

    operations = []

    try:
        for item in sorted(root_dir.iterdir()):
            if not item.is_dir():
                continue
            if _OPERATION_FOLDER_PATTERN.match(item.name):
                operations.append(scan_operation_folder(item))
    except PermissionError as e:
        raise DirectoryScanError(f"Akses ditolak: {e}")

    return operations