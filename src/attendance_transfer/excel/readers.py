"""Validate real workbook content before constructing attendance records."""

import hashlib
import re
import unicodedata
from datetime import datetime
from pathlib import Path
from zipfile import BadZipFile
from xml.etree.ElementTree import ParseError

import openpyxl
import xlrd

from ..core.attendance import email_id, normalize_id
from ..core.models import Response, Student, Template
from ..core.minutes import InvalidExcelValue


def normalize_header(value: object) -> str:
    if value is None:
        return ""
    text = unicodedata.normalize("NFKC", str(value)).strip().strip("\ufeff").strip()
    return " ".join(text.split()).casefold()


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
            text = value.strip()
            if not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}[T ][0-9]{2}:[0-9]{2}.*", text):
                raise ValueError
            result = datetime.fromisoformat(text)
        except ValueError:
            raise ValueError(f"Forms row {row}: {field} must be an Excel date/time or ISO YYYY-MM-DD HH:MM:SS. Ambiguous text dates are not guessed.") from None
    else:
        raise ValueError(f"Forms row {row}: missing or invalid {field}.")
    if result.tzinfo is not None:
        raise ValueError(f"Forms row {row}: timezone-aware timestamps are unsupported; export local classroom times.")
    return result


def read_forms(path: Path, *, strict: bool = True) -> list[Response]:
    """Inspection retains invalid rows, including unassignable times, for review."""
    if path.suffix.lower() != ".xlsx":
        raise ValueError("Attendance Responses must be an .xlsx workbook.")
    try:
        book = openpyxl.load_workbook(path, read_only=True, data_only=False)
    except (BadZipFile, OSError, ValueError, KeyError, ParseError) as error:
        raise ValueError("Cannot read the Forms workbook. Check that it is a valid, unencrypted .xlsx file.") from error
    try:
        if not book.worksheets:
            raise ValueError("The Forms workbook has no readable worksheets.")
        sheet = book.worksheets[0]
        # Microsoft Forms can under-declare <dimension> (including A1:A1).
        # Streaming the actual cells is authoritative; never resave the input.
        sheet.reset_dimensions()
        rows = sheet.iter_rows(values_only=True)
        headers = next(rows, ())
        required = ("Email", "Start time", "Completion time")
        clean = [normalize_header(value) for value in headers]
        if not any(clean):
            raise ValueError("The Forms workbook is empty. Select an export with column headers and responses.")
        duplicates = [name for name in required if clean.count(normalize_header(name)) > 1]
        missing = [name for name in required if normalize_header(name) not in clean]
        if duplicates:
            raise ValueError(f"The Forms workbook has duplicate required columns: {', '.join(duplicates)}. Each required column must appear exactly once.")
        if missing:
            if len(missing) == 1:
                raise ValueError(f"The Forms workbook could not be read because the required {missing[0]} column is missing.")
            raise ValueError(f"The Forms workbook is missing required columns: {', '.join(missing)}.")
        positions = {name: clean.index(normalize_header(name)) for name in required}
        declared_columns = [index for index, name in enumerate(clean) if name in {"declared student id", "student id", "student number", "your student number (sxxxxxxxx)"}]
        names = [i for i, name in enumerate(clean) if name in {"name", "display name", "full name"}]
        if len(declared_columns) > 1:
            raise ValueError("Multiple student ID columns. Provide one declared student identifier.")
        results = []
        for row_number, values in enumerate(rows, 2):
            if not any(value is not None for value in values):
                continue
            def value_at(index):
                return values[index] if index < len(values) else None
            issues, warnings = [], []
            started = completed = None
            for field in ("Start time", "Completion time"):
                try:
                    timestamp = parse_timestamp(value_at(positions[field]), field, row_number, book.epoch)
                    if field == "Start time":
                        started = timestamp
                    else:
                        completed = timestamp
                except ValueError as error:
                    issues.append(str(error))
            if started and completed:
                if started.date() != completed.date():
                    issues.append("Start and completion dates differ (possible midnight crossing)")
                elif completed < started:
                    issues.append("Completion time precedes Start time")
            email = value_at(positions["Email"])
            student_id = declared_id = unverified_id = ""
            try:
                student_id = email_id(email)
            except ValueError as error:
                issues.append(str(error))
                if isinstance(email, str) and email.count("@") == 1:
                    local = email.strip().split("@")[0]
                    if re.fullmatch(r"[Ss]?[0-9]+", local):
                        unverified_id = normalize_id(local)
            declared = value_at(declared_columns[0]) if declared_columns else None
            if declared not in {None, ""}:
                try:
                    declared_id = normalize_id(declared)
                    if student_id and declared_id != student_id:
                        issues.append("Conflicting identifiers: email and declared student ID differ")
                except ValueError:
                    warnings.append(f"Forms row {row_number}: invalid declared student ID")
            if issues and strict:
                raise ValueError(f"Forms row {row_number}: " + ". ".join(issues))
            name = value_at(names[0]) if len(names) == 1 else None
            results.append(Response(student_id, started, completed, row_number, ". ".join(issues),
                                    tuple(warnings), str(email or ""), str(name or ""),
                                    str(declared) if declared is not None else "", declared_id, unverified_id))
        if not results and strict:
            raise ValueError("The Forms workbook contains no responses. An empty or unreadable file is not evidence of absence.")
        return results
    except (ParseError, BadZipFile, KeyError) as error:
        raise ValueError("The Forms worksheet content is corrupted or incomplete and could not be read.") from error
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
            try:
                text = str(cell.value).strip()
                day = datetime.strptime(text, "%Y-%m-%d" if "-" in text else "%d/%m/%Y")
            except ValueError:
                raise ValueError("Template dates must be D/M, D/M/YYYY, YYYY-MM-DD, or Excel date cells.") from None
            key = f"{day.day}/{day.month}"
            years[key] = day.year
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
            if sheet.cell_type(row, 0) not in {xlrd.XL_CELL_TEXT, xlrd.XL_CELL_NUMBER}:
                raise ValueError
            student_id = normalize_id(value)
        except ValueError:
            raise ValueError(f"Template row {row+1}: invalid student ID.") from None
        if student_id in seen:
            raise ValueError(f"Template row {row+1}: duplicate normalized student ID; automatic matching is blocked.")
        seen.add(student_id)
        students.append(Student(student_id, str(sheet.cell_value(row, 1)), row))
        for day, (code, minutes) in dates.items():
            cell = sheet.cell(row, minutes)
            raw = bool(cell.value) if cell.ctype == xlrd.XL_CELL_BOOLEAN else (InvalidExcelValue("Excel error", cell.value) if cell.ctype == xlrd.XL_CELL_ERROR else cell.value)
            existing[(student_id, day)] = sheet.cell_value(row, code), raw
    if not students:
        raise ValueError("No students found in the template.")
    return Template(path.resolve(), sha256(path), students, dates, existing, years)
