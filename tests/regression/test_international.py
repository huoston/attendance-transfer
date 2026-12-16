"""International identity, recovery, and real BIFF8 export from fictional records."""

from datetime import datetime

import openpyxl
import pytest
import xlrd
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QMessageBox

from attendance_transfer.core.attendance import email_id, normalize_id
from attendance_transfer.core.models import Decision
from attendance_transfer.excel.readers import read_forms, sha256
from attendance_transfer.excel.writer import authorized_changes, export_attendance
from attendance_transfer.ui.dialogs import ResponseDialog
from attendance_transfer.ui.main_window import MainWindow
from tests.factories import make_international_inputs


@pytest.mark.parametrize("domain", ["student.rmit.edu.au", "RMIT.EDU.VN"])
@pytest.mark.parametrize("prefix", ["s", "S", ""])
def test_institutional_addresses(domain, prefix):
    assert email_id(f"\u00a0{prefix}1234567@{domain}\u2003") == normalize_id(1234567.0)


@pytest.mark.parametrize("value", ["", None, "s1@rmit.edu.au", "s1@rmit.edu.vn.example", "s1@evilrmit.edu.vn",
                                   "s1@gmail.com", "s1@@student.rmit.edu.au", "s1 2@rmit.edu.vn", "ſ1@rmit.edu.vn"])
def test_no_personal_or_lookalike_identity(value):
    with pytest.raises(ValueError):
        email_id(value)


@pytest.fixture
def window(qtbot, tmp_path, monkeypatch):
    app = MainWindow(tmp_path / "local.ini")
    qtbot.addWidget(app)
    monkeypatch.setattr(QMessageBox, "question", lambda *a, **kw: QMessageBox.StandardButton.Yes)
    app.show()
    app.destination.setText(str(tmp_path / "result"))
    return app


def load(window, files):
    assert window.load_input("template", files[0])
    assert window.load_input("forms", files[1])
    assert window.analyze()


def test_incident_and_empty_selection(window, tmp_path, qtbot):
    files = make_international_inputs(tmp_path)
    before = list(map(sha256, files))
    load(window, files)
    info = window.evidence["16/12"]
    assert (info.total_students, info.received, info.matched_students) == (21, 16, 16)
    assert (info.duplicates, info.invalid_responses, info.unknown_responses) == (0, 0, 0)
    assert window.selected_days() == {"16/12"} and window.day_filter.currentText() == "16/12"
    assert window.responses[3].row == 5 and window.responses[3].student_id == "9800004"
    assert window.include_date.isChecked()
    qtbot.keyClick(window.include_date, Qt.Key.Key_Space)
    assert not window.selected_days() and window.analyze() and not window.selected_days()
    window.prepare_export()
    assert "Select at least" in window.export_title.text() and "Total Students: 21" in window.export_summary.text()
    assert not window.export_button.isEnabled()
    window.navigate(0)
    window.date_controls["16/12"][0].click()
    assert window.include_date.isChecked()
    window.prepare_export()
    assert window.export_button.isEnabled() and window.export()
    assert window.last_validation["non_target_bytes_preserved"]
    assert window.last_validation["changed_cells"] == 42
    original, output = [xlrd.open_workbook(path).sheet_by_index(0) for path in (files[0], window.output)]
    assert output.col_values(10, 5) == ["Y"] * 16 + ["N"] * 5
    for col in [*range(10), 12, 13]:
        assert original.col_values(col) == output.col_values(col)
    assert before == list(map(sha256, files))


