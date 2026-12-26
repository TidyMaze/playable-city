# Playable City

- Everything in this repository is in English: code, docs, commits, in-game text. Talk to the owner in French.
- KISS: read PLAN.md first, build only the current phase, no speculative features.
- Real units everywhere: metres, kilograms, seconds. Y is up, a car's nose points to -Z.
- `game/src/game.ts` and what it imports must not touch the DOM, so tests run in Node.
- Before calling a step done, in `game/`: `npm test`, `npm run build`, `npm run check:browser`, and look at the screenshots.
