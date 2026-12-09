#!/usr/bin/env -S npx tsx
// Performance on a throttled phone (plan §7.3), measured in Playwright's Chromium with the
// throttling Lighthouse applies for its mobile runs (DevTools throttling):
// - "slow 4G": 562.5 ms round trip, 1.47 Mbit/s down, 0.68 Mbit/s up, CPU 4× slower;
// - "slow 3G" (the DevTools preset): 2 s round trip, 400 kbit/s each way, CPU 4× slower;
// - "3G Slow" (WebPageTest's profile): 400 ms round trip, 400 kbit/s each way, CPU 4× slower.
// The 6 s budget is checked on DevTools' slow 3G (the user's ruling, 2026-12-08) for the
// story's first sentence (country and year, shown while the rest loads: the user's ruling,
// 2026-12-09); the full story and the other two profiles are reported. Before the first story come the page (its
// scripts inside it), core.json and manifest.json (asked for from the page's head, so they wait
// while the page arrives) and then the drawn country's shard: at least two 2 s waits in a row
// on slow 3G, and every byte at 400 kbit/s.
// The built site is served over HTTP/2 with gzip, as GitHub Pages serves it, from a fresh cache
// (over HTTP/1.1 Chromium opens six connections to a host, which would add round trips). For each
// profile: time from navigation until the draw button is ready, until the first sentence and
// until the full story are shown after a birth year is entered at once; then a second draw.
// Then draw compute on the 4× slower CPU: drawing, context numbers and the story for drawn
// persons of the site's data build, with every shard already loaded (budget: 50 ms median).
//
// Build the site for the data build first:
//   node tools/link-data.mjs 2026.0-m11
//   VITE_DATA_BUILD=2026.0-m11 pnpm build
// Usage: npx tsx tools/check-throttled.ts [site dir = apps/web/build] [--build 2026.0-m11]
//        [--trials 5: visits per profile; the median is checked] [--verbose: every response,
//        when it arrived and its size] [--only 3G: profiles whose name contains this]
import { execFileSync } from 'node:child_process';
import { createReadStream, existsSync, mkdtempSync, readFileSync, rmSync, statSync } from 'node:fs';
import { createSecureServer } from 'node:http2';
import { createRequire } from 'node:module';
import type { AddressInfo } from 'node:net';
import { tmpdir } from 'node:os';
import { extname, join, normalize } from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';
import { gzipSync } from 'node:zlib';

const root = fileURLToPath(new URL('..', import.meta.url));
const args = process.argv.slice(2);
const site = args[0] && !args[0].startsWith('--') ? args[0] : join(root, 'apps/web/build');
const bi = args.indexOf('--build');
const dataBuild = bi >= 0 ? args[bi + 1]! : '2026.0-m11';
const VERBOSE = args.includes('--verbose');
if (!existsSync(join(site, 'data', dataBuild, 'manifest.json'))) {
  throw new Error(`no data build ${dataBuild} in ${site}/data (node tools/link-data.mjs ...)`);
}

const FIRST_DRAW_BUDGET_MS = 6000;
const BUDGET_PROFILE = 'slow 3G';
const COMPUTE_BUDGET_MS = 50;
const CPU_SLOWDOWN = 4;
const DRAWS = 60;
const ti = args.indexOf('--trials');
const TRIALS = ti >= 0 ? Number(args[ti + 1]) : 5;
const oi = args.indexOf('--only');
const ALL_PROFILES = [
  { name: 'slow 4G', latency: 562.5, down: 1638.4 * 0.9, up: 750 * 0.9 },
  { name: 'slow 3G', latency: 2000, down: 500 * 0.8, up: 500 * 0.8 },
  { name: '3G Slow (WebPageTest)', latency: 400, down: 400, up: 400 },
];
const PROFILES = ALL_PROFILES.filter((p) => oi < 0 || p.name.includes(args[oi + 1]!));

