import pytest

from attendance_transfer.core.attendance import ReviewSession, build_review
from attendance_transfer.core.models import ClassConfig
from attendance_transfer.excel.readers import read_forms, read_template
from .factories import make_inputs


@pytest.fixture
def inputs(tmp_path):
    return make_inputs(tmp_path / "inputs")


@pytest.fixture
def reviewed(inputs):
    template_path, forms_path = inputs
    template = read_template(template_path)
    responses = read_forms(forms_path)
    rows, unmatched = build_review(template, responses, {day: ClassConfig() for day in template.dates})
    return template, forms_path, ReviewSession(rows), unmatched
