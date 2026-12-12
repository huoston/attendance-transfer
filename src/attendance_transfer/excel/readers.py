"""Validate real workbook content before constructing attendance records."""

import hashlib
import re
from datetime import datetime
from pathlib import Path
from zipfile import BadZipFile

import openpyxl
import xlrd

from ..core.attendance import email_id, normalize_id
from ..core.models import Response, Student, Template


def sha256(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def parse_timestamp(value: object, field: str, row: int, epoch=openpyxl.utils.datetime.WINDOWS_EPOCH) -> datetime:
    if isinstance(value, datetime):
        result = value
    elif isinstance(value, (int, float)) and not isinstance(value, bool):
        try:
            result = openpyxl.utils.datetime.from_excel(value, epoch)
        except (ValueError, OverflowError):
            raise ValueError(f"Forms row {row}: invalid Excel timestamp in {field}.") from None
        if not isinstance(result, datetime):
            raise ValueError(f"Forms row {row}: {field} must include a date, not only a time.")
    elif isinstance(value, str):
        try:
            result = datetime.fromisoformat(value.strip())
        except ValueError:
            raise ValueError(f"Forms row {row}: {field} must be an Excel date/time or ISO YYYY-MM-DD HH:MM:SS. Ambiguous text dates are not guessed.") from None
    else:
        raise ValueError(f"Forms row {row}: missing or invalid {field}.")
    if result.tzinfo is not None:
        raise ValueError(f"Forms row {row}: timezone-aware timestamps are unsupported; export local classroom times.")
    return result


def read_forms(path: Path, *, strict: bool = True) -> list[Response]:
    """Strict callers fail on bad rows; inspection mode quarantines a known date.

    An unreadable Start time has no safe date association and always blocks the
    input. Empty but structurally valid Forms can be reviewed manually.
    """
    if path.suffix.lower() != ".xlsx":
        raise ValueError("Attendance Responses must be an .xlsx workbook.")
    try:
        book = openpyxl.load_workbook(path, read_only=True, data_only=False)
    except (BadZipFile, OSError, ValueError, KeyError) as error:
        raise ValueError("Cannot read the Forms workbook. Check that it is a valid, unencrypted .xlsx file.") from error
    try:
        sheet = book.worksheets[0]
        rows = sheet.iter_rows(values_only=True)
        headers = next(rows, ())
        required = ("Email", "Start time", "Completion time")
        clean = [str(value).strip() for value in headers]
        if any(clean.count(name) != 1 for name in required):
            raise ValueError("Forms must have exactly one Email, Start time, and Completion time column on its first sheet.")
        positions = {name: clean.index(name) for name in required}
        results = []
        for row_number, values in enumerate(rows, 2):
            if not any(value is not None for value in values):
                continue
            started = parse_timestamp(values[positions["Start time"]], "Start time", row_number, book.epoch)
            student_id, completed = "", None
            try:
                completed = parse_timestamp(values[positions["Completion time"]], "Completion time", row_number, book.epoch)
                try:
                    student_id = email_id(values[positions["Email"]])
                except ValueError:
                    raise ValueError(f"Forms row {row_number}: invalid institutional student email. Fix the input; no responses were silently discarded.") from None
                if started.date() != completed.date() or completed < started:
                    raise ValueError(f"Forms row {row_number}: start/completion dates differ or timestamps are reversed. Review this response explicitly.")
            except ValueError as error:
                if strict:
                    raise
                results.append(Response(student_id, started, completed, row_number, str(error)))
                continue
            results.append(Response(student_id, started, completed, row_number))
        if not results and strict:
            raise ValueError("The Forms workbook contains no responses. An empty or unreadable file is not evidence of absence.")
        return results
    finally:
        book.close()


def read_template(path: Path) -> Template:
    if path.suffix.lower() != ".xls":
        raise ValueError("Attendance Template must be an .xls BIFF8 workbook.")
    try:
        book = xlrd.open_workbook(path, formatting_info=True)
    except (xlrd.XLRDError, OSError, ValueError) as error:
        raise ValueError("Cannot read the attendance template. Select a valid, unencrypted Excel .xls BIFF8 file.") from error
    if book.biff_version != 80:
        raise ValueError("Only genuine Excel BIFF8 templates are supported.")
    sheet = book.sheet_by_index(0)
    if sheet.nrows < 6 or sheet.ncols < 4:
        raise ValueError("Template must have dates on row 4, Code/Minutes on row 5, and students from row 6.")
    dates, years = {}, {}
    for col in range(sheet.ncols - 1):
        if str(sheet.cell_value(4, col)).strip() != "Code":
            continue
        if str(sheet.cell_value(4, col + 1)).strip() != "Minutes":
            raise ValueError("Every Code column must be followed by Minutes.")
        cell = sheet.cell(3, col)
        if cell.ctype == xlrd.XL_CELL_DATE:
            day = xlrd.xldate_as_datetime(cell.value, book.datemode)
            key = f"{day.day}/{day.month}"
            years[key] = day.year
        elif isinstance(cell.value, str) and re.fullmatch(r"\s*\d{1,2}/\d{1,2}\s*", cell.value):
            d, m = map(int, cell.value.strip().split("/"))
            datetime(2000, m, d)
            key = f"{d}/{m}"
        else:
            raise ValueError("Template dates must be D/M, DD/MM, or Excel date cells.")
        if key in dates:
            raise ValueError("Duplicate day/month columns are ambiguous; use separate templates.")
        dates[key] = (col, col + 1)
    if not dates:
        raise ValueError("No valid attendance date columns found.")
    students, existing, seen = [], {}, set()
    for row in range(5, sheet.nrows):
        value = sheet.cell_value(row, 0)
        if value == "":
            if any(sheet.cell_value(row, c) != "" for c in range(1, sheet.ncols)):
                raise ValueError(f"Template row {row+1}: data without a student ID; unsupported footer or incomplete student.")
            continue
        try:
            student_id = normalize_id(value)
        except ValueError:
            raise ValueError(f"Template row {row+1}: invalid student ID.") from None
        if student_id in seen:
            raise ValueError(f"Template row {row+1}: duplicate normalized student ID; automatic matching is blocked.")
        seen.add(student_id)
        students.append(Student(student_id, str(sheet.cell_value(row, 1)), row))
        for day, (code, minutes) in dates.items():
            existing[(student_id, day)] = sheet.cell_value(row, code), sheet.cell_value(row, minutes)
    if not students:
        raise ValueError("No students found in the template.")
    return Template(path.resolve(), sha256(path), students, dates, existing, years)
