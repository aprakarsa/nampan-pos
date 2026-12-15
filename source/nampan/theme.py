"""Enamel-tray look: deep pine, white paper, marigold for the one button that takes money."""
from pathlib import Path

ASSETS = (Path(__file__).parent / "assets").as_posix()
BG, PAPER, INK, MUTED, LINE = "#E9EFE9", "#FFFFFF", "#15241D", "#56665D", "#CFDAD2"
PINE, PINE_DARK, PINE_SOFT = "#0E5A46", "#0A3F32", "#DCEAE3"
GOLD, GOLD_DARK, RED, RED_SOFT = "#F5B031", "#E09A16", "#AE3426", "#F9E6E2"
DISPLAY = '"Bahnschrift", "Segoe UI"'

QSS = f"""
* {{ font-family: "Segoe UI"; font-size: 14px; color: {INK}; outline: none; }}
QMainWindow, #page {{ background: {BG}; }}
QScrollArea, QScrollArea > QWidget > QWidget {{ background: transparent; border: none; }}
QLabel {{ background: transparent; }}
QLabel[role="title"] {{ font-family: {DISPLAY}; font-size: 25px; font-weight: 600; }}
QLabel[role="h2"] {{ font-family: {DISPLAY}; font-size: 17px; font-weight: 600; }}
QLabel[role="muted"] {{ color: {MUTED}; font-size: 13px; }}
QLabel[role="label"] {{ color: {MUTED}; font-size: 13px; font-weight: 600; }}
QLabel[role="big"] {{ font-family: {DISPLAY}; font-size: 34px; font-weight: 600; }}
QLabel[role="stat"] {{ font-family: {DISPLAY}; font-size: 25px; font-weight: 600; }}
QLabel[role="error"] {{ color: {RED}; font-size: 13px; font-weight: 600; }}
#card {{ background: {PAPER}; border: 1px solid {LINE}; border-radius: 10px; }}

#rail {{ background: {PINE_DARK}; }}
#rail QToolButton {{ color: #BFD3CA; background: transparent; border: none; border-radius: 10px;
  font-size: 12px; font-weight: 600; padding: 8px 2px; }}
#rail QToolButton:hover {{ background: #125241; color: white; }}
#rail QToolButton:checked {{ background: {PAPER}; color: {PINE_DARK}; }}
#rail QToolButton:focus {{ border: 2px solid {GOLD}; }}

QPushButton {{ background: {PAPER}; border: 1px solid #B7C7BD; border-radius: 8px; padding: 0 16px;
  min-height: 40px; font-weight: 600; }}
QPushButton:hover {{ background: #F2F7F3; border-color: {PINE}; }}
QPushButton:pressed {{ background: {PINE_SOFT}; }}
QPushButton:focus {{ border: 2px solid {PINE}; }}
QPushButton:disabled {{ color: #8FA096; background: #F1F5F1; border-color: {LINE}; }}
QPushButton[kind="primary"] {{ background: {PINE}; border-color: {PINE}; color: white; }}
QPushButton[kind="primary"]:hover {{ background: #11705A; }}
QPushButton[kind="primary"]:pressed {{ background: {PINE_DARK}; }}
QPushButton[kind="primary"]:focus {{ border: 2px solid {GOLD}; }}
QPushButton[kind="primary"]:disabled {{ background: #A9BDB3; border-color: #A9BDB3; color: white; }}
QPushButton[kind="pay"] {{ background: {GOLD}; border: none; font-family: {DISPLAY}; font-size: 21px; font-weight: 700;
  min-height: 58px; border-radius: 10px; }}
QPushButton[kind="pay"]:hover {{ background: #FFC04A; }}
QPushButton[kind="pay"]:pressed {{ background: {GOLD_DARK}; }}
QPushButton[kind="pay"]:focus {{ border: 2px solid white; }}
QPushButton[kind="pay"]:disabled {{ background: #2A6453; color: #8DB0A2; }}
QPushButton[kind="danger"] {{ color: {RED}; border-color: #DDB2AB; }}
QPushButton[kind="danger"]:hover {{ background: {RED_SOFT}; border-color: {RED}; }}
QPushButton[kind="dangerfill"] {{ color: white; background: {RED}; border-color: {RED}; }}
QPushButton[kind="dangerfill"]:hover {{ background: #C5402F; }}
QPushButton[kind="onpine"] {{ background: #155F4C; border: 1px solid #2B7763; color: white; min-height: 40px; padding: 0 8px; font-size: 13px; }}
QPushButton[kind="onpine"]:hover {{ background: #1D7560; }}
QPushButton[kind="onpine"]:focus {{ border: 2px solid {GOLD}; }}
QPushButton[kind="onpine"]:disabled {{ color: #6E9C8C; background: #114D3D; border-color: #1B5D4B; }}
QPushButton[kind="icon"] {{ padding: 0; min-width: 38px; max-width: 38px; min-height: 38px; }}
QPushButton[kind="step"] {{ padding: 0; min-width: 32px; max-width: 32px; min-height: 32px; max-height: 32px; border-radius: 16px; }}
QPushButton[kind="key"] {{ font-family: {DISPLAY}; font-size: 21px; min-height: 52px; min-width: 60px; padding: 0; }}
QPushButton[kind="chip"] {{ border-radius: 20px; padding: 0 18px; }}
QPushButton[kind="chip"]:checked, QPushButton[kind="seg"]:checked {{ background: {PINE}; border-color: {PINE}; color: white; }}
QPushButton[kind="seg"] {{ border-radius: 8px; padding: 0 12px; }}
QPushButton[kind="line"] {{ border: none; border-radius: 6px; background: transparent; }}
QPushButton[kind="line"]:hover {{ background: #F0F5F1; }}

QLineEdit, QPlainTextEdit, QComboBox, QDateEdit, QSpinBox {{ background: {PAPER}; border: 1px solid #A9BBB0; border-radius: 8px;
  padding: 0 12px; min-height: 40px; selection-background-color: {PINE}; selection-color: white; }}
QPlainTextEdit {{ padding: 8px; }}
QLineEdit:focus, QPlainTextEdit:focus, QComboBox:focus, QDateEdit:focus {{ border: 2px solid {PINE}; padding: 0 11px; }}
QPlainTextEdit:focus {{ padding: 7px; }}
QLineEdit[big="true"] {{ font-family: {DISPLAY}; font-size: 27px; font-weight: 600; min-height: 54px; }}
QComboBox::drop-down, QDateEdit::drop-down {{ border: none; width: 34px; }}
QComboBox::down-arrow, QDateEdit::down-arrow {{ image: url("{ASSETS}/caret.svg"); width: 20px; height: 20px; }}
QComboBox QAbstractItemView {{ background: {PAPER}; border: 1px solid #A9BBB0; selection-background-color: {PINE_SOFT}; selection-color: {INK}; }}
QComboBox QAbstractItemView::item {{ min-height: 36px; padding-left: 8px; }}
#cell {{ background: transparent; }}
QCheckBox {{ spacing: 10px; min-height: 34px; background: transparent; }}
QCheckBox::indicator {{ width: 20px; height: 20px; border: 2px solid #7F958A; border-radius: 6px; background: white; }}
QCheckBox::indicator:hover, QCheckBox::indicator:focus {{ border-color: {PINE}; }}
QCheckBox::indicator:checked {{ background: {PINE}; border-color: {PINE}; image: url("{ASSETS}/check.svg"); }}

QTableWidget {{ background: {PAPER}; border: 1px solid {LINE}; border-radius: 10px; gridline-color: transparent;
  selection-background-color: {PINE_SOFT}; selection-color: {INK}; alternate-background-color: #F8FBF8; }}
QTableWidget::item {{ padding: 0 10px; border-bottom: 1px solid #E7EEE9; }}
QTableWidget::item:selected {{ background: {PINE_SOFT}; color: {INK}; }}
QHeaderView {{ background: transparent; }}
QHeaderView::section {{ background: {PAPER}; color: {MUTED}; border: none; border-bottom: 1px solid {LINE};
  padding: 10px 13px; font-size: 13px; font-weight: 600; }}
QTableCornerButton::section {{ background: {PAPER}; border: none; }}

QScrollBar:vertical {{ background: transparent; width: 12px; margin: 2px; }}
QScrollBar::handle:vertical {{ background: #B4C5BA; border-radius: 4px; min-height: 40px; }}
QScrollBar::handle:vertical:hover {{ background: #8FA698; }}
QScrollBar:horizontal {{ background: transparent; height: 12px; margin: 2px; }}
QScrollBar::handle:horizontal {{ background: #B4C5BA; border-radius: 4px; min-width: 40px; }}
QScrollBar::add-line, QScrollBar::sub-line {{ width: 0; height: 0; }}
QScrollBar::add-page, QScrollBar::sub-page {{ background: transparent; }}
#sheet {{ background: {PAPER}; border: 1px solid #9FB3A8; border-radius: 14px; }}
#toast {{ background: {INK}; border-radius: 10px; }}
#toast QLabel {{ color: white; font-weight: 600; }}
QToolTip {{ background: {INK}; color: white; border: none; padding: 6px 8px; }}
QMenu {{ background: {PAPER}; border: 1px solid #9FB3A8; padding: 6px; }}
QMenu::item {{ padding: 10px 24px 10px 12px; border-radius: 6px; }}
QMenu::item:selected {{ background: {PINE_SOFT}; }}
QMenu::item:disabled {{ color: #8FA096; }}
QCalendarWidget QToolButton {{ min-height: 30px; padding: 0 8px; background: {PAPER}; border: none; }}
QCalendarWidget QAbstractItemView {{ selection-background-color: {PINE}; selection-color: white; }}
"""
