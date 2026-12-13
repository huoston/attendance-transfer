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
        declared_columns = [index for index, name in enumerate(clean) if name in {"declared student id", "your student number (sxxxxxxxx)"}]
        results = []
        for row_number, values in enumerate(rows, 2):
            if not any(value is not None for value in values):
                continue
            def value_at(index):
                return values[index] if index < len(values) else None
            started = parse_timestamp(value_at(positions["Start time"]), "Start time", row_number, book.epoch)
            student_id, completed = "", None
            try:
                completed = parse_timestamp(value_at(positions["Completion time"]), "Completion time", row_number, book.epoch)
                try:
                    student_id = email_id(value_at(positions["Email"]))
                except ValueError:
                    raise ValueError(f"Forms row {row_number}: invalid institutional student email. Fix the input; no responses were silently discarded.") from None
                if started.date() != completed.date() or completed < started:
                    raise ValueError(f"Forms row {row_number}: start/completion dates differ or timestamps are reversed. Review this response explicitly.")
            except ValueError as error:
                if strict:
                    raise
                results.append(Response(student_id, started, completed, row_number, str(error)))
                continue
            warnings = []
            if len(declared_columns) == 1 and value_at(declared_columns[0]) not in {None, ""}:
                try:
                    declared = normalize_id(value_at(declared_columns[0]))
                    if declared != student_id:
                        warnings.append(f"Forms row {row_number}: declared student ID differs from institutional email; email ID retained.")
                except ValueError:
                    warnings.append(f"Forms row {row_number}: declared student ID is invalid; institutional email ID retained.")
            results.append(Response(student_id, started, completed, row_number, warnings=tuple(warnings)))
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
            cell = sheet.cell(row, minutes)
            raw = bool(cell.value) if cell.ctype == xlrd.XL_CELL_BOOLEAN else (InvalidExcelValue("Excel error", cell.value) if cell.ctype == xlrd.XL_CELL_ERROR else cell.value)
            existing[(student_id, day)] = sheet.cell_value(row, code), raw
    if not students:
        raise ValueError("No students found in the template.")
    return Template(path.resolve(), sha256(path), students, dates, existing, years)
