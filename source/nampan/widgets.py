"""Reusable pieces of UI."""
from PySide6.QtCore import QEvent, QPointF, QRectF, QSize, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QFont, QFontMetrics, QIcon, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import (QAbstractButton, QAbstractItemView, QButtonGroup, QDialog, QFrame, QGridLayout, QHBoxLayout,
                               QHeaderView, QLabel, QLineEdit, QPushButton, QScrollArea, QTableWidget, QTableWidgetItem,
                               QToolTip, QVBoxLayout, QWidget)

from . import theme
from .i18n import t
from .icons import icon, pixmap
from .money import CURRENCIES, fmt, parse


def label(text="", role="", wrap=False, align=None):
    w = QLabel(text)
    w.setTextFormat(Qt.PlainText)
    if role:
        w.setProperty("role", role)
    w.setWordWrap(wrap)
    if align is not None:
        w.setAlignment(align)
    return w


def button(text="", kind="", ico="", slot=None, tip=""):
    b = QPushButton((" " if ico and text else "") + text.replace("&", "&&"))
    if kind:
        b.setProperty("kind", kind)
    if ico:
        color = {"primary": "#FFFFFF", "dangerfill": "#FFFFFF", "onpine": "#FFFFFF", "danger": theme.RED}.get(kind, theme.INK)
        b.setIcon(icon(ico, color))
        b.setIconSize(QSize(20, 20))
    if tip:
        b.setToolTip(tip)
        b.setAccessibleName(tip)
    b.setFocusPolicy(Qt.TabFocus)
    b.setAutoDefault(False)
    b.setCursor(Qt.PointingHandCursor)
    if slot:
        b.clicked.connect(lambda *_: slot())
    return b


def hbox(*ws, gap=8, margins=(0, 0, 0, 0)):
    return _fill(QHBoxLayout(), ws, gap, margins)


def vbox(*ws, gap=8, margins=(0, 0, 0, 0)):
    return _fill(QVBoxLayout(), ws, gap, margins)


def _fill(lay, ws, gap, margins):
    lay.setSpacing(gap)
    lay.setContentsMargins(*margins)
    for w in ws:
        if w is None:
            lay.addStretch(1)
        elif isinstance(w, int):
            lay.addSpacing(w)
        elif isinstance(w, QWidget):
            lay.addWidget(w)
        else:
            lay.addLayout(w)
    return lay


def clear_layout(lay):
    while lay.count():
        it = lay.takeAt(0)
        if it.widget():
            it.widget().hide()
            it.widget().deleteLater()
        elif it.layout():
            clear_layout(it.layout())


def card(*ws, gap=10, margins=(18, 16, 18, 18)):
    f = QFrame()
    f.setObjectName("card")
    f.setLayout(vbox(*ws, gap=gap, margins=margins))
    return f


def field(text, w):
    lb = label(text, "label")
    if isinstance(w, QWidget):
        lb.setBuddy(w)
        w.setAccessibleName(text)
    return vbox(lb, w, gap=5)


def scroll(w):
    s = QScrollArea()
    s.setWidgetResizable(True)
    s.setFrameShape(QFrame.NoFrame)
    s.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
    s.setWidget(w)
    return s


class Segmented(QWidget):
    changed = Signal(object)

    def __init__(self, options, value=None, kind="seg", icons=None):
        super().__init__()
        self.group = QButtonGroup(self)
        self.group.setExclusive(True)
        lay = hbox(gap=6)
        self.setLayout(lay)
        self.by = {}
        for key, text in options:
            b = button((" " if icons else "") + text, kind)
            b.setCheckable(True)
            if icons:
                ic = icon(icons[key], theme.INK)
                ic.addPixmap(pixmap(icons[key], "#FFFFFF"), QIcon.Normal, QIcon.On)
                b.setIcon(ic)
                b.setIconSize(QSize(20, 20))
            self.group.addButton(b)
            self.by[key] = b
            lay.addWidget(b, 1)
            b.clicked.connect(lambda _=0, k=key: self.changed.emit(k))
        self.set(value if value is not None else options[0][0])

    def set(self, key):
        self.by[key].setChecked(True)

    def value(self):
        return next(k for k, b in self.by.items() if b.isChecked())


