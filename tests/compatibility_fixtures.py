"""Fictional workbook shapes for compatibility tests, never institutional data."""

import json
import re
from datetime import datetime
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

import openpyxl
import xlwt


def set_declared_dimension(path: Path, dimension: str | None):
    """Change XML only inside a generated synthetic test workbook."""
    with ZipFile(path) as archive:
        items = {name: archive.read(name) for name in archive.namelist()}
    sheet = items["xl/worksheets/sheet1.xml"].decode("utf-8")
    replacement = f'<dimension ref="{dimension}"/>' if dimension else ""
    sheet = re.sub(r'<dimension\b[^>]*/>', replacement, sheet)
    items["xl/worksheets/sheet1.xml"] = sheet.encode("utf-8")
    with ZipFile(path, "w", ZIP_DEFLATED) as archive:
        for name, content in items.items():
            archive.writestr(name, content)


def make_compatibility_inputs(folder: Path, dimension="A1:A1", *, minutes_value=None):
    folder.mkdir(parents=True, exist_ok=True)
    book = xlwt.Workbook()
    sheet = book.add_sheet("Attendance")
    style = xlwt.easyxf("borders: left thin, right thin, top thin, bottom thin; align: horiz center;")
    sheet.write_merge(0, 0, 0, 7, "Fictional compatibility class")
    sheet.col(1).width = 7500
    for index, day in enumerate(["4/2", "11/2", "18/2"]):
        col = 2 + index * 2
        sheet.write(3, col, day)
        sheet.write(4, col, "Code")
        sheet.write(4, col + 1, "Minutes")
    existing = [("Y", "150"), ("Y", "00133"), ("Y", "105"), ("N", "0"), ("N", " 0 "), ("N", "0"), ("--", "--"), ("N", "0")]
    for index in range(8):
        row = 5 + index
        sheet.write(row, 0, 9701001 + index)
        sheet.write(row, 1, "Trần Demo Cedar" if index == 1 else f"Fictional Learner {index+1}")
        for col in [2, 4, 6]:
            code, minutes = existing[index] if col == 2 else ("Y", "060")
            if minutes_value is not None and col == 2 and index == 0:
                minutes = minutes_value
            sheet.write(row, col, code, style)
            sheet.write(row, col+1, minutes, style)
    extra = book.add_sheet("Notes")
    extra.write(0, 0, "Unicode reference — 日本語")
    extra.write(1, 0, xlwt.Formula("2+3"))
    template = folder / "fictional_template.xls"
    book.save(str(template))
    forms = openpyxl.Workbook()
    ws = forms.active
    ws.append(["Response ID", "Start time", "Completion time", "Email", "Display name", "Optional comment", "Declared student ID"])
    entries = [(9701001,4,9,30,0),(9701002,4,9,45,0),(9701002,4,9,47,30),
               (9701003,4,10,15,0),(9701004,4,12,0,0),(9701007,4,9,40,0),
               (9799999,4,9,35,0),(9799998,18,9,35,0)]
    for number,(student,day,hour,minute,second) in enumerate(entries,1):
        timestamp = datetime(2027,2,day,hour,minute,second)
        ws.append([number,timestamp,timestamp,f"S{student}@rmit.edu.vn",f"Fictional Respondent {number}","Synthetic only",f"S{student}"])
    responses = folder / "fictional_forms.xlsx"
    forms.save(responses)
    if dimension != "correct":
        set_declared_dimension(responses, dimension)
    (folder / "synthetic_fixture.json").write_text(json.dumps({"synthetic_only":True,"fixture_version":2}),encoding="utf-8")
    return template, responses
