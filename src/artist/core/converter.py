"""Streaming MAGALI → .0xl converter and full conversion pipeline."""
import re
import tempfile
from dataclasses import dataclass
from pathlib import Path
from time import perf_counter
from typing import Callable, List, Optional

from .exceptions import ConversionCancelled, TimeRangeError
from .file_header import create_file_header, create_output_filename
from .filename_parser import parse_magali_filename
from .formatter import (
    format_data_row,
    format_flutter_header,
    format_parameter_header,
)
from .magali_reader import read_magali_header
from .parameter_db import ParameterDB
from .parameter_mapper import map_parameters
from .time_utils import create_time_boundaries, normalize_irig_time, track_midnight


@dataclass
class ConvertResult:
    total_rows: int
    selected_rows: int
    mismatched_rows: int = 0        # baris terpilih yang jumlah kolomnya beda dari header
    first_mismatch_line: int = 0    # nomor baris di file (1-based), 0 = tidak ada
    broken_rows: int = 0            # baris terpotong dalam rentang, tidak ikut ditulis
    first_broken_line: int = 0


@dataclass
class ConvertJob:
    """Parameter untuk satu job convert."""
    magali_path: Path
    output_dir: Path
    parameter_db: ParameterDB
    aircraft: str
    start_time: str       # 'HH:MM:SS'
    end_time: str         # 'HH:MM:SS'
    description: str
    limitter: str = 'space'
    use_original: bool = False
    flutter_format: bool = False
    full_time: bool = False
    name_suffix: str = ''  # pembeda nama output dalam satu batch ('2', '3', ...)


@dataclass
class ConvertOutputResult:
    """Hasil convert. Jika selected_rows == 0, output_path tidak ditulis."""
    output_path: Path
    total_rows: int
    selected_rows: int
    param_count: int
    data_rate: int
    elapsed_sec: float
    mismatched_rows: int = 0
    first_mismatch_line: int = 0
    broken_rows: int = 0
    first_broken_line: int = 0


_TIME_START = re.compile(r'\d\d:\d\d:\d\d')


def _normalize_irig_key(irig_time: str) -> str:
    """Normalize IRIG time ke fixed 6 digit desimal ('HH:MM:SS.ffffff') untuk komparasi akurat."""
    dot_pos = irig_time.find('.')
    if dot_pos < 0:
        return irig_time + '.000000'
    frac = irig_time[dot_pos + 1:]
    if len(frac) < 6:
        return irig_time + ('0' * (6 - len(frac)))
    return irig_time[:dot_pos + 7]


class _ColumnChecker:
    """Hitung baris data yang jumlah kolomnya tidak sama dengan header.

    Baris '1|2|' pada header 3 kolom bermakna ganda: kurang satu kolom (jika
    file memakai '|' penutup) atau nilai terakhir kosong (jika tidak). Baris
    seperti itu dihitung terpisah dan diputuskan dari kebiasaan baris lain.
    """

    def __init__(self, header_line: str):
        header_line = header_line.strip()
        fields = header_line.split('|')[1:]
        self._header_closed = header_line.endswith('|')
        self._raw_count = len(fields)
        while fields and not fields[-1].strip():
            fields.pop()
        self._count = len(fields)
        self._closed_seen = False
        self._open_seen = False
        self._bad = [0, 0]          # [jumlah, nomor baris pertama]
        self._ambiguous = [0, 0]

    def check(self, data_string: str, line_no: int):
        n = data_string.count('|') + 1
        ends_empty = not data_string or data_string.endswith('|')
        if ends_empty and n == self._count + 1:
            self._closed_seen = True
            return
        if n == self._count:
            if not ends_empty:
                self._open_seen = True
                return
            bucket = self._ambiguous
        elif (self._count < n <= self._raw_count
                and not data_string.split('|', self._count)[-1].strip('| ')):
            return      # kolom tak bernama di akhir header, isinya juga kosong
        else:
            bucket = self._bad
        bucket[0] += 1
        bucket[1] = bucket[1] or line_no

    def result(self):
        """Return (jumlah baris tidak cocok, nomor baris pertama)."""
        closed = self._closed_seen or (self._header_closed and not self._open_seen)
        found = [b for b in (self._bad, self._ambiguous if closed else None)
                 if b and b[0]]
        if not found:
            return 0, 0
        return sum(b[0] for b in found), min(b[1] for b in found)


