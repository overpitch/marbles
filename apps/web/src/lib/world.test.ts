import { describe, expect, it } from 'vitest';
import { decodeWorld } from './world.ts';

describe('decodeWorld', () => {
  it('rebuilds rings, holes and points from the difference encoding', () => {
    // Clockwise 10° square from (0, 0), with an anticlockwise hole; and a point-only place.
    const w = decodeWorld({
      v: 1,
      scale: 10,
      countries: [
        {
          iso3: 'AAA',
          at: [5, 5],
          rings: [
            [0, 0, 0, 100, 100, 0, 0, -100, -100, 0],
            [20, 20, 50, 0, 0, 50, -50, 0, 0, -50],
          ],
        },
        { iso3: 'BBB', at: [1, 2], rings: [] },
      ],
    });
    expect(w.features).toHaveLength(1);
    const poly = w.byIso3.get('AAA')!.geometry.coordinates;
    expect(poly).toHaveLength(1);
    expect(poly[0]).toHaveLength(2);
    expect(poly[0]![0]).toEqual([
      [0, 0],
      [0, 10],
      [10, 10],
      [10, 0],
      [0, 0],
    ]);
    expect(w.points.get('BBB')).toEqual([1, 2]);
  });
});
