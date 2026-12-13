"""Responsive workbook operations with a header activity indicator."""
from functools import wraps

from PySide6.QtCore import QEventLoop, QThread, QTimer, Qt
from PySide6.QtGui import QColor, QLinearGradient, QPainter
from PySide6.QtWidgets import QWidget


class Activity(QWidget):
    def __init__(self, header):
        super().__init__(header)
        self.setAttribute(Qt.WA_TransparentForMouseEvents)
        self.frame = 0
        self.done = False
        self.clock = QTimer(self)
        self.clock.timeout.connect(self.tick)
        self.hide()

    def start(self):
        self.frame = 0
        self.done = False
        self.tick()
        self.show()
        self.raise_()
        self.clock.start(25)

    def finish(self, success):
        if success:
            self.done = True
            self.frame = 0
            self.update()
        else:
            self.clock.stop()
            self.hide()

    def tick(self):
        self.frame += 1
        if self.done and self.frame >= 36:
            self.finish(False)
            return
        header = self.parentWidget()
        self.setGeometry(0, header.height() - 3, header.width(), 3)
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        w = self.width()
        if self.done:
            p.setOpacity(min(1., (36 - self.frame) / 18))
            p.fillRect(self.rect(), QColor("#129669"))
            return
        p.fillRect(self.rect(), QColor("#daebf3"))
        span = w * .46
        x = (self.frame % 64) / 64 * (w + span) - span
        g = QLinearGradient(x, 0, x + span, 0)
        for pos, color in [(0, "#daebf3"), (.4, "#2467bc"), (.78, "#0aa9ae"),
                           (.88, "#83f8eb"), (1, "#daebf3")]:
            g.setColorAt(pos, QColor(color))
        p.setPen(Qt.NoPen)
        p.setBrush(g)
        p.drawRoundedRect(x, 0., span, 3., 1.5, 1.5)


class Job(QThread):
    def __init__(self, operation):
        super().__init__()
        self.operation = operation
        self.error = None

    def run(self):
        try:
            self.result = self.operation()
        except Exception as exc:
            self.error = exc


def compute(operation):
    # Preserve synchronous return values while Qt dispatches paints and timers.
    job = Job(operation)
    loop = QEventLoop()
    job.finished.connect(loop.quit, Qt.QueuedConnection)
    job.start()
    loop.exec(QEventLoop.ExcludeUserInputEvents)
    job.wait()
    if job.error is not None:
        raise job.error
    return job.result


def processing(stage):
    def decorate(method):
        @wraps(method)
        def wrapper(self, *args, **kwargs):
            if self.busy:
                return False
            self.busy = True
            original = self.status_label.text()
            self.status_label.setText(stage)
            self.activity.start()
            success = False
            try:
                success = method(self, *args, **kwargs)
                return success
            finally:
                self.activity.finish(success)
                self.status_label.setText(original)
                self.busy = False
        return wrapper
    return decorate
