"""Parameter database loader."""
from pathlib import Path
from typing import Dict, List, Optional
from dataclasses import dataclass

from .exceptions import ParameterNotFoundError
from .text_io import read_text


@dataclass(frozen=True)
class Parameter:
    """Satu entri parameter."""
    id: str
    symbol: str
    number: str
    unit: str


class ParameterDB:
    """Database parameter dari file .art.

    Format file .art (CSV tanpa header):
        ID,SYMBOL,NUMBER,UNIT
        13010,DALH,13010,DEG
        13020,DARH,13020,DEG

    Duplikat ID → record pertama menang (backward compatible
    dengan converter VB.NET existing).
    """

    def __init__(self):
        self._lookup: Dict[str, Parameter] = {}
        self.source_file: Optional[Path] = None

    @classmethod
    def from_file(cls, parameter_file: Path) -> 'ParameterDB':
        """Load dari file .art."""
        db = cls()
        db.load(parameter_file)
        return db

    def load(self, parameter_file: Path):
        """Load parameter dari file .art (UTF-8, UTF-8 BOM, atau ANSI)."""
        parameter_file = Path(parameter_file)
        if not parameter_file.exists():
            raise FileNotFoundError(
                f"Parameter file tidak ditemukan: {parameter_file}"
            )

        self._lookup.clear()
        self.source_file = parameter_file

        text, _ = read_text(parameter_file)
        if text:
            for line in text.splitlines():
                line = line.strip()
                if not line:
                    continue

                parts = line.split(',')
                if len(parts) < 4:
                    continue

                param_id = parts[0].strip()
                if not param_id:
                    continue

                # Duplikat → record pertama menang
                if param_id in self._lookup:
                    continue

                self._lookup[param_id] = Parameter(
                    id=param_id,
                    symbol=parts[1].strip(),
                    number=parts[2].strip(),
                    unit=parts[3].strip(),
                )

    def get(self, parameter_id: str) -> Optional[Parameter]:
        """Cari parameter by ID. Return None jika tidak ada."""
        return self._lookup.get(parameter_id)

    def must_get(self, parameter_id: str) -> Parameter:
        """Cari parameter, raise kalau tidak ada."""
        param = self.get(parameter_id)
        if param is None:
            raise ParameterNotFoundError(
                f"Parameter tidak ditemukan di database: '{parameter_id}'"
            )
        return param

    def __len__(self) -> int:
        return len(self._lookup)

    def __contains__(self, parameter_id: str) -> bool:
        return parameter_id in self._lookup

    @property
    def all_parameters(self) -> List[Parameter]:
        """Semua parameter (read-only list)."""
        return list(self._lookup.values())