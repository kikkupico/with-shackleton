"""Join a 360 video with its ambisonic sound, marked so players and YouTube know what they are:
python3 tools/pack360.py silent.mp4 ambix.wav out.mov [out.html [title]]
("-" instead of ambix.wav: no sound)

The picture is tagged as a full sphere (both the older XML tag and the newer sv3d box), the
four sound channels as first-order AmbiX (SA3D). Sound stays uncompressed: AAC would treat
the channels as loudspeakers and may shuffle them. out.html is one self-contained page that
plays it in a browser: drag to look, and the sound stays put as you turn."""
import base64, os, struct, subprocess, sys

XML = b"""<?xml version="1.0"?><rdf:SphericalVideo xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#" xmlns:GSpherical="http://ns.google.com/videos/1.0/spherical/"><GSpherical:Spherical>true</GSpherical:Spherical><GSpherical:Stitched>true</GSpherical:Stitched><GSpherical:StitchingSoftware>Blender</GSpherical:StitchingSoftware><GSpherical:ProjectionType>equirectangular</GSpherical:ProjectionType></rdf:SphericalVideo>"""


def box(kind, body): return struct.pack(">I", len(body) + 8) + kind + body
def full(kind, body): return box(kind, bytes(4) + body)


UUID = box(b"uuid", bytes.fromhex("ffcc8263f8554a938814587a02521fdd") + XML)
SPHERE = full(b"st3d", b"\0") + box(b"sv3d", full(b"svhd", b"Blender\0") + box(b"proj", full(b"prhd", bytes(12)) + full(b"equi", bytes(16))))
AMBIX = box(b"SA3D", struct.pack(">BBIBBI4I", 0, 0, 1, 0, 0, 4, 0, 1, 2, 3))


def boxes(b):
    i = 0
    while i + 8 <= len(b):
        n, kind = struct.unpack(">I4s", b[i:i + 8]); assert 8 <= n <= len(b) - i, (kind, n); yield kind, b[i + 8:i + n]; i += n


def edit(b, video=None):
    """Rebuild moov, adding the tags. All sample data lies before moov, so no offset moves."""
    out = b""
    for kind, body in boxes(b):
        if kind == b"trak":
            v = b"vmhd" in body; body = edit(body, v) + (UUID if v else b"")
        elif kind in (b"mdia", b"minf", b"stbl"): body = edit(body, video)
        elif kind == b"stsd":
            entry = body[8:]; n, name = struct.unpack(">I4s", entry[:8]); assert n == len(entry), "one sample entry expected"; body = body[:8] + box(name, entry[8:] + (SPHERE if video else AMBIX))
        out += box(kind, body)
    return out


if __name__ == "__main__":
    src, wav, dst, *page = sys.argv[1:]; title = page.pop(1) if len(page) > 1 else "The Great Wave"; tmp = dst + ".tmp.mov"
    sound = [] if wav == "-" else ["-i", wav, "-map", "0:v", "-map", "1:a", "-c:a", "pcm_s16le", "-shortest"]
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", src, *sound, "-c:v", "copy", tmp], check=True)
    with open(tmp, "rb") as f, open(dst, "wb") as g:
        while head := f.read(8):
            n, kind = struct.unpack(">I4s", head); wide = f.read(8) if n == 1 else b""; left = (struct.unpack(">Q", wide)[0] - 16) if wide else n - 8
            if kind == b"moov": seen = True; g.write(box(kind, edit(f.read(left)))); continue
            assert "seen" not in globals() or kind != b"mdat", "moov must come last"
            g.write(head + wide)
            while left: b = f.read(min(left, 1 << 22)); assert b; g.write(b); left -= len(b)
    os.remove(tmp)
    for p in page:
        t = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "viewer.html")).read()
        t = t.replace("@TITLE@", title).replace("@HINT@", "No sound yet. Tap or click to begin." if wav == "-" else "Put on headphones, then tap or click to begin.")
        for k, f in (("@VIDEO@", src), ("@SOUND@", wav)): t = t.replace(k, "" if f == "-" else base64.b64encode(open(f, "rb").read()).decode())
        open(p, "w").write(t)
