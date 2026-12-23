"""Build Hybrid PBR tileable textures (.webp) and sculpted low-poly models (.glb).

Usage (Python 3 with numpy + Pillow, plus cwebp on PATH):
    python3 tools/build-assets.py

Outputs:
    public/textures/{rock,snow,shingle,wood,canvas,iron,wool}_{albedo,normal,orm}.webp
    public/textures/fx_puff.webp
    public/models/sailor.glb
    public/models/caird.glb

ORM convention (matches Three.js / glTF 2.0):
    R = Ambient Occlusion, G = Roughness, B = Metalness
"""
import json
import math
import struct
import subprocess
import tempfile
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
TEX_DIR = ROOT / "public" / "textures"
MDL_DIR = ROOT / "public" / "models"


# ---------------------------------------------------------------------------
# Periodic (100% seamless) 2D noise helpers on an N x N grid
# ---------------------------------------------------------------------------
def _fade(t):
    return t * t * t * (t * (t * 6.0 - 15.0) + 10.0)


def pnoise2(res, freqX, freqY, seed=1):
    """Seamless periodic gradient noise in [-1, 1] on a (res, res) grid."""
    rng = np.random.default_rng(seed)
    fx, fy = int(freqX), int(freqY)
    ang = rng.uniform(0.0, 2.0 * math.pi, (fy, fx))
    gx, gy = np.cos(ang), np.sin(ang)

    y = np.linspace(0.0, fy, res, endpoint=False, dtype=np.float32)
    x = np.linspace(0.0, fx, res, endpoint=False, dtype=np.float32)
    X, Y = np.meshgrid(x, y)
    ix = np.floor(X).astype(np.int32)
    iy = np.floor(Y).astype(np.int32)
    dx = X - ix
    dy = Y - iy
    ix0, ix1 = ix % fx, (ix + 1) % fx
    iy0, iy1 = iy % fy, (iy + 1) % fy

    n00 = gx[iy0, ix0] * dx + gy[iy0, ix0] * dy
    n10 = gx[iy0, ix1] * (dx - 1.0) + gy[iy0, ix1] * dy
    n01 = gx[iy1, ix0] * dx + gy[iy1, ix0] * (dy - 1.0)
    n11 = gx[iy1, ix1] * (dx - 1.0) + gy[iy1, ix1] * (dy - 1.0)

    u, v = _fade(dx), _fade(dy)
    nx0 = n00 * (1.0 - u) + n10 * u
    nx1 = n01 * (1.0 - u) + n11 * u
    return (nx0 * (1.0 - v) + nx1 * v).astype(np.float32) * 1.414


def fbm2(res, base_fx=4, base_fy=4, octaves=5, gain=0.5, seed=1, ridged=False):
    total = np.zeros((res, res), dtype=np.float32)
    amp = 1.0
    norm = 0.0
    for o in range(octaves):
        fx = max(1, base_fx * (2 ** o))
        fy = max(1, base_fy * (2 ** o))
        if fx > res // 2 or fy > res // 2:
            break
        n = pnoise2(res, fx, fy, seed + o * 37)
        if ridged:
            n = 1.0 - np.abs(n)
            n = n * n
        total += n * amp
        norm += amp
        amp *= gain
    return total / max(norm, 1e-5)


def worley2(res, cells_x, cells_y, seed=1):
    """Seamless periodic Worley F1 and F2-F1 edge distance in [0, 1]."""
    rng = np.random.default_rng(seed)
    pts_x = rng.uniform(0.0, 1.0, (cells_y, cells_x)).astype(np.float32)
    pts_y = rng.uniform(0.0, 1.0, (cells_y, cells_x)).astype(np.float32)
    ids = rng.uniform(0.0, 1.0, (cells_y, cells_x)).astype(np.float32)

    y = np.linspace(0.0, cells_y, res, endpoint=False, dtype=np.float32)
    x = np.linspace(0.0, cells_x, res, endpoint=False, dtype=np.float32)
    X, Y = np.meshgrid(x, y)
    ix = np.floor(X).astype(np.int32)
    iy = np.floor(Y).astype(np.int32)
    fx = X - ix
    fy = Y - iy

    f1 = np.full((res, res), 1e9, dtype=np.float32)
    f2 = np.full((res, res), 1e9, dtype=np.float32)
    cell_id = np.zeros((res, res), dtype=np.float32)

    for oy in (-1, 0, 1):
        for ox in (-1, 0, 1):
            nx = (ix + ox) % cells_x
            ny = (iy + oy) % cells_y
            px = ox + pts_x[ny, nx] - fx
            py = oy + pts_y[ny, nx] - fy
            d = np.sqrt(px * px + py * py)
            m1 = d < f1
            f2 = np.where(m1, f1, np.minimum(f2, d))
            cell_id = np.where(m1, ids[ny, nx], cell_id)
            f1 = np.where(m1, d, f1)
    return np.clip(f1, 0.0, 1.0), np.clip(f2 - f1, 0.0, 1.0), cell_id


def height_to_normal(h, strength=3.0):
    """Periodic Sobel-like tangent-space normal map (OpenGL +Y up) in [0, 255]."""
    dx = (np.roll(h, -1, axis=1) - np.roll(h, 1, axis=1)) * 0.5 * strength
    dy = (np.roll(h, -1, axis=0) - np.roll(h, 1, axis=0)) * 0.5 * strength
    nx = -dx
    ny = dy  # image Y is top-down, OpenGL UV V is bottom-up
    nz = np.ones_like(h)
    inv = 1.0 / np.sqrt(nx * nx + ny * ny + nz * nz)
    rgb = np.stack([(nx * inv * 0.5 + 0.5), (ny * inv * 0.5 + 0.5), (nz * inv * 0.5 + 0.5)], axis=-1)
    return np.clip(rgb * 255.0, 0, 255).astype(np.uint8)


def save_webp(arr, path, quality=84, lossless=False):
    mode = "RGBA" if arr.shape[-1] == 4 else "RGB"
    img = Image.fromarray(arr, mode=mode)
    with tempfile.NamedTemporaryFile(suffix=".png", delete=True) as tmp:
        img.save(tmp.name)
        cmd = ["cwebp", "-quiet", "-q", str(quality)]
        if lossless:
            cmd.append("-lossless")
        elif mode == "RGBA":
            cmd += ["-alpha_q", "92", "-sharp_yuv"]
        cmd += [tmp.name, "-o", str(path)]
        subprocess.run(cmd, check=True)


def write_pbr_set(name, albedo_float, height, ao, rough, metal=None, norm_strength=4.0, quality=84):
    albedo_u8 = np.clip(albedo_float * 255.0, 0, 255).astype(np.uint8)
    norm_u8 = height_to_normal(height, strength=norm_strength)
    if metal is None:
        metal = np.zeros_like(ao)
    orm_u8 = np.clip(np.stack([ao, rough, metal], axis=-1) * 255.0, 0, 255).astype(np.uint8)
    save_webp(albedo_u8, TEX_DIR / f"{name}_albedo.webp", quality=quality)
    save_webp(norm_u8, TEX_DIR / f"{name}_normal.webp", quality=min(90, quality + 4))
    save_webp(orm_u8, TEX_DIR / f"{name}_orm.webp", quality=quality)


