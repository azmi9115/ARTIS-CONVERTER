"""TIMELOG writer — robust append CSV atau TXT."""
import csv
import os
from datetime import datetime
from pathlib import Path
from typing import Optional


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

    - Append mode (tidak overwrite)
    - Auto-create header jika file baru
    - Robust terhadap file existing tanpa trailing newline
    - Tidak menambah blank line
    """
    try:
        output_dir = Path(output_dir)
        output_dir.mkdir(parents=True, exist_ok=True)

        fmt = (timelog_format or 'csv').lower()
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

        if fmt == 'txt':
            timelog_path = output_dir / 'TIMELOG.txt'
            is_new = (not timelog_path.exists()) or (timelog_path.stat().st_size == 0)

            if not is_new and not _file_ends_with_newline(timelog_path):
                with open(timelog_path, 'a', encoding='utf-8', newline='\n') as f:
                    f.write('\n')

            with open(timelog_path, 'a', encoding='utf-8', newline='\n') as f:
                if is_new:
                    f.write("\t".join(TIMELOG_HEADER) + "\n")
                f.write("\t".join(str(v) for v in row_values) + "\n")
            return timelog_path

        timelog_path = output_dir / 'TIMELOG.csv'

        # Cek apakah file baru / kosong
        is_new = (not timelog_path.exists()) or (timelog_path.stat().st_size == 0)

        # Pastikan newline di akhir sebelum append (kalau file existing
        # tidak berakhir newline — mis. crash di tengah write)
        if not is_new and not _file_ends_with_newline(timelog_path):
            with open(timelog_path, 'a', encoding='utf-8', newline='') as f:
                f.write('\n')

        with open(timelog_path, 'a', encoding='utf-8', newline='') as f:
            writer = csv.writer(f, quoting=csv.QUOTE_MINIMAL)
            if is_new:
                writer.writerow(TIMELOG_HEADER)
            writer.writerow(row_values)

        return timelog_path
    except (OSError, Exception) as e:
        print("TIMELOG append error:", e)
        return None