class MoneyEdit(QLineEdit):
    """Amount input. Groups thousands while typing when the currency has no decimals."""

    def __init__(self, code, amount=None):
        super().__init__()
        self.code = code
        self.dec = CURRENCIES[code][1]
        self.setPlaceholderText("0")
        if amount is not None:
            self.set(amount)
        self.textEdited.connect(self._group)

    def _group(self, s):
        if self.dec:
            return
        digits = "".join(c for c in s if c.isascii() and c.isdigit())[:11]
        right = sum(c.isdigit() for c in s[self.cursorPosition():])
        out = fmt(int(digits) * 100, self.code, False) if digits else ""
        self.setText(out)
        pos = len(out)
        while right and pos:
            pos -= 1
            right -= out[pos].isdigit()
        self.setCursorPosition(pos)

    def set(self, amount):
        self.setText(fmt(amount, self.code, False) if amount is not None else "")

    def amount(self):
        return parse(self.text(), self.code) if self.text().strip() else None

    def press(self, key):
        """Key from the on-screen keypad."""
        s = "" if self.hasSelectedText() else self.text()
        s = s[:-1] if key == "back" else s + key
        self.setText(s)
        self.setCursorPosition(len(s))
        self.textEdited.emit(s)


class Keypad(QWidget):
    pressed = Signal(str)

    def __init__(self, extra="000"):
        super().__init__()
        g = QGridLayout(self)
        g.setContentsMargins(0, 0, 0, 0)
        g.setSpacing(6)
        for n, k in enumerate(["7", "8", "9", "4", "5", "6", "1", "2", "3", extra, "0", "back"]):
            if not k:
                continue
            back = k == "back"
            b = button("" if back else k, "key", "back" if back else "", tip=t("Delete last digit") if back else "")
            b.setFocusPolicy(Qt.NoFocus)
            b.clicked.connect(lambda _=0, k=k: self.pressed.emit(k))
            g.addWidget(b, n // 3, n % 3)


class ItemTile(QAbstractButton):
    H = 104

    def __init__(self, item, price):
        super().__init__()
        self.item, self.price, self.n = item, price, 0
        self.setFocusPolicy(Qt.TabFocus)
        self.setCursor(Qt.PointingHandCursor)
        self.setFixedHeight(self.H)
        self.setEnabled(bool(item["available"]))
        self.setAccessibleName(f"{item['name']} {price}")
        self.setToolTip(item["name"] if len(item["name"]) > 34 else "")

    def set_count(self, n):
        if n != self.n:
            self.n = n
            self.update()

    def enterEvent(self, e):
        self.update()

    def leaveEvent(self, e):
        self.update()

    def sizeHint(self):
        return QSize(160, self.H)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        on = self.isEnabled()
        r = QRectF(self.rect()).adjusted(1, 1, -1, -1)
        if self.isDown():
            r.adjust(2, 2, -2, -2)
        path = QPainterPath()
        path.addRoundedRect(r, 9, 9)
        p.fillPath(path, QColor(theme.PAPER if on else "#E0E7E1"))
        p.save()
        p.setClipPath(path)
        p.fillRect(QRectF(r.left(), r.top(), r.width(), 7), QColor(self.item["color"] if on else "#B7C3BB"))
        p.restore()
        strong = on and (self.n or self.hasFocus() or self.underMouse())
        p.setPen(QPen(QColor(self.item["color"] if strong else theme.LINE), 2 if strong else 1))
        p.drawPath(path)
        f = QFont("Segoe UI")
        f.setPixelSize(15)
        f.setWeight(QFont.DemiBold)
        p.setFont(f)
        p.setPen(QColor(theme.INK if on else "#5F6E65"))
        box = r.adjusted(12, 15, -12, -34)
        p.drawText(box, Qt.AlignLeft | Qt.AlignTop, self._two_lines(QFontMetrics(f), self.item["name"], int(box.width())))
        f2 = QFont("Bahnschrift")
        f2.setPixelSize(17)
        f2.setWeight(QFont.DemiBold)
        p.setFont(f2)
        p.setPen(QColor(theme.PINE if on else "#5F6E65"))
        p.drawText(r.adjusted(12, 0, -12, -9), Qt.AlignLeft | Qt.AlignBottom, self.price if on else t("Sold out"))
        if self.n:
            w = max(26, QFontMetrics(f2).horizontalAdvance(str(self.n)) + 14)
            b = QRectF(r.right() - w - 8, r.bottom() - 33, w, 26)
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(theme.GOLD))
            p.drawRoundedRect(b, 13, 13)
            p.setPen(QColor(theme.INK))
            p.drawText(b, Qt.AlignCenter, str(self.n))

    @staticmethod
    def _two_lines(fm, text, w):
        first, words = "", text.split()
        while words and fm.horizontalAdvance(f"{first} {words[0]}".strip()) <= w:
            first = f"{first} {words.pop(0)}".strip()
        if not first:
            return fm.elidedText(text, Qt.ElideRight, w)
        return first + "\n" + fm.elidedText(" ".join(words), Qt.ElideRight, w)


