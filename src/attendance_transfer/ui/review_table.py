"""Editable model with stable keys and a filter proxy."""

from PySide6.QtCore import QAbstractTableModel, QModelIndex, QSortFilterProxyModel, Qt, Signal
from PySide6.QtGui import QColor
from PySide6.QtWidgets import QComboBox, QSpinBox, QStyledItemDelegate

from ..core.attendance import ReviewSession
from ..core.models import Decision


class ReviewModel(QAbstractTableModel):
    changed = Signal()
    invalid = Signal(str)
    headers = ["Student ID", "Student Name", "Date", "Check-in Time", "Attendance Status", "Minutes", "Source", "Warnings", "Manual Edit"]

    def __init__(self, session: ReviewSession, parent=None):
        super().__init__(parent)
        self.session = session
        self.keys = list(session.rows)

    def rowCount(self, parent=QModelIndex()):
        return 0 if parent.isValid() else len(self.keys)

    def columnCount(self, parent=QModelIndex()):
        return 0 if parent.isValid() else len(self.headers)

    def headerData(self, section, orientation, role=Qt.ItemDataRole.DisplayRole):
        if role == Qt.ItemDataRole.DisplayRole:
            return self.headers[section] if orientation == Qt.Orientation.Horizontal else section + 1

    def data(self, index, role=Qt.ItemDataRole.DisplayRole):
        if not index.isValid():
            return None
        row = self.session.rows[self.keys[index.row()]]
        values = ["S" + row.student.student_id, row.student.name, row.day,
                  row.completion.strftime("%H:%M:%S") if row.completion else "No response",
                  row.final.status if row.final else "Needs review", row.final.minutes if row.final else "—",
                  row.source, "; ".join(row.warnings), "Manual" if row.changed_at else ""]
        if role in {Qt.ItemDataRole.DisplayRole, Qt.ItemDataRole.EditRole}:
            return values[index.column()]
        if role == Qt.ItemDataRole.ToolTipRole:
            automatic = f"{row.automatic.code} / {row.automatic.minutes}" if row.automatic else "No reliable decision"
            return f"Existing: {row.existing[0]} / {row.existing[1]}\nAutomatic: {automatic}\nReason: {row.reason or 'None'}\n" + "; ".join(row.warnings)
        if role == Qt.ItemDataRole.ForegroundRole and index.column() in {4, 8}:
            color = "#165fa8" if index.column() == 8 else {"Present": "#18734d", "Late": "#8b5800", "Absent": "#a63a43"}.get(values[4], "#a63a43")
            return QColor(color)
        return None

    def flags(self, index):
        flags = super().flags(index)
        if index.isValid() and index.column() in {4, 5}:
            row = self.session.rows[self.keys[index.row()]]
            if row.automatic is not None or row.manual_review:
                flags |= Qt.ItemFlag.ItemIsEditable
        return flags

    def setData(self, index, value, role=Qt.ItemDataRole.EditRole):
        if role != Qt.ItemDataRole.EditRole or index.column() not in {4, 5}:
            return False
        key = self.keys[index.row()]
        row = self.session.rows[key]
        old = row.final or row.automatic
        if index.column() == 4:
            minutes = 0 if value == "Absent" else ((old.minutes if old else 0) or row.config.duration)
            decision = Decision(value, minutes)
        else:
            if old is None:
                self.invalid.emit("Choose an explicit attendance status before editing minutes.")
                return False
            decision = Decision(old.status, value)
        try:
            self.session.edit(key, decision, row.reason)
        except ValueError as error:
            self.invalid.emit(str(error))
            return False
        self.dataChanged.emit(self.index(index.row(), 0), self.index(index.row(), 8))
        self.changed.emit()
        return True

    def refresh(self):
        self.beginResetModel()
        self.keys = list(self.session.rows)
        self.endResetModel()
        self.changed.emit()


class ReviewProxy(QSortFilterProxyModel):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.day, self.query, self.category = "", "", "All Students"
        self.setSortCaseSensitivity(Qt.CaseSensitivity.CaseInsensitive)

    def filterAcceptsRow(self, source_row, parent):
        model = self.sourceModel()
        row = model.session.rows[model.keys[source_row]]
        if self.day and row.day != self.day:
            return False
        if self.query.casefold() not in ("S" + row.student.student_id + " " + row.student.name).casefold():
            return False
        return {
            "All Students": True,
            "Present": bool(row.final and row.final.status == "Present"),
            "Late": bool(row.final and row.final.status == "Late"),
            "Absent": bool(row.final and row.final.status == "Absent"),
            "Manual Changes": bool(row.changed_at),
            "Needs Review": row.final is None or bool(row.warnings),
            "Existing Records": row.existing[0] not in {"", "--"},
            "Warnings": bool(row.warnings or row.final is None),
            "Duplicate Responses": len(row.responses) > 1,
            "Undecided": row.final is None,
        }[self.category]


class DecisionDelegate(QStyledItemDelegate):
    def createEditor(self, parent, option, index):
        if index.column() == 4:
            editor = QComboBox(parent)
            editor.addItems(["Present", "Late", "Absent"])
            return editor
        editor = QSpinBox(parent)
        source = index.model().mapToSource(index)
        model = source.model()
        row = model.session.rows[model.keys[source.row()]]
        editor.setRange(0, row.config.duration)
        return editor

    def setEditorData(self, editor, index):
        value = index.data(Qt.ItemDataRole.EditRole)
        if isinstance(editor, QComboBox):
            editor.setCurrentText(value)
        else:
            editor.setValue(value if isinstance(value, int) else 0)

    def setModelData(self, editor, model, index):
        model.setData(index, editor.currentText() if isinstance(editor, QComboBox) else editor.value())
