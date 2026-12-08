import { createHash } from 'node:crypto';
import { fileURLToPath } from 'node:url';
import adapter from '@sveltejs/adapter-static';
import { sveltekit } from '@sveltejs/kit/vite';
import { build, defineConfig, type Plugin } from 'vite';

// GitHub Pages serves a project site from /<repo>; the deploy workflow sets BASE_PATH.
const base = (process.env.BASE_PATH ?? '') as '' | `/${string}`;

/**
 * The globe's d3-geo (src/lib/geo.ts) as a file of its own, _app/immutable/geo.<hash>.js. The
 * inline bundle strategy puts every script inside the page, dynamic imports included; the globe
 * is drawn after the story, so its code need not hold up the first draw.
 */
function geoFile(): Plugin {
  let code = '';
  let fileName = '';
  return {
    name: 'marbles-geo-file',
    apply: 'build',
    async config() {
      if (!code) {
        const out = await build({
          configFile: false,
          logLevel: 'silent',
          build: {
            write: false,
            minify: true,
            lib: {
              entry: fileURLToPath(new URL('./src/lib/geo.ts', import.meta.url)),
              formats: ['es'],
              fileName: () => 'geo.js',
            },
          },
        });
        const result = Array.isArray(out) ? out[0]! : out;
        if (!('output' in result)) throw new Error('geo.ts: unexpected build result');
        code = result.output[0].code;
        const hash = createHash('sha256').update(code).digest('hex').slice(0, 8);
        fileName = `_app/immutable/geo.${hash}.js`;
      }
      return { define: { __GEO_FILE__: JSON.stringify(fileName) } };
    },
    generateBundle() {
      if (this.environment.config.consumer === 'client') {
        this.emitFile({ type: 'asset', fileName, source: code });
      }
    },
  };
}

export default defineConfig({
  plugins: [
    geoFile(),
    sveltekit({
      compilerOptions: {
        runes: ({ filename }) =>
          filename.split(/[/\\]/).includes('node_modules') ? undefined : true,
      },
      adapter: adapter({ precompress: false, strict: true }),
      paths: { base },
      // Scripts and styles inside the page: on a 2 s round trip (DevTools' slow 3G) a separate
      // request for them costs a round before the draw button works (tools/check-throttled.ts).
      output: { bundleStrategy: 'inline' },
    }),
  ],
  server: { fs: { allow: ['../..'] } },
});