class TileGrid(QWidget):
    """Grid whose column count follows the available width."""

    def __init__(self, min_w=150, gap=10):
        super().__init__()
        self.min_w, self.gap, self.tiles = min_w, gap, []

    def set_tiles(self, tiles):
        for x in self.tiles:
            x.hide()
            x.deleteLater()
        self.tiles = tiles
        for x in tiles:
            x.setParent(self)
            x.show()
        self._place()

    def _place(self):
        w = max(self.width(), self.min_w)
        cols = max(1, (w + self.gap) // (self.min_w + self.gap))
        cw = (w - self.gap * (cols - 1)) / cols
        for n, x in enumerate(self.tiles):
            x.setGeometry(round(n % cols * (cw + self.gap)), n // cols * (x.H + self.gap), round(cw), x.H)
        rows = -(-len(self.tiles) // cols)
        self.setMinimumHeight(rows * (self.tiles[0].H + self.gap) if self.tiles else 0)

    def resizeEvent(self, _):
        self._place()


class Table(QTableWidget):
    """Read-only list. columns: (heading, width or 0 for stretch, right aligned?)"""

    def __init__(self, columns, row_h=48):
        super().__init__(0, len(columns))
        self.columns = columns
        self.setHorizontalHeaderLabels([c[0] for c in columns])
        self.verticalHeader().hide()
        self.verticalHeader().setDefaultSectionSize(row_h)
        self.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.setSelectionMode(QAbstractItemView.SingleSelection)
        self.setVerticalScrollMode(QAbstractItemView.ScrollPerPixel)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.setShowGrid(False)
        self.setWordWrap(False)
        self.setTabKeyNavigation(False)
        h = self.horizontalHeader()
        h.setHighlightSections(False)
        h.setSectionsClickable(False)
        for n, (_, w, right) in enumerate(columns):
            h.setSectionResizeMode(n, QHeaderView.Fixed if w else QHeaderView.Stretch)
            if w:
                self.setColumnWidth(n, w)
            self.horizontalHeaderItem(n).setTextAlignment(Qt.AlignVCenter | (Qt.AlignRight if right else Qt.AlignLeft))

    def fill(self, rows):
        """rows: lists of str or QWidget."""
        self.setUpdatesEnabled(False)
        self.clearContents()
        self.setRowCount(len(rows))
        for r, row in enumerate(rows):
            for c, v in enumerate(row):
                if isinstance(v, QWidget):
                    self.setItem(r, c, QTableWidgetItem(""))
                    self.setCellWidget(r, c, v)
                else:
                    it = QTableWidgetItem(v)
                    it.setTextAlignment(Qt.AlignVCenter | (Qt.AlignRight if self.columns[c][2] else Qt.AlignLeft))
                    if len(v) > 24:
                        it.setToolTip(v)
                    self.setItem(r, c, it)
        self.setUpdatesEnabled(True)

    def fit(self):
        """Show every row without an inner scroll bar."""
        self.setFixedHeight(44 + self.rowCount() * self.verticalHeader().defaultSectionSize())


def cell(*ws):
    w = QWidget()
    w.setLayout(hbox(*ws, gap=6, margins=(6, 0, 6, 0)))
    w.setObjectName("cell")
    return w


class Switch(QAbstractButton):
    def __init__(self, on, name):
        super().__init__()
        self.setCheckable(True)
        self.setChecked(on)
        self.setFixedSize(50, 34)
        self.setCursor(Qt.PointingHandCursor)
        self.setFocusPolicy(Qt.TabFocus)
        self.setAccessibleName(name)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(QPen(QColor(theme.GOLD), 2) if self.hasFocus() else Qt.NoPen)
        p.setBrush(QColor(theme.PINE if self.isChecked() else "#8C9E94"))
        p.drawRoundedRect(QRectF(3, 5, 44, 24), 12, 12)
        p.setPen(Qt.NoPen)
        p.setBrush(Qt.white)
        p.drawEllipse(QRectF(26 if self.isChecked() else 6, 8, 18, 18))


class Toast(QFrame):
    def __init__(self, parent):
        super().__init__(parent)
        self.setObjectName("toast")
        self.text = label("")
        self.setLayout(hbox(self.text, margins=(20, 13, 20, 13)))
        self.timer = QTimer(self, singleShot=True, interval=3200)
        self.timer.timeout.connect(self.hide)
        self.setAttribute(Qt.WA_TransparentForMouseEvents)
        self.hide()

    def show_text(self, s):
        self.text.setText(s)
        self.adjustSize()
        pw = self.parentWidget()
        self.move((pw.width() - self.width()) // 2, pw.height() - self.height() - 28)
        self.show()
        self.raise_()
        self.timer.start()


class Sheet(QDialog):
    """Modal dialog: rounded paper over a dimmed window."""

    def __init__(self, app, title, width=440, sub=""):
        super().__init__(app.window)
        self.app = app
        self.setWindowFlags(Qt.Dialog | Qt.FramelessWindowHint | Qt.NoDropShadowWindowHint)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setWindowTitle(title)
        self.frame = QFrame()
        self.frame.setObjectName("sheet")
        self.body = vbox(gap=14, margins=(24, 20, 24, 22))
        self.frame.setLayout(self.body)
        self.setLayout(vbox(self.frame))
        self.setFixedWidth(width)
        self.title = label(title, "h2", wrap=True)
        self.head = vbox(self.title, gap=2)
        if sub:
            self.head.addWidget(label(sub, "muted", wrap=True))
        self.x = button("", "icon", "close", self.reject, t("Close"))
        row = hbox()
        row.addLayout(self.head, 1)
        row.addWidget(self.x, 0, Qt.AlignTop)
        self.body.addLayout(row)
        self.error = label("", "error", wrap=True)
        self.error.hide()

    def fail(self, msg):
        self.error.setText(msg)
        self.error.setVisible(bool(msg))
        self.adjustSize()

    def buttons(self, *ws):
        self.body.addWidget(self.error)
        self.body.addLayout(hbox(*ws))

    def place(self):
        self.adjustSize()
        g = self.parentWidget().frameGeometry()
        self.move(g.center().x() - self.width() // 2, max(g.top() + 8, g.center().y() - self.height() // 2))

    def run(self):
        win = self.parentWidget()
        dim = QWidget(win)
        dim.setStyleSheet("background: rgba(10,35,27,115)")
        dim.setGeometry(win.rect())
        dim.show()
        dim.raise_()
        self.place()
        try:
            return self.exec() == QDialog.Accepted
        finally:
            dim.hide()
            dim.deleteLater()


def primary(text, slot, kind="primary", ico=""):
    b = button(text, kind, ico, slot)
    b.setDefault(True)
    return b


def confirm(app, title, text, yes, danger=False, no=None):
    d = Sheet(app, title)
    d.body.addWidget(label(text, wrap=True))
    d.buttons(None, button(no or t("Cancel"), slot=d.reject), primary(yes, d.accept, "dangerfill" if danger else "primary"))
    return d.run()


class BarChart(QWidget):
    """One series of columns with hover details. data: (short label, long label, amount)."""

    def __init__(self, money, compact):
        super().__init__()
        self.money, self.compact = money, compact
        self.data, self.hover = [], -1
        self.setMinimumHeight(230)
        self.setMouseTracking(True)

    def set_data(self, data):
        self.data, self.hover = data, -1
        self.setAccessibleName("; ".join(f"{b}: {self.money(v)}" for _, b, v in data if v))
        self.update()

    def _plot(self):
        return QRectF(62, 26, self.width() - 70, self.height() - 54)

    @staticmethod
    def nice(top):
        """Axis step that gives at most 4 clean gridlines. Never below one currency unit."""
        step = 100
        while True:
            for m in (1, 2, 5):
                if step * m * 4 >= top:
                    return step * m
            step *= 10

    def mouseMoveEvent(self, e):
        r = self._plot()
        n = int((e.position().x() - r.left()) // (r.width() / len(self.data))) if self.data else -1
        n = n if 0 <= n < len(self.data) else -1
        if n != self.hover:
            self.hover = n
            self.update()
        if n >= 0:
            QToolTip.showText(e.globalPosition().toPoint(), f"{self.data[n][1]}\n{self.money(self.data[n][2])}", self)
        else:
            QToolTip.hideText()

    def leaveEvent(self, _):
        self.hover = -1
        self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        r = self._plot()
        f = QFont("Segoe UI")
        f.setPixelSize(12)
        p.setFont(f)
        top = max([v for *_, v in self.data], default=0)
        if not top:
            p.setPen(QColor(theme.MUTED))
            p.drawText(self.rect(), Qt.AlignCenter, t("No sales in this period."))
            return
        step = self.nice(top)
        ymax = -(-top // step) * step
        for k in range(ymax // step + 1):
            y = round(r.bottom() - r.height() * k * step / ymax) + 0.5
            p.setPen(QPen(QColor("#DDE6DF"), 1))
            p.drawLine(QPointF(r.left(), y), QPointF(r.right(), y))
            p.setPen(QColor(theme.MUTED))
            p.drawText(QRectF(0, y - 9, r.left() - 8, 18), Qt.AlignRight | Qt.AlignVCenter, self.compact(k * step))
        band = r.width() / len(self.data)
        bw = min(24.0, max(2.0, band - 2))
        fm = QFontMetrics(f)
        every = max(1, int(-(-(max(fm.horizontalAdvance(a) for a, *_ in self.data) + 10) // band)))
        peak = max(range(len(self.data)), key=lambda i: self.data[i][2])
        for n, (short, _, v) in enumerate(self.data):
            cx = r.left() + band * (n + 0.5)
            if v:
                h = max(2.0, r.height() * v / ymax)
                b = QRectF(cx - bw / 2, r.bottom() - h, bw, h)
                rad = min(4.0, bw / 2, h)
                path = QPainterPath(b.bottomLeft())
                path.lineTo(b.left(), b.top() + rad)
                path.quadTo(b.topLeft(), b.topLeft() + QPointF(rad, 0))
                path.lineTo(b.right() - rad, b.top())
                path.quadTo(b.topRight(), b.topRight() + QPointF(0, rad))
                path.lineTo(b.bottomRight())
                path.closeSubpath()
                p.fillPath(path, QColor("#1B947A" if n == self.hover else theme.PINE))
                if n == peak:
                    p.setPen(QColor(theme.INK))
                    x = min(max(cx - 60, r.left()), self.width() - 120)
                    tw = fm.horizontalAdvance(self.compact(v)) + 8
                    p.fillRect(QRectF(x + 60 - tw / 2, b.top() - 19, tw, 16), QColor(theme.PAPER))
                    p.drawText(QRectF(x, b.top() - 20, 120, 18),Qt.AlignCenter, self.compact(v))
            if n % every == 0:
                p.setPen(QColor(theme.MUTED))
                p.drawText(QRectF(cx - 40, r.bottom() + 6, 80, 18), Qt.AlignCenter, short)


class HLine(QFrame):
    def __init__(self, color=theme.LINE):
        super().__init__()
        self.setFixedHeight(1)
        self.setStyleSheet(f"background:{color};border:none")


class ElideLabel(QLabel):
    """Single-line label that shortens with … instead of pushing the layout wider."""

    def __init__(self, text, role=""):
        super().__init__()
        self.full = text
        self.setTextFormat(Qt.PlainText)
        if role:
            self.setProperty("role", role)

    def minimumSizeHint(self):
        return QSize(10, self.sizeHint().height())

    def sizeHint(self):
        return QSize(self.fontMetrics().horizontalAdvance(self.full) + 4, self.fontMetrics().height() + 2)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setPen(self.palette().color(self.foregroundRole()))
        s = self.fontMetrics().elidedText(self.full, Qt.ElideRight, self.width())
        p.drawText(self.rect(), Qt.AlignLeft | Qt.AlignVCenter, s)

    def event(self, e):
        if e.type() == QEvent.ToolTip:
            self.setToolTip(self.full if self.fontMetrics().horizontalAdvance(self.full) > self.width() else "")
        return super().event(e)
