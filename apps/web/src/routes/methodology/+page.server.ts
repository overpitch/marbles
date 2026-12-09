import { Marked } from 'marked';
import type { PageServerLoad } from './$types';

export const prerender = true;

// Methodology text lives in docs/methodology/<locale>/ as markdown, converted at build time so
// the markdown library never reaches the browser.
const files = import.meta.glob('../../../../../docs/methodology/en/*.md', {
  query: '?raw',
  import: 'default',
  eager: true,
}) as Record<string, string>;

const slug = (s: string) =>
  s
    .toLowerCase()
    .replace(/<[^>]+>/g, '')
    .replace(/[^a-z0-9]+/g, '-')
    .replace(/^-|-$/g, '');

// The section headings of the file being parsed, in order, for the contents list.
let headings: { id: string; text: string }[] = [];

const marked = new Marked({
  renderer: {
    // Headings may end with {#id} for a stable anchor; otherwise the id is a slug of the text.
    heading({ tokens, depth }) {
      const raw = this.parser.parseInline(tokens);
      const m = raw.match(/^(.*?)\s*\{#([a-z0-9-]+)\}$/);
      const text = m ? m[1]! : raw;
      const id = m ? m[2]! : slug(text);
      if (depth === 2) headings.push({ id, text });
      return `<h${depth} id="${id}">${text}</h${depth}>\n`;
    },
  },
});

export const load: PageServerLoad = () => {
  const sections = Object.keys(files)
    .sort()
    .map((path) => {
      headings = [];
      const html = marked.parse(files[path]!, { async: false }) as string;
      return { html, headings };
    });
  return { sections };
};
