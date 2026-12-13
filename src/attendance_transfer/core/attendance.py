"""Legacy-compatible calculations, identification, and review history."""

import copy
import re
from datetime import datetime

from .models import AnalysisContext, ClassConfig, Decision, Response, ReviewRow, Template
from .eligibility import date_evidence, existing_decision, response_issue
from .minutes import normalize_minutes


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
    if set(configs) != set(template.dates):
        raise ValueError("Provide class settings for every template date.")
    context = AnalysisContext(template.sha256, tuple(responses), tuple(configs.items()), tuple(template.years.items()))
    evidence = date_evidence(template, responses)
    indexed: dict[tuple[str, str], list[Response]] = {}
    known = {student.student_id for student in template.students}
    unmatched = []
    for response in responses:
        if response_issue(response) or response.student_id not in known or response.day not in template.dates:
            unmatched.append(response)
        else:
            indexed.setdefault((response.student_id, response.day), []).append(response)
    rows = []
    for day in template.dates:
        config = configs[day]
        for student in template.students:
            found = indexed.get((student.student_id, day), [])
            automatic = calculate(found[-1].completed if found else None, config) if evidence[day].automatic_allowed else None
            old = template.existing[(student.student_id, day)]
            final, source, warnings = automatic, "Automatic", []
            if automatic is None:
                source = "Undecided"
                warnings.append("Automatic attendance disabled for this date; manual review required")
            warnings.extend(evidence[day].issues)
            if len(found) > 1:
                warnings.append(f"{len(found)} responses; last file row selected; {len(found)-1} discarded")
            warnings.extend(dict.fromkeys(warning for response in found for warning in response.warnings))
            row = ReviewRow(student, day, config, found, automatic, old, final, source, warnings, analysis=context)
            if old[0] not in {"", "--"}:
                preserved = existing_decision(row)
                if preserved is not None:
                    final = preserved
                    source = "Existing"
                    if automatic and (final.code, final.minutes) != (automatic.code, automatic.minutes):
                        warnings.append("Existing record preserved; compare with automatic")
                else:
                    final, source = None, "Unresolved"
                    warnings.append("Unknown or invalid existing record: choose an explicit final result")
            elif normalize_minutes(old[1]).state not in {"empty", "placeholder", "zero"}:
                final, source = None, "Unresolved"
                warnings.append("Minutes without an attendance code: review required")
            row.final, row.source = final, source
            rows.append(row)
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

    @property
    def has_manual_work(self) -> bool:
        return any(row.manual or row.manual_review for row in self.rows.values())

    def enable_manual_date(self, day: str):
        selected = [row for row in self.rows.values() if row.day == day]
        if not selected:
            raise ValueError("Choose a template date.")
        self._checkpoint()
        for row in selected:
            row.manual_review = True

    def cancel_manual_date(self, day: str):
        self._checkpoint()
        for row in self.rows.values():
            if row.day == day:
                row.manual_review = False
                self._restore_default(row)

    @staticmethod
    def _restore_default(row: ReviewRow):
        row.final = row.automatic if row.automatic is not None else existing_decision(row)
        row.source = "Automatic" if row.automatic is not None else ("Existing" if row.final else "Undecided")
        row.reason, row.changed_at, row.selected_response = "", "", -1

    def edit(self, key: tuple[str, str], decision: Decision, reason: str = ""):
        row = self.rows[key]
        if row.automatic is None and not row.manual_review:
            raise ValueError(f"{row.day}: choose Review manually before assigning attendance.")
        decision.validate(row.config.duration)
        self._checkpoint()
        row.final, row.source, row.reason = decision, "Manual", reason
        row.changed_at = datetime.now().astimezone().isoformat(timespec="seconds")

    def use_response(self, key: tuple[str, str], index: int):
        row = self.rows[key]
        if row.automatic is None and not row.manual_review:
            raise ValueError(f"{row.day}: choose Review manually before selecting a response.")
        if not 0 <= index < len(row.responses):
            raise ValueError("Choose a valid Forms response.")
        years = {response.started.year for response in row.analysis.responses if response.day == row.day}
        expected_year = dict(row.analysis.template_years).get(row.day)
        if len(years) > 1 or (expected_year is not None and row.responses[index].started.year != expected_year):
            raise ValueError("Resolve ambiguous or mismatched years in Forms before selecting a recorded response. You may still enter an explicit manual decision.")
        self._checkpoint()
        row.selected_response = index
        row.final = calculate(row.completion, row.config)
        row.source = "Selected response"
        row.changed_at = datetime.now().astimezone().isoformat(timespec="seconds")

    def reset(self, key: tuple[str, str]):
        self._checkpoint()
        row = self.rows[key]
        self._restore_default(row)

    def reset_all(self):
        self._checkpoint()
        for row in self.rows.values():
            if row.manual:
                self._restore_default(row)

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
        old_context = next(iter(self.rows.values())).analysis if self.rows else None
        new_context = next(iter(fresh.values())).analysis if fresh else None
        if self.has_manual_work and old_context and new_context and (old_context.template_hash != new_context.template_hash or old_context.responses != new_context.responses):
            raise ValueError("Input workbooks changed. Confirm discarding manual decisions before replacing them.")
        for key, old in self.rows.items():
            if old.manual:
                if key not in fresh:
                    raise ValueError("Manual decisions would be lost. Start a new transfer explicitly.")
                old.final.validate(fresh[key].config.duration)
                if old.source == "Selected response" and old.responses != fresh[key].responses:
                    raise ValueError("Responses changed for a manually selected check-in. Review before replacing inputs.")
                if old.source == "Selected response" and old.config != fresh[key].config:
                    raise ValueError("Class settings changed for a selected response. Reset or select the response again before reanalysis.")
        self._checkpoint()
        for key, old in self.rows.items():
            if old.manual_review and key in fresh:
                fresh[key].manual_review = True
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
