"""Download the per-comune files of AgID's Cruscotto Italia (https://cruscotto-italia.dati.gov.it), which republishes
ISTAT data the ISTAT data server (esploradati) serves too: census profile 2024 (education, labour) and ASIA local units
2023 by ATECO division, OMI house prices 2026/1 by zone and the zone outlines. One small static file per comune and dataset; resumable, a few requests in flight at a time.

    python -m pipeline.tools.scarica_cruscotto profilo asia omi omi_full
"""
import json
import sys
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BASE = "https://cruscotto-italia.dati.gov.it/data"
OUT = ROOT / "data" / "raw" / "cruscotto"
UA = {"User-Agent": "italiaciv-build/1.0"}


def codes() -> list[str]:
    d = json.loads((ROOT / "data" / "interim" / "_comuni.json").read_text(encoding="utf-8"))
    rows = d.get("comuni") or d["data"]["comuni"]
    return sorted({c["geoid"] for c in rows if not c.get("split_from")})


EXT = {"omi_full": ".geojson"}


def get(ds: str, code: str) -> str:
    ext = EXT.get(ds, ".json")
    dest = OUT / ds / f"{code}{ext}"
    if dest.exists() and dest.stat().st_size > 0:
        return "cached"
    for attempt in range(4):
        try:
            with urllib.request.urlopen(urllib.request.Request(f"{BASE}/{ds}/{code}{ext}", headers=UA), timeout=60) as r:
                body = r.read()
            json.loads(body)
            dest.write_bytes(body)
            time.sleep(0.6)
            return "ok"
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return "404"
            time.sleep(2 + 4 * attempt)
        except Exception:
            time.sleep(2 + 4 * attempt)
    return "fail"


def main(datasets: list[str]) -> None:
    cs = codes()
    for ds in datasets:
        (OUT / ds).mkdir(parents=True, exist_ok=True)
        stats: dict[str, int] = {}
        fails = 0
        t0 = time.time()
        with ThreadPoolExecutor(max_workers=1) as ex:
            for k, res in enumerate(ex.map(lambda c: get(ds, c), cs), 1):
                stats[res] = stats.get(res, 0) + 1
                fails = fails + 1 if res == "fail" else 0
                if fails >= 5:
                    sys.exit(f"STOP {ds}: 5 failures in a row, the server is not answering ({stats})")
                if k % 500 == 0:
                    print(f"{ds}: {k}/{len(cs)} {stats} {time.time() - t0:.0f}s", flush=True)
        print(f"{ds}: done {stats}", flush=True)


if __name__ == "__main__":
    main(sys.argv[1:] or ["profilo", "asia"])
