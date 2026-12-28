"""Streaming MAGALI → .0xl converter and full conversion pipeline."""
import tempfile
from dataclasses import dataclass
from pathlib import Path
from time import perf_counter
from typing import Callable, List, Optional

from .exceptions import ConversionCancelled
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
from .time_utils import create_time_boundaries


@dataclass
class ConvertResult:
    total_rows: int
    selected_rows: int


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


def _normalize_irig_key(irig_time: str) -> str:
    """Normalize IRIG time ke fixed 6 digit desimal ('HH:MM:SS.ffffff') untuk komparasi akurat."""
    dot_pos = irig_time.find('.')
    if dot_pos < 0:
        return irig_time + '.000000'
    frac = irig_time[dot_pos + 1:]
    if len(frac) < 6:
        return irig_time + ('0' * (6 - len(frac)))
    return irig_time[:dot_pos + 7]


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
    """
    total_rows = 0
    selected_rows = 0
    bytes_read = 0
    last_progress_update = 0

    with open(magali_file, 'rb', buffering=1024 * 1024) as source:
        # Skip 5 baris header
        for _ in range(5):
            raw_line = source.readline()
            bytes_read += len(raw_line)
            if not raw_line:
                return ConvertResult(0, 0)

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
                if not line:
                    continue

                sep_pos = line.find('|')
                if sep_pos < 0:
                    continue

                irig_time = line[:sep_pos].strip()
                if len(irig_time) < 8:
                    continue

                if not full_time and start_key is not None and end_key is not None:
                    # Normalize ke 6 digit desimal agar .000 / tanpa ms konsisten dengan .000000
                    irig_cmp = _normalize_irig_key(irig_time)
                    if irig_cmp < start_key:
                        continue
                    if irig_cmp >= end_key:
                        break

                data_string = line[sep_pos + 1:]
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

    return ConvertResult(total_rows, selected_rows)


def _output_description(job: ConvertJob) -> Optional[str]:
    """Bagian deskripsi pada nama output & header, termasuk pembeda batch."""
    desc = None if job.use_original else job.description
    if not job.name_suffix:
        return desc
    desc = (desc or '').strip()
    return "{}_{}".format(desc, job.name_suffix) if desc else job.name_suffix


def compute_job_output_path(job: ConvertJob) -> Path:
    """Hitung path output .0xl untuk satu ConvertJob tanpa menjalankan convert."""
    file_info = parse_magali_filename(Path(job.magali_path))
    output_filename = create_output_filename(
        parameter_type=job.aircraft,
        ops=file_info.ops,
        fn=file_info.fn,
        date_of_operation=file_info.date_of_operation,
        additional=file_info.additional,
        description=_output_description(job),
        data_rate=file_info.data_rate,
    )
    return Path(job.output_dir) / output_filename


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
        )

    finally:
        if temp_file is not None:
            try:
                temp_file.unlink(missing_ok=True)
            except Exception:
                pass