def stream_magali_data(
    magali_file: Path,
    start_key: Optional[str],
    end_key: Optional[str],
    output_temp: Path,
    file_size: int = 0,
    limitter: str = 'space',
    flutter_format: bool = False,
    full_time: bool = False,
    progress_callback: Optional[Callable[[int, int], None]] = None,
    cancel_check: Optional[Callable[[], bool]] = None,
) -> ConvertResult:
    """Streaming convert MAGALI → temp file. Memory: O(1).

    Reads source in binary mode so bytes_read matches file_size accurately
    even with CRLF line endings or multi-byte UTF-8 characters.

    start_key > end_key berarti rentang melewati tengah malam; TimeRangeError
    jika file sumbernya sendiri tidak melewati tengah malam.
    """
    total_rows = 0
    selected_rows = 0
    bytes_read = 0
    last_progress_update = 0
    filtering = not full_time and start_key is not None and end_key is not None
    wrapped = filtering and start_key > end_key
    day = 0
    prev_time = ''
    in_range = not filtering    # status baris utuh terakhir terhadap rentang
    broken = [0, 0]             # [jumlah, nomor baris pertama]

    with open(magali_file, 'rb', buffering=1024 * 1024) as source:
        # Skip 5 baris header (baris ke-4 = nama kolom)
        for i in range(5):
            raw_line = source.readline()
            bytes_read += len(raw_line)
            if not raw_line:
                return ConvertResult(0, 0)
            if i == 3:
                checker = _ColumnChecker(raw_line.decode('utf-8', errors='replace'))

        with open(output_temp, 'w', encoding='utf-8',
                  newline='\n', buffering=1024 * 1024) as destination:

            for raw_line in source:
                total_rows += 1
                bytes_read += len(raw_line)

                # Progress (throttle tiap 256 KB)
                if progress_callback and (bytes_read - last_progress_update) > 262144:
                    progress_callback(bytes_read, file_size)
                    last_progress_update = bytes_read

                # Cancel (throttle tiap 10000 baris)
                if cancel_check and total_rows % 10000 == 0:
                    if cancel_check():
                        raise ConversionCancelled("User cancelled")

                line = raw_line.decode('utf-8', errors='replace').rstrip('\r\n')
                if not line.strip(' -=_'):     # kosong atau garis pemisah
                    continue

                sep_pos = line.find('|')
                irig_time = normalize_irig_time(line[:sep_pos] if sep_pos >= 0 else line)
                if len(irig_time) < 8 or (sep_pos < 0 and not _TIME_START.match(irig_time)):
                    # Jamnya pun terpotong: anggap serentang dengan baris sebelumnya
                    if in_range:
                        broken[0] += 1
                        broken[1] = broken[1] or total_rows + 5
                    continue

                if filtering:
                    in_range = False
                    # Normalize ke 6 digit desimal agar .000 / tanpa ms konsisten dengan .000000
                    irig_cmp = _normalize_irig_key(irig_time)
                    if wrapped:
                        if irig_time[:2] != prev_time[:2]:
                            day = track_midnight(day, prev_time, irig_time)
                        prev_time = irig_time
                        if (day, irig_cmp) < (0, start_key):
                            continue
                        if (day, irig_cmp) >= (1, end_key):
                            break
                    elif irig_cmp < start_key:
                        continue
                    elif irig_cmp >= end_key:
                        if selected_rows:
                            break
                        # Rentangnya mungkin baru muncul setelah tengah malam
                        continue
                    in_range = True

                if sep_pos < 0:
                    broken[0] += 1
                    broken[1] = broken[1] or total_rows + 5
                    continue

                data_string = line[sep_pos + 1:]
                checker.check(data_string, total_rows + 5)
                if data_string.endswith('|'):
                    data_string = data_string[:-1]

                values = data_string.split('|')

                formatted_row = format_data_row(
                    irig_time, values, limitter,
                    flutter_format=flutter_format,
                )

                destination.write('\n' + formatted_row)
                selected_rows += 1

        if progress_callback:
            progress_callback(bytes_read, file_size)

    if wrapped and day == 0:
        raise TimeRangeError(
            "Start ({}) harus lebih awal dari End: file sumber tidak melewati "
            "tengah malam".format(start_key[:8]))

    return ConvertResult(total_rows, selected_rows, *checker.result(), *broken)


