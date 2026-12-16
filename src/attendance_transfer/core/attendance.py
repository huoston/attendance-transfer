"""Legacy-compatible calculations, identification, and review history."""

from copy import copy
import re
from datetime import datetime

from .models import AnalysisContext, ClassConfig, Decision, Resolution, Response, ReviewRow, Template
from .eligibility import analyze_responses, existing_decision
from .minutes import has_existing_record, normalize_minutes


def normalize_id(value: object) -> str:
    if isinstance(value, bool) or (isinstance(value, (int, float)) and abs(value) >= 10**15):
        raise ValueError("Invalid student ID.")
    if isinstance(value, float):
        if not value.is_integer() or abs(value) > 2**53:
            raise ValueError("Student ID is not a safe integer.")
        value = int(value)
    text = str(value).strip()
    if not re.fullmatch(r"[Ss]?[0-9]+", text):
        raise ValueError("Student ID must contain digits with an optional S prefix.")
    return text.lstrip("Ss")


STUDENT_DOMAINS = frozenset({"rmit.edu.vn", "student.rmit.edu.au"})


def email_id(value: object) -> str:
    if value is None or (isinstance(value, str) and not value.strip()):
        raise ValueError("Missing email")
    if not isinstance(value, str) or not re.fullmatch(r"[^@\s]+@[^@\s]+", value.strip()):
        raise ValueError("Invalid email")
    local, domain = value.strip().split("@")
    if not domain.isascii() or domain.lower() not in STUDENT_DOMAINS:
        raise ValueError("Unrecognized student domain")
    try:
        return normalize_id(local)
    except ValueError:
        raise ValueError("Missing or invalid student identifier in email") from None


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


def build_review(template: Template, responses: list[Response], configs: dict[str, ClassConfig], resolutions: tuple[Resolution, ...] = ()) -> tuple[list[ReviewRow], list[Response]]:
    if set(configs) != set(template.dates):
        raise ValueError("Provide class settings for every template date.")
    context = AnalysisContext(template.sha256, tuple(responses), tuple(configs.items()), tuple(template.years.items()), resolutions)
    evidence, indexed, unmatched = analyze_responses(template, responses, resolutions)
    rows = []
    for day in template.dates:
        config = configs[day]
        for student in template.students:
            found = indexed.get((student.student_id, day), [])
            automatic = calculate(found[-1].completed if found else None, config) if evidence[day].can_calculate(student.student_id) else None
            old = template.existing[(student.student_id, day)]
            final, source, warnings = automatic, "Automatic", []
            if automatic is None:
                source = "Undecided"
                if student.student_id in evidence[day].pending_ids:
                    warnings.append("Check pending response or exclusion")
            if len(found) > 1:
                warnings.append(f"{len(found)} responses; last file row selected; {len(found)-1} discarded")
            warnings.extend(dict.fromkeys(warning for response in found for warning in response.warnings))
            row = ReviewRow(student, day, config, found, automatic, old, final, source, warnings, analysis=context)
            row.pending_response = student.student_id in evidence[day].pending_ids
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

    @property
    def context(self):
        return next(iter(self.rows.values())).analysis

    def resolve(self, template: Template, number: int, student_id: str | None, reason: str = ""):
        context = self.context
        actions = {action.row: action for action in context.resolutions}
        if student_id is None:
            actions.pop(number)
        else:
            actions[number] = Resolution(number, student_id, reason, datetime.now().astimezone().isoformat(timespec="seconds"))
        rows, _ = build_review(template, context.responses, dict(context.configs), tuple(actions.values()))
        self.merge_recalculation(rows)

    def _checkpoint(self):
        self.undo_stack.append({key: copy(row) for key, row in self.rows.items()})
        self.redo_stack.clear()

    @property
    def has_manual_work(self) -> bool:
        return bool(self.rows and self.context and self.context.resolutions) or any(row.manual or row.manual_review or row.changed_at for row in self.rows.values())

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
                self._restore_default(row, preserve=True)

    @staticmethod
    def _restore_default(row: ReviewRow, preserve=False):
        row.final = row.automatic if row.automatic is not None else existing_decision(row)
        row.source = "Automatic" if row.automatic is not None else ("Existing" if row.final else "Undecided")
        if preserve and has_existing_record(*row.existing):
            row.final = existing_decision(row)
            row.source = "Existing" if row.final else "Unresolved"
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
        excluded = {a.row for a in row.analysis.resolutions if not a.student_id}
        years = {r.started.year for r in row.analysis.responses if r.day == row.day and r.row not in excluded}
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
        if row.replacing_existing:
            row.changed_at = datetime.now().astimezone().isoformat(timespec="seconds")

    def reset_all(self):
        self._checkpoint()
        for row in self.rows.values():
            if row.manual or row.changed_at:
                self._restore_default(row, preserve=True)

    def undo(self):
        if self.undo_stack:
            self.redo_stack.append({key: copy(row) for key, row in self.rows.items()})
            self.rows = self.undo_stack.pop()

    def redo(self):
        if self.redo_stack:
            self.undo_stack.append({key: copy(row) for key, row in self.rows.items()})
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
            if old.source == "Automatic" and old.changed_at and old.automatic == fresh[key].automatic:
                self._restore_default(fresh[key])
                fresh[key].changed_at = old.changed_at
            if old.manual:
                row = fresh[key]
                row.final, row.source, row.reason, row.changed_at = old.final, old.source, old.reason, old.changed_at
                row.selected_response = old.selected_response
        self.rows = fresh

    def totals(self, days: set[str]) -> dict[str, int]:
        rows = [row for row in self.rows.values() if row.day in days]
        resolved = {a.row for a in self.context.resolutions}
        issues = sum(bool(r.issue and r.row not in resolved and (not r.started or r.possible_days & days))
                     for r in self.context.responses) if days else 0
        return {
            "Total Students": len({row.student.student_id for row in rows}),
            "Present": sum(bool(row.final and row.final.status == "Present") for row in rows),
            "Late": sum(bool(row.final and row.final.status == "Late") for row in rows),
            "Absent": sum(bool(row.final and row.final.status == "Absent") for row in rows),
            "Total Y": sum(bool(row.final and row.final.code == "Y") for row in rows),
            "Manual Changes": sum(bool(row.changed_at) for row in rows),
            "Warnings": issues + sum(len(row.warnings) - int(row.pending_response) for row in rows),
            "Unresolved": sum(row.final is None for row in rows),
        }
