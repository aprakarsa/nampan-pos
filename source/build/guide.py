"""Indonesian user guide. Usage: guide.py <folder with tests/shots.py pictures> <output.pdf>"""
import sys
from pathlib import Path

from PIL import Image
from reportlab.lib.colors import HexColor, white
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.lib.utils import ImageReader
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (BaseDocTemplate, Flowable, Frame, KeepTogether, NextPageTemplate, PageBreak, PageTemplate, Paragraph,
                                Spacer, Table, TableStyle)

shots, out = Path(sys.argv[1]), sys.argv[2]
PINE, DARK, GOLD, INK, MUTED, SOFT, LINE = map(HexColor, ("#0E5A46", "#0A3F32", "#F5B031", "#15241D", "#56665D", "#E9EFE9", "#CFDAD2"))
for n, f in (("B", "segoeui"), ("BB", "segoeuib"), ("BS", "seguisb"), ("BI", "segoeuii")):
    pdfmetrics.registerFont(TTFont(n, f"C:/Windows/Fonts/{f}.ttf"))
pdfmetrics.registerFontFamily("B", normal="B", bold="BB", italic="BI", boldItalic="BB")
W, H = A4
M = 20 * mm
TW = W - 2 * M


def st(name, font="B", size=10.2, lead=None, **k):
    return ParagraphStyle(name, fontName=font, fontSize=size, leading=lead or size * 1.5, textColor=k.pop("color", INK), alignment=TA_LEFT, **k)


BODY = st("body", spaceAfter=5)
H1 = st("h1", "BS", 19, 24, color=PINE, spaceAfter=6)
H2 = st("h2", "BS", 12.5, 17, spaceBefore=8, spaceAfter=3)
SMALL = st("small", size=8.8, lead=12.5, color=MUTED, spaceAfter=6)
CELL = st("cell", size=9.4, lead=13.4)
CELLB = st("cellb", "BS", 9.4, 13.4)
HEAD = st("head", "BS", 9.2, 13, color=white)


def P(t, s=BODY):
    return Paragraph(t, s)


class Pic(Flowable):
    """Screen picture with a thin frame and optional numbered markers at (x, y) fractions from the top left."""

    def __init__(self, name, width=TW, marks=(), crop=None):
        super().__init__()
        im = Image.open(shots / f"{name}.png").convert("RGB")
        if crop:
            a, b, c, d = crop
            im = im.crop((int(a * im.width), int(b * im.height), int(c * im.width), int(d * im.height)))
        self.img = ImageReader(im)
        iw, ih = self.img.getSize()
        self.width, self.height, self.marks = width, width * ih / iw, marks

    def wrap(self, *_):
        return self.width, self.height + 6

    def draw(self):
        c = self.canv
        c.saveState()
        p = c.beginPath()
        p.roundRect(0, 6, self.width, self.height, 5)
        c.clipPath(p, stroke=0)
        c.drawImage(self.img, 0, 6, self.width, self.height)
        c.restoreState()
        c.setStrokeColor(LINE)
        c.roundRect(0, 6, self.width, self.height, 5)
        for n, (x, y) in enumerate(self.marks, 1):
            X, Y = x * self.width, 6 + (1 - y) * self.height
            c.setFillColor(GOLD)
            c.setStrokeColor(INK)
            c.circle(X, Y, 8, fill=1)
            c.setFillColor(INK)
            c.setFont("BB", 9.5)
            c.drawCentredString(X, Y - 3.4, str(n))


class Section(Flowable):
    """Section heading, also used for the PDF outline."""

    def __init__(self, num, text):
        super().__init__()
        self.num, self.text = num, text

    def wrap(self, w, h):
        self.w = w
        return w, 34

    def draw(self):
        c = self.canv
        key = f"s{self.num}"
        c.bookmarkPage(key)
        c.addOutlineEntry(f"{self.num}. {self.text}", key, 0)
        c.setFillColor(PINE)
        c.roundRect(0, 9, 22, 22, 5, stroke=0, fill=1)
        c.setFillColor(white)
        c.setFont("BB", 12)
        c.drawCentredString(11, 15.6, str(self.num))
        c.setFillColor(PINE)
        c.setFont("BS", 17)
        c.drawString(31, 14, self.text)


