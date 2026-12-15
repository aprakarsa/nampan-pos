"""Presses the real buttons, the way a cashier or owner would. Windows are never shown on screen."""
from datetime import date
from pathlib import Path

import openpyxl
import pytest
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QDialog, QPushButton

from nampan import app as A, dialogs as D, i18n, pages, receipt
from nampan.store import Order, Store

TODAY = date.today()


class Shop:
    """The running app plus a queue of what to do in each dialog that opens."""

    def __init__(self, path, monkeypatch):
        self.q = A.make_qt()
        self.store = Store(path)
        self.store.load_sample("en")
        self.store.set(setup_done=1)
        self.app = A.App(self.store)
        self.win = A.MainWindow(self.app)
        self.win.setAttribute(Qt.WA_DontShowOnScreen)
        self.win.resize(1280, 720)
        self.win.show()
        self.todo, self.seen = [], []

        def run(dialog):
            assert self.todo, f"unexpected dialog: {dialog.windowTitle()}"
            self.seen.append(type(dialog).__name__)
            dialog.setAttribute(Qt.WA_DontShowOnScreen)
            dialog.show()
            self.todo.pop(0)(dialog)
            done = dialog.result() == QDialog.Accepted
            dialog.hide()
            return done
        monkeypatch.setattr(D.Sheet, "run", run)
        self.printed = []
        monkeypatch.setattr(receipt, "print_blocks", lambda blocks, store, f=None: self.printed.append(blocks) or None)

    @property
    def sell(self):
        return self.win.sell

    def wait(self, ms=20):
        QTest.qWait(ms)

    def tap(self, name, times=1):
        for _ in range(times):
            next(x for x in self.sell.grid.tiles if x.item["name"] == name).click()

    def expect(self, *steps):
        self.todo += steps

    def toast(self):
        return self.win.toaster.text.text()


def press(text):
    def go(w):
        b = next((b for b in w.findChildren(QPushButton) if text in (b.text().strip(), b.toolTip()) and b.isVisibleTo(w)), None)
        assert b, f"no button {text!r}: {[b.text() for b in w.findChildren(QPushButton)]}"
        assert b.isEnabled(), f"{text} is disabled"
        b.click()
    return go


def both(*fs):
    return lambda d: [f(d) for f in fs]


@pytest.fixture
def shop(tmp_path, monkeypatch):
    i18n.set_language("en")
    D.PinDialog.tries, D.PinDialog.locked_until = 0, 0.0
    s = Shop(tmp_path / "t.db", monkeypatch)
    yield s
    assert not s.todo, "a dialog that should have opened did not"
    s.sell.saver.stop()
    s.win.hide()
    s.win.deleteLater()
    s.wait()
    s.store.close()


def test_cash_sale(shop):
    shop.tap("Espresso", 2)
    shop.tap("Fried Rice")
    shop.sell.ref.setText("5")
    shop.sell.set_ref("5")

    def pay(d):
        assert not d.ok.isEnabled()
        for k in "50":
            press(k)(d)
        assert not d.ok.isEnabled() and d.change_label.text() == "Still short"
        press("000")(d)
        assert d.got.text() == "50.000" and not d.ok.isEnabled()
        press("Delete last digit")(d)
        assert d.got.text() == "5.000"
        press("Rp 60.000")(d)
        assert d.change.text() == "Rp 2.000"
        press("Confirm payment")(d)
    shop.expect(pay, both(press("Print receipt"), press("Kitchen ticket"), press("New order")))
    shop.sell.b_pay.click()
    s = shop.store.sales(TODAY, TODAY)
    assert len(s) == 1 and s[0]["total"] == 5800000 and s[0]["ref"] == "5" and s[0]["change"] == 200000
    assert len(shop.printed) == 2
    assert shop.sell.order == Order() and not shop.sell.b_pay.isEnabled()


def test_card_and_qr(shop):
    for m in ("card", "qr"):
        shop.tap("Espresso")
        shop.expect(both(lambda d: d.method.by[m].click(), press("Confirm payment")), press("New order"))
        shop.sell.pay()
    assert {r["method"] for r in shop.store.sales(TODAY, TODAY)} == {"card", "qr"}


