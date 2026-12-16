from datetime import datetime, time

import pytest

from attendance_transfer.core.attendance import calculate, email_id, normalize_id
from attendance_transfer.core.models import ClassConfig, Decision


@pytest.mark.parametrize("arrival,status,minutes", [
    ("12:50:00", "Present", 180), ("13:00:00", "Present", 180),
    ("13:00:59", "Late", 180), ("13:01:00", "Late", 179),
    ("13:05:00", "Late", 175), ("13:15:30", "Late", 165),
    ("13:30:00", "Late", 150), ("14:00:00", "Late", 120),
    ("15:59:59", "Late", 1), ("16:00:00", "Absent", 0),
    ("16:15:00", "Absent", 0), (None, "Absent", 0),
])
def test_calculation_boundaries(arrival, status, minutes):
    completed = datetime.fromisoformat("2026-12-03T" + arrival) if arrival else None
    assert calculate(completed, ClassConfig()) == Decision(status, minutes)


def test_custom_duration_and_end():
    config = ClassConfig(time(9, 30), 90)
    assert config.end == time(11)
    assert calculate(datetime(2026, 1, 1, 10), config) == Decision("Late", 60)
    with pytest.raises(ValueError):
        ClassConfig(time(23), 180)


@pytest.mark.parametrize("raw", ["S0000001", "s0000001", 1, 1.0, " 0000001 "])
def test_id_equivalence(raw):
    assert normalize_id(raw) == ("0000001" if isinstance(raw, str) else "1")


@pytest.mark.parametrize("raw", [None, "name", "12.3", -1, True, 1.5])
def test_id_rejection(raw):
    with pytest.raises(ValueError):
        normalize_id(raw)


@pytest.mark.parametrize("email", ["S0000001@rmit.edu.vn", "s0000001@RMIT.EDU.VN", " 0000001@rmit.edu.vn "])
def test_email(email):
    assert email_id(email) == "0000001"


@pytest.mark.parametrize("email", ["1", "1@example.com", "person@rmit.edu.vn", None, "1@@rmit.edu.vn"])
def test_invalid_email(email):
    with pytest.raises(ValueError):
        email_id(email)


@pytest.mark.parametrize("decision", [Decision("Present", 0), Decision("Absent", 1), Decision("Late", -1), Decision("Present", 181), Decision("Present", 1.2)])
def test_invalid_decisions(decision):
    with pytest.raises(ValueError):
        decision.validate(180)


def test_manual_history_reset_and_source_preservation(reviewed):
    _, _, session, unmatched = reviewed
    key = ("9000004", "3/12")
    row = session.rows[key]
    assert row.completion is None
    session.edit(key, Decision("Present", 180), "Forgot to check in")
    assert session.rows[key].final == Decision("Present", 180)
    assert session.rows[key].completion is None
    session.edit(key, Decision("Present", 90), "Early departure")
    assert session.rows[key].final.status == "Present"
    session.undo()
    assert session.rows[key].final.minutes == 180
    session.redo()
    assert session.rows[key].final.minutes == 90
    session.reset(key)
    assert session.rows[key].final == Decision("Absent", 0)
    session.undo()
    assert session.rows[key].manual
    session.reset_all()
    assert not any(row.manual for row in session.rows.values())
    assert len(unmatched) == 1


def test_duplicate_selection_and_existing_protection(reviewed):
    _, _, session, _ = reviewed
    key = ("9000001", "3/12")
    assert session.rows[key].automatic == Decision("Late", 168)
    assert len(session.rows[key].responses) == 2
    session.use_response(key, 0)
    assert session.rows[key].final == Decision("Present", 180)
    session.reset(key)
    assert session.rows[key].final == Decision("Late", 168)
    existing = session.rows[("9000002", "3/12")]
    assert existing.source == "Existing" and existing.final.minutes == 180
    assert existing.automatic.minutes == 150


def test_recalculation_preserves_overrides_and_rejects_conflicts(reviewed):
    from attendance_transfer.core.attendance import build_review
    from attendance_transfer.excel.readers import read_forms
    template, forms_path, session, _ = reviewed
    key = ("9000004", "3/12")
    session.edit(key, Decision("Present", 170))
    rows, _ = build_review(template, read_forms(forms_path), {day: ClassConfig() for day in template.dates})
    session.merge_recalculation(rows)
    assert session.rows[key].manual and session.rows[key].final.minutes == 170
    rows, _ = build_review(template, read_forms(forms_path), {day: ClassConfig(duration=90) for day in template.dates})
    with pytest.raises(ValueError):
        session.merge_recalculation(rows)
    assert session.rows[key].final.minutes == 170


def test_totals_are_exclusive_and_date_scoped(reviewed):
    _, _, session, _ = reviewed
    before = session.totals({"3/12"})
    assert before["Total Students"] == 5
    assert (before["Present"], before["Late"], before["Absent"], before["Total Y"]) == (1, 1, 3, 2)
    session.edit(("9000004", "3/12"), Decision("Present", 60))
    after = session.totals({"3/12"})
    assert after["Present"] == 2 and after["Manual Changes"] == 1
    assert session.totals({"10/12"})["Manual Changes"] == 0