# ---------------------------------------------------------------------------
# PBR Material Generators (512x512 seamless)
# ---------------------------------------------------------------------------
def build_textures():
    TEX_DIR.mkdir(parents=True, exist_ok=True)
    R = 512
    y = np.linspace(0.0, 1.0, R, endpoint=False, dtype=np.float32)
    x = np.linspace(0.0, 1.0, R, endpoint=False, dtype=np.float32)
    X, Y = np.meshgrid(x, y)

    # 1. ROCK: fractured sub-Antarctic greywacke / basalt cliffs with strata & crevices
    _, edge1, cid1 = worley2(R, 9, 9, seed=11)
    _, edge2, cid2 = worley2(R, 22, 22, seed=23)
    warp = fbm2(R, 3, 3, 4, seed=31) * 0.08
    strata = np.sin((Y + X * 0.25 + warp) * 2.0 * math.pi * 7.0) * 0.5 + 0.5
    strata_fine = fbm2(R, 4, 16, 4, seed=41, ridged=True)
    cracks = np.clip(edge1 * 3.5, 0.0, 1.0) * (0.65 + 0.35 * np.clip(edge2 * 4.0, 0.0, 1.0))
    micro = fbm2(R, 16, 16, 4, seed=53) * 0.5 + 0.5
    h_rock = cracks * (0.45 + 0.3 * strata + 0.25 * strata_fine) + micro * 0.14 + (cid1 - 0.5) * 0.18
    ao_rock = np.clip(0.35 + 0.65 * cracks - (1.0 - strata) * 0.12, 0.18, 1.0)
    vein = np.power(np.clip(1.0 - np.abs(fbm2(R, 6, 6, 4, seed=67)) * 6.0, 0.0, 1.0), 3.0)
    tone = 0.20 + 0.12 * strata + 0.08 * (cid1 - 0.5) + 0.06 * (micro - 0.5)
    alb_rock = np.stack([tone * 0.96, tone * 0.98, tone * 1.04], axis=-1)
    alb_rock = alb_rock * (0.55 + 0.45 * cracks[..., None]) + vein[..., None] * np.array([0.22, 0.23, 0.24])
    rough_rock = np.clip(0.88 - 0.18 * vein - 0.10 * (1.0 - cracks), 0.45, 0.98)
    write_pbr_set("rock", alb_rock, h_rock, ao_rock, rough_rock, norm_strength=6.5)

    # 2. SNOW: wind-scoured sastrugi ripples & crystalline frost facets
    w_snow = fbm2(R, 3, 3, 4, seed=101) * 0.12
    sastrugi = fbm2(R, 3, 9, 5, seed=109, ridged=True)
    drifts = np.sin((Y * 5.0 + X * 1.0 + w_snow) * 2.0 * math.pi) * 0.5 + 0.5
    grain = fbm2(R, 32, 32, 3, seed=127) * 0.5 + 0.5
    sparkle, _, _ = worley2(R, 48, 48, seed=131)
    h_snow = sastrugi * 0.55 + drifts * 0.25 + grain * 0.15 + (1.0 - sparkle) * 0.06
    ao_snow = np.clip(0.76 + 0.24 * h_snow, 0.65, 1.0)
    alb_snow = np.stack([
        0.91 + 0.06 * h_snow,
        0.94 + 0.05 * h_snow,
        0.98 + 0.02 * h_snow,
    ], axis=-1)
    rough_snow = np.clip(0.76 - 0.25 * np.power(1.0 - sparkle, 3.0) + 0.1 * grain, 0.38, 0.92)
    write_pbr_set("snow", alb_snow, h_snow, ao_snow, rough_snow, norm_strength=3.2)

    # 3. SHINGLE: rounded dark sub-Antarctic volcanic beach cobbles & gravel
    f1_a, ed_a, id_a = worley2(R, 18, 18, seed=201)
    f1_b, ed_b, id_b = worley2(R, 36, 36, seed=211)
    cobble_a = np.sqrt(np.clip(1.0 - (f1_a / 0.68) ** 2, 0.0, 1.0)) * np.clip(ed_a * 6.0, 0.0, 1.0)
    cobble_b = np.sqrt(np.clip(1.0 - (f1_b / 0.68) ** 2, 0.0, 1.0)) * 0.45
    h_shingle = np.maximum(cobble_a, cobble_b) + fbm2(R, 24, 24, 3, seed=223) * 0.05
    ao_shingle = np.clip(0.25 + 0.75 * np.clip(h_shingle * 1.25, 0.0, 1.0), 0.2, 1.0)
    hue = id_a * 0.7 + id_b * 0.3
    base_s = 0.22 + 0.16 * hue
    alb_shingle = np.stack([
        base_s * (1.04 + 0.08 * np.sin(hue * 9.0)),
        base_s * 0.98,
        base_s * (0.94 - 0.06 * np.sin(hue * 9.0)),
    ], axis=-1) * (0.45 + 0.55 * ao_shingle[..., None])
    rough_shingle = np.clip(0.68 - 0.22 * cobble_a + 0.15 * (1.0 - ao_shingle), 0.35, 0.92)
    write_pbr_set("shingle", alb_shingle, h_shingle, ao_shingle, rough_shingle, norm_strength=5.8)

    # 4. WOOD: clinker-built weathered pine planking, wood grain, seams, salt grime
    planks = 8.0
    py = (Y * planks) % 1.0
    plank_idx = np.floor(Y * planks).astype(np.int32)
    rng = np.random.default_rng(301)
    plank_tint = rng.uniform(-0.07, 0.07, int(planks)).astype(np.float32)[plank_idx]
    plank_shift = rng.uniform(0.0, 1.0, int(planks)).astype(np.float32)[plank_idx]
    seam = np.clip(np.minimum(py, 1.0 - py) * 18.0, 0.0, 1.0)
    clinker_lap = 1.0 - py * 0.35  # overlapping strake bevel
    grain_w = fbm2(R, 2, 24, 4, seed=313)
    rings = np.sin((Y * planks * 7.5 + grain_w * 3.2 + plank_shift) * math.pi * 2.0) * 0.5 + 0.5
    fibers = fbm2(R, 4, 64, 3, seed=331) * 0.5 + 0.5
    weather = fbm2(R, 6, 6, 4, seed=347) * 0.5 + 0.5
    h_wood = seam * (clinker_lap * 0.65 + rings * 0.15 + fibers * 0.20)
    ao_wood = np.clip(0.32 + 0.68 * seam - (1.0 - clinker_lap) * 0.12, 0.22, 1.0)
    wood_col = np.stack([
        0.52 + plank_tint + 0.10 * rings - 0.08 * weather,
        0.41 + plank_tint * 0.8 + 0.08 * rings - 0.05 * weather,
        0.30 + plank_tint * 0.6 + 0.05 * rings + 0.04 * weather,
    ], axis=-1) * (0.45 + 0.55 * seam[..., None])
    # Subtle salt bleaching in streaks
    salt = np.power(np.clip(weather * 1.15 - 0.35, 0.0, 1.0), 2.0) * 0.22
    wood_col = wood_col * (1.0 - salt[..., None]) + salt[..., None] * np.array([0.78, 0.80, 0.81])
    rough_wood = np.clip(0.74 + 0.16 * fibers - 0.12 * rings + 0.12 * (1.0 - seam), 0.45, 0.95)
    write_pbr_set("wood", wood_col, h_wood, ao_wood, rough_wood, norm_strength=4.5)

    # 5. CANVAS: coarse flax sailcloth / whaleback decking with weave & panel stitching
    wx = np.sin(X * 2.0 * math.pi * 128.0) * 0.5 + 0.5
    wy = np.sin(Y * 2.0 * math.pi * 128.0) * 0.5 + 0.5
    checker = ((np.floor(X * 128.0) + np.floor(Y * 128.0)) % 2.0)
    weave = np.where(checker > 0.5, wx, wy)
    panel = np.clip(np.minimum((X * 3.0) % 1.0, 1.0 - (X * 3.0) % 1.0) * 32.0, 0.0, 1.0)
    wrinkle = fbm2(R, 5, 5, 4, seed=409) * 0.5 + 0.5
    stain = fbm2(R, 3, 3, 4, seed=419) * 0.5 + 0.5
    h_canvas = weave * 0.28 + wrinkle * 0.55 + panel * 0.17
    ao_canvas = np.clip(0.68 + 0.20 * weave + 0.12 * panel - (1.0 - wrinkle) * 0.12, 0.45, 1.0)
    c_base = 0.74 - 0.16 * stain + 0.06 * (wrinkle - 0.5)
    alb_canvas = np.stack([c_base * 1.04, c_base * 0.99, c_base * 0.86], axis=-1) * (0.82 + 0.18 * weave[..., None])
    rough_canvas = np.clip(0.88 + 0.08 * weave - 0.15 * np.clip(stain - 0.55, 0.0, 1.0), 0.62, 0.98)
    write_pbr_set("canvas", alb_canvas, h_canvas, ao_canvas, rough_canvas, norm_strength=3.0)

    # 6. IRON: Stromness corrugated iron siding / roofing with rust streaks & sheet laps
    rib = np.sin(X * 2.0 * math.pi * 24.0) * 0.5 + 0.5
    sheet_y = np.clip(np.minimum((Y * 2.0) % 1.0, 1.0 - (Y * 2.0) % 1.0) * 28.0, 0.0, 1.0)
    rust_n = fbm2(R, 6, 12, 5, seed=503) * 0.5 + 0.5
    rust = np.clip((rust_n - 0.46) * 2.8 + (1.0 - sheet_y) * 0.55, 0.0, 1.0)
    h_iron = rib * 0.72 + sheet_y * 0.16 + rust * 0.12
    ao_iron = np.clip(0.52 + 0.36 * rib + 0.12 * sheet_y, 0.35, 1.0)
    galv = np.stack([
        np.full((R, R), 0.68, dtype=np.float32),
        np.full((R, R), 0.70, dtype=np.float32),
        np.full((R, R), 0.72, dtype=np.float32),
    ], axis=-1) * (0.85 + 0.15 * fbm2(R, 12, 12, 3, seed=521)[..., None])
    rust_col = np.stack([
        0.46 + 0.10 * rust_n,
        0.24 + 0.06 * rust_n,
        0.16 + 0.03 * rust_n,
    ], axis=-1)
    alb_iron = galv * (1.0 - rust[..., None] * 0.85) + rust_col * (rust[..., None] * 0.85)
    rough_iron = np.clip(0.46 + 0.44 * rust, 0.35, 0.94)
    metal_iron = np.clip(0.55 * (1.0 - rust), 0.0, 0.65)
    write_pbr_set("iron", alb_iron, h_iron, ao_iron, rough_iron, metal=metal_iron, norm_strength=5.2)

    # 7. WOOL: heavy windproof gabardine / coarse polar woollen weave + creases
    twill = np.sin((X * 96.0 + Y * 96.0) * 2.0 * math.pi) * 0.5 + 0.5
    fuzz = fbm2(R, 32, 32, 3, seed=607) * 0.5 + 0.5
    folds = fbm2(R, 4, 8, 4, seed=613, ridged=True)
    soil = fbm2(R, 5, 5, 4, seed=619) * 0.5 + 0.5
    h_wool = folds * 0.62 + twill * 0.22 + fuzz * 0.16
    ao_wool = np.clip(0.62 + 0.38 * folds, 0.45, 1.0)
    w_val = 0.78 - 0.18 * soil + 0.10 * (folds - 0.5)
    alb_wool = np.stack([w_val, w_val * 0.99, w_val * 0.96], axis=-1) * (0.88 + 0.12 * twill[..., None])
    rough_wool = np.clip(0.86 + 0.10 * fuzz - 0.12 * soil, 0.65, 0.98)
    write_pbr_set("wool", alb_wool, h_wool, ao_wool, rough_wool, norm_strength=3.6)

    # 8. FX_PUFF: 256x256 RGBA soft billow sprite for CoD 2 mist, sea spray & smoke
    P = 256
    py_g = np.linspace(-1.0, 1.0, P, dtype=np.float32)
    px_g = np.linspace(-1.0, 1.0, P, dtype=np.float32)
    PX, PY = np.meshgrid(px_g, py_g)
    rad = np.sqrt(PX * PX + PY * PY)
    billow = fbm2(P, 3, 3, 5, seed=701) * 0.5 + 0.5
    detail = fbm2(P, 7, 7, 4, seed=719, ridged=True)
    mask = np.clip(1.0 - rad, 0.0, 1.0)
    mask = mask * mask * (3.0 - 2.0 * mask)
    alpha = np.clip(mask * (0.45 + 0.75 * billow) - (1.0 - mask) * 0.25 * (1.0 - detail), 0.0, 1.0)
    alpha *= np.clip((1.0 - rad) * 3.5, 0.0, 1.0)
    # Bake subtle top-lit self-shadowing into RGB so puffs have 3D volume
    shade = np.clip(0.78 + 0.16 * (-PY) + 0.14 * (billow - 0.5) + 0.08 * detail, 0.55, 1.0)
    puff_rgba = np.clip(np.stack([shade, shade, shade * 1.02, alpha], axis=-1) * 255.0, 0, 255).astype(np.uint8)
    save_webp(puff_rgba, TEX_DIR / "fx_puff.webp", quality=86)


