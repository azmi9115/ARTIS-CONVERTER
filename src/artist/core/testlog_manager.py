"""TestLog manager — CRUD operations untuk TestLog CSV."""
from dataclasses import dataclass, field
from pathlib import Path
from typing import List, Optional, Dict, Tuple

from .testlog_parser import TestLogRow, parse_testlog_csv, _is_valid_time
from .time_utils import looks_like_midnight_range


@dataclass
class ValidationIssue:
    """Satu masalah pada TestLog."""
    row_index: int          # 0-based
    severity: str           # 'error' | 'warning'
    message: str

    @property
    def is_error(self) -> bool:
        return self.severity == 'error'


class TestLogManager:
    """Manager CRUD untuk TestLog.

    Data structure: List[TestLogRow] dengan atribut:
        index (int) — auto-assigned
        start (str) — 'HH:MM:SS'
        end (str)   — 'HH:MM:SS'
        description (str)
    """

    def __init__(self):
        self._rows: List[TestLogRow] = []
        self.source_file: Optional[Path] = None
        self.dirty = False

    # ============================================================
    # PROPERTIES
    # ============================================================

    @property
    def rows(self) -> List[TestLogRow]:
        return self._rows

    @property
    def count(self) -> int:
        return len(self._rows)

    @property
    def path(self) -> Optional[Path]:
        return self.source_file

    # ============================================================
    # LOAD / SAVE
    # ============================================================

    def load(self, path) -> None:
        """Load dari file CSV."""
        path = Path(path)
        if not path.exists():
            raise FileNotFoundError("File tidak ditemukan: {}".format(path))

        rows = parse_testlog_csv(path)
        self._rows = rows
        self.source_file = path
        self.dirty = False

    def save(self, path=None) -> None:
        """Save ke CSV.

        Format:
            No,Start Time,End Time,Description
            1,03:06:40,03:09:50,Trim check & Flap
        """
        import csv

        target = Path(path) if path else self.source_file
        if not target:
            raise ValueError("Tidak ada file tujuan")

        target.parent.mkdir(parents=True, exist_ok=True)

        with open(target, 'w', encoding='utf-8', newline='') as f:
            writer = csv.writer(f)
            writer.writerow(['No', 'Start Time', 'End Time', 'Description'])
            for i, row in enumerate(self._rows):
                writer.writerow([
                    i + 1,
                    row.start,
                    row.end,
                    row.description,
                ])

        self.source_file = target
        self.dirty = False

    # ============================================================
    # CRUD
    # ============================================================

    def add(self, start: str, end: str, description: str) -> TestLogRow:
        row = TestLogRow(
            index=len(self._rows),
            start=start,
            end=end,
            description=description,
        )
        self._rows.append(row)
        self.dirty = True
        return row

    def update(self, index: int, start: str, end: str, description: str) -> bool:
        if not (0 <= index < len(self._rows)):
            return False
        row = self._rows[index]
        row.start = start
        row.end = end
        row.description = description
        self.dirty = True
        return True

    def remove(self, index: int) -> Optional[TestLogRow]:
        if not (0 <= index < len(self._rows)):
            return None
        removed = self._rows.pop(index)
        self._reindex()
        self.dirty = True
        return removed

    def remove_many(self, indexes: List[int]) -> int:
        count = 0
        for i in sorted(set(indexes), reverse=True):
            if 0 <= i < len(self._rows):
                del self._rows[i]
                count += 1
        if count:
            self._reindex()
            self.dirty = True
        return count

    def _reindex(self) -> None:
        for i, r in enumerate(self._rows):
            r.index = i

    # ============================================================
    # MERGE
    # ============================================================

    def merge_with(self, other_path) -> int:
        """Merge TestLog lain ke dalam manager ini.

        Rows dari file lain di-append, lalu di-sort by start time.

        Returns:
            Jumlah row yang di-append.
        """
        other_path = Path(other_path)
        other_rows = parse_testlog_csv(other_path)

        for r in other_rows:
            self._rows.append(TestLogRow(
                index=0,  # akan di-reindex
                start=r.start,
                end=r.end,
                description=r.description,
            ))

        self.sort_by_start()
        return len(other_rows)

    def sort_by_start(self) -> None:
        """Sort rows by start time."""
        self._rows.sort(key=lambda r: r.start)
        self._reindex()
        self.dirty = True

    # ============================================================
    # VALIDATION
    # ============================================================

    def validate_all(self) -> List[ValidationIssue]:
        """Validasi seluruh TestLog.

        Cek:
        1. Format time valid (HH:MM:SS)
        2. start < end (warning jika tampak melewati tengah malam)
        3. Overlap dengan row sebelumnya (setelah sort by start)

        Returns:
            List ValidationIssue
        """
        issues: List[ValidationIssue] = []

        for i, row in enumerate(self._rows):
            # Format time
            if not _is_valid_time(row.start):
                issues.append(ValidationIssue(
                    row_index=i, severity='error',
                    message="Start time format invalid: '{}'".format(row.start),
                ))
            if not _is_valid_time(row.end):
                issues.append(ValidationIssue(
                    row_index=i, severity='error',
                    message="End time format invalid: '{}'".format(row.end),
                ))

            # start < end
            if _is_valid_time(row.start) and _is_valid_time(row.end):
                if looks_like_midnight_range(row.start, row.end):
                    issues.append(ValidationIssue(
                        row_index=i, severity='warning',
                        message="Melewati tengah malam ({} → {})".format(
                            row.start, row.end),
                    ))
                elif row.start >= row.end:
                    issues.append(ValidationIssue(
                        row_index=i, severity='error',
                        message="Start ({}) >= End ({})".format(
                            row.start, row.end),
                    ))

            # Description kosong
            if not row.description.strip():
                issues.append(ValidationIssue(
                    row_index=i, severity='warning',
                    message="Description kosong",
                ))

        # Overlap check (sort by start time)
        sorted_by_start = sorted(
            [(i, r) for i, r in enumerate(self._rows)
             if _is_valid_time(r.start) and _is_valid_time(r.end)],
            key=lambda x: x[1].start,
        )
        for j in range(1, len(sorted_by_start)):
            prev_idx, prev = sorted_by_start[j - 1]
            curr_idx, curr = sorted_by_start[j]
            if curr.start < prev.end:
                issues.append(ValidationIssue(
                    row_index=curr_idx, severity='warning',
                    message="Overlap dengan row #{} ({}-{})".format(
                        prev_idx + 1, prev.start, prev.end),
                ))

        # Sort by row_index
        issues.sort(key=lambda x: (x.row_index, x.severity))
        return issues

    def get_stats(self) -> Dict:
        """Statistik untuk status bar."""
        total = len(self._rows)
        if total == 0:
            return {'total': 0, 'valid': 0, 'invalid': 0, 'warning': 0}

        issues = self.validate_all()
        invalid_idx = {i.row_index for i in issues if i.is_error}
        warn_idx = {i.row_index for i in issues
                    if i.severity == 'warning' and i.row_index not in invalid_idx}

        return {
            'total': total,
            'valid': total - len(invalid_idx) - len(warn_idx),
            'invalid': len(invalid_idx),
            'warning': len(warn_idx),
        }

    # ============================================================
    # EXPORT
    # ============================================================

    def serialize_csv(self) -> str:
        """Return CSV text."""
        import io
        import csv
        buf = io.StringIO()
        writer = csv.writer(buf)
        writer.writerow(['No', 'Start Time', 'End Time', 'Description'])
        for i, r in enumerate(self._rows):
            writer.writerow([i + 1, r.start, r.end, r.description])
        return buf.getvalue()