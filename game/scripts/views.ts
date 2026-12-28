/** Screenshots of known places, to compare with reality. Usage: npm run views [-- hour] [name ...]   (dev server must be running) */
import { play } from './chrome.ts';

// Lambert-93 position to look from, and to look at. height: above the ground there, for views from the air. look: metres above
// the viewer's ground to look at. eye and aim: altitudes, for places under a roof. Same origin as cities/nantes.toml.
const ORIGIN = [355500, 6689500];
const VIEWS: Record<string, { from: [number, number]; to: [number, number]; height?: number; look?: number; eye?: number; aim?: number }> = {
  overview: { from: [355120, 6689040], to: [355600, 6689640], height: 330 },
  'place-saint-pierre': { from: [355737, 6689678], to: [355800, 6689699] },
  'place-royale': { from: [355168, 6689292], to: [355186, 6689305], look: 5 },
  'tour-bretagne': { from: [355312, 6689655], to: [355222, 6689655], look: 58 },
  'tour-bretagne-above': { from: [355330, 6689560], to: [355222, 6689655], height: 125, look: 95 },
  'cathedral-high': { from: [355705, 6689680], to: [355784, 6689697], height: 34, look: 32 },
  lookout: { from: [355226.3, 6689649.7], to: [355790, 6689400], eye: 130.6, aim: 40 },
  'cours-des-50-otages': { from: [355425, 6689254], to: [355344, 6689475] },
  cathedral: { from: [355722, 6689690], to: [355785, 6689697], look: 31 },
  'cathedral-doors': { from: [355762, 6689688], to: [355784, 6689697], look: 8 },
  'rue-crebillon': { from: [355112, 6689275], to: [355000, 6689226] },
  chateau: { from: [355775, 6689385], to: [355850, 6689450], height: 30 },
  'chateau-street': { from: [355800, 6689395], to: [355850, 6689440] },
  'chateau-gate': { from: [355800, 6689471], to: [355840, 6689475], look: 9 },
  'chateau-bridge': { from: [355793, 6689486.3], to: [355836.5, 6689476], look: 7 },
  'chateau-yard': { from: [355903, 6689432], to: [355858, 6689456], look: 9 },
  'chateau-stairs': { from: [355872, 6689470], to: [355846, 6689444], look: 10 },
  'chateau-keep': { from: [355868, 6689452], to: [355894, 6689494], look: 9 },
  'chateau-above': { from: [355990, 6689360], to: [355885, 6689450], height: 75 },
  'pommeraye-fosse': { from: [355146, 6689179], to: [355136, 6689181], look: 5 },
  'pommeraye-santeuil': { from: [355037.5, 6689232], to: [355045, 6689228], look: 5 },
  'pommeraye-stairs': { from: [355101, 6689199], to: [355085, 6689207.2], eye: 9.2, aim: 13 },
  'pommeraye-hall': { from: [355080.5, 6689209.6], to: [355096, 6689201.6], eye: 17.2, aim: 13.5 },
  'pommeraye-above': { from: [355165, 6689150], to: [355085, 6689208], height: 75 },
  graslin: { from: [354889, 6689165], to: [354894, 6689205], look: 10 },
  'lieu-unique': { from: [356044, 6689362], to: [356111, 6689365.5], look: 18 },
  elephant: { from: [354528, 6688408], to: [354556, 6688430], look: 5.5 },
  carousel: { from: [354464, 6688425], to: [354426, 6688401], look: 11 },
  nefs: { from: [354640, 6688450], to: [354690, 6688340], look: 8 },
  'nefs-inside': { from: [354691, 6688399], to: [354722, 6688265], eye: 8.2, aim: 12 },
  'nefs-above': { from: [354560, 6688450], to: [354680, 6688350], height: 45 },
  'sainte-croix': { from: [355493, 6689376], to: [355511, 6689387], eye: 11.8, aim: 28 },
  'sainte-croix-belfry': { from: [355493, 6689378], to: [355514, 6689388], eye: 41, aim: 41 },
  bourse: { from: [355214, 6689180], to: [355186, 6689143], look: 7 },
  'bourse-back': { from: [355128, 6689080], to: [355160, 6689115], look: 8 },
  'louis-xvi': { from: [355862, 6689800], to: [355868, 6689830], look: 13 },
  'yellow-crane': { from: [354189, 6688307], to: [354268, 6688318], look: 20 },
  'grey-crane': { from: [353935, 6687745], to: [353913, 6687676], look: 18 },
  rings: { from: [354088, 6688138], to: [354020, 6688020], look: 3 },
  courthouse: { from: [354872, 6688652], to: [354905, 6688600], look: 8 },
  memorial: { from: [354670, 6688766], to: [354692, 6688787], look: 1.5 },
  museum: { from: [356073, 6689780.4], to: [356065, 6689796], look: 8.5 },
  'museum-above': { from: [356088, 6689758], to: [356071, 6689798], height: 26 },
  'saint-nicolas-front': { from: [355243, 6689352], to: [355244, 6689384], look: 14 },
  'saint-nicolas': { from: [355230, 6689353], to: [355244, 6689384], look: 24 },
  'bon-port': { from: [354402, 6688835], to: [354371, 6688898], look: 20 },
  'maille-breze': { from: [354185, 6688462], to: [354143, 6688508], height: 16, look: 5 },
  'tabarly-bridge': { from: [357340, 6688838], to: [357390, 6688935], height: 14, look: 24 },
  'tabarly-deck': { from: [357399, 6688880], to: [357388, 6688960], eye: 12.4, aim: 18 },
  beaujoire: { from: [357830, 6693650], to: [357998, 6693768], height: 75, look: 12 },
  'beaujoire-pitch': { from: [358000, 6693716], to: [357985, 6693800], look: 12 },
  station: { from: [356374, 6689607], to: [356420, 6689574], look: 9 },
  'station-south': { from: [356408, 6689378], to: [356424, 6689424], look: 10 },
  'station-stairs': { from: [356391.5, 6689586], to: [356396, 6689566], look: 5 },
  'station-hall': { from: [356393.2, 6689552.6], to: [356418.6, 6689460.9], eye: 19.8, aim: 21.5 },
  'station-platform': { from: [356486, 6689522], to: [356415, 6689505], eye: 10.2, aim: 16 },
  'station-above': { from: [356318, 6689380], to: [356412, 6689505], height: 62 },
  'town-hall': { from: [355468, 6689646], to: [355468, 6689694], look: 7 },
  'town-hall-court': { from: [355462, 6689669], to: [355470, 6689694], look: 6 },
  'town-hall-above': { from: [355478, 6689585], to: [355487, 6689692], height: 52 },
  bouffay: { from: [355607, 6689310], to: [355570, 6689330] },
  suburb: { from: [357210, 6692010], to: [357290, 6692060] },
  'suburb-above': { from: [357100, 6691900], to: [357300, 6692100], height: 70 },
  loire: { from: [354700, 6688250], to: [355300, 6689100], height: 160 },
  'pont-anne-de-bretagne': { from: [354525, 6688765], to: [354615, 6688598] },
  'pont-tabarly': { from: [357408, 6688830], to: [357377, 6689064] },
  'pont-clemenceau': { from: [356960, 6687600], to: [356794, 6687936], height: 40 },
};

