import { resolve } from '$app/paths';
import { dataUrl } from '#lib/data.ts';

/** The built geo.ts, a file of its own (vite.config.ts); undefined in development. */
declare const __GEO_FILE__: string;

/** A GeoJSON MultiPolygon, [lon, lat] positions. */
interface MultiPolygon {
  type: 'MultiPolygon';
  coordinates: [number, number][][][];
}

export type GeoModule = typeof import('./geo.ts');

interface WorldFile {
  v: number;
  scale: number;
  countries: { iso3: string; at: [number, number]; rings: number[][] }[];
}

export interface WorldShape {
  features: { iso3: string; geometry: MultiPolygon }[];
  byIso3: Map<string, { iso3: string; geometry: MultiPolygon }>;
  /** A point inside each country (Natural Earth's label point), [lon, lat]. */
  points: Map<string, [number, number]>;
}

/** Decodes world.json (see pipeline/marbles_pipeline/world.py) into d3-geo geometries. */
export function decodeWorld(w: WorldFile): WorldShape {
  if (w.v !== 1) throw new Error(`world.json: unsupported version ${w.v}`);
  const features: WorldShape['features'] = [];
  const points = new Map<string, [number, number]>();
  for (const c of w.countries) {
    points.set(c.iso3, c.at);
    // Each exterior ring (clockwise) starts a polygon; holes (anticlockwise) join the last one.
    const polygons: [number, number][][][] = [];
    for (const r of c.rings) {
      let x = r[0]!;
      let y = r[1]!;
      const ring: [number, number][] = [[x / w.scale, y / w.scale]];
      let area = 0;
      for (let k = 2; k < r.length; k += 2) {
        const nx = x + r[k]!;
        const ny = y + r[k + 1]!;
        area += x * ny - nx * y;
        x = nx;
        y = ny;
        ring.push([x / w.scale, y / w.scale]);
      }
      if (area <= 0 || polygons.length === 0) polygons.push([ring]);
      else polygons[polygons.length - 1]!.push(ring);
    }
    if (polygons.length) {
      features.push({ iso3: c.iso3, geometry: { type: 'MultiPolygon', coordinates: polygons } });
    }
  }
  return { features, byIso3: new Map(features.map((f) => [f.iso3, f])), points };
}

let pending: Promise<{ geo: GeoModule; shape: WorldShape }> | undefined;

/** Loads d3-geo and the outlines once, on the first draw. */
export function loadWorld(): Promise<{ geo: GeoModule; shape: WorldShape }> {
  pending ??= Promise.all([
    import.meta.env.DEV
      ? import('./geo.ts')
      : (import(/* @vite-ignore */ `${resolve('/')}${__GEO_FILE__}`) as Promise<GeoModule>),
    fetch(dataUrl('world.json')).then(async (res) => {
      if (!res.ok) throw new Error(`world.json: HTTP ${res.status}`);
      return decodeWorld((await res.json()) as WorldFile);
    }),
  ]).then(([geo, shape]) => ({ geo, shape }));
  pending.catch(() => (pending = undefined));
  return pending;
}
