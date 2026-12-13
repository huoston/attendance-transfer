from datetime import time

from attendance_transfer.core.attendance import build_review
from attendance_transfer.core.models import ClassConfig
from attendance_transfer.excel.readers import read_forms, read_template
from tests.compatibility_fixtures import make_compatibility_inputs


def test_forms_dimension_metadata_does_not_hide_response_rows(tmp_path):
    _,forms=make_compatibility_inputs(tmp_path)
    assert len(read_forms(forms))==8


def test_textual_minutes_are_preserved_as_existing_decisions(tmp_path):
    template_path,forms=make_compatibility_inputs(tmp_path,dimension="correct")
    template=read_template(template_path)
    rows,_=build_review(template,read_forms(forms),{day:ClassConfig(time(9,30),150) for day in template.dates})
    row=next(row for row in rows if row.key==("9701002","4/2"))
    assert row.source=="Existing" and row.final.minutes==133
