# The Boat Journey: with Shackleton, 1916

A 360° film, rendered in Blender, of the voyage of the *James Caird* from Elephant Island to South Georgia. It starts as you leave in the boat and stops as you get off her. In each scene you take the place of one of the men, and can look wherever you like. It should look like Frank Hurley's stark black and white expedition plates, but moving at a modern frame rate.

The project began as a three.js web experience. Its code is in the early history (before "Replace the web app with a Blender 360 film"), without its models, textures and other binary files.

## Status

**The Great Wave** has been restaged at midnight, coming from astern, as a flat, low-resolution motion test. `tools/sound.py` is still timed to the older, shorter version. The other scenes exist as short, flat, animated shots, and **The Lee Shore** as a 20 s sphere. The slide and Stromness are built but no longer in the film.

## Render

Needs Blender 5.1, ffmpeg, and Python with numpy and Pillow. `render.py` is set up for Metal GPUs. Output goes to `renders/`, which git ignores.

This repository holds no binary files. Fetch and rebuild them once, after cloning; every file the scenes need is checked against the one the film was made with:

```sh
pip install numpy pillow tifffile imagecodecs
python3 tools/fetch-data.py                                  # the ground and the stars, about 290 MB to download
python3 tools/fetch-data.py --references                     # also the photographs and plates, only to look at
```

Then:

```sh
blender -b --python blender/build_assets.py                 # boat and crew, once (add `-- preview` for test views)
blender -b --python blender/shot_wave.py -- --width 2560 --samples 24    # draft
blender -b --python blender/shot_wave.py -- --width 5760 --samples 64    # full quality (`--front` renders only the view ahead)
python3 tools/grade.py renders/wave.exr renders/wave.jpg --views         # film look, plus flat check views
```

Run one Blender scene at a time: each needs 10–16 GB of memory, and two or more on a 24 GB machine swap to disk and crawl.

## Layout

- `blender/caird.py`, `men.py`: the boat and crew, built in code; canvas and oilskins are settled by cloth simulation
- `blender/great.py`: the giant wave, growing out of that sea: its lip, volumetric white water, spray, and the foam it leaves behind
- `blender/sea.py`: builds the water's surface around the viewer; also the small, quiet water at Stromness
- `blender/ocean.py`: the open sea: a wind-sea spectrum, whitecaps that age into lace, and surf that topples and churns
- `blender/sky.py`, `render.py`, `common.py`: storm sky, Cycles settings, helpers
- `blender/shot_wave.py`: assembles and renders the wave shot
- `blender/act.py`: poses the boat crew (bracing, holding on); hands and feet stay planted
- `blender/mocap.py`, `build_actors.py`, `actors.py`: men who walk and wave, moved by motion capture with clothes simulated as cloth. Rebuild with `blender -b --python blender/build_actors.py -- NAME` (3–6 min each), or `-- --heads NAME` to change only the head
- `blender/poses.py`: the men on the sled, at the oars and in the bows, posed from what their hands and feet hold on to
- `blender/heads.py`, `data/head/`: faces, beards and hats, built on the MakeHuman base head (CC0), kept as text in `head.txt`
- `data/mocap/`: clips from the CMU Graphics Lab Motion Capture Database (mocap.cs.cmu.edu), free for any use; BVH port by Bruce Hahne
- `blender/pointwild.py`: the coast at Point Wild, shared by `shot_beach.py` (down the shingle and into the ferry boat) and `shot_farewell.py`; `blender/wills.py`: the ferry boat, the *Stancomb Wills*
- `blender/shot_farewell.py`, `shot_stromness.py`: Point Wild and the whaling station, flat test shots on real terrain (`--frames 0:192 --out folder` for video) (run `build_cast.py` once first)
- `blender/shot_night.py`: the first night out, under the real sky for that hour, which `blender/heavens.py` works out from `data/stars.npy` (`tools/build-stars.py`)
- `blender/shot_slide.py`: the slide off the Trident at dusk, from the middle of the three (`--back` looks behind)
- `blender/rig.py`: sails, pennant, rudder and steering lines; each scene says what is set
- `blender/cove.py`: Cave Cove, shared by `shot_landfall.py` and `shot_landing.py`
- `tools/pack360.py`, `viewer.html`: join a 360 video with its ambisonic sound, as a tagged file and as one page that plays in a browser
- `blender/collisions.py`: lists what goes through what in each scene, how deep and when. Run it after changing a pose or rebuilding a man
- `blender/collisions_ashore.py`: the same for the landing: men, stones, the ground, and what comes near your eyes
- `blender/collisions_crowd.py`: the same for the men on the beach at the farewell
- `tools/slideshow.py`: the whole script as a captioned slideshow, to judge the flow
- `blender/boat.py`: where each man aboard sits, the oars and their stroke, and how the *Caird* rides an ordinary sea
- `blender/shot_canvas.py`: breakfast under the canvas; `blender/shot_lee_shore.py`: the hurricane off Annenkov Island; `blender/spume.py`: mist, driven rain, seas coming aboard, wet cloth and wood
- `blender/shot_ice.py`: the Scotia Sea, the boat cased in ice; `blender/shot_landfall.py`: in through the reef to Cave Cove
- `blender/dem.py`, `land.py`, `station.py`, `build_cast.py`: map heights; snow, rock, ice, haze and smoke; the station's buildings and ships; posed men in wool
- Every scene except the wave takes `--pano` for the full sphere (level horizon, fixed heading); without it they render flat
- `tools/sound.py`: makes a scene's sound from what happens in it, as 360 ambisonics (AmbiX, 4 channels) and headphone stereo. `python3 tools/sound.py wave --video in.mp4 out.mp4` (run after `shot_wave.py`, which saves the boat's ride). For the lee shore, first run `blender -b --python blender/shot_lee_shore.py -- --sound`, which writes down when things happen (30 s), then `python3 tools/sound.py lee_shore`
- `tools/render.py`: renders a long run in short batches, a new Blender for each, and checks every frame. Use it for anything over about 40 frames: one long session starts drawing whole materials pure black
- `tools/encode.py`: grades a folder of frames into a video (`--pano` for spheres, `--night` for night scenes)
- `tools/film.sh`, then `tools/rough.py`: the rough cut, the whole film flat and small, to judge how it feels
- `tools/flat.sh`: the great wave and the lee shore as sharp flat videos, 1080p with sound (hours of rendering)
- `tools/flatten.py`: a flat video cut from a finished 360 one in seconds, softer, with sound that turns with the view
- `tools/closing.py`: the closing note as white words on black, flat or as a sphere
- `tools/grade.py`: film response, halation and grain; writes 360 metadata into JPEGs
- `docs/script.md`: the seven scenes, whose place you take in each, and the narration
- `data/`: real terrain heightmaps, built by `tools/build-dem.py` (South Georgia and Annenkov Island) and `tools/build-point-wild.py` (Elephant Island)
- `references/`: Hurley's photographs, plates and plans from *South*, photographs of giant waves, fetched by `tools/fetch-data.py --references`. Two flat AI-generated clips, also used only as look references, can't be fetched or remade and aren't published
- `docs/references.md`: what the sources say about each scene, and where the film still differs

