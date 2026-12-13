from PySide6.QtCore import QTime
from PySide6.QtWidgets import QMessageBox

from attendance_transfer.core.models import Decision
from attendance_transfer.ui.main_window import MainWindow
from tests.compatibility_fixtures import make_compatibility_inputs
from tests.factories import make_inputs


def loaded(qtbot,tmp_path):
    template,forms=make_compatibility_inputs(tmp_path/'inputs')
    window=MainWindow(tmp_path/'settings.ini')
    qtbot.addWidget(window)
    window.show()
    window.common_start.setTime(QTime(9,30))
    window.common_duration.setValue(150)
    assert window.load_input('template',template)
    assert all('Waiting for Forms file' in item.text() for item in window.date_labels.values())
    assert window.load_input('forms',forms)
    return window,template,forms


def test_common_schedule_updates_values_without_touching_selection(qtbot,tmp_path):
    window,_,_=loaded(qtbot,tmp_path)
    selected=window.selected_days()
    assert selected=={'4/2'} and window.same_schedule.isChecked()
    window.common_start.setTime(QTime(10,0))
    window.common_duration.setValue(120)
    assert all(start.time()==QTime(10,0) and duration.value()==120 and not start.isEnabled() for _,start,duration in window.date_controls.values())
    assert window.selected_days()==selected
    assert '12:00' in window.end_label.text()


def test_individual_schedules_confirm_cancel_and_replace(qtbot,tmp_path,monkeypatch):
    window,_,_=loaded(qtbot,tmp_path)
    window.same_schedule.setChecked(False)
    start=window.date_controls['11/2'][1]
    assert start.isEnabled()
    start.setTime(QTime(10,15))
    monkeypatch.setattr(window,'confirm_schedule_replace',lambda:False)
    window.same_schedule.setChecked(True)
    assert not window.same_schedule.isChecked() and start.time()==QTime(10,15)
    monkeypatch.setattr(window,'confirm_schedule_replace',lambda:True)
    window.same_schedule.setChecked(True)
    assert window.same_schedule.isChecked() and start.time()==QTime(9,30)
    assert window.selected_days()=={'4/2'}


def test_schedule_changes_mark_analysis_stale_and_preserve_manual_decisions(qtbot,tmp_path,monkeypatch):
    window,_,_=loaded(qtbot,tmp_path)
    monkeypatch.setattr(QMessageBox,'question',lambda *a,**k:QMessageBox.StandardButton.Yes)
    assert window.analyze()
    key=('9701008','4/2')
    window.session.edit(key,Decision('Present',133))
    window.navigate(0)
    window.common_duration.setValue(140)
    assert window.schedule_notice.isVisible()
    window.prepare_export()
    assert not window.export_button.isEnabled()
    assert window.analyze()
    assert window.session.rows[key].final.minutes==133
    window.navigate(0)
    window.common_duration.setValue(100)
    assert not window.analyze()
    assert window.session.rows[key].final.minutes==133
    window.session=None


def test_remove_buttons_and_failed_forms_state(qtbot,tmp_path):
    window=MainWindow(tmp_path/'settings.ini')
    qtbot.addWidget(window)
    assert not window.template_card.remove_button.isEnabled() and not window.forms_card.remove_button.isEnabled()
    template,forms=make_compatibility_inputs(tmp_path/'inputs')
    window.load_input('template',template)
    assert window.template_card.remove_button.isEnabled()
    assert not window.load_input('forms',template)
    assert all('Forms file could not be read' in item.text() for item in window.date_labels.values())
    assert not window.analyze_button.isEnabled()
    assert window.load_input('forms',forms)
    assert window.forms_card.remove_button.isEnabled()
    window.load_input('forms',None)
    assert not window.forms_card.remove_button.isEnabled() and forms.is_file()
    assert all('Waiting for Forms file' in item.text() for item in window.date_labels.values())


def test_single_date_hides_synchronization_and_primary_action_stays_visible(qtbot,tmp_path):
    template,forms=make_inputs(tmp_path/'inputs',days=(3,))
    window=MainWindow(tmp_path/'settings.ini')
    qtbot.addWidget(window)
    window.show()
    window.load_input('template',template)
    assert not window.same_schedule.isVisible()
    window.common_start.setTime(QTime(14,0))
    assert window.date_controls['3/12'][1].time()==QTime(14,0)
    for width,height in [(910,512),(960,600),(1024,576),(1280,720),(1707,960)]:
        window.resize(width,height)
        qtbot.wait(20)
        rect=window.analyze_button.rect()
        assert window.rect().contains(window.analyze_button.mapTo(window,rect.topLeft()))
        assert window.rect().contains(window.analyze_button.mapTo(window,rect.bottomRight()))


def test_long_filename_keeps_extension_and_full_tooltip_without_layout_growth(qtbot,tmp_path):
    from pathlib import Path
    window=MainWindow(tmp_path/'settings.ini')
    qtbot.addWidget(window)
    window.resize(910,512)
    window.show()
    path=Path('Synthetic '+('long Unicode filename Nguyễn '*12)+'.xlsx')
    window.forms_card.display(path)
    qtbot.wait(30)
    assert window.forms_card.file_label.text().splitlines()[0].endswith('.xlsx')
    assert window.forms_card.file_label.toolTip()==str(path)
    assert window.width()==910
