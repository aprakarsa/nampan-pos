"""Main window and start-up."""
import ctypes
import os
import shutil
import sqlite3
import sys
import time
import traceback

from PySide6.QtCore import QLocale, QSize, Qt, QTimer
from PySide6.QtGui import QFont, QIcon, QKeySequence, QShortcut
from PySide6.QtWidgets import QApplication, QButtonGroup, QFrame, QMainWindow, QMessageBox, QSizePolicy, QStackedWidget, QToolButton, QWidget

from . import APP_ID, APP_NAME, i18n, theme
from .dialogs import PinDialog, WelcomeDialog
from .i18n import t
from .icons import app_icon, pixmap
from .money import fmt
from .pages import HeldPage, MenuPage, ReportsPage, SalesPage, SettingsPage
from .sell import SellPage
from .store import Store, StoreError, data_dir
from .widgets import Toast, hbox, vbox

ADMIN = {"menu", "reports", "settings"}


class MainWindow(QMainWindow):
    def __init__(self, app):
        super().__init__()
        self.app = app
        app.window = self
        self.setWindowIcon(app_icon())
        self.setMinimumSize(960, 560)
        self.resize(1280, 760)
        self.unlocked = False
        for key, fn in (("F2", self.find), ("F4", lambda: self.on_sell("hold")), ("F8", lambda: self.on_sell("pay")), ("F11", self.full)):
            QShortcut(QKeySequence(key), self, activated=fn)
        self.build("sell")

    def build(self, page):
        i18n.set_language(self.app.store.get("language"))
        QLocale.setDefault(QLocale("id_ID" if i18n.language() == "id" else "en_GB"))
        shop = self.app.store.get("shop_name")
        self.setWindowTitle(f"{shop} – {APP_NAME}" if shop else APP_NAME)
        rail = QFrame()
        rail.setObjectName("rail")
        rail.setFixedWidth(92)
        self.nav = QButtonGroup(rail)
        self.nav.setExclusive(True)
        self.tabs = {}
        col = vbox(gap=4, margins=(7, 10, 7, 10))
        for k, name in (("sell", t("Sell")), ("held", t("Held")), ("sales", t("Sales")), ("menu", t("Menu")),
                        ("reports", t("Reports")), ("settings", t("Settings"))):
            b = QToolButton()
            b.setToolButtonStyle(Qt.ToolButtonTextUnderIcon)
            ic = QIcon(pixmap(k, "#BFD3CA", 28))
            ic.addPixmap(pixmap(k, theme.PINE_DARK, 28), QIcon.Normal, QIcon.On)
            b.setIcon(ic)
            b.setIconSize(QSize(28, 28))
            b.setText(name)
            b.setCheckable(True)
            b.setFocusPolicy(Qt.TabFocus)
            b.setCursor(Qt.PointingHandCursor)
            b.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
            b.setFixedHeight(68)
            b.clicked.connect(lambda _=0, k=k: self.go(k))
            self.nav.addButton(b)
            self.tabs[k] = b
            if k == "settings":
                col.addStretch(1)
            col.addWidget(b)
        rail.setLayout(col)
        self.stack = QStackedWidget()
        self.sell = SellPage(self.app)
        self.pages = {"sell": self.sell, "held": HeldPage(self.app), "sales": SalesPage(self.app), "menu": MenuPage(self.app),
                      "reports": ReportsPage(self.app), "settings": SettingsPage(self.app)}
        for p in self.pages.values():
            self.stack.addWidget(p)
        root = QWidget()
        lay = hbox(rail, gap=0)
        lay.addWidget(self.stack, 1)
        root.setLayout(lay)
        self.setCentralWidget(root)
        if hasattr(self, "toaster"):
            self.toaster.raise_()
        else:
            self.toaster = Toast(self)
        self.page = None
        self.update_held()
        self._show(page)

    def rebuild_later(self, page, message):
        """Language, currency and data changes touch every screen, so build them again."""
        def go():
            self.sell.saver.stop()
            self.build(page)
            self.toaster.show_text(message)
        if page != "sell":
            self.sell.save_draft()
        QTimer.singleShot(0, self, go)

    def go(self, page):
        if page == self.page:
            return
        ok = self.page != "settings" or self.pages["settings"].leave()
        if ok and page in ADMIN:
            ok = self.app.require_admin()
        if ok:
            self._show(page)
        else:
            self.tabs[self.page].setChecked(True)

    def _show(self, page):
        if page not in ADMIN:
            self.unlocked = False  # leaving the owner screens locks them again
        self.page = page
        self.tabs[page].setChecked(True)
        self.pages[page].refresh()
        self.stack.setCurrentWidget(self.pages[page])

    def update_held(self):
        n = self.app.store.db.execute("SELECT COUNT(*) FROM orders WHERE status='open'").fetchone()[0]
        self.tabs["held"].setText(f"{t('Held')} ({n})" if n else t("Held"))

    def on_sell(self, action):
        if self.page == "sell":
            getattr(self.sell, action)()

    def find(self):
        w = getattr(self.pages[self.page], "search", None)
        if w:
            w.setFocus()
            w.selectAll()

    def full(self):
        self.showMaximized() if self.isFullScreen() else self.showFullScreen()

    def closeEvent(self, e):
        if self.page == "settings" and not self.pages["settings"].leave():
            return e.ignore()
        self.sell.save_draft()
        super().closeEvent(e)


