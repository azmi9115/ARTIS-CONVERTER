"""TIMELOG writer — robust append CSV atau TXT."""
import csv
import logging
import os
from datetime import datetime
from pathlib import Path
from typing import Optional

logger = logging.getLogger(__name__)

TIMELOG_HEADER = [
    'Start Time', 'End Time', 'Description',
    'Output File', 'Rate', 'Aircraft',
    'Timestamp', 'Duration', 'Status',
]


def _file_ends_with_newline(path: Path) -> bool:
    """Cek apakah byte terakhir file adalah newline.

    Return True kalau:
      - File kosong (anggap sudah 'berakhir newline')
      - Byte terakhir = \\n atau \\r
    """
    try:
        with open(path, 'rb') as f:
            f.seek(0, os.SEEK_END)
            size = f.tell()
            if size == 0:
                return True
            f.seek(-1, os.SEEK_END)
            last_byte = f.read(1)
            return last_byte in (b'\n', b'\r')
    except OSError:
        return True


def append_timelog_entry(
    output_dir: Path,
    start_time: str,
    end_time: str,
    description: str,
    output_file: str,
    rate: int,
    aircraft: str,
    duration_sec: float = 0.0,
    status: str = 'OK',
    timelog_format: str = 'csv',
) -> Optional[Path]:
    """Append satu entry ke TIMELOG.csv atau TIMELOG.txt di output_dir.

    Jika file itu terkunci (mis. dibuka di Excel), entry ditulis ke TIMELOG_2.
    Return path yang ditulis, atau None jika keduanya gagal.

    - Append mode (tidak overwrite)
    - Auto-create header jika file baru
    - Robust terhadap file existing tanpa trailing newline
    - Tidak menambah blank line
    """
    fmt = 'txt' if (timelog_format or 'csv').lower() == 'txt' else 'csv'
    row_values = [
        start_time,
        end_time,
        description,
        output_file,
        rate,
        aircraft,
        datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
        "{:.2f}s".format(duration_sec),
        status,
    ]

    for name in ('TIMELOG', 'TIMELOG_2'):
        path = Path(output_dir) / '{}.{}'.format(name, fmt)
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            _append_row(path, row_values, fmt)
            return path
        except OSError as e:
            logger.warning("Gagal menulis %s: %s", path, e)
    return None


def _append_row(path: Path, row_values: list, fmt: str) -> None:
    is_new = (not path.exists()) or (path.stat().st_size == 0)
    needs_newline = not is_new and not _file_ends_with_newline(path)

    with open(path, 'a', encoding='utf-8', newline='\n' if fmt == 'txt' else '') as f:
        # File existing mungkin tidak berakhir newline (mis. crash di tengah write)
        if needs_newline:
            f.write('\n')
        if fmt == 'txt':
            if is_new:
                f.write("\t".join(TIMELOG_HEADER) + "\n")
            f.write("\t".join(str(v) for v in row_values) + "\n")
        else:
            writer = csv.writer(f, quoting=csv.QUOTE_MINIMAL)
            if is_new:
                writer.writerow(TIMELOG_HEADER)
            writer.writerow(row_values)
