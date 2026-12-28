"""File cache untuk menyimpan path output convert."""
from collections import OrderedDict
from pathlib import Path


class FileCache:
    _instance = None

    def __init__(self, max_size: int = 500):
        self._cache = OrderedDict()
        self.max_size = max_size

    @classmethod
    def instance(cls) -> 'FileCache':
        if cls._instance is None:
            cls._instance = cls()
        return cls._instance

    def add(self, path: Path):
        """Simpan path ke cache (berdasarkan nama file)."""
        p = Path(path).absolute()
        self._cache[str(p.name)] = str(p)
        # Pindahkan ke urutan paling akhir (baru)
        self._cache.move_to_end(str(p.name))
        # Hapus item terlama jika melebihi batas
        if len(self._cache) > self.max_size:
            self._cache.popitem(last=False)

    def get(self, filename: str) -> str:
        """Ambil path lengkap berdasarkan nama file."""
        path = self._cache.get(filename)
        if path and Path(path).exists():
            return path
        return None