"""Map kolom MAGALI ke parameter."""
from typing import List

from .parameter_db import ParameterDB, Parameter
from .exceptions import ParameterNotFoundError


def map_parameters(
    magali_columns: List[str],
    parameter_db: ParameterDB,
) -> List[Parameter]:
    """Map setiap kolom MAGALI (selain TIME) ke Parameter.

    Kolom TIME di-skip. Kolom lain dicari di database.

    Raises:
        ParameterNotFoundError: kalau ada kolom yang tidak ada di DB
    """
    mapped = []

    for index, column in enumerate(magali_columns):
        if column.upper() == 'TIME':
            continue
        if not column:
            continue

        param = parameter_db.get(column)
        if param is None:
            raise ParameterNotFoundError(
                f"Parameter tidak ditemukan di database: '{column}' "
                f"(kolom MAGALI ke-{index + 1})"
            )
        mapped.append(param)

    return mapped