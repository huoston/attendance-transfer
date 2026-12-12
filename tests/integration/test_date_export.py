from dataclasses import replace
from datetime import datetime

import openpyxl
import pytest
import xlrd

from attendance_transfer.core.attendance import ReviewSession, build_review
from attendance_transfer.core.models import ClassConfig, Decision
from attendance_transfer.excel.readers import read_forms, read_template, sha256
from attendance_transfer.excel.writer import authorized_changes, export_attendance
from tests.factories import make_critical_inputs


def prepared(tmp_path, *, empty=False):
    template_path,forms=make_critical_inputs(tmp_path/'inputs')
    if empty:
        book=openpyxl.load_workbook(forms)
        book.active.delete_rows(2,book.active.max_row)
        book.save(forms)
    template=read_template(template_path)
    rows,_=build_review(template,read_forms(forms,strict=False),{day:ClassConfig() for day in template.dates})
    return template,forms,ReviewSession(rows)


@pytest.mark.parametrize('days',[{'10/12'},{'3/12','10/12'}])
def test_invalid_date_direct_export_has_no_partial_output(tmp_path,days):
    template,forms,session=prepared(tmp_path)
    with pytest.raises(ValueError,match='10/12'):
        authorized_changes(template,list(session.rows.values()),days)
    with pytest.raises(ValueError,match='10/12'):
        export_attendance(template,list(session.rows.values()),days,tmp_path/'blocked',forms,sha256(forms))
    assert not (tmp_path/'blocked').exists()


def test_valid_date_only_preserves_invalid_date_and_inputs(tmp_path):
    template,forms,session=prepared(tmp_path)
    before=sha256(template.path),sha256(forms)
    output,evidence=export_attendance(template,list(session.rows.values()),{'3/12'},tmp_path/'output',forms,sha256(forms))
    sheet=xlrd.open_workbook(output).sheet_by_index(0)
    assert [sheet.cell_value(row,4) for row in range(5,10)]==['--']*5
    assert [sheet.cell_value(row,5) for row in range(5,10)]==['--']*5
    assert sheet.cell_value(5,2)=='Y'
    assert before==(sha256(template.path),sha256(forms))
    assert evidence['non_target_bytes_preserved']


@pytest.mark.parametrize('empty',[False,True])
def test_full_manual_date_matches_preview_and_csv(tmp_path,empty):
    template,forms,session=prepared(tmp_path,empty=empty)
    session.enable_manual_date('10/12')
    session.edit(('9000001','10/12'),Decision('Present',120),'Forms unavailable')
    with pytest.raises(ValueError,match='undecided'):
        export_attendance(template,list(session.rows.values()),{'10/12'},tmp_path/'blocked',forms,sha256(forms))
    for row in list(session.rows.values()):
        if row.day=='10/12' and row.final is None:
            session.edit(row.key,Decision('Absent',0),'Explicit instructor decision')
    output,_=export_attendance(template,list(session.rows.values()),{'10/12'},tmp_path/'output',forms,sha256(forms),True)
    sheet=xlrd.open_workbook(output).sheet_by_index(0)
    for row in session.rows.values():
        if row.day=='10/12':
            assert (sheet.cell_value(row.student.row,4),sheet.cell_value(row.student.row,5))==(row.final.code,row.final.minutes)
            assert row.completion is None
    import csv
    with output.with_suffix('.corrections.csv').open(encoding='utf-8-sig',newline='') as stream:
        data=list(csv.DictReader(stream))
    assert len(data)==5
    assert all(record['Automatic code']==record['Automatic minutes']=='' for record in data)
    assert data[0]['Final code']=='Y' and data[0]['Final minutes']=='120'
    assert sheet.cell_value(6,2)=='Y' and sheet.cell_value(6,3)==180


@pytest.mark.parametrize('mutation',['automatic','config','existing','source','manual_flag'])
def test_direct_calls_reject_inconsistent_provenance(tmp_path,mutation):
    template,forms,session=prepared(tmp_path)
    row=session.rows[('9000004','10/12')]
    if mutation=='automatic':
        row.final=row.automatic=Decision('Absent',0)
        row.source='Automatic'
    elif mutation=='config':
        row=session.rows[('9000001','3/12')]
        row.config=ClassConfig(duration=90)
    elif mutation=='existing':
        row=session.rows[('9000002','3/12')]
        row.existing=('N',0)
    elif mutation=='source':
        row=session.rows[('9000001','3/12')]
        row.source='Invented'
    else:
        row.manual_review=True
    with pytest.raises(ValueError):
        export_attendance(template,list(session.rows.values()),{'3/12','10/12'},tmp_path/'blocked',forms,sha256(forms))
    assert not (tmp_path/'blocked').exists()


def test_forms_replacement_cannot_reuse_old_analysis_even_with_updated_hash(tmp_path):
    template,forms,session=prepared(tmp_path)
    book=openpyxl.load_workbook(forms)
    book.active.cell(2,3,datetime(2026,12,3,12,55))
    book.save(forms)
    with pytest.raises(ValueError,match='Forms contents differ'):
        export_attendance(template,list(session.rows.values()),{'3/12'},tmp_path/'blocked',forms,sha256(forms))


def test_missing_hardlink_support_leaves_no_export(tmp_path,monkeypatch):
    template,forms,session=prepared(tmp_path)
    def unsupported(*args):
        raise OSError('simulated unsupported filesystem')
    monkeypatch.setattr('attendance_transfer.excel.writer.os.link',unsupported)
    with pytest.raises(OSError,match='hard links'):
        export_attendance(template,list(session.rows.values()),{'3/12'},tmp_path/'output',forms,sha256(forms))
    assert not list((tmp_path/'output').iterdir())
