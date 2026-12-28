# Playable City: Nantes first

Project plan, 26 December 2026. Approved. Phases 0 to 3 are done.

## 1. Scope

| Topic | Decision |
|---|---|
| City | Nantes (whole municipality, 65 km²), then other cities through the same pipeline |
| Gameplay | Driving and walking, third-person view |
| Loop | One mechanic: reach a real place (see section 2) |
| Platform | Browser, Three.js. Computers first, phones and tablets since the owner asked for them |
| Style | Semi-realistic: real heights, real street plan, generic facades |
| Players | Solo |
| Ambition | Polished personal demo, zero budget, free data and assets |
| Language | Repository and in-game text in English |
| Principle | KISS: the simplest thing that plays |

**Out of scope for the first version**: traffic, pedestrians, police, combat, money, interiors, multiplayer, online saves. The day/night cycle and touch screens were added on the owner's request after phase 3.

The streets will therefore be empty. This is the most visible trade-off; traffic is the first candidate for later.

## 2. The game

1. The player starts on foot, next to a car, in the city centre.
2. A beacon appears on a real place (cathedral, Place Royale, Lieu Unique...) with its name and distance.
3. They get there however they like. One key to get in or out of the car. Some beacons can only be reached on foot.
4. On arrival: time shown, best time kept in the browser, next beacon.

No failure state, no complex menus.

## 3. Data (checked on 26 December 2026)

| Need | Source | Finding |
|---|---|---|
| Buildings | IGN BD TOPO | About 156,000 in the rectangle around Nantes (neighbouring towns included). In a sample of 5,000 central buildings: height filled in for 99%, roof altitudes 90%, materials 52% |
| Roads | IGN BD TOPO | About 55,000 segments in the same rectangle, with width, lanes, direction |
| Terrain | IGN LiDAR HD terrain model | Tested on 1 km² of the centre: 100% coverage |
| Water, vegetation | IGN BD TOPO | Areas available |
| Trees and lawns everywhere | IGN height survey (LiDAR HD) and infrared aerial photos | National: finds trees no inventory lists, private gardens included |
| Roof material | IGN aerial photos | Slate, tiles, zinc or gravel, from the colour of each roof |
| Public trees | Nantes Métropole tree inventory | 124,583 trees across the metropolitan area: position, species, height range, crown |
| Game places | IGN BD TOPO | 1,652 named places in the rectangle, 89 in the pilot area |

**Licence**: Licence Ouverte for all of these. Free to use; sources must be credited.

**Main gap**: no public textured 3D model of Nantes was found, so roofs and facades are generated. In return, everything except the trees is national data, so the pipeline carries over to any French city.

**OpenStreetMap**: not used at first. Its licence (ODbL) adds sharing obligations.

## 4. Architecture

Two programs that share files. No server.

```
playable-city/
  cities/nantes.toml      municipality code, pilot area, chosen places
  pipeline/               Python (uv): public data to tiles
  models/                 scripts that make the textures (Blender, Python)
  game/                   TypeScript, Vite, Three.js, Rapier
    public/textures/      ground, walls, roofs, facades, leaves, sky
    public/cities/nantes/ generated tiles + index.json
```

| Choice | Reason |
|---|---|
| Our own 250 m tiles, one merged mesh each | Few draw calls, simple loading. 1,188 tiles for the municipality |
| One material for the whole city | Every vertex says which texture and facade style it wears; the shader picks windows, doors and shops |
| `WebGLRenderer`, not `WebGPURenderer` | One published test (r183, 4,000 objects) measured 4.5 ms against 9.7 ms of CPU per frame. Single report, no fix announced in the thread. Measure again only if needed |
| Rapier for physics | Three.js ships official car and character examples |
| Collisions loaded only around the player | Constant memory and cost whatever the city size |
| Coordinates shifted to a local origin | National coordinates are too large for GPU precision; everything would shake |
| Simulation separate from display | Driving and walking are tested without a browser |
| Scripted Blender, facade parts only | Landmarks are short Python functions in the pipeline: same format, same material, no extra files |
| No React, entity framework or database | Not needed at this size |

**Buildings**: footprint extruded to the bottom of the roof; pitched roof up to the ridge when the footprint is simple, flat roof otherwise. Facade picked from a small atlas by use, material and number of floors.

## 5. Phases

Each phase ends with something to play and a decision: continue, fix or cut.

