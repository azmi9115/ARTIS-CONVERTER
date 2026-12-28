"""Cache metadata file MAGALI — hindari re-scan."""
import json
from pathlib import Path
from typing import Dict, Optional

from .paths import CONFIG_DIR


CACHE_FILE = CONFIG_DIR / 'time_cache.json'
MAX_ENTRIES = 500

_mem_cache: Optional[Dict] = None


def _get_max_entries() -> int:
    try:
        from .settings import SettingsManager
        val = int(SettingsManager.instance().get('behavior.cache_max_entries', MAX_ENTRIES))
        return max(50, val)
    except Exception:
        return MAX_ENTRIES


def _make_key(path: Path) -> str:
    """Cache key dari path + size + mtime."""
    try:
        stat = path.stat()
        return "{}|{}|{}".format(
            str(path.resolve()), stat.st_size, int(stat.st_mtime)
        )
    except OSError:
        return ''


def _load() -> Dict:
    global _mem_cache
    if _mem_cache is not None:
        return _mem_cache

    if not CACHE_FILE.exists():
        _mem_cache = {}
        return _mem_cache
    try:
        with open(CACHE_FILE, 'r', encoding='utf-8') as f:
            data = json.load(f)
            _mem_cache = data if isinstance(data, dict) else {}
    except (json.JSONDecodeError, OSError):
        _mem_cache = {}
    return _mem_cache


def _save(cache: Dict):
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    try:
        with open(CACHE_FILE, 'w', encoding='utf-8') as f:
            json.dump(cache, f, indent=2)
    except OSError:
        pass


def get_cached_metadata(path: Path) -> Optional[Dict]:
    """Ambil metadata dari cache. None kalau tidak ada."""
    key = _make_key(path)
    if not key:
        return None
    entry = _load().get(key)
    return dict(entry) if isinstance(entry, dict) else None


def set_cached_metadata(path: Path, metadata: Dict):
    """Simpan metadata ke cache."""
    key = _make_key(path)
    if not key:
        return
    cache = _load()
    cache[key] = dict(metadata)

    # Cap entries sesuai setting
    max_entries = _get_max_entries()
    if len(cache) > max_entries:
        overflow = len(cache) - max_entries + min(100, max_entries // 5)
        for k in list(cache.keys())[:overflow]:
            del cache[k]

    _save(cache)


def clear_cache():
    """Hapus seluruh cache."""
    global _mem_cache
    _mem_cache = None
    if CACHE_FILE.exists():
        try:
            CACHE_FILE.unlink()
        except OSError:
            pass
