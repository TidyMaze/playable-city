# Playable City

Real cities, generated from public data, to drive and walk through in the browser. Nantes first.

**[Play it](https://tidymaze.github.io/playable-city/)** in the browser: keyboard and mouse on a computer, two thumbs on a phone or tablet.

Follow a golden light through the city, on foot or by car, from one real place to the next. The whole municipality is there: 80,000 buildings, 190,000 trees, twenty-six modelled landmarks. Day turns into night in twelve minutes, or at will with the H key (the clock on a phone), which opens a slider and a pause button: street lamps, shop windows and the lights of the flats come on. G (the go to button on a phone) leads straight to any of the landmarks, and V (the view button) leads to the top of the Tour Bretagne, more than 100 m above the streets, and back to where you were. On foot, R (the yellow button on a phone) calls the car from wherever it was left. See [PLAN.md](PLAN.md) for how it is made.

## Run it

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

## Checks

```
npm test               # driving, walking, streets, bridges and the time of day, no browser needed
npm run check:browser  # scripted session in headless Chrome (this one and the next three need the dev server)
npm run check:phone    # the same with fingers, on an emulated phone
npm run views          # screenshots of known places, to compare with reality (at night: npm run views -- 22)
npm run crossing       # frame times while crossing the city at 144 km/h
npm run deploy         # build and publish to the gh-pages branch
```

The textures in `game/public/textures/` are ready to use. To make them again: `models/facades.py` draws the windows, doors and shops with Blender, then `models/pack.py` assembles everything (both say how to run them).

## Credits

- BD TOPO, LiDAR HD and aerial photos (BD ORTHO), IGN, [Licence Ouverte 2.0](https://www.etalab.gouv.fr/licence-ouverte-open-licence/)
- Tree inventory, Nantes Métropole, Licence Ouverte 2.0
- Landmarks are simplified evocations, made for a personal project with no commercial use. The works they recall belong to their authors: the Grand Éléphant and the Carrousel des Mondes marins (La Machine), Les Anneaux (Daniel Buren and Patrick Bouchain), the memorial to the abolition of slavery (Krzysztof Wodiczko and Julian Bonder), the courthouse (Jean Nouvel), the station (Rudy Ricciotti)
- Ground, wall and roof textures, [ambientCG](https://ambientcg.com/), CC0
- Sky "Kloofendal 48d Partly Cloudy (Pure Sky)", [Poly Haven](https://polyhaven.com/), CC0
