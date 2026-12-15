"""Builds receipts, bills and kitchen tickets, and paints them on screen, PDF or a printer."""
from PySide6.QtCore import QMarginsF, QPointF, QRectF, QSizeF, Qt
from PySide6.QtGui import QFont, QFontMetricsF, QImage, QPageLayout, QPageSize, QPainter, QPdfWriter, QPen, QTextLayout, QTextOption

from .i18n import fmt_datetime, t
from .money import fmt, fmt_rate

METHOD = {"cash": "Cash", "card": "Card", "qr": "QR / e-wallet"}


def _font(mm, scale, bold=False):
    f = QFont("Segoe UI")
    f.setPixelSize(max(6, round(mm * scale)))
    f.setBold(bold)
    return f


def _layout(text, font, width, align=Qt.AlignLeft):
    """Wrapped text layout. Very long words break instead of running off the paper."""
    lay = QTextLayout(text, font)
    lay.setTextOption(QTextOption(align))
    opt = lay.textOption()
    opt.setWrapMode(QTextOption.WrapAtWordBoundaryOrAnywhere)
    lay.setTextOption(opt)
    lay.beginLayout()
    y = 0.0
    while True:
        ln = lay.createLine()
        if not ln.isValid():
            break
        ln.setLineWidth(width)
        ln.setPosition(QPointF(0, y))
        y += ln.height()
    lay.endLayout()
    return lay, y


class Text:
    def __init__(self, text, size=3.1, bold=False, align=Qt.AlignLeft, indent=0.0):
        self.a = (text, size, bold, align, indent)

    def draw(self, p, x, y, w, s):
        text, size, bold, align, indent = self.a
        h = 0
        for part in text.split("\n"):
            lay, lh = _layout(part, _font(size, s, bold), w - indent * s, align)
            if p:
                lay.draw(p, QPointF(x + indent * s, y + h))
            h += lh
        return h


class Pair:
    def __init__(self, left, right, size=3.1, bold=False):
        self.a = (left, right, size, bold)

    def draw(self, p, x, y, w, s):
        left, right, size, bold = self.a
        f = _font(size, s, bold)
        rw = QFontMetricsF(f).horizontalAdvance(right) + s
        lay, h = _layout(left, f, max(w - rw - s, w * 0.3))
        if p:
            lay.draw(p, QPointF(x, y))
            p.setFont(f)
            p.drawText(QRectF(x + w - rw, y, rw, h), Qt.AlignRight | Qt.AlignTop, right)
        return h


class Rule:
    def draw(self, p, x, y, w, s):
        if p:
            p.setPen(QPen(Qt.black, max(1, 0.2 * s), Qt.DashLine))
            p.drawLine(QPointF(x, y + 1.4 * s), QPointF(x + w, y + 1.4 * s))
            p.setPen(Qt.black)
        return 2.8 * s


class Gap:
    def __init__(self, mm=1.5):
        self.mm = mm

    def draw(self, p, x, y, w, s):
        return self.mm * s


def order_dict(store, o):
    """An unpaid Order in the same shape as a stored one."""
    import dataclasses
    from datetime import datetime
    return dict(number=None, status="open", type=o.type, ref=o.ref, created_at=datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                paid_at=None, service_bp=store.get_int("service_bp"), tax_bp=store.get_int("tax_bp"), method=None,
                tendered=None, change=None, lines=[dataclasses.asdict(x) for x in o.lines],
                **dataclasses.asdict(store.totals(o)))


def where(o):
    if o["type"] == "dine":
        return t("Table {n}", n=o["ref"]) if o["ref"] else t("Dine in")
    return f"{t('Takeaway')} · {o['ref']}" if o["ref"] else t("Takeaway")


def build(store, o, kind="receipt"):
    C = Qt.AlignHCenter
    cur = store.get("currency")
    m = lambda v, sym=False: fmt(v, cur, sym)
    when = fmt_datetime(o["paid_at"] or o["created_at"])
    if kind == "kitchen":
        out = [Text(t("KITCHEN"), 3.4, True, C), Text(where(o), 5.4, True, C), Text(when, 3, False, C), Rule()]
        for x in o["lines"]:
            out.append(Text(f"{x['qty']} × {x['name']}", 4.6, True))
            if x["note"]:
                out.append(Text(f"→ {x['note']}", 3.9, False, indent=4))
            out.append(Gap(1))
        return out + [Gap(4)]
    out = [Text(store.get("shop_name") or "Nampan POS", 5.2, True, C)]
    for k in ("address", "phone"):
        if store.get(k):
            out.append(Text(store.get(k), 2.9, False, C))
    out.append(Rule())
    if kind == "bill":
        out += [Text(t("BILL – NOT PAID YET"), 3.6, True, C), Gap(1)]
    if o["status"] == "void":
        out += [Text(t("VOID"), 5, True, C), Gap(1)]
    out.append(Pair(o["number"] or "", when) if o["number"] else Text(when))
    out += [Text(where(o)), Rule()]
    for x in o["lines"]:
        out += [Text(x["name"], 3.2, True), Pair(f"{x['qty']} × {m(x['price'])}", m(x["qty"] * x["price"]))]
        if x["note"]:
            out.append(Text(x["note"], 2.8, indent=2))
        out.append(Gap(0.7))
    out += [Rule(), Pair(t("Subtotal"), m(o["subtotal"]))]
    if o["discount"]:
        out.append(Pair(t("Discount"), m(-o["discount"])))
    if o["service"]:
        out.append(Pair(f"{t('Service')} {fmt_rate(o['service_bp'])}%", m(o["service"])))
    if o["tax"]:
        out.append(Pair(f"{t('Tax')} {fmt_rate(o['tax_bp'])}%", m(o["tax"])))
    if o["rounding"]:
        out.append(Pair(t("Rounding"), m(o["rounding"])))
    out += [Gap(0.8), Pair(t("TOTAL"), m(o["total"], True), 4.8, True)]
    if o["method"]:
        out += [Gap(0.8), Pair(t(METHOD[o["method"]]), m(o["tendered"]))]
        if o["method"] == "cash":
            out.append(Pair(t("Change"), m(o["change"])))
    if store.get("footer") and kind == "receipt":
        out += [Rule(), Text(store.get("footer"), 3, False, C)]
    return out + [Gap(4)]


