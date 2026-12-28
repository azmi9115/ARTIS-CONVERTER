"""Baca/tulis file teks yang encoding-nya bergantung program pembuatnya."""
from pathlib import Path
from typing import Tuple


def read_text(path) -> Tuple[str, str]:
    """Return (isi, encoding). Mengenali UTF-8, UTF-8 BOM, UTF-16, dan ANSI Windows."""
    data = Path(path).read_bytes()
    if data.startswith(b'\xef\xbb\xbf'):
        candidates = ('utf-8-sig', 'cp1252')
    elif data.startswith((b'\xff\xfe', b'\xfe\xff')):
        candidates = ('utf-16', 'cp1252')
    else:
        candidates = ('utf-8', 'cp1252')
    for encoding in candidates:
        try:
            return data.decode(encoding), encoding
        except UnicodeDecodeError:
            pass
    return data.decode('latin-1'), 'latin-1'


def write_text(path, text: str, encoding: str = 'utf-8') -> None:
    """Tulis dengan encoding asal; pindah ke UTF-8 BOM jika ada karakter di luar encoding itu."""
    try:
        data = text.encode(encoding)
    except UnicodeEncodeError:
        data = text.encode('utf-8-sig')
    Path(path).write_bytes(data)
