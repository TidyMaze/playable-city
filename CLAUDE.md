# Playable City

- Everything in this repository is in English: code, docs, commits, in-game text. Talk to the owner in French.
- KISS: read PLAN.md first, build only the current phase, no speculative features.
- Real units everywhere: metres, kilograms, seconds. Y is up, a car's nose points to -Z.
- `game/src/game.ts` and what it imports must not touch the DOM, so tests run in Node.
- Before calling a step done, in `game/`: `npm test`, `npm run build`, `npm run check:browser`, `npm run check:phone`, and look at the screenshots.
- Touch screens: `game/src/touch.ts` turns fingers into the same input, its buttons send key presses. `quality` in `main.ts` says what a phone draws less of.
- After a pipeline change: `uv run build.py nantes --full` in `pipeline/` (about five minutes, erases and rewrites `game/public/cities/nantes`), then also `npm run views` and `npm run crossing`.
- Landmarks: `cities/nantes.toml` says where, `pipeline/landmarks.py`, `churches.py`, `monuments.py`, `castle.py`, `halls.py` and `passage.py` say what, `shapes.py` holds the building bricks. Each has a view of its own: `npm run views -- graslin elephant`.
- Night: `pipeline/lighting.py` places the lamps, `game/src/night.ts` lights the city with them, `game/src/daylight.ts` holds the clock, sun, moon and sky. Look at both: `npm run views -- 13 graslin` and `npm run views -- 22 graslin`.
- `making a tile solid is quick` measures time: run the tests with nothing heavy beside them. If it still fails, a landmark is too heavy: mark what nobody can touch with `@ornament` (`pipeline/mesh.py`).
- The places of the tour are in `cities/nantes.toml` too. After changing them: `uv run build.py nantes --index` (about a minute).
- `npm run deploy` publishes `game/` with its tiles to the `gh-pages` branch. Only when asked to.
- The ground: `pipeline/streets.py` levels it for the streets and finds the heights of bridges, `ground.py` draws it. Neighbouring cells compute their border separately and must agree.
- Pipeline coordinates are Lambert-93 (east, north, height). Game axes: x = east - origin, z = -(north - origin), y = height.
- Compare Lambert-93 coordinates with absolute tolerances: numpy's relative default is several metres there.