def test_typed_cash_counts_only_for_cash(shop):
    shop.tap("Espresso")
    shop.expect(both(lambda d: d.got.press("1"), lambda d: d.method.by["card"].click(), press("Confirm payment")), press("New order"))
    shop.sell.pay()
    s = shop.store.sales(TODAY, TODAY)[0]
    assert s["tendered"] == s["total"] and s["change"] == 0


def test_lines(shop):
    shop.tap("Espresso")
    row = shop.sell.lines.itemAt(0).widget()
    row.more.click()
    shop.wait()
    assert shop.sell.order.lines[0].qty == 2

    def edit(d):
        d.qty.setText("0")
        press("Save")(d)
        assert d.error.text() and d.result() == 0
        press("More")(d)
        d.note.setText(" less  ice ")
        press("Save")(d)
    shop.expect(edit)
    shop.sell.lines.itemAt(0).widget().main.click()
    shop.wait()
    x = shop.sell.order.lines[0]
    assert (x.qty, x.note) == (1, "less ice")
    shop.tap("Espresso")  # no note, so it is a separate line
    assert len(shop.sell.order.lines) == 2
    shop.expect(press("Remove"))
    shop.sell.edit_line(x)
    shop.sell.lines.itemAt(0).widget()
    shop.wait()
    shop.sell.lines.itemAt(0).widget().less.click()
    assert shop.sell.order.lines == [] and not shop.sell.b_pay.isEnabled()


def test_discount(shop):
    shop.tap("Cappuccino", 2)

    def percent(d):
        d.pct.setText("150")
        press("Apply")(d)
        assert d.error.text()
        d.pct.setText("")
        press("1")(d), press("0")(d), press("Apply")(d)
    shop.expect(percent)
    shop.sell.b_disc.click()
    assert shop.store.totals(shop.sell.order).total == 4500000
    shop.expect(both(press("Amount"), press("5"), lambda d: d.amt.press("000"), press("Apply")))
    shop.sell.b_disc.click()
    assert shop.store.totals(shop.sell.order).total == 4500000 and shop.sell.order.disc_type == "amount"
    shop.expect(press("No discount"))
    shop.sell.b_disc.click()
    assert shop.store.totals(shop.sell.order).total == 5000000


def test_hold_and_continue(shop):
    shop.tap("Espresso")
    shop.sell.ref.setText("4"); shop.sell.set_ref("4")
    shop.sell.b_hold.click()
    assert "(1)" in shop.win.tabs["held"].text() and shop.sell.order.lines == []
    shop.tap("Mocha")  # a second customer is being served
    shop.win.tabs["held"].click()
    cards = shop.win.pages["held"].grid.tiles
    assert len(cards) == 1
    cards[0].open.click()
    assert shop.win.page == "sell" and shop.sell.order.ref == "4"
    assert len(shop.store.open_orders()) == 2  # the Mocha order was parked, not lost
    shop.tap("Hot Tea")
    shop.sell.b_hold.click()
    assert sorted(o["total"] for o in shop.store.open_orders()) == [2300000, 2800000]
    oid = shop.store.open_orders()[0]["id"]
    shop.sell.open_held(oid)
    shop.expect(both(lambda d: d.quick[d.total].click(), press("Confirm payment")), press("New order"))
    shop.sell.pay()
    assert len(shop.store.open_orders()) == 1 and "(1)" in shop.win.tabs["held"].text()


def test_drop_held_order_that_is_open_on_screen(shop):
    shop.tap("Espresso")
    shop.sell.hold()
    oid = shop.store.open_orders()[0]["id"]
    shop.sell.open_held(oid)
    shop.win.go("held")
    shop.expect(press("Keep it"))
    shop.win.pages["held"].grid.tiles[0].drop.click()
    assert shop.store.open_orders()
    shop.expect(press("Yes, remove"))
    shop.win.pages["held"].grid.tiles[0].drop.click()
    assert not shop.store.open_orders() and shop.sell.order == Order()


