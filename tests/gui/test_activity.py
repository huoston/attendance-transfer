from time import sleep

from attendance_transfer.ui import main_window


def test_activity(qtbot, tmp_path, inputs, monkeypatch):
    window = main_window.MainWindow(tmp_path / "settings.ini")
    qtbot.addWidget(window)
    window.show()
    original = window.status_label.text()
    read = main_window.read_template

    def slow_read(path):
        sleep(.25)
        return read(path)

    monkeypatch.setattr(main_window, "read_template", slow_read)
    frames = []
    bar = window.activity
    bar.clock.timeout.connect(lambda: frames.append(bar.frame) if window.busy and bar.isVisible() else None)
    assert window.load_input("template", inputs[0])
    assert len(set(frames)) >= 2
    assert bar.height() == 3 and bar.done
    assert window.status_label.text() == original
    qtbot.waitUntil(bar.isHidden, timeout=3000)
    assert not window.load_input("forms", tmp_path / "missing.xlsx")
    assert bar.isHidden() and not bar.clock.isActive() and not window.busy
