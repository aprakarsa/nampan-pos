# Nampan POS

**English** · [Bahasa Indonesia](README.id.md)

A simple cashier app for cafés and small restaurants. It runs on a Windows PC with no internet connection and no monthly fee. Take orders, accept payments, print receipts, manage your menu and see your sales in one place. All data stays on your PC.

### [⬇ Download for Windows](https://github.com/aprakarsa/nampan-pos/raw/main/download/NampanPOS-Setup-1.0.0.exe) (22 MB)

Printable guide with pictures (Indonesian): [Panduan-Nampan-POS.pdf](docs/Panduan-Nampan-POS.pdf)

![The Sell screen with an order for table 5](docs/images/en/sell.png)

## What it does

| Screen | What it is for |
|---|---|
| **Sell** | Create orders, give discounts and take payment. |
| **Held** | Keep table orders that have not been paid yet. |
| **Sales** | See past sales, reprint receipts and void a sale. |
| **Menu** | Add, edit and delete items, prices and categories. |
| **Reports** | See totals and best sellers, and save them to Excel. |
| **Settings** | Shop details, tax, printer, PIN and backups. |

The app is in English and Bahasa Indonesia. Rupiah is the default currency, and you can change it in Settings.

## Requirements

| | What you need |
|---|---|
| **Windows** | Windows 11, or Windows 10 version 1809 or later, 64-bit |
| **Memory** | The app uses about 100 MB. Any PC that runs Windows comfortably is enough. |
| **Disk space** | About 100 MB, plus a little for your sales data |
| **Screen** | 1024 × 600 or larger. 1366 × 768 or larger is more comfortable. Works with mouse or touch. |
| **Receipt printer** | Optional. Any printer that is already installed in Windows: 58 mm thermal, 80 mm thermal or A4. |
| **Internet** | Only to download the installer |

You do **not** need Python, an administrator account or any other program.

For the best results:

- Install your printer's Windows driver first, and set its paper size to match your paper roll.
- Use one cashier PC. Data is not shared between PCs.
- Copy a backup to a USB drive every week.

## Install

