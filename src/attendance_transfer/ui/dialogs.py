"""Explicit comparison of source, previous, calculated, and final records."""

from PySide6.QtWidgets import QComboBox, QDialog, QDialogButtonBox, QFormLayout, QLabel, QLineEdit, QMessageBox, QPushButton, QSpinBox, QVBoxLayout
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
        form.addRow("Calculated record", QLabel(f"{row.automatic.status} · {row.automatic.minutes} minutes" if row.automatic else "Automatic attendance disabled for this date"))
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