def test_resolve_in_dialog_recalculate_undo_redo_and_report(window, tmp_path):
    load(window, make_international_inputs(tmp_path, invalid=True))
    totals = window.session.totals({"16/12"})
    assert (totals["Total Y"], totals["Warnings"], totals["Absent"], totals["Unresolved"]) == (15, 1, 0, 6)
    window.category_filter.setCurrentText("Needs Review")
    assert window.proxy.rowCount() == 6
    window.prepare_export()
    assert not window.export_button.isEnabled() and "Resolve 1 response" in window.export_title.text()
    window.session.edit(("9800001", "16/12"), Decision("Present", 123))
    dialog = ResponseDialog(window)
    assert dialog.number == 5 and "unverified" in dialog.details.text()
    dialog.search.setText("9800004")
    assert dialog.students.item(0).isHidden()
    dialog.students.setCurrentRow(3)
    dialog.match.click()
    assert dialog.undo.isEnabled()
    assert window.selected_days() == {"16/12"} and window.export_button.isEnabled()
    dialog.undo.click()
    assert not window.export_button.isEnabled()
    dialog.close()
    window.undo()
    assert window.export_button.isEnabled()
    window.redo()
    assert not window.export_button.isEnabled()
    window.undo()
    assert window.analyze()
    assert window.session.rows["9800001", "16/12"].final.minutes == 123
    window.prepare_export()
    window.correction_report.setChecked(True)
    assert window.export()
    assert "9800004" in window.output.with_suffix(".corrections.csv").read_text(encoding="utf-8-sig")
    assert window.responses[3].email == "unverified@example.org"


def test_multiple_dates_blocked_subset_replacement_and_duplicate(window, tmp_path):
    load(window, make_international_inputs(tmp_path, invalid=True, split=True))
    assert window.day_filter.currentText() == "23/12"
    assert window.selected_days() == {"23/12"}
    window.prepare_export()
    assert "Blocked dates: 16/12" in window.export_summary.text() and window.export()
    sheet = xlrd.open_workbook(window.output).sheet_by_index(0)
    assert sheet.col_values(10, 5) == ["--"] * 21
    assert window.resolve_response(5, "9800001")
    assert window.evidence["16/12"].duplicates == 1
    assert window.selected_days() == {"16/12", "23/12"}
    key = "9800001", "16/12"
    assert window.session.rows[key].final.minutes == 177
    window.session.use_response(key, 0)
    window.prepare_export()
    assert "records: 42" in window.export_summary.text() and window.export()
    sheet = xlrd.open_workbook(window.output).sheet_by_index(0)
    assert sheet.cell_value(5, 11) == 180 and sheet.col_values(12, 5).count("Y") == 8
    assert window.load_input("forms", make_international_inputs(tmp_path/"new", historical=True)[1])
    assert window.analyze() and window.day_filter.currentText() == "9/12"
    assert not window.session.context.resolutions


def test_historical_conflict_and_authorized_replacement(window, tmp_path):
    load(window, make_international_inputs(tmp_path, historical=True))
    assert not window.selected_days()
    window.category_filter.setCurrentText("Existing Records")
    assert window.proxy.rowCount() == 21
    key = "9800004", "9/12"
    row = window.session.rows[key]
    assert row.source == "Existing" and row.warnings and row.final.minutes == 180
    window.include_date.click()
    assert not authorized_changes(window.template, list(window.session.rows.values()), {"9/12"})
    window.session.reset(key)
    assert window.export()
    assert window.last_validation["changed_cells"] == 1
    assert xlrd.open_workbook(window.output).sheet_by_index(0).cell_value(8, 9) == 177


@pytest.mark.parametrize("case", ["conflict", "missing", "invalid_start", "reversed", "midnight", "personal", "outside"])
def test_scoped_recovery_and_exclusion(window, tmp_path, case):
    files = make_international_inputs(tmp_path)
    book = openpyxl.load_workbook(files[1])
    column, value = {"conflict": (5, 9800002), "missing": (3, None), "invalid_start": (2, "10/11/2026 13:00"),
                     "reversed": (3, "2026-12-16T12:59:00"), "midnight": (3, "2026-12-17T00:01:00"),
                     "personal": (1, "private@example.org"), "outside": (2, "2026-12-18T13:00:00")}[case]
    book.active.cell(5, column).value = value
    if case == "outside":
        book.active.cell(5, 3).value = value
    book.save(files[1])
    load(window, files)
    if case == "outside":
        assert "18 Dec 2026" in window.detected.text() and "not found" in window.detected.text()
        assert not window.resolve_response(5, "9800004")
        return
    assert window.session.rows["9800001", "16/12"].final.code == "Y"
    assert window.session.rows["9800004", "16/12"].final is None
    if case == "conflict":
        assert window.session.rows["9800002", "16/12"].final is None
    if case in {"missing", "invalid_start", "midnight", "reversed"}:
        assert not window.resolve_response(5, "9800004")
    assert not window.resolve_response(5, "9999999")
    assert not window.resolve_response(5, "")
    assert window.resolve_response(5, "", "Insufficient evidence")
    assert window.session.rows["9800004", "16/12"].final is None
    assert not window.selected_days()
    with pytest.raises(ValueError):
        export_attendance(window.template, list(window.session.rows.values()), {"16/12"}, tmp_path / "blocked",
                          files[1], sha256(files[1]))
    assert not (tmp_path / "blocked").exists()


