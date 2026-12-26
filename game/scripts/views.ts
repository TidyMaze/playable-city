/** Screenshots of known places, to compare with reality. Usage: npm run views   (dev server must be running) */
import { play } from './chrome.ts';

// Lambert-93 position to look from, and to look at. Same origin as cities/nantes.toml.
const ORIGIN = [355500, 6689500];
const VIEWS: Record<string, { from: [number, number]; to: [number, number]; height?: number }> = {
  overview: { from: [355120, 6689040], to: [355600, 6689640], height: 330 },
  'place-saint-pierre': { from: [355737, 6689678], to: [355800, 6689699] },
  'place-royale': { from: [355215, 6689321], to: [355165, 6689290] },
  'tour-bretagne': { from: [355312, 6689655], to: [355222, 6689655] },
  'cours-des-50-otages': { from: [355425, 6689254], to: [355344, 6689475] },
  bouffay: { from: [355607, 6689310], to: [355570, 6689330] },
  loire: { from: [354700, 6688250], to: [355300, 6689100], height: 160 },
  'pont-anne-de-bretagne': { from: [354525, 6688765], to: [354615, 6688598] },
  'pont-tabarly': { from: [357408, 6688830], to: [357377, 6689064] },
  'pont-clemenceau': { from: [356960, 6687600], to: [356794, 6687936], height: 40 },
};

await play(async (page) => {
  for (const [name, { from, to, height }] of Object.entries(VIEWS)) {
    const [x, z, tx, tz] = [from[0] - ORIGIN[0], ORIGIN[1] - from[1], to[0] - ORIGIN[0], ORIGIN[1] - to[1]];
    await page.evaluate(`(async () => {
      const camera = chase.camera;
      const setFog = (off) => Object.assign(game.scene.fog, off ? { near: 5000, far: 9000 } : { near: 250, far: 750 });
      chase.update = () => {};
      game.walker.body.setTranslation({ x: ${x}, y: 60, z: ${z} }, true);
      game.walker.pose.reset(game.walker.body);
      while (!game.city.isReady(game.focus)) await new Promise((done) => setTimeout(done, 30));
      const ground = game.world.castRay({ origin: { x: ${x}, y: 200, z: ${z} }, dir: { x: 0, y: -1, z: 0 } }, 250, true,
        undefined, undefined, undefined, game.walker.body);
      const y = 200 - ground.timeOfImpact;
      game.walker.body.setTranslation({ x: ${x}, y: y + 1, z: ${z} }, true);
      camera.position.set(${x}, y + ${height ?? 2.2}, ${z});
      camera.lookAt(${tx}, ${height ? 0 : 'y + 6'}, ${tz});
      setFog(${Boolean(height)});
      camera.fov = ${height ? 50 : 65};
      camera.updateProjectionMatrix();
      game.walker.mesh.visible = false;
    })()`);
    await page.settle();
    await page.shot(`view-${name}`);
  }
});
