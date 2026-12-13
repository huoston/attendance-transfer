"""Three-step desktop workflow. Academic data lives only in memory."""

from datetime import time
from pathlib import Path

from PySide6.QtCore import QSettings, QStandardPaths, Qt, QTime, QUrl, Signal
from PySide6.QtGui import QDesktopServices, QKeySequence, QShortcut
from PySide6.QtWidgets import (QAbstractItemView, QCheckBox, QComboBox, QFileDialog, QFrame,
    QHBoxLayout, QHeaderView, QLabel, QLineEdit, QMainWindow, QMessageBox, QPushButton,
    QScrollArea, QSpinBox, QStackedWidget, QTableView, QTableWidget, QTableWidgetItem,
    QTimeEdit, QVBoxLayout, QWidget, QSizePolicy)

from ..core.attendance import ReviewSession, build_review
from ..core.models import ClassConfig
from ..core.eligibility import assess_dates, date_evidence, require_exportable
from ..excel.biff import preflight_template
from ..excel.readers import read_forms, read_template, sha256
from ..excel.writer import export_attendance
from .activity import Activity, compute, processing
from .dialogs import CorrectionDialog
from .review_table import DecisionDelegate, ReviewModel, ReviewProxy
from .theme import STYLE
from .. import __version__


def label(text, name=None):
    widget = QLabel(text)
    widget.setTextFormat(Qt.TextFormat.PlainText)
    widget.setWordWrap(True)
    if name:
        widget.setObjectName(name)
    return widget


def button(text, callback, primary=False):
    widget = QPushButton(text)
    widget.clicked.connect(callback)
    if primary:
        widget.setObjectName("primary")
    return widget


def table_control(widget):
    """Keep native editors at their normal height beside multiline evidence."""
    holder = QWidget()
    layout = QHBoxLayout(holder)
    layout.setContentsMargins(4, 0, 4, 0)
    widget.setFixedHeight(36)
    layout.addWidget(widget, alignment=Qt.AlignmentFlag.AlignVCenter)
    return holder


class ImportCard(QFrame):
    selected = Signal(object)

    def __init__(self, title, subtitle, extension):
        super().__init__()
        self.extension = extension
        self.setObjectName("card")
        self.setAcceptDrops(True)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 12, 16, 12)
        layout.setSpacing(7)
        layout.addWidget(label(subtitle.upper(), "eyebrow"))
        heading = label(title)
        heading.setStyleSheet("font-size:18px;font-weight:600")
        layout.addWidget(heading)
        layout.addWidget(label(f"Drag a file here or browse · Supported format: {extension}", "muted"))
        self.file_label = label("No file selected", "muted")
        self.file_label.setMinimumHeight(20)
        self.file_label.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        self._selected_path = None
        self._file_message = ""
        layout.addWidget(self.file_label)
        actions = QHBoxLayout()
        actions.addWidget(button("Choose file…", self.browse))
        self.remove_button = button("Remove", lambda: self.selected.emit(None))
        self.remove_button.setEnabled(False)
        actions.addWidget(self.remove_button)
        actions.addStretch()
        layout.addLayout(actions)

    def browse(self):
        path, _ = QFileDialog.getOpenFileName(self, "Choose attendance file", "", f"Excel workbook (*{self.extension})")
        if path:
            self.selected.emit(Path(path))

    def dragEnterEvent(self, event):
        urls = event.mimeData().urls()
        if len(urls) == 1 and urls[0].isLocalFile():
            event.acceptProposedAction()

    def dropEvent(self, event):
        self.selected.emit(Path(event.mimeData().urls()[0].toLocalFile()))
        event.acceptProposedAction()

    def display(self, path, message="Validated workbook"):
        self._selected_path, self._file_message = path, message
        self.remove_button.setEnabled(path is not None)
        self.refresh_filename()
        self.file_label.setToolTip(str(path) if path else "")

    def refresh_filename(self):
        if self._selected_path:
            name = self.file_label.fontMetrics().elidedText(self._selected_path.name, Qt.TextElideMode.ElideMiddle, max(100, self.file_label.width()))
            self.file_label.setText(f"{name}\n{self._file_message}")
        else:
            self.file_label.setText("No file selected")

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.refresh_filename()