def test_clear_and_previews(shop):
    shop.tap("Espresso")
    shop.expect(press("Print"), press("Close"))
    shop.sell.preview("bill"), shop.sell.preview("kitchen")
    assert len(shop.printed) == 1
    shop.expect(press("Yes, remove"))
    shop.sell.clear()
    assert shop.sell.order == Order()
    shop.tap("Espresso")
    shop.sell.more()
    assert [a.text() for a in shop.sell.menu.actions()] == ["Print bill", "Print kitchen ticket", "Clear order"]
    shop.sell.menu.close()


def test_search_and_categories(shop):
    shop.win.find()
    shop.sell.search.setText("tea")
    assert {x.item["name"] for x in shop.sell.grid.tiles} == {"Hot Tea", "Iced Tea", "Lemon Tea"}
    QTest.keyClick(shop.sell.search, Qt.Key_Return)
    assert shop.sell.order.count == 1 and shop.sell.search.text() == ""
    shop.sell.search.setText("zzz")
    assert shop.sell.grid.tiles == [] and shop.sell.empty.isVisibleTo(shop.sell)
    shop.sell.search.clear()
    list(shop.sell.chip.values())[1].click()
    assert {x.item["category"] for x in shop.sell.grid.tiles} == {"Coffee"}


def test_menu_screen(shop):
    shop.win.tabs["menu"].click()
    p = shop.win.pages["menu"]

    def add(d):
        press("Save")(d)
        assert d.error.text() == "Please enter a name."
        d.name.setText("Affogato")
        press("Save")(d)
        assert d.error.text() == "Please enter a valid price."
        QTest.keyClicks(d.price, "33000")
        assert d.price.text() == "33.000"
        press("Save and add another")(d)
    shop.expect(add, both(lambda d: d.name.setText("Cookie"), lambda d: d.price.set(900000), press("Save")))
    p.add_btn.click()
    assert {"Affogato", "Cookie"} <= {r["name"] for r in shop.store.items()}
    row = next(r for r in p.rows if r["name"] == "Affogato")
    shop.expect(both(lambda d: d.price.set(3500000), press("Save")))
    p.edit_item(row)
    shop.wait()
    assert next(r for r in shop.store.items() if r["name"] == "Affogato")["price"] == 3500000
    n = [r["name"] for r in p.rows].index("Espresso")
    p.items.cellWidget(n, 3).findChild(pages.Switch).click()
    shop.win.go("sell")
    tile = next(x for x in shop.sell.grid.tiles if x.item["name"] == "Espresso")
    assert not tile.isEnabled()
    shop.win.go("menu")
    shop.expect(press("Delete"))
    p.items.cellWidget([r["name"] for r in p.rows].index("Cookie"), 4).findChildren(QPushButton)[1].click()
    shop.wait()
    assert "Cookie" not in {r["name"] for r in shop.store.items()}


def test_categories_screen(shop):
    shop.win.go("menu")
    p = shop.win.pages["menu"]
    p.tab.by["cats"].click()
    shop.expect(both(lambda d: d.name.setText("coffee"), press("Save"), lambda d: d.name.setText("Dessert"), press("Save")))
    p.add_btn.click()
    shop.wait()
    assert p.crows[-1]["name"] == "Dessert"
    p.cats.cellWidget(4, 3).findChildren(QPushButton)[0].click()
    shop.wait()
    assert p.crows[3]["name"] == "Dessert"
    shop.expect(press("Delete"))
    p.drop_cat(p.crows[0])
    shop.wait()
    assert len(p.crows) == 4 and len(shop.store.items()) == 22


def test_sales_and_void(shop):
    for name in ("Espresso", "Mocha"):
        shop.tap(name)
        shop.expect(both(lambda d: d.method.by["qr"].click(), press("Confirm payment")), press("New order"))
        shop.sell.pay()
    shop.win.tabs["sales"].click()
    p = shop.win.pages["sales"]
    assert len(p.rows) == 2 and p.sum.text() == "2 sales · Rp 43.000"
    p.table.selectRow(1)
    assert p.sale["total"] == 1500000
    shop.expect(both(press("Void sale"), lambda d: d.reason.setText("wrong item"), press("Void sale")))
    p.b_void.click()
    shop.wait()
    assert p.sum.text() == "1 sales · Rp 28.000" and p.sale["status"] == "void" and not p.b_void.isEnabled()
    p.search.setText("-002")
    assert len(p.rows) == 1
    p.search.setText("nothing")
    assert p.rows == []


