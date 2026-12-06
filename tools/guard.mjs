#!/usr/bin/env node
// Repository guard: keeps restricted microdata, large files and secrets out of git.
// Usage: node tools/guard.mjs --staged   (pre-commit hook)
//        node tools/guard.mjs --all      (CI: every tracked file)
import { execFileSync } from 'node:child_process';
import { readFileSync, statSync, existsSync } from 'node:fs';

const MAX_BYTES = 5 * 1024 * 1024;
const BLOCKED_PATHS = [
  /^pipeline\/data\//,
  /(^|\/)\.env($|\.)(?!example$)/,
  /\.(dta|sav|sas7bdat|por)$/i, // survey microdata formats (Stata, SPSS, SAS)
  /(^|\/)restricted\//,
];
const SECRET_PATTERNS = [
  /-----BEGIN [A-Z ]*PRIVATE KEY-----/,
  /AKIA[0-9A-Z]{16}/,
  /gh[pousr]_[A-Za-z0-9]{36,}/,
  /xox[baprs]-[A-Za-z0-9-]{10,}/,
  /(api[_-]?key|secret|password|token)\s*[:=]\s*['"][^'"\s]{12,}['"]/i,
];

const mode = process.argv[2] ?? '--staged';
const git = (args) => execFileSync('git', args, { encoding: 'utf8' });
const files = (
  mode === '--all'
    ? git(['ls-files'])
    : git(['diff', '--cached', '--name-only', '--diff-filter=ACMR'])
)
  .split('\n')
  .filter(Boolean);

const problems = [];
for (const file of files) {
  if (file === 'tools/guard.mjs') continue; // contains the patterns themselves
  if (BLOCKED_PATHS.some((re) => re.test(file))) {
    problems.push(`${file}: path is never allowed in git (restricted data or secrets)`);
    continue;
  }
  if (!existsSync(file)) continue;
  const size = statSync(file).size;
  if (size > MAX_BYTES) {
    problems.push(`${file}: ${(size / 1e6).toFixed(1)} MB exceeds the 5 MB limit`);
    continue;
  }
  const text = readFileSync(file, 'utf8');
  for (const re of SECRET_PATTERNS) {
    if (re.test(text)) problems.push(`${file}: looks like it contains a secret (${re})`);
  }
}

if (problems.length) {
  console.error('guard: blocked\n  ' + problems.join('\n  '));
  process.exit(1);
}
console.log(`guard: ok (${files.length} files checked)`);
