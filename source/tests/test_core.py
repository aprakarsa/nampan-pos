import sqlite3
from datetime import date, timedelta

import openpyxl
import pytest

from nampan.money import compute, fmt, fmt_rate, parse, parse_rate, quick_cash
from nampan.store import Line, Order, Store, StoreError, export_xlsx

TODAY = date.today()


@pytest.fixture
def store(tmp_path):
    s = Store(tmp_path / "t.db")
    yield s
    s.close()


def order(*lines, **kw):
    return Order(lines=[Line(None, n, "c", p * 100, q) for n, p, q in lines], **kw)


# ---------- money
def test_format_and_parse():
    assert fmt(2500000) == "Rp 25.000"
    assert fmt(-2500000) == "-Rp 25.000"
    assert fmt(1234567, "USD") == "$12,345.67"
    assert fmt(1234567, "EUR") == "€12.345,67"
    assert parse("Rp 25.000") == parse("25000") == 2500000
    assert parse("12,345.6", "USD") == 1234560
    assert parse(".5", "USD") == 50
    for bad in ("", "abc", "-5", "1.234", "²"):
        assert parse(bad, "USD") is None
    assert parse("") is None and parse("-1") is None and parse("9" * 20) is None


@pytest.mark.parametrize("code", ["IDR", "USD", "EUR", "JPY", "VND"])
def test_round_trip(code):
    for v in (0, 100, 99900, 123456700):
        assert parse(fmt(v, code), code) == v


def test_rates():
    assert parse_rate("10") == 1000 and parse_rate("2,5") == 250 and parse_rate("") == 0 and parse_rate("11%") == 1100
    assert parse_rate("101") is None and parse_rate("x") is None and parse_rate("-1") is None
    assert fmt_rate(1000) == "10" and fmt_rate(250) == "2.5" and fmt_rate(250, ",") == "2,5" and fmt_rate(0) == "0"


def test_totals():
    # 2x25.000 + 18.000 = 68.000; -10% = 61.200; service 5% = 3.060; tax 10% of 64.260 = 6.426; 70.686 -> 70.700
    t = compute([(2500000, 2), (1800000, 1)], "percent", 1000, 500, 1000, 10000)
    assert (t.subtotal, t.discount, t.service, t.tax, t.rounding, t.total) == (6800000, 680000, 306000, 642600, 1400, 7070000)
    assert compute([(500000, 1)], "amount", 900000).total == 0
    assert compute([]).total == 0
    u = compute([(333, 1)], tax_bp=1000, code="USD")
    assert u.tax == 33 and u.total == 366


def test_totals_always_add_up():
    for p in range(100, 300000, 7300):
        for r in (0, 10000, 50000, 100000):
            t = compute([(p, 3)], "percent", 1250, 500, 1100, r)
            assert t.subtotal - t.discount + t.service + t.tax + t.rounding == t.total >= 0
            assert not r or t.total % r == 0


def test_quick_cash():
    assert quick_cash(4700000) == [4700000, 5000000, 6000000, 10000000]
    for v in (100, 4700000, 10000000, 98765400):
        q = quick_cash(v)
        assert q[0] == v and all(x >= v for x in q) and len(q) <= 4


# ---------- menu
def test_menu_crud(store):
    c = store.save_category("Kopi", "#000000")
    with pytest.raises(StoreError):
        store.save_category("kopi", "#000000")
    i = store.save_item("  Es   Kopi ", 1500000, c)
    assert store.items()[0]["name"] == "Es Kopi"
    for bad in (("", 100), ("x", None), ("es kopi", 100)):
        with pytest.raises(StoreError):
            store.save_item(*bad)
    store.save_item("Es Kopi", 1600000, c, False, i)
    r = store.items(search="KOPI es")[0]
    assert r["price"] == 1600000 and not r["available"]
    store.delete_category(c)
    assert store.items()[0]["category_id"] is None
    store.delete_item(i)
    assert store.items() == []


def test_category_order(store):
    a, b, c = (store.save_category(x, "#0") for x in "ABC")
    store.move_category(c, -1)
    assert [x["name"] for x in store.categories()] == ["A", "C", "B"]
    store.move_category(a, -1)
    assert [x["name"] for x in store.categories()] == ["A", "C", "B"]


def test_samples(store):
    store.load_sample("id")
    assert len(store.items()) == 22 and len(store.categories()) == 4


# ---------- orders
def test_add_merges_same_item():
    o = Order()
    o.add(Line(1, "A", "", 100))
    o.add(Line(1, "A", "", 100))
    o.add(Line(1, "A", "", 100, note="x"))
    o.add(Line(1, "A", "", 200))
    assert [x.qty for x in o.lines] == [2, 1, 1] and o.count == 4


def test_hold_resume_pay(store):
    o = order(("A", 10000, 2), ref="5")
    oid = store.hold(o)
    r = store.resume(oid)
    assert r.ref == "5" and r.lines[0].qty == 2
    r.lines[0].qty = 3
    assert store.hold(r) == oid and len(store.open_orders()) == 1
    p = store.pay(store.resume(oid), "cash", 5000000)
    assert p["total"] == 3000000 and p["change"] == 2000000 and p["id"] == oid
    assert p["number"] == TODAY.strftime("%y%m%d") + "-001"
    assert store.open_orders() == []
    with pytest.raises(StoreError):
        store.pay(r, "card")          # cannot be paid twice
    with pytest.raises(StoreError):
        store.resume(oid)
    assert store.report(TODAY, TODAY)["summary"]["orders"] == 1


