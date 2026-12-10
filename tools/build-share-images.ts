#!/usr/bin/env -S npx tsx
// Draws the picture shown with a shared link (1200 × 630) from the built site's own jar, title and
// tagline, and the bitmap copies of the tab icon (apps/web/static/img/icon.svg).
// Run after `pnpm build` when the jar, the title or the tagline changes:
//   npx tsx tools/build-share-images.ts
import { readFileSync, writeFileSync } from 'node:fs';
import { createRequire } from 'node:module';
import { fileURLToPath } from 'node:url';

const web = fileURLToPath(new URL('../apps/web/', import.meta.url));
const { chromium } = createRequire(`${web}package.json`)(
  '@playwright/test',
) as typeof import('@playwright/test');

const browser = await chromium.launch();

// The prerendered page, with its styles but without its scripts and data requests.
const page = await browser.newPage({
  viewport: { width: 1200, height: 630 },
  colorScheme: 'light',
  reducedMotion: 'reduce',
});
await page.setContent(
  readFileSync(`${web}build/index.html`, 'utf8')
    .replace(/<script[^>]*>[\s\S]*?<\/script>/g, '')
    .replace(/<link [^>]*>/g, ''),
);
await page.addStyleTag({
  content: `
    main { display: block !important; padding: 0 !important; }
    main > .side > :not(.brand), main > :not(.side) { display: none !important; }
    .brand {
      position: static !important; display: grid !important; box-sizing: border-box;
      width: 1200px; height: 630px; padding: 0 80px;
      grid-template: 1fr 1fr / 440px 1fr; column-gap: 70px; align-items: center;
    }
    .brand .jar { grid-column: 1; grid-row: 1 / 3; width: 440px !important; }
    .brand h1, .brand .tagline { grid-column: 2; text-align: left !important; margin: 0 !important; }
    .brand h1 { grid-row: 1; align-self: end !important; font-size: 112px !important; }
    .brand .tagline {
      grid-row: 2; align-self: start !important; padding-top: 18px;
      font-size: 42px !important; line-height: 1.35 !important;
    }`,
});
await page.screenshot({ path: `${web}static/img/share.png` });

// Browsers without SVG icons, and phones' home screens (no transparency there).
const icon = readFileSync(`${web}static/img/icon.svg`, 'utf8');
for (const [name, size, pad, background] of [
  ['icon-48.png', 48, 0, 'transparent'],
  ['icon-180.png', 180, 18, '#fbfaf7'],
] as const) {
  const p = await browser.newPage({ viewport: { width: size, height: size } });
  await p.setContent(
    `<style>body{margin:0;background:${background}}svg{display:block;box-sizing:border-box;width:100vw;height:100vh;padding:${pad}px}</style>${icon}`,
  );
  writeFileSync(
    `${web}static/img/${name}`,
    await p.screenshot({ omitBackground: background === 'transparent' }),
  );
}
await browser.close();
