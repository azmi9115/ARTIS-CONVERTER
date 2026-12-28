"""Parse nama file MAGALI."""
import re
from datetime import datetime
from pathlib import Path
from typing import Optional
from dataclasses import dataclass

from .exceptions import FilenameParseError


# Pre-compiled regex (sama seperti script asli)
_MAGALI_FILENAME_PATTERN = re.compile(
    r"^OPS(?P<ops>\d+)"
    r"_FN(?P<fn>\d+)"
    r"_(?P<date>\d{8})"
    r"(?:_(?P<additional>.+?))?"
    r"_(?P<rate>10|64|128)"
    r"\.txt$",
    re.IGNORECASE,
)

_PARAMETER_FILENAME_PATTERN = re.compile(
    r"parameter(?P<number>\d+)\.art$",
    re.IGNORECASE,
)


@dataclass(frozen=True)
class MagaliFileInfo:
    """Hasil parsing filename MAGALI."""
    ops: str
    fn: str
    date_of_operation: str   # DD-MM-YYYY
    additional: Optional[str]
    data_rate: int
    original_filename: str


def parse_magali_filename(filename) -> MagaliFileInfo:
    """Parse nama file MAGALI.

    Format yang didukung:
        OPSxxx_FNxxx_DDMMYYYY_10.txt
        OPSxxx_FNxxx_DDMMYYYY_64.txt
        OPSxxx_FNxxx_DDMMYYYY_128.txt
        OPSxxx_FNxxx_DDMMYYYY_Merge_10.txt  (dengan additional)

    Raises:
        FilenameParseError: format tidak dikenali
    """
    name = Path(filename).name
    match = _MAGALI_FILENAME_PATTERN.match(name)

    if not match:
        raise FilenameParseError(
            f"Format filename MAGALI tidak dikenali: {name}\n"
            f"Format diharapkan: OPSxxx_FNxxx_DDMMYYYY[_additional]_rate.txt"
        )

    ops = match.group("ops")
    fn = match.group("fn")
    date_string = match.group("date")
    additional = match.group("additional")
    data_rate = int(match.group("rate"))

    try:
        date_obj = datetime.strptime(date_string, "%d%m%Y")
    except ValueError:
        raise FilenameParseError(
            f"Tanggal pada filename tidak valid: {date_string}"
        )

    return MagaliFileInfo(
        ops=ops,
        fn=fn,
        date_of_operation=date_obj.strftime("%d-%m-%Y"),
        additional=additional,
        data_rate=data_rate,
        original_filename=name,
    )


def get_parameter_category(parameter_file) -> str:
    """Dapatkan kategori parameter dari nama file.

    parameter1.art → "PD1"
    parameter2.art → "PD2"
    """
    name = Path(parameter_file).name
    match = _PARAMETER_FILENAME_PATTERN.match(name)
    if not match:
        raise FilenameParseError(
            f"Nama parameter file tidak dikenali: {name}\n"
            f"Format diharapkan: parameter1.art, parameter2.art, dst."
        )
    return f"PD{match.group('number')}"