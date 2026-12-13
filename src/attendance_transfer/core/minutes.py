"""Semantic minutes without changing the original Excel representation."""

import math
import re
from dataclasses import dataclass


@dataclass(frozen=True)
class MinutesValue:
    state: str
    value: int | None = None

    @property
    def valid(self) -> bool:
        return self.state in {"zero", "value"}


@dataclass(frozen=True)
class InvalidExcelValue:
    kind: str
    code: int


def normalize_minutes(raw: object) -> MinutesValue:
    if raw is None:
        return MinutesValue("empty")
    if isinstance(raw, bool):
        return MinutesValue("invalid")
    if isinstance(raw, str):
        text = raw.strip()
        if not text:
            return MinutesValue("empty")
        if text == "--":
            return MinutesValue("placeholder")
        if not re.fullmatch(r"[0-9]+", text):
            return MinutesValue("invalid")
        try:
            value = int(text)
        except ValueError:
            return MinutesValue("invalid")
    elif isinstance(raw, int):
        value = raw
    elif isinstance(raw, float) and math.isfinite(raw) and raw.is_integer():
        value = int(raw)
    else:
        return MinutesValue("invalid")
    if value < 0:
        return MinutesValue("invalid")
    return MinutesValue("zero" if value == 0 else "value", value)


def same_attendance(existing: tuple[object, object], code: str, minutes: int) -> bool:
    parsed = normalize_minutes(existing[1])
    return existing[0] == code and parsed.valid and parsed.value == minutes


def has_existing_record(code: object, raw_minutes: object) -> bool:
    parsed = normalize_minutes(raw_minutes)
    return code not in {"", "--"} or parsed.state not in {"empty", "placeholder", "zero"}


def raw_equal(left: object, right: object) -> bool:
    """Raw NaN is invalid attendance, but a stable unchanged workbook value."""
    if isinstance(left, float) and isinstance(right, float) and math.isnan(left) and math.isnan(right):
        return True
    if isinstance(left, tuple) and isinstance(right, tuple):
        return len(left) == len(right) and all(raw_equal(a, b) for a, b in zip(left, right))
    return left == right
