"""Toast notification widget."""
from PyQt5.QtWidgets import QFrame, QLabel, QHBoxLayout, QWidget
from PyQt5.QtCore import Qt, QTimer, QPropertyAnimation, QEasingCurve, pyqtSignal


TOAST_ICONS = {
    'success': '✓',
    'error': '✕',
    'warning': '⚠',
    'info': 'ⓘ',
}


class Toast(QFrame):
    """Single toast notification."""

    closed = pyqtSignal()

    def __init__(self, message, toast_type='info', duration_ms=3000, parent=None):
        super().__init__(parent)
        self.message = message
        self.setProperty('toast', True)
        self.setProperty('toastType', toast_type)
        self.setAttribute(Qt.WA_StyledBackground, True)
        self.setAttribute(Qt.WA_DeleteOnClose, True)
        # Klik diteruskan ke tombol di bawahnya
        self.setAttribute(Qt.WA_TransparentForMouseEvents, True)

        self.style().unpolish(self)
        self.style().polish(self)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(12, 10, 12, 10)
        layout.setSpacing(10)

        icon_label = QLabel(TOAST_ICONS.get(toast_type, 'ⓘ'))
        icon_label.setProperty('toastIcon', True)
        icon_label.setFixedWidth(20)
        icon_label.setAlignment(Qt.AlignCenter)
        layout.addWidget(icon_label)

        text_label = QLabel(message)
        text_label.setProperty('toastText', True)
        text_label.setWordWrap(True)
        layout.addWidget(text_label, 1)

        self.setFixedWidth(320)
        self.adjustSize()

        QTimer.singleShot(duration_ms, self._fade_out)

    def _fade_out(self):
        self._anim = QPropertyAnimation(self, b"windowOpacity")
        self._anim.setDuration(200)
        self._anim.setStartValue(1.0)
        self._anim.setEndValue(0.0)
        self._anim.setEasingCurve(QEasingCurve.InCubic)
        self._anim.finished.connect(self.close)
        self._anim.start()

    def closeEvent(self, event):
        super().closeEvent(event)
        self.hide()     # closeEvent datang sebelum widget disembunyikan
        self.closed.emit()


class ToastManager:
    """Manager untuk menampilkan toast di kanan atas, tepat di bawah header.

    Bukan di kanan bawah karena tombol Convert ada di sana.
    """

    MAX_VISIBLE = 3

    def __init__(self, parent_widget):
        self.parent = parent_widget
        self.top_offset = 58     # tinggi header + jarak

    def set_top_offset(self, value: int):
        self.top_offset = value
        self._reposition()

    def show(self, message, toast_type='info', duration_ms=3000):
        toast = Toast(message, toast_type, duration_ms, self.parent)
        toast.show()
        toast.raise_()
        for old in self._active()[:-self.MAX_VISIBLE]:
            old.close()
        toast.closed.connect(self._reposition)
        self._reposition()

    def _active(self):
        """Toast yang masih tampil, dari yang terlama.

        Pakai findChildren untuk hindari dangling reference.
        """
        # Cari semua Toast yang masih valid & visible
        active = []
        for child in self.parent.findChildren(Toast):
            try:
                if child.isVisible():
                    active.append(child)
            except RuntimeError:
                continue
        return active

    def _reposition(self):
        """Atur posisi toast — terbaru paling atas."""
        parent_rect = self.parent.rect()
        margin = 20
        spacing = 8

        y = self.top_offset

        for toast in reversed(self._active()):
            try:
                toast.adjustSize()
                w = toast.width()
                h = toast.height()
                x = parent_rect.width() - margin - w
                toast.move(x, y)
                y += h + spacing
            except RuntimeError:
                continue