def test_reports_and_excel(shop, tmp_path):
    shop.win.tabs["reports"].click()
    p = shop.win.pages["reports"]
    assert p.stats["orders"].text() == "0"
    shop.win.go("sell")
    shop.tap("Espresso", 3)
    shop.expect(both(lambda d: d.method.by["card"].click(), press("Confirm payment")), press("New order"))
    shop.sell.pay()
    shop.win.go("reports")
    assert p.stats["total"].text() == "Rp 45.000" and p.stats["items"].text() == "3"
    for k in ("yesterday", "week", "month", "custom", "today"):
        p.range.seg.by[k].click()
        shop.win.grab()
    p.write(str(tmp_path / "r.xlsx"), TODAY, TODAY)
    assert shop.toast() == "Saved." and openpyxl.load_workbook(tmp_path / "r.xlsx")["Items"]["B2"].value == 3
    p.write(str(tmp_path / "no" / "r.xlsx"), TODAY, TODAY)
    assert "could not be saved" in shop.toast()


def test_settings_save_and_language(shop):
    shop.tap("Espresso")
    shop.win.tabs["settings"].click()
    p = shop.win.pages["settings"]
    assert not p.save_btn.isEnabled()
    p.tax.setText("abc")
    p.save_btn.click()
    assert p.error.isVisibleTo(p) and shop.store.get("tax_bp") == "0"
    p.tax.setText("10")
    p.service.setText("5")
    p.round.setCurrentIndex(1)
    p.shop.setText("Kopi Senja")
    p.lang.setCurrentIndex(0)
    p.save_btn.click()
    shop.wait()
    assert shop.store.get("language") == "id" and shop.win.tabs["sell"].text() == "Kasir"
    assert "Kopi Senja" in shop.win.windowTitle()
    shop.win.go("sell")
    assert shop.sell.order.count == 1  # the order being made is still there
    assert shop.store.totals(shop.sell.order).total == 1730000


def test_leaving_settings_asks(shop):
    shop.win.go("settings")
    p = shop.win.pages["settings"]
    p.shop.setText("A")
    shop.expect(press("Do not save"))
    shop.win.tabs["sell"].click()
    assert shop.win.page == "sell" and shop.store.get("shop_name") == ""
    shop.win.go("settings")
    p.shop.setText("B")
    shop.expect(press("Save"))
    shop.win.tabs["sell"].click()
    shop.wait()
    assert shop.store.get("shop_name") == "B"


def test_currency_change(shop):
    shop.store.save_item("Odd", 1050)
    shop.store.set(currency="USD")
    shop.win.build("settings")
    p = shop.win.pages["settings"]
    p.cur.setCurrentIndex(p.cur.findData("IDR"))
    shop.expect(press("Yes, change"))
    p.save_btn.click()
    shop.wait()
    assert next(i for i in shop.store.items() if i["name"] == "Odd")["price"] == 1100


def test_pin_gate(shop):
    shop.win.go("settings")
    codes = []

    def make(d):
        d.a.setText("1234"), d.b.setText("9999"), press("Save PIN")(d)
        assert d.error.text()
        d.b.setText("1234"), press("Save PIN")(d)
        codes.append(d.code)
    shop.expect(make, press("I wrote it down"))
    shop.win.pages["settings"].pin_set.click()
    shop.win.go("sell")
    shop.expect(lambda d: d.reject())
    shop.win.tabs["reports"].click()
    assert shop.win.page == "sell" and shop.win.tabs["sell"].isChecked()
    shop.expect(both(*[press(k) for k in "1234"], press("Open")))
    shop.win.tabs["reports"].click()
    assert shop.win.page == "reports"
    shop.win.tabs["menu"].click()  # still unlocked
    assert shop.win.page == "menu"
    shop.win.tabs["sales"].click()  # locks again

    def wrong(d):
        for _ in range(5):
            d.pin.setText("0000")
            press("Open")(d)
        assert "Too many" in d.error.text()
        d.pin.setText("1234")
        press("Open")(d)  # even the right PIN has to wait
        assert d.result() == 0
        D.PinDialog.locked_until = 0
        press("Forgot PIN")(d)
    shop.expect(wrong, both(lambda d: d.code.setText("00000000"), press("Remove PIN"), lambda d: d.code.setText(codes[0]), press("Remove PIN")))
    shop.win.tabs["menu"].click()
    assert shop.win.page == "menu" and not shop.store.has_pin()


