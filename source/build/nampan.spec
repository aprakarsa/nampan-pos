# PyInstaller recipe. WORK is the folder that prepare.py filled.
import os
from pathlib import Path

src = Path(SPECPATH).parent
work = Path(os.environ["WORK"])
a = Analysis(
    [str(src / "main.py")], pathex=[str(src)],
    datas=[(str(src / "nampan" / "assets"), "nampan/assets")],
    hiddenimports=["xlsxwriter", "PySide6.QtPrintSupport"],
    excludes=["tkinter", "PIL", "numpy", "unittest", "pydoc", "PySide6.QtQml", "PySide6.QtQuick", "PySide6.QtNetwork",
              "PySide6.QtOpenGL", "PySide6.QtOpenGLWidgets", "PySide6.QtTest", "PySide6.QtSql", "PySide6.QtDBus"])
# Big Qt parts this app never loads.
drop = ("opengl32sw", "qt6quick", "qt6qml", "qt6network", "qt6pdf", "qt6virtualkeyboard", "qt6opengl", "/translations/",
        "/tls/", "/networkinformation/", "/platforminputcontexts/", "qdirect2d", "qminimal", "qoffscreen")
keep = lambda n: not any(d in ("/" + n[0].replace("\\", "/").lower()) for d in drop)
a.binaries = [b for b in a.binaries if keep(b)]
a.datas = [d for d in a.datas if keep(d)]
exe = EXE(PYZ(a.pure), a.scripts, [], exclude_binaries=True, name="NampanPOS", console=False, upx=False,
          icon=str(work / "nampan.ico"), version=str(work / "version.txt"))
COLLECT(exe, a.binaries, a.datas, name="NampanPOS", upx=False)
