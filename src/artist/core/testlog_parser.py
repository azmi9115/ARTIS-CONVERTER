"""Parse TestLog CSV files — dengan header detection."""
import csv
import re
from pathlib import Path
from typing import List, Dict, Optional
from dataclasses import dataclass


# Pattern untuk validasi time: HH:MM atau HH:MM:SS
_TIME_PATTERN = re.compile(r'^\d{1,2}:\d{2}(:\d{2})?$')


def _is_valid_time(s: str) -> bool:
    """Cek apakah string dalam format HH:MM atau HH:MM:SS yang valid (00:00:00-23:59:59)."""
    text = s.strip() if s else ''
    if not _TIME_PATTERN.match(text):
        return False
    parts = text.split(':')
    try:
        h = int(parts[0])
        m = int(parts[1])
        sec = int(parts[2]) if len(parts) == 3 else 0
    except ValueError:
        return False
    return 0 <= h < 24 and 0 <= m < 60 and 0 <= sec < 60


@dataclass
class TestLogRow:
    """Satu baris TestLog."""
    index: int          # index 0-based
    start: str          # 'HH:MM:SS'
    end: str            # 'HH:MM:SS'
    description: str


def _detect_header(rows: List[List[str]]) -> Dict:
    """Deteksi apakah ada header + tentukan index kolom.

    Return dict:
        {
            'has_header': bool,
            'start_idx': int,
            'end_idx': int,
            'desc_idx': int,
            'skip_rows': int,
        }
    """
    result = {
        'has_header': False,
        'start_idx': 1,
        'end_idx': 2,
        'desc_idx': 3,
        'skip_rows': 0,
    }

    if not rows:
        return result

    first = [c.strip() if c else '' for c in rows[0]]
    header_lower = [c.lower() for c in first]

    # Cari kolom by name
    start_col = None
    end_col = None
    desc_col = None

    for idx, name in enumerate(header_lower):
        if 'start' in name and start_col is None:
            start_col = idx
        if 'end' in name and end_col is None:
            end_col = idx
        if 'desc' in name and desc_col is None:
            desc_col = idx

    # Kalau ketemu start & end kolom → ada header
    if start_col is not None and end_col is not None:
        result['has_header'] = True
        result['start_idx'] = start_col
        result['end_idx'] = end_col
        result['desc_idx'] = desc_col if desc_col is not None else end_col + 1
        result['skip_rows'] = 1
        return result

    # Header tidak ketemu, tapi kolom pertama numerik → ada "No" counter
    if first and first[0].isdigit() and len(first) >= 4:
        result['start_idx'] = 1
        result['end_idx'] = 2
        result['desc_idx'] = 3
        return result

    # Fallback: 3 kolom start, end, desc
    if len(first) >= 3 and _is_valid_time(first[0]):
        result['start_idx'] = 0
        result['end_idx'] = 1
        result['desc_idx'] = 2

    return result


def parse_testlog_csv(path) -> List[TestLogRow]:
    """Parse TestLog CSV dengan header detection otomatis.

    Format yang didukung:

    [A] Dengan header:
        No,Start Time,End Time,Description,Operations,Flight,Date
        1,03:06:40,03:09:50,Trim check & Flap,522/277,PK-XDT,04/09/2026

    [B] Tanpa header, dengan No counter:
        1,03:06:40,03:09:50,Trim check & Flap
        2,03:13:00,03:16:00,Engine Start

    [C] Tanpa header, tanpa No counter:
        03:06:40,03:09:50,Trim check & Flap
        03:13:00,03:16:00,Engine Start

    Args:
        path: Path ke file CSV

    Returns:
        List TestLogRow

    Raises:
        ValueError: kalau file kosong / tidak ada baris valid
    """
    path = Path(path)
    if not path.exists():
        raise ValueError("File tidak ditemukan: {}".format(path))

    # Baca semua baris
    try:
        with open(path, 'r', encoding='utf-8-sig', newline='') as f:
            reader = csv.reader(f)
            all_rows = [list(r) for r in reader]
    except UnicodeDecodeError:
        # Fallback untuk file dengan encoding lain
        with open(path, 'r', encoding='latin-1', newline='') as f:
            reader = csv.reader(f)
            all_rows = [list(r) for r in reader]

    if not all_rows:
        raise ValueError("File CSV kosong")

    # Deteksi struktur
    cfg = _detect_header(all_rows)

    start_idx = cfg['start_idx']
    end_idx = cfg['end_idx']
    desc_idx = cfg['desc_idx']
    skip = cfg['skip_rows']

    # Parse data rows
    rows: List[TestLogRow] = []
    min_cols = max(start_idx, end_idx, desc_idx) + 1

    for parts in all_rows[skip:]:
        # Trim
        parts = [p.strip() if p else '' for p in parts]

        # Skip baris kosong
        if not parts or all(not p for p in parts):
            continue

        # Skip kalau kolom kurang
        if len(parts) < min_cols:
            continue

        start = parts[start_idx]
        end = parts[end_idx]
        desc = parts[desc_idx]

        # Validasi format time
        if not _is_valid_time(start) or not _is_valid_time(end):
            continue

        # Normalize start/end ke HH:MM:SS
        start = _normalize_time(start)
        end = _normalize_time(end)

        rows.append(TestLogRow(
            index=len(rows),
            start=start,
            end=end,
            description=desc,
        ))

    if not rows:
        raise ValueError(
            "TestLog CSV kosong atau format tidak valid.\n"
            "Expected columns: Start Time, End Time, Description"
        )

    return rows


def _normalize_time(s: str) -> str:
    """Normalize HH:MM → HH:MM:SS."""
    s = s.strip()
    parts = s.split(':')
    if len(parts) == 2:
        return "{}:{}:00".format(parts[0].zfill(2), parts[1])
    if len(parts) == 3:
        return "{}:{}:{}".format(
            parts[0].zfill(2), parts[1].zfill(2), parts[2].zfill(2))
    return s


def rows_to_dicts(rows: List[TestLogRow]) -> List[Dict]:
    """Convert TestLogRow ke dict untuk serialization."""
    return [
        {
            'index': r.index,
            'start': r.start,
            'end': r.end,
            'description': r.description,
        }
        for r in rows
    ]