# ---------------------------------------------------------------------------
# Pure-Python Mesh & Binary glTF 2.0 (.glb) Builder
# ---------------------------------------------------------------------------
class MeshData:
    def __init__(self):
        self.pos = []
        self.norm = []
        self.uv = []
        self.col = []
        self.idx = []

    def add_grid(self, positions, uvs, cols=None, flip=False, close_u=False):
        """Add an (Nu, Nv, 3) parametric surface with smooth vertex normals."""
        Nu, Nv, _ = positions.shape
        base = len(self.pos)
        # Smooth normals from surface derivatives
        if close_u:
            du = np.roll(positions, -1, axis=0) - np.roll(positions, 1, axis=0)
        else:
            du = np.empty_like(positions)
            du[1:-1] = positions[2:] - positions[:-2]
            du[0] = positions[1] - positions[0]
            du[-1] = positions[-1] - positions[-2]
        dv = np.empty_like(positions)
        dv[:, 1:-1] = positions[:, 2:] - positions[:, :-2]
        dv[:, 0] = positions[:, 1] - positions[:, 0]
        dv[:, -1] = positions[:, -1] - positions[:, -2]
        # Auto-detect winding for closed tubes if flip is "auto"
        if flip == "auto":
            center = positions.mean(axis=(0, 1), keepdims=True)
            rad = positions - center
            rad[..., 1] = 0.0
            test_n = np.cross(dv, du)
            flip = float(np.sum(test_n * rad)) < 0.0
        nrm = np.cross(dv, du) if not flip else np.cross(du, dv)
        ln = np.linalg.norm(nrm, axis=-1, keepdims=True)
        nrm = np.where(ln > 1e-7, nrm / np.maximum(ln, 1e-7), np.array([0.0, 1.0, 0.0]))
        if close_u:
            avg = nrm[0] + nrm[-1]
            aln = np.linalg.norm(avg, axis=-1, keepdims=True)
            avg = np.where(aln > 1e-7, avg / np.maximum(aln, 1e-7), nrm[0])
            nrm[0] = nrm[-1] = avg

        if cols is None:
            cols = np.ones((Nu, Nv, 3), dtype=np.float32)

        for i in range(Nu):
            for j in range(Nv):
                self.pos.append(positions[i, j].tolist())
                self.norm.append(nrm[i, j].tolist())
                self.uv.append(uvs[i, j].tolist())
                self.col.append(cols[i, j].tolist())

        for i in range(Nu - 1):
            for j in range(Nv - 1):
                a = base + i * Nv + j
                b = a + 1
                c = a + Nv
                d = c + 1
                if not flip:
                    self.idx.extend([a, b, c, b, d, c])
                else:
                    self.idx.extend([a, c, b, b, c, d])

    def add_box(self, sx, sy, sz, center=(0, 0, 0), rot_x=0.0, rot_y=0.0, rot_z=0.0, uv_scale=1.0, ao_bottom=0.7, tint=(1, 1, 1)):
        hx, hy, hz = sx * 0.5, sy * 0.5, sz * 0.5
        faces = [
            ([(hx, -hy, -hz), (hx, -hy, hz), (hx, hy, hz), (hx, hy, -hz)], (1, 0, 0)),
            ([(-hx, -hy, hz), (-hx, -hy, -hz), (-hx, hy, -hz), (-hx, hy, hz)], (-1, 0, 0)),
            ([(-hx, hy, hz), (hx, hy, hz), (hx, hy, -hz), (-hx, hy, -hz)], (0, 1, 0)),
            ([(-hx, -hy, -hz), (hx, -hy, -hz), (hx, -hy, hz), (-hx, -hy, hz)], (0, -1, 0)),
            ([(-hx, -hy, hz), (hx, -hy, hz), (hx, hy, hz), (-hx, hy, hz)], (0, 0, 1)),
            ([(hx, -hy, -hz), (-hx, -hy, -hz), (-hx, hy, -hz), (hx, hy, -hz)], (0, 0, -1)),
        ]
        cx, sx_r = math.cos(rot_x), math.sin(rot_x)
        cy, sy_r = math.cos(rot_y), math.sin(rot_y)
        cz, sz_r = math.cos(rot_z), math.sin(rot_z)

        def xf(v, is_n=False):
            x, y, z = v
            y, z = y * cx - z * sx_r, y * sx_r + z * cx
            x, z = x * cy + z * sy_r, -x * sy_r + z * cy
            x, y = x * cz - y * sz_r, x * sz_r + y * cz
            if is_n:
                return [x, y, z]
            return [x + center[0], y + center[1], z + center[2]]

        uv_q = [(0, 0), (uv_scale, 0), (uv_scale, uv_scale), (0, uv_scale)]
        for verts, nrm in faces:
            base = len(self.pos)
            tn = xf(nrm, True)
            for k, v in enumerate(verts):
                ao = ao_bottom if v[1] < 0 else 1.0
                self.pos.append(xf(v))
                self.norm.append(tn)
                self.uv.append(list(uv_q[k]))
                self.col.append([tint[0] * ao, tint[1] * ao, tint[2] * ao])
            self.idx.extend([base, base + 1, base + 2, base, base + 2, base + 3])


