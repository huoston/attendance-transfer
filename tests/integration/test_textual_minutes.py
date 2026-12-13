from datetime import time

import pytest
import xlrd

from attendance_transfer.core.attendance import ReviewSession, build_review
from attendance_transfer.core.models import ClassConfig, Decision
from attendance_transfer.excel.biff import workbook_stream
from attendance_transfer.excel.readers import read_forms, read_template, sha256
from attendance_transfer.excel.writer import authorized_changes, export_attendance
from tests.compatibility_fixtures import make_compatibility_inputs


def setup_review(tmp_path,**kwargs):
    template_path,forms=make_compatibility_inputs(tmp_path/'inputs',**kwargs)
    template=read_template(template_path)
    rows,_=build_review(template,read_forms(forms),{day:ClassConfig(time(9,30),150) for day in template.dates})
    return template,forms,ReviewSession(rows)


@pytest.mark.parametrize('raw,expected',[(150,150),(150.0,150),('150',150),(' 150 ',150),('0015',15)])
def test_existing_y_accepts_integral_numeric_or_text_minutes(tmp_path,raw,expected):
    _,_,session=setup_review(tmp_path,minutes_value=raw)
    row=session.rows[('9701001','4/2')]
    assert row.source=='Existing' and row.final==Decision('Present',expected)


@pytest.mark.parametrize('raw',[-1,'-1',12.5,'12.5','unknown',151,True,False])
def test_invalid_existing_minutes_require_review(tmp_path,raw):
    _,_,session=setup_review(tmp_path,minutes_value=raw)
    row=session.rows[('9701001','4/2')]
    assert row.source=='Unresolved' and row.final is None


def test_semantically_equivalent_manual_or_automatic_result_does_not_rewrite_text(tmp_path):
    template,forms,session=setup_review(tmp_path)
    before=sha256(template.path),sha256(forms)
    rows=list(session.rows.values())
    changes=authorized_changes(template,rows,{'4/2'})
    assert changes=={(11,2):'Y',(11,3):140}
    first,_=export_attendance(template,rows,{'4/2'},tmp_path/'output',forms,before[1])
    key=('9701002','4/2')
    session.edit(key,Decision('Late',133),'Same academic result')
    assert not session.rows[key].replacing_existing
    assert authorized_changes(template,list(session.rows.values()),{'4/2'})==changes
    second,evidence=export_attendance(template,list(session.rows.values()),{'4/2'},tmp_path/'output',forms,before[1])
    assert first.read_bytes()==second.read_bytes()
    session.reset(key)
    assert session.rows[key].source=='Automatic'
    assert authorized_changes(template,list(session.rows.values()),{'4/2'})==changes
    book=xlrd.open_workbook(second,formatting_info=True)
    sheet=book.sheet_by_index(0)
    assert sheet.cell(6,3).ctype==xlrd.XL_CELL_TEXT and sheet.cell_value(6,3)=='00133'
    assert sheet.cell_value(8,3)=='0'
    assert sheet.cell_value(5,5)=='060'
    assert book.biff_version==80 and book.sheet_names()==['Attendance','Notes']
    assert evidence['non_target_bytes_preserved']
    assert before==(sha256(template.path),sha256(forms))


def test_manual_133_export_matches_preview_preserves_other_dates_and_undo(tmp_path):
    template,forms,session=setup_review(tmp_path)
    key=('9701008','4/2')
    session.edit(key,Decision('Present',133),'Instructor correction')
    session.undo()
    assert session.rows[key].final==Decision('Absent',0)
    session.redo()
    output,evidence=export_attendance(template,list(session.rows.values()),{'4/2'},tmp_path/'output',forms,sha256(forms))
    before=xlrd.open_workbook(template.path,formatting_info=True).sheet_by_index(0)
    after=xlrd.open_workbook(output,formatting_info=True).sheet_by_index(0)
    assert after.cell_value(12,2)=='Y' and after.cell_value(12,3)==133
    for row in session.rows.values():
        if row.day=='4/2':
            assert after.cell_value(row.student.row,2)==row.final.code
            from attendance_transfer.core.minutes import normalize_minutes
            assert normalize_minutes(after.cell_value(row.student.row,3)).value==row.final.minutes
        else:
            for col in template.dates[row.day]:
                assert after.cell_value(row.student.row,col)==before.cell_value(row.student.row,col)
    assert evidence['changed_cells']==4 and evidence['non_target_bytes_preserved']
