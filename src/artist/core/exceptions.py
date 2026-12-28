"""Custom exceptions untuk ARTISt Converter."""


class ArtistException(Exception):
    """Base exception untuk semua error aplikasi."""
    pass


class FilenameParseError(ArtistException):
    """Error saat parsing filename MAGALI."""
    pass


class ParameterNotFoundError(ArtistException):
    """Parameter tidak ditemukan di database."""
    pass


class InvalidMagaliFileError(ArtistException):
    """File MAGALI tidak valid."""
    pass


class TimeRangeError(ArtistException):
    """Error pada time boundary."""
    pass


class ConversionCancelled(ArtistException):
    """User cancel di tengah proses."""
    pass


class DirectoryScanError(ArtistException):
    """Error saat scan directory."""
    pass


class TestLogNotFoundError(ArtistException):
    """TestLog folder tidak ditemukan."""
    pass