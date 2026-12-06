#!/usr/bin/env node
// Copies data builds into apps/web/static/data/<build>/ so the dev server and site build serve them.
// Usage: node tools/link-data.mjs            → the committed fixture
//        node tools/link-data.mjs 2026.0-m1  → also a local pipeline build
import { cpSync, existsSync, rmSync } from 'node:fs';
import { fileURLToPath } from 'node:url';

const root = fileURLToPath(new URL('..', import.meta.url));
const target = (build) => `${root}apps/web/static/data/${build}`;

const sources = [['fixture', `${root}fixtures/data/fixture`]];
for (const build of process.argv.slice(2)) {
  sources.push([build, `${root}pipeline/data/build/${build}`]);
}
for (const [build, src] of sources) {
  if (!existsSync(`${src}/manifest.json`)) {
    console.error(`link-data: no data build at ${src}`);
    process.exit(1);
  }
  rmSync(target(build), { recursive: true, force: true });
  cpSync(src, target(build), { recursive: true, dereference: true });
  console.log(`link-data: ${build} → apps/web/static/data/${build}`);
}
