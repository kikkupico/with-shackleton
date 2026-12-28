"""Everything binary that this repository leaves out, fetched from its public source or rebuilt, and checked.

    python3 tools/fetch-data.py                 # what the scenes need: the ground and the stars (290 MB to download)
    python3 tools/fetch-data.py --references    # also the photographs and plates we look at; no scene reads them
    python3 tools/fetch-data.py --check         # only say what is here and whether it is right

Needs numpy, tifffile, imagecodecs and pillow. Files already here are never replaced. The downloaded surveys stay in
data/sources/ (ignored by git) and can be deleted afterwards."""
import hashlib, os, subprocess, sys, tempfile, time, urllib.parse, urllib.request, zipfile
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE); SRC = os.path.join(ROOT, "data", "sources")
DATA = {
    "data/south-georgia.bin": "f7cc09863a73ae55c0bd0b83240a8fb49bac2bab63dd026b223dfb737104e899",
    "data/annenkov.bin": "bee604e5bb324031c3987886268398d87a809987da047a565bda07fcdb78693e",
    "data/point-wild.bin": "28ac240f9e439f48dc82178728e08df2494d7f84c718d06626bc110c6cae310f",
    "data/elephant-island.bin": "d6df7c1fed78c0c6cf05ca5ce31ec85d05ad87ec7b83b71444a7307760cd1b3e",
    "data/stars.npy": "4d6e6a4addb025af3dcc187bc99345574c3a4b357ef421dfddbcb1c57814dd63",
}
GLO = "https://copernicus-dem-30m.s3.amazonaws.com/{0}/{0}.tif"
GLO30 = [GLO.format(f"Copernicus_DSM_COG_10_{t}_DEM") for t in ("S55_00_W038_00", "S55_00_W037_00")]
REMA = "https://pgc-opendata-dems.s3.us-west-2.amazonaws.com/rema/mosaics/v2.0/2m/49_04/49_04_1_2_2m_v2.0_dem.tif"
STARS = "/viz-bin/asu-tsv?-source=V/50/catalog&-out.max=unlimited&-out=HR&-out=RAJ2000&-out=DEJ2000&-out=Vmag"
VIZIER = ["https://vizier.cfa.harvard.edu", "https://vizier.cds.unistra.fr", "https://vizier.nao.ac.jp"]      # mirrors: any will do
SOUTH = "https://www.gutenberg.org/cache/epub/5199/pg5199-h.zip"
PLATES = """049-first-landing-elephant-island 050-three-boats-on-the-beach 053-mount-frank-houlder 054-launching-the-james-caird
055-stancomb-wills 056-nearing-south-georgia-drawing 057-landing-on-south-georgia-composite 058-plan-cave-cove
059-plan-king-haakon-bay 060-plan-cave-berths 062-cliffs-descended-crossing 063-glacier-crossed 064-typical-view-south-georgia
066-panorama-south-georgia 073-marooned-party 074-elephant-island-spit 075-rescue-ship-sighted""".split()
COMMONS = {      # file here: its name on Wikimedia Commons, and the width to ask for (None: as uploaded)
    "photos/1-launch": ("LaunchingTheJamesCaird2.jpg", None),
    "photos/2-farewell": ("Elephant Island party waving goodbye to James Caird state library nsw a423041h.jpg", None),
    "photos/3-endurance": ("Endurance night 1915 SLNSW.jpg", None),
    "photos/4-point-wild": ("Elephant island party.jpg", None),
    "photos/5-south-georgia": ("Hamberg Glacier, Moraine Fjord, South Georgia (4793353614).jpg", None),
    "photos/6-rescue": ("Elephant Isle party being rescued by the tug Yelcho.jpg", None),
    "waves/astern-delaware-ii-ship1175": ("Ship1175 - Flickr - NOAA Photo Library.jpg", 1280),
    "waves/biscay-1940-wea00800": ("Wea00800,1.jpg", 1280),
    "waves/imperator-alexander-gale": ("Imperator Alexander (ship, 1885) - SLV H99.220-2821.jpg", 1280),
    "waves/north-carolina-wea00820": ("Wea00820 - Flickr - NOAA Photo Library.jpg", 1280),
    "waves/sixty-foot-wave-tanker-wea03621": ("Wea03621 - Flickr - NOAA Photo Library.jpg", 1280),
}
at = lambda p: os.path.join(ROOT, p)


