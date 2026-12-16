"""Per-date decisions cannot borrow evidence or manual authority from another date."""

from dataclasses import replace
from datetime import datetime

import pytest

from attendance_transfer.core.attendance import ReviewSession, build_review
from attendance_transfer.core.eligibility import assess_dates, date_evidence, require_exportable
from attendance_transfer.core.models import ClassConfig, Decision, Response
from attendance_transfer.excel.readers import read_template
from tests.factories import make_inputs


@pytest.mark.parametrize("valid_day,days", [(3,(3,10)), (10,(3,10)), (10,(3,10,17))])
def test_evidence_is_independent_for_each_date(tmp_path, valid_day, days):
    template_path, _ = make_inputs(tmp_path, days=days)
    template = read_template(template_path)
    responses = [Response("9000001" if day == valid_day else "9999999", datetime(2026,12,day,13), datetime(2026,12,day,13), day) for day in days]
    rows, _ = build_review(template, responses, {day:ClassConfig() for day in template.dates})
    assessments = assess_dates(template, rows)
    for day in template.dates:
        current = assessments[day]
        assert current.evidence.matched_students == int(day == f"{valid_day}/12")
        assert current.eligible == (day == f"{valid_day}/12")
        if not current.eligible:
            assert current.inferred_absences == 0
            assert all(row.automatic is None for row in rows if row.day == day)


@pytest.mark.parametrize("kind,state", [("empty","NO_RESPONSES"),("unknown","NO_MATCHES"),("invalid","NO_VALID_RESPONSES"),("mixed_invalid","REVIEW_REQUIRED")])
def test_no_evidence_states_never_infer_absence(inputs, kind, state):
    template = read_template(inputs[0])
    known = Response("9000001",datetime(2026,12,10,13),datetime(2026,12,10,13),2)
    records = {"empty":[], "unknown":[replace(known,student_id="9999999")], "invalid":[replace(known,completed=None,issue="Missing completion")], "mixed_invalid":[known,replace(known,student_id="9000002",completed=None,issue="Missing completion")]}[kind]
    rows, _ = build_review(template, records, {day:ClassConfig() for day in template.dates})
    info = assess_dates(template, rows)["10/12"]
    assert info.evidence.base_state == state and not info.eligible
    assert info.inferred_absences == (3 if kind == "mixed_invalid" else 0)
    assert next(row for row in rows if row.key == ("9000002", "10/12")).final is None
    if kind == "mixed_invalid":
        assert next(row for row in rows if row.key == ("9000001", "10/12")).final.code == "Y"
    else:
        assert all(row.final is None for row in rows if row.day == "10/12")


def test_counts_distinguish_students_unknown_responses_and_duplicates(inputs):
    template = read_template(inputs[0])
    one = Response("9000001",datetime(2026,12,3,13),datetime(2026,12,3,13),2)
    evidence = date_evidence(template,[one,replace(one,row=3),replace(one,student_id="9999999",row=4)])["3/12"]
    assert (evidence.total_students,evidence.received,evidence.matched_students,evidence.unknown_responses,evidence.duplicates,evidence.invalid_responses,evidence.existing_records) == (5,3,1,1,1,0,1)
    assert evidence.automatic_allowed  # no arbitrary percentage threshold


