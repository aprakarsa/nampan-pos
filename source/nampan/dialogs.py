"""All pop-up dialogs."""
import time

from PySide6.QtCore import Qt
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import QButtonGroup, QCheckBox, QComboBox, QFileDialog, QGridLayout, QLabel, QLineEdit, QWidget

from . import i18n, receipt, theme
from .i18n import t
from .money import CURRENCIES, fmt_rate, parse_rate, quick_cash
from .store import CATEGORY_COLORS, StoreError
from .widgets import HLine, Keypad, MoneyEdit, Segmented, Sheet, button, confirm, field, hbox, label, primary, scroll, vbox


def big_edit(w, align=Qt.AlignRight):
    w.setProperty("big", True)
    w.setAlignment(align)
    return w


class LineDialog(Sheet):
    def __init__(self, app, line):
        super().__init__(app, line.name, 400, app.money(line.price))
        self.line, self.removed = line, False
        self.qty = big_edit(QLineEdit(str(line.qty)), Qt.AlignCenter)
        self.qty.setMaxLength(3)
        less = button("", "", "minus", lambda: self.step(-1), t("Less"))
        more = button("", "", "plus", lambda: self.step(1), t("More"))
        for b in (less, more):
            b.setFixedSize(64, 56)
        self.note = QLineEdit(line.note)
        self.note.setMaxLength(80)
        self.note.setPlaceholderText(t("e.g. less sugar, no chili"))
        row = hbox(less)
        row.addWidget(self.qty, 1)
        row.addWidget(more)
        self.body.addLayout(field(t("Quantity"), row))
        self.body.addLayout(field(t("Note"), self.note))
        self.buttons(button(t("Remove"), "danger", "trash", self.remove), None, primary(t("Save"), self.save))
        self.note.setFocus()

    def step(self, d):
        n = int(self.qty.text()) if self.qty.text().isdecimal() else 1
        self.qty.setText(str(min(999, max(1, n + d))))

    def remove(self):
        self.removed = True
        self.accept()

    def save(self):
        s = self.qty.text().strip()
        if not (s.isascii() and s.isdigit() and int(s) > 0):
            return self.fail(t("Quantity must be 1 to 999."))
        self.line.qty, self.line.note = int(s), " ".join(self.note.text().split())
        self.accept()


class DiscountDialog(Sheet):
    def __init__(self, app, order):
        super().__init__(app, t("Discount"), 380)
        self.order, code = order, app.store.get("currency")
        dp = CURRENCIES[code][3]
        self.kind = Segmented([("percent", t("Percent")), ("amount", t("Amount"))], order.disc_type or "percent")
        self.pct = big_edit(QLineEdit(fmt_rate(order.disc_val, dp) if order.disc_type == "percent" else ""))
        self.pct.setPlaceholderText("0 %")
        self.pct.setMaxLength(6)
        self.amt = big_edit(MoneyEdit(code, order.disc_val if order.disc_type == "amount" else None))
        pad = Keypad(dp)
        pad.pressed.connect(self.key)
        self.kind.changed.connect(self.switch)
        for w in (self.kind, self.pct, self.amt, pad):
            self.body.addWidget(w)
        self.buttons(button(t("No discount"), slot=self.none), None, primary(t("Apply"), self.save))
        self.switch(self.kind.value())

    def switch(self, k):
        self.pct.setVisible(k == "percent")
        self.amt.setVisible(k == "amount")
        (self.pct if k == "percent" else self.amt).setFocus()

    def key(self, k):
        if self.kind.value() == "amount":
            if k.isdigit() or k == "back" or self.amt.dec:
                self.amt.press(k)
        else:
            s = "" if self.pct.hasSelectedText() else self.pct.text()
            self.pct.setText(s[:-1] if k == "back" else (s + k)[:6])

    def none(self):
        self.order.disc_type, self.order.disc_val = "", 0
        self.accept()

    def save(self):
        k = self.kind.value()
        v = parse_rate(self.pct.text()) if k == "percent" else (self.amt.amount() if self.amt.text() else 0)
        if v is None:
            return self.fail(t("Enter a percentage from 0 to 100.") if k == "percent" else t("Please enter a valid amount."))
        self.order.disc_type, self.order.disc_val = (k, v) if v else ("", 0)
        self.accept()


