"""QThread worker untuk batch convert — dengan timing."""
from typing import List
from time import perf_counter
from PyQt5.QtCore import QThread, pyqtSignal

from ..core.converter import do_full_convert, ConvertJob
from ..core.exceptions import ConversionCancelled


class BatchWorker(QThread):
    """Worker untuk batch convert (multiple jobs)."""

    # Emit (index, total, job, result) supaya caller tahu konteks job
    job_started = pyqtSignal(int, int, object)
    job_finished = pyqtSignal(int, int, object, object)   # + job
    job_failed = pyqtSignal(int, int, object, str)        # + job
    progress = pyqtSignal(int)
    status = pyqtSignal(str)
    all_finished = pyqtSignal(list, list, float)          # + total_time
    cancelled = pyqtSignal()

    def __init__(self, jobs: List[ConvertJob], parent=None):
        super().__init__(parent)
        self.jobs = jobs
        self._cancel = False

    def cancel(self):
        self._cancel = True

    def run(self):
        successes = []
        failures = []
        total = len(self.jobs)
        batch_start = perf_counter()

        for i, job in enumerate(self.jobs):
            if self._cancel:
                self.cancelled.emit()
                return

            self.job_started.emit(i, total, job)
            job_start = perf_counter()

            try:
                result = do_full_convert(
                    job=job,
                    progress_cb=None,
                    cancel_check=lambda: self._cancel,
                    status_cb=lambda s, ix=i: self.status.emit(
                        "[{}/{}] {}".format(ix + 1, total, s)),
                )
                job_elapsed = perf_counter() - job_start
                # Override elapsed_sec dengan yang lebih akurat dari worker
                result.elapsed_sec = job_elapsed

                successes.append((i, job, result))
                self.job_finished.emit(i, total, job, result)
            except ConversionCancelled:
                self.cancelled.emit()
                return
            except Exception as e:
                job_elapsed = perf_counter() - job_start
                failures.append((i, job, str(e), job_elapsed))
                self.job_failed.emit(i, total, job, str(e))

            pct = int((i + 1) * 100 / total)
            self.progress.emit(pct)

        total_elapsed = perf_counter() - batch_start
        self.all_finished.emit(successes, failures, total_elapsed)