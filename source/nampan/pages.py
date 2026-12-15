"""Held orders, sales history, menu, reports and settings screens."""
import os
from datetime import date, datetime, timedelta
from pathlib import Path

from PySide6.QtCore import QDate, QStandardPaths, Qt, QTimer, Signal
from PySide6.QtWidgets import QCheckBox, QComboBox, QDateEdit, QFileDialog, QFrame, QGridLayout, QLineEdit, QPlainTextEdit, QWidget

from . import VERSION, receipt, theme
from .dialogs import (CategoryDialog, CodeDialog, ItemDialog, SetPinDialog, VoidDialog, confirm_delete_item, do_print, preview,
                      save_receipt_pdf)
from .i18n import compact, fmt_date, fmt_datetime, fmt_short, month_name, t
from .icons import icon, pixmap
from .money import CURRENCIES, fmt, fmt_rate, parse_rate
from .store import StoreError, export_xlsx
from .widgets import (BarChart, ElideLabel, Segmented, Switch, Table, TileGrid, button, card, cell, clear_layout, confirm, field,
                      hbox, label, scroll, vbox)


class Page(QWidget):
    def __init__(self, app, title):
        super().__init__()
        self.setObjectName("page")
        self.app, self.store = app, app.store
        self.top = hbox(label(title, "title"), None)
        self.lay = vbox(self.top, gap=14, margins=(22, 18, 22, 18))
        self.setLayout(self.lay)

    def refresh(self):
        pass


def documents(name):
    return str(Path(QStandardPaths.writableLocation(QStandardPaths.DocumentsLocation)) / name)


class RangePicker(QWidget):
    changed = Signal()

    def __init__(self):
        super().__init__()
        self.seg = Segmented([("today", t("Today")), ("yesterday", t("Yesterday")), ("week", t("7 days")),
                              ("month", t("This month")), ("custom", t("Choose dates"))])
        self.a, self.b = QDateEdit(QDate.currentDate()), QDateEdit(QDate.currentDate())
        self.dates = QWidget()
        self.dates.setLayout(hbox(self.a, label("–"), self.b, gap=6))
        for d, name in ((self.a, t("From")), (self.b, t("To"))):
            d.setCalendarPopup(True)
            d.setDisplayFormat("dd/MM/yyyy")
            d.setMinimumWidth(132)
            d.setAccessibleName(name)
            d.dateChanged.connect(lambda *_: self.changed.emit())
        self.setLayout(hbox(self.seg, self.dates, None))
        self.dates.hide()
        self.seg.changed.connect(self.pick)

    def pick(self, k):
        self.dates.setVisible(k == "custom")
        self.changed.emit()

    def value(self):
        now, k = date.today(), self.seg.value()
        if k == "custom":
            a, b = self.a.date().toPython(), self.b.date().toPython()
            return (a, b) if a <= b else (b, a)
        if k == "yesterday":
            return (now - timedelta(1),) * 2
        return {"today": now, "week": now - timedelta(6), "month": now.replace(day=1)}[k], now


