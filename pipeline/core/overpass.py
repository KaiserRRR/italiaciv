"""OpenStreetMap through the Overpass API: one query, cached like any other download.

The public Overpass servers answer 502/504 when all their workers are busy and sometimes 200 with a "remark" saying
the query timed out. A query is sent as a GET (the query in the `data` parameter) to one mirror after another, with
a long pause between rounds; an answer that is not valid JSON, or that carries a runtime-error remark, is discarded.
"""

from __future__ import annotations

import json
import time
import urllib.parse

from . import fetch

MIRRORS = [
    "https://overpass-api.de/api/interpreter",
    "https://overpass.kumi.systems/api/interpreter",
    "https://maps.mail.ru/osm/tools/overpass/api/interpreter",
]
PAUSE_S = 45
ROUNDS = 4


def query(source_id: str, ql: str, rel_path: str, *, force: bool = False) -> dict:
    """Run an Overpass QL query (json output) and return the parsed answer; cached at data/raw/<id>/<rel_path>."""
    dest = fetch.RAW / source_id / rel_path
    if dest.exists() and not force:
        return json.loads(dest.read_text(encoding="utf-8"))
    last = None
    for rnd in range(ROUNDS):
        for base in MIRRORS:
            url = base + "?" + urllib.parse.urlencode({"data": ql})
            try:
                path = fetch.download(source_id, url, rel_path, force=True, timeout=400)
                doc = json.loads(path.read_text(encoding="utf-8"))
                remark = doc.get("remark") or ""
                if "error" in remark.lower() or "timed out" in remark.lower():
                    raise RuntimeError(f"Overpass remark: {remark[:200]}")
                return doc
            except Exception as exc:  # busy server, cut connection, bad JSON: try the next mirror
                last = exc
                fetch.discard(source_id, rel_path)
                print(f"      Overpass {base.split('/')[2]} failed ({str(exc)[:120]})")
        if rnd < ROUNDS - 1:
            print(f"      all Overpass mirrors busy; waiting {PAUSE_S}s")
            time.sleep(PAUSE_S)
    raise RuntimeError(f"Overpass query failed on every mirror: {last}")
