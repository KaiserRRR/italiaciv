"""Download OMI house-price quotations and zone outlines from the Agenzia delle Entrate public GEOPOI service.

The national bulk file needs a Fisconline/Entratel login; the public map service gives the same quotations one zone at
a time, and the zone outlines one comune at a time (the KML the map itself asks for: the documented provincial zip download
answers "Impossibile creare l'archivio ZIP" for every province and semester, 27/11/2026). Licence CC BY 4.0, credit "Agenzia delle Entrate - OMI". The call chain and the parsing follow AgID's
Cruscotto Italia ETL (github.com/AgID/cruscotto-italia, scripts/etl/omi_fetch_*.py), and so does the pace: 2 requests
in flight, 0.7 s pause, under the load of one person browsing. Only residential quotations are asked for.

    python -m pipeline.tools.scarica_omi perimetri      # the comuni of each province, ~110 requests
    python -m pipeline.tools.scarica_omi quotazioni     # ~35-40k requests, some hours; resumable
"""
import json
import re
import sys
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "data" / "raw" / "omi_geopoi"
BASE = "https://www1.agenziaentrate.gov.it/servizi/geopoi_omi"
HEAD = {"User-Agent": "italiaciv-build/1.0 (open data map; OMI CC BY 4.0)", "Referer": f"{BASE}/index.htm"}
SEMESTRE = "20261"
PAUSA, WORKER = 0.7, 2
_fails = 0


def get(url: str, binary: bool = False, timeout: int = 60):
    global _fails
    for n in range(4):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=HEAD), timeout=timeout) as r:
                b = r.read()
            _fails = 0
            return b if binary else b.decode("utf-8", "replace")
        except Exception as e:  # noqa: BLE001
            if n == 3:
                print(f"    KO {url[-60:]}: {e}", flush=True)
            time.sleep(2 * 2 ** n)
    _fails += 1
    if _fails >= 5:
        sys.exit("STOP: 5 failures in a row, the service is not answering")
    return None


def parse(html: str) -> list:
    """Rows of a stampaomi.php table: type, condition, sale min/max, surface, rent min/max, surface."""
    out = []
    for tr in re.findall(r"<tr[^>]*>(.*?)</tr>", html, re.S):
        cells = re.findall(r"<td([^>]*)>(.*?)</td>", tr, re.S)
        if len(cells) != 8:
            continue
        t = [re.sub(r"<[^>]*>", "", v).replace("&nbsp;", " ").strip() for _, v in cells]

        def num(i):
            try:
                return float(t[i].replace(".", "").replace(",", "."))
            except ValueError:
                return None
        out.append({"tipologia": t[0], "stato": t[1].upper(), "cv_min": num(2), "cv_max": num(3), "sup_cv": t[4],
                    "loc_min": num(5), "loc_max": num(6), "sup_loc": t[7]})
    return out


def provinces() -> list:
    f = OUT / "province.json"
    if not f.exists():
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(get(f"{BASE}/zoneomi.php?richiesta=1"), encoding="utf-8")
    return json.loads(f.read_text(encoding="utf-8"))


def perimetri() -> None:
    (OUT / "comuni").mkdir(parents=True, exist_ok=True)
    (OUT / "perimetri").mkdir(parents=True, exist_ok=True)
    for k, p in enumerate(provinces(), 1):
        sig = p["PROVINCIA"]
        fc = OUT / "comuni" / f"{sig}.json"
        if not fc.exists():
            body = get(f"{BASE}/zoneomi.php?richiesta=2&prov={sig}")
            if body:
                fc.write_text(body, encoding="utf-8")
            time.sleep(1.5)
        print(f"[{k}] {sig} ok", flush=True)


def quotazioni() -> None:
    dest = OUT / "quotazioni" / SEMESTRE
    dest.mkdir(parents=True, exist_ok=True)
    (OUT / "perimetri" / SEMESTRE).mkdir(parents=True, exist_ok=True)
    comuni = []
    for p in provinces():
        f = OUT / "comuni" / f"{p['PROVINCIA']}.json"
        if f.exists():
            comuni += [(c["CODCOM"], c["DIZIONE"], p["PROVINCIA"]) for c in json.loads(f.read_text(encoding="utf-8"))]
    print(f"{len(comuni)} comuni, semestre {SEMESTRE}", flush=True)
    done = [0]

    def work(item):
        bel, name, prov = item
        f = dest / f"{bel}.json"
        if f.exists():
            return
        zs = get(f"{BASE}/zoneomi.php?richiesta=3&codcom={bel}")
        time.sleep(PAUSA)
        if zs is None:
            return
        zones = []
        for z in json.loads(zs or "[]"):
            h = get(f"{BASE}/stampaomi.php?{bel}/{z['LINK_ZONA']}/{SEMESTRE}/R/{z['ZONA']}/0/0")
            time.sleep(PAUSA)
            zones.append({"zona": z["ZONA"], "fascia": z["FASCIA"], "dizione": z["DIZIONE"], "link_zona": z["LINK_ZONA"],
                          "residenziale": parse(h) if h else None})
        kml = OUT / "perimetri" / SEMESTRE / f"{bel}.kml"
        if not kml.exists():
            # the comune's zone outlines (the map's own request; the provincial zip download fails server-side)
            k = get(f"{BASE}/zoneomi.php?richiesta=7&codcom={bel}&semestre={SEMESTRE}")
            time.sleep(PAUSA)
            if k and "<kml" in k:
                kml.write_text(k, encoding="utf-8")
        f.write_text(json.dumps({"codcom": bel, "comune": name, "prov": prov, "semestre": SEMESTRE, "zone": zones},
                                ensure_ascii=False), encoding="utf-8")
        done[0] += 1
        if done[0] % 50 == 0:
            print(f"  {done[0]} comuni ({time.strftime('%H:%M')})", flush=True)

    with ThreadPoolExecutor(max_workers=WORKER) as ex:
        list(ex.map(work, sorted(comuni)))
    print(f"done: {len(list(dest.glob('*.json')))} comuni", flush=True)


if __name__ == "__main__":
    for step in sys.argv[1:] or ["perimetri", "quotazioni"]:
        {"perimetri": perimetri, "quotazioni": quotazioni}[step]()
