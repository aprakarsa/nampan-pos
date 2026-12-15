"""Makes the icon and the Windows version details. Usage: prepare.py <work folder>"""
import io
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from PIL import Image  # noqa: E402
from PySide6.QtCore import QBuffer  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from nampan import APP_NAME, VERSION  # noqa: E402
from nampan.icons import app_pixmap  # noqa: E402

work = Path(sys.argv[1])
work.mkdir(parents=True, exist_ok=True)
q = QApplication([])


def image(size):
    b = QBuffer()
    b.open(QBuffer.ReadWrite)
    app_pixmap(size).save(b, "PNG")
    return Image.open(io.BytesIO(bytes(b.data()))).convert("RGBA")


sizes = (16, 20, 24, 32, 40, 48, 64, 128, 256)
ims = [image(s) for s in sizes]
ims[-1].save(work / "nampan.ico", sizes=[(s, s) for s in sizes], append_images=ims[:-1])
v = tuple(int(x) for x in VERSION.split(".")) + (0,)
(work / "version.txt").write_text(f"""VSVersionInfo(
 ffi=FixedFileInfo(filevers={v}, prodvers={v}, mask=0x3f, flags=0, OS=0x40004, fileType=1, subtype=0, date=(0,0)),
 kids=[StringFileInfo([StringTable('040904B0', [
  StringStruct('FileDescription','{APP_NAME}'), StringStruct('ProductName','{APP_NAME}'),
  StringStruct('FileVersion','{VERSION}'), StringStruct('ProductVersion','{VERSION}'),
  StringStruct('OriginalFilename','NampanPOS.exe'), StringStruct('InternalName','NampanPOS')])]),
 VarFileInfo([VarStruct('Translation', [1033, 1200])])])
""", encoding="utf-8")
print("ready")
