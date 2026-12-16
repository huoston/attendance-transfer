"""Validate a private copy and publish exclusively to a new filename."""

import csv
import io
import os
import shutil
import tempfile
from datetime import datetime
from pathlib import Path

import olefile
import xlrd

from ..core.models import ReviewRow, Template
from ..core.eligibility import require_exportable
from ..core.minutes import normalize_minutes, raw_equal
from .biff import preflight_template, patch_stream, verify_stream, workbook_stream
from .readers import read_forms, read_template, sha256


def authorized_changes(template: Template, rows: list[ReviewRow], days: set[str]) -> dict:
    require_exportable(template, rows, days)
    if not days or not days <= template.dates.keys():
        raise ValueError("Select at least one valid template date.")
    expected = {(student.student_id, day) for student in template.students for day in days}
    selected = [row for row in rows if row.day in days]
    if {row.key for row in selected} != expected or len(selected) != len(expected):
        raise ValueError("The review does not contain exactly one result per student and selected date.")
    changes = {}
    students = {student.student_id: student for student in template.students}
    for row in selected:
        if row.student != students[row.student.student_id]:
            raise ValueError("Review student coordinates differ from the template.")
        if row.final is None:
            raise ValueError("Resolve unknown existing records before exporting.")
        row.final.validate(row.config.duration)
        if row.source == "Existing":
            continue
        for index, (col, old, value) in enumerate(zip(template.dates[row.day], row.existing, (row.final.code, row.final.minutes))):
            parsed = normalize_minutes(old) if index == 1 else None
            equal = parsed.valid and parsed.value == value if parsed else old == value
            if not equal:
                changes[(row.student.row, col)] = value
    return changes


def validate_output(template: Path, output: Path, changes: dict) -> dict:
    name, before_stream = workbook_stream(template)
    new_name, after_stream = workbook_stream(output)
    if name != new_name:
        raise ValueError("Workbook stream changed its name.")
    verify_stream(before_stream, after_stream, changes)
    with olefile.OleFileIO(template) as before, olefile.OleFileIO(output) as after:
        if before.listdir() != after.listdir():
            raise ValueError("Compound file streams changed.")
        for stream in before.listdir():
            if stream != [name] and before.openstream(stream).read() != after.openstream(stream).read():
                raise ValueError("A non-workbook stream changed.")
    original = xlrd.open_workbook(template, formatting_info=True)
    generated = xlrd.open_workbook(output, formatting_info=True)
    if generated.biff_version != 80 or original.sheet_names() != generated.sheet_names():
        raise ValueError("Excel format or sheet names changed.")
    checked = 0
    for index in range(original.nsheets):
        left, right = original.sheet_by_index(index), generated.sheet_by_index(index)
        if (left.nrows, left.ncols, left.merged_cells) != (right.nrows, right.ncols, right.merged_cells):
            raise ValueError("Worksheet dimensions or merged cells changed.")
        for row in range(left.nrows):
            for col in range(left.ncols):
                a, b = left.cell(row, col), right.cell(row, col)
                if a.xf_index != b.xf_index:
                    raise ValueError("Cell formatting changed.")
                expected = changes.get((row, col), a.value) if index == 0 else a.value
                if not raw_equal(b.value, expected):
                    raise ValueError(f"Cell verification failed at sheet {index+1}, R{row+1}C{col+1}.")
                if (index != 0 or (row, col) not in changes) and a.ctype != b.ctype:
                    raise ValueError("An unauthorized cell type changed.")
                checked += 1
    # Recreate the exact expected compound file to detect changes to headers,
    # storage metadata, slack bytes, or streams outside the authorized patch.
    expected_file = io.BytesIO(template.read_bytes())
    with olefile.OleFileIO(expected_file, write_mode=True) as expected_ole:
        expected_ole.write_stream(name, after_stream)
    if expected_file.getvalue() != output.read_bytes():
        raise ValueError("Unauthorized compound-file byte changes.")
    return {"biff_version": 80, "checked_cells": checked, "changed_cells": len(changes), "non_target_bytes_preserved": True, "sha256": sha256(output)}