def _output_description(job: ConvertJob) -> Optional[str]:
    """Bagian deskripsi pada nama output & header, termasuk pembeda batch."""
    desc = None if job.use_original else job.description
    if not job.name_suffix:
        return desc
    desc = (desc or '').strip()
    return "{}_{}".format(desc, job.name_suffix) if desc else job.name_suffix


def compute_job_output_name(job: ConvertJob) -> str:
    """Nama file output .0xl utuh, sebelum digabung ke folder output."""
    file_info = parse_magali_filename(Path(job.magali_path))
    return create_output_filename(
        parameter_type=job.aircraft,
        ops=file_info.ops,
        fn=file_info.fn,
        date_of_operation=file_info.date_of_operation,
        additional=file_info.additional,
        description=_output_description(job),
        data_rate=file_info.data_rate,
    )


def compute_job_output_path(job: ConvertJob) -> Path:
    """Hitung path output .0xl untuk satu ConvertJob tanpa menjalankan convert."""
    return Path(job.output_dir) / compute_job_output_name(job)


def assign_unique_output_names(jobs: List[ConvertJob]) -> int:
    """Beri name_suffix pada job yang nama outputnya bentrok dalam satu batch.

    Job pertama dengan nama tertentu tidak berubah; berikutnya mendapat '2', '3', dst.
    Perbandingan tanpa membedakan huruf besar/kecil (filesystem Windows).

    Returns:
        Jumlah job yang namanya diberi pembeda.
    """
    def key(job):
        return str(compute_job_output_path(job)).lower()

    # Nama asli semua job dipesan dulu supaya sufiks tidak merebut nama job lain
    reserved = {key(job) for job in jobs}
    used = set()
    renamed = 0
    for job in jobs:
        if key(job) in used:
            n = 2
            job.name_suffix = str(n)
            while key(job) in reserved:
                n += 1
                job.name_suffix = str(n)
            reserved.add(key(job))
            renamed += 1
        used.add(key(job))
    return renamed


