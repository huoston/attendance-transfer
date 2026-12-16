"""Opt-in synthetic GUI test for the packaged application, never a user workflow."""

import json
import platform
import traceback
from datetime import datetime, timezone
from pathlib import Path

from PySide6.QtCore import Qt, QTime
from . import __version__
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QMessageBox

from .core.models import Decision
from .excel.readers import sha256
from .ui.dialogs import CorrectionDialog
from .ui.main_window import MainWindow


def run_smoke(app, folder: Path) -> int:
    folder = folder.resolve()
    marker = folder / "inputs" / "synthetic_fixture.json"
    if not marker.is_file() or json.loads(marker.read_text(encoding="utf-8")) != {"synthetic_only": True, "fixture_version": 1}:
        return 2
    started = datetime.now(timezone.utc).isoformat()
    screenshots = folder / "screenshots"
    screenshots.mkdir(exist_ok=True)
    window = MainWindow(folder / "smoke-settings.ini")
    window.show()
    def capture(name):
        app.processEvents()
        QTest.qWait(120)
        if not window.grab().save(str(screenshots / name)):
            raise RuntimeError("Screenshot save failed.")
    errors, metrics = [], {}
    try:
        capture("01_import.png")
        assert window.load_input("template", folder / "inputs" / "synthetic_template.xls")
        assert window.load_input("forms", folder / "inputs" / "synthetic_forms.xlsx")
        capture("02_files_selected.png")
        QTest.mouseClick(window.analyze_button, Qt.MouseButton.LeftButton)
        assert window.session is not None and window.stack.currentIndex() == 1
        assert window.day_filter.currentText() == "10/12"
        window.day_filter.setCurrentText("3/12")
        capture("03_review.png")
        window.search.setText("9000004")
        assert window.proxy.rowCount() == 1
        index = window.proxy.index(0, 4)
        window.table.setCurrentIndex(index)
        # Exercise the same model edit route used by the status/minutes delegates.
        assert window.proxy.setData(index, "Present")
        assert window.proxy.setData(window.proxy.index(0, 5), 120)
        assert window.session.rows[("9000004", "3/12")].completion is None
        window.search.clear()
        capture("04_manual_correction.png")
        window.category_filter.setCurrentText("Manual Changes")
        capture("05_filtered_students.png")
        window.category_filter.setCurrentText("All Students")
        dialog = CorrectionDialog(window.session, ("9000002", "3/12"), window)
        dialog.show()
        app.processEvents()
        QTest.qWait(100)
        if not dialog.grab().save(str(screenshots / "06_existing_record_conflict.png")):
            raise RuntimeError("Dialog screenshot save failed.")
        dialog.close()
        window.prepare_export()
        window.destination.setText(str(folder / "output"))
        capture("07_export_summary.png")
        QTest.mouseClick(window.export_button, Qt.MouseButton.LeftButton)
        assert window.output and window.output.is_file(), window.export_message.text()
        import xlrd
        generated = xlrd.open_workbook(window.output).sheet_by_index(0)
        assert generated.cell_value(8, 2) == "Y" and generated.cell_value(8, 3) == 120
        assert generated.cell_value(6, 3) == 180
        capture("08_export_success.png")
        metrics.update(window.last_validation)
        metrics["manual_decision_in_output"] = True
        metrics["existing_decision_preserved"] = True
        metrics["platform"] = platform.platform()
        metrics["architecture"] = platform.machine()
        window.navigate(0)
        # Invalid import rejection before a session exists avoids discard dialogs.
        saved_session = window.session
        window.session = None
        assert not window.load_input("template", folder / "inputs" / "synthetic_forms.xlsx")
        window.session = saved_session
        capture("09_validation_error.png")
        for width, height in [(1024, 768), (1440, 900)]:
            window.resize(width, height)
            window.navigate(1)
            capture(f"review_{width}x{height}.png")
        # Two-date regression in the distributed executable, not the interpreter.
        window.session = None
        window.new_transfer()
        assert window.load_input("template", folder / "critical/inputs/synthetic_template.xls")
        assert window.load_input("forms", folder / "critical/inputs/synthetic_forms.xlsx")
        assert window.selected_days() == {"3/12"}
        capture("10_per_date_import_safety.png")
        assert window.analyze()
        window.day_filter.setCurrentText("10/12")
        assert all(row.automatic is None and row.final is None for row in window.session.rows.values() if row.day == "10/12")
        capture("11_invalid_date_undecided.png")
        window.date_controls["10/12"][0].setChecked(True)
        window.prepare_export()
        assert not window.export_button.isEnabled()
        window.destination.setText(str(folder / "critical-blocked"))
        assert not window.export()
        assert not (folder / "critical-blocked").exists()
        capture("12_mixed_dates_export_blocked.png")
        assert window.review_manually("10/12")
        window.session.edit(("9000001", "10/12"), Decision("Present", 120), "Forms unavailable")
        window.model.refresh()
        window.prepare_export()
        assert not window.export_button.isEnabled()
        window.navigate(1)
        capture("13_manual_date_incomplete.png")
        for row in list(window.session.rows.values()):
            if row.day == "10/12" and row.final is None:
                window.session.edit(row.key, Decision("Absent", 0), "Explicit instructor decision")
        key = ("9000001", "10/12")
        window.session.reset(key)
        assert window.session.rows[key].final is None
        window.session.undo()
        assert window.session.rows[key].final == Decision("Present", 120)
        window.session.redo()
        assert window.session.rows[key].final is None
        window.session.undo()
        window.model.refresh()
        capture("14_manual_date_complete.png")
        window.prepare_export()
        window.destination.setText(str(folder / "critical-output"))
        window.correction_report.setChecked(True)
        assert window.export_button.isEnabled()
        QTest.mouseClick(window.export_button, Qt.MouseButton.LeftButton)
        assert window.output and window.output.is_file(), window.export_message.text()
        sheet = xlrd.open_workbook(window.output).sheet_by_index(0)
        codes = [sheet.cell_value(row, 4) for row in range(5, 10)]
        minutes = [sheet.cell_value(row, 5) for row in range(5, 10)]
        assert codes == ["Y", "N", "N", "N", "N"]
        assert minutes == [120, 0, 0, 0, 0]
        for row in window.session.rows.values():
            if row.day == "10/12":
                assert (sheet.cell_value(row.student.row, 4), sheet.cell_value(row.student.row, 5)) == (row.final.code, row.final.minutes)
        metrics.update(window.last_validation)
        metrics.update(critical_invalid_date_blocked=True, invalid_date_automatic_decisions=0,
                       manual_date_complete=True, manual_date_codes=codes, manual_date_minutes=minutes,
                       preview_matches_excel=True, reset_undo_redo_safe=True)
        capture("15_corrected_export_success.png")
        from .ui.visual_validation import validate_compatibility_ui
        metrics.update(validate_compatibility_ui(app,window,folder,capture))
        window.session = None
        window.new_transfer()
        window.common_start.setTime(QTime(13, 0))
        window.common_duration.setValue(180)
        template = folder / "incident/attendance.xls"
        forms = folder / "incident/Forms\u00a0responses.xlsx"
        hashes = sha256(template), sha256(forms)
        assert window.load_input("template", template) and window.load_input("forms", forms)
        assert window.responses[3].row == 5 and window.responses[3].email.endswith("@student.rmit.edu.au")
        assert window.selected_days() == {"16/12"}
        capture("incident_import.png")
        assert window.analyze() and window.day_filter.currentText() == "16/12"
        totals = window.session.totals({"16/12"})
        assert (totals["Total Students"], totals["Total Y"], totals["Absent"], totals["Unresolved"]) == (21, 16, 5, 0)
        assert len(window.responses) == window.evidence["16/12"].matched_students == 16
        capture("incident_review.png")
        window.prepare_export()
        window.destination.setText(str(folder / "output"))
        assert window.export_button.isEnabled() and window.export()
        sheet = xlrd.open_workbook(window.output).sheet_by_index(0)
        assert [sheet.cell_value(i, 10) for i in range(5, 26)] == ["Y"] * 16 + ["N"] * 5
        assert hashes == (sha256(template), sha256(forms))
        metrics.update(incident=totals, incident_validation=window.last_validation, australian_row=5,
                       selected_date=window.day_filter.currentText(), originals_intact=True, version=__version__)
        capture("incident_export.png")
    except Exception:
        # All inputs here are controlled synthetic fixtures, so diagnostic traces
        # are safe in this explicit validation mode only.
        errors.append(traceback.format_exc())
    finally:
        window.session = None
        window.close()
    (folder / "metrics.json").write_text(json.dumps(metrics, indent=2), encoding="utf-8")
    (folder / "summary.md").write_text("# Synthetic packaged GUI validation\n\n" + ("PASS: import, per-date eligibility, blocked mixed-date export, complete manual review without matches, safe reset/undo/redo, existing-record protection, independent BIFF8 rereading, and screenshots.\n" if not errors else "FAIL: inspect manifest errors.\n"), encoding="utf-8")
    artifacts = [{"path": str(path.relative_to(folder)).replace("\\", "/"), "kind": "screenshot" if path.suffix == ".png" else "validation", "sha256": sha256(path)} for path in [folder / "summary.md", folder / "metrics.json", *sorted(screenshots.glob("*.png")), *sorted(folder.glob("output/*.xls")), *sorted(folder.glob("critical-output/*")), *sorted(folder.glob("compatibility-output/*"))]]
    manifest = {"schema_version": "1.0", "run_id": folder.name, "status": "failed" if errors else "success", "started_at": started, "completed_at": datetime.now(timezone.utc).isoformat(), "entrypoint": "AttendanceTransfer --synthetic-smoke RUN_DIRECTORY", "artifacts": artifacts, "warnings": ["Synthetic fixtures only; institutional import and physical macOS user validation remain required."], "errors": errors}
    (folder / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return 1 if errors else 0