class App:
    """What every screen needs: the data, money formatting, messages and the PIN gate."""

    def __init__(self, store):
        self.store, self.window = store, None

    def money(self, v, symbol=True):
        return fmt(v, self.store.get("currency"), symbol)

    def toast(self, s):
        self.window.toaster.show_text(s)

    def require_admin(self):
        if not self.store.has_pin() or self.window.unlocked:
            return True
        self.window.unlocked = PinDialog(self).run()
        return self.window.unlocked


def log_error(text):
    f = data_dir() / "error.log"
    if f.exists() and f.stat().st_size > 500_000:
        os.replace(f, f.with_suffix(".old.log"))
    with open(f, "a", encoding="utf-8") as h:
        h.write(f"\n{time.strftime('%Y-%m-%d %H:%M:%S')}\n{text}")


def on_crash(kind, value, tb):
    text = "".join(traceback.format_exception(kind, value, tb))
    try:
        log_error(text)
    except OSError:
        pass
    if sys.stderr:
        sys.stderr.write(text)
    if QApplication.instance() and not on_crash.busy:
        on_crash.busy = True
        QMessageBox.warning(None, APP_NAME, t("Something went wrong, but your saved data is safe. Please try again.") + f"\n\n{kind.__name__}: {value}")
        on_crash.busy = False


on_crash.busy = False


def open_store():
    """Opens the data. If the file is damaged, offers the newest automatic backup."""
    path = data_dir() / "nampan.db"
    try:
        s = Store(path)
        if s.db.execute("PRAGMA quick_check").fetchone()[0] != "ok":
            s.close()
            raise sqlite3.DatabaseError("quick_check failed")
        return s
    except StoreError as e:
        QMessageBox.critical(None, APP_NAME, t(str(e)))
        return None
    except sqlite3.DatabaseError as e:
        log_error(f"Cannot open data: {e}")
        copies = sorted((data_dir() / "backups").glob("auto-*.nampan"))
        if isinstance(e, sqlite3.OperationalError) or not copies:
            QMessageBox.critical(None, APP_NAME, t("The data file cannot be opened: {n}", n=path) + f"\n\n{e}")
            return None
        if QMessageBox.question(None, APP_NAME, t("The data file is damaged. Use the automatic backup from {n}?",
                                                  n=copies[-1].stem[5:])) != QMessageBox.Yes:
            return None
        stamp = time.strftime("%Y%m%d-%H%M%S")
        os.replace(path, path.with_name(f"nampan-damaged-{stamp}.db"))
        journal = path.with_name(path.name + "-journal")
        if journal.exists():  # belongs to the damaged file, not to the backup
            os.replace(journal, path.with_name(f"nampan-damaged-{stamp}.db-journal"))
        shutil.copyfile(copies[-1], path)
        return Store(path)


def daily_backup(store):
    try:
        store.auto_backup()
    except (OSError, sqlite3.Error) as e:
        log_error(f"Automatic backup failed: {e}")


def make_qt():
    QApplication.setStyle("Fusion")
    q = QApplication.instance() or QApplication(sys.argv[:1])
    q.setApplicationName(APP_NAME)
    f = QFont("Segoe UI")
    f.setPixelSize(14)
    q.setFont(f)
    q.styleHints().setColorScheme(Qt.ColorScheme.Light)
    q.setStyleSheet(theme.QSS)
    q.setWindowIcon(app_icon())
    return q


def main():
    if sys.argv[1:2] == ["--selftest"] and len(sys.argv) == 3:
        from .selftest import run
        return run(sys.argv[2])
    sys.excepthook = on_crash
    ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(APP_ID)
    q = make_qt()
    # Two copies of the app must never work on the same data. The installer also checks this name.
    k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    mutex = k32.CreateMutexW(None, False, APP_ID + "-running")
    if mutex and ctypes.get_last_error() == 183:
        QMessageBox.information(None, APP_NAME, "Nampan POS sudah terbuka. / Nampan POS is already open.")
        return 0
    store = open_store()
    if not store:
        return 1
    i18n.set_language(store.get("language"))
    daily_backup(store)
    app = App(store)
    win = MainWindow(app)
    hourly = QTimer(win, interval=3_600_000)  # for a PC where the app is never closed
    hourly.timeout.connect(lambda: daily_backup(store))
    hourly.start()
    win.showMaximized()
    if store.get("setup_done") != "1":
        def welcome():
            WelcomeDialog(app).run()
            win.build("sell")
        QTimer.singleShot(0, win, welcome)
    code = q.exec()
    store.close()
    return code
