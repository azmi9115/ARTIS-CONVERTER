"""Generate file header & output filename."""
import re
from datetime import datetime
from typing import Tuple

_INVALID_FILENAME_CHARS = re.compile(r'[<>:"/\\|?*]')


def validate_output_filename(filename: str) -> Tuple[bool, str]:
    """Validasi nama file output untuk Windows.

    Returns:
        (True, '') jika valid
        (False, error_message) jika mengandung karakter ilegal atau kosong
    """
    if not filename or not filename.strip():
        return False, "Nama file output kosong"
    invalid = _INVALID_FILENAME_CHARS.search(filename)
    if invalid:
        return False, "Mengandung karakter terlarang: {}".format(invalid.group())
    return True, ""


def create_file_header(
    parameter_category: str,
    ops: str,
    fn: str,
    date_of_operation: str,
    additional,
    description: str,
    data_rate: int,
    number_of_data: int,
    number_of_parameter: int,
) -> list:
    """Buat 4 baris header untuk file output .0xl.

    Returns:
        List of 4 strings + 1 empty string
    """
    date_for_filename = datetime.strptime(
        date_of_operation, "%d-%m-%Y"
    ).strftime("%d%m%Y")

    filename_parts = [
        parameter_category,
        "OPS{}".format(ops),
        "FN{}".format(fn),
        date_for_filename,
    ]

    if additional:
        filename_parts.append(str(additional).strip())
    if description:
        filename_parts.append(str(description).strip())

    filename_parts.append(str(data_rate))
    file_name = "_".join(filename_parts)

    return [
        "File Name           : {}".format(file_name),
        "Date Of Operation   : {}".format(date_of_operation),
        "Number Of Data      : {}".format(number_of_data),
        "Number Of Parameter : {}".format(number_of_parameter),
        "",
    ]


def create_output_filename(
    parameter_type: str,
    ops: str,
    fn: str,
    date_of_operation: str,
    additional,
    description: str,
    data_rate: int,
) -> str:
    """Buat nama file output .0xl."""
    date_string = datetime.strptime(
        date_of_operation, "%d-%m-%Y"
    ).strftime("%d%m%Y")

    parts = [
        parameter_type,
        "OPS{}".format(ops),
        "FN{}".format(fn),
        date_string,
    ]

    if additional:
        parts.append(str(additional).strip())
    if description:
        parts.append(str(description).strip())

    parts.append(str(data_rate))
    return "_".join(parts) + ".0xl"