// A static HTTP/2 server that gzips text, as GitHub Pages does, with a throwaway certificate.
const certDir = mkdtempSync(join(tmpdir(), 'marbles-throttled-'));
execFileSync(
  'openssl',
  [
    ...['req', '-x509', '-newkey', 'ec', '-pkeyopt', 'ec_paramgen_curve:prime256v1', '-nodes'],
    ...['-days', '1', '-subj', '/CN=127.0.0.1', '-keyout', join(certDir, 'key.pem')],
    ...['-out', join(certDir, 'cert.pem')],
  ],
  { stdio: 'ignore' },
);
const tls = {
  key: readFileSync(join(certDir, 'key.pem')),
  cert: readFileSync(join(certDir, 'cert.pem')),
};
rmSync(certDir, { recursive: true });
const TYPES: Record<string, string> = {
  '.html': 'text/html',
  '.js': 'text/javascript',
  '.css': 'text/css',
  '.json': 'application/json',
  '.svg': 'image/svg+xml',
  '.png': 'image/png',
  '.ico': 'image/x-icon',
  '.webmanifest': 'application/manifest+json',
};
const gzCache = new Map<string, Buffer>();
const server = createSecureServer(tls, (req, res) => {
  const path = decodeURIComponent(new URL(req.url ?? '/', 'http://x').pathname);
  let file = normalize(join(site, path));
  if (!file.startsWith(normalize(site))) return res.writeHead(403).end();
  if (existsSync(file) && statSync(file).isDirectory()) file = join(file, 'index.html');
  if (!existsSync(file) && existsSync(`${file}.html`)) file = `${file}.html`;
  if (!existsSync(file)) return res.writeHead(404).end();
  const type = TYPES[extname(file)] ?? 'application/octet-stream';
  if (/^(text|application\/(json|manifest))|svg/.test(type)) {
    let body = gzCache.get(file);
    if (!body) gzCache.set(file, (body = gzipSync(readFileSync(file))));
    res.writeHead(200, { 'content-type': type, 'content-encoding': 'gzip' });
    return res.end(body);
  }
  res.writeHead(200, { 'content-type': type });
  createReadStream(file).pipe(res);
});
await new Promise<void>((ok) => server.listen(0, '127.0.0.1', ok));
const base = `https://127.0.0.1:${(server.address() as AddressInfo).port}`;

// Vite and Playwright are the web app's dependencies.
const require = createRequire(join(root, 'apps/web/package.json'));
const vite = (await import(pathToFileURL(require.resolve('vite')).href)) as typeof import('vite');
const { chromium, devices } = require('@playwright/test') as typeof import('@playwright/test');

// The engine and story, bundled for the page.
const out = await vite.build({
  configFile: false,
  logLevel: 'silent',
  build: {
    write: false,
    minify: true,
    lib: {
      entry: join(root, 'tools/throttled-entry.ts'),
      name: 'MarblesThrottled',
      formats: ['iife'],
      fileName: () => 'throttled.js',
    },
  },
});
const result = Array.isArray(out) ? out[0]! : out;
if (!('output' in result)) throw new Error('unexpected vite build result');
const bundle = result.output[0].code;

const browser = await chromium.launch();
const problems: string[] = [];
const secs = (ms: number) => `${(ms / 1000).toFixed(1)} s`;

type Profile = (typeof PROFILES)[number];

/** One visit from a fresh cache: the draw button, the first story, another draw. */
async function visit(p: Profile) {
  const context = await browser.newContext({ ...devices['Pixel 7'], ignoreHTTPSErrors: true });
  const page = await context.newPage();
  const cdp = await context.newCDPSession(page);
  await cdp.send('Network.enable');
  await cdp.send('Network.emulateNetworkConditions', {
    offline: false,
    latency: p.latency,
    downloadThroughput: (p.down * 1000) / 8,
    uploadThroughput: (p.up * 1000) / 8,
  });
  await cdp.send('Emulation.setCPUThrottlingRate', { rate: CPU_SLOWDOWN });
  const t0 = Date.now();
  let bytes = 0;
  const log: string[] = [];
  page.on('response', (r) => {
    const at = Date.now() - t0;
    void r
      .request()
      .sizes()
      .then((s) => {
        bytes += s.responseBodySize + s.responseHeadersSize;
        const kb = (s.responseBodySize / 1024).toFixed(1);
        log.push(`  ${secs(at)} ${kb} KB ${r.url().slice(base.length)}`);
      })
      .catch(() => {});
  });

  await page.goto(base, { waitUntil: 'commit' });
  const draw = page.getByRole('button', { name: /Draw (a|another) marble/ });
  await page.getByLabel('Your birth year').waitFor({ timeout: 60_000 });
  await draw.and(page.locator(':enabled')).waitFor({ timeout: 60_000 });
  const ready = Date.now() - t0;
  await page.getByLabel('Your birth year').fill('1990');
  await draw.click();
  // The first sentence: shown early while the shard loads, or with the story when it is quick.
  await page.locator('[data-block="birth"]').first().waitFor({ timeout: 60_000 });
  const first = Date.now() - t0;
  await page.locator('article [data-block="birth"]').waitFor({ timeout: 60_000 });
  const full = Date.now() - t0;
  const t1 = Date.now();
  await page.getByLabel('Your birth year').fill('1962');
  await draw.click();
  await page
    .locator('article [data-block="birth"]', { hasText: '1962' })
    .waitFor({ timeout: 60_000 });
  const second = Date.now() - t1;
  return { context, page, cdp, ready, first, full, second, bytes, log };
}

