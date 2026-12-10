import { defineConfig } from 'astro/config';

// Fully static, zero client JS. The single small stylesheet is inlined to avoid a render-blocking request.
export default defineConfig({
  output: 'static',
  // Whitespace compression drops spaces between text and {expressions} at line breaks; gzip makes it moot anyway.
  compressHTML: false,
  build: { inlineStylesheets: 'always' },
});
