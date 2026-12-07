/**
 * Parameter uncertainty ("plausible worlds").
 *
 * A draw first picks one of R replicates. Each uncertain parameter group then gets a standard
 * normal shock that depends only on (replicate, group), never on the draw seed. All draws
 * that land in the same replicate share one consistent world, and parameters in the same
 * group move together.
 */

import { Stream, hash32 } from './prng.ts';

const REPLICATE_SALT = 0x5eed_0001;

export class World {
  private readonly worldSeed: number;
  private readonly shocks = new Map<string, number>();

  private constructor(
    readonly replicate: number,
    private readonly enabled: boolean,
  ) {
    this.worldSeed = hash32(replicate, REPLICATE_SALT);
  }

  /**
   * Worlds are shared: a shock depends only on (replicate, group), so one instance per
   * replicate keeps its shocks, and the tables cached against it, for every later draw and
   * context number (a context number reads all R replicates).
   */
  private static readonly cache = new Map<number, World>();
  private static readonly centralCache = new Map<number, World>();

  private static of(replicate: number, enabled = true): World {
    const cache = enabled ? World.cache : World.centralCache;
    let w = cache.get(replicate);
    if (!w) {
      w = new World(replicate, enabled);
      cache.set(replicate, w);
    }
    return w;
  }

  /** The world a draw lands in: replicate chosen from the draw seed. */
  static forDraw(drawSeed: number, replicates: number, enabled = true): World {
    return World.of(new Stream(drawSeed, 'replicate').int(replicates), enabled);
  }

  /** A specific replicate, e.g. to compute a statistic's range across all of them. */
  static forReplicate(replicate: number): World {
    return World.of(replicate);
  }

  /** The central world: every shock is zero, so tables are used exactly as published. */
  static central(): World {
    return World.of(0, false);
  }

  /** Standard normal shock for a parameter group, e.g. "births:NGA" or "q:NGA:female". */
  shock(group: string): number {
    if (!this.enabled) return 0;
    let z = this.shocks.get(group);
    if (z === undefined) {
      z = new Stream(this.worldSeed, group).normal();
      this.shocks.set(group, z);
    }
    return z;
  }
}
