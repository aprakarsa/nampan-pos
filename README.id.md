# Nampan POS

[English](README.md) · **Bahasa Indonesia**

Aplikasi kasir sederhana untuk kafe dan restoran kecil. Aplikasi berjalan di PC Windows tanpa internet dan tanpa biaya bulanan. Anda mencatat pesanan, menerima pembayaran, mencetak struk, mengatur menu, dan melihat laporan penjualan di satu aplikasi. Semua data tersimpan di PC Anda.

### [⬇ Unduh untuk Windows](https://github.com/aprakarsa/nampan-pos/raw/main/download/NampanPOS-Setup-1.0.0.exe) (22 MB)

Panduan bergambar untuk dicetak: [Panduan-Nampan-POS.pdf](docs/Panduan-Nampan-POS.pdf)

![Layar Kasir dengan pesanan meja 5](docs/images/id/sell.png)

## Kegunaan

| Bagian | Kegunaan |
|---|---|
| **Kasir** | Membuat pesanan, memberi diskon, dan menerima pembayaran. |
| **Tertunda** | Menyimpan pesanan meja yang belum dibayar. |
| **Penjualan** | Melihat transaksi, mencetak ulang struk, dan membatalkan penjualan. |
| **Menu** | Menambah, mengubah, dan menghapus item, harga, serta kategori. |
| **Laporan** | Melihat total penjualan dan item terlaris, lalu menyimpannya ke Excel. |
| **Pengaturan** | Mengatur data toko, pajak, printer, PIN, dan cadangan data. |

Aplikasi tersedia dalam Bahasa Indonesia dan Inggris. Mata uang awalnya Rupiah dan bisa diubah di Pengaturan.

## Kebutuhan sistem

| | Yang diperlukan |
|---|---|
| **Windows** | Windows 11, atau Windows 10 versi 1809 ke atas, 64-bit |
| **Memori** | Aplikasi memakai sekitar 100 MB. PC yang lancar menjalankan Windows sudah cukup. |
| **Ruang disk** | Sekitar 100 MB, ditambah sedikit untuk data penjualan |
| **Layar** | Minimal 1024 × 600. Lebih nyaman dengan 1366 × 768 atau lebih. Bisa memakai mouse atau layar sentuh. |
| **Printer struk** | Opsional. Printer apa pun yang sudah terpasang di Windows: thermal 58 mm, thermal 80 mm, atau A4. |
| **Internet** | Hanya untuk mengunduh aplikasi |

Anda **tidak** memerlukan Python, akun administrator, atau program lain.

Agar berjalan lancar:

- Pasang driver printer di Windows terlebih dahulu, lalu samakan ukuran kertasnya dengan kertas yang dipakai.
- Gunakan satu PC kasir. Data tidak dibagikan ke PC lain.
- Simpan cadangan ke flashdisk setiap minggu.

## Memasang aplikasi

