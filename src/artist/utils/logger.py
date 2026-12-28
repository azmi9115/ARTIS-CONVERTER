"""Setup logging aplikasi + log retention cleanup."""
import logging
import sys
from datetime import datetime, timedelta
from typing import Optional

from ..core.paths import LOGS_DIR


def _resolve_level(level_value) -> int:
    if isinstance(level_value, int):
        return level_value
    if isinstance(level_value, str):
        return getattr(logging, level_value.upper(), logging.INFO)
    return logging.INFO


def cleanup_old_logs(retention_days: int = 30) -> int:
    """Hapus file artist_YYYYMMDD.log yang lebih tua dari retention_days."""
    if retention_days <= 0 or not LOGS_DIR.exists():
        return 0

    cutoff = datetime.now() - timedelta(days=retention_days)
    removed = 0
    for log_path in LOGS_DIR.glob("artist_*.log"):
        stem = log_path.stem  # artist_YYYYMMDD
        date_part = stem[len("artist_"):]
        try:
            file_dt = datetime.strptime(date_part, "%Y%m%d")
        except ValueError:
            continue
        if file_dt < cutoff:
            try:
                log_path.unlink()
                removed += 1
            except OSError:
                pass
    return removed


def apply_log_level(level_value):
    """Update log level root logger dan semua handler secara live."""
    resolved = _resolve_level(level_value)
    root = logging.getLogger()
    root.setLevel(resolved)
    for handler in root.handlers:
        handler.setLevel(resolved)


def setup_logging(level: Optional[int] = None, retention_days: Optional[int] = None):
    """Setup logging ke file + console sesuai konfigurasi SettingsManager."""
    if level is None or retention_days is None:
        try:
            from ..core.settings import SettingsManager
            mgr = SettingsManager.instance()
            if level is None:
                level = _resolve_level(mgr.get('advanced.log_level', 'INFO'))
            if retention_days is None:
                retention_days = int(mgr.get('advanced.log_retention_days', 30))
        except Exception:
            if level is None:
                level = logging.INFO
            if retention_days is None:
                retention_days = 30
    else:
        level = _resolve_level(level)

    LOGS_DIR.mkdir(parents=True, exist_ok=True)
    cleanup_old_logs(retention_days)

    log_file = LOGS_DIR / "artist_{}.log".format(
        datetime.now().strftime("%Y%m%d")
    )

    # Format
    fmt = '%(asctime)s [%(levelname)-7s] %(name)s: %(message)s'
    datefmt = '%Y-%m-%d %H:%M:%S'

    # Console handler
    console = logging.StreamHandler(sys.stdout)
    console.setFormatter(logging.Formatter(fmt, datefmt))
    console.setLevel(level)

    # File handler
    file_handler = logging.FileHandler(log_file, encoding='utf-8')
    file_handler.setFormatter(logging.Formatter(fmt, datefmt))
    file_handler.setLevel(level)

    # Root logger
    root = logging.getLogger()
    root.setLevel(level)
    root.handlers.clear()
    root.addHandler(console)
    root.addHandler(file_handler)

    return log_file
