"""Analyze MAGALI file — count parameters, data rows, first/last time."""
from pathlib import Path
from typing import Callable, Dict, Optional

from .exceptions import ConversionCancelled
from .magali_reader import read_magali_header
from .time_cache import get_cached_metadata, set_cached_metadata
from .time_utils import normalize_irig_time, track_midnight


def analyze_magali_file(
    magali_file: Path,
    use_cache: Optional[bool] = None,
    cancel_check: Optional[Callable[[], bool]] = None,
) -> Dict:
    """Analyze MAGALI file.

    Return dict:
        {
            'param_count': int,
            'data_count': int,
            'first_time': str,   # 'HH:MM:SS.fff'
            'last_time': str,
            'crosses_midnight': bool,
        }

    Metadata di-cache berdasarkan (path, size, mtime) sehingga
    pemanggilan berikutnya untuk file yang sama langsung dari cache.
    """
    magali_file = Path(magali_file)

    if use_cache is None:
        try:
            from .settings import SettingsManager
            use_cache = bool(
                SettingsManager.instance().get('behavior.cache_time_metadata', True)
            )
        except Exception:
            use_cache = True

    if use_cache:
        cached = get_cached_metadata(magali_file)
        # Cache versi lama belum punya crosses_midnight -> scan ulang
        if cached and 'crosses_midnight' in cached:
            return cached

    # Param count dari header
    columns = read_magali_header(magali_file)
    param_count = max(0, len(columns) - 1)

    # Scan file — hitung baris + tangkap first/last time
    data_count = 0
    first_time = ''
    last_time = ''
    day = 0

    # errors='replace': satu byte non-UTF-8 tidak boleh menolak seluruh file
    with open(magali_file, 'r', encoding='utf-8', errors='replace',
              buffering=1024 * 1024) as f:
        # Skip 5 header lines
        for _ in range(5):
            f.readline()

        for line_idx, line in enumerate(f, 1):
            if cancel_check and line_idx % 20000 == 0:
                if cancel_check():
                    raise ConversionCancelled("Analysis cancelled")

            if not line.strip():
                continue
            sep_pos = line.find('|')
            if sep_pos < 0:
                continue
            time_str = normalize_irig_time(line[:sep_pos])
            if len(time_str) < 8:
                continue

            if not first_time:
                first_time = time_str
            elif time_str[:2] != last_time[:2]:
                day = track_midnight(day, last_time, time_str)
            last_time = time_str
            data_count += 1

    result = {
        'param_count': param_count,
        'data_count': data_count,
        'first_time': first_time,
        'last_time': last_time,
        'crosses_midnight': day > 0,
    }

    if use_cache:
        set_cached_metadata(magali_file, result)

    return result
