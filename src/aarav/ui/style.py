"""Colours and the application icon."""

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QFont, QIcon, QPainter, QPalette, QPixmap

ACCENT = "#4FB3A5"

STYLE = """
QWidget { background: #14191F; color: #E8ECEF; font-family: "Segoe UI", "Nirmala UI"; font-size: 14px; }
QLabel#title { font-size: 18px; font-weight: 600; }
QLabel#status, QLabel#muted { color: #94A1AC; font-size: 12px; }
QLabel#user { background: #265A56; border-radius: 12px; padding: 9px 13px; }
QLabel#aarav { background: #212932; border-radius: 12px; padding: 9px 13px; }
QLabel#note { color: #94A1AC; font-size: 12px; padding: 2px 6px; }
QLabel#links { color: #94A1AC; font-size: 12px; padding: 2px 6px; }
QScrollArea { border: none; }
QScrollBar:vertical { background: transparent; width: 10px; margin: 0; }
QScrollBar::handle:vertical { background: #3A4652; border-radius: 5px; min-height: 30px; }
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; }
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical { background: transparent; }
QLineEdit, QComboBox, QListWidget, QPlainTextEdit {
    background: #1B222A; border: 1px solid #323D48; border-radius: 8px; padding: 8px; }
QLineEdit:focus, QPlainTextEdit:focus { border-color: #4FB3A5; }
QPushButton { background: #232C35; border: 1px solid #323D48; border-radius: 8px; padding: 8px 14px; }
QPushButton:hover { background: #2C3742; }
QPushButton:focus { border-color: #4FB3A5; }
QPushButton:disabled { color: #5E6A75; }
QPushButton:checked { border-color: #4FB3A5; color: #7FD6C9; }
QPushButton#send { background: #4FB3A5; color: #0E1317; border: none; font-weight: 600; }
QPushButton#send:disabled { background: #2B3B3D; color: #6B7B7E; }
QPushButton#mic { font-size: 16px; font-weight: 600; padding: 10px 18px; }
QPushButton#mic[recording="true"] { background: #B3443F; border-color: #B3443F; color: white; }
"""


def app_icon(size: int = 64, listening: bool = False) -> QIcon:
    """The red icon means that the microphone is open."""
    return QIcon(avatar(size, "#E05A52" if listening else ACCENT))


def avatar(size: int, colour: str = ACCENT) -> QPixmap:
    """AARAV's mark: a letter A in a ring."""
    pixmap = QPixmap(size, size)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(QColor(colour))
    painter.drawEllipse(0, 0, size, size)
    painter.setPen(QColor("#0E1317"))
    font = QFont("Segoe UI", weight=QFont.Weight.Bold)
    font.setPixelSize(int(size * 0.56))
    painter.setFont(font)
    painter.drawText(QRectF(0, 0, size, size), Qt.AlignmentFlag.AlignCenter, "A")
    painter.end()
    return pixmap


def link_colours(palette: QPalette) -> QPalette:
    """Links cannot be coloured in the style sheet, and Windows' dark blue is unreadable here."""
    for role in (QPalette.ColorRole.Link, QPalette.ColorRole.LinkVisited):
        palette.setColor(role, QColor("#7FB5FF"))
    return palette