const median = (xs: number[]) => [...xs].sort((a, b) => a - b)[Math.floor(xs.length / 2)]!;
const spread = (xs: number[]) =>
  `${secs(median(xs))} (${secs(Math.min(...xs))}–${secs(Math.max(...xs))})`;

for (const p of PROFILES) {
  const runs = [];
  for (let k = 0; k < TRIALS; k++) {
    const v = await visit(p);
    runs.push(v);
    if (VERBOSE) console.log(`${p.name}, visit ${k + 1}:\n${v.log.join('\n')}`);
    if (k > 0 || p !== PROFILES[0]) await v.context.close();
  }
  const first = runs.map((r) => r.first);
  const budget = p.name === BUDGET_PROFILE ? ` (budget ${secs(FIRST_DRAW_BUDGET_MS)})` : '';
  console.log(
    `${p.name}, CPU ${CPU_SLOWDOWN}× slower, median (range) of ${TRIALS} visits: draw button ` +
      `ready ${spread(runs.map((r) => r.ready))}, first sentence ${spread(first)}${budget}, ` +
      `full story ${spread(runs.map((r) => r.full))}, ` +
      `another draw ${spread(runs.map((r) => r.second))}; ` +
      `${(median(runs.map((r) => r.bytes)) / 1024).toFixed(0)} KB transferred`,
  );
  if (p.name === BUDGET_PROFILE && median(first) > FIRST_DRAW_BUDGET_MS) {
    problems.push(`first draw, ${p.name}`);
  }
  const { page, cdp, context } = runs[0]!;

  if (p === PROFILES[0]) {
    // Draw compute, with the network out of the way: every shard is loaded before timing.
    await cdp.send('Network.emulateNetworkConditions', {
      offline: false,
      latency: 0,
      downloadThroughput: -1,
      uploadThroughput: -1,
    });
    await page.addScriptTag({ content: bundle });
    // tsx keeps function names with a __name helper the page does not have.
    await page.addScriptTag({ content: 'window.__name = (f) => f;' });
    const times = await page.evaluate(
      async ({ dataBuild, draws }) => {
        // eslint-disable-next-line @typescript-eslint/no-explicit-any
        const M = (window as any).MarblesThrottled;
        const http = M.httpDataSource(`/data/${dataBuild}`);
        const manifest = await http.manifest();
        const core = await http.core();
        const t = M.createTranslator('en', M.messages.en);
        const years: number[] = [];
        for (let i = 0; i < draws; i++) years.push(1950 + ((i * 37) % 77));
        // Load every shard the draws reach, then time them on the in-memory source.
        const shards = new Map<string, unknown>();
        const loader = {
          manifest: () => Promise.resolve(manifest),
          core: () => Promise.resolve(core),
          country: async (iso3: string) => {
            if (!shards.has(iso3)) shards.set(iso3, await http.country(iso3));
            return shards.get(iso3);
          },
        };
        const run = async (i: number) => {
          const p = await M.drawPerson(loader, { seed: M.hash32(0x7e57, i), birthYear: years[i] });
          M.renderStory(p, await M.contextFor(loader, p), manifest, t);
        };
        for (let i = 0; i < draws; i++) await run(i);
        const ms: number[] = [];
        for (let i = 0; i < draws; i++) {
          const s = performance.now();
          await run(i);
          ms.push(performance.now() - s);
        }
        return ms.sort((a, b) => a - b);
      },
      { dataBuild, draws: DRAWS },
    );
    const median = times[Math.floor(times.length / 2)]!;
    const p95 = times[Math.floor(times.length * 0.95)]!;
    console.log(
      `draw + context + story, CPU ${CPU_SLOWDOWN}× slower: median ${median.toFixed(1)} ms, ` +
        `95th percentile ${p95.toFixed(1)} ms (budget ${COMPUTE_BUDGET_MS} ms)`,
    );
    if (median > COMPUTE_BUDGET_MS) problems.push('draw compute');
  }
  if (p === PROFILES[0]) await context.close();
}

await browser.close();
server.close();
if (problems.length) {
  console.error(`over budget: ${problems.join(', ')}`);
  process.exit(1);
}
