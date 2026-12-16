"""Explicit comparison of source, previous, calculated, and final records."""

from PySide6.QtWidgets import QComboBox, QDialog, QDialogButtonBox, QFormLayout, QLabel, QLineEdit, QMessageBox, QPushButton, QSpinBox, QVBoxLayout, QHBoxLayout, QListWidget, QListWidgetItem
from PySide6.QtCore import Qt

from ..core.models import Decision


class CorrectionDialog(QDialog):
    def __init__(self, session, key, parent=None):
        super().__init__(parent)
        self.session, self.key = session, key
        row = session.rows[key]
        self.setWindowTitle("Review attendance decision")
        self.setMinimumWidth(550)
        layout = QVBoxLayout(self)
        title = QLabel(f"S{row.student.student_id} · {row.student.name} · {row.day}")
        title.setWordWrap(True)
        layout.addWidget(title)
        form = QFormLayout()
        form.addRow("Existing record", QLabel(f"{row.existing[0]} · {row.existing[1]} minutes"))
        form.addRow("Calculated record", QLabel(f"{row.automatic.status} · {row.automatic.minutes} minutes" if row.automatic else "No reliable automatic decision"))
        self.responses = QComboBox()
        for response in row.responses:
            self.responses.addItem(f"Forms row {response.row} · completed {response.completed:%Y-%m-%d %H:%M:%S}")
        if not row.responses:
            self.responses.addItem("No Forms response — manual edits do not create a timestamp")
        else:
            self.responses.setCurrentIndex(row.selected_response % len(row.responses))
        form.addRow("Recorded responses", self.responses)
        choose = QPushButton("Use selected response")
        choose.setEnabled(bool(row.responses))
        choose.clicked.connect(self.use_response)
        form.addRow("", choose)
        self.status = QComboBox()
        self.status.addItems(["Present", "Late", "Absent"])
        self.minutes = QSpinBox()
        self.minutes.setRange(0, row.config.duration)
        final = row.final or row.automatic
        if final:
            self.status.setCurrentText(final.status)
            self.minutes.setValue(final.minutes)
        else:
            self.status.insertItem(0, "Choose status…")
            self.status.setCurrentIndex(0)
            self.minutes.setValue(0)
        self.status.currentTextChanged.connect(self.status_changed)
        self.reason = QLineEdit(row.reason)
        self.reason.setPlaceholderText("Optional: QR code unavailable, early departure, …")
        form.addRow("Final attendance status", self.status)
        form.addRow("Final minutes", self.minutes)
        form.addRow("Reason (optional)", self.reason)
        layout.addLayout(form)
        reset = QPushButton("Reset to automatic")
        reset.clicked.connect(self.reset)
        layout.addWidget(reset)
        warning = QLabel("; ".join(row.warnings))
        warning.setWordWrap(True)
        layout.addWidget(warning)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(self.save)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)
        for item in self.findChildren(QLabel):
            item.setTextFormat(Qt.TextFormat.PlainText)

    def status_changed(self, status):
        if status == "Absent":
            self.minutes.setValue(0)
        elif self.minutes.value() == 0:
            self.minutes.setValue(self.session.rows[self.key].config.duration)

    def save(self):
        try:
            self.session.edit(self.key, Decision(self.status.currentText(), self.minutes.value()), self.reason.text())
        except ValueError as error:
            QMessageBox.warning(self, "Invalid attendance", str(error))
            return
        self.accept()

    def reset(self):
        self.session.reset(self.key)
        self.accept()

    def use_response(self):
        try:
            self.session.use_response(self.key, self.responses.currentIndex())
        except ValueError as error:
            QMessageBox.warning(self, "Cannot select response", str(error))
            return
        self.accept()


