"""Reader header file MAGALI."""
from pathlib import Path
from typing import List

from .exceptions import InvalidMagaliFileError


def read_magali_header(magali_file: Path) -> List[str]:
    """Baca header parameter dari file MAGALI.

    Header ada di baris ke-4 (1-indexed), dipisah dengan '|'.
    Kolom pertama HARUS "TIME".

    Returns:
        List nama kolom (contoh: ['TIME', '13010', '13020', ...])

    Raises:
        InvalidMagaliFileError
    """
    magali_file = Path(magali_file)

    # Buffer baca bisa melewati header, jadi byte non-UTF-8 di badan file ikut ter-decode
    with open(magali_file, 'r', encoding='utf-8', errors='replace',
              buffering=64 * 1024) as f:
        lines = []
        for _ in range(4):
            line = f.readline()
            if not line:
                break
            lines.append(line)

    if len(lines) < 4:
        raise InvalidMagaliFileError(
            "File MAGALI kurang dari 4 baris (header tidak lengkap)."
        )

    header_line = lines[3].strip()
    columns = header_line.split('|')

    # Buang trailing empty dari delimiter "|" terakhir
    while columns and not columns[-1].strip():
        columns.pop()

    columns = [c.strip() for c in columns]

    if not columns:
        raise InvalidMagaliFileError("Header MAGALI kosong.")

    if columns[0].upper() != 'TIME':
        raise InvalidMagaliFileError(
            f"Kolom pertama MAGALI harus TIME, "
            f"tetapi ditemukan: '{columns[0]}'"
        )

    return columns