def do_full_convert(
    job: ConvertJob,
    progress_cb=None,
    cancel_check=None,
    status_cb=None,
) -> ConvertOutputResult:
    """Jalankan convert lengkap.

    Steps:
        1. Parse filename
        2. Read header MAGALI
        3. Map parameters
        4. Prepare time range
        5. Stream MAGALI → temp file
        6. Create output filename
        7. Write final output (header + data)
    """
    start_t = perf_counter()

    magali_path = Path(job.magali_path)
    if not magali_path.exists():
        raise FileNotFoundError("File tidak ditemukan: {}".format(magali_path))

    # ---- 1. Parse filename ----
    if status_cb:
        status_cb("Parsing filename...")
    file_info = parse_magali_filename(magali_path)

    # ---- 2. Read header ----
    if status_cb:
        status_cb("Reading MAGALI header...")
    columns = read_magali_header(magali_path)

    # ---- 3. Map parameters ----
    if status_cb:
        status_cb("Mapping parameters...")
    mapped = map_parameters(columns, job.parameter_db)

    # ---- 4. Time boundaries ----
    if status_cb:
        status_cb("Preparing time range...")
    if job.full_time:
        start_key, end_key = None, None
    else:
        start_key, end_key = create_time_boundaries(job.start_time, job.end_time)

    # ---- 5. Stream MAGALI → temp ----
    if status_cb:
        status_cb("Streaming data...")
    file_size = magali_path.stat().st_size

    output_dir = Path(job.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    temp_file = None
    try:
        # Buat dan langsung tutup handle temp file sebelum stream_magali_data membukanya
        # (mencegah PermissionError / handle conflict di Windows)
        with tempfile.NamedTemporaryFile(
            mode='w', encoding='utf-8', newline='\n',
            prefix='magali_', suffix='.tmp',
            dir=str(output_dir), delete=False,
        ) as tmp:
            temp_file = Path(tmp.name)

        convert_res = stream_magali_data(
            magali_file=magali_path,
            start_key=start_key,
            end_key=end_key,
            output_temp=temp_file,
            file_size=file_size,
            limitter=job.limitter,
            flutter_format=job.flutter_format,
            full_time=job.full_time,
            progress_callback=progress_cb,
            cancel_check=cancel_check,
        )

        # ---- 6. Output filename ----
        if status_cb:
            status_cb("Creating output file...")

        output_path = compute_job_output_path(job)

        # Tanpa baris data: jangan buat file kosong / menimpa hasil lama
        if convert_res.selected_rows == 0:
            return ConvertOutputResult(
                output_path=output_path,
                total_rows=convert_res.total_rows,
                selected_rows=0,
                param_count=len(mapped),
                data_rate=file_info.data_rate,
                elapsed_sec=perf_counter() - start_t,
                broken_rows=convert_res.broken_rows,
                first_broken_line=convert_res.first_broken_line,
            )

        # ---- 7. Write final ----
        if status_cb:
            status_cb("Writing output...")

        file_header = create_file_header(
            parameter_category=job.aircraft,
            ops=file_info.ops,
            fn=file_info.fn,
            date_of_operation=file_info.date_of_operation,
            additional=file_info.additional,
            description=_output_description(job),
            data_rate=file_info.data_rate,
            number_of_data=convert_res.selected_rows,
            number_of_parameter=len(mapped),
        )

        with open(output_path, 'w', encoding='utf-8',
                  newline='\n', buffering=1024 * 1024) as dest:

            if job.flutter_format:
                # FLUTTER FORMAT: Hanya 1 baris header (tanpa file info & unit)
                flutter_line = format_flutter_header(mapped)
                dest.write(flutter_line + '\n')
            else:
                # DEFAULT FORMAT: File Header + Param Number + Symbol + Unit
                number_line, symbol_line, unit_line = format_parameter_header(mapped)
                for hline in file_header:
                    dest.write(hline + '\n')
                dest.write(number_line + '\n')
                dest.write(symbol_line + '\n')
                dest.write(unit_line + '\n')

            # Copy Data
            with open(temp_file, 'r', encoding='utf-8',
                      buffering=1024 * 1024) as src:
                while True:
                    chunk = src.read(1024 * 1024)
                    if not chunk:
                        break
                    dest.write(chunk)

        elapsed = perf_counter() - start_t

        return ConvertOutputResult(
            output_path=output_path,
            total_rows=convert_res.total_rows,
            selected_rows=convert_res.selected_rows,
            param_count=len(mapped),
            data_rate=file_info.data_rate,
            elapsed_sec=elapsed,
            mismatched_rows=convert_res.mismatched_rows,
            first_mismatch_line=convert_res.first_mismatch_line,
            broken_rows=convert_res.broken_rows,
            first_broken_line=convert_res.first_broken_line,
        )

    finally:
        if temp_file is not None:
            try:
                temp_file.unlink(missing_ok=True)
            except Exception:
                pass
