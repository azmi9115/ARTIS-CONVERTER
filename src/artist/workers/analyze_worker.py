"""QThread worker untuk analisa file MAGALI di background (anti-freeze UI)."""
from pathlib import Path
from PyQt5.QtCore import QThread, pyqtSignal

from ..core.exceptions import ConversionCancelled
from ..core.file_analyzer import analyze_magali_file


class AnalyzeWorker(QThread):
    """Background worker untuk analyze_magali_file."""

    finished_ok = pyqtSignal(int, object, dict)   # (request_id, magali_file, meta)
    failed = pyqtSignal(int, object, str)         # (request_id, magali_file, error)

    def __init__(self, request_id: int, magali_file, use_cache=None, parent=None):
        super().__init__(parent)
        self.request_id = request_id
        self.magali_file = magali_file
        self.use_cache = use_cache
        self._cancel = False

    def cancel(self):
        self._cancel = True

    def run(self):
        try:
            meta = analyze_magali_file(
                Path(self.magali_file.path),
                use_cache=self.use_cache,
                cancel_check=lambda: self._cancel,
            )
            if not self._cancel:
                self.finished_ok.emit(self.request_id, self.magali_file, meta)
        except ConversionCancelled:
            return
        except Exception as e:
            if not self._cancel:
                self.failed.emit(self.request_id, self.magali_file, str(e))
