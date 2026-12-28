"""Backup parameter .art ke BU_Parlist/ sesuai mode backup."""
import shutil
from datetime import datetime
from pathlib import Path
from typing import Optional


def backup_parlist(
    parameter_file: Path,
    output_dir: Path,
    mode: str = 'per_session',
) -> Optional[Path]:
    """Copy parameter .art ke output_dir/BU_Parlist/.

    Args:
        parameter_file: Path ke file parameter .art
        output_dir: Folder output hasil convert
        mode:
            'per_session' — 1 backup per hari per file (skip jika sudah ada hari ini)
            'per_convert' — timestamp unik setiap kali convert (YYYYMMDD_HHMMSS_...)
            'never'       — tidak melakukan backup

    Return path backup atau None.
    """
    if mode == 'never':
        return None

    parameter_file = Path(parameter_file)
    if not parameter_file.exists():
        return None

    output_dir = Path(output_dir)
    backup_dir = output_dir / 'BU_Parlist'
    try:
        backup_dir.mkdir(parents=True, exist_ok=True)
    except OSError:
        return None

    now = datetime.now()
    if mode == 'per_convert':
        stamp = now.strftime('%Y%m%d_%H%M%S')
        backup_name = "{}_Bu_{}".format(stamp, parameter_file.name)
        dst = backup_dir / backup_name
        # Pastikan tidak menimpa jika >1 convert terjadi pada detik yang sama
        counter = 1
        while dst.exists():
            dst = backup_dir / "{}_{:02d}_Bu_{}".format(
                stamp, counter, parameter_file.name
            )
            counter += 1
    else:
        date_str = now.strftime('%Y%m%d')
        backup_name = "{}_Bu_{}".format(date_str, parameter_file.name)
        dst = backup_dir / backup_name
        if dst.exists():
            return dst

    try:
        shutil.copy2(str(parameter_file), str(dst))
        return dst
    except (OSError, shutil.Error):
        return None
