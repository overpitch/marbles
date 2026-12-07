import { resolve } from '$app/paths';
import { httpDataSource, type DataSource } from '@marbles/engine';

export const DATA_BUILD = import.meta.env.VITE_DATA_BUILD ?? 'fixture';

let source: DataSource | undefined;

/** URL of a file of the data build, <base>/data/<build>/<path>. */
export function dataUrl(path: string): string {
  return `${resolve('/')}data/${DATA_BUILD}/${path}`;
}

/** Shards are fetched in the browser only, from <base>/data/<build>/. */
export function getData(): DataSource {
  source ??= httpDataSource(`${resolve('/')}data/${DATA_BUILD}`);
  return source;
}
