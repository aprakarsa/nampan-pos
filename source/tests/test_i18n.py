import ast
import string
from pathlib import Path

from nampan import i18n

SRC = Path(i18n.__file__).parent


def keys():
    out = set()
    for f in SRC.glob("*.py"):
        for n in ast.walk(ast.parse(f.read_text(encoding="utf-8"))):
            if isinstance(n, ast.Call) and getattr(n.func, "id", "") in ("t", "StoreError") and n.args:
                a = n.args[0]
                for c in [a, *(x for x in (getattr(a, "body", None), getattr(a, "orelse", None)) if x)]:
                    if isinstance(c, ast.Constant) and isinstance(c.value, str):
                        out.add(c.value)
            if isinstance(n, ast.Return) and isinstance(n.value, ast.Constant) and isinstance(n.value.value, str) and n.value.value.endswith("."):
                out.add(n.value.value)
    return out | {"Receipt", "Date", "Type", "Status", "Voided sales", "Cash", "Card", "QR / e-wallet"}


def test_everything_is_translated():
    assert len(keys()) > 180
    assert sorted(k for k in keys() if k not in i18n.ID) == []


def test_placeholders_match():
    names = lambda s: {x[1] for x in string.Formatter().parse(s) if x[1]}
    assert [k for k, v in i18n.ID.items() if names(k) != names(v)] == []


def test_formats():
    i18n.set_language("id")
    assert i18n.fmt_datetime("2026-08-05 09:07:33") == "5 Agu 2026 09:07"
    assert i18n.compact(126000000) == "1,3 jt" and i18n.compact(2500000) == "25 rb"
    i18n.set_language("en")
    assert i18n.compact(120000000) == "1.2M" and i18n.compact(0) == "0" and i18n.compact(50) == "0.5"
