"""Opt-in synthetic validation of rendered controls and logical window sizes."""

from pathlib import Path

from PySide6.QtCore import QPoint, Qt, QTime, QTimer
from PySide6.QtGui import QImage
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QDateTimeEdit, QMessageBox

from ..core.models import Decision
from ..core.minutes import normalize_minutes
from ..excel.readers import sha256
from .theme import CONTROL_DIRECTORY


def contrast_ratio(first, second):
    def luminance(color):
        values = [value / 255 for value in color]
        values = [value / 12.92 if value <= 0.04045 else ((value + 0.055) / 1.055) ** 2.4 for value in values]
        return sum(value * weight for value, weight in zip(values, (0.2126, 0.7152, 0.0722)))
    high, low = sorted((luminance(first), luminance(second)), reverse=True)
    return (high + 0.05) / (low + 0.05)


def selected_pixels(editor):
    """Inspect pixels inside the rendered blue selection, including glyph ink."""
    image = editor.grab().toImage()
    blue = [(x, y) for y in range(image.height()) for x in range(image.width())
            if max(abs(a-b) for a,b in zip(image.pixelColor(x,y).getRgb()[:3], (33,91,150))) <= 2]
    if not blue:
        raise AssertionError("No rendered text-selection background found.")
    left, right = min(x for x,y in blue), max(x for x,y in blue)
    top, bottom = min(y for x,y in blue), max(y for x,y in blue)
    white = sum(all(value >= 240 for value in image.pixelColor(x,y).getRgb()[:3])
                for y in range(top,bottom+1) for x in range(left,right+1))
    assert white > 0, "Selected text was not rendered with light glyphs."
    return {"blue_pixels":len(blue), "white_glyph_pixels":white,
            "selected_text":editor.selectedText(), "contrast_ratio":contrast_ratio((255,255,255),(33,91,150))}


def count_color(widget, target, right_edge=False, tolerance=3):
    image=widget.grab().toImage()
    start=max(0,image.width()-round(28*widget.devicePixelRatioF())) if right_edge else 0
    return sum(max(abs(a-b) for a,b in zip(image.pixelColor(x,y).getRgb()[:3],target)) <= tolerance
               for y in range(image.height()) for x in range(start,image.width()))