def test_void_pin_does_not_open_other_screens(shop):
    shop.tap("Espresso")
    shop.expect(both(lambda d: d.method.by["qr"].click(), press("Confirm payment")), press("New order"))
    shop.sell.pay()
    shop.store.set_pin("1234")
    shop.win.go("sales")
    pin = both(lambda d: d.pin.setText("1234"), press("Open"))
    shop.expect(pin, both(lambda d: d.reason.setText("x"), press("Void sale")))
    shop.win.pages["sales"].b_void.click()
    shop.wait()
    assert shop.store.sales(TODAY, TODAY)[0]["status"] == "void"
    shop.expect(lambda d: d.reject())  # the menu still asks for the PIN
    shop.win.tabs["menu"].click()
    assert shop.win.page == "sales"


def test_damaged_data_uses_the_backup(tmp_path, monkeypatch):
    A.make_qt()
    monkeypatch.setenv("NAMPAN_DATA_DIR", str(tmp_path))
    s = A.open_store()
    s.save_item("Kept", 100)
    s.auto_backup()
    s.close()
    (tmp_path / "nampan.db").write_bytes(b"broken" * 2000)
    asked = []
    monkeypatch.setattr(A.QMessageBox, "question", lambda *a: asked.append(a[2]) or A.QMessageBox.Yes)
    s = A.open_store()
    assert asked and [r["name"] for r in s.items()] == ["Kept"]
    s.close()
    assert list(tmp_path.glob("nampan-damaged-*.db"))


def test_backup_from_settings(shop, tmp_path):
    shop.win.go("settings")
    f = tmp_path / "copy.nampan"
    shop.win.pages["settings"].write_backup(str(f))
    assert f.exists()
    shop.store.save_item("Later", 100)
    shop.win.pages["settings"].read_backup(str(f))
    shop.wait()
    assert shop.win.page == "sell" and "Later" not in {r["name"] for r in shop.store.items()}
    Path(tmp_path / "bad.nampan").write_text("x")
    shop.win.pages["settings"].read_backup(str(tmp_path / "bad.nampan"))
    assert "not a valid" in shop.toast()


def test_welcome(shop):
    shop.store.db.execute("DELETE FROM items")
    shop.store.db.execute("DELETE FROM categories")
    shop.expect(both(press("Bahasa Indonesia"), lambda d: d.shop.setText("Warung"), press("Mulai")))
    D.WelcomeDialog(shop.app).run()
    shop.win.build("sell")
    assert shop.store.get("language") == "id" and len(shop.sell.grid.tiles) == 22
    i18n.set_language("en")


def test_close_keeps_the_order(shop):
    shop.tap("Espresso", 2)
    shop.win.close()
    assert shop.store.load_draft().count == 2


def test_empty_shop(shop):
    shop.store.db.execute("DELETE FROM items")
    shop.store.db.execute("DELETE FROM categories")
    shop.win.build("sell")
    for k in ("held", "sales", "menu", "reports", "settings", "sell"):
        shop.win.go(k)
        shop.win.grab()
    assert shop.sell.empty_btn.isVisibleTo(shop.sell)


def test_long_names_and_big_orders(shop):
    c = shop.store.categories()[0]["id"]
    shop.store.save_item("W" * 60, 99999999900, c)
    for n in range(300):
        shop.store.save_item(f"Item number {n} with a fairly long name", 1000000 + n * 100, c)
    shop.win.build("sell")
    for x in shop.sell.grid.tiles[:40]:
        x.click()
    shop.win.grab()
    d = receipt.order_dict(shop.store, shop.sell.order)
    for paper in ("58", "80", "A4"):
        img = receipt.render_image(receipt.build(shop.store, d, "bill"), paper)
        assert img.height() > 1000
    assert receipt.save_pdf(receipt.build(shop.store, d, "bill"), shop.store.path.parent / "big.pdf", "58")