### Phase 0: the feel
Grey ground, a few boxes, a car, a character, one key to switch.
- **Done when**: driving and walking feel good with no scenery at all.

### Phase 1: Nantes in grey
Pipeline on the 1 km² pilot area (cathedral, Place Royale, Bouffay, city hall): terrain, roads, 2,029 buildings with roofs, collisions.
Then the whole municipality generated once, unpolished, to measure size and frame rate before investing in visuals.
- **Done when**: the area is recognisable from the car, and the numbers show the whole city fits.

### Phase 2: the look
Facades, roofs, roads and pavements, trees, the Loire, light and shadows. Pilot landmarks modelled separately.
- **Done when**: the look is approved against photos of the same spots, on foot and by car.
- **Fallback**: if facades stay dull up close, commit to a more drawn style.

### Phase 3: the full game, small
Beacons, 10 to 15 places, display, sounds, start screen.
- **Done when**: someone new plays ten minutes without explanation.

### Phase 4: the whole city
Progressive loading, simplified distant tiles, fixed bridges and quays, major landmarks, about thirty places.
- **Done when**: crossing the city north to south by car shows no visible hitch.

### Phase 5: polish and sharing
Credits, quality setting, publishing. Cloudflare's free plan accepts 20,000 files of up to 25 MiB, which fits the planned tiles.
- **Done when**: a link is enough to play.

### Phase 6: second city
New file in `cities/`, run the pipeline, touch up.
- **Done when**: it plays with no change to the game code.

## 6. Targets

| Measure | Target |
|---|---|
| Frame rate, 1080p, RX 9060 XT | 60 fps |
| Download before playing | Under 50 MB |
| Stalls while travelling | No frame above 50 ms |

Phase 1 measurements meet all three, before textures and trees (see the log).

## 7. Working method

1. Claude builds the step.
2. Claude checks it: simulation tests, then a scripted session in Chrome (screenshots, frame time, errors).
3. The owner plays for five minutes, with three precise questions at most.
4. The owner decides: continue, fix, cut.
5. Git commit, next step.

**KISS rule**: a new idea goes on the "after phase 5" list unless it replaces something.

## 8. Risks