def export_attendance(template: Template, rows: list[ReviewRow], days: set[str], folder: Path, forms_path: Path, forms_hash: str, correction_report: bool = False) -> tuple[Path, dict]:
    if sha256(template.path) != template.sha256 or sha256(forms_path) != forms_hash:
        raise ValueError("An input file changed after analysis. Reimport it before exporting.")
    current_template = read_template(template.path)
    if (current_template.path, current_template.sha256, current_template.students, current_template.dates, current_template.years) != (template.path, template.sha256, template.students, template.dates, template.years) or current_template.existing.keys() != template.existing.keys() or any(not raw_equal(value, template.existing[key]) for key, value in current_template.existing.items()):
        raise ValueError("Template structure differs from the analysis inputs. Reimport before exporting.")
    blocked = preflight_template(current_template)
    if any(blocked.get(day) for day in days):
        raise ValueError("Unsupported BIFF8 attendance cells. " + " ".join(error for day in days for error in blocked.get(day, ())))
    changes = authorized_changes(template, rows, days)
    current_responses = tuple(read_forms(forms_path, strict=False))
    if rows[0].analysis.responses != current_responses:
        raise ValueError("Forms contents differ from the analysis inputs. Reanalyze before exporting.")
    stream_name, original_stream = workbook_stream(template.path)
    modified, _ = patch_stream(original_stream, changes)
    folder.mkdir(parents=True, exist_ok=True)
    handle, temporary_name = tempfile.mkstemp(prefix=".attendance-", suffix=".tmp.xls", dir=folder)
    os.close(handle)
    temporary = Path(temporary_name)
    published = None
    try:
        shutil.copyfile(template.path, temporary)
        with olefile.OleFileIO(temporary, write_mode=True) as book:
            book.write_stream(stream_name, modified)
        validation = validate_output(template.path, temporary, changes)
        if sha256(template.path) != template.sha256 or sha256(forms_path) != forms_hash:
            raise ValueError("An input changed during export; no output was published.")
        stem = f"{template.path.stem}_updated_{datetime.now():%Y%m%d_%H%M%S}"
        for number in range(10000):
            target = folder / f"{stem}{'_' + str(number) if number else ''}.xls"
            try:
                # Linking is atomic and refuses collisions. The validated bytes
                # become visible all at once, on the same filesystem.
                os.link(temporary, target)
                published = target
                break
            except FileExistsError:
                continue
            except OSError as error:
                raise OSError("The output folder must support atomic hard links (NTFS/APFS). Choose a local folder; no file was overwritten.") from error
        if published is None:
            raise OSError("Cannot create a unique export filename.")
        if correction_report:
            try:
                write_corrections(published.with_suffix(".corrections.csv"), rows, days)
            except (OSError, UnicodeError):
                validation["report_warning"] = "Attendance exported successfully, but the optional correction report could not be saved."
        return published, validation
    finally:
        temporary.unlink(missing_ok=True)


def write_corrections(path: Path, rows: list[ReviewRow], days: set[str]):
    def safe(value):
        text = str(value)
        return "'" + text if text.startswith(("=", "+", "-", "@", "\t", "\r", "\n")) else text
    with path.open("x", encoding="utf-8-sig", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(["Date", "Student ID", "Automatic code", "Automatic minutes", "Existing code", "Existing minutes", "Final code", "Final minutes", "Reason", "Changed at", "Forms row", "Action"])
        for row in rows:
            if row.day in days and (row.manual or row.changed_at):
                writer.writerow([safe(value) for value in (row.day, row.student.student_id, row.automatic.code if row.automatic else "", row.automatic.minutes if row.automatic else "", *row.existing, row.final.code, row.final.minutes, row.reason, row.changed_at, row.responses[row.selected_response].row if row.source == "Selected response" else "", row.source)])
        context = rows[0].analysis
        originals = {r.row: r for r in context.responses}
        for action in context.resolutions:
            record = originals[action.row]
            if not record.started or record.possible_days & days:
                writer.writerow([safe(value) for value in (record.day, action.student_id, "", "", "", "", "", "",
                                                            action.reason, action.changed_at, action.row,
                                                            "Matched" if action.student_id else "Excluded")])