class PayDialog(Sheet):
    """After it is accepted, .sale holds the stored sale."""

    def __init__(self, app, order):
        super().__init__(app, t("Payment"), 700)
        self.order, self.sale = order, None
        self.total = app.store.totals(order).total
        code = app.store.get("currency")
        self.method = Segmented([("cash", t("Cash")), ("card", t("Card")), ("qr", t("QR / e-wallet"))], "cash",
                                icons={"cash": "cash", "card": "card", "qr": "qr"})
        self.got = big_edit(MoneyEdit(code))
        self.got.textEdited.connect(lambda *_: self.refresh())
        quick = QGridLayout()
        quick.setSpacing(6)
        self.quick = {}
        for n, v in enumerate(quick_cash(self.total, code)):
            b = button(t("Exact") if v == self.total else app.money(v), slot=lambda v=v: self.put(v))
            b.setFocusPolicy(Qt.NoFocus)
            quick.addWidget(b, n // 2, n % 2)
            self.quick[v] = b
        self.change_label = label(t("Change"), "label")
        self.change = label("", "big")
        self.hint = label(t("Finish the payment on your card machine or QR app first, then press Confirm."), "muted", wrap=True)
        self.cash_box = QWidget()
        self.cash_box.setLayout(vbox(field(t("Cash received"), self.got), quick, 4, self.change_label, self.change, gap=8))
        left = vbox(label(t("Total to pay"), "label"), label(app.money(self.total), "big"), self.cash_box, self.hint, None, gap=6)
        self.pad = Keypad(CURRENCIES[code][3] if CURRENCIES[code][1] else "000")
        self.pad.pressed.connect(self.got.press)
        sp = self.pad.sizePolicy()
        sp.setRetainSizeWhenHidden(True)
        self.pad.setSizePolicy(sp)
        cols = hbox(gap=24)
        cols.addLayout(left, 1)
        cols.addWidget(self.pad, 1)
        self.body.addWidget(self.method)
        self.body.addLayout(cols)
        self.ok = primary(t("Confirm payment"), self.save, "pay")
        self.ok.setStyleSheet(f"QPushButton:disabled{{background:#E3E8E4;color:#6C7B72}}"
                              f"QPushButton:focus{{border:2px solid {theme.INK}}}")
        self.body.addWidget(self.error)
        self.body.addWidget(self.ok)
        self.method.changed.connect(lambda *_: self.refresh())
        self.refresh()
        self.got.setFocus()

    def put(self, v):
        self.got.set(v)
        self.refresh()

    def refresh(self):
        cash = self.method.value() == "cash"
        self.cash_box.setVisible(cash)
        self.pad.setVisible(cash)
        self.hint.setVisible(not cash)
        v = self.got.amount()
        short = v is None or v < self.total
        self.ok.setEnabled(not (cash and short))
        if not self.got.text():
            self.change_label.setText(t("Change"))
            self.change.setText("–")
        else:
            self.change_label.setText(t("Still short") if short else t("Change"))
            self.change.setText(self.app.money(abs((v or 0) - self.total)))

    def save(self):
        if not self.ok.isEnabled():
            return
        self.ok.setEnabled(False)  # a double tap must not pay twice
        try:
            self.sale = self.app.store.pay(self.order, self.method.value(), self.got.amount())
        except StoreError as e:
            self.ok.setEnabled(True)
            return self.fail(t(str(e)))
        self.accept()


def preview(store, sale, kind="receipt"):
    w = QLabel()
    w.setPixmap(QPixmap.fromImage(receipt.render_image(receipt.build(store, sale, kind), store.get("paper"),
                                                         4.6 if store.get("paper") == "58" else 3.6)))
    w.setAlignment(Qt.AlignHCenter | Qt.AlignTop)
    return w


def do_print(app, sale, kind="receipt"):
    err = receipt.print_blocks(receipt.build(app.store, sale, kind), app.store)
    app.toast(t(err) if err else t("Sent to the printer."))
    return not err


def save_receipt_pdf(app, sale):
    path, _ = QFileDialog.getSaveFileName(app.window, t("Save as PDF"), f"{sale['number']}.pdf", "PDF (*.pdf)")
    if path:
        ok = receipt.save_pdf(receipt.build(app.store, sale), path, app.store.get("paper"))
        app.toast(t("Saved.") if ok else t("The file could not be saved."))


class DoneDialog(Sheet):
    """Shown right after a payment."""

    def __init__(self, app, sale):
        super().__init__(app, t("Payment complete"), 430, f"{t('Receipt')} {sale['number']}")
        cash = sale["method"] == "cash"
        self.body.addWidget(label(t("Change") if cash else t(receipt.METHOD[sale["method"]]), "label"))
        amount = label(app.money(sale["change"] if cash else sale["total"]), "big")
        amount.setStyleSheet("font-size:44px")
        self.body.addWidget(amount)
        if cash:
            self.body.addWidget(label(t("Total {a} · Received {b}", a=app.money(sale["total"]), b=app.money(sale["tendered"])), "muted"))
        self.body.addWidget(HLine())
        self.body.addLayout(hbox(button(t("Print receipt"), "", "print", lambda: do_print(app, sale)),
                                 button(t("Save as PDF"), "", "down", lambda: save_receipt_pdf(app, sale))))
        self.buttons(button(t("Kitchen ticket"), "", "kitchen", lambda: do_print(app, sale, "kitchen")), None,
                     primary(t("New order"), self.accept))


class VoidDialog(Sheet):
    def __init__(self, app, sale):
        super().__init__(app, t("Void this sale?"), 430,
                         t("{n} for {a} will no longer count in your reports. It stays in the list, marked as void.",
                           n=sale["number"], a=app.money(sale["total"])))
        self.reason = QLineEdit()
        self.reason.setMaxLength(100)
        self.reason.setPlaceholderText(t("e.g. wrong item, customer cancelled"))
        self.body.addLayout(field(t("Reason"), self.reason))
        self.buttons(None, button(t("Keep it"), slot=self.reject), primary(t("Void sale"), self.save, "dangerfill"))
        self.reason.setFocus()

    def save(self):
        if not self.reason.text().strip():
            return self.fail(t("Please write a short reason."))
        self.accept()


class ItemDialog(Sheet):
    def __init__(self, app, item=None, category=None):
        super().__init__(app, t("Edit item") if item else t("Add item"), 440)
        self.item, self.again = item, False
        self.name = QLineEdit(item["name"] if item else "")
        self.name.setMaxLength(60)
        self.price = MoneyEdit(app.store.get("currency"), item["price"] if item else None)
        self.cat = QComboBox()
        for c in app.store.categories():
            self.cat.addItem(c["name"], c["id"])
        self.cat.addItem(t("No category"), None)
        want = item["category_id"] if item else category
        if want:
            self.cat.setCurrentIndex(max(0, self.cat.findData(want)))
        elif item:
            self.cat.setCurrentIndex(self.cat.count() - 1)
        self.avail = QCheckBox(t("Available to sell"))
        self.avail.setChecked(bool(item["available"]) if item else True)
        for lb, w in ((t("Name"), self.name), (t("Price"), self.price), (t("Category"), self.cat)):
            self.body.addLayout(field(lb, w))
        self.body.addWidget(self.avail)
        first = (button(t("Delete"), "danger", "trash", self.delete) if item
                 else button(t("Save and add another"), slot=lambda: self.save(True)))
        self.buttons(first, None, primary(t("Save"), self.save))
        self.name.setFocus()

    def delete(self):
        if confirm_delete_item(self.app, self.item):
            self.accept()

    def save(self, again=False):
        try:
            self.app.store.save_item(self.name.text(), self.price.amount(), self.cat.currentData(), self.avail.isChecked(),
                                     self.item["id"] if self.item else None)
        except StoreError as e:
            return self.fail(t(str(e)))
        self.again = again
        self.accept()


def confirm_delete_item(app, item):
    if confirm(app, t("Delete “{n}”?", n=item["name"]), t("It disappears from the menu. Past sales and reports keep it."),
               t("Delete"), True):
        app.store.delete_item(item["id"])
        app.toast(t("Item deleted."))
        return True
    return False


class CategoryDialog(Sheet):
    def __init__(self, app, cat=None):
        super().__init__(app, t("Edit category") if cat else t("Add category"), 440)
        self.cat = cat
        self.name = QLineEdit(cat["name"] if cat else "")
        self.name.setMaxLength(30)
        self.body.addLayout(field(t("Name"), self.name))
        used = [c["color"] for c in app.store.categories()]
        now = cat["color"] if cat else next((c for c in CATEGORY_COLORS if c not in used), CATEGORY_COLORS[0])
        self.colors = QButtonGroup(self)
        row = hbox(gap=8)
        for n, c in enumerate(CATEGORY_COLORS):
            b = button("", tip=f"{t('Color')} {n + 1}")
            b.setCheckable(True)
            b.setFixedSize(40, 40)
            b.setStyleSheet(f"QPushButton{{background:{c};border:3px solid white;border-radius:20px;padding:0;"
                            f"min-height:34px;max-height:34px;min-width:34px;max-width:34px}}"
                            f"QPushButton:checked{{border:3px solid {theme.INK}}}QPushButton:focus{{border:3px solid {theme.GOLD}}}")
            b.setChecked(c == now)
            b.setProperty("c", c)
            self.colors.addButton(b)
            row.addWidget(b)
        row.addStretch(1)
        self.body.addLayout(field(t("Color"), row))
        self.buttons(None, button(t("Cancel"), slot=self.reject), primary(t("Save"), self.save))
        self.name.setFocus()

    def save(self):
        b = self.colors.checkedButton()
        try:
            self.app.store.save_category(self.name.text(), b.property("c") if b else CATEGORY_COLORS[0],
                                         self.cat["id"] if self.cat else None)
        except StoreError as e:
            return self.fail(t(str(e)))
        self.accept()


class PinDialog(Sheet):
    """Asks for the PIN. Five wrong tries lock it for 30 seconds."""
    tries, locked_until = 0, 0.0

    def __init__(self, app):
        super().__init__(app, t("Enter PIN"), 340, t("This area is for the owner or manager."))
        self.pin = big_edit(QLineEdit(), Qt.AlignCenter)
        self.pin.setEchoMode(QLineEdit.Password)
        self.pin.setMaxLength(6)
        pad = Keypad("")
        pad.pressed.connect(lambda k: self.pin.setText(self.pin.text()[:-1] if k == "back" else (self.pin.text() + k)[:6]))
        self.body.addWidget(self.pin)
        self.body.addWidget(pad)
        self.buttons(button(t("Forgot PIN"), slot=self.forgot), None, primary(t("Open"), self.save))
        self.pin.setFocus()

    @staticmethod
    def guard(ok):
        """Counts failures for both the PIN and the recovery code."""
        if ok:
            PinDialog.tries = 0
            return True
        PinDialog.tries += 1
        if PinDialog.tries >= 5:
            PinDialog.tries, PinDialog.locked_until = 0, time.monotonic() + 30
        return False

    @staticmethod
    def locked(sheet):
        left = PinDialog.locked_until - time.monotonic()
        if left > 0:
            sheet.fail(t("Too many wrong tries. Wait {n} seconds.", n=int(left) + 1))
        return left > 0

    def save(self):
        if self.locked(self):
            return
        if self.guard(self.app.store.check_pin(self.pin.text())):
            return self.accept()
        self.pin.clear()
        if not self.locked(self):
            self.fail(t("Wrong PIN. Try again."))

    def forgot(self):
        d = RecoverDialog(self.app)
        if d.run():
            self.app.toast(t("PIN removed. You can set a new one in Settings."))
            self.accept()


class RecoverDialog(Sheet):
    def __init__(self, app):
        super().__init__(app, t("Forgot PIN"), 380, t("Enter the 8-digit recovery code you wrote down when the PIN was made."))
        self.code = big_edit(QLineEdit(), Qt.AlignCenter)
        self.code.setMaxLength(9)
        self.body.addLayout(field(t("Recovery code"), self.code))
        self.buttons(None, button(t("Cancel"), slot=self.reject), primary(t("Remove PIN"), self.save))
        self.code.setFocus()

    def save(self):
        if PinDialog.locked(self):
            return
        if PinDialog.guard(self.app.store.check_recovery(self.code.text())):
            self.app.store.clear_pin()
            return self.accept()
        if not PinDialog.locked(self):
            self.fail(t("Wrong recovery code."))


class SetPinDialog(Sheet):
    def __init__(self, app):
        super().__init__(app, t("Set PIN"), 400, t("4 to 6 digits. It protects Menu, Reports, Settings and voiding a sale."))
        self.a, self.b, self.code = QLineEdit(), QLineEdit(), None
        for w in (self.a, self.b):
            w.setEchoMode(QLineEdit.Password)
            w.setMaxLength(6)
        self.body.addLayout(field(t("New PIN"), self.a))
        self.body.addLayout(field(t("Repeat PIN"), self.b))
        self.buttons(None, button(t("Cancel"), slot=self.reject), primary(t("Save PIN"), self.save))
        self.a.setFocus()

    def save(self):
        if self.a.text() != self.b.text():
            return self.fail(t("The two PINs are not the same."))
        try:
            self.code = self.app.store.set_pin(self.a.text())
        except StoreError as e:
            return self.fail(t(str(e)))
        self.accept()


class CodeDialog(Sheet):
    def __init__(self, app, code):
        super().__init__(app, t("Write down your recovery code"), 420,
                         t("If you forget the PIN, this code is the only way to remove it. It is not shown again."))
        c = label(f"{code[:4]} {code[4:]}", "big", align=Qt.AlignCenter)
        c.setTextInteractionFlags(Qt.TextSelectableByMouse)
        self.body.addWidget(c)
        self.buttons(None, primary(t("I wrote it down"), self.accept))


class PreviewDialog(Sheet):
    def __init__(self, app, sale, kind):
        super().__init__(app, {"bill": t("Bill"), "kitchen": t("Kitchen ticket")}[kind], 420)
        s = scroll(preview(app.store, sale, kind))
        s.setFixedHeight(min(400, app.window.height() - 190))
        self.body.addWidget(s)
        self.buttons(None, button(t("Close"), slot=self.reject), primary(t("Print"), self.go, ico="print"))
        self.sale, self.kind = sale, kind

    def go(self):
        if do_print(self.app, self.sale, self.kind):
            self.accept()


class WelcomeDialog(Sheet):
    """First start: language, shop name and whether to load the sample menu."""

    def __init__(self, app):
        super().__init__(app, "Nampan POS", 470)
        self.x.hide()
        self.lang = Segmented([("id", "Bahasa Indonesia"), ("en", "English")], app.store.get("language"))
        self.sub = label("", "muted", wrap=True)
        self.head.addWidget(self.sub)
        self.shop_label = label("", "label")
        self.shop = QLineEdit()
        self.shop.setMaxLength(40)
        self.sample = QCheckBox()
        self.sample.setChecked(True)
        self.go = primary("", self.save)
        self.body.addWidget(self.lang)
        self.body.addLayout(vbox(self.shop_label, self.shop, gap=5))
        self.body.addWidget(self.sample)
        self.buttons(None, self.go)
        self.lang.changed.connect(self.refresh)
        self.refresh(self.lang.value())
        self.shop.setFocus()

    def refresh(self, lang):
        i18n.set_language(lang)
        self.sub.setText(t("Welcome! You can change all of this later in Settings."))
        self.shop_label.setText(t("Shop name"))
        self.sample.setText(t("Start with a sample menu"))
        self.go.setText(t("Start"))

    def reject(self):
        """Esc or closing the dialog still finishes the setup with what is filled in."""
        self.save()

    def save(self):
        s = self.app.store
        if self.sample.isChecked() and not s.items() and not s.categories():
            s.load_sample(self.lang.value())
        s.set(language=self.lang.value(), shop_name=self.shop.text().strip(), setup_done=1,
              footer=s.get("footer") or t("Thank you, see you again!"))
        self.accept()
