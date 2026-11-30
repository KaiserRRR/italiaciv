// Web Mercator in "unit world" coordinates (u, v in 0..1 over the whole world), and the zone geometry helpers.
export const lon2u = (lon) => (lon + 180) / 360;
export const lat2v = (lat) => {
  const s = Math.sin((lat * Math.PI) / 180);
  return 0.5 - Math.log((1 + s) / (1 - s)) / (4 * Math.PI);
};

// Rings come as [x0, y0, dx, dy, ...] in 1e-5 degrees (pipeline/build/quartieri.py); returns Float64Array [u, v, ...].
export function decodeRings(p) {
  return (p || []).map((e) => {
    const r = new Float64Array(e.length);
    let x = 0, y = 0;
    for (let k = 0; k < e.length; k += 2) {
      x += e[k];
      y += e[k + 1];
      r[k] = lon2u(x / 1e5);
      r[k + 1] = lat2v(y / 1e5);
    }
    return r;
  });
}

// Even-odd, so holes and separate islands need no orientation.
export function inside(rings, u, v) {
  let c = false;
  for (const r of rings) {
    for (let i = 0, j = r.length - 2; i < r.length; j = i, i += 2) {
      const xi = r[i], yi = r[i + 1], xj = r[j], yj = r[j + 1];
      if ((yi > v) !== (yj > v) && u < ((xj - xi) * (v - yi)) / (yj - yi) + xi) c = !c;
    }
  }
  return c;
}

export function ringsArea(rings) {
  let t = 0;
  for (const r of rings) {
    let a = 0;
    for (let i = 0, j = r.length - 2; i < r.length; j = i, i += 2) a += r[j] * r[i + 1] - r[i] * r[j + 1];
    t += Math.abs(a) / 2;
  }
  return t;
}

export function ringsBBox(rings) {
  let u0 = Infinity, v0 = Infinity, u1 = -Infinity, v1 = -Infinity;
  for (const r of rings) {
    for (let k = 0; k < r.length; k += 2) {
      if (r[k] < u0) u0 = r[k];
      if (r[k] > u1) u1 = r[k];
      if (r[k + 1] < v0) v0 = r[k + 1];
      if (r[k + 1] > v1) v1 = r[k + 1];
    }
  }
  return [u0, v0, u1, v1];
}

function edgeDist(rings, u, v) {
  let best = Infinity;
  for (const r of rings) {
    for (let i = 0, j = r.length - 2; i < r.length; j = i, i += 2) {
      const ax = r[j], ay = r[j + 1], dx = r[i] - ax, dy = r[i + 1] - ay;
      const l2 = dx * dx + dy * dy;
      let t = l2 ? ((u - ax) * dx + (v - ay) * dy) / l2 : 0;
      t = t < 0 ? 0 : t > 1 ? 1 : t;
      const ex = ax + t * dx - u, ey = ay + t * dy - v;
      const d = ex * ex + ey * ey;
      if (d < best) best = d;
    }
  }
  return Math.sqrt(best);
}

// The point of the zone farthest from its edge (a coarse "pole of inaccessibility"), with that distance: the
// roomiest place for a label, also for crescents and L shapes where the centroid falls outside.
export function labelPoint(rings, bbox) {
  let best = null, bd = -1;
  const scan = (x0, y0, x1, y1, n) => {
    for (let i = 0; i <= n; i++) {
      for (let j = 0; j <= n; j++) {
        const u = x0 + ((x1 - x0) * i) / n, v = y0 + ((y1 - y0) * j) / n;
        if (!inside(rings, u, v)) continue;
        const d = edgeDist(rings, u, v);
        if (d > bd) { bd = d; best = [u, v]; }
      }
    }
  };
  scan(bbox[0], bbox[1], bbox[2], bbox[3], 14);
  if (!best) return null;
  for (let pass = 0; pass < 2; pass++) {
    const h = Math.max(bbox[2] - bbox[0], bbox[3] - bbox[1]) / (pass ? 56 : 14);
    scan(best[0] - h, best[1] - h, best[0] + h, best[1] + h, 8);
  }
  return { u: best[0], v: best[1], r: bd };
}