def test_pay_rules(store):
    with pytest.raises(StoreError):
        store.pay(Order(), "cash", 100)
    with pytest.raises(StoreError):
        store.pay(order(("A", 10000, 1)), "cash", 999900)
    assert store.sales(TODAY, TODAY) == []
    assert [store.pay(order(("A", 1, 1)), "qr")["number"][-3:] for _ in range(3)] == ["001", "002", "003"]


def test_number_passes_999(store):
    p = store.pay(order(("A", 1, 1)), "qr")
    store.db.execute("UPDATE orders SET number=? WHERE id=?", (TODAY.strftime("%y%m%d") + "-999", p["id"]))
    assert store.pay(order(("A", 1, 1)), "qr")["number"].endswith("-1000")
    assert store.pay(order(("A", 1, 1)), "qr")["number"].endswith("-1001")


def test_old_sales_do_not_change(store):
    i = store.save_item("A", 1000000)
    store.set(tax_bp=1000)
    p = store.pay(Order(lines=[Line(i, "A", "", 1000000)]), "card")
    store.save_item("B", 9900000, None, True, i)
    store.delete_item(i)
    store.set(tax_bp=0)
    q = store.order(p["id"])
    assert q["total"] == 1100000 and q["tax_bp"] == 1000 and q["lines"][0]["name"] == "A"


def test_void(store):
    p = store.pay(order(("A", 10000, 1)), "card")
    store.void(p["id"], "wrong")
    s = store.report(TODAY, TODAY)["summary"]
    assert s["orders"] == 0 and s["total"] == 0 and s["voids"] == 1 and s["void_total"] == 1000000
    assert len(store.sales(TODAY, TODAY)) == 1
    with pytest.raises(StoreError):
        store.void(p["id"])


def test_draft_survives_restart(store):
    o = order(("A", 10000, 2), ref="7")
    store.save_draft(o)
    s2 = Store(store.path)
    assert s2.load_draft() == o
    s2.close()
    o.id = store.hold(o)
    store.save_draft(o)
    store.delete_open(o.id)
    assert store.load_draft() == Order()
    store.set(draft="{broken")
    assert store.load_draft() == Order()


# ---------- reports
def test_report_ranges(store):
    for days, price in ((0, 10000), (1, 20000), (40, 30000), (100, 5000)):
        p = store.pay(order(("A", price, 1), ("B", 1000, 2)), "cash", 99999900)
        store.db.execute("UPDATE orders SET paid_at=? WHERE id=?", (f"{TODAY - timedelta(days=days)} 23:59:59", p["id"]))
    one = store.report(TODAY, TODAY)
    assert one["summary"]["total"] == 1200000 and dict(one["series"])[23] == 1200000
    assert one["best"][0]["name"] == "B" and one["best"][0]["qty"] == 2
    assert store.report(TODAY - timedelta(1), TODAY - timedelta(1))["summary"]["total"] == 2200000
    for back in (1, 61, 100):
        r = store.report(TODAY - timedelta(back), TODAY)
        assert sum(a for _, a in r["series"]) == r["summary"]["total"] == sum(m["amount"] for m in r["methods"])


def test_export(store, tmp_path):
    store.pay(order(("=1+1", 10000, 2), ref="@x"), "cash", 2000000)
    store.void(store.pay(order(("B", 5000, 1)), "qr")["id"], "salah")
    f = tmp_path / "x.xlsx"
    export_xlsx(store, TODAY, TODAY, f, lambda s: s)
    wb = openpyxl.load_workbook(f)
    assert wb.sheetnames == ["Summary", "Sales", "Items"]
    assert wb["Items"]["A2"].value == "=1+1" and wb["Items"]["A2"].data_type == "s"
    assert wb["Items"]["C2"].value == 20000
    assert {r[11].value for r in wb["Sales"].iter_rows(min_row=2)} == {"Paid", "Void"}


# ---------- PIN and backup
def test_pin(store):
    for bad in ("12", "abcd", "1234567"):
        with pytest.raises(StoreError):
            store.set_pin(bad)
    code = store.set_pin("1234")
    assert store.check_pin("1234") and not store.check_pin("4321")
    assert store.check_recovery(code[:4] + " " + code[4:]) and not store.check_recovery("")
    assert "1234" not in store.get("pin").split(":") and code not in store.get("recovery")
    store.clear_pin()
    assert not store.has_pin() and not store.check_pin("1234")


def test_backup_restore(store, tmp_path):
    store.save_item("Old", 100)
    f = tmp_path / "b.nampan"
    store.backup(f)
    store.save_item("New", 100)
    store.set(shop_name="X")
    store.restore(f)
    assert [x["name"] for x in store.items()] == ["Old"] and store.get("shop_name") == ""
    assert list((store.path.parent / "backups").glob("before-restore-*"))
    junk = tmp_path / "junk"
    junk.write_bytes(b"hello" * 1000)
    other = tmp_path / "other.db"
    c = sqlite3.connect(other); c.execute("CREATE TABLE a(b)"); c.commit(); c.close()
    for bad in (junk, other, tmp_path / "missing"):
        with pytest.raises(StoreError):
            store.restore(bad)
    with pytest.raises(StoreError):
        store.backup(store.path)
    assert len(store.items()) == 1


def test_auto_backup_keeps_14(store):
    d = store.path.parent / "backups"
    d.mkdir()
    for n in range(20):
        (d / f"auto-2020-01-{n + 1:02d}.nampan").write_text("x")
    store.auto_backup(); store.auto_backup()
    left = sorted(p.name for p in d.iterdir())
    assert len(left) == 14 and left[-1] == f"auto-{TODAY}.nampan"
