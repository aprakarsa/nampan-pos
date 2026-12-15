"""All data access. One SQLite file, no network."""
import hashlib
import hmac
import json
import os
import secrets
import sqlite3
import time
from contextlib import contextmanager
from dataclasses import asdict, dataclass, field
from datetime import date, datetime, timedelta
from pathlib import Path

from . import APP_ID
from .money import compute

SCHEMA_VERSION = 1
SCHEMA = """
CREATE TABLE settings(key TEXT PRIMARY KEY, value TEXT NOT NULL);
CREATE TABLE categories(
  id INTEGER PRIMARY KEY, name TEXT NOT NULL COLLATE NOCASE UNIQUE,
  color TEXT NOT NULL, sort INTEGER NOT NULL DEFAULT 0);
CREATE TABLE items(
  id INTEGER PRIMARY KEY, name TEXT NOT NULL,
  category_id INTEGER REFERENCES categories(id) ON DELETE SET NULL,
  price INTEGER NOT NULL CHECK(price >= 0),
  available INTEGER NOT NULL DEFAULT 1);
CREATE TABLE orders(
  id INTEGER PRIMARY KEY, number TEXT UNIQUE,
  status TEXT NOT NULL CHECK(status IN ('open','paid','void')),
  type TEXT NOT NULL CHECK(type IN ('dine','take')), ref TEXT NOT NULL DEFAULT '',
  created_at TEXT NOT NULL, paid_at TEXT,
  disc_type TEXT NOT NULL DEFAULT '', disc_val INTEGER NOT NULL DEFAULT 0,
  subtotal INTEGER NOT NULL DEFAULT 0, discount INTEGER NOT NULL DEFAULT 0,
  service_bp INTEGER NOT NULL DEFAULT 0, service INTEGER NOT NULL DEFAULT 0,
  tax_bp INTEGER NOT NULL DEFAULT 0, tax INTEGER NOT NULL DEFAULT 0,
  rounding INTEGER NOT NULL DEFAULT 0, total INTEGER NOT NULL DEFAULT 0,
  method TEXT, tendered INTEGER, change INTEGER,
  voided_at TEXT, void_reason TEXT);
CREATE TABLE order_lines(
  id INTEGER PRIMARY KEY, order_id INTEGER NOT NULL REFERENCES orders(id) ON DELETE CASCADE,
  item_id INTEGER, name TEXT NOT NULL, category TEXT NOT NULL DEFAULT '',
  price INTEGER NOT NULL, qty INTEGER NOT NULL CHECK(qty > 0), note TEXT NOT NULL DEFAULT '');
CREATE INDEX idx_orders_paid ON orders(status, paid_at);
CREATE INDEX idx_lines_order ON order_lines(order_id);
"""

DEFAULTS = {
    "shop_name": "", "address": "", "phone": "", "footer": "",
    "currency": "IDR", "tax_bp": "0", "service_bp": "0", "round_to": "0",
    "paper": "80", "printer": "", "autoprint": "0", "language": "en",
    "setup_done": "0", "draft": "", "pin": "", "recovery": "",
}

CATEGORY_COLORS = ["#0E6B52", "#C2552F", "#C98A12", "#3F5AA6", "#8A3F6B", "#23808C", "#6F7F27", "#7B5440"]

SAMPLE = {
    "en": [("Coffee", [("Espresso", 15000), ("Americano", 18000), ("Cappuccino", 25000), ("Cafe Latte", 25000),
                       ("Iced Palm Sugar Coffee", 22000), ("Mocha", 28000)]),
           ("Non-coffee", [("Hot Tea", 8000), ("Iced Tea", 10000), ("Lemon Tea", 15000), ("Chocolate", 22000),
                           ("Matcha Latte", 27000), ("Mineral Water", 6000)]),
           ("Meals", [("Fried Rice", 28000), ("Fried Noodles", 27000), ("Chicken Rice Bowl", 32000),
                      ("Chicken Satay", 35000), ("Club Sandwich", 34000)]),
           ("Snacks", [("French Fries", 18000), ("Banana Fritters", 15000), ("Spring Rolls", 17000),
                       ("Butter Croissant", 20000), ("Cheese Toast", 18000)])],
    "id": [("Kopi", [("Espresso", 15000), ("Americano", 18000), ("Cappuccino", 25000), ("Cafe Latte", 25000),
                     ("Es Kopi Gula Aren", 22000), ("Mocha", 28000)]),
           ("Non-kopi", [("Teh Panas", 8000), ("Es Teh", 10000), ("Lemon Tea", 15000), ("Cokelat", 22000),
                         ("Matcha Latte", 27000), ("Air Mineral", 6000)]),
           ("Makanan", [("Nasi Goreng", 28000), ("Mie Goreng", 27000), ("Rice Bowl Ayam", 32000),
                        ("Sate Ayam", 35000), ("Club Sandwich", 34000)]),
           ("Camilan", [("Kentang Goreng", 18000), ("Pisang Goreng", 15000), ("Lumpia", 17000),
                        ("Croissant Mentega", 20000), ("Roti Bakar Keju", 18000)])],
}


