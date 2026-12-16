from PySide6.QtCore import Qt
from PySide6.QtWidgets import QMessageBox

from attendance_transfer.core.models import Decision
from attendance_transfer.ui.main_window import MainWindow


def window_with_inputs(qtbot, tmp_path, inputs):
    window = MainWindow(tmp_path / "settings.ini")
    qtbot.addWidget(window)
    window.show()
    assert not window.analyze_button.isEnabled()
    assert window.load_input("template", inputs[0])
    assert not window.analyze_button.isEnabled()
    assert window.load_input("forms", inputs[1])
    assert window.analyze_button.isEnabled()
    assert window.analyze()
    return window


def test_sort_filter_edit_and_date_identity(qtbot, tmp_path, inputs, monkeypatch):
    window = window_with_inputs(qtbot, tmp_path, inputs)
    monkeypatch.setattr(QMessageBox, "question", lambda *a, **k: QMessageBox.StandardButton.Yes)
    assert window.day_filter.currentText() == "10/12"
    window.day_filter.setCurrentText("3/12")
    window.table.sortByColumn(1, Qt.SortOrder.DescendingOrder)
    window.search.setText("9000004")
    assert window.proxy.rowCount() == 1
    index = window.proxy.index(0, 4)
    assert window.proxy.setData(index, "Present")
    assert window.session.rows[("9000004", "3/12")].final == Decision("Present", 180)
    assert window.session.rows[("9000004", "10/12")].final == Decision("Absent", 0)
    assert window.proxy.setData(window.proxy.index(0, 5), 90)
    assert window.session.rows[("9000004", "3/12")].final == Decision("Present", 90)
    window.undo()
    assert window.session.rows[("9000004", "3/12")].final.minutes == 180
    window.redo()
    assert window.session.rows[("9000004", "3/12")].final.minutes == 90
    window.search.clear()
    window.category_filter.setCurrentText("Manual Changes")
    assert window.proxy.rowCount() == 1
    window.day_filter.setCurrentText("10/12")
    assert window.proxy.rowCount() == 0
    window.navigate(0)
    assert window.analyze()
    assert window.session.rows[("9000004", "3/12")].final.minutes == 90
    window.reset_all()
    assert not any(row.manual for row in window.session.rows.values())


def test_full_export_and_new_transfer(qtbot, tmp_path, inputs, monkeypatch):
    import xlrd
    window = window_with_inputs(qtbot, tmp_path, inputs)
    monkeypatch.setattr(QMessageBox, "question", lambda *a, **k: QMessageBox.StandardButton.Yes)
    window.session.edit(("9000004", "3/12"), Decision("Present", 120))
    window.prepare_export()
    assert window.stack.currentIndex() == 2
    window.destination.setText(str(tmp_path / "Output"))
    assert not window.correction_report.isChecked()
    assert window.export()
    assert window.success_actions.isVisible()
    assert xlrd.open_workbook(window.output).sheet_by_index(0).cell_value(8, 3) == 120
    window.navigate(1)
    assert window.session.rows[("9000004", "3/12")].manual
    assert window.new_transfer()
    assert window.stack.currentIndex() == 0 and window.session is None


def test_discard_confirmation_and_duration_conflict(qtbot, tmp_path, inputs, monkeypatch):
    window = window_with_inputs(qtbot, tmp_path, inputs)
    window.session.edit(("9000004", "3/12"), Decision("Present", 170))
    monkeypatch.setattr(QMessageBox, "question", lambda *a, **k: QMessageBox.StandardButton.No)
    assert not window.new_transfer()
    assert not window.load_input("forms", None)
    window.navigate(0)
    # Individual edits now require opting out of the common schedule explicitly.
    window.same_schedule.setChecked(False)
    window.date_controls["3/12"][2].setValue(90)
    assert not window.analyze()
    assert window.session.rows[("9000004", "3/12")].final.minutes == 170
    window.prepare_export()
    window.destination.setText(str(tmp_path / "blocked-output"))
    assert not window.export()
    assert not (tmp_path / "blocked-output").exists()
    monkeypatch.setattr(QMessageBox, "question", lambda *a, **k: QMessageBox.StandardButton.Yes)
    window.session.reset_all()


def test_invalid_file_and_no_match_block_inference(qtbot, tmp_path, inputs):
    import openpyxl
    window = MainWindow(tmp_path / "settings.ini")
    qtbot.addWidget(window)
    assert not window.load_input("template", inputs[1])
    assert "xls" in window.import_message.text()
    window.load_input("template", inputs[0])
    book = openpyxl.load_workbook(inputs[1])
    for cells in list(book.active.rows)[1:]:
        cells[0].value = "S9999998@rmit.edu.vn"
    book.save(inputs[1])
    window.load_input("forms", inputs[1])
    # 2.0.1 permits inspection/manual review, while disabling all inference.
    assert window.analyze()
    assert window.selected_days() == set()
    assert all(row.automatic is None for row in window.session.rows.values())
    assert "Automatic absences have been disabled" in window.date_notice.text()
    window.prepare_export()
    assert not window.export_button.isEnabled()