def loft_tube(rings, segs=16, uv_repeats=(1.0, 1.0), flip="auto"):
    """Build a closed-around-U lofted tube.
    rings: list of dicts {y, rx, rz, cx=0, cz=0, ao=1.0, fold_amp=0.0, fold_freq=5, pinch_z=0.0}
    """
    Nu = segs + 1
    Nv = len(rings)
    pos = np.zeros((Nu, Nv, 3), dtype=np.float32)
    uvs = np.zeros((Nu, Nv, 2), dtype=np.float32)
    cols = np.ones((Nu, Nv, 3), dtype=np.float32)
    for j, r in enumerate(rings):
        v = j / max(1, Nv - 1)
        for i in range(Nu):
            u = i / segs
            th = u * 2.0 * math.pi
            fold = 1.0 + r.get("fold_amp", 0.0) * math.sin(th * r.get("fold_freq", 5) + r.get("fold_phase", 0.0))
            rx = r["rx"] * fold
            rz = r["rz"] * fold
            x = r.get("cx", 0.0) + math.sin(th) * rx
            z = r.get("cz", 0.0) + math.cos(th) * rz
            if r.get("asym_fwd", 0.0) and math.cos(th) > 0:
                z += math.cos(th) * r["asym_fwd"]
            pos[i, j] = [x, r["y"], z]
            uvs[i, j] = [u * uv_repeats[0], v * uv_repeats[1]]
            ao = r.get("ao", 1.0) * (1.0 - max(0.0, -fold + 1.0) * 1.4)
            tint = r.get("tint", (1.0, 1.0, 1.0))
            cols[i, j] = [tint[0] * ao, tint[1] * ao, tint[2] * ao]
    m = MeshData()
    m.add_grid(pos, uvs, cols, flip=flip, close_u=True)
    return m