class StoreError(Exception):
    """Message is an English i18n key that is safe to show to the user."""


@dataclass
class Line:
    item_id: int | None
    name: str
    category: str
    price: int
    qty: int = 1
    note: str = ""


@dataclass
class Order:
    id: int | None = None
    type: str = "dine"
    ref: str = ""
    disc_type: str = ""
    disc_val: int = 0
    lines: list[Line] = field(default_factory=list)

    def add(self, line: Line):
        for x in self.lines:
            if (x.item_id, x.name, x.price, x.note) == (line.item_id, line.name, line.price, line.note) and x.qty < 999:
                x.qty += 1
                return x
        self.lines.append(line)
        return line

    @property
    def count(self):
        return sum(x.qty for x in self.lines)

    def to_json(self):
        return json.dumps(asdict(self))

    @classmethod
    def from_json(cls, s):
        d = json.loads(s)
        d["lines"] = [Line(**x) for x in d["lines"]]
        return cls(**d)


def data_dir() -> Path:
    env = os.environ.get("NAMPAN_DATA_DIR")
    p = Path(env) if env else Path(os.environ.get("LOCALAPPDATA", Path.home())) / APP_ID
    p.mkdir(parents=True, exist_ok=True)
    return p


def _now():
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def _hash(secret: str) -> str:
    salt = secrets.token_bytes(16)
    return salt.hex() + ":" + hashlib.pbkdf2_hmac("sha256", secret.encode(), salt, 200_000).hex()


def _check(secret: str, stored: str) -> bool:
    if not stored:
        return False
    salt, h = stored.split(":")
    got = hashlib.pbkdf2_hmac("sha256", secret.encode(), bytes.fromhex(salt), 200_000).hex()
    return hmac.compare_digest(got, h)


