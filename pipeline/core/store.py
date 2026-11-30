"""Reading/writing interim and web output files.

All writes are atomic (temp file + os.replace), so an interrupted run never
leaves a truncated JSON file for the next step or the browser to choke on.
"""

from __future__ import annotations

import json
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .paths import INTERIM, WEB_DATA


def atomic_write_text(path: Path, text: str) -> None:
    """Write `text` to `path` via a sibling temp file and os.replace."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f".{path.name}.{os.getpid()}.tmp")
    try:
        tmp.write_text(text, encoding="utf-8")
        os.replace(tmp, path)
    finally:
        tmp.unlink(missing_ok=True)


def save_interim(name: str, data: dict, *, vintage: str | None = None) -> None:
    """Save data/interim/<name>.json. A "_files" key (raw files used) is stored as payload["files"]."""
    data = dict(data)
    files = data.pop("_files", None)
    payload = {
        "name": name,
        "processed": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "vintage": vintage,
        "data": data,
    }
    if files is not None:
        payload["files"] = sorted(str(f) for f in files)
    atomic_write_text(INTERIM / f"{name}.json", json.dumps(payload, separators=(",", ":")))


def load_interim_payload(name: str) -> dict:
    path = INTERIM / f"{name}.json"
    if not path.exists():
        raise FileNotFoundError(f"interim '{name}' missing – run: uv run python -m pipeline process {name}")
    return json.loads(path.read_text())


def load_interim(name: str) -> Any:
    return load_interim_payload(name)["data"]


# English notes written by the sources and the build steps; the site is Italian, so they are replaced on the way out.
# Everything in sources.json and world.json is prose. In the other files a string is replaced only under a prose
# key or when it is a long sentence: short values such as units, tiers and labels are keys the frontend looks up.
WHOLE_FILE = {"sources.json", "world.json"}
PROSE_KEYS = {
    "description", "detail", "note", "rule", "text", "caveats", "county_note", "path_note", "publisher", "license",
    "vintage", "title", "used_for", "listed_as", "personnel_scope", "acs_scope", "ranges", "installations",
    "components", "names", "universities", "roads", "rail", "ports", "airports", "road_goods",
}
LONG_SENTENCE = 60


def _translations() -> dict[str, str]:
    table: dict[str, str] = {}
    for name in ("traduzioni_it.json", "traduzioni_it_testi.json"):
        path = Path(__file__).with_name(name)
        if path.exists():
            table.update(json.loads(path.read_text(encoding="utf-8")))
    return table


def translate(data: Any, table: dict[str, str], whole: bool = True, key: str | None = None) -> Any:
    if isinstance(data, str):
        if whole or key in PROSE_KEYS or (len(data) > LONG_SENTENCE and " " in data):
            return table.get(data, data)
        return data
    if isinstance(data, dict):
        return {k: translate(v, table, whole, k) for k, v in data.items()}
    if isinstance(data, list):
        return [translate(v, table, whole, key) if isinstance(v, (str, dict, list)) else v for v in data]
    return data


def write_web(name: str, data: Any) -> None:
    if name.endswith(".json") and not name.startswith("quartieri/"):
        data = translate(data, _translations(), whole=name in WHOLE_FILE)
    text = json.dumps(data, separators=(",", ":"), allow_nan=False)
    atomic_write_text(WEB_DATA / name, text)
    print(f"    → web/data/{name} ({len(text) / 1e3:.0f} kB)")
