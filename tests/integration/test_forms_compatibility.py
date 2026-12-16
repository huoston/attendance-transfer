from datetime import datetime, time

import openpyxl
import pytest

from attendance_transfer.core.attendance import build_review
from attendance_transfer.core.models import ClassConfig
from attendance_transfer.excel.readers import read_forms, read_template, sha256
from attendance_transfer.excel.writer import export_attendance
from tests.compatibility_fixtures import make_compatibility_inputs, set_declared_dimension


@pytest.mark.parametrize("dimension",["correct","A1:A1",None,"A1:B3","A1:G1"])
def test_declared_dimensions_do_not_limit_actual_cells(tmp_path,dimension):
    _,forms=make_compatibility_inputs(tmp_path,dimension=dimension)
    before=sha256(forms)
    records=read_forms(forms)
    assert len(records)==8 and len({record.student_id for record in records})==7
    assert records[0].completed==datetime(2027,2,4,9,30)
    assert sha256(forms)==before


@pytest.mark.parametrize("headers",[
    [" Email "," Start time "," Completion time "],
    ["\ufeffEMAIL","Start\u00a0 time","Completion\u202ftime"],
    ["Ｅｍａｉｌ","START TIME","completion   time"],
])
def test_header_normalization_is_exact_and_conservative(tmp_path,headers):
    _,forms=make_compatibility_inputs(tmp_path,dimension="correct")
    book=openpyxl.load_workbook(forms)
    for index,name in zip([4,2,3],headers):
        book.active.cell(1,index,name)
    book.save(forms)
    set_declared_dimension(forms,"A1:A1")
    assert len(read_forms(forms))==8


@pytest.mark.parametrize("kind,expected",[("missing","Completion time column is missing"),("duplicate","duplicate required columns"),("empty","workbook is empty"),("name","Email column is missing")])
def test_header_failures_are_specific_and_never_guessed(tmp_path,kind,expected):
    _,forms=make_compatibility_inputs(tmp_path,dimension="correct")
    book=openpyxl.load_workbook(forms)
    if kind=="missing":
        book.active.cell(1,3,"Unrelated question")
    elif kind=="duplicate":
        book.active.cell(1,5," EMAIL ")
    elif kind=="name":
        book.active.cell(1,4,"Name")
    else:
        book.active.delete_rows(1,book.active.max_row)
    book.save(forms)
    set_declared_dimension(forms,"A1:A1")
    with pytest.raises(ValueError,match=expected):
        read_forms(forms,strict=False)


def test_reordered_and_custom_columns_do_not_change_identity(tmp_path):
    _,forms=make_compatibility_inputs(tmp_path,dimension="correct")
    book=openpyxl.load_workbook(forms)
    values=list(book.active.values)
    book.active.delete_rows(1,book.active.max_row)
    order=[6,4,3,2,5,0,1]
    for row in values:
        book.active.append([row[index] for index in order])
    # Conflicts retain both identifiers and require an explicit instructor decision.
    book.active.cell(2,1,"S9701008")
    book.save(forms)
    set_declared_dimension(forms,"A1:A1")
    with pytest.raises(ValueError, match="Conflicting identifiers"):
        read_forms(forms)
    records=read_forms(forms, strict=False)
    assert records[0].student_id=="9701001" and records[0].declared_id=="9701008" and records[0].issue


def test_header_only_and_sparse_rows_remain_safe(tmp_path):
    _,forms=make_compatibility_inputs(tmp_path,dimension="correct")
    book=openpyxl.load_workbook(forms)
    book.active.delete_rows(2,book.active.max_row)
    book.save(forms)
    set_declared_dimension(forms,None)
    assert read_forms(forms,strict=False)==[]
    with pytest.raises(ValueError,match="no responses"):
        read_forms(forms)
    book.active.append([1,datetime(2027,2,4,9,30)])
    book.save(forms)
    set_declared_dimension(forms,"A1:A1")
    result=read_forms(forms,strict=False)
    assert len(result)==1 and result[0].issue


def test_export_security_reread_uses_the_same_dimension_recovery(tmp_path):
    template_path,forms=make_compatibility_inputs(tmp_path/'inputs')
    template=read_template(template_path)
    rows,_=build_review(template,read_forms(forms),{day:ClassConfig(time(9,30),150) for day in template.dates})
    hashes=sha256(template_path),sha256(forms)
    output,evidence=export_attendance(template,rows,{'4/2'},tmp_path/'output',forms,hashes[1])
    assert output.is_file() and evidence['changed_cells']==2
    assert hashes==(sha256(template_path),sha256(forms))
    with forms.open('ab') as stream:
        stream.write(b'External change')
    with pytest.raises(ValueError,match='changed'):
        export_attendance(template,rows,{'4/2'},tmp_path/'blocked',forms,hashes[1])


@pytest.mark.parametrize('kind',['not_zip','broken_xml'])
def test_corrupted_forms_are_rejected_without_dimension_repair_writes(tmp_path,kind):
    from zipfile import ZipFile,ZIP_DEFLATED
    _,forms=make_compatibility_inputs(tmp_path,dimension='correct')
    if kind=='not_zip':
        forms.write_bytes(b'Not an Excel workbook')
    else:
        with ZipFile(forms) as archive:
            contents={name:archive.read(name) for name in archive.namelist()}
        contents['xl/worksheets/sheet1.xml']=b'<worksheet><sheetData><row'
        with ZipFile(forms,'w',ZIP_DEFLATED) as archive:
            for name,value in contents.items():
                archive.writestr(name,value)
    before=sha256(forms)
    with pytest.raises(ValueError):
        read_forms(forms,strict=False)
    assert sha256(forms)==before