def export_glb(path, nodes_spec):
    """Write a clean glTF 2.0 binary (.glb) from a list of node dicts.
    Each node dict: {name, translation?, rotation?, children?: [indices], mesh?: (MeshData, mat_name)}
    """
    materials_map = {}
    gltf_materials = []
    gltf_meshes = []
    gltf_accessors = []
    gltf_views = []
    gltf_nodes = []
    bin_chunks = bytearray()

    def pad4(b):
        rem = len(b) % 4
        if rem:
            b.extend(b"\x00" * (4 - rem))

    def add_accessor(arr, comp_type, acc_type, target):
        raw = arr.tobytes()
        offset = len(bin_chunks)
        bin_chunks.extend(raw)
        pad4(bin_chunks)
        view_idx = len(gltf_views)
        gltf_views.append({
            "buffer": 0,
            "byteOffset": offset,
            "byteLength": len(raw),
            "target": target,
        })
        acc = {
            "bufferView": view_idx,
            "componentType": comp_type,
            "count": int(arr.shape[0]),
            "type": acc_type,
        }
        if acc_type == "VEC3":
            acc["min"] = arr.min(axis=0).tolist()
            acc["max"] = arr.max(axis=0).tolist()
        elif acc_type == "SCALAR":
            acc["min"] = [int(arr.min())]
            acc["max"] = [int(arr.max())]
        acc_idx = len(gltf_accessors)
        gltf_accessors.append(acc)
        return acc_idx

    def get_mat(mname):
        if mname not in materials_map:
            materials_map[mname] = len(gltf_materials)
            gltf_materials.append({
                "name": mname,
                "pbrMetallicRoughness": {"metallicFactor": 0.0, "roughnessFactor": 0.9},
                "doubleSided": mname in ("canvas", "hull", "hood", "hat"),
            })
        return materials_map[mname]

    for nd in nodes_spec:
        gnode = {"name": nd["name"]}
        if "translation" in nd:
            gnode["translation"] = list(nd["translation"])
        if "rotation" in nd:
            gnode["rotation"] = list(nd["rotation"])
        if "children" in nd and nd["children"]:
            gnode["children"] = list(nd["children"])
        if "mesh" in nd and nd["mesh"] is not None:
            prims = nd["mesh"] if isinstance(nd["mesh"], list) else [nd["mesh"]]
            g_prims = []
            for mdata, mat_name in prims:
                p_arr = np.asarray(mdata.pos, dtype=np.float32)
                n_arr = np.asarray(mdata.norm, dtype=np.float32)
                u_arr = np.asarray(mdata.uv, dtype=np.float32)
                c_arr = np.clip(np.asarray(mdata.col, dtype=np.float32), 0.0, 1.0)
                i_arr = np.asarray(mdata.idx, dtype=np.uint16 if len(mdata.pos) < 65535 else np.uint32)
                acc_p = add_accessor(p_arr, 5126, "VEC3", 34962)
                acc_n = add_accessor(n_arr, 5126, "VEC3", 34962)
                acc_u = add_accessor(u_arr, 5126, "VEC2", 34962)
                acc_c = add_accessor(c_arr, 5126, "VEC3", 34962)
                acc_i = add_accessor(i_arr, 5123 if i_arr.dtype == np.uint16 else 5125, "SCALAR", 34963)
                g_prims.append({
                    "attributes": {"POSITION": acc_p, "NORMAL": acc_n, "TEXCOORD_0": acc_u, "COLOR_0": acc_c},
                    "indices": acc_i,
                    "material": get_mat(mat_name),
                })
            mesh_idx = len(gltf_meshes)
            gltf_meshes.append({"name": nd["name"] + "_mesh", "primitives": g_prims})
            gnode["mesh"] = mesh_idx
        gltf_nodes.append(gnode)

    gltf = {
        "asset": {"version": "2.0", "generator": "with-shackleton build-assets.py"},
        "scene": 0,
        "scenes": [{"nodes": [0]}],
        "nodes": gltf_nodes,
        "meshes": gltf_meshes,
        "materials": gltf_materials,
        "accessors": gltf_accessors,
        "bufferViews": gltf_views,
        "buffers": [{"byteLength": len(bin_chunks)}],
    }
    json_bytes = json.dumps(gltf, separators=(",", ":")).encode("utf-8")
    while len(json_bytes) % 4 != 0:
        json_bytes += b" "

    total_len = 12 + 8 + len(json_bytes) + 8 + len(bin_chunks)
    with open(path, "wb") as f:
        f.write(struct.pack("<III", 0x46546C67, 2, total_len))
        f.write(struct.pack("<II", len(json_bytes), 0x4E4F534A))
        f.write(json_bytes)
        f.write(struct.pack("<II", len(bin_chunks), 0x004E4942))
        f.write(bin_chunks)


