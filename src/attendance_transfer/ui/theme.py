"""A restrained, high-contrast light theme with native focus handling."""

STYLE = """
QMainWindow, QDialog { background: #f3f5f8; color: #14243b; }
QWidget { font-family: 'Segoe UI', 'Helvetica Neue', sans-serif; font-size: 13px; color: #14243b; }
QLabel#brand { font-size: 23px; font-weight: 700; }
QLabel#eyebrow { color: #49627c; font-size: 11px; font-weight: 700; }
QLabel#title { font-size: 28px; font-weight: 700; }
QLabel#muted { color: #52647a; }
QFrame#card { background: white; border: 1px solid #cbd4df; border-radius: 12px; }
QFrame#header { background: white; border-bottom: 1px solid #d6dde6; }
QPushButton { background: white; border: 1px solid #a7b7ca; border-radius: 6px; padding: 9px 15px; font-weight: 600; }
QPushButton:hover { background: #eaf0f7; border-color: #52749a; }
QPushButton:focus { border: 2px solid #2463b5; }
QPushButton#primary { background: #16395f; color: white; border: 1px solid #16395f; }
QPushButton#primary:hover { background: #245080; }
QPushButton:disabled { background: #e4e9ef; color: #728195; border-color: #d5dde6; }
QLineEdit, QSpinBox, QTimeEdit, QComboBox { background: white; border: 1px solid #acbacb; border-radius: 5px; padding: 7px; selection-background-color: #215b96; }
QTableView, QTableWidget { background: white; alternate-background-color: #f4f7fb; border: 1px solid #c8d3df; gridline-color: #e4eaf1; selection-background-color: #dbe9f9; selection-color: #12365b; }
QHeaderView::section { background: #eaf0f6; border: none; border-bottom: 1px solid #c8d3df; padding: 10px 8px; font-weight: 600; }
QTableView::item { padding: 5px; }
QLabel#notice { background: #fff6df; color: #654c0f; border-radius: 6px; padding: 10px; }
QCheckBox { spacing: 8px; }
QToolTip { background: #14243b; color: white; border: none; padding: 6px; }
"""
