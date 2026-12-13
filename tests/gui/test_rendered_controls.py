from PySide6.QtCore import Qt, QTime
from PySide6.QtGui import QImage
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QDateTimeEdit

from attendance_transfer.ui.main_window import MainWindow
from attendance_transfer.ui.theme import CONTROL_DIRECTORY
from attendance_transfer.ui.visual_validation import contrast_ratio, count_color, selected_pixels


def test_time_and_duration_selection_have_rendered_light_glyphs(qtbot,tmp_path):
    window=MainWindow(tmp_path/'settings.ini')
    qtbot.addWidget(window)
    window.show()
    window.activateWindow()
    window.common_start.setTime(QTime(9,30))
    window.common_start.setFocus()
    window.common_start.setSelectedSection(QDateTimeEdit.Section.HourSection)
    qtbot.wait(40)
    time=selected_pixels(window.common_start.lineEdit())
    assert time['selected_text']=='09' and time['white_glyph_pixels']>0 and time['contrast_ratio']>=4.5
    QTest.keyClick(window.common_start,Qt.Key.Key_Up)
    assert window.common_start.time().hour()==10
    window.common_duration.setFocus()
    window.common_duration.lineEdit().setSelection(0,3)
    qtbot.wait(40)
    duration=selected_pixels(window.common_duration.lineEdit())
    assert duration['white_glyph_pixels']>0 and duration['contrast_ratio']>=4.5
    QTest.keyClick(window.common_duration,Qt.Key.Key_Up)
    assert window.common_duration.value()==181


def test_checkbox_states_and_numeric_arrows_are_rendered(qtbot,tmp_path):
    window=MainWindow(tmp_path/'settings.ini')
    qtbot.addWidget(window)
    window.show()
    qtbot.wait(40)
    checkbox=window.same_schedule
    assert count_color(checkbox,(33,91,150))>20
    checkbox.setChecked(False)
    assert count_color(checkbox,(33,91,150))==0
    checkbox.setTristate(True)
    checkbox.setCheckState(Qt.CheckState.PartiallyChecked)
    assert count_color(checkbox,(33,91,150))>20
    checkbox.setEnabled(False)
    assert count_color(checkbox,(217,226,238))>20
    assert all(not QImage(str(path)).isNull() for path in CONTROL_DIRECTORY.glob('*.svg'))
    window.common_start.setEnabled(True)
    window.common_duration.setEnabled(True)
    assert count_color(window.common_start,(49,84,113),True,tolerance=24)>0
    assert count_color(window.common_duration,(49,84,113),True,tolerance=24)>0
    assert contrast_ratio((18,54,91),(219,233,249))>=4.5


def test_search_and_correction_reason_selection_share_accessible_colors(qtbot,tmp_path):
    from datetime import time
    from attendance_transfer.core.attendance import ReviewSession,build_review
    from attendance_transfer.core.models import ClassConfig
    from attendance_transfer.excel.readers import read_forms,read_template
    from attendance_transfer.ui.dialogs import CorrectionDialog
    from tests.compatibility_fixtures import make_compatibility_inputs
    template_path,forms=make_compatibility_inputs(tmp_path/'inputs')
    template=read_template(template_path)
    rows,_=build_review(template,read_forms(forms),{day:ClassConfig(time(9,30),150) for day in template.dates})
    window=MainWindow(tmp_path/'settings.ini')
    qtbot.addWidget(window)
    window.show()
    window.stack.setCurrentIndex(1)
    window.search.setText('Fictional search')
    window.search.setFocus()
    window.search.selectAll()
    qtbot.wait(30)
    assert selected_pixels(window.search)['contrast_ratio']>=4.5
    dialog=CorrectionDialog(ReviewSession(rows),('9701001','4/2'),window)
    qtbot.addWidget(dialog)
    dialog.show()
    dialog.activateWindow()
    dialog.reason.setText('Optional instructor reason')
    dialog.reason.setFocus()
    dialog.reason.selectAll()
    qtbot.wait(30)
    assert selected_pixels(dialog.reason)['white_glyph_pixels']>0
    dialog.reject()
