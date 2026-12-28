# What the sources say

The film is grounded in these. Each scene lists what the record says, and where our version still differs.

## Sources

| Source | What it gives | Rights |
|---|---|---|
| Shackleton, *South* (1919), [Project Gutenberg 5199](https://www.gutenberg.org/ebooks/5199) | The main text for every scene. Its plates go in `references/south/` (`tools/fetch-data.py --references`), numbered as in that edition | Public domain in the USA |
| Worsley, *Shackleton's Boat Journey* (Birlinn ebook, 2012, ISBN 9780857905468) | The viewer's own account of every scene. Written years later, and it disagrees with *South* in places | Bought copy, kept out of this repository. Facts only, in our words. Worsley died in 1943, so his text should be free in the EU and UK; it may be protected in the USA. Check before quoting him in the film |
| Hurley's photographs, `references/photos/` | Faces, clothes, boat, beach | Listed as public domain by Wikimedia Commons (see README) |
| Large waves photographed from ships, `references/waves/` | How a wave of this size is shaped | NOAA photographs (US government) and one State Library Victoria print, all listed as public domain by Wikimedia Commons |
| [REMA](https://www.pgc.umn.edu/data/rema/) v2.0, Polar Geospatial Center | The ground at Point Wild | CC BY 4.0: must be credited in the film |
| [Landsat 8 picture of Elephant Island](https://commons.wikimedia.org/wiki/File:Elephant_Island_by_Landsat_8.jpeg) | The outline of the spit and rocks | Public domain |
| Modern photographs of [Point Wild](https://commons.wikimedia.org/wiki/Category:Point_Wild) | The shape of the rocks and the ridge | Creative Commons, so linked and not copied here |

Hurley died in 1962. His photographs are public domain in Australia and, where published before 1931, in the USA. Much of the EU protects them until the end of 2032. We use them to look at, not in the film; showing one on screen in the EU would need checking first.

## Photographs matched to our ground

The skyline of each photograph was traced, and our ground searched for the camera that best reproduces it. Pictures are 1280 wide; the miss is the typical distance between the two skylines. The modern photographs are Creative Commons, so linked and not copied here.

| Photograph | Camera (lat, lon, looking) | Miss |
|---|---|---|
| [Stromness beach, SeMo-151](https://commons.wikimedia.org/wiki/File:SeMo-151_(49435333301).jpg) | -54.1569, -36.7100, 212° | 5 px |
| [Stromness valley, 9SC9245](https://commons.wikimedia.org/wiki/File:2024_Stromness_-_by_2eight_-_9SC9245.jpg) | -54.1529, -36.7212, 127° | 3 px |
| [First Glimpse](https://commons.wikimedia.org/wiki/File:First_Glimpse_(199561135).jpeg) | -54.1516, -36.7429, 112° | 11 px, camera held near its GPS tag |
| [Point Wild, 6019044525](https://commons.wikimedia.org/wiki/File:Point_Wild,_Elephant_Island_(6019044525).jpg) | -61.0993, -54.8668, 135° | 12 px, upper mountain only |
| `photos/2`, the farewell | -61.1003, -54.8596, 87° | placed by eye from the outlines |

Not used: Worsley's *Endurance* (1931). No free, lawful copy was found online.

## Point Wild, 24 April 1916

- "A moderate westerly breeze." They set the jib, cut the painter and "moved away to the north-east". (*South*)
- Those left behind were "a pathetic little group on the beach, with the grim heights of the island behind them and the sea seething at their feet, but they waved to us and gave three hearty cheers." (*South*)
- `south/054`, `photos/1`: two bare masts, canvas deck, long oars; low rocks capped with snow just off the beach; short, broken, foam-streaked water close in.
- `photos/2`: breakers seen from the land curl towards the beach. From the boat we see their backs.
- **Ours:** all three sails, the yoke lines and the pennant, shaped after `south/056`.
- **Ours:** the men wear loose belted smocks, knitted helmets, caps and hoods, after the group photograph on Elephant Island (`south/073`) and the launch and farewell pictures.
- **The place** is now the real one. The Copernicus height map is badly wrong on this coast, so the ground comes from REMA (2 m), with the spit, the headland's foot and the rock tower outlined from Landsat 8. Their heights are judged from photographs.
- `photos/2` was taken from the east side of the spit, looking about east. `photos/1` fits the same beach, looking north past the tip.
- **Ours:** the men wave with their arms at full stretch and stand in knots, after `photos/2`. The movement is recorded from real people, then carried higher. The peak is dark rock with snow on its ledges, after `south/053`.
- **Still differs:** Hurley's far coast looks lower than the survey says, perhaps because haze or cloud hides the tops. The rock tower is a little too large. In `photos/2` the snow comes lower down the beach.
**Worsley adds:**
- They left at 12.30 p.m. in sunshine, with a fresh west wind and a sparkling sea. The surf had dropped to a moderate surge after a week of heavy breakers, then rose a little.
- They set sail, then let go the mooring line. She heeled a little and made nearly three knots. No rowing until they met the ice two hours later.
- Cheering and waving came from the beach and from the other boats, and the men in the *Caird* shouted back.
- The *Caird* was moored off the beach and loaded by the other two boats. Shackleton came aboard last, after his final words with Wild; there were a few handshakes, then they set sail and let go the line. (**Ours:** which boat brought him, that she came bow first, and who hoisted the sail.)
- **Ours:** we show four of the six as they leave, and leave two under the deck. The accounts only put Worsley and McCarthy there earlier, baling and stowing.
- The *Stancomb Wills*: 20 ft 8 in long, 5 ft 6 in wide. Ours has the *Caird*'s lines made smaller, painted white as in `south/055`.
- Three sails: jib, standing lug, small mizzen. A little blue pennant at the masthead. The boat was steered with yoke lines, not a tiller, because the mizzen was in the way.

## The first night, 24–25 April 1916

- They were clear of the ice just before dark. The wind went round to the south-east, on the starboard quarter, and they steered due north. (Worsley)
- The other four were sent below. Worsley steered, Shackleton beside him, close together for warmth. By midnight the sea was rising and every other wave came over. Cold and clear; they steered by the stars, the Southern Cross high overhead. Shackleton had an arm over his shoulder, rolled cigarettes for them both and they smoked all night. He said he knew nothing about boat sailing, and laughed. (Worsley)
- By daybreak they were 45 miles from Elephant Island. (Worsley) We put them 30 miles out at midnight.
- **The sky is worked out** for 60.6° S, 54.9° W at midnight by the sun (`blender/heavens.py`): the Cross 77° up; a half moon risen about an hour and a half before, 12° above the sea a little south of east; Antares in the north-east. Worsley does not mention the moon.
- Stars: Yale Bright Star Catalogue, 5th edition (Hoffleit and Warren, 1991), through VizieR, CDS, Strasbourg. The faintest dust of stars in the Milky Way and the shape of its dark lanes are painted by us. Bright stars are drawn larger than life, so that they read on a screen.
- **Ours:** his arm is behind your back, not over your shoulder, because your own body is never shown.

## Scotia Sea, days 5 and 6

- Lying to a sea anchor in a south-westerly gale, bows to the sea; ice on "bows, sides, and decking". They crawled out in turns, "chipping and picking at it with the available tools". (*South*)
- The spare oars, "encased in ice and frozen to the sides of the boat", and two sleeping bags went overboard. (*South*)
**Worsley adds:**
- Sails were rolled up and stowed below to keep ice off them. Ice lay 15 inches thick over the whole boat, like a turtle's back, with slush on top.
- A man chopped a hold for his hand, then for his knee, then worked four or five minutes before sliding back. They did this three times in 48 hours, once almost in the dark.
- Two oars went overboard. The other two were lashed as rails, one each side, from the main shrouds to the mizzenmast, 18 inches above the deck.
- A cake of ice on the painter swung until it sawed through the rope, and they lost the sea anchor.
- Ordinary heavy-gale seas there: 40 to 50 ft and more from crest to hollow, moving at up to 25 mph.
- Albatrosses followed the boat most days.

## The Great Wave, midnight, 5 May 1916

- The gale had shifted from north-west to south-west that afternoon: "a tremendous cross-sea". (*South*)
- Shackleton was at the tiller and saw "a line of clear sky between the south and south-west", which was "the white crest of an enormous wave ... a mighty upheaval of the ocean, a thing quite apart from the big white-capped seas". (*South*)
- "We felt our boat lifted and flung forward like a cork in breaking surf." (*South*)
- **No height is given.** Ours is 18 m (60 ft), our own choice: more than three times the sea around it, and the size of the wave in `waves/sixty-foot-wave-tanker-wea03621.jpg`, which came out of 25 ft seas. It travels at 20 m/s, the speed of a wave about 250 m long in deep water.
- `waves/`: a wave this size is a wall across the whole view, its face netted with fine foam, breaking in patches along the top.
- `south/056`, "drawn from material supplied by the Boat Party": the men's own idea of the seas; the boat runs under a mainsail and a small mizzen.
- The moon was about four days old and had set, so apart from the crest it was close to black.
- Our staging follows this: midnight, Shackleton alone at the tiller facing us, the wave from astern and a little off the quarter. He takes the crest for clear sky, calls out, looks again, shouts.
- **Our choices:** a little more light than there can have been, so the crest and the man can be seen; you are at the opening of the canvas, looking aft at him.
- **Ours:** reefed main and jib, as he describes for a gale, and no mizzen.
**Worsley adds:**
- **He was not on deck.** Shackleton had just relieved him at midnight. He crawled into his bag, fell asleep, woke, heard both shouts, and was crawling out when the sea struck. Only Shackleton saw it come.
- Snow squalls and a heavy cross sea; both men were drenched at the change of watch.
- They bailed like madmen for five minutes, unsure of living; clearing the boat took nearly an hour.
- He later wondered whether a capsizing iceberg had caused it.
- **The date is uncertain.** His day count puts it on the night of 2–3 May; elsewhere he says six nights before the landing, which is 4–5 May. *South* says 5 May.
- **Our choice:** you take the place of a man who has put his head out of the canvas in time to see it.

## Landfall, dusk, 10 May 1916

- Shackleton "stood in the bows directing the steering as we ran through the kelp and made the passage of the reef. The entrance was so narrow that we had to take in the oars, and the swell was piling itself right over the reef into the cove". (*South*)
- `south/058`: the cove is 70 yards wide at the mouth and 180 yards deep, with a beach of about 90 yards. Its cliffs are 90–100 ft at the mouth and 60 ft by the beach.
- **Ours** is shaped from this plan. The beach is only 60 yards in from the gap, as Worsley has it, where the plan suggests more. A little more light than there can have been.
- **Still differs:** the shot ends before the boat touches; the sail is already down when they pass the gap, where Worsley lowers it just after; the stream cannot be seen.
**Worsley adds:**
- They sailed in between rocks off both headlands, so close that the oars fouled the kelp on both sides. Then they lowered the sail and pulled about 60 yards to the beach.
- The cliffs were about 80 ft. This agrees with Shackleton's plan.
- The beach was boulders, not shingle, and it was dark by the time they reached it. Fresh water ran in pools at the south-west corner.
- About 80 yards across the boulders was the cave: an undercut cliff behind a row of icicles 15 ft long.

## The slide, 19 May 1916

- They cut steps until the snow softened, then "unroped and slid in the fashion of youthful days ... at least 900 ft. in two or three minutes", with fog on the ridge behind. (*South*)
**Worsley adds:**
- It was already dark below, with fog behind. The gap was a ridge of ice so sharp that they sat astride it.
- Shackleton cut steps down about 200 yards first. Each man coiled his share of the rope under himself. Worsley sat behind Shackleton holding his shoulders, Crean behind Worsley, struggling to keep the adze from swinging round. This settles the seating in our narration.
- The first thirty seconds were the most frightening of his life. The slope then curved out into a bank of soft snow, and they shook hands.
- He guessed a mile, and 2,000 to 3,000 ft of height. *South* says at least 900 ft. The script now gives *South*'s figure.
- He says about 90 ft of rope; *South* says fifty feet when knotted. They used sledge laths as walking sticks.
- The full moon rose behind the ridge at about 7 p.m., after the slide.

## Stromness, 20 May 1916

- About 1.30 p.m. they saw a whaling boat entering the bay 2,500 ft below, then "the masts of a sailing-ship lying at a wharf", "minute figures", and "the sheds and factory". (*South*)
- At the waterfall, 25 or 30 ft, Crean was lowered first, then Shackleton went, and Worsley came last. (*South*)
- No public-domain photograph of the station in 1916 has been found yet.
**Worsley adds:**
- **Ours, checked against modern photographs:** the mountains and bay line up. The slopes have near-level bands of rock with loose stone below, as in the photographs, under May snow. Two of our sheds look too big and too near the beach.
- At 1.15 p.m. they stood on a summit he puts at 3,000 ft. Cloudy, moderate southerly wind. Two whalers were steaming across the bay, tiny as insects, and part of the station was in view. He yelled and waved; nobody saw.
- Ours: the 75 seconds are the last real slope behind the station on the survey, about 46 m of it at a tired 0.6 m/s, from 18 m above the sea down to the flat. The snowdrift on it, the few outlying houses and the whale bones are invented.
- The waterfall: he says about 50 ft, and the order Shackleton, Crean, Worsley last. *South* has Crean first. Both put Worsley last. The script now only mentions the fall.
- The rope was not tied to a boulder. It was laid over a bulge in the rock with the end stamped into a hollow, and it jammed.
- They reached the station at 3 p.m. The first man they met was wheeling a barrow. The two who ran were lads of 17 or 18. *South* says small boys of ten or twelve, met first.
- Closing note: the war exchange is from *South*. Worsley has the rest: 3 p.m.; nobody recognised them; he sailed that same night in the whaler *Samson* for the three men under the boat; the four ships were *Southern Sky*, *Instituto de Pesca No. 1*, *Emma* and *Yelcho*, the first three stopped by ice.
- The manager did not know them. Neither book has "Who the hell are you?" or anyone weeping, so both are out of the script. *South* gives: "My name is Shackleton," then "Tell me, when was the war over?" and "The war is not over".

## Under the canvas

From Worsley, *Shackleton's Boat Journey*, in our own words:

- Two spaces. The bows, seven feet long and five feet wide narrowing to a point, for sleeping, reached by squirming between the ballast and a thwart, past the mast. And the "saloon" amidships, the widest part, where everyone ate.
- Bags lay on food boxes with sharp corners; the ballast was stones and shingle. There was not enough headroom to sit upright.
- Crean cooked, first lighting the Primus at daylight. He and Worsley sat back to side and jammed it between their feet; a third man helped steady the pot. Reindeer hair from the moulting bags choked the burner and got into the food.
- Everything inside was wet; ice formed on the inside too. Faces and hands were black with soot and blubber.
- **Our choices:** your place is the third man's (McCarthy). The stowed sail, kit bags and hanging socks are guesses. Box lids and sledge runners under the canvas are recorded.
- **Still differs:** the hoosh is stirred with a plain spoon and ladled off screen; nobody is seen filling the mugs.

## Real heavy seas, on film

Watched on YouTube on 26 December 2026, as stills a second or more apart; nothing downloaded or copied. Heights and winds are the uploaders' own.

- [HMNZS Otago, Southern Ocean](https://www.youtube.com/watch?v=ET9nv1jpghY) ("20m swells", 80 km/h). One great wave from first sight to the bow in about 9 s. It does not break all along: ragged white patches with dark water between. The face is combed from top to bottom with thin foam lines, and carries torn sheets of old foam. The top metre or two lets the light through. One second after it strikes there is nothing but pale grey, for several seconds.
- [Blizzard, hove to in the Southern Ocean](https://www.youtube.com/watch?v=CJMIBbt2svo) (about 40 knots, seas 3-4 m). The nearest to the Caird's view. A crest breaks as a narrow, sharp lip that runs sideways along the wave and pours down in tongues; in about 4 s it is a patch of torn lace. Behind it the back of the wave is drawn with fine lines of foam, all one way. Most of the sea has no white at all.
- [Clipper race yacht, Uruguay to Cape Town](https://www.youtube.com/watch?v=QLDdwFz5WL8). From low down the next wave hides the horizon.
- [A Russian ship in the Drake Passage](https://www.youtube.com/watch?v=-Veeqf3ef2s) ("at least 10m"). Spray from the bow is one solid white sheet, then mist; single drops are hardly seen.

**Against ours:** the white-out at the strike is right. Wrong: whitecaps are round white blobs lying flat, where they should be lips, tongues and lines; the great wave's break is one cauliflower mass, and its face is too bare; blown spray reads as separate dashes, like snow, where it should be mist.

## The replica at sea

*Shackleton: Death or Glory* (2013, episode 1): a replica *Caird* sailed the same route, with period clothes and gear. Watched, not copied. It is the only modern film we use as reference; dramas and docudramas are not.

- Cooking inside (about 0:30:00): daylight from the hatch, thick steam off a big pot, pale smocks against the dark, bags heaped along the side.

## The lee shore, 9 May 1916

From Worsley, and Shackleton's *South*, chapter 9; in our own words:

- By noon the gale was at hurricane force from the south-west, driving them at the coast. Shackleton called it one of the worst any of them had known. They fought it at its height for nine hours; it eased soon after the danger passed.
- After dark, a pale snow peak over black cliffs and rocks, with a line of breakers along the foot. The boat heeled over on each crest and was nearly becalmed in each trough.
- One steered, three pumped, one bailed with the two-gallon pot, one stood by, changing every hour. Water squirted in through the bow planks.
- The pin of the mast clamp was found almost out afterwards. A 500-ton steamer was lost with all hands in the same storm.
- Our place: about 90 m off the north-west shore of Annenkov Island, closing to about 80 m, where the surveyed ground climbs some 30 degrees overhead; heading south-east with the wind on the starboard beam. The island is the Copernicus survey; it is too coarse for the foot of the cliffs, so their lowest 25 to 40 m are ours, and everything above is the survey. How close they really came is not recorded in metres.
- The pump: made by McNish from the brass casing of the ship's Flinders bar; one man held the tube down in the bilge water while another worked the plunger. You hold the tube. The canvas hose over the side is our guess. Two of the six are not seen: they are under the canvas. Reefed lug, jib and mizzen were set.
- By day he describes torn, racing cloud; one line of breaking seas behind another to windward; their tops cut off by the wind, the mist filling the hollows; foam drawn into lines over all the water; seas that swept her from end to end and struck like a stone wall. The scene is built from these.
- Wave size here is ours: significant height 9 m, the biggest about 14 m from trough to crest, kept below the great wave of 5 May. He gives no figure for this day.
- No lightning or thunder is mentioned in either account, so there is none in the scene.
