"""The selling screen: menu tiles on the left, the order slip on the right."""
from PySide6.QtCore import QPoint, QPointF, Qt, QTimer
from PySide6.QtGui import QColor, QPainter, QPolygonF
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLineEdit, QMenu, QScrollArea, QWidget

from . import receipt, theme
from .dialogs import DiscountDialog, DoneDialog, LineDialog, PayDialog, PreviewDialog
from .i18n import t
from .icons import icon
from .money import fmt_rate
from .store import Line, Order, StoreError
from .widgets import (ElideLabel, HLine, ItemTile, Segmented, TileGrid, button, clear_layout, confirm, hbox, label, scroll, vbox)


class Paper(QWidget):
    """White slip with a torn lower edge."""
    TOOTH = 9

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        w, h, z = self.width(), self.height(), self.TOOTH
        n = max(1, round(w / (z * 1.6)))
        step = w / n
        pts = [QPointF(0, 0), QPointF(w, 0), QPointF(w, h - z)]
        for k in range(n):
            x = w - k * step
            pts += [QPointF(x - step / 2, h), QPointF(x - step, h - z)]
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(theme.PAPER))
        p.drawPolygon(QPolygonF(pts))


class LineRow(QFrame):
    def __init__(self, page, line):
        super().__init__()
        money = page.app.money
        self.main = button("", "line", slot=lambda: page.edit_line(line), tip=f"{t('Edit')} {line.name}")
        name = ElideLabel(line.name)
        name.setStyleSheet("font-weight:600")
        sub = ElideLabel(line.note or money(line.price), "muted")
        self.main.setLayout(vbox(name, sub, gap=0, margins=(6, 3, 4, 3)))
        self.main.setMinimumHeight(48)
        for w in (name, sub):
            w.setAttribute(Qt.WA_TransparentForMouseEvents)
        self.less = button("", "step", "minus", lambda: page.step(line, -1), f"{t('Less')} {line.name}")
        self.more = button("", "step", "plus", lambda: page.step(line, 1), f"{t('More')} {line.name}")
        qty = label(str(line.qty), align=Qt.AlignCenter)
        qty.setFixedWidth(28)
        qty.setStyleSheet("font-weight:700")
        amount = label(page.app.money(line.price * line.qty, False), align=Qt.AlignRight | Qt.AlignVCenter)
        amount.setMinimumWidth(68)
        amount.setStyleSheet("font-weight:600")
        row = hbox(gap=2)
        row.addWidget(self.main, 1)
        for w in (self.less, qty, self.more, amount):
            row.addWidget(w)
        self.setLayout(vbox(row, HLine("#E7EEE9"), gap=2, margins=(0, 2, 0, 0)))


