"""Safety and responsiveness checks for the integrated workbook worker."""
from threading import get_ident
from time import sleep

import pytest
from PySide6.QtCore import QTimer

from attendance_transfer.ui import main_window
from attendance_transfer.ui.activity import compute


def test_compute_uses_worker_while_gui_timers_continue(qtbot):
    gui_thread = get_ident()
    ticks = []
    timer = QTimer()
    timer.timeout.connect(lambda: ticks.append(get_ident()))
    timer.start(10)
    try:
        def operation():
            sleep(.18)
            return get_ident(), 42
        worker_thread, result = compute(operation)
    finally:
        timer.stop()
    assert worker_thread != gui_thread and result == 42
    assert len(ticks) >= 3 and set(ticks) == {gui_thread}


def test_worker_preserves_error_and_accepts_next_job(qtbot):
    error = ValueError("Synthetic worker failure")
    def operation():
        raise error
    with pytest.raises(ValueError) as caught:
        compute(operation)
    assert caught.value is error
    assert compute(lambda: "recovered") == "recovered"


def ready_window(qtbot, tmp_path, inputs, stage):
    window = main_window.MainWindow(tmp_path / "settings.ini")
    qtbot.addWidget(window)
    window.show()
    assert window.load_input("template", inputs[0])
    if stage != "load":
        assert window.load_input("forms", inputs[1])
    if stage == "export":
        assert window.analyze()
        window.prepare_export()
        window.destination.setText(str(tmp_path / "output"))
    return window


def invoke(window, inputs, stage):
    if stage == "load":
        return window.load_input("forms", inputs[1])
    return window.analyze() if stage == "analyze" else window.export()


@pytest.mark.parametrize("stage,target", [
    ("load", "read_forms"), ("analyze", "build_review"), ("export", "export_attendance")
])
def test_workbook_stages_animate_reject_overlap_and_defer_close(qtbot, tmp_path, inputs, monkeypatch, stage, target):
    window = ready_window(qtbot, tmp_path, inputs, stage)
    original_status = window.status_label.text()
    original_operation = getattr(main_window, target)
    gui_thread = get_ident()
    workers, frames, attempts = [], [], []

    def slow_operation(*args, **kwargs):
        workers.append(get_ident())
        sleep(.25)
        return original_operation(*args, **kwargs)

    def observe():
        if window.busy:
            frames.append(window.activity.frame)
            if not attempts:
                attempts.append(window.analyze())
                window.close()

    monkeypatch.setattr(main_window, target, slow_operation)
    timer = QTimer()
    timer.timeout.connect(observe)
    timer.start(15)
    try:
        assert invoke(window, inputs, stage)
    finally:
        timer.stop()
    assert workers and all(thread != gui_thread for thread in workers)
    assert len(set(frames)) >= 3
    assert attempts == [False] and window.isVisible()
    assert not window.busy and window.activity.done
    assert window.status_label.text() == original_status
    qtbot.waitUntil(window.activity.isHidden, timeout=3000)
    assert not window.activity.clock.isActive()


@pytest.mark.parametrize("stage,target", [
    ("load", "read_forms"), ("analyze", "build_review"), ("export", "export_attendance")
])
def test_stage_failure_clears_activity_and_allows_retry(qtbot, tmp_path, inputs, monkeypatch, stage, target):
    window = ready_window(qtbot, tmp_path, inputs, stage)
    original = getattr(main_window, target)
    status = window.status_label.text()
    def fail(*args, **kwargs):
        raise OSError("Synthetic failure; no personal data")
    monkeypatch.setattr(main_window, target, fail)
    assert not invoke(window, inputs, stage)
    assert not window.busy and window.activity.isHidden()
    assert not window.activity.clock.isActive()
    assert window.status_label.text() == status
    if stage == "analyze":
        assert "Analysis failed" in window.import_message.text()
        assert "Synthetic failure" not in window.import_message.text()
    monkeypatch.setattr(main_window, target, original)
    assert invoke(window, inputs, stage)


def test_activity_pixels_change_and_success_is_green(qtbot, tmp_path):
    window = main_window.MainWindow(tmp_path / "settings.ini")
    qtbot.addWidget(window)
    window.show()
    qtbot.waitExposed(window)
    bar = window.activity
    bar.start()
    qtbot.wait(200)
    first = bar.grab().toImage()
    qtbot.wait(200)
    second = bar.grab().toImage()
    assert first != second
    assert bar.height() == 3 and bar.width() == bar.parentWidget().width()
    bar.finish(True)
    qtbot.wait(30)
    green = bar.grab().toImage().pixelColor(2, 1)
    assert green.green() > green.red() and green.green() > green.blue()
    qtbot.waitUntil(bar.isHidden, timeout=3000)
