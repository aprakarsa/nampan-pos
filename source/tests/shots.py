"""Fills a demo shop and saves a picture of every screen. Used for checking the look and for the guide."""
import os, random, sys
from datetime import datetime, timedelta
from pathlib import Path
from PySide6.QtCore import Qt, QTimer
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication
from nampan import app as A, dialogs as D, i18n
from nampan.store import Line, Order, Store

lang, W, H, out = sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), Path(sys.argv[4])
out.mkdir(parents=True, exist_ok=True)
db = out / "demo.db"; db.unlink(missing_ok=True)
q = A.make_qt(); s = Store(db)
i18n.set_language(lang)

def settle(n=2):
    for _ in range(n): QTest.qWait(30)

class Win(A.MainWindow):
    pass
app = A.App(s)
win = A.MainWindow(app); win.setAttribute(Qt.WA_DontShowOnScreen); win.resize(W, H); win.show()

def shot(name):
    settle(); d = QApplication.activeModalWidget() or next((w for w in q.topLevelWidgets() if isinstance(w, D.Sheet) and w.isVisible()), None)
    pm = win.grab()
    if d:
        from PySide6.QtGui import QPainter
        p = QPainter(pm); g = d.pos() - win.pos(); p.drawPixmap(g, d.grab()); p.end()
        if d.height() > win.height(): print("TOO TALL", name, d.height(), win.height())
    pm.save(str(out / f"{name}.png"))

def dialog(d, name, prep=None):
    d.setAttribute(Qt.WA_DontShowOnScreen)
    def go():
        if prep: prep(d); d.place()
        shot(name); D.Sheet.reject(d) if not isinstance(d, D.WelcomeDialog) else D.Sheet.accept(d)
    QTimer.singleShot(80, go); return d.run()

s.set(language=lang)
dialog(D.WelcomeDialog(app), "00_welcome", lambda d: (d.lang.by[lang].click(), d.shop.setText("Kopi Senja")))
s.load_sample(lang)
s.set(shop_name="Kopi Senja", address="Jl. Melati No. 12, Denpasar", phone="0812-0000-0000", tax_bp=1000, service_bp=500, round_to=10000,
      footer=i18n.t("Thank you, see you again!"), setup_done=1)
random.seed(4); items = s.items(); now = datetime.now()
def rnd(n):
    o = Order(type=random.choice(["dine", "take"]), ref="")
    if o.type == "dine": o.ref = str(random.randint(1, 12))
    for it in random.sample(items, n): o.lines.append(Line(it["id"], it["name"], it["category"], it["price"], random.choice([1, 1, 1, 2])))
    return o
for day in range(27, -1, -1):
    for k in range(random.randint(6, 13)):
        o = rnd(random.randint(1, 4)); m = random.choice(["cash", "cash", "qr", "card"])
        t = s.totals(o).total; p = s.pay(o, m, -(-t // 5000000) * 5000000)
        when = (now - timedelta(days=day)).replace(hour=min(21, 8 + k), minute=random.randint(0, 59), second=k)
        s.db.execute("UPDATE orders SET paid_at=?, created_at=?, number=? WHERE id=?", (*[when.strftime("%Y-%m-%d %H:%M:%S")] * 2, f"{when:%y%m%d}-{k + 1:03d}", p["id"]))
s.void(s.sales(now.date(), now.date())[2]["id"], "Salah item" if lang == "id" else "Wrong item")
for k in range(3):
    o = rnd(3); o.type, o.ref = [("dine", "4"), ("dine", "7"), ("take", "Rina")][k]; oid = s.hold(o)
    s.db.execute("UPDATE orders SET created_at=? WHERE id=?", ((now - timedelta(minutes=[52, 18, 6][k])).strftime("%Y-%m-%d %H:%M:%S"), oid))
s.set_available(items[3]["id"], False)

win.build("sell"); shot("01_sell_empty")
sell = win.sell
def tap(i): sell.grid.tiles[i].click()
for i in (1, 1, 4, 7, 12): tap(i)
sell.order.lines[1].note = "less sugar" if lang == "en" else "sedikit gula"
sell.ref.setText("5"); sell.set_ref("5"); sell.changed(); shot("02_sell_order")
dialog(D.LineDialog(app, sell.order.lines[1]), "03_line")
dialog(D.DiscountDialog(app, sell.order), "04_discount", lambda d: d.pct.setText("10"))
sell.order.disc_type, sell.order.disc_val = "percent", 1000; sell.changed(); shot("05_sell_discount")
dialog(D.PayDialog(app, sell.order), "06_pay_cash", lambda d: d.put(list(d.quick)[-1]))
dialog(D.PayDialog(app, sell.order), "07_pay_qr", lambda d: d.method.by["qr"].click())
from nampan import receipt
dialog(D.PreviewDialog(app, receipt.order_dict(s, sell.order), "kitchen"), "08_kitchen")
dialog(D.PreviewDialog(app, receipt.order_dict(s, sell.order), "bill"), "08b_bill")
sale = s.pay(sell.order, "cash", 20000000); sell.reset()
dialog(D.DoneDialog(app, sale), "09_done")
win.go("held"); shot("10_held")
win.go("sales"); shot("11_sales")
win.pages["sales"].table.selectRow(3); shot("11b_sales_void")
dialog(D.VoidDialog(app, sale), "12_void")
win.go("menu"); shot("13_menu")
dialog(D.ItemDialog(app, None, 1), "14_item", lambda d: (d.name.setText("Es Teh Manis"), d.price.set(1200000)))
win.pages["menu"].tab.by["cats"].click(); shot("15_categories")
dialog(D.CategoryDialog(app), "16_category")
win.go("reports"); shot("17_reports_today")
win.pages["reports"].range.seg.by["month"].click(); shot("18_reports_month")
win.pages["reports"].range.seg.by["custom"].click(); shot("18b_reports_custom")
win.go("settings"); shot("19_settings")
from PySide6.QtWidgets import QScrollArea
sc = win.pages["settings"].findChildren(QScrollArea)[-1]; sc.verticalScrollBar().setValue(9999); shot("20_settings_low")
dialog(D.SetPinDialog(app), "21_setpin"); dialog(D.CodeDialog(app, "48213907"), "22_code"); dialog(D.PinDialog(app), "23_pin")
app.toast(i18n.t("Saved.")); shot("24_toast")
receipt.save_pdf(receipt.build(s, sale), out / "receipt.pdf", "80")
print("receipt print:", receipt.print_blocks(receipt.build(s, sale), s, out / "print80.pdf"))
s.set(paper="A4"); print("A4:", receipt.print_blocks(receipt.build(s, sale), s, out / "printA4.pdf"))
for m in win.findChildren(object)[:0]: pass
s.close()
