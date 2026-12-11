import { defineConfig } from 'astro/config';
import { opendirSync, readFileSync, writeFileSync } from 'node:fs';
import { join } from 'node:path';
import { fileURLToPath } from 'node:url';

// Template indentation is ~15% of a product page (v0.7 R3, DECISIONS 86). After the build, every run of whitespace
// that contains a line break becomes a single line break, outside <script> (and there is no <pre>/<textarea> or
// white-space:pre on the site). Whitespace stays whitespace, so the rendered page is identical; only the indentation
// goes. Astro's own compressHTML stays off: it drops spaces between text and {expressions} at line breaks.
const squeeze = (html) =>
  html.split(/(<script\b[\s\S]*?<\/script>)/).map((part, i) => (i % 2 ? part : part.replace(/[ \t]*\n\s*/g, '\n'))).join('');
const indentless = {
  name: 'mtgev-indentless',
  hooks: {
    'astro:build:done': ({ dir }) => {
      const walk = (d) => {
        const h = opendirSync(d);
        let e;
        while ((e = h.readSync())) {
          const p = join(d, e.name);
          if (e.isDirectory()) walk(p);
          else if (e.name.endsWith('.html')) writeFileSync(p, squeeze(readFileSync(p, 'utf8')));
        }
        h.closeSync();
      };
      walk(fileURLToPath(dir));
    },
  },
};

// Fully static, zero client JS. The single small stylesheet is inlined to avoid a render-blocking request.
export default defineConfig({
  output: 'static',
  compressHTML: false,
  build: { inlineStylesheets: 'always' },
  integrations: [indentless],
});
