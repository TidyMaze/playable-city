# Playable City

Real cities, generated from public data, to drive and walk through in the browser. Nantes first.

Current state: phase 1, the whole municipality in grey, with real terrain, streets, roofs and bridges. See [PLAN.md](PLAN.md).

Generate the city once (needs [uv](https://docs.astral.sh/uv/); the first run downloads about 40 MB from IGN, then works offline):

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

Data: BD TOPO and LiDAR HD, IGN, [Licence Ouverte 2.0](https://www.etalab.gouv.fr/licence-ouverte-open-licence/).