# ---------------------------------------------------------------------------
# Model 1: 1916 Polar Sailor (matches props.js hierarchy & pivots exactly)
# ---------------------------------------------------------------------------
def build_sailor_glb():
    MDL_DIR.mkdir(parents=True, exist_ok=True)

    # Leg + bloused wool trousers + finnesko/leather sea boot
    def make_leg_prims():
        trouser = loft_tube([
            {"y": 0.03, "rx": 0.105, "rz": 0.115, "ao": 0.62},
            {"y": -0.14, "rx": 0.102, "rz": 0.112, "ao": 0.85, "fold_amp": 0.03, "fold_freq": 4},
            {"y": -0.36, "rx": 0.092, "rz": 0.100, "cz": 0.012, "ao": 0.94, "fold_amp": 0.05, "fold_freq": 5},
            {"y": -0.54, "rx": 0.096, "rz": 0.102, "ao": 0.88, "fold_amp": 0.06, "fold_freq": 6},
            {"y": -0.63, "rx": 0.080, "rz": 0.084, "ao": 0.70},
        ], segs=12, uv_repeats=(1.2, 1.6))
        boot = loft_tube([
            {"y": -0.61, "rx": 0.083, "rz": 0.088, "ao": 0.72},
            {"y": -0.74, "rx": 0.078, "rz": 0.086, "cz": 0.01, "ao": 0.82},
            {"y": -0.81, "rx": 0.086, "rz": 0.125, "cz": 0.042, "asym_fwd": 0.035, "ao": 0.76},
            {"y": -0.86, "rx": 0.088, "rz": 0.132, "cz": 0.046, "asym_fwd": 0.038, "ao": 0.52},
            {"y": -0.87, "rx": 0.005, "rz": 0.005, "cz": 0.046, "ao": 0.45},
        ], segs=12, uv_repeats=(1.0, 0.8))
        return [(trouser, "trousers"), (boot, "boot")]

    # Torso: Burberry windproof smock/anorak with waist drawstring, flared skirt & collar
    torso_coat = loft_tube([
        {"y": -0.20, "rx": 0.285, "rz": 0.235, "ao": 0.62, "fold_amp": 0.055, "fold_freq": 7},
        {"y": -0.07, "rx": 0.265, "rz": 0.220, "ao": 0.82, "fold_amp": 0.045, "fold_freq": 7},
        {"y": 0.08, "rx": 0.225, "rz": 0.188, "ao": 0.70, "fold_amp": 0.03, "fold_freq": 6},  # belt cinch
        {"y": 0.24, "rx": 0.248, "rz": 0.205, "cz": 0.01, "ao": 0.92, "fold_amp": 0.03, "fold_freq": 5},
        {"y": 0.46, "rx": 0.268, "rz": 0.212, "cz": 0.012, "ao": 0.96},
        {"y": 0.61, "rx": 0.225, "rz": 0.175, "ao": 0.94},
        {"y": 0.67, "rx": 0.135, "rz": 0.130, "ao": 0.78},
        {"y": 0.71, "rx": 0.125, "rz": 0.122, "ao": 0.62},
    ], segs=16, uv_repeats=(2.0, 2.0))

    # Sculpted head with brow, nose bridge, jaw, neck
    def make_head_mesh():
        Nu, Nv = 18, 13
        pos = np.zeros((Nu, Nv, 3), dtype=np.float32)
        uvs = np.zeros((Nu, Nv, 2), dtype=np.float32)
        cols = np.ones((Nu, Nv, 3), dtype=np.float32)
        profile = [
            (-0.14, 0.075, 0.078, 0.0, 0.65),   # neck base
            (-0.08, 0.082, 0.088, 0.005, 0.78), # upper neck / under chin
            (-0.04, 0.096, 0.112, 0.018, 0.88), # chin / jaw
            (0.00,  0.112, 0.126, 0.012, 0.95), # mouth / cheeks
            (0.035, 0.116, 0.132, 0.010, 0.98), # nose / cheekbones
            (0.068, 0.115, 0.130, 0.008, 0.94), # eyes / brow
            (0.105, 0.112, 0.126, 0.002, 0.98), # forehead
            (0.138, 0.092, 0.104, -0.004, 1.0), # crown
            (0.156, 0.048, 0.055, -0.006, 1.0),
            (0.162, 0.004, 0.004, -0.006, 1.0),
        ]
        Nv = len(profile)
        pos = np.zeros((Nu, Nv, 3), dtype=np.float32)
        uvs = np.zeros((Nu, Nv, 2), dtype=np.float32)
        cols = np.ones((Nu, Nv, 3), dtype=np.float32)
        for j, (py, rx, rz, cz, ao) in enumerate(profile):
            v = j / (Nv - 1)
            for i in range(Nu):
                u = i / (Nu - 1)
                th = u * 2.0 * math.pi
                x = math.sin(th) * rx
                z = cz + math.cos(th) * rz
                # Nose bridge protrusion at +Z around j=3..5
                nose_w = max(0.0, math.cos(th)) ** 8
                if j in (3, 4, 5):
                    z += nose_w * (0.030 if j == 4 else 0.016)
                # Eye socket indentation at j=5
                eye_w = max(0.0, math.cos(th - 0.42)) ** 10 + max(0.0, math.cos(th + 0.42)) ** 10
                if j == 5:
                    z -= eye_w * 0.012
                    ao_v = ao * (1.0 - eye_w * 0.25)
                else:
                    ao_v = ao
                pos[i, j] = [x, py, z]
                uvs[i, j] = [u, v]
                cols[i, j] = [ao_v, ao_v * 0.97, ao_v * 0.95]
        m = MeshData()
        m.add_grid(pos, uvs, cols, flip="auto", close_u=True)
        return m

    # Balaclava helmet hood (leaves face window at +Z open!)
    def make_hood_mesh():
        Nu, Nv = 18, 10
        pos = np.zeros((Nu, Nv, 3), dtype=np.float32)
        uvs = np.zeros((Nu, Nv, 2), dtype=np.float32)
        cols = np.ones((Nu, Nv, 3), dtype=np.float32)
        prof = [
            (-0.12, 0.115, 0.120, -0.01, 0.72),
            (-0.05, 0.126, 0.132, -0.005, 0.85),
            (0.02,  0.132, 0.140, -0.005, 0.94),
            (0.08,  0.130, 0.138, -0.005, 0.98),
            (0.13,  0.112, 0.120, -0.008, 1.0),
            (0.165, 0.065, 0.072, -0.010, 1.0),
            (0.176, 0.005, 0.005, -0.010, 1.0),
        ]
        Nv = len(prof)
        pos = np.zeros((Nu, Nv, 3), dtype=np.float32)
        uvs = np.zeros((Nu, Nv, 2), dtype=np.float32)
        cols = np.ones((Nu, Nv, 3), dtype=np.float32)
        for j, (py, rx, rz, cz, ao) in enumerate(prof):
            v = j / (Nv - 1)
            for i in range(Nu):
                u = i / (Nu - 1)
                th = u * 2.0 * math.pi
                front = max(0.0, math.cos(th))
                x = math.sin(th) * rx
                z = cz + math.cos(th) * rz
                # Pull hood behind face on rows 1..3 so face/nose/eyes emerge cleanly
                if j in (1, 2, 3) and front > 0.35:
                    k = ((front - 0.35) / 0.65) ** 1.5
                    z -= k * 0.055
                pos[i, j] = [x, py, z]
                uvs[i, j] = [u * 1.5, v * 1.5]
                cols[i, j] = [ao, ao, ao]
        m = MeshData()
        m.add_grid(pos, uvs, cols, flip="auto", close_u=True)
        return m

    # Seaman's peaked wool cap
    def make_cap_mesh():
        crown = loft_tube([
            {"y": 0.065, "rx": 0.122, "rz": 0.134, "ao": 0.78},
            {"y": 0.105, "rx": 0.126, "rz": 0.138, "ao": 0.92},
            {"y": 0.148, "rx": 0.142, "rz": 0.152, "cz": 0.01, "ao": 1.0},
            {"y": 0.172, "rx": 0.080, "rz": 0.088, "cz": 0.01, "ao": 1.0},
            {"y": 0.178, "rx": 0.004, "rz": 0.004, "cz": 0.01, "ao": 1.0},
        ], segs=14, uv_repeats=(1.4, 0.8))
        # Curved peak visor in front
        crown.add_box(0.17, 0.016, 0.09, center=(0.0, 0.072, 0.145), rot_x=0.22, ao_bottom=0.55)
        return crown

    # Wide-brimmed oilskin sou'wester / felt hat
    def make_hat_mesh():
        crown = loft_tube([
            {"y": 0.055, "rx": 0.22, "rz": 0.24, "cz": -0.02, "ao": 0.72},
            {"y": 0.072, "rx": 0.126, "rz": 0.138, "ao": 0.84},
            {"y": 0.145, "rx": 0.115, "rz": 0.126, "ao": 0.98},
            {"y": 0.180, "rx": 0.065, "rz": 0.075, "ao": 1.0},
            {"y": 0.188, "rx": 0.004, "rz": 0.004, "ao": 1.0},
        ], segs=16, uv_repeats=(1.5, 1.0))
        return crown

    # Full expedition beard & moustache
    def make_beard_mesh():
        return loft_tube([
            {"y": -0.145, "rx": 0.058, "rz": 0.052, "cz": 0.075, "ao": 0.65, "fold_amp": 0.08, "fold_freq": 6},
            {"y": -0.095, "rx": 0.092, "rz": 0.078, "cz": 0.072, "ao": 0.85, "fold_amp": 0.06, "fold_freq": 7},
            {"y": -0.035, "rx": 0.108, "rz": 0.086, "cz": 0.062, "ao": 0.95, "fold_amp": 0.05, "fold_freq": 7},
            {"y": 0.012,  "rx": 0.095, "rz": 0.072, "cz": 0.058, "ao": 0.90},
            {"y": 0.022,  "rx": 0.010, "rz": 0.010, "cz": 0.070, "ao": 0.85},
        ], segs=12, uv_repeats=(1.0, 0.8))

    # Scarf, canvas rucksack, and rope coil
    scarf_m = loft_tube([
        {"y": 0.60, "rx": 0.165, "rz": 0.155, "ao": 0.72, "fold_amp": 0.04, "fold_freq": 5},
        {"y": 0.66, "rx": 0.172, "rz": 0.162, "ao": 0.95, "fold_amp": 0.04, "fold_freq": 5},
        {"y": 0.72, "rx": 0.152, "rz": 0.145, "ao": 0.88},
    ], segs=14, uv_repeats=(1.5, 0.5))

    pack_m = MeshData()
    pack_m.add_box(0.34, 0.40, 0.17, center=(0.0, 0.37, -0.25), rot_x=-0.06, uv_scale=1.2, ao_bottom=0.65)
    pack_m.add_box(0.35, 0.12, 0.18, center=(0.0, 0.53, -0.245), rot_x=0.05, uv_scale=0.8, ao_bottom=0.75)

    def make_coil_mesh():
        Nu, Nv = 20, 8
        pos = np.zeros((Nu, Nv, 3), dtype=np.float32)
        uvs = np.zeros((Nu, Nv, 2), dtype=np.float32)
        cols = np.ones((Nu, Nv, 3), dtype=np.float32)
        R_maj, R_min = 0.21, 0.042
        for i in range(Nu):
            u = i / (Nu - 1)
            a = u * 2.0 * math.pi
            for j in range(Nv):
                v = j / (Nv - 1)
                b = v * 2.0 * math.pi
                # Torus tilted across chest/shoulder
                lx = (R_maj + R_min * math.cos(b)) * math.cos(a)
                ly = (R_maj + R_min * math.cos(b)) * math.sin(a) * 1.25
                lz = R_min * math.sin(b)
                # Rotate around Z & X to drape over shoulder
                rx = lx * 0.72 - ly * 0.68
                ry = lx * 0.68 + ly * 0.72
                rz = lz * 1.1 + ry * 0.25
                pos[i, j] = [rx + 0.02, ry + 0.36, rz + 0.16]
                uvs[i, j] = [u * 6.0, v]
                ao = 0.72 + 0.28 * (0.5 + 0.5 * math.sin(b))
                cols[i, j] = [ao, ao, ao]
        m = MeshData()
        m.add_grid(pos, uvs, cols, flip="auto", close_u=True)
        return m

    # Arm + polar mitten with thumb
    def make_arm_prims(side=1):
        sleeve = loft_tube([
            {"y": 0.05,  "rx": 0.088, "rz": 0.092, "ao": 0.85},
            {"y": -0.10, "rx": 0.082, "rz": 0.086, "ao": 0.94, "fold_amp": 0.04, "fold_freq": 4},
            {"y": -0.28, "rx": 0.076, "rz": 0.082, "cz": 0.012, "ao": 0.92, "fold_amp": 0.05, "fold_freq": 5},
            {"y": -0.46, "rx": 0.070, "rz": 0.075, "cz": 0.018, "ao": 0.88, "fold_amp": 0.04, "fold_freq": 5},
            {"y": -0.56, "rx": 0.062, "rz": 0.066, "cz": 0.020, "ao": 0.76},
        ], segs=10, uv_repeats=(1.0, 1.4))
        mitt = loft_tube([
            {"y": -0.54, "rx": 0.066, "rz": 0.072, "cz": 0.020, "ao": 0.75},
            {"y": -0.62, "rx": 0.064, "rz": 0.078, "cz": 0.025, "ao": 0.90},
            {"y": -0.69, "rx": 0.052, "rz": 0.064, "cz": 0.026, "ao": 0.92},
            {"y": -0.72, "rx": 0.005, "rz": 0.005, "cz": 0.026, "ao": 0.90},
        ], segs=10, uv_repeats=(0.8, 0.6))
        mitt.add_box(0.036, 0.065, 0.038, center=(-side * 0.048, -0.61, 0.055), rot_z=side * 0.35, rot_x=-0.3)
        return [(sleeve, "coat"), (mitt, "mitt")]

    # Node table matching makeFigure() hierarchy exactly
    nodes = [
        {"name": "root", "children": [1]},                                                 # 0
        {"name": "body", "translation": [0.0, 0.86, 0.0], "children": [2, 3, 4]},          # 1
        {"name": "legL", "translation": [0.10, 0.0, 0.0], "mesh": make_leg_prims()},       # 2
        {"name": "legR", "translation": [-0.10, 0.0, 0.0], "mesh": make_leg_prims()},      # 3
        {"name": "torso", "mesh": [(torso_coat, "coat")], "children": [5, 10, 11, 12, 13, 14]},  # 4
        {"name": "head", "translation": [0.0, 0.80, 0.0], "mesh": [(make_head_mesh(), "skin")], "children": [6, 7, 8, 9]},  # 5
        {"name": "hood_balaclava", "mesh": [(make_hood_mesh(), "hat")]},                   # 6
        {"name": "hat_cap", "mesh": [(make_cap_mesh(), "hat")]},                           # 7
        {"name": "hat_souwester", "mesh": [(make_hat_mesh(), "hat")]},                     # 8
        {"name": "beard_full", "mesh": [(make_beard_mesh(), "beard")]},                    # 9
        {"name": "scarf_knit", "mesh": [(scarf_m, "scarf")]},                              # 10
        {"name": "pack_canvas", "mesh": [(pack_m, "pack")]},                               # 11
        {"name": "rope_coil", "mesh": [(make_coil_mesh(), "coil")]},                       # 12
        {"name": "armL", "translation": [0.27, 0.58, 0.0], "mesh": make_arm_prims(1)},     # 13
        {"name": "armR", "translation": [-0.27, 0.58, 0.0], "mesh": make_arm_prims(-1)},   # 14
    ]
    export_glb(MDL_DIR / "sailor.glb", nodes)