class SellPage(QWidget):
    def __init__(self, app):
        super().__init__()
        self.setObjectName("page")
        self.app, self.store = app, app.store
        self.order = self.store.load_draft()
        self.cat = None
        self.saver = QTimer(self, singleShot=True, interval=250)
        self.saver.timeout.connect(self.save_draft)

        # menu side
        self.search = QLineEdit()
        self.search.setPlaceholderText(t("Search menu (F2)"))
        self.search.setClearButtonEnabled(True)
        self.search.addAction(icon("search", theme.MUTED), QLineEdit.LeadingPosition)
        self.search.textChanged.connect(lambda *_: self.load_tiles())
        self.search.returnPressed.connect(self.add_first)
        self.chips = QHBoxLayout()
        self.chips.setSpacing(8)
        chip_box = QWidget()
        chip_box.setLayout(self.chips)
        self.chips.setContentsMargins(0, 0, 0, 0)
        self.chip_scroll = QScrollArea()
        self.chip_scroll.setWidget(chip_box)
        self.chip_scroll.setWidgetResizable(True)
        self.chip_scroll.setFrameShape(QFrame.NoFrame)
        self.chip_scroll.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.grid = TileGrid()
        self.empty = label("", "muted", wrap=True, align=Qt.AlignCenter)
        self.empty_btn = button(t("Add item"), "primary", "plus", lambda: app.window.go("menu"))
        inner = QWidget()
        inner.setLayout(vbox(self.grid, self.empty, hbox(None, self.empty_btn, None), None, gap=12, margins=(0, 0, 4, 0)))
        left = QWidget()
        left.setLayout(vbox(self.search, self.chip_scroll, gap=10, margins=(18, 16, 14, 12)))
        left.layout().addWidget(scroll(inner), 1)

        # order side
        side = QFrame()
        side.setStyleSheet(f"#slip{{background:{theme.PINE}}}")
        side.setObjectName("slip")
        self.side = side
        self.type = Segmented([("dine", t("Dine in")), ("take", t("Takeaway"))], self.order.type)
        self.type.changed.connect(self.set_type)
        self.ref = QLineEdit(self.order.ref)
        self.ref.setMaxLength(24)
        self.ref.textEdited.connect(self.set_ref)
        self.held_note = label(t("Held order – press Hold to save your changes"), "muted", wrap=True)
        self.lines = vbox(gap=0)
        holder = QWidget()
        holder.setLayout(vbox(self.lines, None, gap=0, margins=(0, 0, 4, 0)))
        self.lines_scroll = scroll(holder)
        self.hint = label(t("Tap an item to start an order."), "muted", wrap=True, align=Qt.AlignCenter)
        paper = Paper()
        self.ref_label = label("", "label")
        self.ref_label.setBuddy(self.ref)
        who = hbox(self.ref_label, gap=10)
        who.addWidget(self.ref, 1)
        paper.setLayout(vbox(self.type, who, self.held_note, gap=8, margins=(14, 14, 10, 14)))
        paper.layout().addWidget(self.hint, 1)
        paper.layout().addWidget(self.lines_scroll, 1)
        self.sums = vbox(gap=2)
        self.b_disc = button(t("Discount"), "onpine", "percent", self.discount)
        self.b_hold = button(t("Hold"), "onpine", "held", self.hold, t("Keep this order for later (F4)"))
        self.b_more = button("", "onpine", "dots", self.more, t("More options"))
        self.b_more.setFixedWidth(48)
        row = hbox(gap=6)
        row.addWidget(self.b_disc, 1)
        row.addWidget(self.b_hold, 1)
        row.addWidget(self.b_more)
        self.b_pay = button("", "pay", slot=self.pay, tip=t("Take payment (F8)"))
        low = QWidget()
        low.setLayout(vbox(self.sums, row, self.b_pay, gap=9, margins=(14, 8, 14, 14)))
        side.setLayout(vbox(gap=0))
        side.layout().addWidget(paper, 1)
        side.layout().addWidget(low)
        lay = hbox(gap=0)
        lay.addWidget(left, 1)
        lay.addWidget(side)
        self.setLayout(lay)
        self.load_order()

    def resizeEvent(self, _):
        self.side.setFixedWidth(min(400, max(340, int(self.width() * 0.32))))

    # ---- menu
    def refresh(self):
        cats = self.store.categories()
        items = self.store.items()
        if self.cat not in [c["id"] for c in cats]:
            self.cat = None
        clear_layout(self.chips)
        used = [c for c in cats if c["n"]]
        self.chip = {}
        for cid, name in [(None, t("All"))] + [(c["id"], c["name"]) for c in used]:
            b = button(name, "chip", slot=lambda cid=cid: self.pick(cid))
            b.setCheckable(True)
            b.setChecked(cid == self.cat)
            self.chip[cid] = b
            self.chips.addWidget(b)
        self.chips.addStretch(1)
        self.chip_scroll.setFixedHeight(58 if len(used) > 4 else 46)
        self.chip_scroll.setVisible(bool(items))
        self.load_tiles()

    def pick(self, cid):
        self.cat = cid
        for k, b in self.chip.items():
            b.setChecked(k == cid)
        self.load_tiles()

    def load_tiles(self):
        s = self.search.text()
        rows = self.store.items(None if s.strip() else self.cat, s)
        tiles = []
        for it in rows:
            x = ItemTile(it, self.app.money(it["price"]))
            x.clicked.connect(lambda _=0, it=it: self.add(it))
            tiles.append(x)
        self.grid.set_tiles(tiles)
        none = not self.store.items()
        self.empty.setText(t("Your menu is empty. Add your first item to start selling.") if none else t("Nothing matches your search."))
        self.empty.setVisible(not rows)
        self.empty_btn.setVisible(none)
        self.count_tiles()

    def count_tiles(self):
        n = {}
        for x in self.order.lines:
            n[x.item_id] = n.get(x.item_id, 0) + x.qty
        for x in self.grid.tiles:
            x.set_count(n.get(x.item["id"], 0))

    def add_first(self):
        x = next((x for x in self.grid.tiles if x.isEnabled()), None)
        if self.search.text().strip() and x:
            self.add(x.item)
            self.search.clear()

    # ---- order
    def add(self, it):
        line = self.order.add(Line(it["id"], it["name"], it["category"], it["price"]))
        self.changed(self.order.lines.index(line))

    def step(self, line, d):
        line.qty = min(999, line.qty + d)
        if line.qty < 1:
            self.order.lines.remove(line)
        self.changed()

    def edit_line(self, line):
        d = LineDialog(self.app, line)
        if d.run():
            if d.removed:
                self.order.lines.remove(line)
            self.changed()

    def set_type(self, k):
        self.order.type = k
        self.ref_label.setText(t("Table") if k == "dine" else t("Name"))
        self.ref.setPlaceholderText(t("Table number") if k == "dine" else t("Customer name (optional)"))
        self.ref.setAccessibleName(self.ref.placeholderText())
        self.saver.start()

    def set_ref(self, s):
        self.order.ref = s
        self.saver.start()

    def save_draft(self):
        self.saver.stop()
        self.store.save_draft(self.order)

    def load_order(self, order=None):
        if order is not None:
            self.order = order
        self.type.set(self.order.type)
        self.ref.setText(self.order.ref)
        self.set_type(self.order.type)
        self.changed()

    def changed(self, show=None):
        o = self.order
        bar = self.lines_scroll.verticalScrollBar()
        at = bar.value()
        clear_layout(self.lines)
        for x in o.lines:
            self.lines.addWidget(LineRow(self, x))
        self.hint.setVisible(not o.lines)
        self.lines_scroll.setVisible(bool(o.lines))
        self.held_note.setVisible(bool(o.id))
        tot = self.store.totals(o)
        clear_layout(self.sums)

        def add(name, v, big=False):
            a, b = label(name), label(self.app.money(v, big), align=Qt.AlignRight)
            css = f"color:white;font-family:{theme.DISPLAY};font-size:22px;font-weight:600" if big else "color:#CFE2DA;font-size:13px"
            a.setStyleSheet(css)
            b.setStyleSheet(css)
            self.sums.addLayout(hbox(a, None, b))
        if tot.total != tot.subtotal:
            add(t("Subtotal"), tot.subtotal)
        if tot.discount:
            pct = f" {fmt_rate(o.disc_val)}%" if o.disc_type == "percent" else ""
            add(t("Discount") + pct, -tot.discount)
        if tot.service:
            add(f"{t('Service')} {fmt_rate(self.store.get_int('service_bp'))}%", tot.service)
        if tot.tax:
            add(f"{t('Tax')} {fmt_rate(self.store.get_int('tax_bp'))}%", tot.tax)
        if tot.rounding:
            add(t("Rounding"), tot.rounding)
        self.sums.addSpacing(5)
        add(t("{n} items", n=o.count) if o.count != 1 else t("1 item"), tot.total, True)
        has = bool(o.lines)
        self.b_pay.setText(f"{t('Pay')}  {self.app.money(tot.total)}" if has else t("Pay"))
        for b in (self.b_pay, self.b_disc, self.b_hold):
            b.setEnabled(has)
        self.b_more.setEnabled(has or bool(o.id))
        self.count_tiles()
        self.saver.start()
        target = self.lines.itemAt(show).widget() if show is not None and show < self.lines.count() else None
        QTimer.singleShot(0, self, lambda: self._scroll(at, target))

    def _scroll(self, at, target):
        self.lines_scroll.verticalScrollBar().setValue(at)
        try:
            if target:
                self.lines_scroll.ensureWidgetVisible(target, 0, 4)
        except RuntimeError:
            pass  # the row was replaced by a newer change

    def discount(self):
        if self.order.lines and DiscountDialog(self.app, self.order).run():
            self.changed()

    def reset(self):
        self.load_order(Order())
        self.save_draft()
        self.app.window.update_held()

    def hold(self, quiet=False):
        """Parks the order. Returns False when nothing was saved."""
        if not self.order.lines:
            return False
        try:
            self.store.hold(self.order)
        except StoreError as e:
            self.app.toast(t(str(e)))
            return False
        self.reset()
        if not quiet:
            self.app.toast(t("Order held. Find it under Held."))
        return True

    def open_held(self, oid):
        if self.order.id == oid:
            return
        if self.order.lines and not self.hold(quiet=True):
            return
        try:
            self.load_order(self.store.resume(oid))
        except StoreError as e:
            self.app.toast(t(str(e)))

    def pay(self):
        if not self.order.lines:
            return
        d = PayDialog(self.app, self.order)
        if d.run():
            self.reset()
            if self.store.get("autoprint") == "1":
                err = receipt.print_blocks(receipt.build(self.store, d.sale), self.store)
                if err:
                    self.app.toast(t(err))
            DoneDialog(self.app, d.sale).run()

    def more(self):
        m = QMenu(self)
        has = bool(self.order.lines)
        for text, ic, fn, on in ((t("Print bill"), "sales", lambda: self.preview("bill"), has),
                                 (t("Print kitchen ticket"), "kitchen", lambda: self.preview("kitchen"), has),
                                 (t("Cancel held order") if self.order.id else t("Clear order"), "trash", self.clear, True)):
            a = m.addAction(icon(ic, theme.INK), text)
            a.setEnabled(on)
            a.triggered.connect(lambda _=0, fn=fn: QTimer.singleShot(0, fn))
        m.adjustSize()
        m.popup(self.b_more.mapToGlobal(QPoint(self.b_more.width() - m.sizeHint().width(), -m.sizeHint().height() - 4)))
        self.menu = m

    def preview(self, kind):
        PreviewDialog(self.app, receipt.order_dict(self.store, self.order), kind).run()

    def clear(self):
        held = self.order.id
        if confirm(self.app, t("Cancel this held order?") if held else t("Clear this order?"),
                   t("All items in it will be removed."), t("Yes, remove"), True, t("Keep it")):
            if held:
                self.store.delete_open(held)
            self.reset()