## Rules for 360

- The horizon stays level; the camera follows the boat's position but not its tilt.
- One long take per scene. The camera takes one man's place, so that man is never shown, and it moves only as he would.
- No vignettes, frame edges or water on the lens. Grain is sized in degrees.

## Terrain

`data/` holds int16 heightmaps (decimetres, rows north to south) with bounds in JSON, cropped from the Copernicus GLO-30 elevation model (about 30 m) to the South Georgia crossing. Elephant Island comes from REMA instead, at 2 m around Point Wild, with the low shore outlined from Landsat 8: Copernicus is badly wrong there. `tools/fetch-data.py` downloads the tiles and rebuilds the maps. The model is from 2011-2015, and South Georgia's glaciers have retreated a long way since 1916.

Point Wild: Reference Elevation Model of Antarctica (REMA) v2.0, Polar Geospatial Center, University of Minnesota, CC BY 4.0, changed by us as described in `tools/build-point-wild.py`.

Stars: Yale Bright Star Catalogue, 5th edition (Hoffleit and Warren, 1991), from VizieR, CDS, Strasbourg.

Terrain produced using Copernicus WorldDEM-30 © DLR e.V. 2010-2014 and © Airbus Defence and Space GmbH 2014-2018 provided under COPERNICUS by the European Union and ESA; all rights reserved. Place positions © OpenStreetMap contributors (ODbL).

## History

Historical text follows the standard accounts (Shackleton's *South*, Worsley's *Shackleton's Boat Journey*). Where they differ, `docs/references.md` says so and which one the script follows.

## Photographs

Hurley stayed at Point Wild, so no photographs exist of the boat journey or the crossing. The files in `references/photos/` are numbered as below.

| File | Photograph | Source |
|---|---|---|
| 1 | Launch of the *James Caird*, 24 April 1916 (attributed to Hurley) | Shackleton, *South* (1919) |
| 2 | The Elephant Island party waving the boat away, 24 April 1916 | State Library of New South Wales |
| 3 | The *Endurance* at night in the Weddell Sea ice, 1915 | State Library of New South Wales, PXA 715 |
| 4 | The men at Point Wild in front of the boat hut, 1916 | via James Caird Society |
| 5 | Hamberg Glacier, South Georgia, Nov–Dec 1914 | National Maritime Museum, Greenwich |
| 6 | The *Yelcho* offshore as her boat rescues the Point Wild party, 1916 (the rescue was on 30 August) | State Library of New South Wales |

Wikimedia Commons lists all six as public domain (the Hamberg Glacier plate as "no known copyright restrictions"). `tools/fetch-data.py --references` takes them from there; number 2 comes with its black slide mount. Hurley is known to have made composite and retouched prints. None of these records says this one is, but the hand-coloured rescue slide hasn't been checked against the archive's record, because the SLNSW site refused automated access.
