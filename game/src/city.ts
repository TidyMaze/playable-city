import * as THREE from 'three';
import RAPIER from '@dimforge/rapier3d-compat';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';

export interface CityIndex {
  name: string;
  /** Tile side in metres. */
  tile: number;
  /** Altitude below which there is no ground at all. */
  lowest: number;
  spawn: { x: number; y: number; z: number; heading: number };
  /** Tile keys: "column_row", counted east and north from the origin. */
  tiles: string[];
}

/** Reads a file of the city folder. Injected so tests can read from disk. */
export type ReadFile = (name: string) => Promise<ArrayBuffer>;

type Street = [name: string, coordinates: number[]];

interface Tile {
  mesh?: THREE.Mesh;
  collider?: RAPIER.Collider;
  streets: Street[];
  /** How many of the mesh's indices are solid. The rest is water. */
  solid: number;
}

const VIEW = 750; // metres: tiles closer than this are shown
const SOLID = 130; // metres: tiles closer than this can be touched
const KEEP = 200; // extra metres before unloading, so tiles at the limit do not flicker
const PARALLEL_LOADS = 4;

/** Streams city tiles around the player. */
export class City {
  readonly index: CityIndex;
  private readonly world: RAPIER.World;
  private readonly scene: THREE.Scene;
  private readonly read: ReadFile;
  private readonly tiles = new Map<string, Tile>();
  private readonly loader = new GLTFLoader();
  private readonly material = new THREE.MeshStandardMaterial({ vertexColors: true, roughness: 0.95 });
  private loading = 0;

  constructor(index: CityIndex, world: RAPIER.World, scene: THREE.Scene, read: ReadFile) {
    this.index = index;
    this.world = world;
    this.scene = scene;
    this.read = read;
  }

  /** Load, unload, and make solid what is near. Cheap enough to call every frame. */
  update(focus: THREE.Vector3) {
    const wanted = this.index.tiles
      .map((key) => ({ key, distance: this.distance(key, focus) }))
      .filter(({ distance }) => distance < VIEW)
      .sort((a, b) => a.distance - b.distance);

    for (const { key } of wanted) {
      if (this.loading >= PARALLEL_LOADS) break;
      if (!this.tiles.has(key)) void this.load(key);
    }
    // One new collider per frame at most: building one takes a few milliseconds.
    const next = wanted.find(({ key, distance }) => distance < SOLID && this.tiles.get(key)?.mesh && !this.tiles.get(key)!.collider);
    if (next) this.solidify(this.tiles.get(next.key)!);

    for (const [key, tile] of this.tiles) {
      const distance = this.distance(key, focus);
      if (tile.collider && distance > SOLID + KEEP) {
        this.world.removeCollider(tile.collider, false);
        tile.collider = undefined;
      }
      if (tile.mesh && distance > VIEW + KEEP) {
        this.scene.remove(tile.mesh);
        tile.mesh.geometry.dispose();
        this.tiles.delete(key);
      }
    }
  }

  /** False while the ground under this point is still loading. */
  isSolid(point: THREE.Vector3) {
    const key = this.keyAt(point.x, point.z);
    return !this.index.tiles.includes(key) || this.tiles.get(key)?.collider !== undefined;
  }

  /** Every tile that must be solid around this point is. */
  isReady(point: THREE.Vector3) {
    return this.index.tiles.every((key) => this.distance(key, point) >= SOLID || this.tiles.get(key)?.collider);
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
    const tile: Tile = { streets: [], solid: 0 };
    this.tiles.set(key, tile);
    this.loading++;
    try {
      const { scene } = await this.loader.parseAsync(await this.read(`${key}.glb`), '');
      const mesh = scene.getObjectByProperty('isMesh', true) as THREE.Mesh;
      const [column, row] = key.split('_').map(Number);
      mesh.removeFromParent();
      mesh.position.set(column * this.index.tile, 0, -row * this.index.tile);
      mesh.material = this.material;
      mesh.castShadow = true;
      mesh.receiveShadow = true;
      tile.streets = scene.userData.streets;
      tile.solid = scene.userData.solid;
      tile.mesh = mesh;
      this.scene.add(mesh);
    } catch (error) {
      console.error(`Tile ${key} failed to load`, error);
    } finally {
      this.loading--;
    }
  }

  private solidify(tile: Tile) {
    const { geometry, position } = tile.mesh!;
    const source = geometry.getAttribute('position');
    const points = new Float32Array(source.count * 3);
    for (let i = 0; i < source.count; i++) points.set([source.getX(i), source.getY(i), source.getZ(i)], i * 3);
    const shape = RAPIER.ColliderDesc.trimesh(points, new Uint32Array(geometry.index!.array.slice(0, tile.solid)));
    tile.collider = this.world.createCollider(shape.setTranslation(position.x, position.y, position.z));
  }

  private keyAt(x: number, z: number) {
    return `${Math.floor(x / this.index.tile)}_${Math.floor(-z / this.index.tile)}`;
  }

  /** Ground distance from a point to a tile's square. */
  private distance(key: string, point: THREE.Vector3) {
    const size = this.index.tile;
    const [column, row] = key.split('_').map(Number);
    const x = Math.max(column * size - point.x, 0, point.x - (column + 1) * size);
    const z = Math.max(row * size + point.z, 0, -point.z - (row + 1) * size);
    return Math.hypot(x, z);
  }
}
