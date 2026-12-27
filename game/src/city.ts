import * as THREE from 'three';
import RAPIER from '@dimforge/rapier3d-compat';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { type Lamp, Lamps, readLamps } from './lamps.ts';
import { plainLook, type Look } from './material.ts';
import type { Place } from './tour.ts';
import { Grove, readTrees, type Tree } from './trees.ts';

/** Where the car stands at the start. `y` is the ground. */
export interface Spawn {
  x: number;
  y: number;
  z: number;
  heading: number;
}

/** Somewhere to stand, facing a landmark. */
export interface Sight extends Spawn {
  name: string;
}

export interface CityIndex {
  name: string;
  /** Tile side in metres. */
  tile: number;
  /** Altitude below which there is no ground at all. */
  lowest: number;
  spawn: Spawn;
  /** The best view. `y` is the floor. */
  lookout?: Sight;
  /** What the player can go straight to. `y` is about the ground. */
  sights: Sight[];
  /** What there is to reach, in order. */
  places: Place[];
  /** Tile keys: "column_row", counted east and north from the origin. */
  tiles: string[];
}

/** Reads a file of the city folder, unpacked. Injected so tests can read from disk. */
export type ReadFile = (name: string) => Promise<ArrayBuffer>;

type Street = [name: string, coordinates: number[]];

interface Tile {
  mesh?: THREE.Mesh;
  collider?: RAPIER.Collider;
  /** Of its trees and lamp posts. */
  trunks: RAPIER.Collider[];
  trees: Tree[];
  grove?: Grove;
  lamps?: Lamps;
  posts: Lamp[];
  /** Its file could not be read. */
  missing?: boolean;
  streets: Street[];
  /** How many of the mesh's indices are solid. Then come ornaments out of reach, then water. */
  solid: number;
}

const SOLID = 130; // metres: tiles closer than this can be touched
const DETAIL = 90; // metres: tiles closer than this have detailed trees
const POSTS = 350; // metres: further away only the glow of street lamps shows
const KEEP = 200; // extra metres before unloading, so tiles at the limit do not flicker
const PARALLEL_LOADS = 4;

/** Streams city tiles around the player. */
export class City {
  readonly index: CityIndex;
  /** Metres: tiles closer than this are shown. */
  view = 1000;
  /** Metres: everything closer than this has been loaded. */
  clear = 0;
  /** The light of all street lamps, to be drawn from above. `lampChanges` counts the times it changed. */
  readonly pools = new THREE.Scene();
  lampChanges = 0;
  private readonly world: RAPIER.World;
  private readonly scene: THREE.Scene;
  private readonly read: ReadFile;
  private readonly tiles = new Map<string, Tile>();
  /** Column and row of every tile there is. */
  private readonly places: Map<string, number[]>;
  private readonly loader = new GLTFLoader();
  private readonly look: Look;
  private loading = 0;

  constructor(index: CityIndex, world: RAPIER.World, scene: THREE.Scene, read: ReadFile, look: Look = plainLook()) {
    this.index = index;
    this.world = world;
    this.scene = scene;
    this.read = read;
    this.look = look;
    this.places = new Map(index.tiles.map((key) => [key, key.split('_').map(Number)]));
  }

  /** Load, unload, and make solid what is near. Cheap enough to call every frame. */
  update(focus: THREE.Vector3) {
    const wanted = this.index.tiles
      .map((key) => ({ key, distance: this.distance(key, focus) }))
      .filter(({ distance }) => distance < this.view)
      .sort((a, b) => a.distance - b.distance);

    for (const { key } of wanted) {
      if (this.loading >= PARALLEL_LOADS) break;
      if (!this.tiles.has(key)) void this.load(key);
    }
    this.clear = wanted.find(({ key }) => !this.tiles.get(key)?.mesh && !this.tiles.get(key)?.missing)?.distance ?? this.view;
    // One new collider per frame at most: building one takes a few milliseconds.
    const next = wanted.find(({ key, distance }) => distance < SOLID && this.tiles.get(key)?.mesh && !this.tiles.get(key)!.collider);
    if (next) this.solidify(this.tiles.get(next.key)!);

    for (const [key, tile] of this.tiles) {
      const distance = this.distance(key, focus);
      tile.grove?.detail(distance < DETAIL);
      tile.lamps?.detail(distance < POSTS);
      if (tile.collider && distance > SOLID + KEEP) {
        for (const collider of [tile.collider, ...tile.trunks]) this.world.removeCollider(collider, false);
        tile.collider = undefined;
        tile.trunks = [];
      }
      if (tile.mesh && distance > this.view + KEEP) {
        this.scene.remove(tile.mesh);
        if (tile.grove) this.scene.remove(tile.grove.group);
        tile.grove?.dispose();
        if (tile.lamps) {
          tile.lamps.group.removeFromParent();
          tile.lamps.pools.removeFromParent();
          tile.lamps.dispose();
          this.lampChanges++;
        }
        tile.mesh.geometry.dispose();
        this.tiles.delete(key);
      }
    }
  }

  /** False while the ground under this point is still loading. */
  isSolid(point: THREE.Vector3) {
    const key = this.keyAt(point.x, point.z);
    return !this.places.has(key) || this.tiles.get(key)?.collider !== undefined;
  }