def test_manual_authorization_complete_reset_undo_and_date_isolation(inputs):
    template = read_template(inputs[0])
    rows, _ = build_review(template, [], {day:ClassConfig() for day in template.dates})
    session = ReviewSession(rows)
    key = ("9000001","10/12")
    with pytest.raises(ValueError,match="Review manually"):
        session.edit(key,Decision("Present",120))
    session.enable_manual_date("10/12")
    session.edit(key,Decision("Present",120),"Forms unavailable")
    assert session.rows[key].completion is None
    assert not assess_dates(template,list(session.rows.values()))["10/12"].eligible
    assert not session.rows[("9000001","3/12")].manual_review
    for row in list(session.rows.values()):
        if row.day == "10/12" and row.key != key:
            session.edit(row.key,Decision("Absent",0))
    assessment = require_exportable(template,list(session.rows.values()),{"10/12"})["10/12"]
    assert assessment.state == "MANUALLY_CONFIRMED" and assessment.manual_changes == 5
    assert assessment.inferred_absences == 0
    session.reset(key)
    assert session.rows[key].final is None and session.rows[key].automatic is None
    with pytest.raises(ValueError):
        require_exportable(template,list(session.rows.values()),{"10/12"})
    session.undo()
    assert session.rows[key].final == Decision("Present",120)
    session.redo()
    assert session.rows[key].final is None
    session.undo()
    session.reset_all()
    assert all(row.final is None for row in session.rows.values() if row.day=="10/12")
    assert session.rows[("9000002","3/12")].source == "Existing"


def test_manual_mode_cancel_is_undoable_and_preserves_existing(inputs):
    template = read_template(inputs[0])
    rows, _ = build_review(template, [], {day:ClassConfig() for day in template.dates})
    session = ReviewSession(rows)
    session.enable_manual_date("3/12")
    session.edit(("9000001","3/12"),Decision("Present",100))
    session.cancel_manual_date("3/12")
    assert session.rows[("9000001","3/12")].final is None
    assert session.rows[("9000002","3/12")].final == Decision("Present",180)
    session.undo()
    assert session.rows[("9000001","3/12")].final == Decision("Present",100)
    assert session.rows[("9000001","3/12")].manual_review


def test_manual_reanalysis_and_duration_revalidation(inputs):
    template = read_template(inputs[0])
    rows, _ = build_review(template, [], {day:ClassConfig() for day in template.dates})
    session = ReviewSession(rows)
    session.enable_manual_date("10/12")
    session.edit(("9000001","10/12"),Decision("Present",120))
    fresh, _ = build_review(template, [], {day:ClassConfig(duration=150) for day in template.dates})
    session.merge_recalculation(fresh)
    assert session.rows[("9000001","10/12")].final.minutes == 120
    assert session.rows[("9000001","10/12")].manual_review
    fresh, _ = build_review(template, [], {day:ClassConfig(duration=90) for day in template.dates})
    with pytest.raises(ValueError):
        session.merge_recalculation(fresh)
    changed, _ = build_review(template,[Response("9000001",datetime(2026,12,10,13),datetime(2026,12,10,13),2)],{day:ClassConfig() for day in template.dates})
    with pytest.raises(ValueError,match="Input workbooks changed"):
        session.merge_recalculation(changed)


def test_cross_day_timestamps_quarantine_both_possible_dates(inputs):
    template = read_template(inputs[0])
    records = [Response("9000001",datetime(2026,12,3,23,59),datetime(2026,12,10,0,1),2),Response("9000002",datetime(2026,12,10,13),datetime(2026,12,10,13),3)]
    rows,_ = build_review(template,records,{day:ClassConfig() for day in template.dates})
    assert all(row.automatic is None for row in rows if row.student.student_id == "9000001")
    assert next(row for row in rows if row.key == ("9000002", "10/12")).automatic.code == "Y"
    assert all(not assessment.eligible for assessment in assess_dates(template,rows).values())


def test_selected_response_cannot_bridge_years_or_stale_class_settings(inputs):
    template = read_template(inputs[0])
    record=Response("9000001",datetime(2026,12,3,13),datetime(2026,12,3,13),2)
    rows,_=build_review(template,[record,replace(record,started=record.started.replace(year=2025),completed=record.completed.replace(year=2025),row=3)],{day:ClassConfig() for day in template.dates})
    session=ReviewSession(rows)
    session.enable_manual_date("3/12")
    with pytest.raises(ValueError,match="years"):
        session.use_response(("9000001","3/12"),0)