WIDTH = {"58": (58, 48), "80": (80, 72), "A4": (80, 72)}  # paper mm, printable mm


def render_image(blocks, paper="80", scale=5.0, dpr=2.0) -> QImage:
    full, w = WIDTH[paper]
    s = scale * dpr
    h = sum(b.draw(None, 0, 0, w * s, s) for b in blocks) + 5 * s
    img = QImage(round(full * s), round(h), QImage.Format_RGB32)
    img.fill(Qt.white)
    p = QPainter(img)
    p.setRenderHints(QPainter.Antialiasing | QPainter.TextAntialiasing)
    y = 4 * s
    for b in blocks:
        y += b.draw(p, (full - w) / 2 * s, y, w * s, s)
    p.end()
    img.setDevicePixelRatio(dpr)
    return img


def _height_mm(blocks, w):
    return sum(b.draw(None, 0, 0, w * 20, 20) for b in blocks) / 20 + 6


def _paint(device, blocks, w, left, top, page_h, s):
    """Blocks never split across pages."""
    p = QPainter()
    if not p.begin(device):
        return False
    y, limit = top * s, (page_h - 3) * s
    for b in blocks:
        h = b.draw(None, 0, 0, w * s, s)
        if y + h > limit and y > top * s and not isinstance(b, Gap):
            device.newPage()
            y = top * s
        b.draw(p, left * s, y, w * s, s)
        y += h
    return p.end()


def save_pdf(blocks, path, paper="80"):
    full, w = WIDTH[paper]
    h = max(_height_mm(blocks, w), full + 1)
    pdf = QPdfWriter(str(path))
    pdf.setTitle("Receipt")
    pdf.setResolution(300)
    pdf.setPageLayout(QPageLayout(QPageSize(QSizeF(full, h), QPageSize.Millimeter, "Receipt", QPageSize.ExactMatch),
                                  QPageLayout.Portrait, QMarginsF(0, 0, 0, 0), QPageLayout.Millimeter))
    return _paint(pdf, blocks, w, (full - w) / 2, 3, h + 5, 300 / 25.4)


def printers():
    from PySide6.QtPrintSupport import QPrinterInfo
    return QPrinterInfo.availablePrinterNames()


def print_blocks(blocks, store, output_file=None):
    """Returns None on success, otherwise an i18n key that explains the problem."""
    from PySide6.QtPrintSupport import QPrinter, QPrinterInfo
    paper = store.get("paper")
    pr = QPrinter(QPrinter.HighResolution)
    if output_file:
        pr.setOutputFormat(QPrinter.PdfFormat)
        pr.setOutputFileName(str(output_file))
    else:
        names, want = printers(), store.get("printer")
        if not names:
            return "No printer was found in Windows."
        if want and want not in names:
            return "The chosen printer was not found. Please check Settings."
        if not want and QPrinterInfo.defaultPrinter().isNull():
            return "No printer was found in Windows."
        if want:
            pr.setPrinterName(want)
    pr.setDocName("Nampan POS")
    pr.setFullPage(True)
    full, w = WIDTH[paper]
    if paper != "A4":
        size = QPageSize(QSizeF(full, max(_height_mm(blocks, w), full + 1)), QPageSize.Millimeter, "Receipt", QPageSize.ExactMatch)
        pr.setPageSize(size)
        pr.setPageMargins(QMarginsF(0, 0, 0, 0), QPageLayout.Millimeter)
        left, top = (full - w) / 2, 2
    else:
        left, top = 15, 15
    page_h = pr.pageLayout().fullRect(QPageLayout.Millimeter).height()
    if not _paint(pr, blocks, w, left, top, page_h if paper == "A4" else page_h + 4, pr.resolution() / 25.4):
        return "Printing failed. Please check the printer."
    return None
