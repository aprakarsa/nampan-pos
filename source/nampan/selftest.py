"""NampanPOS.exe --selftest <folder>: checks an installed copy in that folder, without touching the shop's data."""
import sys
import traceback
from datetime import date
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QFontDatabase, QPixmap

from . import VERSION, receipt, theme
from .i18n import set_language, t
from .store import Line, Order, Store, export_xlsx


def run(folder):
    from .app import App, MainWindow, make_qt
    out, log, ok = Path(folder), [f"Nampan POS {VERSION}"], True
    out.mkdir(parents=True, exist_ok=True)
    make_qt()

    def check(name, fn):
        nonlocal ok
        try:
            r = fn()
            good = r is not False
            log.append(f"{'PASS' if good else 'FAIL'}  {name}  {r if not isinstance(r, bool) and r is not None else ''}")
        except Exception:
            good = False
            log.append(f"FAIL  {name}\n{traceback.format_exc()}")
        ok = ok and good

    store = Store(out / f"selftest-{date.today():%Y%m%d}-{len(list(out.glob('selftest-*.db'))) + 1}.db")
    store.load_sample("id")
    store.set(language="id", shop_name="Selftest", tax_bp=1000)
    set_language("id")
    sale = store.pay(Order(lines=[Line(None, "Kopi", "", 1500000, 2)], ref="1"), "cash", 5000000)
    d = date.today()
    check("sale", lambda: sale["total"] == 3300000 and sale["change"] == 1700000)
    check("fonts", lambda: {"Segoe UI", "Bahnschrift"} <= set(QFontDatabase.families()))
    check("svg icons", lambda: not QPixmap(theme.ASSETS + "/check.svg").isNull())
    check("printers", lambda: str(receipt.printers()))
    check("receipt pdf", lambda: receipt.save_pdf(receipt.build(store, sale), out / "receipt.pdf"))
    check("print engine", lambda: receipt.print_blocks(receipt.build(store, sale), store, out / "printed.pdf") is None)
    check("excel", lambda: export_xlsx(store, d, d, out / "report.xlsx", t))
    check("backup", lambda: store.backup(out / "backup.nampan"))
    check("restore", lambda: store.restore(out / "backup.nampan"))

    def screens():
        w = MainWindow(App(store))
        w.setAttribute(Qt.WA_DontShowOnScreen)
        w.show()
        for p in w.pages:
            w.go(p)
            w.grab().save(str(out / f"screen-{p}.png"))
        w.hide()
    check("screens", screens)
    store.close()
    (out / "selftest.txt").write_text("\n".join(log) + f"\n{'ALL PASSED' if ok else 'FAILED'}\n", encoding="utf-8")
    sys.exit(0 if ok else 1)