def good(p):
    with open(at(p), "rb") as f: return hashlib.file_digest(f, "sha256").hexdigest() == DATA[p]


def get(url, path, tries=4):
    """Download to path, whole or not at all."""
    if os.path.exists(path): return path
    os.makedirs(os.path.dirname(path), exist_ok=True); part = path + ".part"
    for k in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "fetch-data/1.0"}), timeout=60) as r, open(part, "wb") as f:
                size = r.headers.get("Content-Length"); n = 0
                while b := r.read(1 << 20): f.write(b); n += len(b)
            if size and n != int(size): raise OSError(f"cut short at {n} of {size} bytes")
            os.replace(part, path); print("  got", os.path.basename(path)); return path
        except OSError as e:
            if k == tries - 1 or getattr(e, "code", 0) in (403, 404): raise
            time.sleep(6 * (k + 1))      # Commons asks us to slow down now and then


def run(tool, *args): subprocess.run([sys.executable, os.path.join(HERE, tool), *args], check=True)


def ground(tool, urls, names):
    """Fetch the survey, build beside the real files, and move in only what is missing."""
    need = [n for n in names if not os.path.exists(at(f"data/{n}.bin"))]
    if not need: return
    with ThreadPoolExecutor(3) as ex: files = list(ex.map(lambda u: get(u, os.path.join(SRC, u.rsplit("/", 1)[1])), urls))
    with tempfile.TemporaryDirectory(dir=at("data")) as t:
        run(tool, SRC if tool == "build-dem.py" else files[0], t)
        for n in need: os.replace(f"{t}/{n}.bin", at(f"data/{n}.bin"))


def stars():
    if os.path.exists(at("data/stars.npy")): return
    for host in VIZIER:
        try: p = get(host + STARS, os.path.join(SRC, "bsc.tsv"), 1)
        except OSError as e: print("  no answer from", host, e); continue
        if open(p, "rb").read(2000).lstrip().startswith(b"#"): return run("build-stars.py", p)
        os.remove(p); print("  not a catalogue from", host)
    sys.exit("No VizieR mirror gave the star catalogue: try again later")


def references():
    need = [p for p in PLATES if not os.path.exists(at(f"references/south/{p}.jpg"))]
    if need:
        os.makedirs(at("references/south"), exist_ok=True)
        with zipfile.ZipFile(get(SOUTH, os.path.join(SRC, "pg5199-h.zip"))) as z:
            inside = {n.rsplit("/", 1)[-1]: n for n in z.namelist()}
            for p in need: open(at(f"references/south/{p}.jpg"), "wb").write(z.read(inside[p[:3] + ".jpg"]))
    for p, (title, width) in COMMONS.items():
        if os.path.exists(at(f"references/{p}.jpg")): continue
        get("https://commons.wikimedia.org/wiki/Special:FilePath/" + urllib.parse.quote(title.replace(" ", "_")) + (f"?width={width}" if width else ""), at(f"references/{p}.jpg")); time.sleep(2)


if __name__ == "__main__":
    if "--check" not in sys.argv:
        ground("build-dem.py", GLO30, ["south-georgia", "annenkov"]); ground("build-point-wild.py", [REMA], ["point-wild", "elephant-island"]); stars()
        if "--references" in sys.argv: references()
    bad = 0
    for p in DATA:
        s = "missing" if not os.path.exists(at(p)) else "ok" if good(p) else "DIFFERENT from the one the film was made with"; bad += s != "ok"; print(f"{p}: {s}")
    pics = [f"references/south/{p}.jpg" for p in PLATES] + [f"references/{p}.jpg" for p in COMMONS]; print(sum(os.path.exists(at(p)) for p in pics), "of", len(pics), "reference pictures here")
    sys.exit(bad > 0)
