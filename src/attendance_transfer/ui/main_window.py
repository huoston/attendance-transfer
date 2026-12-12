"""Three-step desktop workflow. Academic data lives only in memory."""

from datetime import time
from pathlib import Path

from PySide6.QtCore import QSettings, QStandardPaths, Qt, QTime, QUrl, Signal
from PySide6.QtGui import QDesktopServices, QKeySequence, QShortcut
from PySide6.QtWidgets import (QAbstractItemView, QCheckBox, QComboBox, QFileDialog, QFrame,
    QHBoxLayout, QHeaderView, QLabel, QLineEdit, QMainWindow, QMessageBox, QPushButton,
    QScrollArea, QSpinBox, QStackedWidget, QTableView, QTableWidget, QTableWidgetItem,
    QTimeEdit, QVBoxLayout, QWidget)

from ..core.attendance import ReviewSession, build_review
from ..core.models import ClassConfig
from ..excel.readers import read_forms, read_template, sha256
from ..excel.writer import export_attendance
from .dialogs import CorrectionDialog
from .review_table import DecisionDelegate, ReviewModel, ReviewProxy
from .theme import STYLE


def label(text, name=None):
    widget = QLabel(text)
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


class ImportCard(QFrame):
    selected = Signal(object)

    def __init__(self, title, subtitle, extension):
        super().__init__()
        self.extension = extension
        self.setObjectName("card")
        self.setAcceptDrops(True)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(22, 22, 22, 22)
        layout.setSpacing(12)
        layout.addWidget(label(subtitle.upper(), "eyebrow"))
        heading = label(title)
        heading.setStyleSheet("font-size:20px;font-weight:600")
        layout.addWidget(heading)
        layout.addWidget(label(f"Drag a file here or browse · Supported format: {extension}", "muted"))
        self.file_label = label("No file selected", "muted")
        self.file_label.setMinimumHeight(46)
        layout.addWidget(self.file_label)
        actions = QHBoxLayout()
        actions.addWidget(button("Choose file…", self.browse))
        actions.addWidget(button("Remove", lambda: self.selected.emit(None)))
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
        self.file_label.setText(f"{path.name}\n{message}" if path else "No file selected")
        self.file_label.setToolTip(str(path) if path else "")


