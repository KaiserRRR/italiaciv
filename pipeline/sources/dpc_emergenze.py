"""Civil Protection Department: the tables of national states of emergency (published under art. 42 of d.lgs.
33/2013, "Interventi straordinari e di emergenza"), one xlsx per family of risks.

Each row is one state of emergency declared by the Council of Ministers: region(s), province(s) as free text,
the event, the declaration date(s) and the money: what the Region reported it needed, what the declaration
assigned, and the commissioner's later survey of needs (public assets, private homes, businesses).
The file names change at every update; these are the editions linked from the DPC pages in 2026.
"""

from __future__ import annotations

import re
from datetime import date

from ..core.source import Source, SourceInfo
from ..core.xlsx import excel_date, read_rows

BASE = "https://www.protezionecivile.gov.it/static"
FILES = {
    "meteo_idro.xlsx": (f"{BASE}/c0fdfb1cbb2ba0f52c8a8e204b37d5db/stati-di-emergenza-meteo-idro-deficit-idrico-marzo-2026.xlsx",
                        "meteo-hydro and water shortage"),
    "sismico_vulcanico.xlsx": (f"{BASE}/e72ae6b83e3a20085a544514d31e1a2a/stati-di-emergenza-rischio-sismico-e-vulcanico-marzo-2026.xlsx",
                               "seismic and volcanic"),
    "ambientale_sanitario.xlsx": (f"{BASE}/151b23fed04ccc641fdafcc05ef703f4/stati-emergenza-ambientale-sanitario-tecnologico-incendi-ospedaliero-marzo-2026.xlsx",
                                  "environmental, health, technological, fires, hospital"),
    "non_gestiti.xlsx": (f"{BASE}/0d255ecbe5d177d32e0776bb716f31ff/stati-di-emergenza-non-gestiti-dal-dipartimento-13-giugno-2025.xlsx",
                         "not managed by the Department"),
}
TABLE_DATE = "2026-03"  # the "marzo 2026" edition (non_gestiti: 13 June 2025)

MONTHS = {"gen": 1, "feb": 2, "mar": 3, "apr": 4, "mag": 5, "giu": 6, "lug": 7, "ago": 8, "set": 9, "ott": 10,
          "nov": 11, "dic": 12}
_DMY = re.compile(r"(\d{1,2})\s*[/.-]\s*(\d{1,2})\s*[/.-]\s*(\d{4})")
_DTEXT = re.compile(r"(\d{1,2})\s*(?:°|º)?\s+([a-zà]{3,})\s+(\d{4})", re.I)
_AMOUNT = re.compile(r"\d{1,3}(?:\.\d{3})+(?:,\d+)?|\d+,\d+|\d+")


def first_date(v) -> str | None:
    """The first date in a cell: an Excel serial, dd/mm/yyyy or '21 febbraio 2014' (month typos tolerated)."""
    if isinstance(v, (int, float)):
        d = excel_date(v)
        return d.isoformat() if d and 1990 < d.year < 2100 else None
    if not isinstance(v, str):
        return None
    found = []
    for m in _DMY.finditer(v):
        found.append((m.start(), (int(m.group(3)), int(m.group(2)), int(m.group(1)))))
    for m in _DTEXT.finditer(v):
        mon = MONTHS.get(m.group(2).lower()[:3])
        if mon:
            found.append((m.start(), (int(m.group(3)), mon, int(m.group(1)))))
    for _, (y, mo, d) in sorted(found):
        try:
            return date(y, mo, d).isoformat()
        except ValueError:
            continue
    return None


def amount(v) -> float | None:
    """Euro amount of a cell. Text listing several allocations ('€ 3.000.000 - € 1.300.000') is summed."""
    if isinstance(v, (int, float)):
        return float(v) if v > 0 else None
    if not isinstance(v, str) or not re.search(r"\d", v):
        return None
    s = re.sub(r"\(\d+\)", "", v)  # footnote marks like (1)
    tot = 0.0
    for m in _AMOUNT.finditer(s):
        t = m.group(0).replace(".", "").replace(",", ".")
        try:
            x = float(t)
        except ValueError:
            continue
        if x >= 1000:  # skip stray small numbers (footnotes, day numbers)
            tot += x
    return tot or None


def _norm(s) -> str:
    return " ".join(str(s or "").lower().split())


