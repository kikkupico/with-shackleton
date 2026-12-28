"""data/stars.npy, for blender/shot_night.py: right ascension, declination (J2000, degrees) and magnitude of every
naked-eye star, from the Yale Bright Star Catalogue, 5th edition (Hoffleit and Warren, 1991; CDS catalogue V/50).
python3 tools/build-stars.py bsc.tsv, where bsc.tsv comes from any VizieR server (tools/fetch-data.py does both):
/viz-bin/asu-tsv?-source=V/50/catalog&-out.max=unlimited&-out=HR&-out=RAJ2000&-out=DEJ2000&-out=Vmag"""
import os, re, sys
import numpy as np
out = []
for l in open(sys.argv[1], encoding="ascii"):
    f = l.rstrip("\n").split("\t")
    if len(f) != 4 or not re.fullmatch(r" *\d+", f[0]) or not f[1].strip() or not f[3].strip(): continue
    h, m, s = map(float, f[1].split()); d, dm, ds = f[2].split(); out.append(((h + m / 60 + s / 3600) * 15, (-1 if d[0] == "-" else 1) * (abs(float(d)) + float(dm) / 60 + float(ds) / 3600), float(f[3])))
a = np.array(out, "f"); np.save(os.path.join(os.path.dirname(os.path.abspath(__file__)), "../data/stars.npy"), a); print(len(a), "stars, magnitude", a[:, 2].min(), "to", a[:, 2].max())