class MainWindow(QMainWindow):
    def __init__(self, settings_path: Path | None = None):
        super().__init__()
        self.setWindowTitle("Attendance Transfer · 2.0.0")
        self.resize(1280, 860)
        self.setMinimumSize(940, 680)
        self.setStyleSheet(STYLE)
        self.settings = QSettings(str(settings_path), QSettings.Format.IniFormat) if settings_path else QSettings("AttendanceTransfer", "Desktop")
        self.template = self.forms_path = self.responses = self.forms_hash = self.session = None
        self.unmatched = []
        self.output = None
        self.last_validation = None
        self.date_controls = {}
        self.busy = False
        outer = QWidget()
        root = QVBoxLayout(outer)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)
        header = QFrame()
        header.setObjectName("header")
        bar = QHBoxLayout(header)
        bar.setContentsMargins(28, 18, 28, 18)
        mark = label("AT")
        mark.setStyleSheet("background:#16395f;color:white;font-size:19px;font-weight:700;border-radius:8px;padding:12px")
        bar.addWidget(mark)
        bar.addWidget(label("Attendance Transfer", "brand"))
        bar.addStretch()
        bar.addWidget(label("LOCAL PROCESSING  ·  2.0.0", "eyebrow"))
        root.addWidget(header)
        progress = QHBoxLayout()
        progress.setContentsMargins(28, 16, 28, 16)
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
        footer.setContentsMargins(28, 12, 28, 16)
        root.addWidget(footer)
        self.setCentralWidget(outer)
        self.shortcuts = []
        for sequence, callback in [(QKeySequence.StandardKey.Undo, self.undo), (QKeySequence.StandardKey.Redo, self.redo)]:
            shortcut = QShortcut(QKeySequence(sequence), self)
            shortcut.activated.connect(callback)
            self.shortcuts.append(shortcut)
        self.navigate(0)

    def page(self, title, description):
        content = QWidget()
        layout = QVBoxLayout(content)
        layout.setContentsMargins(28, 8, 28, 18)
        layout.setSpacing(16)
        layout.addWidget(label(title, "title"))
        layout.addWidget(label(description, "muted"))
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setWidget(content)
        self.stack.addWidget(scroll)
        return layout

    def make_import(self):
        layout = self.page("A considered start.", "Import your class template and Forms responses, then confirm the session times.")
        cards = QHBoxLayout()
        self.template_card = ImportCard("Attendance Template", "RMIT myTimetable", ".xls")
        self.forms_card = ImportCard("Attendance Responses", "Microsoft Forms", ".xlsx")
        self.template_card.selected.connect(lambda path: self.load_input("template", path))
        self.forms_card.selected.connect(lambda path: self.load_input("forms", path))
        cards.addWidget(self.template_card)
        cards.addWidget(self.forms_card)
        layout.addLayout(cards)
        common = QHBoxLayout()
        common.addWidget(label("Class start time"))
        self.common_start = QTimeEdit(QTime(13, 0))
        self.common_start.setDisplayFormat("HH:mm")
        common.addWidget(self.common_start)
        common.addWidget(label("Class duration"))
        self.common_duration = QSpinBox()
        self.common_duration.setRange(1, 1440)
        self.common_duration.setValue(180)
        self.common_duration.setSuffix(" min")
        common.addWidget(self.common_duration)
        self.end_label = label("Calculated end time: 16:00")
        common.addWidget(self.end_label)
        common.addStretch()
        common.addWidget(button("Apply to all dates", self.apply_common))
        self.common_start.timeChanged.connect(self.update_end)
        self.common_duration.valueChanged.connect(self.update_end)
        layout.addLayout(common)
        layout.addWidget(label("SESSION SETTINGS", "eyebrow"))
        self.dates_table = QTableWidget(0, 4)
        self.dates_table.setHorizontalHeaderLabels(["Export this date", "Template date (D/M)", "Class start", "Duration (minutes)"])
        self.dates_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.dates_table.verticalHeader().hide()
        self.dates_table.setMinimumHeight(130)
        layout.addWidget(self.dates_table, 1)
        self.import_message = label("Choose both workbooks to continue. Only explicitly selected dates will be exported.", "notice")
        layout.addWidget(self.import_message)
        actions = QHBoxLayout()
        actions.addStretch()
        self.analyze_button = button("Analyze Attendance", self.analyze, True)
        self.analyze_button.setEnabled(False)
        actions.addWidget(self.analyze_button)
        layout.addLayout(actions)

    def make_review(self):
        layout = self.page("Every student. Your final say.", "Double-click Attendance Status or Minutes to edit. Use Review decision for source details and optional reasons.")
        self.stats = label("")
        self.stats.setStyleSheet("font-size:14px;font-weight:600;padding:12px;background:white;border-radius:8px")
        layout.addWidget(self.stats)
        filters = QHBoxLayout()
        self.search = QLineEdit()
        self.search.setPlaceholderText("Search student name or ID")
        self.search.setClearButtonEnabled(True)
        self.search.setAccessibleName("Search student name or ID")
        self.day_filter = QComboBox()
        self.day_filter.setAccessibleName("Review date")
        self.category_filter = QComboBox()
        self.category_filter.addItems(["All Students", "Present", "Late", "Absent", "Manual Changes", "Warnings", "Duplicate Responses"])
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
            self.end_label.setText(f"Calculated end time: {config.end:%H:%M}")
        except ValueError as error:
            self.end_label.setText(str(error))

    def apply_common(self):
        for check, start, duration in self.date_controls.values():
            start.setTime(self.common_start.time())
            duration.setValue(self.common_duration.value())

    def confirm_discard(self):
        return QMessageBox.question(self, "Discard manual decisions?", "This action discards manual attendance decisions. Continue?", QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No, QMessageBox.StandardButton.No) == QMessageBox.StandardButton.Yes

    def load_input(self, kind, path):
        if self.session and any(row.manual for row in self.session.rows.values()) and not self.confirm_discard():
            return False
        try:
            value = (read_template(path) if kind == "template" else read_forms(path)) if path else None
            digest = sha256(path) if path and kind == "forms" else None
        except Exception as error:
            # GUI boundary: no stack trace or personal content is persisted.
            self.import_message.setText(str(error) if isinstance(error, ValueError) else "Cannot read this workbook. Check its format, permissions, and contents.")
            return False
        self.session = None
        if kind == "template":
            self.template = value
            self.template_card.display(path)
        else:
            self.responses, self.forms_path, self.forms_hash = value, path, digest
            self.forms_card.display(path)
        self.rebuild_dates()
        self.analyze_button.setEnabled(bool(self.template and self.responses))
        self.steps[1].setEnabled(False)
        self.steps[2].setEnabled(False)
        self.import_message.setText("Workbooks validated. Confirm each class time and the dates to export." if self.template and self.responses else "Choose both workbooks to continue.")
        return True

    def rebuild_dates(self):
        self.date_controls = {}
        self.dates_table.setRowCount(len(self.template.dates) if self.template else 0)
        if not self.template:
            return
        response_days = {response.day for response in self.responses or []}
        for row, day in enumerate(self.template.dates):
            check = QCheckBox("Export")
            check.setChecked(day in response_days)
            start = QTimeEdit(self.common_start.time())
            start.setDisplayFormat("HH:mm")
            duration = QSpinBox()
            duration.setRange(1, 1440)
            duration.setValue(self.common_duration.value())
            self.date_controls[day] = check, start, duration
            self.dates_table.setCellWidget(row, 0, check)
            item = QTableWidgetItem(day)
            item.setFlags(item.flags() & ~Qt.ItemFlag.ItemIsEditable)
            self.dates_table.setItem(row, 1, item)
            self.dates_table.setCellWidget(row, 2, start)
            self.dates_table.setCellWidget(row, 3, duration)
            self.dates_table.setRowHeight(row, 44)

    def selected_days(self):
        return {day for day, controls in self.date_controls.items() if controls[0].isChecked()}

    def analyze(self):
        if not self.template or not self.responses:
            return False
        try:
            if not self.selected_days():
                raise ValueError("Select at least one date to export.")
            configs = {day: ClassConfig(time(start.time().hour(), start.time().minute()), duration.value()) for day, (_, start, duration) in self.date_controls.items()}
            rows, unmatched = build_review(self.template, self.responses, configs)
            if not any(row.responses for row in rows):
                raise ValueError("No responses match both a template student and a template date. Check the selected workbooks; no absences have been inferred.")
            if self.session:
                self.session.merge_recalculation(rows)
            else:
                self.session = ReviewSession(rows)
            self.unmatched = unmatched
        except ValueError as error:
            self.import_message.setText(str(error))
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
        self.navigate(1)
        return True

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
        text = "\n".join(f"Forms row {response.row} · S{response.student_id} · {response.day}" for response in self.unmatched)
        message = QMessageBox(self)
        message.setWindowTitle("Unmatched Forms responses")
        message.setText(f"{len(self.unmatched)} responses do not match a student and date in the template. No students were added.")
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
        self.export_button.setEnabled(bool(days) and unresolved == 0)
        self.success_actions.hide()
        self.export_message.setText("Resolve unknown existing records before export." if unresolved else "Review warnings before exporting. Existing records are preserved unless you explicitly changed or reset them.")
        self.stack.setCurrentIndex(2)
        self.update_steps(2)

    def choose_destination(self):
        path = QFileDialog.getExistingDirectory(self, "Choose output folder", self.destination.text())
        if path:
            self.destination.setText(path)

    def export(self):
        self.export_button.setEnabled(False)
        try:
            if not self.destination.text().strip():
                raise ValueError("Choose an output folder.")
            if sha256(self.template.path) != self.template.sha256 or sha256(self.forms_path) != self.forms_hash:
                raise ValueError("An input changed. Reimport the workbooks before exporting.")
            configs = {day: ClassConfig(time(start.time().hour(), start.time().minute()), duration.value()) for day, (_, start, duration) in self.date_controls.items()}
            if any(row.config != configs[row.day] for row in self.session.rows.values()):
                raise ValueError("Class settings changed after analysis. Return to Import and select Analyze Attendance.")
            self.output, self.last_validation = export_attendance(self.template, list(self.session.rows.values()), self.selected_days(), Path(self.destination.text()), self.forms_path, self.forms_hash, self.correction_report.isChecked())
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
            self.export_button.setEnabled(True)

    def open_output(self, folder):
        if self.output:
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(self.output.parent if folder else self.output)))

    def new_transfer(self):
        if self.session and any(row.manual for row in self.session.rows.values()) and not self.confirm_discard():
            return False
        self.template = self.responses = self.forms_path = self.forms_hash = self.session = None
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
        if self.session and any(row.manual for row in self.session.rows.values()) and not self.confirm_discard():
            event.ignore()
        else:
            event.accept()
