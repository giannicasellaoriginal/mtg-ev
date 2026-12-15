# site/: site area guide (Builder)

Read this, then `site/DECISIONS.md` (site rulings). Data you read: `docs/product-schema.md`. You do not need
`PLAN.md`, `pipeline/` code, or `docs/decisions-history.md` (open the history only to learn why a rule exists).
Never change a number or an explanation for looks; if data is missing, ask the PM (it is pipeline work).

## Map
| path | job |
|---|---|
| `src/layouts/Base.astro` | page shell: header (nav + `Settings.astro`), footer, meta |
| `src/pages/index.astro` | landing page (type tiles) |
| `components/ProductList.astro` + `src/scripts/list.ts` | the `/products/` and `/upcoming/` lists (static first view; the script re-renders from `/data/list.json`) |
| `src/pages/p/[id].astro` + `components/ProductPanel.astro` | product page; one panel per market (value, chances, top cards, slots) |
| `src/pages/s/[code].astro`, `s/sld/[n].astro`, `components/SetPage.astro` | set pages |
| `src/pages/methodology.astro`, `status.astro` | the short methodology (its six ids are the ⓘ targets; the detail is `docs/methodology.md`) and status |
| `src/pages/data/*` | the public JSON/text endpoints (product, card, set and history files: GitHub's `data` branch, `lib/links.js`) |
| `src/lib/` | data loading (`products.ts`, `datadir.js`), `rules.ts` (thresholds and labels from `rules.json`), lists (`plist.ts`, `sets.ts`; `listrow.ts`: rules, rows and words shared with the browser), the one "no number" badge (`badge.ts`, `cells.ts`), formatting |
| `src/styles/` | `site.css` (tokens, layout, setting rules), `panel.css`, `home.css`, `prose.css` |
| `scripts/` | `fetch-data.mjs` (prebuild), `check.mjs` + `test-price-not-used.mjs` (fixture: struck price, ranking) (`npm run check`) |

## Work loop
- Quick check: `bash scripts/check_all.sh site` (sample build + `npm run check`, ~30 s), once before the push.
- Read built pages as text from `site/dist/` (grep, or the preview browser's page text); screenshots only for looks.
- Preview for the user: push the branch; Cloudflare serves `https://<branch>.mtg-ev.pages.dev`.
- Every product: GitHub's "Site check" on push, not on the PC (root CLAUDE.md § Testing).

## Area rules
- One component per job; a page composes components, it does not duplicate their markup.
- What the build and the browser both need (list rules, markup, texts) is written once in `lib/listrow.ts`: pure functions, no
  file access; what comes from the data reaches the script as `data-*`.
- CSS: use the tokens in `site.css` (`--fg`, `--muted`, spacing `--s*`, sizes `--t-*`); no new colours without the PM.
- Market/threshold variants use the `.mk-<k>` / `.bk-<t>` classes, never JS, to switch.