1. [Unduh aplikasinya](https://github.com/aprakarsa/nampan-pos/raw/main/download/NampanPOS-Setup-1.0.0.exe). Jika browser memperingatkan bahwa file jarang diunduh, pilih **Keep** (Simpan).
2. Klik dua kali **NampanPOS-Setup-1.0.0.exe**.
3. Jika muncul layar biru dari Windows, klik **More info** (Info selengkapnya), lalu **Run anyway** (Tetap jalankan). Peringatan ini muncul karena aplikasi belum memiliki sertifikat penerbit berbayar.
4. Klik **Next**. Biarkan **Create a desktop shortcut** tercentang, lalu klik **Install**.
5. Klik **Finish**. Berikutnya, buka **Nampan POS** dari desktop.

<details>
<summary>Windows memblokir aplikasi dan tombol "Run anyway" tidak ada</summary>

Sebagian PC Windows 11 mengaktifkan **Smart App Control**, yang memblokir aplikasi tanpa sertifikat penerbit. PC kantor bisa memiliki aturan serupa. Gunakan PC tanpa pemblokiran itu, atau hubungi pengelola PC Anda.
</details>

<details>
<summary>Memeriksa apakah file unduhan utuh</summary>

Jalankan perintah ini di PowerShell dari folder tempat file berada:

```powershell
Get-FileHash .\NampanPOS-Setup-1.0.0.exe
```

Hasilnya harus `57C7F73288B85A9511C0770B4CC422C7FD3BE8E4E04A90D95BFB1B67403336DC`.
</details>

## Cara menggunakan

### 1. Saat pertama dibuka

<img src="docs/images/id/welcome.png" width="560" alt="Layar awal">

1. Pilih **Bahasa Indonesia** atau **English**.
2. Isi nama toko. Nama ini tampil di struk.
3. Biarkan **Mulai dengan contoh menu** tercentang jika ingin mencoba dulu. Contoh menu bisa diubah atau dihapus.
4. Tekan **Mulai**.

### 2. Mengatur toko

Buka **Pengaturan**, isi bagian berikut, lalu tekan **Simpan perubahan**.

| Bagian | Yang diisi |
|---|---|
| **Toko** | Nama, alamat, telepon, dan pesan di bawah struk |
| **Harga dan pajak** | Mata uang, biaya servis, pajak, dan pembulatan total. Isi 0 jika tidak dipakai. Servis dihitung setelah diskon, lalu pajak dihitung dari jumlah setelah servis. |
| **Printer struk** | Pilih printer dan ukuran kertas, lalu tekan **Cetak tes**. Struk juga bisa dicetak otomatis setiap kali pembayaran selesai. |

<img src="docs/images/id/settings.png" width="700" alt="Layar Pengaturan">

### 3. Mengisi menu

<img src="docs/images/id/menu.png" width="700" alt="Layar Menu">

| Tujuan | Caranya |
|---|---|
| Menambah item | Buka **Menu**, tekan **Tambah item**, isi nama, harga, dan kategori, lalu **Simpan**. Tekan **Simpan & tambah lagi** untuk mengisi beberapa item. |
| Mengubah nama atau harga | Tekan ikon pensil di baris item. |
| Menghapus item | Tekan ikon tempat sampah. Penjualan lama dan laporan tetap tersimpan. |
| Menandai stok habis | Matikan **Tersedia**. Di layar Kasir, item tampil abu-abu dan tidak bisa dipilih. |
| Mengatur kategori | Tekan **Kategori** untuk menambah, mengganti nama atau warna, menghapus, dan mengubah urutannya. |

Harga baru berlaku untuk item yang dipilih setelahnya. Item yang sudah ada di pesanan tetap memakai harga lama.

### 4. Melayani pesanan

1. Pilih kategori atau cari nama item.
2. Sentuh item untuk menambahkannya. Angka kuning menunjukkan jumlah yang sudah dipesan.
3. Pilih **Makan di sini** dan isi nomor meja, atau pilih **Bawa pulang** dan isi nama pelanggan.
4. Gunakan tombol **−** dan **+** untuk mengubah jumlah. Sentuh nama item untuk menulis catatan, misalnya "sedikit gula".
5. Tekan **Diskon** untuk memberi potongan dalam persen atau rupiah. Tombol **···** berisi cetak tagihan, cetak tiket dapur, dan kosongkan pesanan.
6. Tekan **Bayar**.

### 5. Menerima pembayaran

<img src="docs/images/id/payment.png" width="700" alt="Jendela pembayaran">

- **Tunai:** tekan **Uang pas**, pilih nominal, atau ketik uang yang diterima. Kembalian dihitung otomatis.
- **Kartu atau QRIS:** selesaikan dulu pembayaran di mesin EDC atau aplikasi QRIS Anda.
- Tekan **Konfirmasi pembayaran**. Setelah itu Anda bisa mencetak struk, menyimpan PDF, atau mencetak tiket dapur.

> [!IMPORTANT]
> Nampan POS hanya mencatat pembayaran kartu dan QRIS. Aplikasi tidak terhubung ke bank, jadi pastikan uang sudah masuk sebelum menekan Konfirmasi.

### 6. Menunda pesanan

Untuk meja yang makan dulu dan membayar belakangan, tekan **Tunda**. Saat pelanggan menambah pesanan atau ingin membayar, buka **Tertunda** dan tekan **Buka** pada mejanya.

<img src="docs/images/id/held.png" width="700" alt="Pesanan tertunda">

### 7. Mencetak ulang struk atau membatalkan penjualan

Buka **Penjualan**, pilih tanggal, lalu pilih transaksi. Tekan **Cetak** atau **PDF** untuk struknya.

Jika transaksi salah, tekan **Batalkan penjualan** dan tulis alasannya. Penjualan itu tidak lagi dihitung di laporan, tetapi tetap terlihat di daftar dengan tanda BATAL. Pembatalan tidak bisa diurungkan.

<img src="docs/images/id/sales.png" width="700" alt="Layar Penjualan">

### 8. Melihat laporan

Pilih **Hari ini**, **Kemarin**, **7 hari**, **Bulan ini**, atau **Pilih tanggal**. Tekan **Simpan ke Excel** untuk membuat file berisi ringkasan, semua transaksi, dan penjualan per item.

<img src="docs/images/id/reports.png" width="700" alt="Layar Laporan">

### 9. Melindungi layar pemilik dengan PIN

PIN membatasi akses ke Menu, Laporan, Pengaturan, dan pembatalan penjualan. Kasir tetap bisa berjualan tanpa PIN.

1. Buka **Pengaturan**, lalu tekan **Buat PIN**.
2. Isi 4 sampai 6 angka, dua kali.
3. Catat **kode pemulihan** 8 angka dan simpan di tempat aman. Kode hanya ditampilkan sekali.

Lupa PIN? Tekan **Lupa PIN** dan masukkan kode pemulihan. Tanpa kode itu, PIN tidak bisa dihapus. PIN hanya mengunci layar di dalam aplikasi, jadi gunakan juga kata sandi Windows untuk melindungi PC.

### 10. Cadangan data dan pindah PC

Aplikasi menyimpan salinan harian di PC yang sama selama 14 hari. Salinan itu ikut hilang jika PC rusak, jadi simpan juga cadangan ke flashdisk setiap minggu.

| Tujuan | Caranya |
|---|---|
| Membuat cadangan | **Pengaturan** → **Simpan cadangan**, lalu pilih flashdisk |
| Memulihkan data | **Pengaturan** → **Pulihkan cadangan**, lalu pilih file `.nampan`. Isinya menggantikan semua data di aplikasi, termasuk PIN. Data sebelumnya disalin dulu secara otomatis. |
| Pindah ke PC baru | Simpan cadangan di PC lama, pasang aplikasi di PC baru, lalu pulihkan cadangan itu |
| Memasang versi baru | Tutup aplikasi, lalu jalankan file Setup yang baru. Data Anda tetap ada. |
| Menghapus aplikasi | Settings Windows → Apps → Nampan POS → Uninstall. Data penjualan tetap ada di `%LOCALAPPDATA%\NampanPOS`. |

### Tombol cepat

| Tombol | Fungsi |
|---|---|
| **F2** | Mencari item. Enter menambahkan hasil pertama. |
| **F4** | Menunda pesanan |
| **F8** | Membuka pembayaran |
| **F11** | Layar penuh |

## Solusi masalah

| Masalah | Solusi |
|---|---|
| Struk tidak tercetak | Pastikan printer menyala dan bisa mencetak dari Windows. Di Pengaturan, pilih printer dan ukuran kertas yang benar, lalu tekan **Cetak tes**. |
| Struk terpotong atau terlalu kecil | Samakan ukuran kertas di Pengaturan dan di pengaturan printer Windows dengan kertas Anda (58 mm atau 80 mm). |
| "Nampan POS sudah terbuka" | Cari aplikasinya di taskbar Windows. Hanya satu aplikasi yang bisa dibuka dalam satu waktu. |
| File Excel tidak bisa disimpan | Tutup file itu di Excel, lalu simpan lagi. |
| Listrik padam saat melayani | Buka lagi aplikasinya. Pesanan terakhir di layar biasanya kembali, dan penjualan yang sudah dibayar tetap tersimpan. |

## Perlu diketahui

- Versi 1.0.0 baru diuji di Windows 11. Struk diperiksa dalam bentuk PDF, belum di printer struk fisik, jadi lakukan cetak tes sebelum mulai berjualan.
- Aplikasi ini untuk satu PC kasir dan belum menghitung stok bahan.

Informasi untuk pengembang ada di [README bahasa Inggris](README.md#for-developers).
