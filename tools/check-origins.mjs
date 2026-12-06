#!/usr/bin/env node
// Privacy gate (requirements §1): the built site must make no third-party requests.
// Scans the static build for resource references to absolute http(s) URLs.
// Plain <a href> links (e.g. source citations) are allowed: they only load when the user clicks.
import { readFileSync, readdirSync, statSync } from 'node:fs';
import { join } from 'node:path';

const dir = process.argv[2] ?? 'apps/web/build';
const RESOURCE_PATTERNS = [
  /<(script|img|iframe|source|video|audio|embed)\b[^>]*\bsrc\s*=\s*["']?https?:\/\//gi,
  /<link\b[^>]*\bhref\s*=\s*["']?https?:\/\//gi,
  /url\(\s*["']?https?:\/\//gi,
  /@import\s+["']?https?:\/\//gi,
  /\b(fetch|import)\(\s*["'`]https?:\/\//gi,
  /navigator\.sendBeacon/gi,
];

const files = [];
const walk = (d) => {
  for (const name of readdirSync(d)) {
    const p = join(d, name);
    if (statSync(p).isDirectory()) {
      if (name !== 'data') walk(p);
    } else if (/\.(html|js|css)$/.test(name)) files.push(p);
  }
};
walk(dir);

const problems = [];
for (const f of files) {
  const text = readFileSync(f, 'utf8');
  for (const re of RESOURCE_PATTERNS) {
    for (const m of text.matchAll(re)) problems.push(`${f}: ${m[0].slice(0, 80)}`);
  }
}
if (problems.length) {
  console.error('check-origins: third-party resource references found\n  ' + problems.join('\n  '));
  process.exit(1);
}
console.log(`check-origins: ok (${files.length} files)`);
