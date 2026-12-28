"""Parse TestLog CSV files — dengan header detection."""
import csv
import io
import re
from dataclasses import dataclass, field, replace
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from .text_io import read_text


# Pattern untuk validasi time: HH:MM atau HH:MM:SS
_TIME_PATTERN = re.compile(r'^\d{1,2}:\d{2}(:\d{2})?$')
# Excel dengan format regional Indonesia menulis jam sebagai 09.05.00
_DOT_TIME_PATTERN = re.compile(r'^\d{1,2}\.\d{2}\.\d{2}$')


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
    start: str          # 'HH:MM:SS' (atau teks asli jika tidak terbaca)
    end: str            # 'HH:MM:SS' (atau teks asli jika tidak terbaca)
    description: str
    line_no: int = 0    # nomor baris di file, 0 = baris baru
    cells: Optional[List[str]] = field(default=None, repr=False, compare=False)

    @property
    def is_readable(self) -> bool:
        return _is_valid_time(self.start) and _is_valid_time(self.end)


DEFAULT_HEADER = ['No', 'Start Time', 'End Time', 'Description']


@dataclass
class TestLogDocument:
    """Isi lengkap file TestLog, supaya bisa ditulis ulang tanpa kehilangan data."""
    rows: List[TestLogRow] = field(default_factory=list)
    preamble: List[List[str]] = field(default_factory=list)   # baris di atas header
    header: List[str] = field(default_factory=lambda: list(DEFAULT_HEADER))
    start_idx: int = 1
    end_idx: int = 2
    desc_idx: int = 3
    delimiter: str = ','
    encoding: str = 'utf-8'

    def readable_rows(self) -> List[TestLogRow]:
        return [r for r in self.rows if r.is_readable]

    def unreadable_rows(self) -> List[TestLogRow]:
        """Baris berisi data yang start/end-nya tidak terbaca (catatan tidak dihitung)."""
        return [r for r in self.rows
                if not r.is_readable and (r.start or r.end or r.description)]

    def to_csv(self, rows: List[TestLogRow]) -> str:
        """Tulis rows dengan susunan kolom, header, dan pemisah file asal."""
        no_idx = next((i for i, name in enumerate(self.header)
                       if name.strip().lower() in ('no', 'no.', 'nomor', '#')), None)
        buf = io.StringIO()
        writer = csv.writer(buf, delimiter=self.delimiter)
        writer.writerows(self.preamble)
        writer.writerow(self.header)
        for i, row in enumerate(rows):
            cells = list(row.cells or [])
            cells += [''] * (len(self.header) - len(cells))
            cells[self.start_idx] = row.start
            cells[self.end_idx] = row.end
            cells[self.desc_idx] = row.description
            # Isi kolom No yang bukan angka adalah catatan, jangan ditimpa
            if no_idx is not None and (
                    not cells[no_idx].strip() or cells[no_idx].strip().isdigit()):
                cells[no_idx] = i + 1
            writer.writerow(cells)
        return buf.getvalue()

    def adopt(self, row: TestLogRow, source: 'TestLogDocument') -> TestLogRow:
        """Salin row dari dokumen lain; kolom tambahan dicocokkan lewat nama header."""
        own = {name.strip().lower(): i for i, name in enumerate(self.header) if name.strip()}
        cells = [''] * len(self.header)
        for name, value in zip(source.header, row.cells or []):
            idx = own.get(name.strip().lower())
            if idx is not None:
                cells[idx] = value
        return TestLogRow(index=0, start=row.start, end=row.end,
                          description=row.description, cells=cells)


def _find_header(cells: List[str]) -> Optional[Tuple[int, int, int]]:
    """Return (start, end, desc) jika cells adalah baris header, selain itu None."""
    names = [c.strip().lower() for c in cells]
    if any(_is_valid_time(_clean_time(c)) for c in cells):
        return None

    def find(word):
        return next((i for i, name in enumerate(names) if word in name), None)

    start, end, desc = find('start'), find('end'), find('desc')
    if start is None or end is None or start == end:
        return None
    return start, end, desc if desc is not None else end + 1


def _find_time_pair(cells: List[str]) -> Optional[int]:
    """Return index kolom pertama dari dua jam valid yang bersebelahan."""
    ok = [_is_valid_time(_clean_time(c)) for c in cells]
    return next((i for i in range(len(ok) - 1) if ok[i] and ok[i + 1]), None)


