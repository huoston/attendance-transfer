"""Regression reproduced against the independently audited 2.0.0 commit."""

import pytest

from attendance_transfer.core.attendance import build_review
from attendance_transfer.core.models import ClassConfig
from attendance_transfer.excel.readers import read_forms, read_template, sha256
from attendance_transfer.excel.writer import export_attendance
from tests.factories import make_critical_inputs


def critical_review(tmp_path):
    template_path, forms = make_critical_inputs(tmp_path / "inputs")
    template = read_template(template_path)
    rows, _ = build_review(template, read_forms(forms), {day: ClassConfig() for day in template.dates})
    return template, forms, rows


def test_no_automatic_absences_on_unmatched_date(tmp_path):
    _, _, rows = critical_review(tmp_path)
    unsupported = [row for row in rows if row.day == "10/12"]
    assert len(unsupported) == 5
    assert all(row.final is None and row.automatic is None for row in unsupported)


def test_direct_export_cannot_use_another_dates_matches(tmp_path):
    template, forms, rows = critical_review(tmp_path)
    with pytest.raises(ValueError, match="10/12"):
        export_attendance(template, rows, {"3/12", "10/12"}, tmp_path / "output", forms, sha256(forms))
    assert not list((tmp_path / "output").glob("*.xls"))
