"""Runs slow work in another thread so the window never freezes."""

from collections.abc import Callable

from PySide6.QtCore import QObject, QThread, Signal


class Worker(QThread):
    piece = Signal(str)
    loudness = Signal(float)
    succeeded = Signal(object)
    failed = Signal(str)

    def __init__(self, work: Callable[["Worker"], object], parent: QObject) -> None:
        super().__init__(parent)
        self._work = work

    def run(self) -> None:
        try:
            result = self._work(self)
        except Exception as exc:  # reported in the window
            self.failed.emit(str(exc) or type(exc).__name__)
        else:
            self.succeeded.emit(result)
