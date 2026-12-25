"""Build the heightmaps the Blender scenes load from Copernicus GLO-30 DEM tiles.

Usage (Python with tifffile + imagecodecs + numpy):
    python tools/build-dem.py <dir containing the .tif tiles> data

Tiles (public, no key):
    https://copernicus-dem-30m.s3.amazonaws.com/Copernicus_DSM_COG_10_<TILE>_DEM/Copernicus_DSM_COG_10_<TILE>_DEM.tif
    South Georgia: S55_00_W038_00, S55_00_W037_00; Annenkov Island: S55_00_W038_00
Elephant Island is built by build-point-wild.py: this survey is badly wrong there.

Each region becomes <name>.bin (little-endian int16, decimetres, rows north to
south) and <name>.json (bounds and size). The sea in GLO-30 is flat at about
0 m; it is pushed down with distance from the coast so the terrain doesn't
clash with the ocean surface.
"""
import json
import sys
from pathlib import Path

import numpy as np
import tifffile

REGIONS = {
    # The crossing, from King Haakon Bay (west) to Stromness Bay (east).
    "south-georgia": {"tiles": ["S55_00_W038_00", "S55_00_W037_00"], "lat": (-54.27, -54.04), "lon": (-37.55, -36.62)},
    # The island they nearly struck on the night of 9 May.
    "annenkov": {"tiles": ["S55_00_W038_00"], "lat": (-54.53, -54.44), "lon": (-37.12, -36.90)},
}


def read_tile(path):
    with tifffile.TiffFile(path) as t:
        p = t.pages[0]
        tags = {k.name: k.value for k in p.tags.values()}
        sx, sy = tags["ModelPixelScaleTag"][:2]
        lon0, lat0 = tags["ModelTiepointTag"][3:5]  # upper-left corner
        return p.asarray().astype(np.float32), lon0, lat0, sx, sy


def mosaic(src, tiles):
    parts = [read_tile(src / f"Copernicus_DSM_COG_10_{t}_DEM.tif") for t in tiles]
    parts.sort(key=lambda p: p[1])  # west to east
    _, lon0, lat0, sx, sy = parts[0]
    for p in parts[1:]:
        assert p[3:] == parts[0][3:] and p[2] == lat0, "tiles must share a row and spacing"
    return np.concatenate([p[0] for p in parts], axis=1), lon0, lat0, sx, sy


def shape_sea(h, max_px=30):
    """Sea (≤ 0.5 m) gets deeper with distance from land, down to -40 m."""
    land = h > 0.5
    dist = np.where(land, 0, max_px).astype(np.float32)
    reached = land.copy()
    for k in range(1, max_px):
        grown = reached.copy()
        grown[1:, :] |= reached[:-1, :]
        grown[:-1, :] |= reached[1:, :]
        grown[:, 1:] |= reached[:, :-1]
        grown[:, :-1] |= reached[:, 1:]
        dist[grown & ~reached] = k
        reached = grown
    sea = -np.minimum(40.0, 1.5 + dist * 2.2)
    return np.where(land, h, sea)


def main(src, out):
    src, out = Path(src), Path(out)
    out.mkdir(parents=True, exist_ok=True)
    for name, r in REGIONS.items():
        if not all((src / f"Copernicus_DSM_COG_10_{t}_DEM.tif").exists() for t in r["tiles"]):
            print(name, "skipped: tiles missing"); continue
        dem, lon0, lat0, sx, sy = mosaic(src, r["tiles"])
        c0 = int(round((r["lon"][0] - lon0) / sx)); c1 = int(round((r["lon"][1] - lon0) / sx))
        r0 = int(round((lat0 - r["lat"][1]) / sy)); r1 = int(round((lat0 - r["lat"][0]) / sy))
        crop = shape_sea(dem[r0:r1, c0:c1])
        dm = np.clip(np.round(crop * 10), -32768, 32767).astype("<i2")
        dm.tofile(out / f"{name}.bin")
        meta = {
            "source": "Copernicus GLO-30 DEM",
            "width": int(dm.shape[1]), "height": int(dm.shape[0]), "scale": 0.1,
            # Edges of the grid; samples are cell centres.
            "west": lon0 + c0 * sx, "east": lon0 + c1 * sx,
            "north": lat0 - r0 * sy, "south": lat0 - r1 * sy,
        }
        (out / f"{name}.json").write_text(json.dumps(meta, indent=1))
        print(name, dm.shape, f"{dm.nbytes / 1e6:.2f} MB", f"max {crop.max():.0f} m")


if __name__ == "__main__":
    main(*sys.argv[1:3])