const hour = Number(process.argv[2]) || 13;
const wanted = process.argv.slice(2).filter((word) => !Number(word));

await play(async (page) => {
  await page.evaluate(`document.getElementById('playing').hidden = true; tour.step = () => {}; daylight.setFog = () => {}; daylight.hour = ${hour}; daylight.update(0, game.focus); {const u = daylight.update.bind(daylight); daylight.update = (dt, focus) => u(0, focus);} for (const child of game.scene.children) if (child.material?.fog === false && child.renderOrder !== 1) child.visible = false; 0`); // the city alone
  for (const [name, { from, to, height, look, eye, aim }] of Object.entries(VIEWS)) {
    if (wanted.length && !wanted.includes(name)) continue;
    const [x, z, tx, tz] = [from[0] - ORIGIN[0], ORIGIN[1] - from[1], to[0] - ORIGIN[0], ORIGIN[1] - to[1]];
    if (!(await page.evaluate(`game.city.index.tiles.includes('${Math.floor(x / 250)}_${Math.floor(-z / 250)}')`))) {
      console.log(`${name}: not generated`);
      continue;
    }
    await page.evaluate(`(async () => {
      const camera = chase.camera;
      const setFog = (off) => Object.assign(game.scene.fog, off ? { near: 900, far: 2500 } : { near: 200, far: 980 });
      chase.update = () => {};
      game.walker.body.setTranslation({ x: ${x}, y: 60, z: ${z} }, true);
      game.walker.pose.reset(game.walker.body);
      while (!game.city.isReady(game.focus)) await new Promise((done) => setTimeout(done, 30));
      const ground = game.world.castRay({ origin: { x: ${x}, y: 200, z: ${z} }, dir: { x: 0, y: -1, z: 0 } }, 250, true,
        undefined, undefined, undefined, game.walker.body);
      const y = ground ? 200 - ground.timeOfImpact : 3; // nothing to stand on over the river
      game.walker.body.setTranslation({ x: ${x}, y: y + 1, z: ${z} }, true);
      camera.position.set(${x}, ${eye ?? `y + ${height ?? 2.2}`}, ${z});
      camera.lookAt(${tx}, ${aim ?? (look === undefined ? (height ? 0 : 'y + 6') : `y + ${look}`)}, ${tz});
      setFog(${(height ?? 0) > 25});
      camera.fov = ${height ? 50 : 65};
      camera.updateProjectionMatrix();
      game.walker.mesh.visible = false;
    })()`);
    await page.settle();
    await page.shot(`view-${name}${hour === 13 ? '' : `-${hour}h`}`);
  }
});
