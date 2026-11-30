"""ISTAT comune indicators of socio-economic hardship and context (2023), and the productive specialisation of the
local labour systems (2021). Both are spreadsheets on istat.it."""

import io
import zipfile
from xml.etree import ElementTree as ET

from ..core.source import Source, SourceInfo

URL_IND = "https://www.istat.it/wp-content/uploads/2025/12/Indicatori_per_comune_2023.xlsx"
FILE_IND = "Indicatori_per_comune_2023.xlsx"
URL_SPEC = "https://www.istat.it/wp-content/uploads/2026/02/20260202_Specializzazione_produttiva_SLL.xlsx"
FILE_SPEC = "20260202_Specializzazione_produttiva_SLL.xlsx"

NS = {"m": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}
REL = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id"


def read_xlsx(path, sheet_index: int = 0) -> list[list]:
    """Rows of one worksheet of an .xlsx (a path or a file object; values as str/float/None), standard library only."""
    with zipfile.ZipFile(path) as z:
        shared = []
        if "xl/sharedStrings.xml" in z.namelist():
            root = ET.fromstring(z.read("xl/sharedStrings.xml"))
            for si in root.findall("m:si", NS):
                shared.append("".join(t.text or "" for t in si.iter("{%s}t" % NS["m"])))
        wb = ET.fromstring(z.read("xl/workbook.xml"))
        rels = ET.fromstring(z.read("xl/_rels/workbook.xml.rels"))
        target = {r.get("Id"): r.get("Target") for r in rels}
        sheet = wb.find("m:sheets", NS)[sheet_index]
        path_in = "xl/" + target[sheet.get(REL)].lstrip("/").replace("xl/", "")
        root = ET.fromstring(z.read(path_in))
    rows = []
    for r in root.iter("{%s}row" % NS["m"]):
        out = {}
        for c in r.findall("m:c", NS):
            ref = c.get("r")
            col = 0
            for ch in ref:
                if ch.isalpha():
                    col = col * 26 + ord(ch.upper()) - 64
            v = c.find("m:v", NS)
            t = c.get("t")
            if t == "inlineStr":
                val = "".join(x.text or "" for x in c.iter("{%s}t" % NS["m"]))
            elif v is None:
                val = None
            elif t == "s":
                val = shared[int(v.text)]
            elif t == "str":
                val = v.text
            else:
                try:
                    val = float(v.text)
                except ValueError:
                    val = v.text
            out[col - 1] = val
        if out:
            rows.append([out.get(i) for i in range(max(out) + 1)])
    return rows


def _pct(v):
    return None if v is None or v == "" else round(float(v) / 100, 4)


class IstatIndicatori(Source):
    info = SourceInfo(
        id="istat_indicatori",
        title="Indicatori comunali di disagio socio-economico e di contesto socio-demografico, 2023",
        publisher="ISTAT, Istituto nazionale di statistica",
        homepage="https://www.istat.it/statistiche-per-temi/focus/informazioni-territoriali-e-cartografiche/",
        license="CC BY 4.0",
        description="Indicators for every comune with at least 250 residents in the census sections considered, from "
        "the statistical registers: people in low-income households (low equivalised income), the employment rate "
        "25-64, graduates among residents 25-64, young people neither working nor studying, and more. They measure the "
        "residents of the built-up residential census sections, not the whole comune.",
        used_for=["Poverty lens (people in low-income households)", "Degrees lens (graduates 25-64)",
                  "Employment rate"],
    )

    def fetch(self, force=False):
        self.download(URL_IND, FILE_IND, force=force, expect_binary=True)

    def process(self):
        rows = read_xlsx(self.raw_dir / FILE_IND, 0)
        head = next(r for r in rows if r and r[0] == "REGIONE")
        idx = {h: k for k, h in enumerate(head) if h}
        comuni, italy = {}, None
        for r in rows[rows.index(head) + 1:]:
            if not r or r[0] is None:
                continue
            get = lambda k: r[idx[k]] if idx[k] < len(r) else None  # noqa: E731
            rec = {
                "low_income": _pct(get("DIS3")),        # people in low-income households (equivalised)
                "employment_25_64": _pct(get("DIS4")),
                "no_work_no_pension": _pct(get("DIS2")),
                "neet_15_29": _pct(get("DIS8")),
                "low_education_25_64": _pct(get("DIS7")),
                "graduates_25_64": _pct(get("CON7")) if "CON7" in idx else None,
            }
            code = get("PRO_COM")
            if code is None:
                if r[0] == "Italia":
                    italy = rec
                continue
            comuni[str(code).split(".")[0].zfill(6)] = rec
        print(f"    {len(comuni)} comuni with indicators; Italy low income {italy and italy['low_income']}")
        return {"vintage": "ISTAT, indicatori comunali 2023", "_files": [FILE_IND], "year": 2023,
                "italy": italy, "comuni": comuni}


class IstatSpecializzazioneSll(Source):
    info = SourceInfo(
        id="istat_specializzazione_sll",
        title="La specializzazione produttiva prevalente dei sistemi locali del lavoro, 2021",
        publisher="ISTAT, Istituto nazionale di statistica",
        homepage="https://www.istat.it/comunicato-stampa/la-specializzazione-produttiva-prevalente-dei-sistemi-locali-del-lavoro-anno-2021/",
        license="CC BY 4.0",
        description="ISTAT's classification of the 515 local labour systems of 2021 by their prevailing productive "
        "specialisation (4 classes, 17 groups: urban systems, tourism, agriculture, textiles, machinery, transport "
        "equipment…), from workers in 64 branches (business register, non-profit and public institutions).",
        used_for=["City type badge"],
    )

    def fetch(self, force=False):
        self.download(URL_SPEC, FILE_SPEC, force=force, expect_binary=True)

    def process(self):
        rows = read_xlsx(self.raw_dir / FILE_SPEC, 0)
        head = rows[0]
        idx = {h: k for k, h in enumerate(head) if h}
        out = {}
        for r in rows[1:]:
            if not r or not r[0]:
                continue
            code = str(r[idx["SLL_2021_T"]]).zfill(4)
            gname = str(r[idx["DEN_Gruppo"]]).strip()
            out[code] = {"class": r[idx["Cod_classe"]], "class_name": r[idx["Den_classe"]],
                         "group": r[idx["Cod_gruppo"]], "group_name": gname[:1].upper() + gname[1:]}
        groups = sorted({(v["group"], v["group_name"]) for v in out.values()})
        print(f"    {len(out)} systems, {len(groups)} groups")
        return {"vintage": "ISTAT, specializzazione produttiva prevalente dei SLL 2021", "_files": [FILE_SPEC],
                "sll": out, "groups": [{"id": g, "name": n} for g, n in groups]}
