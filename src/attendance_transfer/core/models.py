"""Stable row identity and immutable attendance decisions."""

from dataclasses import dataclass, field
from datetime import datetime, time, timedelta
from pathlib import Path


@dataclass(frozen=True)
class ClassConfig:
    start: time = time(13)
    duration: int = 180

    def __post_init__(self):
        if not isinstance(self.start, time) or self.start.tzinfo is not None or self.start.second or self.start.microsecond:
            raise ValueError("Class start must be a local HH:MM time with no seconds or timezone.")
        if type(self.duration) is not int or not 1 <= self.duration <= 1440:
            raise ValueError("Class duration must be an integer from 1 to 1440 minutes.")
        if self.start.hour * 60 + self.start.minute + self.duration > 1440:
            raise ValueError("Classes crossing midnight require separate daily sessions.")

    @property
    def end(self) -> time:
        return (datetime.combine(datetime(2000, 1, 1), self.start) + timedelta(minutes=self.duration)).time()


@dataclass(frozen=True)
class Decision:
    status: str
    minutes: int

    @property
    def code(self) -> str:
        return "N" if self.status == "Absent" else "Y"

    def validate(self, duration: int) -> None:
        if self.status not in {"Present", "Late", "Absent"}:
            raise ValueError("Choose Present, Late, or Absent.")
        if type(self.minutes) is not int or not 0 <= self.minutes <= duration:
            raise ValueError(f"Minutes must be an integer from 0 to {duration}.")
        if (self.status == "Absent") != (self.minutes == 0):
            raise ValueError("Absent requires zero minutes; Present and Late require positive minutes.")


@dataclass(frozen=True)
class Student:
    student_id: str
    name: str
    row: int


@dataclass(frozen=True)
class Response:
    student_id: str
    started: datetime | None
    completed: datetime | None
    row: int
    issue: str = ""
    warnings: tuple[str, ...] = ()

    email: str = ""
    name: str = ""
    declared: str = ""
    declared_id: str = ""
    unverified_id: str = ""

    @property
    def day(self) -> str:
        return f"{self.started.day}/{self.started.month}" if self.started else "Unknown date"

    @property
    def possible_days(self):
        dates = {self.day}
        if self.completed:
            dates.add(f"{self.completed.day}/{self.completed.month}")
        return dates


@dataclass(frozen=True)
class Resolution:
    row: int
    student_id: str  # Empty for an explicit exclusion.
    reason: str
    changed_at: str


@dataclass
class Template:
    path: Path
    sha256: str
    students: list[Student]
    dates: dict[str, tuple[int, int]]
    existing: dict[tuple[str, str], tuple[object, object]]
    years: dict[str, int] = field(default_factory=dict)


@dataclass(frozen=True)
class AnalysisContext:
    """Immutable inputs/settings that produced the review, shared by all rows."""

    template_hash: str
    responses: tuple[Response, ...]
    configs: tuple[tuple[str, ClassConfig], ...]
    template_years: tuple[tuple[str, int], ...] = ()
    resolutions: tuple[Resolution, ...] = ()


@dataclass(frozen=True)
class DateEvidence:
    day: str
    total_students: int
    received: int
    matched_students: int
    unknown_responses: int
    duplicates: int
    invalid_responses: int
    existing_records: int
    base_state: str
    issues: tuple[str, ...] = ()
    pending_ids: frozenset[str] = frozenset()
    year_issue: bool = False
    latest: datetime | None = None
    excluded: int = 0

    def can_calculate(self, student_id: str) -> bool:
        return bool(self.matched_students and not self.year_issue and student_id not in self.pending_ids)

    @property
    def automatic_allowed(self) -> bool:
        return self.base_state == "VALID"


@dataclass(frozen=True)
class DateAssessment:
    evidence: DateEvidence
    state: str
    manual_changes: int
    inferred_absences: int
    undecided: int
    eligible: bool
    errors: tuple[str, ...]


@dataclass
class ReviewRow:
    student: Student
    day: str
    config: ClassConfig
    responses: list[Response]
    automatic: Decision | None
    existing: tuple[object, object]
    final: Decision | None
    source: str = "Automatic"
    warnings: list[str] = field(default_factory=list)
    reason: str = ""
    changed_at: str = ""
    selected_response: int = -1
    analysis: AnalysisContext | None = None
    manual_review: bool = False
    pending_response: bool = False

    @property
    def key(self) -> tuple[str, str]:
        return self.student.student_id, self.day

    @property
    def completion(self) -> datetime | None:
        return self.responses[self.selected_response].completed if self.responses else None

    @property
    def manual(self) -> bool:
        return self.source in {"Manual", "Selected response"}

    @property
    def replacing_existing(self) -> bool:
        from .minutes import same_attendance
        code, minutes = self.existing
        return bool(self.final and code not in {"", "--"} and not same_attendance(self.existing, self.final.code, self.final.minutes))
