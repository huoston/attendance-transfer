"""Generate fictional fixtures locally; never use student files."""

import json
from datetime import datetime
from pathlib import Path

import openpyxl
import xlwt


def make_inputs(folder: Path, *, blank_minutes=False, unknown=False, duplicate_id=False, numeric_date=False, formula=False, days=(3, 10), minutes_kind="placeholder", padded_dates=False):
    folder.mkdir(parents=True, exist_ok=True)
    book = xlwt.Workbook()
    sheet = book.add_sheet("Attendance")
    title = xlwt.easyxf("font: bold on, colour white; pattern: pattern solid, fore_colour dark_blue; align: horiz left;")
    cell = xlwt.easyxf("borders: left thin, right thin, top thin, bottom thin; align: horiz center; pattern: pattern solid, fore_colour ice_blue;")
    sheet.write_merge(0, 0, 0, 5, "Synthetic attendance — validation fixture", title)
    sheet.row(0).height = 460
    sheet.col(0).width = 4300
    sheet.col(1).width = 8500
    sheet.col(1).level = 1
    for col, day in [(2 + 2 * index, f"{day}/12") for index, day in enumerate(days)]:
        if numeric_date:
            sheet.write(3, col, datetime(2026, 12, int(day.split('/')[0])), xlwt.easyxf(num_format_str="D/M"))
        else:
            sheet.write(3, col, f"{int(day.split('/')[0]):02d}/12" if padded_dates else day)
        sheet.write(4, col, "Code", title)
        sheet.write(4, col + 1, "Minutes", title)
    sheet.write(4, 0, "Student ID", title)
    sheet.write(4, 1, "Student Name", title)
    names = ["Sample Student Alpha", "Nguyễn Văn Demo", "Sample Student Gamma", "Sample Student Delta", "Sample Student Epsilon"]
    for index, name in enumerate(names):
        row = index + 5
        sheet.write(row, 0, 9000001 if duplicate_id else 9000001 + index, cell)
        sheet.write(row, 1, name, cell)
        for col in [2 + 2 * index for index in range(len(days))]:
            existing = index == 1 and col == 2
            code = "?" if unknown and existing else ("Y" if existing else "--")
            if minutes_kind == "mulblank" and index == 0 and col == 4:
                code = ""
            sheet.write(row, col, code, cell)
            value = 180 if existing else "--"
            if blank_minutes or minutes_kind in {"blank", "mulblank"}:
                value = ""
            elif minutes_kind == "zero" and not existing:
                value = 0
            elif minutes_kind == "number":
                value = 0.123456789
            sheet.write(row, col+1, value, cell)
    extra = book.add_sheet("Reference")
    extra.write(0, 0, "International text: Nguyễn · café · 日本語")
    if formula:
        extra.write(1, 0, xlwt.Formula("1+2"))
    template = folder / "synthetic_template.xls"
    book.save(str(template))
    forms = openpyxl.Workbook()
    responses = forms.active
    responses.title = "Forms"
    responses.append(["Email", "Start time", "Completion time"])
    for student_id, day, hour, minute, second in [
        (9000001, 3, 12, 50, 0),
        (9000001, 3, 13, 12, 30),
        (9000002, 3, 13, 30, 0),
        (9000003, 3, 16, 0, 0),
        (9000001, 10, 13, 5, 0),
        (9999999, 3, 13, 0, 0),
    ]:
        completed = datetime(2026, 12, day, hour, minute, second)
        responses.append([f"S{student_id}@rmit.edu.vn", completed, completed])
    forms_path = folder / "synthetic_forms.xlsx"
    forms.save(forms_path)
    (folder / "synthetic_fixture.json").write_text(json.dumps({"synthetic_only": True, "fixture_version": 1}), encoding="utf-8")
    return template, forms_path


def make_critical_inputs(folder: Path):
    """Five students; 3/12 matches, 10/12 contains only an unknown ID."""
    template, forms = make_inputs(folder)
    book = openpyxl.load_workbook(forms)
    for row in book.active.iter_rows(min_row=2):
        if row[1].value.day == 10:
            row[0].value = "S9999998@rmit.edu.vn"
    book.save(forms)
    return template, forms


def make_international_inputs(folder: Path, *, invalid=False, split=False, historical=False):
    """Fictional six-session BIFF8 roster and a Forms export with an exchange student."""
    folder.mkdir(parents=True, exist_ok=True)
    template, forms = folder / "attendance.xls", folder / "Forms\u00a0responses.xlsx"
    book = xlwt.Workbook()
    sheet = book.add_sheet("Attendance")
    style = xlwt.easyxf("borders: bottom thin; align: horiz center;")
    for i, date in enumerate(["18/11", "25/11", "02/12", "09/12", "16/12", "23/12"]):
        col = 2 + 2 * i
        sheet.write(3, col, date)
        sheet.write(4, col, "Code")
        sheet.write(4, col + 1, "Minutes")
    responses = openpyxl.Workbook()
    responses.active.append(["Email", "Start time", "Completion time", "Name", "Student ID"])
    for i in range(21):
        student, name = 9800001 + i, f"Sample Student {i+1:02d}"
        sheet.write(5+i, 0, student)
        sheet.write(5+i, 1, name)
        for col in range(2, 14, 2):
            code, minutes = ("Y", "0180") if col < 10 else ("--", "--")
            sheet.write(5+i, col, code, style)
            sheet.write(5+i, col+1, minutes, style)
        if i < 16:
            day = 9 if historical else (23 if split and i >= 8 else 16)
            check = datetime(2026, 12, day, 13, i, 30)
            domain = "student.rmit.edu.au" if i == 3 else "rmit.edu.vn"
            email = "unverified@example.org" if invalid and i == 3 else f"s{student}@{domain}"
            responses.active.append([email, check.replace(minute=0, second=0), check, name, student])
    book.add_sheet("Reference").write(0, 0, xlwt.Formula("2+3"))
    book.save(str(template))
    responses.save(forms)
    return template, forms