def validate_compatibility_ui(app, window, folder: Path, capture) -> dict:
    import xlrd
    inputs=folder/'compatibility/inputs'
    assert (inputs/'synthetic_fixture.json').is_file()
    assert all(not QImage(str(path)).isNull() for path in CONTROL_DIRECTORY.glob('*.svg'))
    window.session=None
    window.new_transfer()
    window.resize(1280,860)
    window.common_start.setTime(QTime(9,30))
    window.common_duration.setValue(150)
    capture('01_import_empty.png')
    assert not window.forms_card.remove_button.isEnabled()
    assert window.load_input('template',inputs/'fictional_template.xls')
    assert all('Waiting for Forms file' in item.text() for item in window.date_labels.values())
    assert window.load_input('forms',inputs/'fictional_forms.xlsx')
    assert len(window.responses)==8 and window.selected_days()=={'4/2'}
    capture('02_import_validated.png')
    window.activateWindow()
    window.raise_()
    QTest.qWait(80)
    window.common_start.setFocus()
    window.common_start.setSelectedSection(QDateTimeEdit.Section.HourSection)
    QTest.qWait(40)
    time_metrics=selected_pixels(window.common_start.lineEdit())
    assert time_metrics['selected_text']=='09'
    capture('03_selected_time_contrast.png')
    window.common_duration.setFocus()
    window.common_duration.lineEdit().setSelection(0,3)
    QTest.qWait(40)
    duration_metrics=selected_pixels(window.common_duration.lineEdit())
    capture('04_selected_duration_contrast.png')
    assert time_metrics['contrast_ratio']>=4.5 and duration_metrics['contrast_ratio']>=4.5
    assert count_color(window.same_schedule,(33,91,150))>20
    arrows={name:count_color(control,(49,84,113),True,tolerance=24) for name,control in [('time',window.common_start),('duration',window.common_duration)]}
    assert all(count>0 for count in arrows.values()), "Spin controls did not render their SVG arrows."
    capture('05_common_schedule.png')
    window.same_schedule.setChecked(False)
    window.date_controls['11/2'][1].setTime(QTime(10,15))
    capture('06_individual_schedules.png')
    def cancel_confirmation():
        dialog=QApplication.activeModalWidget()
        assert isinstance(dialog,QMessageBox)
        dialog.grab().save(str(folder/'screenshots/07_schedule_confirmation.png'))
        next(button for button in dialog.buttons() if button.text()=='Cancel').click()
    QTimer.singleShot(100,cancel_confirmation)
    window.same_schedule.setChecked(True)
    assert not window.same_schedule.isChecked() and window.date_controls['11/2'][1].time()==QTime(10,15)
    def replace_confirmation():
        dialog=QApplication.activeModalWidget()
        next(button for button in dialog.buttons() if button.text()=='Replace schedules').click()
    QTimer.singleShot(100,replace_confirmation)
    window.same_schedule.setChecked(True)
    assert window.date_controls['11/2'][1].time()==QTime(9,30) and window.selected_days()=={'4/2'}
    capture('08_date_validation.png')
    before_hashes=sha256(inputs/'fictional_template.xls'),sha256(inputs/'fictional_forms.xlsx')
    assert window.analyze()
    key=('9701002','4/2')
    assert window.session.rows[key].source=='Existing' and window.session.rows[key].final.minutes==133
    capture('09_attendance_review.png')
    window.session.edit(('9701008','4/2'),Decision('Present',133),'Instructor correction')
    window.model.refresh()
    capture('10_manual_correction.png')
    window.prepare_export()
    window.destination.setText(str(folder/'compatibility-output'))
    capture('11_export_summary.png')
    assert window.export(),window.export_message.text()
    result=xlrd.open_workbook(window.output,formatting_info=True)
    sheet=result.sheet_by_index(0)
    assert sheet.cell_value(12,2)=='Y' and sheet.cell_value(12,3)==133
    assert sheet.cell_value(6,3)=='00133' and sheet.cell(6,3).ctype==xlrd.XL_CELL_TEXT
    for row in window.session.rows.values():
        if row.day=='4/2':
            assert sheet.cell_value(row.student.row,2)==row.final.code
            assert normalize_minutes(sheet.cell_value(row.student.row,3)).value==row.final.minutes
    assert before_hashes==(sha256(inputs/'fictional_template.xls'),sha256(inputs/'fictional_forms.xlsx'))
    assert window.last_validation['changed_cells']==4
    capture('12_export_success.png')
    layouts=[]
    ratio=window.devicePixelRatioF()
    window.navigate(0)
    for physical_width,physical_height in [(1366,768),(1440,900),(1536,864),(1920,1080),(2560,1440)]:
        logical=(round(physical_width/ratio),round(physical_height/ratio))
        window.resize(*logical)
        app.processEvents()
        QTest.qWait(30)
        action=window.analyze_button
        visible=window.rect().contains(action.mapTo(window,action.rect().topLeft())) and window.rect().contains(action.mapTo(window,action.rect().bottomRight()))
        assert visible,'Analyze Attendance is outside the window.'
        layouts.append({'physical_equivalent':[physical_width,physical_height],'logical_window':[window.width(),window.height()],'device_pixel_ratio':ratio,'primary_action_visible':visible})
        capture(f'layout_{physical_width}x{physical_height}.png')
        if physical_width==1366:
            capture('13_small_window.png')
    window.resize(1280,860)
    # Failed replacement is never displayed as a definitive no-responses state.
    saved=window.session
    window.session=None
    assert not window.load_input('forms',inputs/'fictional_template.xls')
    window.session=saved
    assert all('Forms file could not be read' in item.text() for item in window.date_labels.values())
    capture('14_validation_error.png')
    return {'forms_dimensions_recovered':True,'textual_minutes_preserved':True,'compatibility_preview_matches_excel':True,
            'compatibility_inputs_unchanged':True,'compatibility_changed_cells':4,'selected_time':time_metrics,
            'selected_duration':duration_metrics,'control_arrows_pixels':arrows,'control_asset_count':len(list(CONTROL_DIRECTORY.glob('*.svg'))),
            'layouts':layouts,'ui_scale_validation':'Actual Qt window DPR; window sizes emulate physical resolutions. No operating-system display setting was changed.'}
