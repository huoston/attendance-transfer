"""Legacy-compatible calculations, identification, and review history."""

import copy
import re
from datetime import datetime

from .models import ClassConfig, Decision, Response, ReviewRow, Template


def normalize_id(value: object) -> str:
    if isinstance(value, bool):
        raise ValueError("Invalid student ID.")
    if isinstance(value, float):
        if not value.is_integer() or abs(value) > 2**53:
            raise ValueError("Student ID is not a safe integer.")
        value = int(value)
    text = str(value).strip()
    if not re.fullmatch(r"[Ss]?[0-9]+", text):
        raise ValueError("Student ID must contain digits with an optional S prefix.")
    return str(int(text.lstrip("Ss")))


def email_id(value: object) -> str:
    if not isinstance(value, str) or not re.fullmatch(r"[Ss]?[0-9]+@rmit\.edu\.vn", value.strip(), re.I):
        raise ValueError("Expected a student email at rmit.edu.vn.")
    return normalize_id(value.strip().split("@")[0])


def calculate(completed: datetime | None, config: ClassConfig) -> Decision:
    if completed is None:
        return Decision("Absent", 0)
    start = completed.replace(hour=config.start.hour, minute=config.start.minute, second=0, microsecond=0)
    elapsed = (completed - start).total_seconds() / 60
    if elapsed <= 0:
        return Decision("Present", config.duration)
    if elapsed >= config.duration:
        return Decision("Absent", 0)
    return Decision("Late", config.duration - int(elapsed))


def build_review(template: Template, responses: list[Response], configs: dict[str, ClassConfig]) -> tuple[list[ReviewRow], list[Response]]:
    indexed: dict[tuple[str, str], list[Response]] = {}
    known = {student.student_id for student in template.students}
    unmatched = []
    years: dict[str, set[int]] = {}
    for response in responses:
        years.setdefault(response.day, set()).add(response.started.year)
        if response.day in template.years and response.started.year != template.years[response.day]:
            raise ValueError("Response year does not match the template date.")
        if response.student_id not in known or response.day not in template.dates:
            unmatched.append(response)
        else:
            indexed.setdefault((response.student_id, response.day), []).append(response)
    if any(len(values) > 1 for values in years.values()):
        raise ValueError("The same day/month occurs in multiple years. Split the Forms export by year.")
    rows = []
    for day in template.dates:
        config = configs[day]
        for student in template.students:
            found = indexed.get((student.student_id, day), [])
            automatic = calculate(found[-1].completed if found else None, config)
            old = template.existing[(student.student_id, day)]
            final, source, warnings = automatic, "Automatic", []
            if len(found) > 1:
                warnings.append(f"{len(found)} responses; last file row selected; {len(found)-1} discarded")
            if old[0] not in {"", "--"}:
                try:
                    if old[0] not in {"Y", "N"} or not isinstance(old[1], (int, float)) or int(old[1]) != old[1]:
                        raise ValueError()
                    final = Decision("Absent" if old[0] == "N" else "Present", int(old[1]))
                    final.validate(config.duration)
                    source = "Existing"
                    if (final.code, final.minutes) != (automatic.code, automatic.minutes):
                        warnings.append("Existing record preserved; compare with automatic")
                except (ValueError, TypeError, OverflowError):
                    final, source = None, "Unresolved"
                    warnings.append("Unknown or invalid existing record: choose an explicit final result")
            elif old[1] not in {"", "--", 0}:
                final, source = None, "Unresolved"
                warnings.append("Minutes without an attendance code: review required")
            rows.append(ReviewRow(student, day, config, found, automatic, old, final, source, warnings))
    return rows, unmatched


class ReviewSession:
    """History uses student/date keys, never display row positions."""

    def __init__(self, rows: list[ReviewRow]):
        self.rows = {row.key: row for row in rows}
        self.undo_stack: list[dict] = []
        self.redo_stack: list[dict] = []

    def _checkpoint(self):
        self.undo_stack.append(copy.deepcopy(self.rows))
        self.redo_stack.clear()

    def edit(self, key: tuple[str, str], decision: Decision, reason: str = ""):
        row = self.rows[key]
        decision.validate(row.config.duration)
        self._checkpoint()
        row.final, row.source, row.reason = decision, "Manual", reason
        row.changed_at = datetime.now().astimezone().isoformat(timespec="seconds")

    def use_response(self, key: tuple[str, str], index: int):
        row = self.rows[key]
        if not 0 <= index < len(row.responses):
            raise ValueError("Choose a valid Forms response.")
        self._checkpoint()
        row.selected_response = index
        row.final = calculate(row.completion, row.config)
        row.source = "Selected response"
        row.changed_at = datetime.now().astimezone().isoformat(timespec="seconds")

    def reset(self, key: tuple[str, str]):
        self._checkpoint()
        row = self.rows[key]
        row.final, row.source, row.reason, row.changed_at, row.selected_response = row.automatic, "Automatic", "", "", -1

    def reset_all(self):
        self._checkpoint()
        for row in self.rows.values():
            if row.manual:
                row.final, row.source, row.reason, row.changed_at, row.selected_response = row.automatic, "Automatic", "", "", -1

    def undo(self):
        if self.undo_stack:
            self.redo_stack.append(copy.deepcopy(self.rows))
            self.rows = self.undo_stack.pop()

    def redo(self):
        if self.redo_stack:
            self.undo_stack.append(copy.deepcopy(self.rows))
            self.rows = self.redo_stack.pop()

    def merge_recalculation(self, rows: list[ReviewRow]):
        fresh = {row.key: row for row in rows}
        for key, old in self.rows.items():
            if old.manual:
                if key not in fresh:
                    raise ValueError("Manual decisions would be lost. Start a new transfer explicitly.")
                old.final.validate(fresh[key].config.duration)
                if old.source == "Selected response" and old.responses != fresh[key].responses:
                    raise ValueError("Responses changed for a manually selected check-in. Review before replacing inputs.")
        self._checkpoint()
        for key, old in self.rows.items():
            if old.manual:
                row = fresh[key]
                row.final, row.source, row.reason, row.changed_at = old.final, old.source, old.reason, old.changed_at
                row.selected_response = old.selected_response
        self.rows = fresh

    def totals(self, days: set[str]) -> dict[str, int]:
        rows = [row for row in self.rows.values() if row.day in days]
        return {
            "Total Students": len({row.student.student_id for row in rows}),
            "Present": sum(bool(row.final and row.final.status == "Present") for row in rows),
            "Late": sum(bool(row.final and row.final.status == "Late") for row in rows),
            "Absent": sum(bool(row.final and row.final.status == "Absent") for row in rows),
            "Total Y": sum(bool(row.final and row.final.code == "Y") for row in rows),
            "Manual Changes": sum(row.manual for row in rows),
            "Warnings": sum(bool(row.warnings or row.final is None) for row in rows),
        }
