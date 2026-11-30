// OpenStreetMap raster tiles under the zones. Only requested while the Quartieri view draws (nothing is fetched
// otherwise); tiles stay in memory, and while one is missing the nearest loaded parent is drawn enlarged.
const URL = "https://tile.openstreetmap.org/{z}/{x}/{y}.png";
const MAX_Z = 19, MAX_INFLIGHT = 8, MAX_CACHE = 600, RETRY_MS = 15000;

export function createTiles(onLoad) {
  const cache = new Map(); // "z/x/y" → {img, state: "loading" | "ok" | "err", at}
  let inflight = 0;

  function request(z, x, y) {
    const key = `${z}/${x}/${y}`;
    const img = new Image();
    const e = { img, state: "loading", at: performance.now() };
    cache.set(key, e);
    inflight++;
    img.onload = () => { e.state = "ok"; inflight--; onLoad(); };
    img.onerror = () => { e.state = "err"; e.at = performance.now(); inflight--; onLoad(); };
    img.decoding = "async";
    img.src = URL.replace("{z}", z).replace("{x}", x).replace("{y}", y);
    if (cache.size > MAX_CACHE) {
      for (const [k, v] of cache) {
        if (v.state !== "loading") { cache.delete(k); if (cache.size <= MAX_CACHE * 0.8) break; }
      }
    }
  }

  const ok = (z, x, y) => {
    const e = cache.get(`${z}/${x}/${y}`);
    return e && e.state === "ok" ? e.img : null;
  };

  // cu, cv: centre in unit-world coordinates; zoom: fractional map zoom; W, H: css px
  function draw(ctx, cu, cv, zoom, W, H) {
    const tz = Math.min(MAX_Z, Math.max(0, Math.round(zoom)));
    const n = 2 ** tz, ts = 256 * 2 ** (zoom - tz), S = 256 * 2 ** zoom;
    const left = cu * S - W / 2, top = cv * S - H / 2;
    const x0 = Math.floor(left / ts), x1 = Math.floor((left + W) / ts);
    const y0 = Math.max(0, Math.floor(top / ts)), y1 = Math.min(n - 1, Math.floor((top + H) / ts));
    const missing = [];
    for (let y = y0; y <= y1; y++) {
      for (let xr = x0; xr <= x1; xr++) {
        const x = ((xr % n) + n) % n;
        const dx = Math.round(xr * ts - left), dy = Math.round(y * ts - top), size = Math.ceil(ts) + 1;
        const img = ok(tz, x, y);
        if (img) { ctx.drawImage(img, dx, dy, size, size); continue; }
        const e = cache.get(`${tz}/${x}/${y}`);
        if (!e || (e.state === "err" && performance.now() - e.at > RETRY_MS)) missing.push([x, y, dx + ts / 2 - W / 2, dy + ts / 2 - H / 2]);
        for (let d = 1; d <= 4 && tz - d >= 0; d++) {
          const p = ok(tz - d, x >> d, y >> d);
          if (!p) continue;
          const k = 256 / 2 ** d;
          ctx.drawImage(p, (x - ((x >> d) << d)) * k, (y - ((y >> d) << d)) * k, k, k, dx, dy, size, size);
          break;
        }
      }
    }
    missing.sort((a, b) => a[2] ** 2 + a[3] ** 2 - (b[2] ** 2 + b[3] ** 2));
    for (const [x, y] of missing) {
      if (inflight >= MAX_INFLIGHT) break;
      request(tz, x, y);
    }
  }

  return { draw };
}