def _build_document(lines: List[Tuple[int, List[str]]]) -> Optional[TestLogDocument]:
    """Susun dokumen dari baris CSV; None jika strukturnya bukan TestLog."""
    for n, (_, cells) in enumerate(lines[:10]):
        found = _find_header(cells)
        if found:
            doc = TestLogDocument(header=list(cells))
            doc.start_idx, doc.end_idx, doc.desc_idx = found
            doc.preamble = [c for _, c in lines[:n]]
            data = lines[n + 1:]
            break
    else:
        # Tanpa header: posisi kolom diambil dari baris pertama yang punya dua jam
        pos = next((p for p in (_find_time_pair(c) for _, c in lines) if p is not None), None)
        if pos is None:
            return None
        first = next(n for n, (_, c) in enumerate(lines)
                     if any(_is_valid_time(_clean_time(x)) for x in c))
        doc = TestLogDocument(preamble=[c for _, c in lines[:first]])
        data = lines[first:]
        if pos == 0:        # tidak ada kolom No
            data = [(no, [''] + c) for no, c in data]
            pos = 1
        doc.start_idx, doc.end_idx, doc.desc_idx = pos, pos + 1, pos + 2
        doc.header = ['No'] + [''] * (pos - 1) + DEFAULT_HEADER[1:]

    width = max([len(doc.header), doc.desc_idx + 1, doc.end_idx + 1]
                + [len(c) for _, c in data])
    doc.header += [''] * (width - len(doc.header))
    for line_no, cells in data:
        cells = cells + [''] * (width - len(cells))
        doc.rows.append(TestLogRow(
            index=len(doc.rows),
            start=_clean_time(cells[doc.start_idx]),
            end=_clean_time(cells[doc.end_idx]),
            description=cells[doc.desc_idx].strip(),
            line_no=line_no,
            cells=cells,
        ))
    return doc


def read_testlog(path) -> TestLogDocument:
    """Baca TestLog CSV lengkap, termasuk baris yang jamnya tidak terbaca.

    Format yang didukung (pemisah koma, titik koma, atau tab):

    [A] Dengan header:
        No,Start Time,End Time,Description,Operations,Flight,Date
        1,03:06:40,03:09:50,Trim check & Flap,522/277,PK-XDT,04/09/2026

    [B] Tanpa header, dengan No counter:
        1,03:06:40,03:09:50,Trim check & Flap

    [C] Tanpa header, tanpa No counter:
        03:06:40,03:09:50,Trim check & Flap

    Raises:
        ValueError: kalau file kosong / bukan TestLog
    """
    path = Path(path)
    if not path.exists():
        raise ValueError("File tidak ditemukan: {}".format(path))

    text, encoding = read_text(path)
    if not text.strip():
        raise ValueError("File CSV kosong")

    for delimiter in ',;\t':
        reader = csv.reader(io.StringIO(text, newline=''), delimiter=delimiter)
        lines = [(reader.line_num, cells) for cells in reader
                 if any(c.strip() for c in cells)]
        doc = _build_document(lines)
        if doc:
            break
    if not doc or not doc.rows:
        raise ValueError(
            "TestLog CSV kosong atau format tidak valid.\n"
            "Expected columns: Start Time, End Time, Description"
        )
    doc.delimiter = delimiter
    doc.encoding = encoding
    return doc


def parse_testlog_csv(path) -> List[TestLogRow]:
    """Return hanya baris TestLog yang bisa dikonversi (start & end terbaca).

    Raises:
        ValueError: kalau file kosong / tidak ada baris valid
    """
    return convertible_rows(read_testlog(path))


def convertible_rows(doc: TestLogDocument) -> List[TestLogRow]:
    rows = [replace(r, index=i) for i, r in enumerate(doc.readable_rows())]
    if not rows:
        raise ValueError(
            "Tidak ada baris TestLog dengan Start/End Time yang valid (HH:MM:SS)")
    return rows


def _clean_time(s: str) -> str:
    """Return 'HH:MM:SS' jika jam terbaca (termasuk '9.05.00'), selain itu teks asli."""
    text = s.strip() if s else ''
    candidate = text.replace('.', ':') if _DOT_TIME_PATTERN.match(text) else text
    return _normalize_time(candidate) if _is_valid_time(candidate) else text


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