"""Time boundary & formatting."""
from .exceptions import TimeRangeError


def create_time_boundaries(start_time: str, end_time: str):
    """Buat boundary string untuk filter MAGALI.

    MAGALI TIME: HH:MM:SS.ffff
    Filter: START <= TIME < END + 1s

    Karena format fixed-width, bisa pakai string comparison.

    Args:
        start_time: "HH:MM:SS"
        end_time:   "HH:MM:SS"

    Returns:
        (start_key, end_key) dalam format "HH:MM:SS.000000"
    """
    start_parts = start_time.split(':')
    end_parts = end_time.split(':')

    if len(start_parts) != 3:
        raise TimeRangeError(f"START_TIME tidak valid: {start_time}")
    if len(end_parts) != 3:
        raise TimeRangeError(f"END_TIME tidak valid: {end_time}")

    try:
        sh, sm, ss = map(int, start_parts)
        eh, em, es = map(int, end_parts)
    except ValueError as e:
        raise TimeRangeError(f"Format waktu tidak valid: {e}")

    if not (0 <= sh < 24 and 0 <= sm < 60 and 0 <= ss < 60):
        raise TimeRangeError(f"START_TIME di luar rentang 00:00:00-23:59:59: {start_time}")
    if not (0 <= eh < 24 and 0 <= em < 60 and 0 <= es < 60):
        raise TimeRangeError(f"END_TIME di luar rentang 00:00:00-23:59:59: {end_time}")

    start_total = sh * 3600 + sm * 60 + ss
    end_total = eh * 3600 + em * 60 + es + 1  # +1 detik

    start_key = "{:02d}:{:02d}:{:02d}.000000".format(
        start_total // 3600,
        (start_total % 3600) // 60,
        start_total % 60,
    )
    end_key = "{:02d}:{:02d}:{:02d}.000000".format(
        end_total // 3600,
        (end_total % 3600) // 60,
        end_total % 60,
    )

    return start_key, end_key


def normalize_irig_time(raw: str) -> str:
    """Rapikan jam dari file MAGALI; desimal koma (locale Indonesia) menjadi titik."""
    return raw.strip().replace(',', '.')


def track_midnight(day: int, prev_time: str, time_str: str) -> int:
    """Hari ke-berapa baris ini (0 = hari awal file), dari loncatan jam antar baris.

    Mundur >= 12 jam = ganti hari. Maju >= 12 jam membatalkannya, sehingga satu
    baris jam yang rusak tidak dianggap melewati tengah malam.
    """
    try:
        diff = int(time_str[:2]) - int(prev_time[:2])
    except ValueError:
        return day
    if diff <= -12:
        return day + 1
    if diff >= 12 and day > 0:
        return day - 1
    return day


def _to_seconds(time_str: str) -> int:
    try:
        h, m, s = map(int, time_str.split('.')[0].split(':'))
    except ValueError:
        return 0
    return h * 3600 + m * 60 + s


def timeline_seconds(time_str: str, first_time: str = '', last_time: str = '',
                     crosses_midnight: bool = False) -> int:
    """Posisi jam pada garis waktu file, dalam detik sejak 00:00 hari pertama.

    Untuk file yang melewati tengah malam, jam yang lebih dekat ke awal file
    masuk hari pertama dan sisanya hari kedua.
    """
    t = _to_seconds(time_str)
    if crosses_midnight:
        first, last = _to_seconds(first_time), _to_seconds(last_time)
        if last < first and t < (first + last) / 2:
            return t + 86400
    return t


def check_time_range(start: str, end: str, first_time: str = '',
                     last_time: str = '', crosses_midnight: bool = False):
    """Cek start lebih awal dari end pada garis waktu file. Return (ok, pesan)."""
    span = (first_time, last_time, crosses_midnight)
    if timeline_seconds(start, *span) < timeline_seconds(end, *span):
        return True, ''
    return False, "Start ({}) harus lebih awal dari End ({})".format(start, end)


def looks_like_midnight_range(start: str, end: str) -> bool:
    """True jika start > end masuk akal sebagai rentang lewat tengah malam (< 12 jam)."""
    diff = _to_seconds(start) - _to_seconds(end)
    return diff > 43200


def validate_time_format(time_str: str) -> bool:
    """Cek apakah string dalam format HH:MM:SS yang valid."""
    try:
        parts = time_str.split(':')
        if len(parts) != 3:
            return False
        h, m, s = map(int, parts)
        return 0 <= h < 24 and 0 <= m < 60 and 0 <= s < 60
    except (ValueError, AttributeError):
        return False
    

def adjust_time(time_str: str, delta_seconds: int) -> str:
    """Adjust 'HH:MM:SS.fff' atau 'HH:MM:SS' by delta seconds.

    Return: 'HH:MM:SS'
    """
    if not time_str:
        return time_str

    time_part = time_str.split('.')[0]
    parts = time_part.split(':')
    if len(parts) != 3:
        return time_str

    try:
        h, m, s = int(parts[0]), int(parts[1]), int(parts[2])
    except ValueError:
        return time_str

    total = h * 3600 + m * 60 + s + delta_seconds
    total = max(0, total % 86400)

    return "{:02d}:{:02d}:{:02d}".format(
        total // 3600,
        (total % 3600) // 60,
        total % 60,
    )