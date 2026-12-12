from datetime import datetime, time

import openpyxl
import pytest
import xlrd

from attendance_transfer.core.attendance import ReviewSession, build_review
from attendance_transfer.core.models import ClassConfig, Decision
from attendance_transfer.excel.readers import read_forms, read_template, sha256
from attendance_transfer.excel.writer import export_attendance, validate_output
from tests.factories import make_inputs


def test_export_manual_decisions_and_exact_preservation(reviewed, tmp_path):
    template, forms, session, _ = reviewed
    input_hashes = sha256(template.path), sha256(forms)
    session.edit(("9000004", "3/12"), Decision("Present", 100), "Early departure")
    session.edit(("9000001", "3/12"), Decision("Absent", 0))
    session.edit(("9000001", "10/12"), Decision("Present", 80))
    output, evidence = export_attendance(template, list(session.rows.values()), {"3/12"}, tmp_path / "Unicode Nguyễn folder", forms, sha256(forms), True)
    result = xlrd.open_workbook(output, formatting_info=True)
    sheet = result.sheet_by_index(0)
    assert sheet.cell_value(8, 2) == "Y" and sheet.cell_value(8, 3) == 100
    assert sheet.cell_value(5, 2) == "N" and sheet.cell_value(5, 3) == 0
    assert sheet.cell_value(6, 2) == "Y" and sheet.cell_value(6, 3) == 180
    assert sheet.cell_value(5, 4) == "--"  # unselected date untouched, even with a manual decision
    assert sheet.cell_value(6, 1) == "Nguyễn Văn Demo"
    assert result.sheet_names() == ["Attendance", "Reference"]
    assert sheet.merged_cells == [(0, 1, 0, 6)]
    assert sheet.colinfo_map[1].width == 8500
    assert evidence["non_target_bytes_preserved"] is True
    assert evidence["biff_version"] == 80
    assert input_hashes == (sha256(template.path), sha256(forms))
    assert output.with_suffix(".corrections.csv").is_file()
    again, _ = export_attendance(template, list(session.rows.values()), {"3/12"}, output.parent, forms, sha256(forms))
    assert again != output and sha256(again) == sha256(output)


def test_unknown_existing_blocks_until_explicit_decision(tmp_path):
    template_path, forms = make_inputs(tmp_path / "unknown", unknown=True)
    template = read_template(template_path)
    rows, _ = build_review(template, read_forms(forms), {day: ClassConfig() for day in template.dates})
    session = ReviewSession(rows)
    assert session.rows[("9000002", "3/12")].final is None
    with pytest.raises(ValueError, match="Resolve"):
        export_attendance(template, rows, {"3/12"}, tmp_path / "output", forms, sha256(forms))
    session.edit(("9000002", "3/12"), Decision("Present", 180))
    output, _ = export_attendance(template, list(session.rows.values()), {"3/12"}, tmp_path / "output", forms, sha256(forms))
    assert xlrd.open_workbook(output).sheet_by_index(0).cell_value(6, 2) == "Y"


def test_blank_cells_fail_closed(tmp_path):
    template_path, forms = make_inputs(tmp_path / "blank", blank_minutes=True)
    template = read_template(template_path)
    rows, _ = build_review(template, read_forms(forms), {day: ClassConfig() for day in template.dates})
    with pytest.raises(ValueError, match="supported|record"):
        export_attendance(template, rows, {"3/12"}, tmp_path / "output", forms, sha256(forms))
    assert not (tmp_path / "output").exists()


def test_formula_and_non_target_stream_bytes_preserved(tmp_path):
    template_path, forms = make_inputs(tmp_path / "formula", formula=True)
    template = read_template(template_path)
    rows, _ = build_review(template, read_forms(forms), {day: ClassConfig() for day in template.dates})
    output, evidence = export_attendance(template, rows, {"3/12", "10/12"}, tmp_path / "output", forms, sha256(forms))
    assert evidence["non_target_bytes_preserved"]


def test_input_mutation_and_output_failure_are_safe(reviewed, tmp_path, monkeypatch):
    import attendance_transfer.excel.writer as writer
    template, forms, session, _ = reviewed
    original_hash = sha256(template.path)
    def failed(*args, **kwargs):
        raise ValueError("injected validation failure")
    monkeypatch.setattr(writer, "validate_output", failed)
    with pytest.raises(ValueError, match="injected"):
        writer.export_attendance(template, list(session.rows.values()), {"3/12"}, tmp_path / "output", forms, sha256(forms))
    assert not list((tmp_path / "output").iterdir())
    assert sha256(template.path) == original_hash
    with forms.open("ab") as stream:
        stream.write(b"changed")
    with pytest.raises(ValueError, match="changed"):
        writer.export_attendance(template, list(session.rows.values()), {"3/12"}, tmp_path / "output", forms, "old-hash")


def test_readers_reject_unsafe_structures(tmp_path, inputs):
    template, forms = inputs
    duplicate, _ = make_inputs(tmp_path / "duplicate", duplicate_id=True)
    with pytest.raises(ValueError, match="duplicate"):
        read_template(duplicate)
    with pytest.raises(ValueError):
        read_forms(template)
    with pytest.raises(ValueError):
        read_template(forms)
    corrupted = tmp_path / "corrupt.xls"
    corrupted.write_bytes(b"not an Excel file")
    with pytest.raises(ValueError):
        read_template(corrupted)
    book = openpyxl.load_workbook(forms)
    book.active.cell(2, 3, "ambiguous 03/12/26")
    bad = tmp_path / "bad.xlsx"
    book.save(bad)
    with pytest.raises(ValueError, match="Ambiguous"):
        read_forms(bad)
    book.active.cell(2, 3, datetime(2026, 12, 4, 13))
    book.save(bad)
    with pytest.raises(ValueError, match="differ"):
        read_forms(bad)


def test_numeric_dates_and_per_date_config(tmp_path):
    template_path, forms = make_inputs(tmp_path, numeric_date=True)
    template = read_template(template_path)
    assert list(template.dates) == ["3/12", "10/12"]
    rows, _ = build_review(template, read_forms(forms), {"3/12": ClassConfig(), "10/12": ClassConfig(time(13), 60)})
    row = next(row for row in rows if row.key == ("9000001", "10/12"))
    assert row.automatic.minutes == 55


def test_multiyear_ambiguity_is_blocked(inputs):
    from dataclasses import replace
    template_path, forms = inputs
    template, responses = read_template(template_path), read_forms(forms)
    other_year = replace(responses[0], started=responses[0].started.replace(year=2025), completed=responses[0].completed.replace(year=2025))
    rows, _ = build_review(template, responses + [other_year], {day: ClassConfig() for day in template.dates})
    # 2.0.1 quarantines the ambiguous date while keeping other dates inspectable.
    from attendance_transfer.excel.writer import authorized_changes
    assert all(row.automatic is None for row in rows if row.day == "3/12")
    with pytest.raises(ValueError, match="years"):
        authorized_changes(template, rows, {"3/12"})
    assert authorized_changes(template, rows, {"10/12"})
