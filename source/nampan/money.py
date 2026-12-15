"""Money maths. Every amount is an int in 1/100 of the currency unit, so there is no
floating-point drift. Rates are ints in 1/100 of a percent (10% == 1000)."""
from dataclasses import dataclass

# code: (symbol, decimals, thousands separator, decimal separator)
CURRENCIES = {
    "IDR": ("Rp ", 0, ".", ","),
    "USD": ("$", 2, ",", "."),
    "SGD": ("S$", 2, ",", "."),
    "MYR": ("RM ", 2, ",", "."),
    "AUD": ("A$", 2, ",", "."),
    "EUR": ("€", 2, ".", ","),
    "GBP": ("£", 2, ",", "."),
    "PHP": ("₱", 2, ",", "."),
    "THB": ("฿", 2, ",", "."),
    "VND": ("₫", 0, ".", ","),
    "INR": ("₹", 2, ",", "."),
    "JPY": ("¥", 0, ",", "."),
}
# Notes customers usually hand over, used for the quick cash buttons (in currency units).
NOTES = {
    "IDR": [1000, 2000, 5000, 10000, 20000, 50000, 100000],
    "VND": [10000, 20000, 50000, 100000, 200000, 500000],
    "JPY": [100, 500, 1000, 5000, 10000],
    "PHP": [20, 50, 100, 200, 500, 1000],
    "THB": [20, 50, 100, 500, 1000],
    "INR": [10, 20, 50, 100, 200, 500],
}
DEFAULT_NOTES = [1, 5, 10, 20, 50, 100]
MAX_AMOUNT = 999_999_999_99


def div_round(a: int, b: int) -> int:
    """Integer division, halves away from zero."""
    return (a + b // 2) // b if a >= 0 else -((-a + b // 2) // b)


def to_multiple(amount: int, step: int) -> int:
    return div_round(amount, step) * step if step > 1 else amount


def fmt(amount: int, code: str = "IDR", symbol: bool = True) -> str:
    sym, dec, th, dp = CURRENCIES[code]
    sign = "-" if amount < 0 else ""
    a = abs(amount)
    if dec:
        body = f"{a // 100:,}".replace(",", th) + dp + f"{a % 100:02d}"
    else:
        body = f"{div_round(a, 100):,}".replace(",", th)
    return f"{sign}{sym if symbol else ''}{body}"


def parse(text: str, code: str = "IDR"):
    """Text typed by a person -> amount, or None when it is not a valid amount."""
    sym, dec, th, dp = CURRENCIES[code]
    s = text.replace(sym.strip(), "").replace(" ", "").replace(" ", "")
    if not dec:
        s = s.replace(".", "").replace(",", "")
        if not (s.isascii() and s.isdigit()):
            return None
        v = int(s) * 100
    else:
        s = s.replace(th, "")
        whole, _, frac = s.partition(dp)
        whole = whole or ("0" if frac else "")
        if not (whole.isascii() and whole.isdigit()) or len(frac) > 2 or (frac and not (frac.isascii() and frac.isdigit())):
            return None
        v = int(whole) * 100 + int((frac + "00")[:2])
    return v if v <= MAX_AMOUNT else None


def parse_rate(text: str):
    """'10', '2.5' or '2,5' -> 1000 / 250. None when invalid or outside 0-100."""
    s = text.strip().rstrip("%").strip().replace(",", ".")
    if s == "":
        return 0
    whole, _, frac = s.partition(".")
    whole = whole or "0"
    if not (whole.isascii() and whole.isdigit()) or len(frac) > 2 or (frac and not (frac.isascii() and frac.isdigit())):
        return None
    v = int(whole) * 100 + int((frac + "00")[:2])
    return v if v <= 10000 else None


def fmt_rate(bp: int, dp: str = ".") -> str:
    s = f"{bp // 100}.{bp % 100:02d}".rstrip("0").rstrip(".")
    return s.replace(".", dp)


@dataclass(frozen=True)
class Totals:
    subtotal: int = 0
    discount: int = 0
    service: int = 0
    tax: int = 0
    rounding: int = 0
    total: int = 0


def compute(lines, disc_type="", disc_val=0, service_bp=0, tax_bp=0, round_to=0, code="IDR") -> Totals:
    """lines: iterable of (price, qty). Discount first, then service, then tax on both."""
    q = 1 if CURRENCIES[code][1] else 100

    def pct(amount, bp):
        return to_multiple(div_round(amount * bp, 10000), q)

    subtotal = sum(p * n for p, n in lines)
    if disc_type == "percent":
        discount = min(pct(subtotal, disc_val), subtotal)
    elif disc_type == "amount":
        discount = min(disc_val, subtotal)
    else:
        discount = 0
    base = subtotal - discount
    service = pct(base, service_bp)
    tax = pct(base + service, tax_bp)
    gross = base + service + tax
    total = to_multiple(gross, round_to) if round_to else gross
    return Totals(subtotal, discount, service, tax, total - gross, total)


def quick_cash(total: int, code: str = "IDR", limit: int = 4):
    """Exact amount first, then the round amounts a customer is likely to hand over."""
    out = [total]
    for n in NOTES.get(code, DEFAULT_NOTES):
        up = -(-total // (n * 100)) * n * 100
        if up not in out:
            out.append(up)
    out = sorted(out)
    return out if len(out) <= limit else out[:1] + out[-(limit - 1):]
