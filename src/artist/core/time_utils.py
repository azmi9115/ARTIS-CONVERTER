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