  /** Every tile that must be solid around this point is. */
  isReady(point: THREE.Vector3) {
    return this.index.tiles.every((key) => this.distance(key, point) >= SOLID || this.tiles.get(key)?.collider);
  }

  /** Trees of the solid tiles, in game coordinates. */
  trees(): Tree[] {
    return [...this.tiles.values()].filter((tile) => tile.collider).flatMap(({ trees, mesh }) =>
      trees.map((tree) => ({ ...tree, x: tree.x + mesh!.position.x, z: tree.z + mesh!.position.z })));
  }

  streetAt(point: THREE.Vector3) {
    let best = '';
    let nearest = 18 ** 2;
    for (const [name, line] of this.tiles.get(this.keyAt(point.x, point.z))?.streets ?? []) {
      for (let i = 0; i + 3 < line.length; i += 2) {
        const [ax, az, bx, bz] = line.slice(i, i + 4);
        const [dx, dz] = [bx - ax, bz - az];
        const t = THREE.MathUtils.clamp(((point.x - ax) * dx + (point.z - az) * dz) / (dx * dx + dz * dz || 1), 0, 1);
        const distance = (ax + t * dx - point.x) ** 2 + (az + t * dz - point.z) ** 2;
        if (distance < nearest) [nearest, best] = [distance, name];
      }
    }
    return best;
  }

  get stats() {
    const loaded = [...this.tiles.values()].filter((tile) => tile.mesh);
    return { shown: loaded.length, solid: loaded.filter((tile) => tile.collider).length, loading: this.loading };
  }

  private async load(key: string) {
    const tile: Tile = { streets: [], trees: [], trunks: [], posts: [], solid: 0 };
    this.tiles.set(key, tile);
    this.loading++;
    try {
      const { scene } = await this.loader.parseAsync(await this.read(`${key}.glb.gz`), '');
      const mesh = scene.getObjectByProperty('isMesh', true) as THREE.Mesh;
      const [column, row] = key.split('_').map(Number);
      mesh.removeFromParent();
      mesh.position.set(column * this.index.tile, 0, -row * this.index.tile);
      tile.solid = scene.userData.solid;
      const { geometry } = mesh;
      const { dry } = scene.userData;
      geometry.addGroup(0, dry, 0);
      if (dry < geometry.index!.count) geometry.addGroup(dry, Infinity, 1);
      mesh.material = [this.look.city, this.look.water];
      mesh.castShadow = true;
      mesh.receiveShadow = true;
      tile.streets = scene.userData.streets;
      tile.trees = readTrees(scene.userData.trees);
      if (tile.trees.length) {
        tile.grove = new Grove(tile.trees, this.look);
        tile.grove.group.position.copy(mesh.position);
        this.scene.add(tile.grove.group);
      }
      const lamps = readLamps(scene.userData.lamps);
      tile.posts = lamps.filter(({ post }) => post);
      if (lamps.length) {
        tile.lamps = new Lamps(lamps);
        tile.lamps.group.position.copy(mesh.position);
        tile.lamps.pools.position.copy(mesh.position);
        this.scene.add(tile.lamps.group);
        this.pools.add(tile.lamps.pools);
        this.lampChanges++;
      }
      tile.mesh = mesh;
      this.scene.add(mesh);
    } catch (error) {
      tile.missing = true;
      console.error(`Tile ${key} failed to load`, error);
    } finally {
      this.loading--;
    }
  }

  private solidify(tile: Tile) {
    const { geometry, position, scale } = tile.mesh!;
    const source = geometry.getAttribute('position');
    const points = new Float32Array(source.count * 3);
    for (let i = 0; i < source.count; i++) points.set([source.getX(i) * scale.x, source.getY(i) * scale.x, source.getZ(i) * scale.x], i * 3);
    const shape = tile.solid ? RAPIER.ColliderDesc.trimesh(points, new Uint32Array(geometry.index!.array.slice(0, tile.solid)))
      : RAPIER.ColliderDesc.ball(0.01).setSensor(true); // nothing but water: the engine refuses an empty shape
    tile.collider = this.world.createCollider(shape.setTranslation(position.x, position.y, position.z));
    const trunk = (x: number, y: number, z: number, radius: number) =>
      this.world.createCollider(RAPIER.ColliderDesc.cylinder(1.5, radius).setTranslation(position.x + x, y + 1.4, position.z + z));
    tile.trunks = [
      ...tile.trees.map(({ x, y, z, height }) => trunk(x, y, z, Math.max(0.12, height * 0.022))),
      ...tile.posts.map(({ x, y, z }) => trunk(x, y, z, 0.1)),
    ];
  }

  private keyAt(x: number, z: number) {
    return `${Math.floor(x / this.index.tile)}_${Math.floor(-z / this.index.tile)}`;
  }

  /** Ground distance from a point to a tile's square. */
  private distance(key: string, point: THREE.Vector3) {
    const size = this.index.tile;
    const [column, row] = this.places.get(key)!;
    const x = Math.max(column * size - point.x, 0, point.x - (column + 1) * size);
    const z = Math.max(row * size + point.z, 0, -point.z - (row + 1) * size);
    return Math.hypot(x, z);
  }
}
