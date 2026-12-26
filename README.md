# Playable City

Real cities, generated from public data, to drive and walk through in the browser. Nantes first.

Current state: phase 2, the whole municipality with facades, roofs, paving, trees, light and twenty landmarks. See [PLAN.md](PLAN.md).

Generate the city once (needs [uv](https://docs.astral.sh/uv/); the first run downloads about 150 MB from IGN and Nantes Métropole, then works offline):

```
cd pipeline
uv run build.py nantes --full   # without --full: only the 1 km² pilot area, a few seconds
```

Then play:

```
cd game
npm install
npm run dev            # then open http://localhost:5173, or http://localhost:5173/?test-ground
```

Checks:

```
npm test               # driving, walking, streets and bridges, no browser needed
npm run check:browser  # scripted session in headless Chrome (this one and the next two need the dev server)
npm run views          # screenshots of known places, to compare with reality
npm run crossing       # frame times while crossing the city at 144 km/h
```

The textures in `game/public/textures/` are ready to use. To make them again: `models/facades.py` draws the windows, doors and shops with Blender, then `models/pack.py` assembles everything (both say how to run them).

Credits:
- BD TOPO, LiDAR HD and aerial photos (BD ORTHO), IGN, [Licence Ouverte 2.0](https://www.etalab.gouv.fr/licence-ouverte-open-licence/)
- Tree inventory, Nantes Métropole, Licence Ouverte 2.0
- Ground, wall and roof textures, [ambientCG](https://ambientcg.com/), CC0
- Sky "Kloofendal 48d Partly Cloudy (Pure Sky)", [Poly Haven](https://polyhaven.com/), CC0
