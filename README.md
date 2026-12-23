# The Boat Journey: with Shackleton, 1916

A first-person three.js journey: the voyage of the *James Caird* from Elephant Island to South Georgia, and the crossing of the island's mountains to the whaling station at Stromness. You travel as Frank Worsley, the navigator.

## Run

```sh
npm install
npm run dev        # http://localhost:5173
npm run build      # static build in dist/ (relative paths; serve with `npm run preview` or any static server)
```

## Controls

- **Drag** (mouse or touch) to look around, **wheel** to zoom, **arrow keys** also look
- **Space** or the on-screen button when a prompt appears (every prompt finishes by itself if you leave it)
- **Enter** skips the current line · **1–6** jumps to a chapter · **N** next chapter · **P / Esc** pause · **M** sound

Debug: `?ch=3` starts at a chapter, skipping the title screen; `?speed=4` runs the story faster; `?tier=procedural` switches from the Hybrid PBR/GLB assets to the Zero-Asset procedural fallback; `?grade=0` disables the bleach-bypass filmic grade.

## Chapters

1. **Point Wild**: 24 April 1916, casting off from Elephant Island
2. **The Scotia Sea**: gales, a snatched sextant sight, chipping ice off the boat
3. **The Great Wave**: the giant wave Shackleton described in *South*, then bailing
4. **South Georgia**: kelp and shags, "Land!", the hurricane, landing in King Haakon Bay
5. **The Crossing**: Peggotty Camp, fog, the slide down the slope at dusk, the night march
6. **Stromness**: the 7 a.m. whistle, the waterfall, the walk into the whaling station

## How it's built

- `src/core/`: director (async scripted beats on simulation time), drag-look, WebAudio synthesis (wind, sea, steam whistle, ice, snow), 4× MSAA HDR post-processing (`post.js`: bloom, refractive lens spray, frost, bleach-bypass film grade), UI overlay
- `src/world/`: Gerstner ocean with bathymetry-driven shore breakers and Kelvin boat wake, sky dome with live PMREM environment reflections, real terrain from heightmaps with triplanar PBR shaders and horizon AO (`dem.js`, `terrain.js`, `path.js`), instanced soft-billboard mist/spray/smoke (`weather.js`), presets for light and camera-following shadows, Hybrid `.glb` + PBR props and figures (`assets.js`, `props.js`)
- `src/chapters/`: `sea.js` and `land.js` bases, plus one file per chapter
- `tools/build-dem.py`: builds the heightmaps in `public/data/` from Copernicus elevation tiles
- `tools/build-assets.py`: builds the seamless 512×512 `.webp` PBR textures in `public/textures/` and sculpted `.glb` models (`sailor.glb`, `caird.glb`) in `public/models/` (about 1.1 MB together; if absent or with `?tier=procedural`, `assets.js` falls back to runtime-synthesized PBR maps and procedural meshes)

Sound, sky, sea, weather and props are generated at runtime. Fonts load from Google Fonts, falling back to Georgia and system sans if offline.

## Real terrain

Chapters 1 and 4–6 stand on real ground: the Copernicus GLO-30 elevation model (about 30 m resolution), cropped to the crossing of South Georgia and to Point Wild, and shipped as int16 heightmaps in `public/data/` (about 4.5 MB together). Each chapter loads its heightmap behind the chapter card; if that fails it falls back to procedural ground.

- Each scene has a local frame (`Frame` in `dem.js`): metres from an origin, +z along a chosen bearing. A detailed window of the terrain (3 km) is built around each beat and moved behind the fades between beats; the rest of the heightmap is drawn coarse around it.
- Routes are legs of real lat/lon waypoints. Landmark positions come from OpenStreetMap: Peggotty Bluff, Shackleton Gap, the Trident, Breakwind Ridge, Shackleton Waterfall, Stromness whaling station, Cave Cove and Point Wild. The track follows the ground; only the legs are carved.
- The slide follows the fall line north-east from just below the crest of the Trident: a steady 25–35° slope dropping about 330 m. The real line of the slide is not recorded.
- Where the 30 m grid is too coarse for the story, the scene says so in the code: the waterfall's ~30 ft step is added to the track, shingle beaches are shaped at the Point Wild camp and the Cave Cove landing, and the Stromness buildings keep their layout but follow the real shoreline.
- The elevation model is from 2011–2015. South Georgia's glaciers have retreated a long way since 1916, so ice fronts and some snowfields would have looked different then.

To rebuild the heightmaps, download the tiles listed in `tools/build-dem.py` and run it with `tifffile`, `imagecodecs` and `numpy`.

Terrain produced using Copernicus WorldDEM-30 © DLR e.V. 2010-2014 and © Airbus Defence and Space GmbH 2014-2018 provided under COPERNICUS by the European Union and ESA; all rights reserved. Place positions © OpenStreetMap contributors (ODbL).

Historical text follows the standard accounts (Shackleton's *South*, Worsley's *Shackleton's Boat Journey*). Where accounts differ, as with Sørlle's words at Stromness, the captions say so.

## Photographs

Each chapter ends on one of Frank Hurley's expedition photographs (`public/photos/`, captions in `src/chapters/photos.js`). Space, Enter or a click moves on; otherwise it stays for 11 seconds. Hurley stayed at Point Wild, so no photographs exist of the boat journey or the crossing. Those chapters end on the men left behind, the *Endurance* in 1915 and a South Georgia glacier Hurley photographed in 1914, and the captions say so.

| Chapter | Photograph | Source |
|---|---|---|
| 1 | Launch of the *James Caird*, 24 April 1916 (attributed to Hurley) | Shackleton, *South* (1919) |
| 2 | The Elephant Island party waving the boat away, 24 April 1916 | State Library of New South Wales |
| 3 | The *Endurance* at night in the Weddell Sea ice, 1915 | State Library of New South Wales, PXA 715 |
| 4 | The men at Point Wild in front of the boat hut, 1916 | via James Caird Society |
| 5 | Hamberg Glacier, South Georgia, Nov–Dec 1914 | National Maritime Museum, Greenwich |
| 6 | The *Yelcho* offshore as her boat rescues the Point Wild party, 1916 (the rescue was on 30 August) | State Library of New South Wales |

Wikimedia Commons lists all six as public domain (the Hamberg Glacier plate as "no known copyright restrictions"). They were taken from there and resized to at most 1600 px. Hurley is known to have made composite and retouched prints. None of these records says this one is, but the hand-coloured rescue slide hasn't been checked against the archive's record, because the SLNSW site refused automated access.