def steps(*items):
    rows = [[P(f"<b>{n}</b>", st("n", "BB", 10, 14, color=PINE)), P(t, CELL)] for n, t in enumerate(items, 1)]
    t = Table(rows, colWidths=[8 * mm, None])
    t.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"), ("LEFTPADDING", (0, 0), (-1, -1), 0), ("RIGHTPADDING", (0, 0), (-1, -1), 0),
                           ("TOPPADDING", (0, 0), (-1, -1), 1.5), ("BOTTOMPADDING", (0, 0), (-1, -1), 2.5)]))
    return t


def table(head, rows, widths):
    t = Table([[P(x, HEAD) for x in head]] + [[P(r[0], CELLB)] + [P(x, CELL) for x in r[1:]] for r in rows], colWidths=widths, repeatRows=1)
    t.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, 0), PINE), ("VALIGN", (0, 0), (-1, -1), "TOP"), ("LINEBELOW", (0, 1), (-1, -1), 0.5, LINE),
                           ("TOPPADDING", (0, 0), (-1, -1), 4), ("BOTTOMPADDING", (0, 0), (-1, -1), 5), ("LEFTPADDING", (0, 0), (-1, -1), 7)]))
    return t


def note(text):
    t = Table([[P(text, CELL)]], colWidths=[TW])
    t.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), HexColor("#FEF4DD")), ("ROUNDEDCORNERS", [5] * 4), ("LEFTPADDING", (0, 0), (-1, -1), 10),
                           ("RIGHTPADDING", (0, 0), (-1, -1), 10), ("TOPPADDING", (0, 0), (-1, -1), 7), ("BOTTOMPADDING", (0, 0), (-1, -1), 8)]))
    return KeepTogether([Spacer(1, 4), t, Spacer(1, 6)])


def side(pic, pic_w, *content, crop=None):
    """Picture on the right, text on the left."""
    t = Table([[list(content), Pic(pic, pic_w, crop=crop)]], colWidths=[TW - pic_w - 6 * mm, pic_w + 6 * mm])
    t.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"), ("LEFTPADDING", (0, 0), (0, 0), 0), ("RIGHTPADDING", (0, 0), (-1, -1), 0),
                           ("LEFTPADDING", (1, 0), (1, 0), 6 * mm), ("TOPPADDING", (0, 0), (-1, -1), 0), ("BOTTOMPADDING", (0, 0), (-1, -1), 0)]))
    return t


def cover(c, _):
    c.setFillColor(DARK)
    c.rect(0, H - 92 * mm, W, 92 * mm, stroke=0, fill=1)
    c.setFillColor(white)
    c.setFont("BB", 36)
    c.drawString(M, H - 41 * mm, "Nampan POS")
    c.setFont("B", 14)
    c.setFillColor(HexColor("#CFE2DA"))
    c.drawString(M, H - 51 * mm, "Panduan penggunaan aplikasi kasir untuk kafe dan restoran kecil")
    c.setFont("B", 9.5)
    c.drawString(M, H - 59 * mm, "Versi 1.0.0 · Windows 10 (versi 1809 ke atas) dan Windows 11, 64-bit")
    p = c.beginPath()
    n, y = 34, H - 92 * mm
    p.moveTo(0, y - 1)
    for k in range(n):
        p.lineTo((k + 0.5) * W / n, y + 9)
        p.lineTo((k + 1) * W / n, y - 1)
    p.close()
    c.setFillColor(white)
    c.drawPath(p, stroke=0, fill=1)


def page(c, d):
    c.setFont("B", 8.5)
    c.setFillColor(MUTED)
    c.drawString(M, 11 * mm, "Panduan Nampan POS")
    c.drawRightString(W - M, 11 * mm, str(d.page))