# ---------------------------------------------------------------------------
# Model 2: The James Caird (22.5 ft clinker-built whaler + McNish whaleback)
# ---------------------------------------------------------------------------
def build_caird_glb():
    MDL_DIR.mkdir(parents=True, exist_ok=True)
    L, B, D, sheer, full = 6.9, 1.85, 0.85, 0.20, 2.4
    H0, H1 = -0.84, -0.60

    def half_w(u):
        return (B * 0.5) * (max(0.0, 1.0 - abs(u) ** full) ** 0.55) + 0.012

    def top_y(u):
        return sheer * u * u

    def depth_at(u):
        return D * (0.78 + 0.22 * (1.0 - u * u))

    # Clinker hull: stepped strakes with subtle lap ridges, outer + inner shell with cockpit AO
    Nu, Nv = 45, 29
    pos_out = np.zeros((Nu, Nv, 3), dtype=np.float32)
    uv_out = np.zeros((Nu, Nv, 2), dtype=np.float32)
    col_out = np.ones((Nu, Nv, 3), dtype=np.float32)

    c_top = np.array([0.58, 0.46, 0.34], dtype=np.float32)  # McNish's unpainted pine topside raising
    c_mid = np.array([0.33, 0.26, 0.21], dtype=np.float32)  # dark weathered hull strakes
    c_bot = np.array([0.22, 0.18, 0.16], dtype=np.float32)  # waterline / anti-fouling

    strakes = 9.0
    for i in range(Nu):
        u = -1.0 + 2.0 * i / (Nu - 1)
        w = half_w(u)
        ty = top_y(u)
        dp = depth_at(u)
        z = u * L * 0.5
        for j in range(Nv):
            s = -1.0 + 2.0 * j / (Nv - 1)
            ab = abs(s)
            # Clinker lap step (each strake overlaps slightly outward)
            lap = ((ab * strakes) % 1.0) * 0.011 * (1.0 - ab * 0.2) * (1.0 - u * u * 0.5)
            y = ty - dp * (1.0 - ab ** 1.72)
            x = s * (w + lap)
            pos_out[i, j] = [x, y, z]
            uv_out[i, j] = [(u + 1.0) * 2.2, ab * 1.5]
            drop = ty - y
            if drop < 0.15:
                c = c_top
            elif drop < 0.52:
                c = c_mid
            else:
                c = c_bot
            ao = 0.72 + 0.28 * ab
            col_out[i, j] = c * ao

    hull_m = MeshData()
    hull_m.add_grid(pos_out, uv_out, col_out, flip=False)

    # Inner hull lining (darker, strong AO down in bilge & under canvas)
    pos_in = pos_out.copy()
    col_in = np.ones_like(col_out)
    for i in range(Nu):
        u = -1.0 + 2.0 * i / (Nu - 1)
        in_hatch = 1.0 if (H0 - 0.06 <= u <= H1 + 0.06) else 0.35
        for j in range(Nv):
            s = -1.0 + 2.0 * j / (Nv - 1)
            pos_in[i, j, 0] *= 0.965
            pos_in[i, j, 1] += 0.015
            ao = (0.20 + 0.55 * (abs(s) ** 1.4)) * in_hatch
            col_in[i, j] = np.array([0.36, 0.28, 0.21]) * ao
    hull_m.add_grid(pos_in, uv_out, col_in, flip=True)

    # Keel, stempost, sternpost, gunwale rub-rails, cockpit ribs, floorboards & coaming
    wood_m = MeshData()
    # Keel spine
    for k in range(16):
        u0 = -0.96 + 1.92 * k / 16.0
        u1 = -0.96 + 1.92 * (k + 1) / 16.0
        um = 0.5 * (u0 + u1)
        ym = top_y(um) - depth_at(um) - 0.03
        wood_m.add_box(0.055, 0.08, (u1 - u0) * L * 0.5 + 0.02, center=(0.0, ym, um * L * 0.5), ao_bottom=0.5)

    # Steamed oak ribs inside cockpit well + floorboards + stone ballast
    for k in range(9):
        ur = H0 - 0.08 + (H1 - H0 + 0.16) * (k / 8.0)
        zr = ur * L * 0.5
        wr = half_w(ur) * 0.95
        tyr = top_y(ur)
        dpr = depth_at(ur)
        for seg in range(8):
            s0 = -0.92 + 1.84 * seg / 8.0
            s1 = -0.92 + 1.84 * (seg + 1) / 8.0
            sm = 0.5 * (s0 + s1)
            ym = tyr - dpr * (1.0 - abs(sm) ** 1.72) + 0.03
            ang = math.atan2(
                (-dpr * (1.0 - abs(s1) ** 1.72)) - (-dpr * (1.0 - abs(s0) ** 1.72)),
                (s1 - s0) * wr,
            )
            ao = 0.35 + 0.45 * abs(sm)
            wood_m.add_box(abs(s1 - s0) * wr + 0.01, 0.032, 0.035, center=(sm * wr, ym, zr), rot_z=ang, ao_bottom=ao, tint=(ao, ao, ao))

    # Cockpit floorboards
    zA, zB = H0 * L * 0.5, H1 * L * 0.5
    zH, lenH = 0.5 * (zA + zB), zB - zA
    deckY = top_y(0.5 * (H0 + H1))
    wH = half_w(0.5 * (H0 + H1)) * 2.0 * 0.86
    for p_i in range(-2, 3):
        wood_m.add_box(0.11, 0.025, lenH * 1.15, center=(p_i * 0.13, deckY - 0.58, zH), ao_bottom=0.35, tint=(0.48, 0.45, 0.42))
    # Thwart bench & heavy hatch coaming frame
    wood_m.add_box(wH * 0.96, 0.04, 0.22, center=(0.0, deckY - 0.24, zB - 0.06), ao_bottom=0.55)
    for zc in (zA, zB):
        wood_m.add_box(wH + 0.08, 0.11, 0.045, center=(0.0, deckY + 0.06, zc), ao_bottom=0.65)
    for sx in (-1.0, 1.0):
        wood_m.add_box(0.045, 0.11, lenH + 0.06, center=(sx * (wH * 0.5 + 0.02), deckY + 0.06, zH), ao_bottom=0.65)

    # Gunwale rails & longitudinal sledge-runner ridgepole supporting canvas
    for i in range(28):
        u0 = -1.0 + 2.0 * i / 28.0
        u1 = -1.0 + 2.0 * (i + 1) / 28.0
        um = 0.5 * (u0 + u1)
        dz = (u1 - u0) * L * 0.5 + 0.015
        for sx in (-1.0, 1.0):
            x0, x1 = sx * half_w(u0), sx * half_w(u1)
            yaw = math.atan2(x1 - x0, (u1 - u0) * L * 0.5)
            wood_m.add_box(0.055, 0.05, math.hypot(x1 - x0, dz), center=(0.5 * (x0 + x1), top_y(um) + 0.015, um * L * 0.5), rot_y=yaw, ao_bottom=0.75)

    # Whaleback canvas decking (fore and aft of cockpit hatch) with subtle rib sag!
    canvas_m = MeshData()

    def build_canvas_section(u0, u1, Nu_c=24, Nv_c=15):
        pos = np.zeros((Nu_c, Nv_c, 3), dtype=np.float32)
        uvs = np.zeros((Nu_c, Nv_c, 2), dtype=np.float32)
        cols = np.ones((Nu_c, Nv_c, 3), dtype=np.float32)
        for i in range(Nu_c):
            u = u0 + (u1 - u0) * i / (Nu_c - 1)
            w = half_w(u) * 0.99
            ty = top_y(u)
            crown = 0.075 * math.sin(min(1.0, (1.0 - abs(u)) * 3.5) * math.pi * 0.5)
            # Subtle scallop sag between underlying deck beams
            beam_rib = math.cos(u * L * 3.2) * 0.008
            for j in range(Nv_c):
                s = -1.0 + 2.0 * j / (Nv_c - 1)
                ridge = (1.0 - abs(s) ** 1.45) * crown
                sag = -beam_rib * (1.0 - s * s)
                pos[i, j] = [s * w, ty + ridge + sag, u * L * 0.5]
                uvs[i, j] = [s * w * 1.4 + 0.5, u * L * 0.7]
                ao = 0.82 + 0.18 * (1.0 - abs(s) * 0.6) - max(0.0, -sag) * 6.0
                cols[i, j] = [ao, ao * 0.99, ao * 0.96]
        canvas_m.add_grid(pos, uvs, cols, flip=True)

    build_canvas_section(-1.0, H0, Nu_c=10)
    build_canvas_section(H1, 1.0, Nu_c=28)

    # Rudder + iron pintles (tiller stays separate node so scripts can steer it!)
    wood_m.add_box(0.048, 0.96, 0.42, center=(0.0, -0.20, -L * 0.5 - 0.16), ao_bottom=0.6)
    wood_m.add_box(0.065, 0.05, 0.18, center=(0.0, 0.10, -L * 0.5 - 0.04), ao_bottom=0.7, tint=(0.35, 0.35, 0.38))
    wood_m.add_box(0.065, 0.05, 0.18, center=(0.0, -0.32, -L * 0.5 - 0.04), ao_bottom=0.6, tint=(0.35, 0.35, 0.38))

    tiller_m = MeshData()
    tiller_m.add_box(0.046, 0.046, 1.04, center=(0.0, 0.0, 0.0), ao_bottom=0.78)

    nodes = [
        {"name": "caird_root", "children": [1, 2, 3, 4]},
        {"name": "hull", "mesh": [(hull_m, "hull")]},
        {"name": "woodwork", "mesh": [(wood_m, "wood")]},
        {"name": "canvas_deck", "mesh": [(canvas_m, "canvas")]},
        {"name": "tiller", "translation": [0.0, top_y(-1.0) + 0.12, -L * 0.5 + 0.38], "rotation": [math.sin(0.06), 0.0, 0.0, math.cos(0.06)], "mesh": [(tiller_m, "wood")]},
    ]
    export_glb(MDL_DIR / "caird.glb", nodes)


if __name__ == "__main__":
    print("Generating seamless PBR textures in public/textures/ ...")
    build_textures()
    print("Generating sculpted low-poly GLB models in public/models/ ...")
    build_sailor_glb()
    build_caird_glb()
    tex_bytes = sum(p.stat().st_size for p in TEX_DIR.glob("*.webp"))
    mdl_bytes = sum(p.stat().st_size for p in MDL_DIR.glob("*.glb"))
    print(f"Done! Textures: {tex_bytes / 1024:.1f} KB, Models: {mdl_bytes / 1024:.1f} KB, Total: {(tex_bytes + mdl_bytes) / 1024:.1f} KB")
