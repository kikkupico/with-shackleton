// Real elevation from Copernicus GLO-30 (see tools/build-dem.py).
// A heightmap is an int16 grid in decimetres, rows north to south, with its
// bounds in a JSON file. A Frame puts it in a chapter's local metres:
// origin at a lat/lon, +z pointing along a compass bearing (default south,
// so +x is east and north is -z), y up.

const LAT_M = 111132;
const lonM = lat => 111320 * Math.cos(lat * Math.PI / 180);
const cache = new Map();

export function loadDem(name) {
  if (!cache.has(name)) {
    const base = `${import.meta.env.BASE_URL}data/${name}`;
    const p = Promise.all([
      fetch(`${base}.json`).then(r => { if (!r.ok) throw new Error(`${name}.json: ${r.status}`); return r.json(); }),
      fetch(`${base}.bin`).then(r => { if (!r.ok) throw new Error(`${name}.bin: ${r.status}`); return r.arrayBuffer(); }),
    ]).then(([meta, buf]) => new Dem(meta, new Int16Array(buf)));
    p.catch(() => cache.delete(name)); // let a later visit retry
    cache.set(name, p);
  }
  return cache.get(name);
}

export class Dem {
  constructor(meta, data) {
    this.meta = meta; this.data = data;
    this.w = meta.width; this.h = meta.height; this.k = meta.scale ?? 0.1;
    this.dLon = (meta.east - meta.west) / this.w;
    this.dLat = (meta.north - meta.south) / this.h;
  }
  // Grid value, clamped to the edge; outside the grid counts as deep sea.
  v(c, r) {
    if (c < 0 || r < 0 || c >= this.w || r >= this.h) return -40;
    return this.data[r * this.w + c] * this.k;
  }
  // Catmull-Rom bicubic: smooth enough to walk on at the 30 m grid.
  at(lat, lon) {
    const c = (lon - this.meta.west) / this.dLon - 0.5, r = (this.meta.north - lat) / this.dLat - 0.5;
    const c0 = Math.floor(c), r0 = Math.floor(r), fx = c - c0, fy = r - r0;
    const row = j => cubic(this.v(c0 - 1, j), this.v(c0, j), this.v(c0 + 1, j), this.v(c0 + 2, j), fx);
    return cubic(row(r0 - 1), row(r0), row(r0 + 1), row(r0 + 2), fy);
  }
  frame(origin) { return new Frame(this, origin); }
}

function cubic(p0, p1, p2, p3, t) {
  return p1 + 0.5 * t * (p2 - p0 + t * (2 * p0 - 5 * p1 + 4 * p2 - p3 + t * (3 * (p1 - p2) + p3 - p0)));
}

export class Frame {
  // origin: { lat, lon, bearing? } (bearing of +z in degrees clockwise from north)
  // dem may be null: then height comes from `fallback(x, z)`.
  constructor(dem, { lat, lon, bearing = 180 }, fallback = null) {
    this.dem = dem; this.lat0 = lat; this.lon0 = lon; this.fallback = fallback;
    const b = bearing * Math.PI / 180;
    this.cb = Math.cos(b); this.sb = Math.sin(b);
  }
  toLL(x, z) {
    const e = -x * this.cb + z * this.sb, n = x * this.sb + z * this.cb;
    const lat = this.lat0 + n / LAT_M;
    return [lat, this.lon0 + e / lonM(lat)];
  }
  toLocal(lat, lon) {
    const n = (lat - this.lat0) * LAT_M, e = (lon - this.lon0) * lonM(lat);
    return [-e * this.cb + n * this.sb, e * this.sb + n * this.cb];
  }
  height(x, z) {
    if (!this.dem) return this.fallback(x, z);
    const [lat, lon] = this.toLL(x, z);
    return this.dem.at(lat, lon);
  }
  // Lat/lon waypoints (with optional extra fields) to local {x, z, ...}.
  points(list) {
    return list.map(p => {
      const [x, z] = this.toLocal(p[0], p[1]);
      return { x, z, ...(p[2] || {}) };
    });
  }
}

// A frame on the heightmap if it loaded, else on procedural ground.
export function makeFrame(dem, origin, fallback) {
  return dem ? dem.frame(origin) : new Frame(null, origin, fallback);
}