# ---------------------------------------------------------------- held orders
class HeldCard(QFrame):
    H = 178

    def __init__(self, page, o):
        super().__init__()
        self.setObjectName("card")
        mins = max(0, int((datetime.now() - datetime.fromisoformat(o["created_at"])).total_seconds() // 60))
        ago = t("{n} min ago", n=mins) if mins < 60 else t("{n} h ago", n=mins // 60) if mins < 1440 else fmt_datetime(o["created_at"])
        o = {**o, **receipt_totals(page.store, o["id"])}
        head = ElideLabel(receipt.where(o), "h2")
        items = label(", ".join(f"{x['qty']}× {x['name']}" for x in o["lines"]), "muted", wrap=True, align=Qt.AlignTop)
        items.setFixedHeight(38)
        total = label(page.app.money(o["total"]))
        total.setStyleSheet(f"font-family:{theme.DISPLAY};font-size:19px;font-weight:600")
        self.open = button(t("Open"), "primary", slot=lambda: page.open(o["id"]))
        self.drop = button("", "icon", "trash", lambda: page.drop(o), t("Cancel held order"))
        row = hbox()
        row.addWidget(self.open, 1)
        row.addWidget(self.drop)
        self.setLayout(vbox(head, label(ago, "muted"), items, total, None, row, gap=3, margins=(16, 12, 16, 14)))


def receipt_totals(store, oid):
    """Totals with the tax and service set now, the same as the customer will pay."""
    import dataclasses
    return dataclasses.asdict(store.totals(store.resume(oid)))


class HeldPage(Page):
    def __init__(self, app):
        super().__init__(app, t("Held orders"))
        self.grid = TileGrid(250, 14)
        self.empty = label(t("No held orders. On the Sell screen, press Hold to keep an order here until the customer pays."),
                           "muted", wrap=True)
        inner = QWidget()
        inner.setLayout(vbox(self.empty, self.grid, None, gap=0))
        self.lay.addWidget(scroll(inner), 1)

    def refresh(self):
        rows = self.store.open_orders()
        self.grid.set_tiles([HeldCard(self, o) for o in rows])
        self.empty.setVisible(not rows)
        self.app.window.update_held()

    def open(self, oid):
        self.app.window.sell.open_held(oid)
        self.app.window.go("sell")

    def drop(self, o):
        if confirm(self.app, t("Cancel this held order?"), f"{receipt.where(o)} · {self.app.money(o['total'])}",
                   t("Yes, remove"), True, t("Keep it")):
            self.store.delete_open(o["id"])
            if self.app.window.sell.order.id == o["id"]:
                self.app.window.sell.reset()
            self.refresh()


# ---------------------------------------------------------------- sales history
class SalesPage(Page):
    def __init__(self, app):
        super().__init__(app, t("Sales"))
        self.range = RangePicker()
        self.range.changed.connect(self.refresh)
        self.search = QLineEdit()
        self.search.setPlaceholderText(t("Receipt number, table or name"))
        self.search.setClearButtonEnabled(True)
        self.search.addAction(icon("search", theme.MUTED), QLineEdit.LeadingPosition)
        self.search.textChanged.connect(self.refresh)
        self.table = Table([(t("Receipt"), 108, 0), (t("Time"), 126, 0), (t("Table / name"), 0, 0), (t("Payment"), 106, 0), (t("Total"), 120, 1)])
        self.table.itemSelectionChanged.connect(self.show_sale)
        self.sum = label("", "muted")
        self.side = QFrame()
        self.side.setObjectName("card")
        self.side.setFixedWidth(328)
        self.side_lay = vbox(gap=8, margins=(10, 12, 10, 12))
        self.side.setLayout(self.side_lay)
        left = vbox(self.search)
        left.addWidget(self.table, 1)
        left.addWidget(self.sum)
        body = hbox(gap=14)
        body.addLayout(left, 1)
        body.addWidget(self.side)
        self.lay.addWidget(self.range)
        self.lay.addLayout(body, 1)
        self.rows = []

    def refresh(self, *_, keep=None):
        self.rows = self.store.sales(*self.range.value(), self.search.text())
        self.table.blockSignals(True)
        short = {"cash": t("Cash"), "card": t("Card"), "qr": t("QR")}
        self.table.fill([[r["number"], fmt_short(r["paid_at"]), receipt.where(r),
                          t("VOID") if r["status"] == "void" else short[r["method"]],self.app.money(r["total"])] for r in self.rows])
        for n, r in enumerate(self.rows):
            if r["status"] == "void":
                for c in range(5):
                    it = self.table.item(n, c)
                    f = it.font()
                    f.setStrikeOut(c != 3)
                    it.setFont(f)
                    it.setForeground(Qt.darkRed if c == 3 else Qt.gray)
        self.table.clearSelection()
        self.table.blockSignals(False)
        good = [r for r in self.rows if r["status"] == "paid"]
        self.sum.setText(t("{n} sales · {a}", n=len(good), a=self.app.money(sum(r["total"] for r in good))))
        ids = [r["id"] for r in self.rows]
        if self.rows:
            self.table.selectRow(ids.index(keep) if keep in ids else 0)
        self.show_sale()

    def show_sale(self):
        clear_layout(self.side_lay)
        sel = self.table.selectionModel().selectedRows()
        if not sel:
            self.side_lay.addWidget(label(t("No sales here yet. Finished payments appear in this list."), "muted", wrap=True, align=Qt.AlignCenter))
            return
        s = self.store.order(self.rows[sel[0].row()]["id"])
        self.sale = s
        self.side_lay.addWidget(scroll(preview(self.store, s)), 1)
        if s["status"] == "void":
            self.side_lay.addWidget(label(f"{t('Void')} · {fmt_datetime(s['voided_at'])}\n{s['void_reason']}", "error", wrap=True))
        self.b_void = button(t("Void sale"), "danger", "back", self.void)
        self.b_void.setEnabled(s["status"] == "paid")
        self.side_lay.addLayout(hbox(button(t("Print"), "", "print", lambda: do_print(self.app, s)),
                                     button("PDF", "", "down", lambda: save_receipt_pdf(self.app, s), t("Save as PDF"))))
        self.side_lay.addWidget(self.b_void)

    def void(self):
        if not self.app.require_admin():
            return
        self.app.window.unlocked = False  # the PIN was for this one action
        d = VoidDialog(self.app, self.sale)
        if d.run():
            try:
                self.store.void(self.sale["id"], d.reason.text())
            except StoreError as e:
                self.app.toast(t(str(e)))
            QTimer.singleShot(0, self, lambda: self.refresh(keep=self.sale["id"]))


# ---------------------------------------------------------------- menu
class MenuPage(Page):
    def __init__(self, app):
        super().__init__(app, t("Menu"))
        self.tab = Segmented([("items", t("Items")), ("cats", t("Categories"))])
        self.tab.setFixedWidth(250)
        self.tab.changed.connect(lambda *_: self.refresh())
        self.add_btn = button("", "primary", "plus", self.add)
        self.top.addWidget(self.add_btn)
        self.search = QLineEdit()
        self.search.setPlaceholderText(t("Search items"))
        self.search.setClearButtonEnabled(True)
        self.search.addAction(icon("search", theme.MUTED), QLineEdit.LeadingPosition)
        self.search.textChanged.connect(lambda *_: self.refresh())
        self.cat = QComboBox()
        self.cat.setMinimumWidth(170)
        self.cat.currentIndexChanged.connect(lambda *_: self.refresh())
        self.filters = QWidget()
        row = hbox()
        row.addWidget(self.search, 1)
        row.addWidget(self.cat)
        self.filters.setLayout(row)
        keep = self.filters.sizePolicy()
        keep.setRetainSizeWhenHidden(True)
        self.filters.setSizePolicy(keep)
        bar = hbox(self.tab, gap=14)
        bar.addWidget(self.filters, 1)
        self.lay.addLayout(bar)
        self.items = Table([(t("Item"), 0, 0), (t("Category"), 160, 0), (t("Price"), 130, 1), (t("Available"), 110, 0), ("", 118, 0)], 52)
        self.items.cellDoubleClicked.connect(lambda r, c: self.edit_item(self.rows[r]))
        self.cats = Table([("", 50, 0), (t("Category"), 0, 0), (t("Items"), 90, 1), ("", 206, 0)], 52)
        self.cats.cellDoubleClicked.connect(lambda r, c: self.edit_cat(self.crows[r]))
        self.empty = label("", "muted", wrap=True)
        for w in (self.empty, self.items, self.cats):
            self.lay.addWidget(w)
        self.lay.addStretch(0)
        self.lay.setStretchFactor(self.items, 1)
        self.lay.setStretchFactor(self.cats, 1)

    def refresh(self):
        items = self.tab.value() == "items"
        self.add_btn.setText(" " + (t("Add item") if items else t("Add category")))
        self.filters.setVisible(items)
        self.crows = self.store.categories()
        want = self.cat.currentData()
        self.cat.blockSignals(True)
        self.cat.clear()
        self.cat.addItem(t("All categories"), None)
        for c in self.crows:
            self.cat.addItem(c["name"], c["id"])
        self.cat.setCurrentIndex(max(0, self.cat.findData(want)) if want else 0)
        self.cat.blockSignals(False)
        (self.fill_items if items else self.fill_cats)()

    def fill_items(self):
        self.rows = self.store.items(self.cat.currentData(), self.search.text())
        at = self.items.verticalScrollBar().value()
        data = []
        for r in self.rows:
            sw = Switch(bool(r["available"]), f"{t('Available')} {r['name']}")
            sw.toggled.connect(lambda on, r=r: self.toggle(r, on))
            data.append([r["name"], r["category"] or t("No category"), self.app.money(r["price"]), cell(sw, None),
                         cell(button("", "icon", "edit", lambda r=r: self.edit_item(r), f"{t('Edit')} {r['name']}"),
                              button("", "icon", "trash", lambda r=r: self.drop_item(r), f"{t('Delete')} {r['name']}"))])
        self.items.fill(data)
        self.items.verticalScrollBar().setValue(at)
        self.items.setVisible(bool(self.rows))
        self.cats.hide()
        self.empty.setVisible(not self.rows)
        self.empty.setText(t("Nothing matches your search.") if self.store.items() else t("No items yet. Press Add item to make your menu."))

    def fill_cats(self):
        data = []
        for n, c in enumerate(self.crows):
            dot = QFrame()
            dot.setFixedSize(22, 22)
            dot.setStyleSheet(f"background:{c['color']};border-radius:11px")
            up = button("", "icon", "caret_up", lambda c=c: self.move_cat(c, -1), f"{t('Move up')} {c['name']}")
            dn = button("", "icon", "caret_down", lambda c=c: self.move_cat(c, 1), f"{t('Move down')} {c['name']}")
            up.setEnabled(n > 0)
            dn.setEnabled(n < len(self.crows) - 1)
            data.append([cell(dot), c["name"], str(c["n"]),
                         cell(up, dn, button("", "icon", "edit", lambda c=c: self.edit_cat(c), f"{t('Edit')} {c['name']}"),
                              button("", "icon", "trash", lambda c=c: self.drop_cat(c), f"{t('Delete')} {c['name']}"))])
        self.cats.fill(data)
        self.cats.setVisible(bool(self.crows))
        self.items.hide()
        self.empty.setVisible(not self.crows)
        self.empty.setText(t("No categories yet. Categories group your items on the Sell screen."))

    def later(self):
        """Rebuilds the list after the click that asked for it has finished."""
        QTimer.singleShot(0, self, self.refresh)

    def toggle(self, r, on):
        self.store.set_available(r["id"], on)
        self.app.toast(t("{n} is available.", n=r["name"]) if on else t("{n} is marked sold out.", n=r["name"]))

    def add(self):
        if self.tab.value() == "cats":
            if CategoryDialog(self.app).run():
                self.later()
            return
        cat = self.cat.currentData()
        while True:
            d = ItemDialog(self.app, None, cat)
            if not d.run():
                break
            self.app.toast(t("Item saved."))
            self.refresh()
            cat = d.cat.currentData()
            if not d.again:
                break

    def edit_item(self, r):
        if ItemDialog(self.app, self.store.db.execute("SELECT * FROM items WHERE id=?", (r["id"],)).fetchone()).run():
            self.later()

    def drop_item(self, r):
        if confirm_delete_item(self.app, r):
            self.later()

    def move_cat(self, c, d):
        self.store.move_category(c["id"], d)
        self.later()

    def edit_cat(self, c):
        if CategoryDialog(self.app, c).run():
            self.later()

    def drop_cat(self, c):
        text = t("Its {n} items stay in your menu without a category.", n=c["n"]) if c["n"] else t("It has no items.")
        if confirm(self.app, t("Delete “{n}”?", n=c["name"]), text, t("Delete"), True):
            self.store.delete_category(c["id"])
            self.later()


# ---------------------------------------------------------------- reports
class ReportsPage(Page):
    def __init__(self, app):
        super().__init__(app, t("Reports"))
        self.top.addWidget(button(t("Save to Excel"), "", "down", self.export))
        self.range = RangePicker()
        self.range.changed.connect(self.refresh)
        self.lay.addWidget(self.range)
        self.stats = {}
        tiles = hbox(gap=12)
        for k, name in (("total", t("Total sales")), ("orders", t("Orders")), ("average", t("Average per order")), ("items", t("Items sold"))):
            self.stats[k] = label("", "stat")
            tiles.addWidget(card(label(name, "label"), self.stats[k], gap=2, margins=(16, 12, 16, 12)), 3 if k in ("total", "average") else 2)
        self.chart_title = label("", "h2")
        self.chart = BarChart(self.app.money, compact)
        self.best = Table([(t("Item"), 0, 0), (t("Qty"), 64, 1), (t("Amount"), 124, 1)], 38)
        self.pay = Table([(t("Payment"), 0, 0), (t("Orders"), 74, 1), (t("Amount"), 124, 1)], 38)
        self.parts = Table([(t("Breakdown"), 0, 0), (t("Amount"), 124, 1)], 38)
        for x in (self.best, self.pay, self.parts):
            x.setSelectionMode(Table.NoSelection)
            x.setFocusPolicy(Qt.NoFocus)
            x.setStyleSheet("QTableWidget{border:none}")
        self.best_note = label("", "muted")
        cols = hbox(gap=12)
        cols.addWidget(card(label(t("Best sellers"), "h2"), self.best, self.best_note, None), 1)
        cols.addWidget(card(label(t("Where the total comes from"), "h2"), self.pay, self.parts, None), 1)
        inner = QWidget()
        inner.setLayout(vbox(tiles, card(self.chart_title, self.chart), cols, None, gap=12, margins=(0, 0, 4, 0)))
        self.lay.addWidget(scroll(inner), 1)

    def refresh(self):
        d1, d2 = self.range.value()
        r = self.store.report(d1, d2)
        s, money = r["summary"], self.app.money
        for k, w in self.stats.items():
            w.setText(money(s[k]) if k in ("total", "average") else f"{s[k]:,}".replace(",", CURRENCIES[self.store.get("currency")][2]))
        data = []
        for k, v in r["series"]:
            if isinstance(k, int):
                data.append((f"{k:02d}", f"{k:02d}:00–{k:02d}:59", v))
            elif isinstance(k, date):
                data.append((str(k.day) if d1.month == d2.month else f"{k.day}/{k.month}", fmt_date(k.isoformat()), v))
            else:
                data.append((month_name(int(k[5:])), f"{month_name(int(k[5:]))} {k[:4]}", v))
        kind = r["series"][0][0]
        self.chart_title.setText(t("Sales by hour") if isinstance(kind, int) else t("Sales by day") if isinstance(kind, date) else t("Sales by month"))
        self.chart.set_data(data)
        self.best.fill([[b["name"], str(b["qty"]), money(b["amount"])] for b in r["best"][:10]])
        more = len(r["best"]) - 10
        self.best_note.setText(t("{n} more items are in the Excel file.", n=more) if more > 0 else
                               t("Amounts are before discount, service and tax.") if r["best"] else t("No sales in this period."))
        self.pay.fill([[t(receipt.METHOD[m["method"]]), str(m["n"]), money(m["amount"])] for m in r["methods"]])
        self.pay.setVisible(bool(r["methods"]))
        rows = [[t("Subtotal"), money(s["subtotal"])], [t("Discount"), money(-s["discount"])], [t("Service"), money(s["service"])],
                [t("Tax"), money(s["tax"])], [t("Rounding"), money(s["rounding"])], [t("Total"), money(s["total"])],
                [t("Void sales (not counted): {n}", n=s["voids"]), money(s["void_total"])]]
        self.parts.fill(rows)
        for x in (self.best, self.pay, self.parts):
            x.fit()

    def export(self):
        d1, d2 = self.range.value()
        name = f"{t('Sales')} {d1}" + (f" - {d2}" if d1 != d2 else "") + ".xlsx"
        path, _ = QFileDialog.getSaveFileName(self.app.window, t("Save to Excel"), documents(name), "Excel (*.xlsx)")
        if path:
            self.write(path, d1, d2)

    def write(self, path, d1, d2):
        import xlsxwriter.exceptions
        try:
            export_xlsx(self.store, d1, d2, path, t)
            self.app.toast(t("Saved."))
        except (OSError, xlsxwriter.exceptions.XlsxFileError):
            self.app.toast(t("The file could not be saved. Close it in Excel and try again."))


# ---------------------------------------------------------------- settings
class SettingsPage(Page):
    def __init__(self, app):
        super().__init__(app, t("Settings"))
        self.save_btn = button(t("Save changes"), "primary", "check", self.save)
        self.top.addWidget(self.save_btn)
        s = self.store
        self.shop, self.phone = QLineEdit(), QLineEdit()
        self.shop.setMaxLength(40)
        self.phone.setMaxLength(40)
        self.address, self.footer = QPlainTextEdit(), QPlainTextEdit()
        for w in (self.address, self.footer):
            w.setFixedHeight(70)
            w.setTabChangesFocus(True)
        self.lang = self.combo([("Bahasa Indonesia", "id"), ("English", "en")])
        self.cur = self.combo([(f"{c} ({v[0].strip()})", c) for c, v in CURRENCIES.items()])
        self.tax, self.service = QLineEdit(), QLineEdit()
        self.round = QComboBox()
        self.cur.currentIndexChanged.connect(lambda *_: self.fill_round(0))
        self.printer = QComboBox()
        self.paper = self.combo([(t("Thermal {n} mm", n=80), "80"), (t("Thermal {n} mm", n=58), "58"), (t("Normal paper (A4)"), "A4")])
        self.auto = QCheckBox(t("Print the receipt automatically after payment"))
        self.error = label("", "error", wrap=True)
        self.pin_state = label("", "muted", wrap=True)
        self.pin_set = button(t("Set PIN"), "", "lock", self.set_pin)
        self.pin_off = button(t("Remove PIN"), "danger", "", self.drop_pin)

        def pair(a, b):
            r = hbox(gap=12)
            r.addLayout(a, 1)
            r.addLayout(b, 1)
            return r
        shop = card(label(t("Shop"), "h2"), field(t("Shop name"), self.shop), field(t("Address"), self.address),
                    field(t("Phone or social media"), self.phone), field(t("Message under the receipt"), self.footer), None)
        money = card(label(t("Price and tax"), "h2"), pair(field(t("Currency"), self.cur), field(t("Round total to"), self.round)),
                     pair(field(t("Service charge %"), self.service), field(t("Tax %"), self.tax)),
                     label(t("Service is added first, then tax. Use 0 if you do not charge it."), "muted", wrap=True))
        prn = card(label(t("Receipt printer"), "h2"), field(t("Printer"), self.printer), field(t("Paper"), self.paper), self.auto,
                   hbox(button(t("Print a test"), "", "print", self.test_print), None))
        lang = card(label(t("Language"), "h2"), self.lang)
        pin = card(label(t("Owner PIN"), "h2"), self.pin_state, hbox(self.pin_set, self.pin_off, None))
        data = card(label(t("Backup"), "h2"),
                    label(t("The app keeps a daily copy on this PC for 14 days. Also save a copy to a USB drive every week."), "muted", wrap=True),
                    hbox(button(t("Save backup"), "", "down", self.backup), button(t("Restore backup"), "", "up", self.restore), None))
        left, right = vbox(shop, lang, pin, None, gap=14), vbox(money, prn, data, None, gap=14)
        inner = QWidget()
        g = QGridLayout(inner)
        g.setContentsMargins(0, 0, 4, 0)
        g.setSpacing(14)
        g.addLayout(left, 0, 0)
        g.addLayout(right, 0, 1)
        g.setColumnStretch(0, 1)
        g.setColumnStretch(1, 1)
        g.addWidget(label(f"Nampan POS {VERSION}", "muted"), 1, 0)
        self.lay.addWidget(self.error)
        self.lay.addWidget(scroll(inner), 1)
        self.loading = True
        for w in (self.shop, self.phone, self.tax, self.service, self.address, self.footer):
            w.textChanged.connect(self.mark)
        for w in (self.lang, self.cur, self.round, self.printer, self.paper):
            w.currentIndexChanged.connect(self.mark)
        self.auto.toggled.connect(self.mark)
        self.dirty = False

    @staticmethod
    def combo(pairs):
        w = QComboBox()
        for a, b in pairs:
            w.addItem(a, b)
        return w

    def mark(self, *_):
        if not self.loading:
            self.dirty = True
            self.save_btn.setEnabled(True)

    def fill_round(self, want):
        code = self.cur.currentData()
        steps = (5, 10, 100) if CURRENCIES[code][1] else (10000, 50000, 100000)
        self.round.clear()
        self.round.addItem(t("No rounding"), 0)
        for v in steps:
            self.round.addItem(fmt(v, code), v)
        self.round.setCurrentIndex(max(0, self.round.findData(want)))

    def refresh(self):
        s = self.store
        self.loading = True
        self.shop.setText(s.get("shop_name"))
        self.phone.setText(s.get("phone"))
        self.address.setPlainText(s.get("address"))
        self.footer.setPlainText(s.get("footer"))
        self.lang.setCurrentIndex(self.lang.findData(s.get("language")))
        self.cur.setCurrentIndex(self.cur.findData(s.get("currency")))
        self.fill_round(s.get_int("round_to"))
        self.tax.setText(fmt_rate(s.get_int("tax_bp")))
        self.service.setText(fmt_rate(s.get_int("service_bp")))
        self.printer.clear()
        self.printer.addItem(t("Windows default printer"), "")
        names = receipt.printers()
        for n in names + ([s.get("printer")] if s.get("printer") and s.get("printer") not in names else []):
            self.printer.addItem(n, n)
        self.printer.setCurrentIndex(max(0, self.printer.findData(s.get("printer"))))
        self.paper.setCurrentIndex(self.paper.findData(s.get("paper")))
        self.auto.setChecked(s.get("autoprint") == "1")
        has = s.has_pin()
        self.pin_state.setText(t("A PIN is set. Menu, Reports, Settings and voiding a sale ask for it.") if has else
                               t("No PIN. Anyone at this PC can change the menu and see reports."))
        self.pin_set.setText(t("Change PIN") if has else t("Set PIN"))
        self.pin_off.setVisible(has)
        self.error.hide()
        self.loading = self.dirty = False
        self.save_btn.setEnabled(False)

    def save(self):
        s = self.store
        tax, service = parse_rate(self.tax.text()), parse_rate(self.service.text())
        if tax is None or service is None:
            self.error.setText(t("Tax and service must be a number from 0 to 100."))
            self.error.show()
            return False
        cur = self.cur.currentData()
        if cur != s.get("currency") and not confirm(
                self.app, t("Change the currency?"),
                t("Only the symbol changes. Prices and past sales keep the same numbers, so check your menu prices afterwards."), t("Yes, change")):
            return False
        s.set(shop_name=self.shop.text().strip(), phone=self.phone.text().strip(), address=self.address.toPlainText().strip()[:200],
              footer=self.footer.toPlainText().strip()[:200], language=self.lang.currentData(), currency=cur, tax_bp=tax, service_bp=service,
              round_to=self.round.currentData(), printer=self.printer.currentData(), paper=self.paper.currentData(),
              autoprint=int(self.auto.isChecked()))
        if not CURRENCIES[cur][1]:
            s.drop_cents()
        self.dirty = False
        self.app.window.rebuild_later("settings", t("Saved."))
        return True

    def leave(self):
        """Called before another screen opens. False keeps this one open."""
        if not self.dirty:
            return True
        if confirm(self.app, t("Save your changes?"), t("You changed some settings."), t("Save"), no=t("Do not save")):
            return self.save()
        self.refresh()
        return True

    def test_print(self):
        now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        sale = dict(number="TEST-001", status="paid", type="dine", ref="1", created_at=now, paid_at=now, service_bp=0, tax_bp=0,
                    method="cash", tendered=5000000, change=500000, subtotal=4500000, discount=0, service=0, tax=0, rounding=0, total=4500000,
                    lines=[dict(name="Cappuccino", qty=1, price=2500000, note=""), dict(name="Croissant", qty=1, price=2000000, note="")])
        keep = {k: self.store._settings[k] for k in ("printer", "paper")}
        self.store._settings.update(printer=self.printer.currentData(), paper=self.paper.currentData())
        try:
            do_print(self.app, sale)
        finally:
            self.store._settings.update(keep)

    def set_pin(self):
        d = SetPinDialog(self.app)
        if d.run():
            CodeDialog(self.app, d.code).run()
            self.pin_changed()

    def drop_pin(self):
        if confirm(self.app, t("Remove the PIN?"), t("Anyone at this PC will be able to open every screen."), t("Remove PIN"), True):
            self.store.clear_pin()
            self.pin_changed()

    def pin_changed(self):
        has = self.store.has_pin()
        self.pin_state.setText(t("A PIN is set. Menu, Reports, Settings and voiding a sale ask for it.") if has else
                               t("No PIN. Anyone at this PC can change the menu and see reports."))
        self.pin_set.setText(t("Change PIN") if has else t("Set PIN"))
        self.pin_off.setVisible(has)

    def backup(self):
        path, _ = QFileDialog.getSaveFileName(self.app.window, t("Save backup"), documents(f"Nampan backup {date.today()}.nampan"),
                                              "Nampan POS (*.nampan)")
        if path:
            self.write_backup(path)

    def write_backup(self, path):
        import sqlite3
        try:
            self.store.backup(path)
            self.app.toast(t("Backup saved: {n}", n=os.path.basename(path)))
        except StoreError as e:
            self.app.toast(t(str(e)))
        except (OSError, sqlite3.Error):
            self.app.toast(t("The file could not be saved."))

    def restore(self):
        path, _ = QFileDialog.getOpenFileName(self.app.window, t("Restore backup"), documents(""), "Nampan POS (*.nampan)")
        if path and confirm(self.app, t("Restore this backup?"),
                            t("Everything in the app now is replaced by the backup: menu, sales and settings. A copy of the current data is kept first."),
                            t("Restore"), True):
            self.read_backup(path)

    def read_backup(self, path):
        try:
            self.store.restore(path)
        except (StoreError, OSError) as e:
            self.app.toast(t(str(e)) if isinstance(e, StoreError) else t("This file is not a valid Nampan POS backup."))
            return
        self.dirty = False
        self.app.window.rebuild_later("sell", t("Backup restored."))
