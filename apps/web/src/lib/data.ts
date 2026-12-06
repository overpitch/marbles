import { resolve } from '$app/paths';
import { httpDataSource, type DataSource } from '@marbles/engine';

export const DATA_BUILD = import.meta.env.VITE_DATA_BUILD ?? 'fixture';

let source: DataSource | undefined;

/** Shards are fetched in the browser only, from <base>/data/<build>/. */
export function getData(): DataSource {
  source ??= httpDataSource(`${resolve('/')}data/${DATA_BUILD}`);
  return source;
}