class ResponseDialog(QDialog):
    """Operate on original Forms row numbers, never on list positions."""

    def __init__(self, window):
        super().__init__(window)
        self.window = window
        self.setWindowTitle("Resolve responses")
        self.resize(710, 540)
        layout = QVBoxLayout(self)
        self.records = QComboBox()
        self.records.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
        self.records.setAccessibleName("Forms response")
        self.details = QLabel()
        self.details.setTextFormat(Qt.TextFormat.PlainText)
        self.details.setWordWrap(True)
        self.details.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        layout.addWidget(self.records)
        layout.addWidget(self.details)
        self.search = QLineEdit()
        self.search.setPlaceholderText("Search enrolled students by name or ID")
        self.search.setAccessibleName("Search enrolled students")
        layout.addWidget(self.search)
        self.students = QListWidget()
        self.students.setAccessibleName("Enrolled students")
        for student in window.template.students:
            item = QListWidgetItem(f"S{student.student_id} · {student.name}", self.students)
            item.setData(Qt.ItemDataRole.UserRole, student.student_id)
        layout.addWidget(self.students)
        self.reason = QLineEdit()
        self.reason.setPlaceholderText("Reason (required for exclusion)")
        self.reason.setAccessibleName("Resolution reason")
        layout.addWidget(self.reason)
        actions = QHBoxLayout()
        self.match = QPushButton("Match to student")
        self.exclude = QPushButton("Exclude response")
        self.undo = QPushButton("Undo resolution")
        self.choose = QPushButton("Review duplicates…")
        for control in (self.match, self.exclude, self.undo, self.choose):
            control.setAutoDefault(False)
            actions.addWidget(control)
        layout.addLayout(actions)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)
        self.match.clicked.connect(self.apply_match)
        self.exclude.clicked.connect(self.apply_exclusion)
        self.undo.clicked.connect(lambda: self.apply(None))
        self.choose.clicked.connect(self.review_duplicates)
        self.search.textChanged.connect(self.filter_students)
        self.students.itemSelectionChanged.connect(self.update_actions)
        self.records.currentIndexChanged.connect(self.show_record)
        self.reason.textChanged.connect(self.update_actions)
        self.populate()

    def populate(self, selected=None):
        self.records.blockSignals(True)
        self.records.clear()
        self.actions = {a.row: a for a in self.window.session.context.resolutions}
        self.duplicates = {r.row: row.key for row in self.window.session.rows.values()
                           if len(row.responses) > 1 for r in row.responses}
        self.entries = {}
        for record in self.window.responses:
            number = record.row
            action = self.actions.get(number)
            evidence = self.window.evidence.get(record.day)
            if action:
                issue = f"Matched to S{action.student_id}" if action.student_id else "Excluded"
            elif record.issue:
                issue = record.issue
            elif not evidence:
                issue = "Date not found in template"
            elif evidence.year_issue:
                issue = "Ambiguous or incompatible year"
            elif (record.student_id, record.day) not in self.window.session.rows:
                issue = "Unknown student · ID is outside the roster"
            elif number in self.duplicates:
                issue = "Duplicate response"
            else:
                continue
            self.entries[number] = record, issue
            self.records.addItem(f"Forms row {number} · {record.day} · {issue}", number)
        self.records.blockSignals(False)
        self.records.setCurrentIndex(max(0, self.records.findData(selected)))
        self.show_record()

    def show_record(self):
        self.number = self.records.currentData()
        self.students.clearSelection()
        self.reason.clear()
        self.search.clear()
        if self.number is None:
            self.details.setText("All responses matched. No issues to review.")
        else:
            record, issue = self.entries[self.number]
            action = self.actions.get(self.number)
            status = action.reason if action else "Original response"
            if key := self.duplicates.get(self.number):
                status += f" · Duplicate for S{key[0]}"
            self.details.setText(f"{issue} · {status}\nStart: {record.started or 'Invalid'}    Completion: {record.completed or 'Invalid'}\n"
                                 f"Name: {record.name or '—'}    Email: {record.email or '—'}\n"
                                 f"Declared ID: {record.declared or '—'}    Email ID: {record.student_id or record.unverified_id or '—'}")
        self.update_actions()

    def filter_students(self, query):
        self.students.clearSelection()
        for index in range(self.students.count()):
            item = self.students.item(index)
            item.setHidden(query.casefold() not in item.text().casefold())

    def update_actions(self):
        record = self.entries.get(self.number, (None,))[0]
        valid = bool(record and record.started and record.completed and record.started.date() == record.completed.date()
                     and record.started <= record.completed and record.day in self.window.template.dates)
        self.match.setEnabled(valid and bool(self.students.selectedItems()))
        self.exclude.setEnabled(bool(record and self.reason.text().strip()))
        self.undo.setEnabled(self.number in self.actions)
        self.choose.setEnabled(self.number in self.duplicates)

    def apply_match(self):
        item = self.students.selectedItems()[0]
        student_id = item.data(Qt.ItemDataRole.UserRole)
        record = self.entries[self.number][0]
        duplicate = self.window.session.rows[student_id, record.day].responses
        prompt = f"Match Forms row {self.number} to {item.text()} on {record.day}?"
        if duplicate:
            prompt += " Review the duplicate responses after matching."
        if QMessageBox.question(self, "Confirm match", prompt, defaultButton=QMessageBox.StandardButton.No) == QMessageBox.StandardButton.Yes:
            self.apply(student_id)

    def apply_exclusion(self):
        if QMessageBox.question(self, "Confirm exclusion", f"Exclude Forms row {self.number}? Check any unresolved attendance afterward.",
                                defaultButton=QMessageBox.StandardButton.No) == QMessageBox.StandardButton.Yes:
            self.apply("")

    def apply(self, student_id):
        if self.window.resolve_response(self.number, student_id, self.reason.text().strip()):
            self.populate(self.number)
        else:
            QMessageBox.warning(self, "Cannot resolve response", self.window.resolution_error)

    def review_duplicates(self):
        CorrectionDialog(self.window.session, self.duplicates[self.number], self).exec()
        self.window.model.refresh()
