#!/usr/bin/env node
// Packages a local data build as dist/data-<build>.tar.gz for publishing as a GitHub Release.
// Usage: node tools/package-data.mjs 2026.0-m1
import { execFileSync } from 'node:child_process';
import { existsSync, mkdirSync } from 'node:fs';
import { fileURLToPath } from 'node:url';

const root = fileURLToPath(new URL('..', import.meta.url));
const build = process.argv[2];
if (!build) {
  console.error('usage: node tools/package-data.mjs <build>');
  process.exit(1);
}
const src = `${root}pipeline/data/build/${build}`;
if (!existsSync(`${src}/manifest.json`)) {
  console.error(`package-data: no data build at ${src}`);
  process.exit(1);
}
mkdirSync(`${root}dist`, { recursive: true });
const out = `${root}dist/data-${build}.tar.gz`;
execFileSync('tar', ['-czf', out, '-C', src, '.']);
console.log(`package-data: ${out}`);
console.log(`publish with: gh release create data-${build} ${out} --title "Data build ${build}"`);
