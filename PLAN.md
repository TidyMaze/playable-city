# Playable City: Nantes first

Project plan, 26 December 2026. Approved. Current phase: 1 built, waiting for the owner to play it.

## 1. Scope

| Topic | Decision |
|---|---|
| City | Nantes (whole municipality, 65 km²), then other cities through the same pipeline |
| Gameplay | Driving and walking, third-person view |
| Loop | One mechanic: reach a real place (see section 2) |
| Platform | Desktop browser, Three.js |
| Style | Semi-realistic: real heights, real street plan, generic facades |
| Players | Solo |
| Ambition | Polished personal demo, zero budget, free data and assets |
| Language | Repository and in-game text in English |
| Principle | KISS: the simplest thing that plays |

**Out of scope for the first version**: traffic, pedestrians, police, combat, money, interiors, multiplayer, mobile, day/night cycle, online saves.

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
| Trees | Nantes Métropole tree inventory | 124,583 trees across the metropolitan area: position, species, height range, crown |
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
  models/                 landmarks, car, character (.glb)
  game/                   TypeScript, Vite, Three.js, Rapier
    public/cities/nantes/ generated tiles + places.json
```

| Choice | Reason |
|---|---|
| Our own 250 m tiles, one merged mesh per material | Few draw calls, simple loading. 1,188 tiles for the municipality |
| `WebGLRenderer`, not `WebGPURenderer` | One published test (r183, 4,000 objects) measured 4.5 ms against 9.7 ms of CPU per frame. Single report, no fix announced in the thread. Measure again only if needed |
| Rapier for physics | Three.js ships official car and character examples |
| Collisions loaded only around the player | Constant memory and cost whatever the city size |
| Coordinates shifted to a local origin | National coordinates are too large for GPU precision; everything would shake |
| Simulation separate from display | Driving and walking are tested without a browser |
| Scripted Blender, landmarks only | Everything else is generated |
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
3. the owner plays for five minutes, with three precise questions at most.
4. the owner decides: continue, fix, cut.
5. Git commit, next step.

**KISS rule**: a new idea goes on the "after phase 5" list unless it replaces something.

## 8. Risks

| Risk | Answer |
|---|---|
| Repetitive facades seen on foot | Judged early, in phase 2, on 1 km²; fallback planned |
| Wrong roofs on complex buildings | Flat roof by default; large buildings fixed by hand |
| Bridges, quays, tunnels sitting badly on the terrain | One manual corrections file per city |
| Whole city too heavy | Measured in phase 1, before the visual work |
| Recent protected works (Grand Éléphant) | Original evocation, not a copy |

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

## Sources

- [BD TOPO](https://www.data.gouv.fr/datasets/bd-topo-r) and [LiDAR HD terrain model](https://www.data.gouv.fr/datasets/mnt-lidar-hd), IGN
- [Tree inventory](https://data.nantesmetropole.fr/explore/dataset/244400404_patrimoine-arbore-nantes-metropole/), Nantes Métropole
- [WebGL / WebGPU comparison](https://discourse.threejs.org/t/webgpurenderer-2x-slower-cpu-and-5-10x-slower-first-frame-than-webglrenderer-on-many-mesh-scenes-r183-same-on-both-backends/91904), Three.js forum
- [Three.js examples](https://threejs.org/examples/), including `physics_rapier_vehicle_controller` and `physics_rapier_character_controller`
- [Hosting limits](https://developers.cloudflare.com/workers/platform/limits/), Cloudflare