@pytest.mark.parametrize("epoch", [openpyxl.utils.datetime.WINDOWS_EPOCH, openpyxl.utils.datetime.MAC_EPOCH])
def test_epoch_and_iso(tmp_path, epoch):
    _, forms = make_international_inputs(tmp_path)
    book = openpyxl.load_workbook(forms)
    book.epoch = epoch
    cell = book.active.cell(5, 2)
    cell.value = openpyxl.utils.datetime.to_excel(cell.value, epoch)
    cell.number_format = "General"
    book.active.cell(5, 3).value = "2026-12-16T13:03:30"
    book.save(forms)
    record = read_forms(forms)[3]
    assert record.started == datetime(2026, 12, 16, 13) and record.completed.second == 30


def test_unwritable_output_and_invalid_destination(window, tmp_path, monkeypatch):
    files = make_international_inputs(tmp_path)
    load(window, files)
    window.destination.setText(str(files[0]))
    assert not window.export()
    window.destination.setText(str(tmp_path / "protected"))
    def denied(*args, **kwargs):
        raise PermissionError
    monkeypatch.setattr("attendance_transfer.excel.writer.tempfile.mkstemp", denied)
    assert not window.export() and not list((tmp_path / "protected").iterdir())

def test_untrusted_address_cannot_silently_duplicate_a_known_student(window, tmp_path):
    files = make_international_inputs(tmp_path)
    book = openpyxl.load_workbook(files[1])
    book.active.cell(5, 1).value = "S9800001@rmit.edu.vn.example.org"
    book.save(files[1])
    load(window, files)
    assert window.session.rows["9800001", "16/12"].automatic is None
    assert window.session.rows["9800002", "16/12"].automatic.code == "Y"
    assert window.resolve_response(5, "9800004")
    assert window.session.totals({"16/12"})["Total Y"] == 16


def test_verified_unknown_student_and_cancelled_match(window, tmp_path, monkeypatch):
    files = make_international_inputs(tmp_path)
    book = openpyxl.load_workbook(files[1])
    book.active.cell(5, 1).value = "s9999999@student.rmit.edu.au"
    book.active.cell(5, 5).value = 9999999
    book.save(files[1])
    load(window, files)
    assert window.evidence["16/12"].unknown_responses == 1
    assert window.evidence["16/12"].invalid_responses == 0
    dialog = ResponseDialog(window)
    dialog.students.setCurrentRow(3)
    monkeypatch.setattr(QMessageBox, "question", lambda *a, **kw: QMessageBox.StandardButton.No)
    dialog.match.click()
    assert not window.session.context.resolutions
    assert len(window.template.students) == 21
    dialog.close()


def test_exclusion_followed_by_manual_confirmation(window, tmp_path):
    load(window, make_international_inputs(tmp_path, invalid=True))
    dialog = ResponseDialog(window)
    assert not dialog.exclude.isEnabled()
    dialog.reason.setText("Instructor verified unrelated submission")
    dialog.exclude.click()
    dialog.close()
    assert window.evidence["16/12"].excluded == 1
    assert window.review_manually("16/12")
    for row in list(window.session.rows.values()):
        if row.day == "16/12" and not row.final:
            window.session.edit(row.key, Decision("Absent", 0), "Instructor verified")
    window.prepare_export()
    window.correction_report.setChecked(True)
    assert window.export()
    assert "Excluded" in window.output.with_suffix(".corrections.csv").read_text(encoding="utf-8-sig")
