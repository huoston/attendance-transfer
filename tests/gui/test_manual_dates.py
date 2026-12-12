import openpyxl
from PySide6.QtWidgets import QMessageBox

from attendance_transfer.core.models import Decision
from attendance_transfer.ui.main_window import MainWindow
from tests.factories import make_critical_inputs, make_inputs


def test_invalid_date_cannot_be_forced_through_ui_and_manual_review_completes(qtbot,tmp_path,monkeypatch):
    template,forms=make_critical_inputs(tmp_path/'inputs')
    window=MainWindow(tmp_path/'settings.ini')
    qtbot.addWidget(window)
    window.show()
    monkeypatch.setattr(QMessageBox,'question',lambda *args,**kwargs:QMessageBox.StandardButton.Yes)
    window.load_input('template',template)
    window.load_input('forms',forms)
    assert window.selected_days()=={'3/12'}
    assert not window.date_controls['10/12'][0].isEnabled()
    assert window.analyze()
    window.day_filter.setCurrentText('10/12')
    assert window.proxy.rowCount()==5
    assert '5 undecided' in window.date_notice.text()
    window.date_controls['10/12'][0].setChecked(True)
    window.prepare_export()
    assert not window.export_button.isEnabled()
    window.destination.setText(str(tmp_path/'blocked'))
    assert not window.export()
    assert not (tmp_path/'blocked').exists()
    assert window.review_manually('10/12')
    window.search.setText('9000004')
    window.table.sortByColumn(1,window.table.horizontalHeader().sortIndicatorOrder())
    assert window.proxy.setData(window.proxy.index(0,4),'Present')
    assert window.proxy.setData(window.proxy.index(0,5),120)
    assert window.session.rows[('9000004','10/12')].final==Decision('Present',120)
    assert window.session.rows[('9000004','3/12')].final==Decision('Absent',0)
    window.search.clear()
    for row in list(window.session.rows.values()):
        if row.day=='10/12' and row.final is None:
            window.session.edit(row.key,Decision('Absent',0))
    window.prepare_export()
    assert window.export_button.isEnabled()
    window.destination.setText(str(tmp_path/'complete'))
    assert window.export()
    window.session=None


def test_empty_forms_and_cancelling_manual_review_are_safe(qtbot,tmp_path,monkeypatch):
    template,forms=make_inputs(tmp_path/'inputs')
    book=openpyxl.load_workbook(forms)
    book.active.delete_rows(2,book.active.max_row)
    book.save(forms)
    window=MainWindow(tmp_path/'settings.ini')
    qtbot.addWidget(window)
    window.load_input('template',template)
    window.load_input('forms',forms)
    assert window.analyze_button.isEnabled()
    assert window.analyze()
    assert window.selected_days()==set()
    window.review_manually('10/12')
    window.session.edit(('9000001','10/12'),Decision('Present',120))
    monkeypatch.setattr(QMessageBox,'question',lambda *a,**k:QMessageBox.StandardButton.No)
    window.cancel_manual_review()
    assert window.session.rows[('9000001','10/12')].manual
    monkeypatch.setattr(QMessageBox,'question',lambda *a,**k:QMessageBox.StandardButton.Yes)
    window.cancel_manual_review()
    assert window.session.rows[('9000001','10/12')].final is None
    window.undo()
    assert window.session.rows[('9000001','10/12')].final.minutes==120
    window.session=None


def test_template_compatibility_is_visible_before_review(qtbot,tmp_path):
    template,forms=make_inputs(tmp_path/'inputs',minutes_kind='mulblank')
    window=MainWindow(tmp_path/'settings.ini')
    qtbot.addWidget(window)
    assert window.load_input('template',template)
    assert 'Unsupported' in window.template_card.file_label.text()
    assert 'unsupported' in window.import_message.text()
    window.load_input('forms',forms)
    assert window.compatibility['3/12']
    assert window.selected_days()==set()
