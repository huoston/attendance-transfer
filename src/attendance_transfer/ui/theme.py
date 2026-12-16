"""A restrained, high-contrast light theme with native focus handling."""

from pathlib import Path

CONTROL_DIRECTORY = Path(__file__).resolve().parents[1] / "resources" / "controls"

STYLE = """
QMainWindow, QDialog { background: #f3f5f8; color: #14243b; }
QWidget { font-family: 'Segoe UI', 'Helvetica Neue', sans-serif; font-size: 13px; color: #14243b; }
QScrollArea > QWidget > QWidget { background: #f3f5f8; }
QLabel#brand { font-size: 23px; font-weight: 700; }
QLabel#eyebrow { color: #49627c; font-size: 11px; font-weight: 700; }
QLabel#title { font-size: 28px; font-weight: 700; }
QLabel#muted { color: #52647a; }
QFrame#card { background: white; border: 1px solid #cbd4df; border-radius: 12px; }
QFrame#header { background: white; border-bottom: 1px solid #d6dde6; }
QFrame#actionBar { background: white; border-top: 1px solid #d6dde6; }
QPushButton { background: white; border: 1px solid #a7b7ca; border-radius: 6px; padding: 9px 15px; font-weight: 600; }
QPushButton:hover { background: #eaf0f7; border-color: #52749a; }
QPushButton:focus { border: 2px solid #2463b5; }
QPushButton#primary { background: #16395f; color: white; border: 1px solid #16395f; }
QPushButton#primary:hover { background: #245080; }
QPushButton:pressed, QPushButton#primary:pressed { background: #123254; color: white; }
QPushButton:disabled { background: #e4e9ef; color: #52647a; border-color: #d5dde6; }
QPushButton#primary:disabled { background: #e4e9ef; color: #64748b; border-color: #c5cfdb; }
QLineEdit, QAbstractSpinBox, QComboBox, QTextEdit, QPlainTextEdit { background: white; color: #14243b; border: 1px solid #8295ad; border-radius: 5px; padding: 6px 8px; selection-background-color: #215B96; selection-color: #FFFFFF; }
QLineEdit:focus, QAbstractSpinBox:focus, QComboBox:focus, QTextEdit:focus, QPlainTextEdit:focus { border: 2px solid #2463b5; }
QLineEdit:read-only { background: #f7f9fc; color: #3f556f; }
QLineEdit:disabled, QAbstractSpinBox:disabled, QComboBox:disabled { background: #edf1f6; color: #5c6c80; border-color: #b4c1d0; }
QAbstractSpinBox, QComboBox { padding-right: 30px; }
QAbstractSpinBox QLineEdit, QComboBox QLineEdit { border: none; background: transparent; padding: 0px; min-height: 0px; selection-background-color: #215B96; selection-color: #FFFFFF; }
QAbstractSpinBox::up-button { subcontrol-origin: border; subcontrol-position: top right; width: 24px; border-left: 1px solid #b4c1d0; border-bottom: 1px solid #cbd4df; border-top-right-radius: 4px; background: #eaf0f7; }
QAbstractSpinBox::down-button { subcontrol-origin: border; subcontrol-position: bottom right; width: 24px; border-left: 1px solid #b4c1d0; border-bottom-right-radius: 4px; background: #eaf0f7; }
QAbstractSpinBox::up-button:hover, QAbstractSpinBox::down-button:hover { background: #d9e6f5; }
QAbstractSpinBox::up-arrow { image: url("__CONTROLS__/arrow-up.svg"); width: 12px; height: 8px; }
QAbstractSpinBox::down-arrow { image: url("__CONTROLS__/arrow-down.svg"); width: 12px; height: 8px; }
QAbstractSpinBox::up-arrow:disabled { image: url("__CONTROLS__/arrow-up-disabled.svg"); }
QAbstractSpinBox::down-arrow:disabled { image: url("__CONTROLS__/arrow-down-disabled.svg"); }
QComboBox::drop-down { subcontrol-origin: border; subcontrol-position: top right; width: 26px; border-left: 1px solid #b4c1d0; background: #eaf0f7; border-top-right-radius: 4px; border-bottom-right-radius: 4px; }
QComboBox::down-arrow { image: url("__CONTROLS__/arrow-down.svg"); width: 12px; height: 8px; }
QComboBox::down-arrow:disabled { image: url("__CONTROLS__/arrow-down-disabled.svg"); }
QComboBox QAbstractItemView, QListView, QListWidget { background: white; color: #14243b; selection-background-color: #dbe9f9; selection-color: #12365b; }
QTableView, QTableWidget { background: white; alternate-background-color: #f4f7fb; border: 1px solid #c8d3df; gridline-color: #e4eaf1; selection-background-color: #dbe9f9; selection-color: #12365b; }
QHeaderView::section { background: #eaf0f6; border: none; border-bottom: 1px solid #c8d3df; padding: 10px 8px; font-weight: 600; }
QTableView::item { padding: 5px; }
QLabel#notice { background: #fff6df; color: #654c0f; border-radius: 6px; padding: 10px; }
QCheckBox { spacing: 8px; min-height: 26px; padding: 2px; border: 1px solid transparent; }
QCheckBox:focus { border: 1px dashed #2463b5; border-radius: 3px; }
QCheckBox:disabled { color: #64748b; }
QCheckBox::indicator { width: 22px; height: 22px; }
QCheckBox::indicator:unchecked { image: url("__CONTROLS__/check-empty.svg"); }
QCheckBox::indicator:checked { image: url("__CONTROLS__/check-on.svg"); }
QCheckBox::indicator:indeterminate { image: url("__CONTROLS__/check-mixed.svg"); }
QCheckBox::indicator:unchecked:disabled { image: url("__CONTROLS__/check-empty-disabled.svg"); }
QCheckBox::indicator:checked:disabled { image: url("__CONTROLS__/check-on-disabled.svg"); }
QCheckBox::indicator:indeterminate:disabled { image: url("__CONTROLS__/check-mixed-disabled.svg"); }
QToolTip { background: #14243b; color: white; border: none; padding: 6px; }
""".replace("__CONTROLS__", CONTROL_DIRECTORY.as_posix())
