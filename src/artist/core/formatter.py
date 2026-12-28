"""Format data row dan header MAGALI."""
from typing import List


def format_irig_time(irig_time: str, limitter: str = 'space') -> str:
    """Format IRIG time untuk output."""
    if len(irig_time) >= 8:
        hour = irig_time[0:2]
        minute = irig_time[3:5]
        second = irig_time[6:8]

        if len(irig_time) > 9 and irig_time[8] == '.':
            fraction = irig_time[9:12]
        else:
            fraction = "000"

        fraction = (fraction + "000")[:3]

        sep = ':' if limitter == 'colon' else ' '
        return hour + sep + minute + sep + second + "." + fraction

    return irig_time[:12].ljust(12)


def format_numeric_value(raw_value: str, preserve_decimals: bool = False) -> str:
    """Format numeric value.

    Args:
        raw_value: nilai mentah dari MAGALI
        preserve_decimals: True untuk flutter mode → minimal 3 desimal,
                           atau ikuti jumlah desimal dari input jika lebih banyak
    """
    raw_value = raw_value.strip()
    if not raw_value:
        return ""

    try:
        value = float(raw_value)
    except (ValueError, TypeError):
        return raw_value

    if preserve_decimals:
        # Hitung jumlah desimal di input
        if '.' in raw_value:
            input_decimals = len(raw_value.split('.', 1)[1])
        else:
            input_decimals = 0
        # Minimal 3 desimal; ikuti input kalau lebih banyak
        decimals = max(3, input_decimals)
    else:
        decimals = 2

    formatted = "{:.{}f}".format(value, decimals)

    # Negative zero → buang tanda minus
    if formatted.startswith("-") and float(formatted) == 0:
        return formatted.lstrip("-")

    return formatted


def format_data_row(irig_time: str, values: List[str],
                    limitter: str = 'space',
                    flutter_format: bool = False) -> str:
    """Format satu baris data MAGALI ke format .0xl."""
    irig_output = format_irig_time(irig_time, limitter)
    result = " " + irig_output + "   "

    for raw_value in values:
        formatted = format_numeric_value(raw_value,
                                         preserve_decimals=flutter_format)

        if formatted.startswith("-"):
            base_field = formatted
        else:
            base_field = " " + formatted

        # Pertahankan fixed-width 10 karakter untuk nilai standar;
        # jika panjang >= 10, jangan potong digit dan beri 1 spasi pemisah
        # agar kolom tidak menempel.
        if len(base_field) >= 10:
            field = base_field + " "
        else:
            field = base_field.ljust(10)

        result += field

    return result.rstrip()


def format_parameter_header(mapped_parameters: List) -> tuple:
    """Format header parameter (3 baris: number, symbol, unit)."""
    number_parts = ["  IRIG TIME" + " " * 6]
    symbol_parts = [" hh mm ss.mmm" + " " * 4]
    unit_parts = [" " * 17]

    for param in mapped_parameters:
        number_parts.append(str(param.number).strip().ljust(10))
        symbol_parts.append(str(param.symbol).strip().ljust(10))
        unit_parts.append(str(param.unit).strip().ljust(10))

    return (
        "".join(number_parts).rstrip(),
        "".join(symbol_parts).rstrip(),
        "".join(unit_parts).rstrip(),
    )


def format_flutter_header(mapped_parameters: List) -> str:
    """Format header khusus untuk Flutter (hanya 1 baris, symbols saja)."""
    parts = [" HH_MM_S_MSEC    "]

    for param in mapped_parameters:
        sym = str(param.symbol).strip()
        parts.append(sym.ljust(10))

    return "".join(parts).rstrip()