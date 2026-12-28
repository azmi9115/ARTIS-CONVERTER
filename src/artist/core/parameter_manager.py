"""Parameter DB manager — CRUD operations."""
from dataclasses import dataclass
from pathlib import Path
from typing import List, Dict, Optional, Tuple


@dataclass
class Parameter:
    """Satu entri parameter."""
    key: str
    symbol: str
    par_num: str
    unit: str

    def clone(self) -> 'Parameter':
        return Parameter(self.key, self.symbol, self.par_num, self.unit)


class ParameterManager:
    """Manager CRUD untuk parameter DB.

    Format file .art (CSV tanpa header):
        KEY,SYMBOL,PAR_NUM,UNIT
        13010,DALH,13010,DEG
    """

    def __init__(self):
        self._entries: List[Parameter] = []
        self.source_file: Optional[Path] = None
        self.dirty = False

    # ============================================================
    # PROPERTIES
    # ============================================================

    @property
    def entries(self) -> List[Parameter]:
        return self._entries

    @property
    def count(self) -> int:
        return len(self._entries)

    # ============================================================
    # LOAD / SAVE
    # ============================================================

    def load(self, path) -> None:
        """Load dari file .art/.csv."""
        path = Path(path)
        if not path.exists():
            raise FileNotFoundError("File tidak ditemukan: {}".format(path))

        entries = []
        with open(path, 'r', encoding='utf-8', buffering=64 * 1024) as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                parts = line.split(',')
                if len(parts) < 4:
                    continue
                key = parts[0].strip()
                if not key:
                    continue
                entries.append(Parameter(
                    key=key,
                    symbol=parts[1].strip(),
                    par_num=parts[2].strip(),
                    unit=parts[3].strip(),
                ))

        self._entries = entries
        self.source_file = path
        self.dirty = False

    def save(self, path=None) -> None:
        """Save ke file .art."""
        target = Path(path) if path else self.source_file
        if not target:
            raise ValueError("Tidak ada file tujuan")

        target.parent.mkdir(parents=True, exist_ok=True)

        with open(target, 'w', encoding='utf-8',
                  newline='\n', buffering=64 * 1024) as f:
            for p in self._entries:
                f.write("{},{},{},{}\n".format(
                    p.key, p.symbol, p.par_num, p.unit))

        self.source_file = target
        self.dirty = False

    # ============================================================
    # CRUD
    # ============================================================

    def add(self, param: Parameter) -> None:
        self._entries.append(param)
        self.dirty = True

    def update(self, index: int, param: Parameter) -> None:
        if 0 <= index < len(self._entries):
            self._entries[index] = param
            self.dirty = True

    def remove(self, index: int) -> Optional[Parameter]:
        if 0 <= index < len(self._entries):
            removed = self._entries.pop(index)
            self.dirty = True
            return removed
        return None

    def remove_many(self, indices: List[int]) -> int:
        """Hapus banyak sekaligus. Return jumlah yang dihapus."""
        count = 0
        for i in sorted(set(indices), reverse=True):
            if 0 <= i < len(self._entries):
                del self._entries[i]
                count += 1
        if count:
            self.dirty = True
        return count

    def replace_all(self, entries: List[Parameter]) -> None:
        """Ganti semua entries (untuk import)."""
        self._entries = list(entries)
        self.dirty = True

    # ============================================================
    # QUERY / ANALYTICS
    # ============================================================

    def get_duplicate_map(self) -> Dict[str, int]:
        """Return map: key → jumlah kemunculan (hanya yang > 1)."""
        dup: Dict[str, int] = {}
        for p in self._entries:
            k = p.key.strip()
            if not k:
                continue
            dup[k] = dup.get(k, 0) + 1
        return {k: v for k, v in dup.items() if v > 1}

    def get_unique_units(self) -> List[str]:
        units = set()
        for p in self._entries:
            u = p.unit.strip()
            if u:
                units.add(u)
        return sorted(units)

    def filter_entries(self, search: str = '', unit: str = 'all',
                       mode: str = 'all') -> List[Tuple[int, Parameter]]:
        """Return list of (original_index, Parameter) yang match filter."""
        dup_map = self.get_duplicate_map()
        result: List[Tuple[int, Parameter]] = []
        search_lower = (search or '').lower()

        for i, p in enumerate(self._entries):
            # Filter search
            if search_lower:
                haystack = "{}{}{}{}".format(
                    p.key, p.symbol, p.par_num, p.unit).lower()
                if search_lower not in haystack:
                    continue

            # Filter unit
            if unit != 'all' and p.unit.strip() != unit:
                continue

            # Filter mode
            if mode == 'duplicates':
                if p.key.strip() not in dup_map:
                    continue
            elif mode == 'empty':
                if p.unit.strip():
                    continue

            result.append((i, p))

        return result

    def sort_filtered(
        self,
        filtered: List[Tuple[int, Parameter]],
        column: str = 'index',
        ascending: bool = True,
    ) -> List[Tuple[int, Parameter]]:
        """Sort hasil filter."""
        reverse = not ascending
        if column == 'index':
            key_fn = lambda x: x[0]
        elif column == 'key':
            key_fn = lambda x: x[1].key.lower()
        elif column == 'symbol':
            key_fn = lambda x: x[1].symbol.lower()
        elif column == 'par_num':
            key_fn = lambda x: x[1].par_num.lower()
        elif column == 'unit':
            key_fn = lambda x: x[1].unit.lower()
        else:
            return filtered
        return sorted(filtered, key=key_fn, reverse=reverse)

    def get_stats(self) -> Dict[str, int]:
        """Statistik untuk stats bar."""
        dup_map = self.get_duplicate_map()
        total_dup_keys = len(dup_map)
        total_dup_entries = sum(dup_map.values())
        empty_unit = sum(1 for p in self._entries if not p.unit.strip())
        return {
            'total': len(self._entries),
            'units': len(self.get_unique_units()),
            'dup_keys': total_dup_keys,
            'dup_entries': total_dup_entries,
            'empty_unit': empty_unit,
        }

    # ============================================================
    # IMPORT / EXPORT
    # ============================================================

    def parse_csv(self, path) -> List[Parameter]:
        """Parse file CSV/.art tanpa mengubah state."""
        path = Path(path)
        entries: List[Parameter] = []
        encoding = 'utf-8-sig'

        try:
            with open(path, 'r', encoding=encoding) as f:
                lines = f.readlines()
        except UnicodeDecodeError:
            with open(path, 'r', encoding='latin-1') as f:
                lines = f.readlines()

        for line in lines:
            line = line.strip()
            if not line:
                continue
            parts = line.split(',')
            if len(parts) < 4:
                continue
            key = parts[0].strip()
            if not key:
                continue
            entries.append(Parameter(
                key=key,
                symbol=parts[1].strip(),
                par_num=parts[2].strip(),
                unit=parts[3].strip(),
            ))

        return entries

    def serialize_csv(self) -> str:
        lines = []
        for p in self._entries:
            lines.append("{},{},{},{}".format(
                p.key, p.symbol, p.par_num, p.unit))
        return '\n'.join(lines)