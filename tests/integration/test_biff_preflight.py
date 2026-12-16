import openpyxl
import olefile
import pytest
import xlrd

from attendance_transfer.core.attendance import ReviewSession, build_review
from attendance_transfer.core.models import ClassConfig, Decision
from attendance_transfer.excel.biff import cell_records, patch_stream, preflight_template, workbook_stream
from attendance_transfer.excel.readers import read_forms, read_template, sha256
from attendance_transfer.excel.writer import export_attendance
from tests.factories import make_inputs


@pytest.mark.parametrize('kind,opcode,supported',[('placeholder',0xFD,True),('zero',0x27E,True),('number',0x203,True),('blank',0x201,False),('mulblank',0xBE,False)])
def test_preflight_and_independent_export_for_real_biff_encodings(tmp_path,kind,opcode,supported):
    template_path,forms=make_inputs(tmp_path/'inputs',minutes_kind=kind,formula=True,padded_dates=True)
    template=read_template(template_path)
    _,stream=workbook_stream(template_path)
    assert cell_records(stream)[(5,3)][1]==opcode
    compatibility=preflight_template(template)
    assert (not compatibility['3/12'])==supported
    rows,_=build_review(template,read_forms(forms),{day:ClassConfig() for day in template.dates})
    session=ReviewSession(rows)
    if kind=='number' or not supported:
        for row in rows:
            if row.day=='3/12' and (kind=='number' or row.final is None):
                session.edit(row.key,Decision('Present',120))
    if not supported:
        with pytest.raises(ValueError,match='blank|supported'):
            export_attendance(template,list(session.rows.values()),{'3/12'},tmp_path/'blocked',forms,sha256(forms))
        assert not (tmp_path/'blocked').exists()
        return
    output,evidence=export_attendance(template,list(session.rows.values()),{'3/12'},tmp_path/'output',forms,sha256(forms))
    original=xlrd.open_workbook(template_path,formatting_info=True)
    generated=xlrd.open_workbook(output,formatting_info=True)
    assert original.sheet_names()==generated.sheet_names()
    assert vars(original.sheet_by_index(0).colinfo_map[1])==vars(generated.sheet_by_index(0).colinfo_map[1])
    assert generated.sheet_by_index(0).cell_value(6,1)=='Nguyễn Văn Demo'
    assert evidence['non_target_bytes_preserved']


def test_existing_n_is_preserved_and_manual_override_is_explicit(tmp_path):
    template_path,forms=make_inputs(tmp_path/'inputs')
    name,stream=workbook_stream(template_path)
    modified,_=patch_stream(stream,{(6,2):'N',(6,3):0})
    with olefile.OleFileIO(template_path,write_mode=True) as book:
        book.write_stream(name,modified)
    template=read_template(template_path)
    rows,_=build_review(template,read_forms(forms),{day:ClassConfig() for day in template.dates})
    session=ReviewSession(rows)
    assert session.rows[('9000002','3/12')].final==Decision('Absent',0)
    output,_=export_attendance(template,rows,{'3/12'},tmp_path/'output',forms,sha256(forms))
    assert xlrd.open_workbook(output).sheet_by_index(0).cell_value(6,2)=='N'
    session.edit(('9000002','3/12'),Decision('Present',130),'Instructor correction')
    output,_=export_attendance(template,list(session.rows.values()),{'3/12'},tmp_path/'output',forms,sha256(forms))
    assert xlrd.open_workbook(output).sheet_by_index(0).cell_value(6,3)==130


@pytest.mark.parametrize('mutation',['invalid_email','missing_completion','ambiguous_completion','cross_day'])
def test_inspection_counts_invalid_rows_without_inferring_absence(tmp_path,mutation):
    template_path,forms=make_inputs(tmp_path/'inputs')
    book=openpyxl.load_workbook(forms)
    sheet=book.active
    if mutation=='invalid_email':
        sheet.cell(2,1,'invalid@example.com')
    elif mutation=='missing_completion':
        sheet.cell(2,3).value=None
    elif mutation=='ambiguous_completion':
        sheet.cell(2,3,'03/12/26 13:00')
    else:
        from datetime import datetime
        sheet.cell(2,2,datetime(2026,12,3,23,59))
        sheet.cell(2,3,datetime(2026,12,10,0,1))
    book.save(forms)
    with pytest.raises(ValueError):
        read_forms(forms)
    records=read_forms(forms,strict=False)
    template=read_template(template_path)
    from attendance_transfer.core.eligibility import date_evidence
    evidence=date_evidence(template,records)
    assert evidence['3/12'].invalid_responses==1
    rows,_=build_review(template,records,{day:ClassConfig() for day in template.dates})
    assert next(row for row in rows if row.key == ("9000002", "3/12")).automatic.minutes == 150
    affected = "9000004" if mutation == "invalid_email" else "9000001"
    assert next(row for row in rows if row.key == (affected, "3/12")).automatic is None


def test_numeric_forms_timestamps_and_explicit_template_year(tmp_path):
    from datetime import datetime
    template_path,forms=make_inputs(tmp_path/'inputs',numeric_date=True)
    book=openpyxl.load_workbook(forms)
    for row in book.active.iter_rows(min_row=2):
        for cell in row[1:3]:
            cell.value=openpyxl.utils.datetime.to_excel(cell.value,book.epoch)
            cell.number_format='General'
    book.save(forms)
    responses=read_forms(forms)
    assert responses[0].started==datetime(2026,12,3,12,50)
    template=read_template(template_path)
    assert template.years=={'3/12':2026,'10/12':2026}
    from dataclasses import replace
    wrong=[replace(response,started=response.started.replace(year=2025),completed=response.completed.replace(year=2025)) for response in responses]
    rows,_=build_review(template,wrong,{day:ClassConfig() for day in template.dates})
    assert all(row.automatic is None for row in rows)


def test_unassignable_start_time_blocks_every_date_until_resolved(tmp_path):
    _,forms=make_inputs(tmp_path/'inputs')
    book=openpyxl.load_workbook(forms)
    book.active.cell(2,2).value=None
    book.save(forms)
    with pytest.raises(ValueError,match='Start time'):
        read_forms(forms)
    from attendance_transfer.core.eligibility import date_evidence
    records = read_forms(forms, strict=False)
    assert records[0].started is None
    assert all(d.invalid_responses == 1 for d in date_evidence(read_template(tmp_path/"inputs/synthetic_template.xls"), records).values())