class MainWindow(QMainWindow):
    def __init__(self, settings_path: Path | None = None):
        super().__init__()
        self.setWindowTitle(f"Attendance Transfer · {__version__}")
        self.resize(1280, 860)
        self.setMinimumSize(760, 400)
        self.setStyleSheet(STYLE)
        self.settings = QSettings(str(settings_path), QSettings.Format.IniFormat) if settings_path else QSettings("AttendanceTransfer", "Desktop")
        self.template = self.forms_path = self.responses = self.forms_hash = self.session = None
        self.unmatched = []
        self.output = None
        self.last_validation = None
        self.date_controls = {}
        self.date_labels = {}
        self.compatibility = {}
        self.forms_error = False
        self._syncing_schedule = False
        self.busy = False
        outer = QWidget()
        root = QVBoxLayout(outer)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)
        header = QFrame()
        header.setObjectName("header")
        bar = QHBoxLayout(header)
        bar.setContentsMargins(24, 8, 24, 8)
        mark = label("AT")
        mark.setStyleSheet("background:#16395f;color:white;font-size:17px;font-weight:700;border-radius:7px;padding:8px")
        bar.addWidget(mark)
        bar.addWidget(label("Attendance Transfer", "brand"))
        bar.addStretch()
        self.status_label = label(f"LOCAL PROCESSING  ·  {__version__}", "eyebrow")
        bar.addWidget(self.status_label)
        self.activity = Activity(header)
        root.addWidget(header)
        progress = QHBoxLayout()
        progress.setContentsMargins(24, 6, 24, 6)
        self.steps = []
        for index, title in enumerate(["1  IMPORT", "2  REVIEW", "3  EXPORT"]):
            item = button(title, lambda checked=False, i=index: self.navigate(i))
            progress.addWidget(item)
            self.steps.append(item)
        root.addLayout(progress)
        self.stack = QStackedWidget()
        root.addWidget(self.stack, 1)
        self.make_import()
        self.make_review()
        self.make_export()
        footer = label("Private by design. Files stay on this computer.  ·  Independent software; not an official RMIT product.", "muted")
        footer.setContentsMargins(24, 6, 24, 8)
        root.addWidget(footer)
        self.setCentralWidget(outer)
        self.shortcuts = []
        for sequence, callback in [(QKeySequence.StandardKey.Undo, self.undo), (QKeySequence.StandardKey.Redo, self.redo)]:
            shortcut = QShortcut(QKeySequence(sequence), self)
            shortcut.activated.connect(callback)
            self.shortcuts.append(shortcut)
        self.navigate(0)

    def page(self, title, description, fixed_actions=False):
        content = QWidget()
        layout = QVBoxLayout(content)
        layout.setContentsMargins(24, 8, 24, 12)
        layout.setSpacing(10)
        layout.addWidget(label(title, "title"))
        layout.addWidget(label(description, "muted"))
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setWidget(content)
        if fixed_actions:
            wrapper = QWidget()
            body = QVBoxLayout(wrapper)
            body.setContentsMargins(0, 0, 0, 0)
            body.setSpacing(0)
            body.addWidget(scroll, 1)
            action_bar = QFrame()
            action_bar.setObjectName("actionBar")
            self.import_actions = QHBoxLayout(action_bar)
            self.import_actions.setContentsMargins(24, 8, 24, 8)
            body.addWidget(action_bar)
            self.stack.addWidget(wrapper)
        else:
            self.stack.addWidget(scroll)
        return layout

    def make_import(self):
        layout = self.page("Import attendance files", "Select the myTimetable template and Microsoft Forms responses, then confirm the class schedule.", fixed_actions=True)
        cards = QHBoxLayout()
        self.template_card = ImportCard("Attendance Template", "RMIT myTimetable", ".xls")
        self.forms_card = ImportCard("Attendance Responses", "Microsoft Forms", ".xlsx")
        self.template_card.selected.connect(lambda path: self.load_input("template", path))
        self.forms_card.selected.connect(lambda path: self.load_input("forms", path))
        cards.addWidget(self.template_card)
        cards.addWidget(self.forms_card)
        layout.addLayout(cards)
        schedule = QFrame()
        schedule.setObjectName("card")
        schedule_layout = QVBoxLayout(schedule)
        schedule_layout.setContentsMargins(14, 10, 14, 10)
        schedule_layout.setSpacing(7)
        schedule_layout.addWidget(label("CLASS SCHEDULE", "eyebrow"))
        common = QHBoxLayout()
        common.setSpacing(10)
        common.addWidget(label("Start time"))
        self.common_start = QTimeEdit(QTime(13, 0))
        self.common_start.setDisplayFormat("HH:mm")
        self.common_start.setMinimumWidth(105)
        self.common_start.setMaximumWidth(135)
        common.addWidget(self.common_start)
        common.addWidget(label("Class duration"))
        self.common_duration = QSpinBox()
        self.common_duration.setRange(1, 1440)
        self.common_duration.setValue(180)
        self.common_duration.setSuffix(" min")
        self.common_duration.setMinimumWidth(105)
        self.common_duration.setMaximumWidth(150)
        common.addWidget(self.common_duration)
        self.end_label = label("End time: 16:00")
        common.addWidget(self.end_label)
        common.addStretch()
        schedule_layout.addLayout(common)
        self.same_schedule = QCheckBox("Use the same schedule for all dates")
        self.same_schedule.setChecked(True)
        self.same_schedule.toggled.connect(self.schedule_mode_changed)
        schedule_layout.addWidget(self.same_schedule)
        self.common_start.timeChanged.connect(self.update_end)
        self.common_duration.valueChanged.connect(self.update_end)
        layout.addWidget(schedule)
        self.schedule_notice = label("", "muted")
        self.schedule_notice.hide()
        layout.addWidget(self.schedule_notice)
        layout.addWidget(label("SESSION SETTINGS", "eyebrow"))
        self.dates_table = QTableWidget(0, 6)
        self.dates_table.setHorizontalHeaderLabels(["Export this date", "Template date (D/M)", "Class start", "Duration (minutes)", "Date evidence", "Manual review"])
        self.dates_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        for column in (0, 1, 2, 3, 5):
            self.dates_table.horizontalHeader().setSectionResizeMode(column, QHeaderView.ResizeMode.ResizeToContents)
        self.dates_table.horizontalHeader().setSectionResizeMode(5, QHeaderView.ResizeMode.Fixed)
        self.dates_table.setColumnWidth(5, 175)
        self.dates_table.verticalHeader().hide()
        self.dates_table.setMinimumHeight(110)
        layout.addWidget(self.dates_table, 1)
        self.import_message = label("Choose both workbooks to continue. Only eligible dates can be exported.", "muted")
        layout.addWidget(self.import_message)
        actions = self.import_actions
        actions.addStretch()
        self.analyze_button = button("Analyze Attendance", self.analyze, True)
        self.analyze_button.setEnabled(False)
        actions.addWidget(self.analyze_button)

    def make_review(self):
        layout = self.page("Every student. Your final say.", "Double-click Attendance Status or Minutes to edit. Use Review decision for source details and optional reasons.")
        self.stats = label("")
        self.stats.setStyleSheet("font-size:14px;font-weight:600;padding:12px;background:white;border-radius:8px")
        layout.addWidget(self.stats)
        notice_row = QHBoxLayout()
        self.date_notice = label("", "notice")
        self.manual_review_button = button("Review manually", self.review_manually)
        self.cancel_manual_button = button("Cancel manual review", self.cancel_manual_review)
        notice_row.addWidget(self.date_notice, 1)
        notice_row.addWidget(self.manual_review_button)
        notice_row.addWidget(self.cancel_manual_button)
        layout.addLayout(notice_row)
        filters = QHBoxLayout()
        self.search = QLineEdit()
        self.search.setPlaceholderText("Search student name or ID")
        self.search.setClearButtonEnabled(True)
        self.search.setAccessibleName("Search student name or ID")
        self.day_filter = QComboBox()
        self.day_filter.setAccessibleName("Review date")
        self.category_filter = QComboBox()
        self.category_filter.addItems(["All Students", "Present", "Late", "Absent", "Manual Changes", "Warnings", "Duplicate Responses", "Undecided"])
        filters.addWidget(self.search, 1)
        filters.addWidget(self.day_filter)
        filters.addWidget(self.category_filter)
        self.search.textChanged.connect(self.filter_rows)
        self.day_filter.currentTextChanged.connect(self.filter_rows)
        self.category_filter.currentTextChanged.connect(self.filter_rows)
        layout.addLayout(filters)
        self.table = QTableView()
        self.table.setSortingEnabled(True)
        self.table.setAlternatingRowColors(True)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.DoubleClicked | QAbstractItemView.EditTrigger.EditKeyPressed)
        self.table.verticalHeader().setDefaultSectionSize(40)
        self.table.verticalHeader().hide()
        self.table.horizontalHeader().setStretchLastSection(False)
        self.table.setMinimumHeight(210)
        layout.addWidget(self.table, 1)
        self.review_note = label("Totals refer to the displayed date, before search/category filters. Present and Late are exclusive; Total Y includes both.", "muted")
        layout.addWidget(self.review_note)
        actions = QHBoxLayout()
        actions.addWidget(button("Review decision…", self.open_correction))
        actions.addWidget(button("Reset to automatic", self.reset_selected))
        actions.addWidget(button("Undo", self.undo))
        actions.addWidget(button("Redo", self.redo))
        actions.addWidget(button("Reset all manual changes", self.reset_all))
        actions.addStretch()
        actions.addWidget(button("Unmatched responses…", self.show_unmatched))
        layout.addLayout(actions)
        navigation = QHBoxLayout()
        navigation.addWidget(button("Back to import", lambda: self.navigate(0)))
        navigation.addStretch()
        navigation.addWidget(button("Continue to export", self.prepare_export, True))
        layout.addLayout(navigation)

    def make_export(self):
        layout = self.page("Ready for your records.", "Review the selected dates and destination. The original workbooks are always preserved.")
        self.export_summary = label("")
        self.export_summary.setObjectName("card")
        self.export_summary.setStyleSheet("background:white;padding:24px;border-radius:10px;font-size:15px")
        layout.addWidget(self.export_summary)
        destination = QHBoxLayout()
        default = Path(QStandardPaths.writableLocation(QStandardPaths.StandardLocation.DownloadLocation)) / "Attendance Transfer" / "Output"
        self.destination = QLineEdit(str(self.settings.value("output_folder", str(default))))
        destination.addWidget(label("Output folder"))
        destination.addWidget(self.destination, 1)
        destination.addWidget(button("Choose folder…", self.choose_destination))
        layout.addLayout(destination)
        self.remember_folder = QCheckBox("Remember this output folder (stores only the folder preference)")
        layout.addWidget(self.remember_folder)
        self.correction_report = QCheckBox("Export correction report — contains academic information; protect it separately")
        layout.addWidget(self.correction_report)
        self.export_message = label("A new .xls file is published only after validation. Existing exports are never overwritten.", "notice")
        layout.addWidget(self.export_message)
        layout.addStretch()
        self.success_actions = QWidget()
        success = QHBoxLayout(self.success_actions)
        success.addWidget(button("Open file", lambda: self.open_output(False)))
        success.addWidget(button("Open folder", lambda: self.open_output(True)))
        success.addWidget(button("New transfer", self.new_transfer))
        success.addStretch()
        layout.addWidget(self.success_actions)
        self.success_actions.hide()
        actions = QHBoxLayout()
        actions.addWidget(button("Back to review", lambda: self.navigate(1)))
        actions.addStretch()
        self.export_button = button("Export Attendance", self.export, True)
        actions.addWidget(self.export_button)
        layout.addLayout(actions)

    def update_end(self):
        try:
            config = ClassConfig(time(self.common_start.time().hour(), self.common_start.time().minute()), self.common_duration.value())
            self.end_label.setText(f"End time: {config.end:%H:%M}")
        except ValueError as error:
            self.end_label.setText(str(error))
        if self.same_schedule.isChecked() or len(self.date_controls) == 1:
            self.apply_common()

    def apply_common(self):
        self._syncing_schedule = True
        for check, start, duration in self.date_controls.values():
            start.setTime(self.common_start.time())
            duration.setValue(self.common_duration.value())
        self._syncing_schedule = False
        self.schedule_changed()

    def confirm_schedule_replace(self):
        dialog = QMessageBox(self)
        dialog.setWindowTitle("Replace individual schedules?")
        dialog.setText("Some dates have different schedules. Replace their start times and durations with the common schedule?")
        replace = dialog.addButton("Replace schedules", QMessageBox.ButtonRole.AcceptRole)
        cancel = dialog.addButton("Cancel", QMessageBox.ButtonRole.RejectRole)
        dialog.setDefaultButton(cancel)
        dialog.exec()
        return dialog.clickedButton() == replace

    def schedule_mode_changed(self, checked):
        different = any(start.time() != self.common_start.time() or duration.value() != self.common_duration.value() for _, start, duration in self.date_controls.values())
        if checked and different and not self.confirm_schedule_replace():
            self.same_schedule.blockSignals(True)
            self.same_schedule.setChecked(False)
            self.same_schedule.blockSignals(False)
            return
        self.common_start.setEnabled(checked or len(self.date_controls) <= 1)
        self.common_duration.setEnabled(checked or len(self.date_controls) <= 1)
        for _, start, duration in self.date_controls.values():
            start.setEnabled(not checked and len(self.date_controls) > 1)
            duration.setEnabled(not checked and len(self.date_controls) > 1)
            start.setToolTip("Uses the common class schedule" if checked else "Individual start time for this date")
            duration.setToolTip("Uses the common class schedule" if checked else "Individual duration for this date")
        if checked:
            self.apply_common()

    def individual_schedule_changed(self):
        if self._syncing_schedule:
            return
        if self.same_schedule.isChecked() or len(self.date_controls) == 1:
            self.apply_common()
        else:
            self.schedule_changed()

    def schedule_changed(self):
        if not hasattr(self, "schedule_notice"):
            return
        stale = False
        message = ""
        try:
            configs = self.current_configs()
            if self.session:
                stale = any(row.config != configs.get(row.day) for row in self.session.rows.values())
                if stale:
                    message = "Class schedule changed. Analyze attendance again before exporting. Manual decisions are kept and will be revalidated."
                    conflicts = sum(bool(row.manual and row.final and row.final.minutes > configs[row.day].duration) for row in self.session.rows.values())
                    if conflicts:
                        message += f" {conflicts} manual decisions exceed the new duration; resolve those conflicts before reanalysis."
        except ValueError as error:
            stale, message = True, str(error)
        self.schedule_notice.setText(message)
        self.schedule_notice.setVisible(stale)
        if stale and hasattr(self, "export_button"):
            self.export_button.setEnabled(False)
        if self.session and hasattr(self, "proxy"):
            self.update_stats()

    def set_import_message(self, text, error=False):
        self.import_message.setText(text)
        self.import_message.setObjectName("notice" if error else "muted")
        self.import_message.style().unpolish(self.import_message)
        self.import_message.style().polish(self.import_message)

    def confirm_discard(self):
        return QMessageBox.question(self, "Discard manual decisions?", "This action discards manual attendance decisions. Continue?", QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No, QMessageBox.StandardButton.No) == QMessageBox.StandardButton.Yes

    @processing("Checking workbook…")
    def load_input(self, kind, path):
        if self.session and self.session.has_manual_work and not self.confirm_discard():
            return False
        try:
            def read_input():
                value = (read_template(path) if kind == "template" else read_forms(path, strict=False)) if path else None
                digest = sha256(path) if path and kind == "forms" else None
                compatibility = preflight_template(value) if kind == "template" and value else {}
                return value, digest, compatibility
            value, digest, compatibility = compute(read_input)
        except Exception as error:
            # GUI boundary: no stack trace or personal content is persisted.
            if kind == "forms":
                self.forms_error = True
                self.analyze_button.setEnabled(False)
                self.refresh_date_labels()
            self.set_import_message(str(error) if isinstance(error, ValueError) else "Cannot read this workbook. Check its format, permissions, and contents.", True)
            return False
        self.session = None
        if kind == "template":
            self.template = value
            self.compatibility = compatibility
            self.template_card.display(path, "Unsupported attendance cells found — see date warnings" if any(compatibility.values()) else "Validated workbook · BIFF8 preflight passed")
        else:
            self.forms_error = False
            self.responses, self.forms_path, self.forms_hash = value, path, digest
            self.forms_card.display(path)
        self.rebuild_dates(preserve_schedule=kind != "template")
        self.analyze_button.setEnabled(self.template is not None and self.responses is not None and not self.forms_error)
        self.steps[1].setEnabled(False)
        self.steps[2].setEnabled(False)
        self.set_import_message("Files validated. Review the class schedule and selected dates." if self.template and self.responses is not None else "Choose both workbooks to continue.")
        if any(self.compatibility.values()):
            self.set_import_message("Template preflight found unsupported BIFF8 attendance cells. Review the date warnings before making corrections; affected dates cannot be exported safely.", True)
        return True

    def rebuild_dates(self, preserve_schedule=True):
        previous = {day:(start.time(), duration.value()) for day, (_,start,duration) in self.date_controls.items()} if preserve_schedule else {}
        self.date_controls = {}
        self.date_labels = {}
        self.dates_table.setRowCount(len(self.template.dates) if self.template else 0)
        if not self.template:
            return
        self.same_schedule.setVisible(len(self.template.dates) > 1)
        evidence = date_evidence(self.template, self.responses or [])
        for row, day in enumerate(self.template.dates):
            check = QCheckBox("Export")
            allowed = evidence[day].automatic_allowed
            check.setChecked(allowed and not self.compatibility.get(day))
            check.setEnabled(allowed)
            old_start, old_duration = previous.get(day, (self.common_start.time(), self.common_duration.value()))
            start = QTimeEdit(old_start)
            start.setDisplayFormat("HH:mm")
            duration = QSpinBox()
            duration.setRange(1, 1440)
            duration.setValue(old_duration)
            self.date_controls[day] = check, start, duration
            self.dates_table.setCellWidget(row, 0, check)
            item = QTableWidgetItem(day)
            item.setFlags(item.flags() & ~Qt.ItemFlag.ItemIsEditable)
            self.dates_table.setItem(row, 1, item)
            self.dates_table.setCellWidget(row, 2, table_control(start))
            self.dates_table.setCellWidget(row, 3, table_control(duration))
            state = label("")
            self.date_labels[day] = state
            self.dates_table.setCellWidget(row, 4, state)
            manual = button("Review manually", lambda checked=False, selected=day: self.review_manually(selected))
            manual.setEnabled(not allowed)
            self.dates_table.setCellWidget(row, 5, table_control(manual))
            self.dates_table.setRowHeight(row, 48)
            start.timeChanged.connect(self.individual_schedule_changed)
            duration.valueChanged.connect(self.individual_schedule_changed)
            manual.setEnabled(not allowed and self.responses is not None and not self.forms_error)
        self.schedule_mode_changed(self.same_schedule.isChecked())
        self.refresh_date_labels()

    def current_configs(self):
        return {day: ClassConfig(time(start.time().hour(), start.time().minute()), duration.value()) for day, (_, start, duration) in self.date_controls.items()}

    def refresh_date_labels(self):
        if not self.template:
            return
        evidence = date_evidence(self.template, self.responses or [])
        assessments = assess_dates(self.template, list(self.session.rows.values())) if self.session else {}
        for day, item in self.date_labels.items():
            info = evidence[day]
            assessment = assessments.get(day)
            state = assessment.state if assessment else info.base_state
            if self.forms_error:
                text = "Forms file could not be read"
            elif self.responses is None:
                text = "Waiting for Forms file"
            elif assessment and state == "MANUALLY_CONFIRMED":
                text = f"Manually confirmed · {assessment.manual_changes} manual decisions"
            elif assessment and any(row.manual_review for row in self.session.rows.values() if row.day == day):
                text = f"Manual review · {assessment.undecided} undecided"
            elif info.base_state == "NO_RESPONSES":
                text = "No responses for this date"
            elif info.base_state == "NO_MATCHES":
                text = f"No matching students · {info.unknown_responses} unknown"
            else:
                text = f"{'Ready for review' if state == 'VALID' else state.replace('_', ' ').title()} · {info.matched_students}/{info.total_students} matched"
                if info.unknown_responses or info.invalid_responses or info.duplicates:
                    text += f"\n{info.unknown_responses} unknown · {info.invalid_responses} invalid · {info.duplicates} duplicates"
            if self.compatibility.get(day):
                text = "Unsupported BIFF8 cells · " + text
            item.setText(text)
            item.setToolTip(f"{day}: {info.received} responses; {info.matched_students}/{info.total_students} students matched; {info.unknown_responses} unknown responses; {info.invalid_responses} invalid; {info.duplicates} duplicates; {info.total_students-info.matched_students} students without a usable response.\n" + "\n".join([*info.issues, *self.compatibility.get(day, ())]))
            manual_mode = self.session and all(row.manual_review for row in self.session.rows.values() if row.day == day)
            self.date_controls[day][0].setEnabled(self.responses is not None and not self.forms_error and (info.automatic_allowed or bool(manual_mode)))

    def selected_days(self):
        return {day for day, controls in self.date_controls.items() if controls[0].isChecked()}

    @processing("Analyzing attendance…")
    def analyze(self):
        if not self.template or self.responses is None or self.forms_error:
            return False
        try:
            configs = self.current_configs()
            rows, unmatched = compute(lambda: build_review(self.template, self.responses, configs))
            if self.session:
                self.session.merge_recalculation(rows)
            else:
                self.session = ReviewSession(rows)
            self.unmatched = unmatched
        except Exception as error:
            # GUI boundary: unexpected worker failures must not expose source data.
            self.set_import_message(str(error) if isinstance(error, ValueError) else "Analysis failed. Check the workbooks and try again. The original files were preserved.", True)
            return False
        self.model = ReviewModel(self.session, self)
        self.proxy = ReviewProxy(self)
        self.proxy.setSourceModel(self.model)
        self.table.setModel(self.proxy)
        delegate = DecisionDelegate(self.table)
        self.table.setItemDelegateForColumn(4, delegate)
        self.table.setItemDelegateForColumn(5, delegate)
        self.model.changed.connect(self.update_stats)
        self.model.invalid.connect(lambda message: QMessageBox.warning(self, "Invalid attendance", message))
        self.day_filter.clear()
        self.day_filter.addItems(self.template.dates)
        self.search.clear()
        self.category_filter.setCurrentIndex(0)
        for col, width in enumerate([110, 180, 65, 125, 145, 80, 135, 260, 100]):
            self.table.setColumnWidth(col, width)
        self.table.sortByColumn(0, Qt.SortOrder.AscendingOrder)
        self.filter_rows()
        self.schedule_notice.hide()
        self.navigate(1)
        return True

    def review_manually(self, day=None):
        if self.forms_error:
            return False
        day = day if isinstance(day, str) else self.day_filter.currentText()
        if not self.session and not self.analyze():
            return False
        self.session.enable_manual_date(day)
        self.date_controls[day][0].setEnabled(True)
        self.date_controls[day][0].setChecked(True)
        self.day_filter.setCurrentText(day)
        self.model.refresh()
        self.navigate(1)
        return True

    def cancel_manual_review(self):
        if self.session and self.confirm_discard():
            day = self.day_filter.currentText()
            self.session.cancel_manual_date(day)
            self.date_controls[day][0].setChecked(False)
            self.model.refresh()

    def filter_rows(self):
        if not self.session or not hasattr(self, "proxy"):
            return
        self.proxy.day = self.day_filter.currentText()
        self.proxy.query = self.search.text()
        self.proxy.category = self.category_filter.currentText()
        self.proxy.beginFilterChange()
        self.proxy.endFilterChange()
        self.update_stats()

    def update_stats(self):
        if self.session:
            totals = self.session.totals({self.day_filter.currentText()})
            self.stats.setText("     ·     ".join(f"{name}  {value}" for name, value in totals.items()))
            self.refresh_date_labels()
            day = self.day_filter.currentText()
            if day not in self.template.dates:
                return
            assessment = assess_dates(self.template, list(self.session.rows.values()))[day]
            info = assessment.evidence
            message = f"{day} · {assessment.state.replace('_', ' ').title()} · Responses: {info.received} · Matched: {info.matched_students}/{info.total_students} · Unknown responses: {info.unknown_responses} · Invalid: {info.invalid_responses} · Duplicates: {info.duplicates} · Existing: {info.existing_records} · Manual: {assessment.manual_changes} · Inferred absences: {assessment.inferred_absences} · {assessment.undecided} undecided."
            if not info.automatic_allowed:
                if assessment.state == "MANUALLY_CONFIRMED":
                    message += "\nAll records have an explicit decision or a preserved official record. Automatic absences remain disabled."
                else:
                    message += "\nNo matching attendance responses were found for this date. Automatic absences have been disabled. Review the attendance records manually before exporting." if info.matched_students == 0 else "\nSome responses are invalid or ambiguous. Automatic attendance is disabled; review each record manually."
            if self.compatibility.get(day):
                message += "\nUnsupported BIFF8 attendance cells: export is blocked for this date."
            try:
                if any(row.config != self.current_configs().get(row.day) for row in self.session.rows.values()):
                    message += "\nClass schedule changed — these results are outdated. Return to Import and analyze again."
            except ValueError:
                message += "\nThe class schedule is invalid. Return to Import before exporting."
            self.date_notice.setText(message)
            active = all(row.manual_review for row in self.session.rows.values() if row.day == day)
            self.manual_review_button.setVisible(not info.automatic_allowed and not active)
            self.cancel_manual_button.setVisible(active)

    def selected_key(self):
        index = self.table.currentIndex()
        if index.isValid() and self.session:
            return self.model.keys[self.proxy.mapToSource(index).row()]
        return None

    def open_correction(self):
        key = self.selected_key()
        if key:
            dialog = CorrectionDialog(self.session, key, self)
            dialog.exec()
            self.model.refresh()

    def reset_selected(self):
        key = self.selected_key()
        if key:
            self.session.reset(key)
            self.model.refresh()

    def reset_all(self):
        if self.session and self.confirm_discard():
            self.session.reset_all()
            self.model.refresh()

    def undo(self):
        if self.session:
            self.session.undo()
            self.model.refresh()

    def redo(self):
        if self.session:
            self.session.redo()
            self.model.refresh()

    def show_unmatched(self):
        text = "\n".join(f"Forms row {response.row} · {'Invalid response: ' + response.issue if response.issue else 'Unknown student/date: S' + response.student_id} · {response.day}" for response in self.unmatched)
        message = QMessageBox(self)
        message.setWindowTitle("Unmatched Forms responses")
        message.setText(f"{len(self.unmatched)} unknown or invalid responses require inspection. No students were added and invalid responses never imply absence.")
        message.setDetailedText(text or "All responses matched.")
        message.exec()

    def navigate(self, index):
        if index and not self.session:
            return
        if index == 2:
            self.prepare_export()
            return
        self.stack.setCurrentIndex(index)
        self.update_steps(index)

    def update_steps(self, current):
        for index, step in enumerate(self.steps):
            step.setEnabled(index == 0 or self.session is not None)
            step.setObjectName("primary" if index == current else "")
            step.style().unpolish(step)
            step.style().polish(step)

    def prepare_export(self):
        if not self.session:
            return
        days = self.selected_days()
        rows = [row for row in self.session.rows.values() if row.day in days]
        totals = self.session.totals(days)
        unresolved = sum(row.final is None for row in rows)
        replacements = sum(row.replacing_existing for row in rows)
        self.export_summary.setText(f"Attendance Template: {self.template.path.name}\nSelected dates: {', '.join(day for day in self.template.dates if day in days) or 'None'}\n\n" + "    ·    ".join(f"{name}: {totals[name]}" for name in ["Total Students", "Present", "Late", "Absent"]) + "\n" + "    ·    ".join(f"{name}: {totals[name]}" for name in ["Total Y", "Manual Changes", "Warnings"]) + f"\n\nExisting records replaced in the copy: {replacements}    ·    Unresolved: {unresolved}\nUnmatched Forms responses: {len(self.unmatched)}\n\nCounts are student-date records; Total Students counts unique students.")
        errors = []
        if self.forms_error:
            errors.append("A Forms import failed. Select a readable Forms file before exporting.")
        try:
            require_exportable(self.template, list(self.session.rows.values()), days, self.current_configs())
        except ValueError as error:
            errors.append(str(error))
        for day in days:
            if self.compatibility.get(day):
                errors.append(f"{day}: unsupported BIFF8 attendance cells; choose a compatible template.")
        self.export_button.setEnabled(not errors)
        self.success_actions.hide()
        self.export_message.setText("\n".join(errors) if errors else "Review warnings before exporting. Existing records are preserved unless you explicitly changed or reset them.")
        self.stack.setCurrentIndex(2)
        self.update_steps(2)

    def choose_destination(self):
        path = QFileDialog.getExistingDirectory(self, "Choose output folder", self.destination.text())
        if path:
            self.destination.setText(path)

    @processing("Exporting and validating…")
    def export(self):
        self.export_button.setEnabled(False)
        try:
            if not self.destination.text().strip():
                raise ValueError("Choose an output folder.")
            if self.forms_error:
                raise ValueError("A Forms import failed. Select a readable Forms file before exporting.")
            if compute(lambda: sha256(self.template.path) != self.template.sha256 or sha256(self.forms_path) != self.forms_hash):
                raise ValueError("An input changed. Reimport the workbooks before exporting.")
            require_exportable(self.template, list(self.session.rows.values()), self.selected_days(), self.current_configs())
            arguments = (self.template, list(self.session.rows.values()), self.selected_days(), Path(self.destination.text()), self.forms_path, self.forms_hash, self.correction_report.isChecked())
            self.output, self.last_validation = compute(lambda: export_attendance(*arguments))
            if self.remember_folder.isChecked():
                self.settings.setValue("output_folder", self.destination.text())
            self.export_message.setText(f"Export complete · Validated BIFF8 workbook\n{self.output}\n{self.last_validation.get('report_warning', '')}")
            self.success_actions.show()
            return True
        except Exception as error:
            # User-facing boundary; no PII-bearing tracebacks or logs are saved.
            self.export_message.setText(str(error) if isinstance(error, ValueError) else "Export failed. Check local folder permissions, available disk space, and NTFS/APFS support. The original files were preserved.")
            return False
        finally:
            try:
                require_exportable(self.template, list(self.session.rows.values()), self.selected_days(), self.current_configs())
                allowed = not self.forms_error and not any(self.compatibility.get(day) for day in self.selected_days())
            except ValueError:
                allowed = False
            self.export_button.setEnabled(allowed)

    def open_output(self, folder):
        if self.output:
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(self.output.parent if folder else self.output)))

    def new_transfer(self):
        if self.session and self.session.has_manual_work and not self.confirm_discard():
            return False
        self.template = self.responses = self.forms_path = self.forms_hash = self.session = None
        self.forms_error = False
        self.template_card.display(None)
        self.forms_card.display(None)
        self.rebuild_dates()
        self.analyze_button.setEnabled(False)
        self.table.setModel(None)
        self.output = None
        self.correction_report.setChecked(False)
        self.navigate(0)
        return True

    def closeEvent(self, event):
        if self.busy:
            event.ignore()
            return
        if self.session and self.session.has_manual_work and not self.confirm_discard():
            event.ignore()
        else:
            event.accept()