def _cols(head: list, sub: list) -> dict:
    """Column positions by header text: single columns, and the 'Totale' (and parts) of the money blocks."""
    head = list(head) + [None] * (40 - len(head))
    sub = list(sub) + [None] * (40 - len(sub))
    starts = [i for i, h in enumerate(head) if h]
    out = {}

    def block(i):
        nxt = next((j for j in starts if j > i), len(head))
        return range(i, nxt)

    for i, h in enumerate(head):
        t = _norm(h)
        if not t:
            continue
        if t.startswith("regione"):
            out["region"] = i
        elif t.startswith("provincia"):
            out["province"] = i
        elif t.startswith("evento"):
            out["event"] = i
        elif "dichiarazione" in t and ("delibera" in t or "provvedimento" in t):
            out["declared"] = i
        elif "proroga" in t:
            out["extended"] = i
        elif t.startswith("scadenza"):
            out["expires"] = i
        elif t.startswith("commissario"):
            out["commissioner"] = i
        elif t.startswith("importo segnalato"):
            b = block(i)
            tot = next((j for j in b if _norm(sub[j]).startswith("totale")), None)
            out["reported"] = tot if tot is not None else i
            out["reported_parts"] = [j for j in b if sub[j] and not _norm(sub[j]).startswith("totale")]
        elif t.startswith("importo assegnato"):
            out["assigned"] = i
        elif t.startswith("importo trasferito"):
            out["transferred"] = i
        elif t.startswith("ricognizione fabbisogni"):
            b = block(i)
            tot = next((j for j in b if _norm(sub[j]).startswith("totale")), None)
            out["needs"] = tot if tot is not None else i
            out["needs_parts"] = {k: j for j in b for k, key in (("public", "patrimonio pubblico"),
                                  ("private", "patrimonio privato"), ("business", "attività produttive"))
                                  if _norm(sub[j]).startswith(key)}
    return out


class DpcEmergenze(Source):
    info = SourceInfo(
        id="dpc_emergenze",
        title="Stati di emergenza di rilievo nazionale (tabelle art. 42 d.lgs. 33/2013)",
        publisher="Presidenza del Consiglio dei Ministri, Dipartimento della Protezione Civile",
        homepage="https://www.protezionecivile.gov.it/it/amministrazione-trasparente/interventi-straordinari-e-di-emergenza/",
        license="Not stated on the files or the page",
        description="Every national state of emergency declared by the Council of Ministers since May 2013 (plus a "
        "few older ones still open), by region and province as written in the declaration, with the event, the "
        "date and the money: needs reported by the Region, funds assigned by the declaration and the delegated "
        "commissioner's survey of needs. Comuni are not listed; amounts are administrative estimates and "
        "allocations, not total economic damage.",
        used_for=["Disasters: states of emergency by region, province and comune", "Costliest emergencies"],
    )

    def fetch(self, force=False):
        for name, (url, _) in FILES.items():
            self.download(url, name, force=force, expect_binary=True)

    def process(self):
        import json

        manifest = json.loads((self.raw_dir / "manifest.json").read_text())
        retrieved = max(manifest[f]["retrieved"][:10] for f in FILES if f in manifest)
        out = []
        for name, (_, family) in FILES.items():
            rows = read_rows(self.raw_dir / name)
            hi = next(i for i, r in enumerate(rows) if r and any(_norm(x).startswith("evento") for x in r))
            c = _cols(rows[hi], rows[hi + 1] if hi + 1 < len(rows) else [])
            for r in rows[hi + 2:]:
                r = list(r) + [None] * (40 - len(r))
                event = r[c["event"]] if "event" in c else None
                region = r[c["region"]] if "region" in c else None
                if not (isinstance(event, str) and event.strip()) or not (isinstance(region, str) and region.strip()):
                    continue
                parts = {k: amount(r[j]) for k, j in c.get("needs_parts", {}).items()}
                needs = amount(r[c["needs"]]) if "needs" in c else None
                if needs is None and any(v for v in parts.values()):
                    needs = sum(v for v in parts.values() if v)  # the 'Totale' cell is an unevaluated formula
                reported = amount(r[c["reported"]]) if "reported" in c else None
                if reported is None and c.get("reported_parts"):
                    vals = [amount(r[j]) for j in c["reported_parts"]]
                    reported = sum(v for v in vals if v) or None
                out.append({
                    "file": name, "family": family,
                    "region_text": " ".join(region.split()),
                    "province_text": " ".join(str(r[c["province"]]).split()) if "province" in c and r[c["province"]] else None,
                    "event": " ".join(event.split()),
                    "declared": first_date(r[c["declared"]]) if "declared" in c else None,
                    "declared_text": str(r[c["declared"]])[:200] if "declared" in c and r[c["declared"]] is not None else None,
                    "expires": first_date(r[c["expires"]]) if "expires" in c else None,
                    "reported_eur": reported,
                    "assigned_eur": amount(r[c["assigned"]]) if "assigned" in c else None,
                    "transferred_eur": amount(r[c["transferred"]]) if "transferred" in c else None,
                    "needs_eur": needs, "needs_parts_eur": parts or None,
                })
            print(f"    {name}: {sum(1 for o in out if o['file'] == name)} states of emergency")
        undated = [o["event"][:60] for o in out if not o["declared"]]
        if undated:
            print(f"    {len(undated)} without a readable declaration date: {undated[:3]}")
        return {"vintage": f"DPC, tabelle degli stati di emergenza (edizione marzo 2026), scaricate il {retrieved}",
                "_files": list(FILES), "as_of": retrieved, "table_date": TABLE_DATE, "emergencies": out}
