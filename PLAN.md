# PLAN: what to do next (PM)

The only planning file. Rulings go to the area `DECISIONS.md` files and history to git, not here. Keep it current
and short: delete an item when it is done.
Effort is for one AI agent: S < 1 h, M = one session, L = several sessions.

## Done (2026-12-14, merged into `main`)
DECISIONS 107-119; docs per area, RESUME folded into CLAUDE.md; accessibility; value-over-time axes; verdict-first
product page; one badge for "no number" with struck unused prices ranked in the list (not on the home page);
finish + frame card tags; quick filters (Main boosters, Secret Lair, To check); per-threshold simulation data;
strict spike support rule (avg7 AND avg within 1.5×) and the €0.25 gap rule; links open new tabs to the market;
DECISIONS 119 on the product page; branch previews on their own pipeline (`preview-data.yml`, `data-<branch>`);
DECISIONS 120: prices only from each market's own file, dates per market, hourly `probe.yml` (merged + live 14 Dec).

## B. Next: small site branch (Builder, Sonnet), approved list, then U
One small component shows the threshold in force, CSS only (`.bk-<t>` × `.mk-<k>`, no JS), worded from `rules.json`:
"Cards under €1 count as 0" or, at 0, "Every card counts (bulk threshold 0)", plus "change it at the top" linking
to the header picker. Placed where a number silently depends on it:
- **Home:** under "Best returns today, by product type" (the user's ask).
- **Set pages:** replaces "Values and returns follow the market and bulk threshold picked at the top".
- **Product page:** one line above the market panels (the verdict already names it; Typical, range, chance table
  and chart do not).
- **/products/:** already says it in its summary line (`products.js`); reuse the same wording, nothing new.
- **Home "Main boosters" tile:** first tile in "Best returns today", same shape as the others (count, best 3 by
  the same ranking rule, "All N main boosters →" to `/products/?group=main`), read from the published product
  groups (DECISIONS 117), never a set list in `site/`. The other tiles stay as they are.
- **/products/ filters (user):** Main boosters, Secret Lair and To check become checkboxes in the filter block,
  next to "Hide products without a usable sealed price" ("Only main boosters (521)", "Only Secret Lair (990)",
  "Only products to check (N)"), not chips; the "Show:" line is removed. They combine with the type tabs and with
  each other: the two group boxes are OR (both ticked = either group), "to check" narrows further. URLs unchanged
  (`?group=main`, `?tocheck=1`; both groups `?group=main,secret_lair`), so the home tile link keeps working.
- **Price dates per market (from N2):** pages say "Prices from 12 Dec" (the older market's date); show each
  market's own date with its market (`prices_dates`, product `sources.prices_dates`), and the source times on /status/.
- **Search Enter (user):** Enter opens the result only when there is exactly one match; with more, it goes to
  `/products/?q=<text>` (the list filtered by the same text; the form already targets `/products/` with `q`). The
  set results stay in the dropdown. Check the list's filter matches what the dropdown matched (names, set codes).
- **Value-over-time dots (user):** `Sparkline.astro` marks only the last date; draw a small dot on every price
  date on both lines (the last one stays larger), each with a `<title>` "14 Dec: €12.08" for hover. Axes unchanged.
- Not in the ⓘ texts or methodology (they explain the idea, not today's value).
Done: the line is right at each of the 4 thresholds × 2 markets on a preview; check passes; net lines small.

## U. Upcoming products
Planned in `docs/upcoming-products-plan.md` (decisions, facts check, manual products, look and feel). Nothing built.

## C. Carried over from the old plan
- "Best deal in <set>" line on set pages.
- Demand test: one post on r/mtgfinance around a set release, before more polish or other games.
- Later: price checks against identical products; movers (from ~2026-12-18); exact distribution (optional).
- After the splits: re-measure file sizes and drop the "known offenders" list in `CLAUDE.md` rule 5.

## D. Later (from the 2026-12-14 review)
- D2. Phone product list: Value and Return are off the right edge; rows as two-line cards.
- D3. Text that ignores the chosen market: set page "by Cardmarket sealed price" with TCGplayer picked; the product
  intro names both markets.
- D4. Product page in two levels (summary on top, details folded). Jargon to fix: "sheet with unequal weights",
  "Rare mythic with showcase", "The list". "€9.970" has 3 decimals.
- D5. Methodology: 5,761 words, 26 sections, ~34 phone screens. Put a "Can I trust these numbers?" summary and a
  glossary first; developer material (repo file names) last.
- D6. Product list tidy: two search boxes on one page, wordy status line, sort options look like links, column
  order differs from the set page.
- D7. Reader test (fresh agent, 3 tasks) on the live site.
- D8. Data rule: the home "Best returns" boxes open with unusual products (Nightmare Bundle Booster, Collector
  Booster Sample Pack, Starter Collection +178%). B5's field rule may help. Measure → decide → build.
- D9. Not checked: a product page with a To check box (needs a full build of this branch), Lighthouse speed.

## Known issues
- Preview data rebuilds on push need two repo secrets the user adds: `CLOUDFLARE_ACCOUNT_ID`, `CLOUDFLARE_API_TOKEN`
  ("Cloudflare Pages: Edit"). Until then, rebuild a preview by hand (Cloudflare dashboard, retry deployment).
- Local sample builds read `status_all.json` from the repo, not the fetched data folder (`site/src/lib/products.ts`,
  `site/src/pages/data/status_all.json.ts`): fold into B.
- Quinn's `verify/sample_check.py` still reads MTGJSON prices, so it disagrees with the engine since DECISIONS 120.
- Full site is 571 MB; own guard raised to 700 MB (warn 600) in `check.mjs`; Cloudflare caps 20,000 files (13,303).