| Risk | Answer |
|---|---|
| Repetitive facades seen on foot | Judged early, in phase 2, on 1 km²; fallback planned |
| Wrong roofs on complex buildings | Flat roof by default; large buildings fixed by hand |
| Bridges, quays, tunnels sitting badly on the terrain | One manual corrections file per city |
| Whole city too heavy | Measured in phase 1, before the visual work |
| Recent protected works (Grand Éléphant, Buren's rings, the memorial, recent buildings) | Simplified evocations, not copies. Check the rules again before phase 5 publishes anything |

## 9. Phase log

**Phase 0** (26 December 2026). Measured in simulation: 0-50 km/h in 2.3 s, 80-0 km/h in 24.5 m, turning circle 9.2 m, run 4.5 m/s, sprint 7.5 m/s, jump 0.9 m. In Chrome at 1080p on the RX 9060 XT: median frame 2.3 ms, 99% under 3.4 ms, about 120 draw calls.

**Phase 1** (26 December 2026). The whole municipality is generated: 1,188 tiles, 86,302 buildings, 11.9 million triangles, in about two minutes from 42 MB of cached source data.

| Measure (1080p, RX 9060 XT) | Result |
|---|---|
| Size | 375 MB raw, about 137 MB with gzip; the tiles around the start are 6.8 MB with gzip |
| Time before playing, from the local disk | 1.7 s |
| Crossing the centre and the Loire at 144 km/h, 1.8 km | median frame 1.3 ms, 99% under 3.5 ms, worst 19.3 ms, none above 50 ms |
| Loaded at most at once | 53 tiles shown, 8 solid, 55 draw calls |

The whole city fits, so simplified distant tiles are not needed for now. To check again after phase 2.

Found on the way:
- The bare-earth survey removes bridge abutments, which left 51 of 362 bridge ends 3 m or more off the ground. Rebuilt from road altitudes; 21 remain, for phase 4. Three Loire bridges are driven end to end in the tests.
- The Tour Bretagne has contradictory altitudes in BD TOPO (107 m high, roof at 22 m). When they disagree, the height wins.
- Water carries nobody: whoever falls in comes back to the last street.

Known gaps, for phase 4: tunnels are missing (700 m of road), 3.7 km of the 1,660 km of roads run through buildings (covered passages), churches are plain blocks until the landmarks are modelled, roads have no separate tramway.

**Phase 2** (26 December 2026). Facades, roofs, paving, trees, water, light, and twenty landmarks.

| Measure (1080p, RX 9060 XT) | Result |
|---|---|
| City | 1,188 tiles, 80,731 buildings (5,558 sheds under 6 m² left out), 192,728 trees, 19.1 million triangles, generated in about five minutes |
| Size | 751 MB raw, about 231 MB with gzip |
| First download | 68 tiles and the textures: about 27 MB with gzip |
| Crossing the centre and the Loire at 144 km/h, at the display's 144 Hz | median frame 6.7 ms, 99% under 7.5 ms, worst 33.7 ms, none above 50 ms |
| Loaded at most at once | 82 tiles shown, 8 solid, 223 draw calls, 1.34 million triangles |

`npm run crossing` now runs at the display's own rate. Without a cap, frames pile up on the graphics card and stall for 50 ms or more whenever another program computes on it (seen with a training job running).

Found on the way:
- On sloping streets, floors were counted from the average ground of the building, so shops floated or sank. Each wall now counts from the ground in front of it.
- Lanes surveyed side by side on a bridge became separate decks with walls in between. They are now joined, with open railings.
- The tree inventory holds crowns up to 130 m wide. They are capped by the height of the tree.

Known gaps: large yards and sports fields are bare concrete; leaves close to the camera look pale; no tramway.

The twenty landmarks, in `pipeline/landmarks.py` (surveyed buildings given a better shape), `pipeline/monuments.py` (free-standing) and `pipeline/passage.py`:

| Landmark | What it rests on |
|---|---|
| Château des ducs, cathedral, Tour Bretagne, Théâtre Graslin, courthouse, Musée d'arts, Saint-Nicolas, Notre-Dame-de-Bon-Port | Footprint and altitudes from IGN |
| Place Royale fountain, memorial to the abolition of slavery | Position from aerial photos, shape simplified |
| Passage Pommeraye | Walkable from rue Santeuil to rue de la Fosse. Both street levels come from the ground survey, the rest is an interpretation |
| LU tower | Position from aerial photos. Height (about 40 m) is an estimate |
| Grand Éléphant, carousel | Published sizes: 12 m high, 21 m long; 25 m high, 22 m across |
| Yellow and grey Titan cranes | Position and jib direction from aerial photos. 43 m published for the yellow one, assumed for the grey one |
| Buren's 18 rings | Position from aerial photos. The 4 m diameter is an estimate |
| Maillé-Brézé | Bow and stern from aerial photos, superstructure simplified |
| Pont Éric-Tabarly | Published: 57 m mast, two unequal spans. Lanes from IGN |
| Stade de la Beaujoire | Roof heights from the air every 30 degrees |

Not modelled: the underground part of the memorial, the inside of the Lieu Unique.

**Phase 3** (26 December 2026). A tour of fifteen places: a golden beacon, a card on arrival with the time and the best time, sounds, a start screen, progress kept in the browser. The Passage Pommeraye is reached on foot only, which a test walks from both streets.

**Day, night and better landmarks** (26 December 2026), on the owner's request.

| Measure (1080p, RX 9060 XT, at the display's 144 Hz) | Result |
|---|---|
| City | 1,188 tiles, 228 MB with gzip, 44,932 lamp posts |
| Crossing the centre and the Loire at 144 km/h, by day | median frame 6.5 ms, 99% under 7.5 ms, worst 25.9 ms, none above 50 ms |
| The same at 22:00 | median frame 6.5 ms, 99% under 7.5 ms, worst 26.6 ms, none above 50 ms |

- One hour lasts one minute of play; T skips an hour. The sun follows its course at the equinox, and a full moon takes over at night.
- Every lamp within a kilometre is drawn into one map seen from above, which the shaders read once. The number of lamps therefore costs next to nothing.
- Lamps are placed by rule (road width, footpaths near buildings, paved squares), not surveyed. Windows light up room by room, by the hour.
- Compared with photos and redone: château, cathedral, Place Royale fountain, LU tower, roof and sign of the Passage Pommeraye, elephant.

Published on GitHub Pages the same day: https://tidymaze.github.io/playable-city/ (233 MB, for a limit of 1 GB).

Known gaps: large esplanades stay dark at night; the works are evocations, not copies.

**Phones and tablets** (26 December 2026), on the owner's request.

- Left thumb: a stick that appears where the thumb lands, to walk or to drive; pushed further, it sprints. Right thumb: the view. Buttons for the rest, which send the same key presses as a keyboard.
- Lighter picture: 600 m of view instead of 1,000 m, shadows within 90 m instead of 170 m, ground and wall textures at half size, at most 1.5 pixels per point. Below 28 images per second for two seconds, the resolution drops one step.
- The light of the sky is now stored in half floats: many phone chips cannot smooth full ones, and the city would have been almost black there.
- Checked in Chrome imitating a phone without that ability, without mouse lock and without full screen (`npm run check:phone`). **Not tried on a real phone yet**, so its frame rate is unknown: a view holds about 1 million triangles.

**Better landmarks, second pass** (26 December 2026), on the owner's request, the best known first. Twenty-four landmarks now.

| Landmark | What changed | From |
|---|---|---|
| Château des ducs | Its own module, `castle.py`: bridge over the moat, gate between two white-topped towers, lodgings with stone dormers, staircase tower, horseshoe stairs, old keep, boxed trees on gravel. One can walk in by the gate and out by the north and south ways | IGN footprints and height survey, photos |
| Nefs (new) | `halls.py`: three naves of concrete and steel under glass, open to the street, 176 m long | Height survey, photos |
| Carousel | White lattice, crown, lantern, stair towers | Photos |
| Sainte-Croix (new) | Baroque front in three stages, belfry with trumpeting angels, 52 m | Height survey, photos |
| Palais de la Bourse (new) | Both colonnades, with their statues | IGN footprint, photos |
| Louis XVI column (new) | 28 m high | Published height, IGN position |

- Panes of the Nefs are drawn from above only: from below, the sky shows between the bars without any transparency.
- Roofs, dormers, corbels and trusses are seen but not solid (`@ornament`). Without that, the castle froze the game for 51 to 68 ms on arrival; now about 40.
- `[landmarks.ground]` in the city file paves squares that the survey leaves blank: Bouffay, Commerce, Maréchal-Foch.
- Walked by a scripted player: street to courtyard, both small ways out, up the horseshoe stairs.

Not faithful: the windows of the castle are those of the city's palaces, not the real ones; the wings are straightened; nothing can be visited inside.

**Station, town hall and the view from the tower** (26 December 2026), on the owner's request. Twenty-six landmarks now.

| Landmark | What it shows | From |
|---|---|---|
| Station (new) | `station.py`: the glazed hall of 2020 across the tracks, its eighteen tree-shaped pillars, its pierced canopy, both flights of stairs from the squares, covered stairs down to four platforms; the building of 1968, the south halls, the platform roofs | IGN footprints and altitudes, published descriptions, photos |
| Town hall (new) | `townhall.py`: court of honour closed by a gate, arcades and twin pilasters, two domed turrets, flags | IGN footprint and altitudes, photos |

- Railway tracks lie on their ballast in the whole municipality (`rails.py`, from IGN). Trams, railway bridges and tunnels are left out.
- V (a button on a phone) leads to the top of the Tour Bretagne, and back to the exact spot, at the wheel if the player was driving. The clock of the tour stands still meanwhile. One sees 2,000 m far instead of 1,000 (phones: 1,000 instead of 600), and the fog draws back as tiles arrive.
- Found by a test that runs and jumps at the rail in every direction: jumping again and again at any wall climbed it, anywhere in the city. A jump now needs something under the feet.

| Measure (1080p, RX 9060 XT, while three other programs were computing) | Result |
|---|---|
| City | 1,188 tiles, 231 MB with gzip |
| Crossing the centre and the Loire at 144 km/h | median frame 6.7 ms, 99% under 14.1 ms, worst 47.7 ms, none above 50 ms |
| The same with the previous tiles, minutes apart | 99% under 14.0 ms, worst 40.2 ms: the load of the computer explains the difference with the earlier figures |
| From the top of the tower, no frame limit | median 13.5 ms on a computer, 7.7 ms on an imitated phone |
| Heaviest tile to make solid | 44.9 ms, for a limit of 50 |

Not faithful: the hall is empty of shops and ticket gates, the town hall cannot be entered, its later buildings are left plain.

**Choosing the time of day** (26 December 2026), on the owner's request. H (on a phone, the button that shows the clock, which replaces +1 h) opens a slider over the 24 hours and a pause button. T still skips an hour; held down, it runs on until released instead of piling up hours. The hour and the pause are kept when the page is left, no longer only on arrival at a place.

**Straight to a place** (26 December 2026), on the owner's request. G (a button on a phone) opens the list of the 26 landmarks and of the top of the Tour Bretagne. One click and the player stands in front, facing it, with the car parked beside, or as near as there is level room. `sights` in the city file says where to stand. The current leg of the tour starts again from there, so its records stay honest. A test goes to all of them: right height, car within 22 m, free way ahead.

- Found on the imitated phone: the finger that opened the list also pressed the place that appeared under it.

**Flat where the city is flat** (26 December 2026). Place Maréchal-Foch had a bump of 2 to 3 m. The ground is raised to the altitude of the roads, because the bare-earth survey removes the earth behind bridge abutments, but this applied to every road, and IGN's road altitudes are often metres too high.

- Check with a third measure, the LiDAR height above ground: on the 52 raised points of the square it sees nothing above the surveyed ground, where the roads claim 1.6 to 4.3 m. Within 5 m of a road bridge it agrees with the roads on 22% of the points, beyond 20 m on 2%, which is noise.
- Road altitudes now count in full up to 8 m from a road bridge. Further away, what they add shrinks by 10 cm per metre. A first version stopped short at 20 m and left ramps of up to 70% behind some bridges.
- 89 hectares of the city went down by more than 0.5 m, 10 of them by more than 3 m. The ground at the 541 ends of bridge sections did not move, and neighbouring tiles still agree at the border.

| Stretches of 3 m of drivable road steeper than 25% | Before | After |
|---|---|---|
| Within 30 m of a road bridge | 151 | 154 |
| Everywhere else | 427 | 106 |

**Streets smooth and level** (26 December 2026), on the owner's request. Streets were draped over the surveyed ground, whose points are 5 m apart: they undulated, and tilted wherever a bank, a quay or a moat begins within a few metres. Now the ground gives way to the streets (`streets.py`): a least-squares fit moves the ground points near them so that each street is smooth along its way and level across, and otherwise stays as surveyed. Waves shorter than about 60 m go, hills stay. Pavements are level with the street, and the bank to the natural ground takes the next 8 m.

- What goes straight on through a junction is one street, so there is no fold at each corner. Bridges belong to the same profile. Between 366 bridge ends and what they meet, 17 steps were higher than 1 m; none is higher than 20 cm now.
- A first version made it worse under bridges: where a street passes right beside the end of a bridge, ground points 5 m apart cannot follow both, so the street below was pulled up and the deck down. The bridge now goes on over the first metres of the street it leads to, and under a bridge the ground survey always wins over IGN's road altitude, which is sometimes that of the bridge.

| Whole city | Before | After |
|---|---|---|
| Bump or dip of more than 10 cm over 10 m of street | 5.7% | 0.4% |
| Sideways tilt of more than 6% | 7.4% | 0.2% |
| Folds of more than 40 cm over 10 m at a bridge end | 227 of 366 | 15 of 478 |
| Streets under a bridge with less than 1.8 m of headroom | 59 of 198 | 20 of 198 |

Not solved: those 20 low passages. One border between two cells, near a slip road, differs by 1.8 cm.

**Calling the car** (27 December 2026), on the owner's request. On foot, R (the yellow button on a phone) puts the car down upright on the nearest level room within 20 m of the player, with the same search as after a jump to a place. Where there is none, such as in a small closed courtyard, the car stays where it was and the game says so.

**No way into the buildings** (27 December 2026), on the owner's request. In places one could walk into a building, then not get out: its walls are drawn from outside only, but stop from both sides. Six causes:

- A wall whose middle touches a neighbour was left out over its whole length, even where it goes on beyond the neighbour. This was nearly all of them. Walls are now cut where the neighbour begins and ends.
- Walls started below the lowest corner of the building, and hung in the air where the ground dips between two corners.
- Landmarks hid the walls of the houses beside them, though their own shape is open or narrower than surveyed (station, stadium, cathedral).
- So did houses beyond the city limit, which are not drawn (159 places).
- A wall right under the ridge of a roof was taken for the line between both slopes.
- The driver got out through a wall when the car stood against it.

A probe every 50 cm along every wall that looks outside, 5.6 million in all, looks for places at least 1 m wide where nothing stops a walker:

| Whole city | Before | After |
|---|---|---|
| Gaps in ordinary buildings | 19,803, in 16,345 buildings | 5 |

Those five are roofs level with the ground uphill, not ways in. Around the landmarks, whose shape differs from the survey, a simulated walker explored every place within reach and saw no large wall from behind. Covered passages through ordinary buildings, which are not modelled, are now closed for good.

Found on the way: the game froze near two tiles of the Erdre that hold nothing but water. Fixed.

**Better landmarks, third pass** (28 December 2026), on the owner's request: five of the best known that still had their first, rough shape. They were compared with photos on Wikimedia Commons.

| Landmark | What was wrong | Now |
|---|---|---|
| Cathedral | A front 32 m wide full of windows | 40 m, as surveyed: bare towers, one great window with its tracery, three carved porches with red doors, buttresses with statues, pinnacles |
| Tour Bretagne | Pale glass | Brown glass between dark ribs, pale corners, brown metal crown, white water tank and aerials. The lookout has not moved |
| Théâtre Graslin | House windows behind the columns | Bare wall with five tall openings, Corinthian capitals, attic with the eight muses, a flight of steps along the front |
| Musée d'arts | A portico that does not exist | A front set back between two pavilions with pediments, statues in niches between pairs of columns, arched windows |
| Saint-Nicolas | One plain tower | Darker tower with its blind arch and clock, belfry, lantern under the spire, turrets at both ends |

Churches now have their own module, `churches.py`. A test climbs the steps of the theatre and of the museum. The city now weighs 238.2 MB. Heights that no source gives (openings, storeys) are read off photos, so they are estimates; carvings are only suggested.

## Sources

- [BD TOPO](https://www.data.gouv.fr/datasets/bd-topo-r) and [LiDAR HD terrain model](https://www.data.gouv.fr/datasets/mnt-lidar-hd), IGN
- [Tree inventory](https://data.nantesmetropole.fr/explore/dataset/244400404_patrimoine-arbore-nantes-metropole/), Nantes Métropole
- [WebGL / WebGPU comparison](https://discourse.threejs.org/t/webgpurenderer-2x-slower-cpu-and-5-10x-slower-first-frame-than-webglrenderer-on-many-mesh-scenes-r183-same-on-both-backends/91904), Three.js forum
- [Three.js examples](https://threejs.org/examples/), including `physics_rapier_vehicle_controller` and `physics_rapier_character_controller`
- [Hosting limits](https://developers.cloudflare.com/workers/platform/limits/), Cloudflare
- Landmark sizes: [elephant](https://francetravelplanner.com/go/loire/nantes/see/grand_elephant.html), [carousel](https://blooloop.com/technology/in-depth/les-machines-de-lile-la-machine/), [yellow crane](https://www.lebonbon.fr/nantes/news/grue-jaune-nantes-restauree-avant-monument-historique/), [Pont Éric-Tabarly](https://structurae.net/fr/ouvrages/pont-eric-tabarly), [courthouse](https://pop.culture.gouv.fr/notice/merimee/ACR0002071), [rings](https://www.levoyageanantes.fr/en/artworks/les-anneaux/), [Passage Pommeraye](https://en.wikipedia.org/wiki/Passage_Pommeraye), [Louis XVI column](https://www.pss-archi.eu/immeubles/FR-44109-1286.html), [Palais de la Bourse](https://www.techno-science.net/fr/definitions/palais-de-la-bourse-nantes)
- Station: [Chroniques d'architecture](https://chroniques-architecture.com/gare-de-nantes-la-foret-de-rudy-ricciotti/), [Le Moniteur](https://www.lemoniteur.fr/article/rudy-ricciotti-va-poser-un-spectaculaire-batiment-pont-de-160-metres-de-long-sur-la-gare-de-nantes.1494884). Town hall: [Wikipedia](https://fr.wikipedia.org/wiki/H%C3%B4tel_de_ville_de_Nantes), [Nantes Patrimonia](https://patrimonia.nantes.fr/files/live/sites/patrimonia/files/parcours/Parcours_Hotel_de_ville.pdf)
