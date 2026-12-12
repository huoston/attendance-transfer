import importlib.util
from datetime import datetime
from pathlib import Path

import pytest

from attendance_transfer.core.attendance import calculate
from attendance_transfer.core.models import ClassConfig


def test_original_calculation_regression():
    path = Path(__file__).parents[2] / "legacy" / "v1.3" / "attendance_transfer.py"
    spec = importlib.util.spec_from_file_location("isolated_legacy", path)
    legacy = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(legacy)
    # Systematically compare exact seconds around the start and end boundaries.
    for hour, minute, second in [(12, 50, 0), (13, 0, 0), (13, 0, 59), (13, 15, 30), (15, 59, 59), (16, 0, 0), (16, 15, 0)]:
        completed = datetime(2026, 12, 3, hour, minute, second)
        decision = calculate(completed, ClassConfig())
        assert (decision.code, decision.minutes) == legacy.calculate_attendance(completed, "13:00", 180)


def test_last_file_row_duplicate_policy_matches_legacy(inputs):
    import pandas as pd
    from attendance_transfer.core.attendance import build_review
    from attendance_transfer.excel.readers import read_forms, read_template
    path = Path(__file__).parents[2] / "legacy" / "v1.3" / "attendance_transfer.py"
    spec = importlib.util.spec_from_file_location("isolated_legacy_processing", path)
    legacy = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(legacy)
    template_path, forms_path = inputs
    forms = legacy.read_forms_data(str(forms_path))
    raw, columns = legacy.read_template_file(str(template_path))
    # pandas 3.x enforces dtype checks more strictly than the legacy environment.
    raw = raw.astype(object)
    output = legacy.update_attendance_data(forms, raw, columns, "13:00", 180)
    template = read_template(template_path)
    rows, _ = build_review(template, read_forms(forms_path), {day: ClassConfig() for day in template.dates})
    first = next(row for row in rows if row.key == ("9000001", "3/12"))
    assert output.iloc[5, 2] == first.automatic.code
    assert output.iloc[5, 3] == first.automatic.minutes == 168
    # Deliberate improvement: V2 preserves an existing decision by default.
    preserved = next(row for row in rows if row.key == ("9000002", "3/12"))
    assert output.iloc[6, 3] == 150 and preserved.final.minutes == 180
