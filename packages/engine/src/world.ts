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

  /** The world a draw lands in: replicate chosen from the draw seed. */
  static forDraw(drawSeed: number, replicates: number, enabled = true): World {
    return new World(new Stream(drawSeed, 'replicate').int(replicates), enabled);
  }

  /** A specific replicate, e.g. to compute a statistic's range across all of them. */
  static forReplicate(replicate: number): World {
    return new World(replicate, true);
  }

  /** The central world: every shock is zero, so tables are used exactly as published. */
  static central(): World {
    return new World(0, false);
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
