"""Minimal .xlsx reader (standard library only): the cell values of one sheet as rows of Python values.

Strings come from the shared-string table or inline strings; numbers are floats (dates stay Excel serials: convert
them with `excel_date`); a formula cell yields its cached value, or None when the file has none. Merged cells are
not filled in: only their top-left cell has a value.
"""

from __future__ import annotations

import re
import zipfile
import xml.etree.ElementTree as ET
from datetime import date, timedelta
from pathlib import Path

NS = {"m": "http://schemas.openxmlformats.org/spreadsheetml/2006/main",
      "r": "http://schemas.openxmlformats.org/officeDocument/2006/relationships"}
_COL = re.compile(r"([A-Z]+)(\d+)")


def _col_index(ref: str) -> int:
    letters = _COL.match(ref).group(1)
    n = 0
    for ch in letters:
        n = n * 26 + ord(ch) - 64
    return n - 1


def _text(el) -> str:
    return "".join(t.text or "" for t in el.iter(f"{{{NS['m']}}}t"))


def sheet_names(path: Path) -> list[str]:
    with zipfile.ZipFile(path) as z:
        wb = ET.fromstring(z.read("xl/workbook.xml"))
    return [s.get("name") for s in wb.find("m:sheets", NS)]


def read_rows(path: Path, sheet: int | str = 0) -> list[list]:
    """All rows of a sheet (by position or name), each a list padded to the row's last used column."""
    with zipfile.ZipFile(path) as z:
        names = set(z.namelist())
        shared = []
        if "xl/sharedStrings.xml" in names:
            for si in ET.fromstring(z.read("xl/sharedStrings.xml")).findall("m:si", NS):
                shared.append(_text(si))
        wb = ET.fromstring(z.read("xl/workbook.xml"))
        sheets = wb.find("m:sheets", NS)
        el = sheets[sheet] if isinstance(sheet, int) else next(s for s in sheets if s.get("name") == sheet)
        rid = el.get(f"{{{NS['r']}}}id")
        rels = ET.fromstring(z.read("xl/_rels/workbook.xml.rels"))
        target = next(r.get("Target") for r in rels if r.get("Id") == rid)
        target = target.lstrip("/")
        if not target.startswith("xl/"):
            target = "xl/" + target
        root = ET.fromstring(z.read(target))
    out = []
    for row in root.iter(f"{{{NS['m']}}}row"):
        r = int(row.get("r")) - 1
        while len(out) < r:
            out.append([])
        vals: list = []
        for c in row.findall("m:c", NS):
            k = _col_index(c.get("r"))
            t = c.get("t")
            v = c.find("m:v", NS)
            if t == "s" and v is not None:
                val = shared[int(v.text)]
            elif t == "inlineStr":
                is_ = c.find("m:is", NS)
                val = _text(is_) if is_ is not None else None
            elif t in ("str", "e"):
                val = v.text if v is not None else None
            elif t == "b":
                val = bool(int(v.text)) if v is not None else None
            elif v is not None and v.text is not None:
                try:
                    val = float(v.text)
                except ValueError:
                    val = v.text
            else:
                val = None
            while len(vals) <= k:
                vals.append(None)
            vals[k] = val
        out.append(vals)
    return out


def excel_date(serial) -> date | None:
    """Excel 1900-system serial → date (None for anything else)."""
    if not isinstance(serial, (int, float)) or serial < 1:
        return None
    return date(1899, 12, 30) + timedelta(days=int(serial))
