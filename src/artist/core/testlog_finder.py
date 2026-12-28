"""Finder untuk folder dan file TestLog."""
from pathlib import Path
from typing import List, Optional, Union
from dataclasses import dataclass

from .exceptions import TestLogNotFoundError


TESTLOG_FOLDER_NAME = "04 TestLog"


@dataclass
class TestLogFile:
    """File CSV di folder TestLog."""
    path: Path
    name: str
    size: int  # bytes


def find_testlog_folder(operation_folder: Path) -> Optional[Path]:
    """Cari folder '04 TestLog' di dalam folder operasi.

    Return None jika tidak ditemukan.
    """
    operation_folder = Path(operation_folder)

    # Coba beberapa variasi nama
    for name in [TESTLOG_FOLDER_NAME, "04 Testlog", "04_TestLog"]:
        candidate = operation_folder / name
        if candidate.exists() and candidate.is_dir():
            return candidate

    return None


def find_testlog_csvs(operation_folder: Path) -> List[TestLogFile]:
    """Cari semua file CSV di folder TestLog.

    Args:
        operation_folder: Folder operasi (OPSxxx_FNxxx_DDMMYYYY)

    Returns:
        List TestLogFile (terurut by name). Empty list jika tidak ada.
    """
    testlog_dir = find_testlog_folder(operation_folder)
    if testlog_dir is None:
        return []

    result = []
    try:
        for item in sorted(testlog_dir.iterdir()):
            if not item.is_file():
                continue
            if item.suffix.lower() not in ('.csv', '.txt'):
                continue

            try:
                size = item.stat().st_size
            except OSError:
                size = 0

            result.append(TestLogFile(
                path=item,
                name=item.name,
                size=size,
            ))
    except PermissionError:
        pass

    return result


def find_testlog_csv_strict(operation_folder: Path) -> TestLogFile:
    """Cari TestLog CSV, raise kalau tidak ditemukan.

    Raises:
        TestLogNotFoundError
    """
    files = find_testlog_csvs(operation_folder)
    if not files:
        raise TestLogNotFoundError(
            f"Tidak ada file CSV di folder '{TESTLOG_FOLDER_NAME}' di: "
            f"{operation_folder}"
        )
    return files[0]  # ambil yang pertama