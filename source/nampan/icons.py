"""Small stroke icons, drawn on a 24x24 grid."""
from functools import lru_cache

from PySide6.QtCore import QByteArray, QRectF, Qt
from PySide6.QtGui import QIcon, QPainter, QPixmap
from PySide6.QtSvg import QSvgRenderer

P = {
    "sell": "M3 15h18M5 15a7 7 0 0 1 14 0M12 8V6M10.5 6h3M4 18.5h16",
    "held": "M12 3 3 8l9 5 9-5zM3 12.5l9 5 9-5M3 17l9 5 9-5",
    "sales": "M5 3v18l2.3-1.6L9.7 21l2.3-1.6L14.3 21l2.4-1.6L19 21V3l-2.3 1.6L14.3 3 12 4.6 9.7 3 7.3 4.6zM9 9h6M9 13h6",
    "menu": "M4 9h12v6a5 5 0 0 1-5 5H9a5 5 0 0 1-5-5zM16 10.5h1.5a2.5 2.5 0 0 1 0 5H16M8 3v2.5M12 3v2.5",
    "reports": "M4 20h16M7 20v-6M12 20V5M17 20V10",
    "settings": "M4 7h9M17 7h3M4 17h3M11 17h9M15 5v4M9 15v4",
    "search": "M11 4a7 7 0 1 0 0 14 7 7 0 0 0 0-14M16 16l5 5",
    "plus": "M12 5v14M5 12h14", "minus": "M5 12h14", "close": "M6 6l12 12M18 6 6 18", "check": "M4.5 12.5l5 5 10-11",
    "trash": "M4 7h16M9 7V4h6v3M6 7l1 13h10l1-13M10 11v5.5M14 11v5.5",
    "edit": "M4 20l1-4.5L16 4.5l3.5 3.5L8.5 19zM13.5 7l3.5 3.5",
    "print": "M7 9V3h10v6M7 17H4V9h16v8h-3M7 14h10v7H7z",
    "percent": "M6 18 18 6M7.5 5.5a2 2 0 1 0 0 4 2 2 0 0 0 0-4M16.5 14.5a2 2 0 1 0 0 4 2 2 0 0 0 0-4",
    "cash": "M3 6h18v12H3zM12 9.5a2.5 2.5 0 1 0 0 5 2.5 2.5 0 0 0 0-5M6.2 9.5h.05M17.8 14.5h.05",
    "card": "M3 5.5h18v13H3zM3 10h18M6.5 14.5h4",
    "qr": "M4 4h6v6H4zM14 4h6v6h-6zM4 14h6v6H4zM14 14h2.5v2.5M20 14v6M14 20h3",
    "lock": "M6 11h12v9H6zM8.5 11V8a3.5 3.5 0 0 1 7 0v3",
    "down": "M12 4v11M7.5 11l4.5 4.5L16.5 11M4 20h16", "up": "M12 16V4M7.5 8.5 12 4l4.5 4.5M4 20h16",
    "caret_up": "M6 15l6-6 6 6", "caret_down": "M6 9l6 6 6-6",
    "dots": "M5.5 12h.05M12 12h.05M18.5 12h.05", "back": "M20 5H9l-6 7 6 7h11zM11 9.5l5 5M16 9.5l-5 5",
    "pause": "M8 5v14M16 5v14", "kitchen": "M7 20h10M7 20v-6a4.5 4.5 0 1 1 1.5-8.7 4 4 0 0 1 7 0A4.5 4.5 0 1 1 17 14v6M7 17h10",
}


@lru_cache(maxsize=400)
def pixmap(name: str, color: str, size: int = 20, dpr: float = 2.0) -> QPixmap:
    width = 2.6 if name == "dots" else 1.8
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24"><path d="{P[name]}" fill="none" '
           f'stroke="{color}" stroke-width="{width}" stroke-linecap="round" stroke-linejoin="round"/></svg>')
    pm = QPixmap(int(size * dpr), int(size * dpr))
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    QSvgRenderer(QByteArray(svg.encode())).render(p, QRectF(0, 0, size * dpr, size * dpr))
    p.end()
    pm.setDevicePixelRatio(dpr)
    return pm


def icon(name, color, size=20, disabled="#9DABA2") -> QIcon:
    ic = QIcon(pixmap(name, color, size))
    ic.addPixmap(pixmap(name, disabled, size), QIcon.Disabled)
    return ic


APP_SVG = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 256 256">
<rect x="8" y="8" width="240" height="240" rx="54" fill="#0E5A46"/>
<ellipse cx="128" cy="186" rx="92" ry="20" fill="#F5B031"/><ellipse cx="128" cy="181" rx="74" ry="11" fill="#D9921A"/>
<path d="M78 96h88v46a36 36 0 0 1-36 36h-16a36 36 0 0 1-36-36z" fill="#FFFFFF"/>
<path d="M166 108h12a20 20 0 0 1 0 40h-14" fill="none" stroke="#FFFFFF" stroke-width="12"/>
<path d="M104 78c-10-12 8-18 0-32M138 78c-10-12 8-18 0-32" fill="none" stroke="#F5B031" stroke-width="9" stroke-linecap="round"/>
</svg>"""


def app_pixmap(size: int) -> QPixmap:
    pm = QPixmap(size, size)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing)
    QSvgRenderer(QByteArray(APP_SVG.encode())).render(p, QRectF(0, 0, size, size))
    p.end()
    return pm


def app_icon() -> QIcon:
    ic = QIcon()
    for s in (16, 24, 32, 48, 64, 128, 256):
        ic.addPixmap(app_pixmap(s))
    return ic
