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
  readonly replicate: number;
  private readonly worldSeed: number;
  private readonly shocks = new Map<string, number>();

  constructor(
    drawSeed: number,
    replicates: number,
    private readonly enabled = true,
  ) {
    this.replicate = new Stream(drawSeed, 'replicate').int(replicates);
    this.worldSeed = hash32(this.replicate, REPLICATE_SALT);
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
