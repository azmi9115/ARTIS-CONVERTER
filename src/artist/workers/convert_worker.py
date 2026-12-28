"""QThread worker untuk single convert."""
from PyQt5.QtCore import QThread, pyqtSignal

from ..core.converter import do_full_convert, ConvertJob
from ..core.exceptions import ConversionCancelled


class ConvertWorker(QThread):
    """Worker untuk satu job convert."""

    progress = pyqtSignal(int)          # 0-100
    status = pyqtSignal(str)            # status text
    finished_ok = pyqtSignal(object)    # ConvertOutputResult
    failed = pyqtSignal(str)            # error message
    cancelled = pyqtSignal()

    def __init__(self, job: ConvertJob, parent=None):
        super().__init__(parent)
        self.job = job
        self._cancel = False

    def cancel(self):
        self._cancel = True

    def run(self):
        try:
            result = do_full_convert(
                job=self.job,
                progress_cb=self._on_progress,
                cancel_check=lambda: self._cancel,
                status_cb=lambda s: self.status.emit(s),
            )
            self.finished_ok.emit(result)
        except ConversionCancelled:
            self.cancelled.emit()
        except Exception as e:
            self.failed.emit(str(e))

    def _on_progress(self, bytes_read, file_size):
        if file_size > 0:
            pct = int(bytes_read * 100 / file_size)
            self.progress.emit(min(pct, 100))