S = [NextPageTemplate("page"),
     P("Nampan POS adalah aplikasi kasir yang berjalan langsung di PC Windows, tanpa internet dan tanpa biaya bulanan. Anda mencatat "
       "pesanan, menerima pembayaran, mencetak struk, mengatur menu, dan melihat laporan penjualan di satu aplikasi. Semua data "
       "tersimpan di PC Anda.", st("lead", size=11.2, lead=17, spaceAfter=8)),
     Pic("05_sell_discount", 132 * mm), Spacer(1, 4),
     table(["Bagian", "Kegunaan"], [
         ["Kasir", "Membuat pesanan, memberi diskon, dan menerima pembayaran."],
         ["Tertunda", "Menyimpan pesanan meja yang belum dibayar."],
         ["Penjualan", "Melihat transaksi, mencetak ulang struk, dan membatalkan penjualan."],
         ["Menu", "Menambah, mengubah, dan menghapus item, harga, serta kategori."],
         ["Laporan", "Melihat total penjualan dan item terlaris, lalu menyimpannya ke Excel."],
         ["Pengaturan", "Mengatur data toko, pajak, printer, PIN, dan cadangan data."]], [32 * mm, None]),
     PageBreak(),

     Section(1, "Memasang aplikasi"),
     steps("Salin file <b>NampanPOS-Setup-1.0.0.exe</b> ke PC kasir, lalu klik dua kali.",
           "Jika muncul layar biru dari Windows, klik <b>More info</b> (Info selengkapnya), lalu <b>Run anyway</b> (Tetap jalankan). "
           "Peringatan ini muncul karena aplikasi belum memiliki sertifikat penerbit berbayar.",
           "Klik <b>Next</b>. Biarkan pilihan <b>Create a desktop shortcut</b> tercentang, lalu klik <b>Install</b>.",
           "Klik <b>Finish</b>. Aplikasi langsung terbuka. Berikutnya, buka dari ikon <b>Nampan POS</b> di desktop."),
     P("Pemasangan tidak memerlukan Python, internet, atau akun administrator. Aplikasi dipasang untuk akun Windows yang sedang dipakai.", SMALL),
     Spacer(1, 4),
     Section(2, "Saat pertama dibuka"),
     side("00_welcome", 92 * mm,
          steps("Pilih <b>Bahasa Indonesia</b> atau English.", "Isi nama toko. Nama ini tampil di struk.",
                "Biarkan <b>Mulai dengan contoh menu</b> tercentang jika ingin mencoba dulu. Contoh menu bisa diubah atau dihapus.",
                "Tekan <b>Mulai</b>."), crop=(0.27, 0.20, 0.73, 0.78)),
     Spacer(1, 10),
     Section(3, "Mengatur toko"),
     P("Buka <b>Pengaturan</b> di kiri bawah, isi bagian berikut, lalu tekan <b>Simpan perubahan</b>."),
     table(["Bagian", "Yang diisi"], [
         ["Toko", "Nama, alamat, telepon, dan pesan di bawah struk."],
         ["Harga dan pajak", "Mata uang, biaya servis, pajak, dan pembulatan total (misalnya ke Rp 100). Isi 0 jika tidak dipakai. "
                             "Servis dihitung setelah diskon, lalu pajak dihitung dari jumlah setelah servis."],
         ["Printer struk", "Pilih printer dan ukuran kertas: thermal 80 mm, thermal 58 mm, atau A4. Tekan <b>Cetak tes</b> untuk mencoba. "
                           "Printer harus sudah terpasang di Windows."],
         ["Cetak otomatis", "Centang jika struk harus selalu dicetak setelah pembayaran."]], [38 * mm, None]),
     PageBreak(),

     Section(4, "Mengisi menu"),
     Pic("13_menu", TW), Spacer(1, 2),
     P("Menambah item", H2),
     steps("Buka <b>Menu</b>, lalu tekan <b>Tambah item</b>.", "Isi nama, harga, dan kategori.",
           "Tekan <b>Simpan</b>, atau <b>Simpan &amp; tambah lagi</b> untuk mengisi beberapa item berturut-turut."),
     P("Mengubah, menghapus, dan menandai habis", H2),
     table(["Tujuan", "Caranya"], [
         ["Mengubah nama atau harga", "Tekan ikon pensil di baris item, ubah, lalu simpan."],
         ["Menghapus item", "Tekan ikon tempat sampah. Penjualan lama dan laporan tetap tersimpan."],
         ["Stok habis", "Matikan tombol <b>Tersedia</b>. Di layar Kasir, item tampil abu-abu dan tidak bisa dipilih."],
         ["Mengatur kategori", "Tekan <b>Kategori</b> untuk menambah, mengganti nama atau warna, menghapus, dan mengubah urutannya."]], [50 * mm, None]),
     P("Perubahan harga hanya berlaku untuk item yang dipilih setelahnya. Item yang sudah ada di pesanan tetap memakai harga lama.", SMALL),
     PageBreak(),

     Section(5, "Melayani pesanan"),
     Pic("05_sell_discount", 160 * mm, ((0.52, 0.128), (0.345, 0.20), (0.725, 0.05), (0.80, 0.19), (0.725, 0.855), (0.725, 0.94))), Spacer(1, 2),
     steps("Pilih kategori atau ketik nama item di kotak pencarian.",
           "Sentuh item untuk menambahkannya. Angka kuning menunjukkan jumlah yang sudah dipesan.",
           "Pilih <b>Makan di sini</b> dan isi nomor meja, atau pilih <b>Bawa pulang</b> dan isi nama pelanggan.",
           "Gunakan tombol − dan + untuk mengubah jumlah. Sentuh nama item untuk menulis catatan, misalnya “sedikit gula”.",
           "Tekan <b>Diskon</b> untuk memberi potongan dalam persen atau rupiah, atau <b>Tunda</b> jika pelanggan belum membayar. "
           "Tombol <b>···</b> berisi cetak tagihan, cetak tiket dapur, dan kosongkan pesanan.",
           "Tekan <b>Bayar</b>."),
     Spacer(1, 4),
     KeepTogether([P("Menerima pembayaran", H2),
                   side("06_pay_cash", 80 * mm,
                        P("<b>Tunai:</b> tekan <b>Uang pas</b>, pilih nominal, atau ketik uang yang diterima. Kembalian dihitung otomatis."),
                        P("<b>Kartu atau QRIS:</b> selesaikan dulu pembayaran di mesin EDC atau aplikasi QRIS Anda."),
                        P("Tekan <b>Konfirmasi pembayaran</b>. Setelah itu Anda bisa mencetak struk, menyimpan PDF, atau mencetak tiket dapur."), crop=(0.18, 0.06, 0.82, 0.94))]),
     note("<b>Penting:</b> Nampan POS hanya mencatat pembayaran kartu dan QRIS. Aplikasi tidak terhubung ke bank, jadi pastikan uang sudah "
          "masuk sebelum menekan Konfirmasi."),
     PageBreak(),

     Section(6, "Pesanan tertunda"),
     P("Gunakan ini untuk meja yang makan dulu dan membayar belakangan."),
     Pic("10_held", TW, crop=(0, 0, 1, 0.37)), Spacer(1, 2),
     steps("Di layar Kasir, tekan <b>Tunda</b>. Pesanan pindah ke <b>Tertunda</b>.",
           "Saat pelanggan menambah pesanan atau ingin membayar, buka <b>Tertunda</b> dan tekan <b>Buka</b> pada mejanya.",
           "Tambahkan item lalu tekan <b>Tunda</b> lagi, atau tekan <b>Bayar</b>."),
     P("Jika Anda membuka pesanan lain saat masih ada pesanan di layar, pesanan di layar ditunda otomatis sehingga tidak hilang.", SMALL),
     Section(7, "Penjualan: cetak ulang dan pembatalan"),
     Pic("11b_sales_void", 150 * mm), Spacer(1, 2),
     steps("Buka <b>Penjualan</b>, pilih hari atau tanggal, lalu pilih transaksi. Struknya tampil di kanan.",
           "Tekan <b>Cetak</b> untuk mencetak ulang, atau <b>PDF</b> untuk menyimpan struk.",
           "Jika transaksi salah, tekan <b>Batalkan penjualan</b> dan tulis alasannya. Penjualan itu tidak lagi dihitung di laporan, "
           "tetapi tetap terlihat di daftar dengan tanda BATAL. Pembatalan tidak bisa diurungkan."),
     PageBreak(),

     Section(8, "Laporan"),
     Pic("18_reports_month", 158 * mm), Spacer(1, 2),
     P("Pilih <b>Hari ini</b>, <b>Kemarin</b>, <b>7 hari</b>, <b>Bulan ini</b>, atau <b>Pilih tanggal</b>. Laporan menampilkan total penjualan, "
       "jumlah pesanan, grafik, item terlaris, dan rincian per jenis pembayaran, diskon, servis, serta pajak. Arahkan mouse ke batang grafik "
       "untuk melihat angkanya."),
     P("Tekan <b>Simpan ke Excel</b> untuk membuat file berisi ringkasan, semua transaksi, dan penjualan per item pada periode itu."),
     Spacer(1, 4),
     Section(9, "PIN pemilik"),
     side("22_code", 92 * mm,
          P("PIN membatasi akses ke Menu, Laporan, Pengaturan, dan pembatalan penjualan. Kasir tetap bisa berjualan tanpa PIN."),
          steps("Buka <b>Pengaturan</b>, lalu tekan <b>Buat PIN</b>.", "Isi 4 sampai 6 angka, dua kali.",
                "Catat <b>kode pemulihan</b> 8 angka dan simpan di tempat aman."), crop=(0.27, 0.28, 0.73, 0.73)),
     Spacer(1, 4),
     P("Lupa PIN? Tekan <b>Lupa PIN</b> di layar PIN, masukkan kode pemulihan, lalu buat PIN baru. Tanpa kode itu, PIN tidak bisa dihapus."),
     P("PIN mencegah staf membuka layar pemilik di aplikasi. Untuk melindungi file data di PC, gunakan juga kata sandi Windows.", SMALL),
     PageBreak(),

     Section(10, "Cadangan data dan pindah PC"),
     P("Aplikasi menyimpan salinan harian di PC yang sama selama 14 hari. Salinan itu ikut hilang jika PC rusak, jadi simpan juga cadangan ke "
       "flashdisk setiap minggu."),
     table(["Tujuan", "Caranya"], [
         ["Membuat cadangan", "<b>Pengaturan</b> &gt; <b>Simpan cadangan</b>, lalu pilih flashdisk."],
         ["Memulihkan data", "<b>Pengaturan</b> &gt; <b>Pulihkan cadangan</b>, lalu pilih file .nampan. Isi cadangan menggantikan semua data "
                             "di aplikasi, termasuk PIN. Data sebelumnya disalin dulu secara otomatis."],
         ["Pindah ke PC baru", "Simpan cadangan di PC lama, pasang aplikasi di PC baru, lalu pulihkan cadangan itu."],
         ["Memasang versi baru", "Tutup aplikasi, lalu jalankan file Setup yang baru. Data Anda tetap ada."],
         ["Menghapus aplikasi", "Buka Settings Windows &gt; Apps &gt; Nampan POS &gt; Uninstall. Data penjualan tidak ikut terhapus dan "
                                "tersimpan di folder %LOCALAPPDATA%\\NampanPOS."]], [42 * mm, None]),
     Spacer(1, 10),
     Section(11, "Tombol cepat dan solusi masalah"),
     table(["Tombol", "Fungsi"], [["F2", "Mencari item. Tekan Enter untuk menambahkan hasil pertama."], ["F4", "Menunda pesanan."], ["F8", "Membuka pembayaran."],
                                  ["F11", "Layar penuh."]], [42 * mm, None]),
     Spacer(1, 10),
     table(["Masalah", "Solusi"], [
         ["Struk tidak tercetak", "Pastikan printer menyala dan bisa mencetak dari Windows. Di Pengaturan, pilih printer dan ukuran kertas yang benar, lalu tekan Cetak tes."],
         ["Struk terpotong atau terlalu kecil", "Samakan ukuran kertas di Pengaturan dengan kertas di printer (58 mm atau 80 mm). Periksa juga ukuran kertas di pengaturan printer Windows."],
         ["“Nampan POS sudah terbuka”", "Aplikasi masih berjalan. Cari di taskbar Windows. Hanya satu aplikasi yang bisa dibuka dalam satu waktu."],
         ["File Excel tidak bisa disimpan", "Tutup file itu di Excel, lalu simpan lagi."],
         ["Listrik padam saat melayani", "Buka lagi aplikasinya. Pesanan terakhir di layar biasanya kembali, dan penjualan yang sudah dibayar tetap tersimpan."],
         ["Bahasa salah", "Pengaturan &gt; Bahasa (Settings &gt; Language), lalu simpan."]], [52 * mm, None]),
     Spacer(1, 8),
     P("Versi ini untuk satu PC kasir. Data tidak dibagikan ke PC lain, dan aplikasi belum menghitung stok bahan.", SMALL)]

doc = BaseDocTemplate(out, pagesize=A4, title="Panduan Nampan POS", author="Nampan POS", subject="Panduan penggunaan aplikasi kasir", lang="id-ID")
doc.addPageTemplates([
    PageTemplate("cover", [Frame(M, 14 * mm, TW, H - 92 * mm - 20 * mm, 0, 0, 0, 0)], onPage=cover),
    PageTemplate("page", [Frame(M, 17 * mm, TW, H - 34 * mm, 0, 0, 0, 0)], onPage=page)])
doc.build(S)