1. [Download the installer](https://github.com/aprakarsa/nampan-pos/raw/main/download/NampanPOS-Setup-1.0.0.exe). If the browser warns that the file is not commonly downloaded, choose **Keep**.
2. Double-click **NampanPOS-Setup-1.0.0.exe**.
3. If Windows shows a blue warning, click **More info**, then **Run anyway**. It appears because the app has no paid publisher certificate.
4. Click **Next**. Leave **Create a desktop shortcut** ticked, then click **Install**.
5. Click **Finish**. Next time, open **Nampan POS** from your desktop.

<details>
<summary>Windows blocks the app and there is no "Run anyway" button</summary>

Some Windows 11 PCs have **Smart App Control** turned on, which blocks apps that have no publisher certificate. Company PCs can have a similar rule. Use a PC without that block, or ask the person who manages the PC.
</details>

<details>
<summary>Check that your download is complete and unchanged</summary>

Run this in PowerShell from the folder with the installer:

```powershell
Get-FileHash .\NampanPOS-Setup-1.0.0.exe
```

The result should be `57C7F73288B85A9511C0770B4CC422C7FD3BE8E4E04A90D95BFB1B67403336DC`.
</details>

## How to use it

### 1. First start

<img src="docs/images/en/welcome.png" width="560" alt="Welcome screen">

1. Choose **English** or **Bahasa Indonesia**.
2. Type your shop name. It is printed on receipts.
3. Leave **Start with a sample menu** ticked if you want to try the app first. You can change or delete the sample items.
4. Press **Start**.

### 2. Set up your shop

Open **Settings**, fill in these parts, then press **Save changes**.

| Part | What to fill in |
|---|---|
| **Shop** | Name, address, phone and the message under the receipt |
| **Price and tax** | Currency, service charge, tax and rounding. Use 0 for anything you do not charge. Service is added after the discount, then tax is added on top. |
| **Receipt printer** | Choose the printer and paper size, then press **Print a test**. You can also print every receipt automatically. |

<img src="docs/images/en/settings.png" width="700" alt="Settings screen">

### 3. Fill your menu

<img src="docs/images/en/menu.png" width="700" alt="Menu screen">

| To do this | Do this |
|---|---|
| Add an item | Open **Menu**, press **Add item**, fill in the name, price and category, then **Save**. Use **Save and add another** to add several. |
| Change a name or price | Press the pencil next to the item. |
| Delete an item | Press the bin next to the item. Past sales and reports are kept. |
| Mark an item sold out | Turn off **Available**. It turns grey on the Sell screen and cannot be chosen. |
| Manage categories | Press **Categories** to add, rename, recolor, reorder or delete them. |

A new price applies to items you add after the change. Items already in an order keep the old price.

### 4. Take an order

1. Choose a category, or search by name.
2. Tap an item to add it. The yellow number shows how many are in the order.
3. Choose **Dine in** and type the table number, or **Takeaway** and type the customer's name.
4. Use **−** and **+** to change the quantity. Tap the item's name to add a note such as "less sugar".
5. Press **Discount** for a percentage or an amount off. The **···** button prints the bill or a kitchen ticket, or clears the order.
6. Press **Pay**.

### 5. Take payment

<img src="docs/images/en/payment.png" width="700" alt="Payment window">

- **Cash:** press **Exact**, choose an amount or type what you received. The change is worked out for you.
- **Card or QR:** finish the payment on your card machine or QR app first.
- Press **Confirm payment**. Then print the receipt, save it as a PDF or print a kitchen ticket.

> [!IMPORTANT]
> Nampan POS only records card and QR payments. It is not connected to a bank, so check that the money has arrived before you confirm.

### 6. Hold an order

For tables that eat first and pay later, press **Hold**. To add items or take payment, open **Held** and press **Open** on that table.

<img src="docs/images/en/held.png" width="700" alt="Held orders">

### 7. Reprint a receipt or void a sale

Open **Sales**, choose the dates and select a sale. Press **Print** or **PDF** for its receipt.

If the sale was a mistake, press **Void sale** and write the reason. It no longer counts in reports but stays in the list, marked VOID. A void cannot be undone.

<img src="docs/images/en/sales.png" width="700" alt="Sales screen">

### 8. See your reports

Choose **Today**, **Yesterday**, **7 days**, **This month** or your own dates. Press **Save to Excel** for a file with the summary, every sale and the sales per item.

<img src="docs/images/en/reports.png" width="700" alt="Reports screen">

### 9. Protect owner screens with a PIN

The PIN protects Menu, Reports, Settings and voiding a sale. Cashiers can still sell without it.

1. Open **Settings** and press **Set PIN**.
2. Type 4 to 6 digits, twice.
3. Write down the 8-digit **recovery code** and keep it somewhere safe. It is shown only once.

If you forget the PIN, press **Forgot PIN** and type the recovery code. Without that code the PIN cannot be removed. The PIN only locks screens inside the app, so also use a Windows password to protect the PC.

### 10. Back up, restore and move to a new PC

The app keeps a daily copy on the same PC for 14 days. Those copies are lost if the PC breaks, so save one to a USB drive every week.

| To do this | Do this |
|---|---|
| Back up | **Settings** → **Save backup**, then choose your USB drive |
| Restore | **Settings** → **Restore backup**, then choose the `.nampan` file. It replaces all data in the app, including the PIN. The current data is copied first. |
| Move to a new PC | Save a backup on the old PC, install the app on the new one, then restore the backup |
| Install a new version | Close the app, then run the new installer. Your data is kept. |
| Uninstall | Windows Settings → Apps → Nampan POS → Uninstall. Sales data stays in `%LOCALAPPDATA%\NampanPOS`. |

### Keyboard shortcuts

| Key | Action |
|---|---|
| **F2** | Search the menu. Enter adds the first match. |
| **F4** | Hold the order |
| **F8** | Pay |
| **F11** | Full screen |

## Troubleshooting

| Problem | What to do |
|---|---|
| The receipt does not print | Check that the printer is on and can print from Windows. In Settings, choose the right printer and paper size, then press **Print a test**. |
| The receipt is cut off or too small | Match the paper size in Settings and in the Windows printer settings to your paper (58 mm or 80 mm). |
| "Nampan POS is already open" | Look for it in the Windows taskbar. Only one copy can run at a time. |
| The Excel file cannot be saved | Close the file in Excel, then save again. |
| The power went out during an order | Open the app again. The order on screen usually comes back, and paid sales are kept. |

## Good to know

- Version 1.0.0 has been tested on Windows 11 only. Receipts were checked as PDF output, not on a physical receipt printer, so print a test before opening day.
- It works on one cashier PC and does not track ingredient stock.

## For developers

Built with Python 3.12, PySide6 (Qt) and SQLite. From PowerShell:

```powershell
git clone https://github.com/aprakarsa/nampan-pos.git
cd nampan-pos\source
py -3.12 -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python main.py
```

Run the tests:

```powershell
$env:PYTHONPATH = "."
.venv\Scripts\python -m pytest tests
```

To build the installer, install [Inno Setup 6](https://jrsoftware.org/isinfo.php) for your user, then run this in Git Bash from the `source` folder:

```sh
sh build/build.sh .venv/Scripts/python work out
```

| Folder | Contents |
|---|---|
| `source/nampan` | The app |
| `source/tests` | Automated tests and the screenshot script |
| `source/build` | Scripts for the installer and the PDF guide |
| `docs` | PDF guide and pictures |
| `download` | The Windows installer |

The app uses Qt and PySide6 (LGPL v3), Python (PSF), SQLite (public domain) and XlsxWriter (BSD). See [licenses.txt](source/build/licenses.txt).