class Store:
    def __init__(self, path):
        self.path = Path(path)
        try:
            self._open()
        except BaseException:
            self.db.close()  # a damaged file must not stay locked
            raise

    def _open(self):
        self.db = sqlite3.connect(self.path, isolation_level=None)
        self.db.row_factory = sqlite3.Row
        self.db.execute("PRAGMA foreign_keys=ON")
        self.db.execute("PRAGMA synchronous=FULL")
        v = self.db.execute("PRAGMA user_version").fetchone()[0]
        if v == 0:
            self.db.executescript("BEGIN;" + SCHEMA + f"PRAGMA user_version={SCHEMA_VERSION};COMMIT;")
        elif v > SCHEMA_VERSION:
            raise StoreError("This data was made by a newer version of the app. Please update the app.")
        self._settings = {**DEFAULTS, **{r["key"]: r["value"] for r in self.db.execute("SELECT * FROM settings")}}

    def close(self):
        self.db.close()

    @contextmanager
    def tx(self):
        self.db.execute("BEGIN IMMEDIATE")
        try:
            yield self.db
        except BaseException:
            self.db.execute("ROLLBACK")
            raise
        self.db.execute("COMMIT")

    # ---- settings
    def get(self, key):
        return self._settings[key]

    def get_int(self, key):
        return int(self._settings[key])

    def set(self, **kv):
        with self.tx() as db:
            for k, v in kv.items():
                if k not in DEFAULTS:
                    raise KeyError(k)
                db.execute("INSERT INTO settings VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value", (k, str(v)))
        self._settings.update({k: str(v) for k, v in kv.items()})

    # ---- PIN
    def has_pin(self):
        return bool(self.get("pin"))

    def set_pin(self, pin: str) -> str:
        """Returns the recovery code. It is shown once and only its hash is kept."""
        if not (pin.isascii() and pin.isdigit() and 4 <= len(pin) <= 6):
            raise StoreError("The PIN must be 4 to 6 digits.")
        code = "".join(secrets.choice("0123456789") for _ in range(8))
        self.set(pin=_hash(pin), recovery=_hash(code))
        return code

    def clear_pin(self):
        self.set(pin="", recovery="")

    def check_pin(self, pin):
        return _check(pin, self.get("pin"))

    def check_recovery(self, code):
        return _check("".join(c for c in code if c.isdigit()), self.get("recovery"))

    # ---- menu
    def categories(self):
        return self.db.execute(
            "SELECT c.*, (SELECT COUNT(*) FROM items i WHERE i.category_id=c.id) AS n "
            "FROM categories c ORDER BY sort, name").fetchall()

    def save_category(self, name, color, cid=None):
        name = " ".join(name.split())
        if not name:
            raise StoreError("Please enter a name.")
        try:
            if cid:
                self.db.execute("UPDATE categories SET name=?, color=? WHERE id=?", (name, color, cid))
                return cid
            return self.db.execute(
                "INSERT INTO categories(name,color,sort) VALUES(?,?,(SELECT COALESCE(MAX(sort),0)+1 FROM categories))",
                (name, color)).lastrowid
        except sqlite3.IntegrityError:
            raise StoreError("A category with this name already exists.")

    def move_category(self, cid, step):
        ids = [r["id"] for r in self.categories()]
        i = ids.index(cid)
        j = i + step
        if 0 <= j < len(ids):
            ids[i], ids[j] = ids[j], ids[i]
            with self.tx() as db:
                db.executemany("UPDATE categories SET sort=? WHERE id=?", [(n, x) for n, x in enumerate(ids)])

    def delete_category(self, cid):
        self.db.execute("DELETE FROM categories WHERE id=?", (cid,))

    def items(self, category=None, search=""):
        sql = ("SELECT i.*, COALESCE(c.name,'') AS category, COALESCE(c.color,'#5E6E65') AS color "
               "FROM items i LEFT JOIN categories c ON c.id=i.category_id")
        rows = self.db.execute(sql + " ORDER BY c.sort IS NULL, c.sort, i.name COLLATE NOCASE").fetchall()
        words = search.casefold().split()
        return [r for r in rows
                if (category is None or r["category_id"] == category)
                and all(w in r["name"].casefold() for w in words)]

    def save_item(self, name, price, category_id=None, available=True, iid=None):
        name = " ".join(name.split())
        if not name:
            raise StoreError("Please enter a name.")
        if price is None or price < 0:
            raise StoreError("Please enter a valid price.")
        dup = self.db.execute("SELECT 1 FROM items WHERE name=? COLLATE NOCASE AND id<>?", (name, iid or 0)).fetchone()
        if dup:
            raise StoreError("An item with this name already exists.")
        if iid:
            self.db.execute("UPDATE items SET name=?,price=?,category_id=?,available=? WHERE id=?",
                            (name, price, category_id, int(available), iid))
            return iid
        return self.db.execute("INSERT INTO items(name,price,category_id,available) VALUES(?,?,?,?)",
                               (name, price, category_id, int(available))).lastrowid

    def set_available(self, iid, available):
        self.db.execute("UPDATE items SET available=? WHERE id=?", (int(available), iid))

    def drop_cents(self):
        """For a currency without decimals: prices still in use become whole numbers."""
        with self.tx() as db:
            db.execute("UPDATE items SET price=(price+50)/100*100 WHERE price%100")
            db.execute("UPDATE order_lines SET price=(price+50)/100*100 WHERE price%100 AND order_id IN (SELECT id FROM orders WHERE status='open')")

    def delete_item(self, iid):
        self.db.execute("DELETE FROM items WHERE id=?", (iid,))

    def load_sample(self, lang):
        for n, (cat, items) in enumerate(SAMPLE.get(lang, SAMPLE["en"])):
            cid = self.save_category(cat, CATEGORY_COLORS[n])
            for name, price in items:
                self.save_item(name, price * 100, cid)

    # ---- orders
    def totals(self, o: Order):
        return compute([(x.price, x.qty) for x in o.lines], o.disc_type, o.disc_val,
                       self.get_int("service_bp"), self.get_int("tax_bp"), self.get_int("round_to"), self.get("currency"))

    def save_draft(self, o: Order | None):
        self.set(draft=o.to_json() if o and (o.lines or o.id) else "")

    def load_draft(self) -> Order:
        try:
            o = Order.from_json(self.get("draft"))
        except (ValueError, TypeError, KeyError):
            return Order()
        if o.id and not self.db.execute("SELECT 1 FROM orders WHERE id=? AND status='open'", (o.id,)).fetchone():
            return Order()
        return o

    def _write(self, db, o: Order, extra: dict):
        t = self.totals(o)
        vals = dict(type=o.type, ref=o.ref.strip(), disc_type=o.disc_type, disc_val=o.disc_val,
                    service_bp=self.get_int("service_bp"), tax_bp=self.get_int("tax_bp"), **asdict(t), **extra)
        if o.id:
            cur = db.execute(f"UPDATE orders SET {','.join(k + '=?' for k in vals)} WHERE id=? AND status='open'",
                             (*vals.values(), o.id))
            if cur.rowcount != 1:
                raise StoreError("This order has already been closed.")
            oid = o.id
            db.execute("DELETE FROM order_lines WHERE order_id=?", (oid,))
        else:
            vals["created_at"] = _now()
            oid = db.execute(f"INSERT INTO orders({','.join(vals)}) VALUES({','.join('?' * len(vals))})",
                             tuple(vals.values())).lastrowid
        db.executemany("INSERT INTO order_lines(order_id,item_id,name,category,price,qty,note) VALUES(?,?,?,?,?,?,?)",
                       [(oid, x.item_id, x.name, x.category, x.price, x.qty, x.note) for x in o.lines])
        return oid, t

    def hold(self, o: Order) -> int:
        if not o.lines:
            raise StoreError("The order is empty.")
        with self.tx() as db:
            oid, _ = self._write(db, o, {"status": "open"})
        return oid

    def pay(self, o: Order, method: str, tendered: int | None = None):
        if not o.lines:
            raise StoreError("The order is empty.")
        if method not in ("cash", "card", "qr"):
            raise ValueError(method)
        total = self.totals(o).total
        if method != "cash":
            tendered = total
        if tendered is None or tendered < total:
            raise StoreError("The cash received is less than the total.")
        now = _now()
        with self.tx() as db:
            prefix = now[2:10].replace("-", "") + "-"
            last = db.execute("SELECT MAX(CAST(substr(number,8) AS INTEGER)) FROM orders WHERE number LIKE ?",
                              (prefix + "%",)).fetchone()[0] or 0
            oid, _ = self._write(db, o, dict(status="paid", number=f"{prefix}{last + 1:03d}", paid_at=now,
                                             method=method, tendered=tendered, change=tendered - total))
        return self.order(oid)

    def order(self, oid):
        r = self.db.execute("SELECT * FROM orders WHERE id=?", (oid,)).fetchone()
        if not r:
            return None
        d = dict(r)
        d["lines"] = [dict(x) for x in self.db.execute("SELECT * FROM order_lines WHERE order_id=? ORDER BY id", (oid,))]
        return d

    def resume(self, oid) -> Order:
        d = self.order(oid)
        if not d or d["status"] != "open":
            raise StoreError("This order has already been closed.")
        return Order(d["id"], d["type"], d["ref"], d["disc_type"], d["disc_val"],
                     [Line(x["item_id"], x["name"], x["category"], x["price"], x["qty"], x["note"]) for x in d["lines"]])

    def open_orders(self):
        return [self.order(r["id"]) for r in self.db.execute("SELECT id FROM orders WHERE status='open' ORDER BY created_at, id")]

    def delete_open(self, oid):
        self.db.execute("DELETE FROM orders WHERE id=? AND status='open'", (oid,))

    def void(self, oid, reason=""):
        cur = self.db.execute("UPDATE orders SET status='void', voided_at=?, void_reason=? WHERE id=? AND status='paid'",
                              (_now(), reason.strip(), oid))
        if cur.rowcount != 1:
            raise StoreError("This sale is already void.")

    # ---- history and reports (d1 and d2 are dates, both included)
    @staticmethod
    def _range(d1: date, d2: date):
        return d1.isoformat() + " 00:00:00", (d2 + timedelta(days=1)).isoformat() + " 00:00:00"

    def sales(self, d1, d2, search=""):
        rows = self.db.execute("SELECT * FROM orders WHERE status<>'open' AND paid_at>=? AND paid_at<? "
                               "ORDER BY paid_at DESC, id DESC", self._range(d1, d2)).fetchall()
        s = search.strip().casefold()
        return [r for r in rows if not s or s in r["number"].casefold() or s in r["ref"].casefold()]

    def report(self, d1: date, d2: date):
        rng = self._range(d1, d2)
        w = "status='paid' AND paid_at>=? AND paid_at<?"
        s = dict(self.db.execute(
            f"SELECT COUNT(*) AS orders, COALESCE(SUM(subtotal),0) AS subtotal, COALESCE(SUM(discount),0) AS discount, "
            f"COALESCE(SUM(service),0) AS service, COALESCE(SUM(tax),0) AS tax, COALESCE(SUM(rounding),0) AS rounding, "
            f"COALESCE(SUM(total),0) AS total FROM orders WHERE {w}", rng).fetchone())
        s["items"] = self.db.execute(f"SELECT COALESCE(SUM(qty),0) FROM order_lines l JOIN orders o ON o.id=l.order_id WHERE {w}", rng).fetchone()[0]
        v = self.db.execute("SELECT COUNT(*), COALESCE(SUM(total),0) FROM orders WHERE status='void' AND paid_at>=? AND paid_at<?", rng).fetchone()
        s["voids"], s["void_total"] = v[0], v[1]
        s["average"] = s["total"] // s["orders"] if s["orders"] else 0
        best = [dict(r) for r in self.db.execute(
            f"SELECT name, SUM(qty) AS qty, SUM(qty*price) AS amount FROM order_lines l JOIN orders o ON o.id=l.order_id "
            f"WHERE {w} GROUP BY name COLLATE NOCASE ORDER BY qty DESC, amount DESC, name", rng)]
        methods = [dict(r) for r in self.db.execute(
            f"SELECT method, COUNT(*) AS n, SUM(total) AS amount FROM orders WHERE {w} GROUP BY method ORDER BY amount DESC", rng)]
        if d1 == d2:
            got = dict(self.db.execute(f"SELECT CAST(substr(paid_at,12,2) AS INTEGER), SUM(total) FROM orders WHERE {w} GROUP BY 1", rng).fetchall())
            lo, hi = min([8, *got]), max([21, *got])
            series = [(h, got.get(h, 0)) for h in range(lo, hi + 1)]
        else:
            got = dict(self.db.execute(f"SELECT substr(paid_at,1,10), SUM(total) FROM orders WHERE {w} GROUP BY 1", rng).fetchall())
            days = (d2 - d1).days + 1
            if days <= 62:
                ds = [d1 + timedelta(days=n) for n in range(days)]
                series = [(d, got.get(d.isoformat(), 0)) for d in ds]
            else:  # long ranges are grouped by month
                by, y, m = {}, d1.year, d1.month
                while (y, m) <= (d2.year, d2.month):
                    by[f"{y}-{m:02d}"] = 0
                    y, m = (y + 1, 1) if m == 12 else (y, m + 1)
                for k, a in got.items():
                    by[k[:7]] += a
                series = list(by.items())
        return {"summary": s, "best": best, "methods": methods, "series": series}

    # ---- backup
    def backup(self, dest):
        dest = Path(dest)
        if dest.resolve() == self.path.resolve():
            raise StoreError("Please choose a different file.")
        tmp = dest.with_name(dest.name + ".tmp")
        tmp.unlink(missing_ok=True)
        out = sqlite3.connect(tmp)
        try:
            self.db.backup(out)
        finally:
            out.close()
        os.replace(tmp, dest)

    def auto_backup(self, keep=14):
        """One copy per day, newest `keep` kept."""
        d = self.path.parent / "backups"
        d.mkdir(exist_ok=True)
        f = d / f"auto-{date.today().isoformat()}.nampan"
        if not f.exists():
            self.backup(f)
        for old in sorted(d.glob("auto-*.nampan"))[:-keep]:
            old.unlink(missing_ok=True)

    def restore(self, src):
        src = Path(src)
        bad = StoreError("This file is not a valid Nampan POS backup.")
        try:
            con = sqlite3.connect(f"{src.resolve().as_uri()}?mode=ro", uri=True)
        except sqlite3.Error:
            raise bad
        try:
            v = con.execute("PRAGMA user_version").fetchone()[0]
            ok = con.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
            names = {r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type='table'")}
            if not ok or not {"settings", "items", "orders", "order_lines", "categories"} <= names:
                raise bad
            if v > SCHEMA_VERSION:
                raise StoreError("This data was made by a newer version of the app. Please update the app.")
            d = self.path.parent / "backups"
            d.mkdir(exist_ok=True)
            self.backup(d / f"before-restore-{time.strftime('%Y%m%d-%H%M%S')}.nampan")
            con.backup(self.db)
        except sqlite3.Error:
            raise bad
        finally:
            con.close()
        self.db.close()
        self._open()


def export_xlsx(store: Store, d1: date, d2: date, dest, t):
    """t translates headings. Amounts are written as numbers so Excel can add them up."""
    import xlsxwriter
    from .money import CURRENCIES
    rep, rows = store.report(d1, d2), store.sales(d1, d2)
    dec = CURRENCIES[store.get("currency")][1]
    wb = xlsxwriter.Workbook(str(dest), {"strings_to_formulas": False, "strings_to_urls": False})
    head = wb.add_format({"bold": True, "bg_color": "#0E5A46", "font_color": "white"})
    num = wb.add_format({"num_format": "#,##0.00" if dec else "#,##0"})
    title = wb.add_format({"bold": True, "font_size": 14})

    def sheet(name, heads, data, widths):
        ws = wb.add_worksheet(name[:31])
        ws.write_row(0, 0, heads, head)
        for r, row in enumerate(data, 1):
            for c, v in enumerate(row):
                if isinstance(v, tuple):
                    ws.write_number(r, c, v[0] / 100, num)
                elif isinstance(v, int):
                    ws.write_number(r, c, v)
                else:
                    ws.write_string(r, c, v or "")
        for c, w in enumerate(widths):
            ws.set_column(c, c, w)
        ws.freeze_panes(1, 0)

    s = rep["summary"]
    ws = wb.add_worksheet(t("Summary"))
    ws.set_column(0, 0, 30)
    ws.set_column(1, 1, 20)
    ws.write_string(0, 0, store.get("shop_name") or "Nampan POS", title)
    ws.write_string(1, 0, f"{d1.isoformat()} – {d2.isoformat()} ({store.get('currency')})")
    r = 3
    for label, v in [("Orders", s["orders"]), ("Items sold", s["items"]), ("Subtotal", (s["subtotal"],)),
                     ("Discount", (-s["discount"],)), ("Service", (s["service"],)), ("Tax", (s["tax"],)),
                     ("Rounding", (s["rounding"],)), ("Total sales", (s["total"],)), ("Voided sales", s["voids"])]:
        ws.write_string(r, 0, t(label))
        ws.write_number(r, 1, v[0] / 100, num) if isinstance(v, tuple) else ws.write_number(r, 1, v)
        r += 1
    r += 1
    for m in rep["methods"]:
        ws.write_string(r, 0, t({"cash": "Cash", "card": "Card", "qr": "QR / e-wallet"}[m["method"]]))
        ws.write_number(r, 1, m["amount"] / 100, num)
        r += 1
    M = {"cash": t("Cash"), "card": t("Card"), "qr": t("QR / e-wallet")}
    sheet(t("Sales"), [t(x) for x in ("Receipt", "Date", "Type", "Table / name", "Subtotal", "Discount", "Service", "Tax",
                                      "Rounding", "Total", "Payment", "Status", "Reason")],
          [(x["number"], x["paid_at"], t("Dine in") if x["type"] == "dine" else t("Takeaway"), x["ref"], (x["subtotal"],),
            (-x["discount"],), (x["service"],), (x["tax"],), (x["rounding"],), (x["total"],), M[x["method"]],
            t("Void") if x["status"] == "void" else t("Paid"), x["void_reason"]) for x in rows],
          [14, 20, 13, 16, 13, 13, 13, 13, 11, 14, 14, 10, 24])
    sheet(t("Items"), [t("Item"), t("Qty"), t("Amount")], [(b["name"], b["qty"], (b["amount"],)) for b in rep["best"]], [32, 10, 16])
    wb.close()
