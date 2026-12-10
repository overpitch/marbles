# Marbles MVP: Technical Plan

_Draft v1, 2026-12-05. Implements [requirements.md](requirements.md) (v1), release 1:
"Born in the user's birth year", births 1950 to the reference year. Revised 2026-12-06: no
IPUMS International (see "IPUMS International refused" in §13)._

---

## 1. Shape of the system

```
 ┌───────────────────────────── offline, on the user's machine ─────────────────────────────┐
 │                                                                                          │
 │  public sources ──┐                                                                      │
 │  (WPP, PIP, WID,  │   Python pipeline                      TS engine (Node)              │
 │   UN DESA, GBD…)  ├─► fetch → harmonize → estimate ─► shards ─► trade banks ─► validate  │
 │  restricted       │            (+ admin-1 crosswalk,      │       + template render     │
 │  microdata ───────┘             raking, disclosure)       │                             │
 │  (DHS, MICS, PUMS; gitignored, never leaves the machine)  │                             │
 └───────────────────────────────────────────────────────────┼─────────────────────────────┘
                                                             ▼
                               data build (e.g. 2026.1), published as a GitHub Release
                                          (the open-data publication)
                                                             │
                                  GitHub Actions: build site + attach data build
                                                             ▼
                          GitHub Pages: SvelteKit static app + /data/2026.1/* shards
                                                             │
                                                             ▼
                        Browser: TS engine samples the drawn person from shards
```

The **TypeScript simulation engine is the one source of truth for sampling.** The browser
runs it for each draw. The pipeline runs the same engine in Node to pre-simulate trade banks
(§5.6), run calibration checks (§8) and render template samples (§6.3). Python never
re-implements sampling. It only estimates the tables the engine reads.

---

## 2. Things the user needs to start now (lead times)

| #   | Action                                                                                                                                                                                                 | Why                                                     | Lead time              |
| --- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ | ------------------------------------------------------- | ---------------------- |
| U1  | Register with **The DHS Program** and request datasets for all countries/surveys. Describe the project as a non-commercial public educational simulator that publishes only aggregated derived tables. | Birth hands, mortality gradients, fertility             | Days per request batch |
| U2  | Register with **UNICEF MICS**.                                                                                                                                                                         | Birth hands where DHS is absent                         | Days                   |
| U3  | ~~Register with **IPUMS International**~~ Refused 2026-12-06 (no institutional affiliation). Replaced by public-use files (US ACS PUMS and CPS, no registration) and GDIM/WCDE marginals.              | Joint structure for non-DHS countries and older cohorts | —                      |
| U4  | Create an **IHME GBD** account (Results Tool download).                                                                                                                                                | Causes of death                                         | Same day               |
| U5  | Read each source's terms on **publishing derived tables**. MICS done 2026-12-06 (see [data-terms.md](data-terms.md)); DHS when files arrive; GBD before M8.                                            | Requirements §11 open data                              | —                      |
| U6  | ~~Choose the code license~~ Done: MIT.                                                                                                                                                                 | Repo setup                                              | —                      |

Raw downloads go in `pipeline/data/restricted/` (gitignored). Credentials go in a local
`.env` (gitignored) or the OS keychain.

---

## 3. Repository layout

```
marbles/
├── docs/                      requirements, this plan, methodology sources (markdown)
├── pipeline/                  Python (uv-managed)
│   ├── pyproject.toml
│   ├── marbles_pipeline/
│   │   ├── fetch/             public-source downloaders (cached, checksummed)
│   │   ├── ingest/            DHS / MICS / PUMS readers → harmonized parquet
│   │   ├── geo/               admin-1 boundaries, survey-region crosswalks, simplification
│   │   ├── estimate/          birth hands, raking, mortality, wealth, migration, outcomes, causes
│   │   ├── uncertainty/       interval → distribution parameters, replicate groups
│   │   ├── disclose/          min-cell checks, collapsing, smoothing
│   │   ├── export/            shard writers, manifest, source registry
│   │   └── cli.py             `marbles-pipeline <stage>`; stages cache to data/interim
│   └── data/                  gitignored: raw/, restricted/, interim/, build/
├── packages/
│   ├── engine/                TS: PRNG, shard types, sampler, life walk, outcomes, trade
│   └── content/               ICU message files (en), story templates, banned-word list
├── apps/web/                  SvelteKit static app
├── tools/                     Node scripts: build trade banks, calibrate, render samples
├── .github/workflows/         ci.yml, deploy.yml
├── pnpm-workspace.yaml
└── .pre-commit-config.yaml    blocks restricted paths, large files, secrets
```

- **Tooling:** pnpm workspaces for TS; **uv** for Python (not installed yet; M0 installs it).
- **Pipeline orchestration:** a plain Python CLI. Stages are idempotent and cached by input
  hash, with a `make`-style top-level target (`make data`). No workflow engine needed at
  this scale.

---

## 4. Data model (shards)

All shards live under `/data/<build>/`. Numbers are quantized integers in JSON; GitHub Pages
gzips JSON. From schema 15 the long integer tables travel as differences, which gzip packs
into about two thirds of the bytes: births by year in `core.json` (from the year before) and
the life tables in country shards (from the year before, then from the age below). The engine
sums them back on load (`decodeCore`, `decodeCountry` in `packages/engine/src/data-source.ts`).
If the size budgets in §7.3 are missed, switch to a binary typed-array container.

### 4.1 `manifest.json`

- `build` (e.g. `2026.1`), `referenceYear`, `minBirthYear` (1950), `replicates` (R).
- `sources[]`: id, title, publisher, edition/year, URL, license, citation text.
- `shards{}`: path → byte size. SHA-256 checksums are in `SHA256SUMS` beside the manifest
  (kept out of it from schema 14: they were 15 KB gz of a file every visit loads).
- `fidelity{}`: ISO3 × period → tier, which also feeds the methodology page.

### 4.2 `core.json` (loads first; target ≤ 60 KB gz)

- Countries: ISO3, display name, historical names by year range (e.g. BGD: "East Pakistan"
  1947–1971), admin-1 count, fidelity tier.
- **Births by country × birth year** (1950–ref) with uncertainty parameters.
- Sex ratio at birth by country × year.

### 4.3 `country/<ISO3>.json` (on demand; target ≤ 120 KB gz each)

- **Birth places:** admin-1 × urban share of births, by 5-year birth period.
- **Birth hand:** joint table of wealth decile (within-country) × mother's education ×
  father's education (4 levels each: none / primary / secondary / tertiary) per
  admin-1 × urban × period, stored as Dirichlet parameters (mean shares + effective sample
  size, so uncertainty comes with the table).
- **Wealth mapping:** within-country rank → global PPP percentile, by year (§5.3).
- **Mortality:** WPP single-age probability of dying `q(sex, age, year)` for 1950–2100
  (projections are used for expected lifespan); relative-risk coefficients by stratum and
  age band; calibration factors (§5.2).
- **Migration:** annual emigration hazard by sex × age band × period; destination shares by
  period; rural → urban hazard by age band × period.
- **Outcomes:** conditional tables for education attained, adult wealth decile and children
  ever born (§5.5).
- **Causes of death:** shares of ~20 GBD level-2 causes by sex × age band × year.
- Every table carries `src` ids (into the manifest) and `ci` (interval or distribution
  parameters).

### 4.4 `trade/<birthYear>.json` (target ≤ 100 KB gz each)

A pre-simulated bank of N = 10,000 drawn persons per birth year. Each record holds its
**seed** and four axis values (expected or actual lifespan, wealth percentile, years of
schooling, survived to 5). See §5.6.

### 4.5 `geo/world.topo.json` and `geo/admin1/<ISO3>.topo.json`

Simplified with mapshaper in the pipeline (target: world ≤ 60 KB gz; admin-1 ≤ 80 KB gz
per country).

---

## 5. Model and engine

### 5.1 Determinism and uncertainty

- **PRNG:** a counter-based generator (e.g. Philox or a SplitMix64-style hash) keyed by
  `(drawSeed, streamName)`. Each decision gets its own named stream, so results don't depend
  on load order or on how many numbers an earlier step consumed.
- **Two-stage draw** (requirements §9):
  1. Pick a **replicate** `r ∈ [0, R)` from the seed (R = 200, tunable).
  2. Each uncertain parameter group `g` gets its shock from `hash(r, g)`: a standard normal on
     the logit/log scale for rates, a Dirichlet draw for tables. Parameters in the same group
     move together, so correlated uncertainty, such as one survey feeding many cells, stays
     correlated.
- **Bit-reproducible across JS engines:** the bank (§5.6) is simulated in Node and replayed
  in Safari, Chrome and Firefox, so the engine must not depend on `Math.exp/log/pow`
  rounding at decision points.
  - Decisions compare **integer** uniform draws against **integer-quantized** probabilities.
  - Transcendental functions needed for sampling (normal, gamma) use the engine's own
    deterministic implementations.
  - A CI test replays bank records in all three browsers (§8).

### 5.2 Birth and the life walk

1. **Country** ~ births share in birth year Y (core shard).
2. Load `country/<ISO3>`. Sample **admin-1 × urban**, then **sex**.
3. **Birth hand** ~ Dirichlet-perturbed joint table for that cell: wealth decile, mother's
   and father's education.
4. **Walk** for each year `t = Y … ref`, at age `a = t − Y`, in the current country `c`:
   - **Death:** `q_i = q_c(sex, a, t) × RR(stratum_i, a) × k_c(sex, a, t)`, where the stratum is
     wealth quintile × urban × mother's education × region group.
     - RR coefficients come from DHS birth histories (under-5) and sibling histories (adult)
       plus a literature prior. Where data are thin, they are pooled hierarchically across
       countries.
     - The calibration factor `k` is computed in the pipeline so the population-weighted mean
       of `q_i` over that year's survivors equals the WPP table value.
   - If dead: sample the **cause** from GBD shares for (c, sex, age band, t). Stop.
   - **Migration:** emigrate with probability `h_c(sex, a, t)`, then sample a destination. If
     the drawn person moves, `c` changes and the new country's shard loads. Separately,
     rural → urban with probability `u_c(a, t)`.
5. **Expected lifespan** for a drawn person alive at the reference year: computed
   analytically, with no simulation, from future `q` on the cohort diagonal using WPP
   projections, the same RR and the projected `k`.

### 5.3 Global wealth percentile

- Within-country rank comes from the DHS/MICS wealth index (weighted percentile) or an asset
  index built the same way from census or survey variables (US ACS PUMS / CPS; other public
  census samples where their terms allow). Countries with neither borrow a donor country's
  joint structure (§10.2 of the requirements).
- Rank → global percentile per year: country distributions from **PIP percentiles**, with the
  top ~1% replaced by **WID** shares, combined into a global PPP distribution weighted by
  population.
- **Gap to resolve in M5:** PIP lineup years begin around 1981. For 1950–1980, backcast each
  country's distribution by holding the earliest observed shape and shifting the mean with
  GDP per capita (Maddison Project), checked against WID where it has early series.
  Document this, and give those years wider uncertainty.

### 5.4 Admin-1 geography over time

- One **stable admin-1 boundary set** (present-day, from an open-licensed source chosen at
  pipeline setup, e.g. geoBoundaries).
- DHS "regions" are survey sampling regions and change between rounds. The pipeline keeps a
  **crosswalk per survey**: survey region → stable admin-1, split by population share where
  they don't nest. The DHS Spatial Data Repository boundaries help build it.
- Countries are present-day (as in WPP). The narrative may add the historical name
  ("then East Pakistan") from `core.json`.

### 5.5 Attributes today or at death ("matching to real survey people")

The shipped data may contain no respondent rows (requirements §11), so matching becomes a
**chain of conditional tables estimated from respondents** at build time:

1. **Education attained** ~ P(own education | parents' education, sex, cohort, urban at
   birth, country of birth). Mobility comes from the **World Bank Global Database on
   Intergenerational Mobility (GDIM)**. Marginals are raked to **Wittgenstein Centre (WCDE)**
   attainment by country × cohort × sex.
2. **Adult wealth decile** ~ P(wealth | own education, age band, urban, current country),
   plus a rank-persistence term from wealth at birth. Fitted on DHS/MICS/PUMS adults, so
   only survivors are in the fitting data (survivor bias handled, as required). For migrants,
   the destination's table is used, conditioned on foreign-born where the census records
   birthplace. Elsewhere this is a documented simplification.
3. **Children ever born** ~ P(CEB | sex, education, cohort, urban, country), from DHS/MICS
   birth histories and US PUMS/CPS. Truncated at the age reached (alive) or the age at death.

These steps add three sources: **GDIM**, **WCDE** and **Maddison Project**. All are open;
they need adding to requirements §10.1.

### 5.6 The 100-marble trade

- The pipeline runs the engine in Node to simulate **N = 10,000 drawn persons per birth year**
  and stores each one's seed and four axis values (§4.4).
- **Client:** sample 100 records from the bank (seeded), and show the spread on each axis with
  the user's drawn person's position.
- **Swap:** pick one of the 100 at random and **replay its seed** through the engine, loading
  its country shard, for the full reveal. Replay must match the bank's axis values exactly
  (§5.1, tested in CI).
- The user's own drawn person comes from a fresh seed, not from the bank. Its four axis values
  come straight from the engine.

### 5.7 Context numbers

Context lines such as "about 1 in 7 babies born in your region that year died before age one"
are **computed by the engine from the same tables and replicate** that produced the drawn
person, population-weighted over the relevant cell. The context therefore always agrees with
the simulation. The popover cites the underlying sources and the conditioning level
(admin-1 × urban × year, or coarser where the data are).

---

## 6. Web app

### 6.1 Routes

- `/`: one-paragraph intro (no judgment words) and a birth-year input (number or select).
  Years before 1950 get a plain "not yet supported" message. Hidden modes are absent from
  the UI.
- `/draw`: the result. **State stays in memory and is not put in the URL**, so a copied link
  never reveals the user's birth year. _(Open question O1.)_
- `/methodology`: built from `docs/methodology/*.md` plus the manifest (sources table,
  fidelity tiers by country).
- `/about`

### 6.2 Components

- `BirthYearForm`
- `Story`: the template-rendered paragraph
- `GlobeCard`: d3-geo orthographic on canvas. Rotates to the birth country, loads its admin-1
  layer and pins the region, with a second pin for the current or death place if the drawn
  person migrated. With `prefers-reduced-motion` it jumps instead of animating. The canvas is
  `aria-hidden`, with a visible text equivalent.
- `DataCards`: expandable sections for birth, life, today/at death.
- `Num`: a hedged number that opens a popover (`<button aria-expanded>`) with range, source,
  year and conditioning level.
- `TradePanel`: four axis strips, each showing 100 dots with the user's drawn person
  highlighted; a "Swap for one of these 100, at random" button; one use per draw.
- `NotSupported`

### 6.3 Narrative templates

- Story = an ordered list of **sentence blocks** (birth, family, early-death or survival,
  migration, today/at death, context). Each block is an ICU MessageFormat message with
  `select` on sex and alive/dead and `plural` on counts.
- **i18n library:** whichever of Paraglide JS or svelte-i18n (intl-messageformat) supports
  ICU `select`/`plural` with the smallest bundle; decided in M1 by a spike.
- **Template harness** (Node): render ≥ 100,000 seeded draws and check:
  - every block variant is exercised (coverage report);
  - no unresolved placeholders, and agreement holds;
  - no contradictions (e.g. a dead drawn person with a "today" sentence);
  - the banned-word lint;
  - it writes `review/samples.md`, a stratified sample covering every branch, **for the user's
    review** before release.

### 6.4 Number formatting

- `formatFrequency(p, ci)` → "about 1 in 7" or "23 out of 100", with precision chosen from
  the interval width. Unit-tested against a table of cases.

---

## 7. Quality gates

### 7.1 Accessibility (WCAG 2.2 AA)

- axe-core in Playwright on every page and state.
- A manual screen-reader pass (VoiceOver iOS and macOS, TalkBack) before release.
- Keyboard-only walkthrough of draw → popovers → trade.

### 7.2 Privacy

- CI check: the built site contains no third-party origins (fonts and all assets self-hosted).
- No analytics, cookies or localStorage of the birth year.

### 7.3 Performance (mobile-first, low-end)

Lighthouse CI on Moto G-class throttling with slow 4G, plus a manual 3G check:

| Budget                                   | Target                    |
| ---------------------------------------- | ------------------------- |
| JS (gz), initial route                   | ≤ 90 KB                   |
| `core.json` + world topology             | ≤ 120 KB                  |
| Time to first draw result on slow 3G¹    | ≤ 6 s                     |
| Draw compute (sample + walk + narrative) | ≤ 50 ms on low-end device |

¹ DevTools' slow 3G (2 s round trip, 400 kbit/s), CPU 4× slower; the result is the story's
first sentence (country and year), the rest follows (rulings of 2026-12-08 and 2026-12-09).

### 7.4 Data governance

- Pre-commit hooks and CI block `pipeline/data/**`, files > 5 MB and secret patterns.
- The `disclose` stage enforces a **minimum unweighted cell size** (default 25, tunable)
  before any table derived from microdata is exported. Undersized cells collapse into their
  parent (admin-1 → country, decile → quintile) or are shrunk toward it.
- Export writes a disclosure report, kept with the data build.
- **DHS condition (stated at registration, 2026-12-06):** "re-distribution of any DHS
  micro-level data, either directly or within any tool/dashboard, is not permitted." Marbles
  ships no respondent-level records in the app or the data release: only aggregated
  proportions that passed the disclosure stage. Tables derived from microdata keep few
  dimensions, so that no published cross-classification comes close to describing individuals.

---

## 8. Validation (the "high fidelity" proof)

A calibration suite runs the engine in Node over large simulated cohorts (≥ 200,000 per
tested birth year) and compares the results to targets the model was **not** directly fitted
to where possible:

| Check                                                                                                 | Target                                   |
| ----------------------------------------------------------------------------------------------------- | ---------------------------------------- |
| Births by country, by year                                                                            | WPP (should match within sampling error) |
| Survival curve by country × sex on the cohort diagonal                                                | WPP life tables                          |
| Under-5 mortality by wealth quintile and by urban/rural                                               | DHS published estimates (STATcompiler)   |
| Survivors by **current country** and age at the reference year (tests migration + mortality together) | WPP population by age                    |
| Foreign-born share by destination × age                                                               | UN DESA migrant stock                    |
| Educational attainment by cohort × sex                                                                | WCDE                                     |
| Global wealth percentiles of the reference-year living cohort                                         | PIP/WID                                  |
| Cause-of-death mix by age band                                                                        | GBD                                      |
| Bank replay: N sampled bank records reproduce exactly                                                 | in Chromium, WebKit and Firefox          |

The suite writes `validation/report.md` and `report.json` per data build; the methodology
page's "How the model is checked" section summarizes them.

---

## 9. CI/CD

- **`ci.yml`** (every push/PR): lint (eslint, ruff), type-check (tsc, svelte-check, mypy),
  unit tests (vitest, pytest), engine property tests (fast-check), template harness on a
  fixture data build, Playwright + axe on the fixture build, the privacy origin check.
- **Data builds run locally**, because they need restricted microdata.
  `make data BUILD=2026.1` → pipeline → trade banks → validation → tarball.
  Publishing creates a **GitHub Release** `data-2026.1` holding the shards, the open-data
  tables (CSV/Parquet), source licenses and citations, the disclosure report and the
  validation report.
- **`deploy.yml`** (on main): build the SvelteKit static site, download the pinned data
  release into `/data/<build>/`, run Lighthouse CI, deploy to **GitHub Pages**.
- A small **fixture data build** of 3–4 countries, built only from public data, lives in the
  repo so CI and contributors can run everything without restricted access.

---

## 10. Milestones

Sizes are relative: S < M < L < XL.

| #   | Milestone                                  | Delivers                                                                                                                                                                           | Size |
| --- | ------------------------------------------ | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ---- |
| M0  | **Foundations**                            | Repo, workspaces, uv, pre-commit guards, CI skeleton, license, Pages deploy of a placeholder                                                                                       | S    |
| M1  | **Thin vertical slice (public data only)** | WPP births + life tables at country level; engine (PRNG, replicates, walk without RR or migration); minimal story; birth-year form; death year/age; deployed. Also the i18n spike. | M    |
| M2  | **Traceability plumbing**                  | Source registry, manifest, `Num` popovers, `formatFrequency`, uncertainty groups end to end, methodology page skeleton                                                             | M    |
| M3  | **Microdata ingest + geography**           | DHS/MICS/PUMS readers → harmonized schema; stable admin-1 set; survey crosswalks; disclosure stage                                                                                 | XL   |
| M4  | **Birth hands**                            | Admin-1 × urban birth shares; joint wealth × parents' education tables; raking; donor assignment; fidelity tiers                                                                   | L    |
| M5  | **Global wealth scale**                    | PIP + WID stitching; 1950–1980 backcast                                                                                                                                            | M    |
| M6  | **Mortality gradients**                    | RR estimation, calibration factors, expected lifespan                                                                                                                              | L    |
| M7  | **Migration**                              | Emigration hazards, destinations, rural → urban                                                                                                                                    | L    |
| M8  | **Life outcomes + causes**                 | Education (GDIM/WCDE), adult wealth, children ever born; GBD causes incl. pre-coverage modeling                                                                                    | L    |
| M9  | **Trade**                                  | Bank generation, cross-browser replay test, `TradePanel`                                                                                                                           | M    |
| M10 | **Experience**                             | Full templates + harness + your review; globe card; data cards; accessibility pass; performance budget                                                                             | L    |
| M11 | **Validation + launch**                    | Calibration suite green, methodology page complete, data release, launch; send links to each survey's contacts (data-terms.md)                                                     | M    |

M1 runs on public data only, so it can start before the registrations (U1–U4) clear. M3 is
the critical path once access arrives.

---

## 11. Risks

| Risk                            | Impact                                                | Mitigation                                                                                                                                                          |
| ------------------------------- | ----------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Pre-1985 birth hands (no DHS)   | Least reliable starting hands, 1950s–70s              | No IPUMS census rounds (access refused): DHS/MICS retrospective histories; GDIM/WCDE/WUP marginals by cohort; donor structure; widest uncertainty; documented tiers |
| PIP has no lineup before ~1981  | Wealth percentiles for early cohorts                  | Maddison-based backcast + WID cross-check (§5.3)                                                                                                                    |
| GBD year coverage               | Cause of death for early-life deaths in the 1950s–80s | GBD starts in 1990 (O3): earlier deaths take the 1990 causes for the same country, sex and age, marked as modeled                                                   |
| Survey-region instability       | Admin-1 accuracy                                      | Per-survey crosswalks; fall back to country level                                                                                                                   |
| Data terms vs open publication  | Could block publishing some derived tables            | U5 review; min-cell disclosure; publish only what the terms permit and keep the rest as site-only shards if needed                                                  |
| Cross-engine float differences  | Trade replay mismatch                                 | Integer decision rule, own transcendental functions, CI replay test                                                                                                 |
| Shard size creep                | Slow on low-end phones                                | Budgets in CI; quantization; binary container fallback                                                                                                              |
| Migration flows from stock data | Plausible but modeled moves                           | Shares living abroad from UN migrant stock (1990+) and World Bank bilateral stocks 1960–2000 for earlier; validated against foreign-born shares                     |

---

## 12. Open questions (for the user)

All answered on 2026-12-06 (requirements change log):

- **O1. URL state:** memory only. The seed and birth year never go into the URL.
- **O2. Requirements updates:** done, deviation by deviation; see the requirements' change log.
- **O3. GBD start year:** GBD starts in 1990; deaths before 1990 take the 1990 causes for the
  same country, sex and age, and the number's sources say they are modeled from 1990.
- **O4. Share-alike boundaries:** Natural Earth admin-1 (public domain) replaces geoBoundaries
  for every country. Where Natural Earth 5.1.2 predates a reform (Kenya, the DR Congo, Ghana,
  Nepal), a drawn person's region shows the survey's own region name; Natural Earth's unit is
  used only for the crosswalk and the globe pin. No geoBoundaries for any country (ruled
  2026-12-07).

---

## 13. Progress log

### M0 + M1 (2026-12-05)

Done: repo skeleton (pnpm workspaces, uv pipeline, pre-commit guard, ESLint/Prettier, ruff/mypy,
CI and Pages deploy workflows), and a working birth-year slice on public data.

Decisions and deviations made during the build:

- **WPP 2024, not 2026.** No WPP 2026 files were found at the UN's download paths, so build
  `2026.0-m1` uses WPP 2024. Years 2024–2026 come from its medium-variant projections.
- **Life walk timing:** the age-`a` probability of dying is taken from the life table of calendar
  year `birthYear + a`, and death is dated to that year. This is accurate to within a year; it
  can be refined later with the life tables' `ax` values.
- **Uncertainty placeholders:** WPP 1950–2023 estimates have no published intervals. M1 uses
  documented defaults: log-SD 0.03 on each country's births and logit-SD 0.05 on each country ×
  sex mortality schedule. M2 replaces these with source- and tier-based values.
- **i18n: `intl-messageformat`** (about 18 KB gzipped), chosen for full ICU `select`/`plural`
  support. Paraglide was not tried; the whole app's JS is about 52 KB gzipped, inside the 90 KB
  budget.
- **Toolchain:** SvelteKit 3 (config lives in `vite.config.ts`; `#lib/*` imports replace `$lib`),
  Svelte 5 runes, Vite 8. TypeScript is pinned to 6.x because svelte-check does not yet run on
  TypeScript 7.
- **Normal shocks** use the Irwin–Hall approximation (sum of 12 uniforms), which needs only
  addition and so is bit-reproducible in every JS engine.
- **Shard sizes (full build):** `core.json` 58 KB gzipped; country shards about 52 KB gzipped;
  the whole build is about 24 MB across 237 countries.
- **Playwright/axe and the cross-browser replay test** were deferred to M2/M9; M1 was checked by
  hand in the browser (draw, validation, focus handling, mobile layout, no third-party requests).

### M2 (2026-12-06)

Done: source registry and manifest, natural-frequency formatting, uncertainty groups from the
pipeline through to the screen, numbers that open to show their range and source, the
methodology page, and Playwright + axe tests in CI.

Decisions and deviations:

- **Shard schema v2.** `core.json` gains `birthsLogSd` (one SD per year) and `birthsUncertainty`;
  each country shard gains `qLogitSd`, `qUncertainty` and `nameIn`; sources carry
  `projectedFrom`. v1 (m1) shards do not load in the v2 engine, so deploying needs a new data
  release, `data-2026.0-m2`.
- **Assumed margins depend on the period.** WPP still publishes no intervals for 1950–2023, so the
  SDs are assumed and labelled as such (`assumed-wpp-v1`, documented in the methodology page). They
  narrow from 1950 to 1990 and widen again for projected years (2024 on): births log-SD
  0.10 → 0.03 → 0.04; mortality logit-SD 0.20 → 0.06 → 0.08.
- **Context numbers show the central estimate, not the drawn replicate.** The estimate uses the
  tables as published; the range is the 5th–95th percentile of the same statistic across all 200
  replicates. The drawn person's own replicate only affects the draw.
- **Rounding rule.** Candidates run coarse to fine. The first one inside the range _and_ within a
  quarter of the range's width of the estimate is used. Without the second condition, an estimate
  of 0.557 with range 0.50–0.61 showed as "about 60 out of 100". Below 1 in 5 the form is "1 in
  N", falling back to "N out of 100" when no "1 in N" fits a narrow range.
- **Inline disclosure, not a popover.** A tapped number opens a panel under its sentence (one at a
  time, `aria-expanded`/`aria-controls`, Escape returns focus to the number). It works the same on
  touch, keyboard and screen readers and needs no positioning code.
- **Country names with articles** ("in the United States", "in the Philippines") come from a short
  list in the pipeline (`names.py`), along with short names for long WPP names.
- **Methodology is markdown** in `docs/methodology/en/`, rendered at build time (`marked`,
  prerendered). The tone lint runs over it; "worse" was added to the banned words.
- **Playwright + axe** run the built site against the fixture on desktop Chrome and a Pixel 7
  profile: a draw, an open number panel scanned with axe (WCAG 2.2 AA), Escape focus, input errors,
  methodology anchors, and a check that no request leaves the site. The cross-browser replay test
  stays in M9.

### M3, first pass (2026-12-06): code and public geography; microdata pending

No registered microdata is on this machine yet (U1–U3), so M3 was built against the documented
file formats and tested on synthetic files. It runs on real surveys once access arrives.

- **Harmonized schema** (`ingest/schema.py`): `births` (one row per child in a birth history) and
  `persons` (household members, census persons). Codes are harmonized to small vocabularies.
  Where sources measure differently the difference is kept as data: `edu_basis` is "attended"
  for DHS/MICS and "completed" for IPUMS.
- **Readers:** DHS BR and PR (Stata, from zips or unpacked), MICS6 births (SPSS), IPUMS
  International CSV extracts. Parents' education comes from household links (DHS `hv112`/`hv114`,
  IPUMS `MOMLOC`/`POPLOC`). Survey weights are normalized to mean 1 per survey.
- **Local calendars:** Nepal (−681 months) and Ethiopia (+92) are converted. Any other survey
  whose interview dates fall outside its fieldwork years (from the DHS API) is refused, rather
  than read with wrong dates; Afghanistan 2015 is the known case to add when its files arrive.
- **MICS education** is harmonized from value labels; an unrecognized label stops the read.
  MICS3–5 layouts are refused until mapped.
- **Stable admin-1 set:** geoBoundaries gbOpen ADM1 (simplified), 198 countries. The 39
  territories it does not divide get one whole-territory unit. Ids are readable slugs
  (`NGA-lagos`). Each unit keeps its country's license; see O4 for share-alike.
- **Survey crosswalks:** DHS survey regions (level 1 and 2) and names come from the public DHS
  API. Each region maps to admin-1 by **name** where it uniquely matches an overlapping unit,
  by **nesting** where one unit holds ≥95% of it, and otherwise is **split** by area share.
  Simplified boundaries from two sources disagree most on small units (Chandigarh came out 17%
  Punjab by area), which is why names win. Area shares stand in for population shares in splits
  (Nigeria's zones, Brazil's macro-regions); a population grid is a later refinement. Where a
  survey has a finer region variable that nests (Nigeria's states), estimation should use it.
- **Full public build:** 3,282 admin-1 units across all 237 WPP countries (1,468 under
  share-alike licenses). 346 of 377 DHS Program surveys have usable region boundaries in the
  API; their 3,403 level-1 regions map by name (65%), nest (15%) or split (20%). Low area
  coverage (113 regions) is mostly islands, where the two sources draw coastlines differently.
- **Disclosure stage** (`disclose.py`): DHS's reporting convention, at least 25 unweighted
  respondents behind every published proportion. Groups below that take their nearest passing
  parent's distribution (admin-1 × urban → admin-1 → country), recorded per row; groups with no
  passing parent are suppressed. An export gate refuses tables with counts or small bases.
- **First real MICS files (2026-12-06):** 11 MICS downloads, 8 with birth histories, read
  into 248,000 births: Algeria, Iraq, Kyrgyzstan, Lao PDR, Mongolia, Turkmenistan, Tunisia,
  Viet Nam. Cuba 2019, Thailand 2022 and Montenegro 2025 (MICS7) did not run the birth-history
  module, so they will feed only the persons table. Real files needed three changes: searching
  nested download folders, falling back to Windows code pages for non-UTF-8 SPSS files
  (Mongolia: Cyrillic), and education labels in French and Spanish. Labels that join two levels
  ("Pre-school or none/Primary") are decided explicitly in `EDU_OVERRIDES`, and every label
  seen so far is pinned in a test. Iraq's top category, "Upper secondary +", folds higher
  education into secondary, so Iraq shows no higher-educated mothers. Infant deaths in birth
  histories come out below UN IGME for several surveys (Viet Nam, Mongolia, Lao), as expected
  from under-reporting; levels will come from WPP, with surveys used for relative gradients.
- **Not yet:** MICS persons and other MICS rounds, IPUMS USA/CPS, DHS women's file (children ever
  born), MICS region crosswalks (no public boundary API; need per-survey tables), and the
  terms-of-use checklist for publishing derived tables (U5).

### M5 (2026-12-06): global wealth scale

- **Sources:** PIP percentiles (100 bins per survey, 2021 PPP; 172 countries, 2,515 survey
  shapes), PIP line-up (every country and year 1981–2026, 219 countries), WID top 1% pre-tax
  income shares (215 countries), Maddison Project 2023 GDP per capita (169 countries), WPP 2024
  population for weights.
- **Model** (`pipeline/marbles_pipeline/wealth/`): 100 levels per country-year, 1950–2026.
  Shape from PIP surveys, blended between surveys and held outside them, matching the line-up's
  welfare type (income or consumption). Countries with no survey shape (45, e.g. Afghanistan,
  Saudi Arabia, North Korea) get a log-normal fitted to PIP's modeled mean and median. Level from
  the line-up mean. Top percentile raised to WID's top 1% share where WID is higher. Before
  1981, the 1981 mean moves with Maddison GDP per capita (elasticity 1), chained to the region's
  average growth where a country's series is short or missing. 18 territories without PIP
  estimates use a donor (French overseas departments → France, Western Sahara → Morocco, …).
  The Channel Islands' joint PIP series stands in for Jersey and Guernsey; Argentina's is
  urban-only, with a wider margin.
- **Global percentile** at 21 within-country ranks (0, 0.05, …, 1) per country-year: the
  WPP-weighted share of the world below that level. Uncertainty: each country-year's log mean
  gets an SD by basis (survey 0.05 … donor 0.40; backcast adds elasticity and distance terms);
  64 Monte Carlo worlds, with one shock per country across years, give a global-percentile SD
  per rank.
- **Checks** (`data/interim/wealth/report.json`): share of the world below $3/day matches PIP's
  global figure within 0.21 percentage points in all 46 years 1981–2026 (47.0% in 1981, 9.7% in
  2026). World Gini 0.69–0.71 from 1950 to 2000, 0.65 by 2026, close to top-adjusted estimates
  and a little above Bourguignon–Morrisson's ~0.64 for 1950 (they used no top correction).
- **Shards: schema v3.** Each country shard has `wealth` (`ranks`, `gp`, `gpSd`, `basis` per
  year, `uncertainty`, `src`). The engine adds `globalPercentile(country, year, rank, world)`,
  linear between ranks, shifted by `gpSd × shock("wealth:ISO")`. A draw samples the
  household's within-country rank uniformly (its correct marginal; M4 birth hands will tie it to
  region and parents' education) and records the global percentile and basis. The story gains
  one context number: "In 1962, about N out of 100 people in the world lived on less than the
  household you were born into", with range, basis note and sources; methodology §wealth
  documents the scale and its assumed margins (`assumed-wealth-v1`).
- **Data release `data-2026.0-m5`** (2026-12-06): schema v3, 237 countries, public sources only.
  It replaces the never-published m2 build; the repository variable `DATA_BUILD` is still unset,
  so nothing is deployed yet.
- **Known limits:** the bottom percentile of income surveys is noisy (rich countries' poorest
  1% report near-zero incomes), so ranks below 0.05 can map far down the world scale; mixing
  income and consumption surveys makes consumption countries look a little more equal; no WID
  cross-check of the pre-1981 backcast yet (WID's own national series are available for it).

### IPUMS International refused (2026-12-06)

IPUMS International declined access: its agreements with the national statistics offices that
supply its census samples allow only non-profits/NGOs and academically affiliated researchers,
and the user is independent. Requirements §10.1–10.5 and this plan are revised:

- **United States:** ACS PUMS and CPS straight from the US Census Bureau (public domain, no
  registration) replace IPUMS USA and CPS. They need their own reader; the IPUMS CSV reader
  (`ingest/ipums.py`) stays for now, unused, and is a template for it.
- **Other countries without DHS/MICS** (high-income countries, China, much of Latin America,
  the Gulf): donor-country joint structure from DHS/MICS, raked to the country's own marginals,
  including parents' education by cohort from **GDIM** and **WCDE**. These are the lower
  fidelity tier and carry wider ranges. National statistics offices' own public census samples
  (candidates: Brazil, Mexico, Canada) can raise individual countries later, once their terms
  are checked for publishing derived tables (U5).
- **Births 1950–1985:** DHS/MICS retrospective birth histories (reaching about 30 years before
  each survey) plus GDIM/WCDE cohort marginals; these years stay the least certain.
- **Not pursued:** an academic collaborator or a non-profit to qualify for IPUMS. Either adds a
  lot of overhead, and the microdata would have to stay with the collaborator.

### M4, first pass (2026-12-06): birth hands from MICS

Built on the 8 MICS surveys with birth histories (Algeria, Iraq, Kyrgyzstan, Laos, Mongolia,
Tunisia, Turkmenistan, Viet Nam); DHS countries follow when access arrives.

- **MICS household rosters** (`hl.sav`) now read into `persons`, for all 11 surveys. Parents'
  education comes from each parent's own roster entry (`ED4`/`ED5A`, joined by `HL14`/`HL18`),
  not MICS's derived `felevel`: in Viet Nam, Laos and Kyrgyzstan its "father not in the
  household" code is the same as the top level's, and Tunisia's has an unlabeled code. Mothers'
  education in `births` also comes from the roster, for the same coding as fathers' (Iraq's
  women's file folds higher education into "Upper secondary +"). Mongolia's and Turkmenistan's
  single general school is split into primary and secondary by grade. Roster labels in English,
  French and Spanish are pinned in tests; "NON REPONSE" no longer reads as "no education".
- **Wealth deciles** (`windex10`) added to the schema; Tunisia 2018 publishes only quintiles, so
  deciles are cut from its wealth score, with household members weighted, oriented by the
  published quintiles (its score runs from richest to poorest).
- **Places:** MICS publishes no region boundaries, so each survey's regions are listed by hand
  (`geo/mics_regions.py`) with display names. Province-level surveys (Iraq, Laos, Kyrgyzstan,
  Turkmenistan; Ulaanbaatar) map 1:1 to the stable admin-1 set; grouped regions (Viet Nam's six,
  Algeria's seven programming regions, Tunisia's seven, Mongolia's four) stay as regions until
  a population grid lets them split into provinces.
- **Deviation from §4.3: a chain of conditional tables, not one joint table.** P(place × urban),
  P(wealth decile | place, urban), P(mother | wealth quintile, urban, place), P(father | mother,
  wealth quintile, urban). Each table is small enough that few groups fall below the 25-person
  threshold (none were suppressed; fallbacks are in `data/interim/hands/report.json`), and the
  main dependencies are kept. Fathers' table comes from children under 15 living with both
  parents.
- **Window:** births in the 15 years before the interview; a survey's hand applies from 15 years
  before it through the reference year. Other years have tier "none" (uniform rank, no place or
  parents shown). Raking to period marginals (WCDE, GDIM, WUP) will extend hands back in time.
- **Uncertainty:** each distribution carries an effective sample size (Kish, divided by an
  assumed design effect of 2). The engine perturbs shares per world as p·e^(σz), σ = 1/√(ess·p),
  capped at 1.5: a first-order Dirichlet, exact at the central world (`survey-sampling-v1`).
- **Shards: schema v4.** Country shards carry `hands` (surveys, each with `places`, `place`,
  `wealth`, `motherEdu`, `fatherEdu`, `fromYear`), or null. The draw samples the hand, then the
  within-country rank inside its wealth decile, then the global percentile. The story adds
  "You were born in a rural area of the Red River Delta." and "Your mother had been to secondary
  school, and your father had never been to school.", and the wealth number's details say
  whether the rank came from a survey. The committed fixture has no hands (no tables derived
  from registered microdata are committed); engine tests use a synthetic survey.
- **Not yet:** DHS hands, donor countries, raking, a context number for parents' schooling,
  splitting grouped regions, and survival by circumstances (M6). Publishing MICS-derived tables
  in a data release waits on the U5 terms check.

### U5 for MICS (2026-12-06)

The access conditions in all 11 MICS readmes were checked and recorded in
[data-terms.md](data-terms.md). Shards and data releases may carry MICS-derived shares that
passed disclosure, as the registration described, with obligations: cite each survey (done:
`mics-<SurveyId>` manifest sources with producer, reference id and download date, replacing the
generic MICS source in shards), send UNICEF an update to the described objectives before the
first release with MICS tables (household wealth and child survival were not named; sent with
the M6 survival work, not as a same-day amendment to the registration, and until then MICS
tables stay in local builds), label
MICS-derived tables in release notes as results under the MICS conditions rather than openly
licensed, and send the site and release links to each survey's contacts at launch.

### M6, first pass (2026-12-06): mortality gradients and expected lifespan

- **Relative risks by age band** (0, 1–4, 5–14, 15–69, 70+), as log relative indexes of
  inequality over the within-country wealth rank: `log RR = g × (0.5 − rank)`, applied by wealth
  fifth.
  - **Under 5:** published DHS rates by wealth quintile (STATcompiler API, 1q0 and 4q1 for the
    ten years before each survey, with intervals; 294 surveys, 78 countries). Per-survey
    weighted slopes, a random-effects mean per country (the between-survey spread estimated
    across all countries), empirical-Bayes shrinkage to the region (PIP regions, ≥ 3 surveyed
    countries) or the pooled mean. Countries without DHS take the region's mean with the
    between-country spread as uncertainty. Typical poorest-to-richest fifth: about 1.6 (under 1)
    and 2.4 (1–4), in line with Chao et al. (2018).
  - **15–69:** Broadbent et al. (Lancet Public Health 2026): RII 2.33 (1.51–3.60) for childhood
    economic circumstances; one shared shock for all countries. **70+:** half the log RII
    (assumed). **5–14:** halfway between the country's 1–4 gradient and the adult one (assumed).
  - **Joint under-5 model where a survey hand is drawn:** a weighted Poisson model of MICS birth
    histories (births in the ten years before each interview, months of exposure censored at
    the interview, so `interview_month` was added to the births schema), pooled over the 8
    surveys with survey fixed effects: wealth (log RII), rural, mother's primary / secondary /
    higher. Cluster-robust covariance; shards carry coefficients and the Cholesky factor, and
    the engine draws correlated shocks. Only 10 coefficients and their covariance leave the
    stage; they stay in local builds until the MICS objectives update is sent.
- **Deviation from §5.2: calibration in the engine, not the pipeline.** Each draw follows its
  birth cohort's mix of strata (5 wealth fifths, or 40 = fifth × rural × mother's level from the
  perturbed hand tables) and divides by the survivors' mean relative risk each year, so the
  cohort's death probability equals the (perturbed) life table's in every world, including the
  effect of perturbed gradients and hand tables. Arithmetic only, so it stays bit-reproducible;
  an exact test checks the identity. Cost: about 3 ms per context computation over 200 worlds.
- **Expected lifespan:** for the living, from the same calibration run on WPP medium-variant
  projections, stored every 5 years to 2100 (`qProj`) and interpolated; held after 2100.
  Shown as a new context number ("If you stay in Tajikistan, you can expect to live to about 74, on
  current projections."), with its range across worlds.
- **Shards: schema v5** (`mortality`, `qProj`; +10 KB gzipped per country). A new uncertainty
  kind, `mixed` (published intervals for some parts, assumed margins for others), with its own
  sentence in number details.
- **Check against published DHS rates** (engine fifths vs the latest survey; levels follow WPP
  by design, so ratios are the comparison): India 2.5 vs 2.7, Bangladesh 1.7 vs 1.6; Nigeria 2.3
  vs 3.2 and Peru 3.6 vs 2.6, where the country gradient averages surveys whose gradients
  differ over time.
- **Not yet:** gradients that change over time; region within the country; adult gradients
  from DHS sibling histories (when DHS access arrives); the drawn person's own schooling and
  income as an adult (M9); migration (M7). The calibration suite (§8) will add U5MR by fifth
  and urban/rural against STATcompiler for all DHS countries.

### Data release 2026.0-m6 (2026-12-06)

Published as GitHub release `data-2026.0-m6` (schema v5, 15.3 MB), built with the new
`build --public` option, which leaves out birth hands and the MICS mortality model and refuses to
finish if any shard or manifest source still carries registered-microdata tables. The local build
with MICS tables is `2026.0-m6-mics`; it stays local until the MICS objectives update is sent.

### M7, first pass (2026-12-06): moves to other countries

- **Deviation from §5: prevalence, not hazards.** No source gives emigration hazards by age for
  every country and year, so moves follow the share of each birth cohort living abroad,
  A(age, year, sex), and the engine moves people so that its walk reproduces it:
  - From UN International Migrant Stock 2024 (origin × destination × sex, every 5 years 1990–2020,
    and 2024), spread over age with each destination's foreign-born age profile (IMS
    2020 by age; the world profile where a destination has none), divided by the birth
    country's resident population by age from WPP 2024 (minus its own foreign-born, floored at
    10% of the population). 232 places; MAF, GGY, XKX, BLM and JEY have no data and get no
    moves.
  - Each year, someone at home leaves with probability max(0, A(a+1, t+1) − A(a, t)) / (1 −
    A(a, t)); someone abroad returns with probability max(0, A(a, t) − A(a+1, t+1)) / A(a, t).
    Bilinear over age midpoints and stock years, held outside them (pre-1990 uses 1990). One
    logit shock per birth country (`mig:ISO`), assumed sd 0.5 in 1950 falling to 0.15 by 1990,
    0.2 from 2025 (`assumed-migration-v1`).
  - Destination drawn from the birth country's stock shares in the year of the move
    (destinations reaching 0.5% in any year, renormalized to the countries in the build).
- **Survival abroad:** the residence's life table, with the birth cohort's calibration kept
  (the relative risk is rescaled by the residence's q over the birth country's cohort mean).
  Expected lifespan uses the residence. Shards: **schema v6** (`migration`; +1.5 KB gzipped for
  India).
- **Story:** a sentence per move ("In 1969, aged 9, you moved to Saudi Arabia."), where the
  drawn person lives or died, and a context number: the share of the birth cohort alive in a
  year that lived in another country, with its range and sources.
- **Check** (20,000 simulated men per row, share living abroad in 2024 vs the UN-derived
  share): Mexico 1980 14.8% vs 14.0%; Philippines 1985 8.4 vs 7.9; Syria 1995 36.7 vs 35.9;
  Poland 1975 12.4 vs 11.9; India 1990 2.7 vs 2.6; Bosnia 1970 40.8 vs 39.3. Slightly high
  because migrants mostly live where death rates are lower.
- **Not yet:** rural → urban moves within a country (needs the DHS/MICS residence histories
  or WUP); moves between foreign countries and short stays; destinations by age (Indian
  emigrants include partition-era stocks in Pakistan, given to young movers too); migrant
  mortality different from the destination's.

### Data release 2026.0-m7 (2026-12-06)

Published as GitHub release `data-2026.0-m7` (schema v6, 15.7 MB), built from 912d5f9 with
`build --public`: no birth hands or MICS mortality model. Not deployed; the `DATA_BUILD`
repository variable is not set. The local build with MICS tables is `2026.0-m7-mics`.

### M8, first part (2026-12-06): schooling

- **Cohort shares (WCDE v3, SSP2).** Six levels (none, some primary, primary, lower secondary,
  upper secondary, post-secondary), by country and sex, for each birth year read at ages 30–34
  in birth year + 32, interpolated between the 5-yearly tables (1950–2015 reconstruction, 2020
  base, projections after; births from 1989 read projected years). Read from the Centre's
  CC BY 4.0 Zenodo records (back-projection V02, projections V15), not the Data Explorer,
  which states no license. 15 countries
  have no reconstruction (LBY, ERI, PNG, UZB and others): cohorts past 30 in 2020 are read from
  2020 at their age. 37 small places take their region's mean.
- **Persistence (GDIM 2023).** Deviation from §5.5: not a table of P(own | parents), but one
  polychoric correlation per country and decade cohort (1940s–1980s), fitted to GDIM's 5 × 5
  higher-parent × child tables (all children). Rank measures (MU050 with random tie-breaking)
  shrink toward zero where most parents had no schooling (Ethiopia 1950s: 0.03 by rank, 0.46
  polychoric). Typical value about 0.5. Interpolated between decade midpoints, held after the
  1980s with a growing margin; region or pooled means for the 84 places without GDIM.
- **Engine.** Gaussian copula: the parents' position is the higher parent's level among the
  cohort's parents (from the perturbed hand tables, random within ties) where a survey hand
  applies, else the household's wealth rank (assumed proxy). Deterministic Φ and Φ⁻¹
  (`normCdf`, `probit`: erfc fit with `dexp`, bisection). Drawn only for those who reached 25;
  stream `life.schooling`. Shards: **schema v7** (`schooling`; +3 KB gzipped for India).
- **Story.** A sentence for the level, and a context number: the share of the birth cohort
  (same sex) who went as far or further (or, for none, who never went to school), with an
  assumed range and the WCDE source.
- **Check** (20,000 simulated women or men per row, uniform household ranks): shares by level
  match WCDE within sampling error (India women 1960: 59.7% none vs 59.9%). Share finishing
  upper secondary or more, poorest to richest fifth: India men 1990 15% → 86%; Nigeria women
  1975 9% → 49%; US men 1960 67% → 99%; China women 1965 7% → 35%. On the local MICS hand
  tables (births 2010, not yet reachable), schooling rises steeply with the parents' level.
- **Not reachable yet:** the survey hands cover births from 2003–2008, too recent to reach 25,
  so all schooling so far follows household wealth.
- **Terms:** both WIC2023 records and GDIM are CC BY 4.0 (data-terms.md).
- **Not yet:** schooling's effect on adult mortality, adult wealth and children; schooling in
  the destination country for children who moved; a calibration check against DHS attainment
  by wealth quintile (§8; done 2026-12-08).

### M8, second part (2026-12-06): children ever born

- **Cohort mean (WPP 2024, fertility by 5-year age group).** Completed fertility of each birth
  cohort = Σ over single ages 10–54 of the age group's rate in birth year + age (medium variant;
  projected from 2024). The same diagonal gives the age profile (shares by 5-year group).
  Margin: assumed log-scale SD for estimated years (0.10 for cohorts aged 30 in 1950 → 0.04 by
  1990), and for projected years WPP's 80% PI, summed along the lower and upper bounds (treats
  a cohort's projected years as fully correlated, so wider than per-year).
- **Schooling (WIC2023 V15, ASFR_AE_SSPs_V15.csv).** SSP2, 2020–2025: TFR by the mother's level
  relative to lower secondary, per country (region mean for 37 small places). Held for all
  cohorts (assumed), renormalized over the cohort's own schooling shares so the cohort mean is
  kept; scaled in each world by 1 + 0.25 z (assumed).
- **Shape (DHS STATcompiler, FE_CEBA_W_\*, women 45–49).** 366 surveys, 86 countries, means
  2.4–8.8. logit PPR_k = a_k + b_k log μ for k = 0..9 (linear is enough: a quadratic term cuts
  the residual SD by under 0.02); PPR_9 held beyond 9 (geometric tail); a common logit shift
  matches the mean exactly. Against the surveys: RMSE 2.2 points for the share with no children
  and for the share with two, 3.1 for 10+ (bias −1.2). World shock on PPR_0 with the residual SD
  (0.58). Means below 2.4 are extrapolated.
- **Engine.** `fertility.ts`: deterministic `dlog` (power-of-two scaling and an atanh series)
  for log μ; bisection for the shift; count drawn parity by parity, each birth age from the
  profile (men +4 years, assumed); only births before death or the reference year count.
  Schooling is now drawn (not shown) from age 10 so children can depend on it. Stream
  `life.children`. Shards: **schema v8** (`fertility`).
- **Story.** "You had / have had / so far have had N children", shown from 25 or after a first
  child, and the cohort's average ("had" / "are expected to have", one decimal, range). For men
  a note that the averages are women's.
- **Check:** 6,000 simulated Nigerian women born 1965 across levels average the cohort mean
  within 4%; fixture women born 1960 alive in 2026: 6% with no children.
- **Not yet:** fertility by household income or residence; men's own fertility; the children's
  own lives.

### M8, third part (2026-12-06): income as an adult

- **Deviation from §5.5:** not a fitted P(adult wealth | education, age, urban, country) table
  (that needs adult microdata: DHS is pending, MICS covers 8 countries and IPUMS was refused).
  Instead a Gaussian copula on two correlations:
  - parents → adult household, r = the World Bank GDIM income database's IGE (father-son,
    TSTSLS, cohorts 1980s-90s, 87 economies, CC BY 4.0), read as a correlation of log incomes
    (equal dispersion across generations, assumed), capped at 0.85; region mean (≥ 3 countries)
    or pooled mean elsewhere;
  - own schooling position → adult household, kappa = 0.45 everywhere (assumed).
  - z_a = a·z_s + b·z_p + c·ε, with a, b solved from r, kappa and the schooling persistence rho;
    b < 0 is clamped to 0 (a = kappa). Stream `life.adultWealth`; world shocks `adult:r:ISO`
    (SD 0.08, 0.15 borrowed) and `adult:kappa` (SD 0.1).
- **Placement:** one rank over adult life, in the country of residence (migrants placed like
  everyone there), on the world scale in the reference year or the death year. Shown from 25.
- **Story.** "As an adult, you live in X, where about N out of 100 households live on less than
  yours." and the world-scale context number (range from the wealth scale only). Schema **v9**
  (`adultWealth`).
- **Not yet:** urban/rural and age in the adult table;
  migrants' place in the destination distribution.

### Wealth scale: finer ranks at the ends (2026-12-06)

The shard's within-country ranks were every 5%, interpolated linearly. A country's first
percentile can sit far below its second (US 1965: rank 0 at the world's 9th percentile, rank 0.05
at the 73rd), so the bottom 5% was spread evenly across that gap (rank 0.01 → 22nd). Ranks now
also include 0.01–0.04 and 0.96–0.99 (rank 0.01 → 39th, 0.02 → 60th).

### M9 (2026-12-06): the 100-marble trade

- **Bank.** `tools/build-trade.ts` (tsx) runs the engine over a data build: N = 10,000 drawn
  persons per birth year (fixture: 1,000), the i-th from seed `bankSeed(Y, i)` =
  hash32(salt, Y, i), so seeds are not stored. Columnar `trade/<Y>.json`: lifespan and wealth
  in tenths, school years, and two digit strings (expected; reached 5: 0/1/2); about 44 KB
  gzipped for 10,000. Added to the manifest's shard list with hashes. About 1,000 draws a
  second in Node, so a full build's banks take a few minutes.
- **Axes** (`tradeAxes`): lifespan (age at death, or expected), wealth today or at death (new
  `DrawnPerson.endWealth`: adult household, else birth household's rank in the residence
  country at the end year), years of schooling (new `schoolYears`: level → 0/3/6/9/12/15,
  capped by age − 6; schooling is now drawn from age 6), reached 5 (yes/no/not yet).
- **App.** 100 distinct records chosen with the draw seed (stream `trade.sample`), four strips
  (dots stacked by value, the user's marble marked; pictures are aria-hidden, captions carry
  the counts), one swap (stream `trade.pick`) that replays the record's seed for the full
  story and logs an error if the axes differ from the bank.
- **Replay check** (plan §8): `e2e/replay.spec.ts` bundles the engine with Vite, injects it
  into the page and replays 280 fixture records in Chromium, Firefox and WebKit: all exact.
  CI now installs all three browsers.
- **Not yet:** the bank is regenerated by hand after each data build (README); no animation.

### M11, first part (2026-12-06): calibration suite

- **Run.** `tools/calibrate.ts` draws 200,000 people per cohort (1955–2015 every 10 years)
  with `uncertainty: false` and writes tallies plus the engine's own targets to
  `<build>/validation/sim.json` (~1 min). `marbles-pipeline validate` compares them with the
  sources and writes `report.json` and `report.md`; a figure matches within 4 standard errors
  of the simulation's sampling error.
- **Results on 2026.0-m8.** Births 84/84, survival 696/696, children 36/36. Schooling 112/120:
  the share without schooling is 1–8 points low in India 1955–1985 and Egypt 1955, because the
  cohort shares (of adult survivors) are applied at birth and child deaths fall more on
  households with less schooling. U5 by wealth fifth (DHS, approximate): same direction and
  similar size, simulated ratio usually a little smaller (IND 2.4–2.8 vs 2.7–3.1; NGA 2018
  2.3 vs 3.2). Residence in 2026: 55/84, mostly within 10%; BGD +17 to +47%, PAK +16 to +20%,
  DEU/RUS −13 to −19% for 1955/1965, CHN 1975 −11%. Foreign-born 2020: 46/63; low in DEU, ESP,
  ITA, GBR, SAU, ARE; CAN 1995 high (29% vs 17%). ARE's migrant stock exceeds WPP's population
  for the 1985 cohort's age group (source mismatch).
- **Docs.** Methodology section "How the model is checked" (`07-checks.md`); limitations
  updated.
- **Not yet:** migration before 1990 and returns; global wealth percentiles of the living cohort vs PIP/WID (done 2026-12-07); causes of
  death (GBD needs the IHME account); urban/rural U5 check (done 2026-12-07).

### M10, first part (2026-12-06): story review, performance budget, globe card

- **Story harness** (`tools/review-samples.ts`, plan §6.3): renders 100,000 seeded draws from a
  data build, checks each story (no placeholders, no judgment words, spacing, block coherence:
  birth first, one of death/alive, schooling and adult income from 25, children, moves, no
  repeats), records which option of every ICU select and plural each message took, and writes
  `review/samples.md`: check results, branch coverage (with the branches never taken), draws by
  stratum (alive/dead × age band × moved × survey hand), and stories picked to show one per
  stratum plus every branch seen, with each number's popover text. The committed file is from
  the public build (no survey hands); the MICS build's version stays in its build directory.
- **Performance budget** (`pnpm check:budget`, in CI): home-page JS 66.5 KB gz (≤ 90),
  core.json + world.json 57.5 + 18.2 KB gz on the full build (≤ 120), draw + context + story
  2.7 ms median in Node. Context numbers were 10 ms: each replicate's world was rebuilt per
  number, and the births share summed 237 countries × 200 worlds each time. Worlds are now
  shared per replicate and births totals cached per world and year (same values).
- **Globe card** (plan §6.2): Natural Earth 1:50m countries (public domain), simplified to
  0.25° and quantized to 0.1° (`marbles-pipeline world`, also part of `build`): 18 KB gz;
  31 small places are a point only. SVG orthographic globe (d3-geo, loaded after the first
  draw with the outlines), turned to the birth country, or between birth and residence after a
  move; jumps with reduced motion; aria-hidden with a visible caption.
- **Not yet:** admin-1 pins (geoBoundaries licences, O4); data cards (done 2026-12-07); manual screen-reader
  pass; Lighthouse on a throttled device (measured 2026-12-08).

### Schooling among those who reach 25 (2026-12-06)

- WIC shares describe adult survivors, but the copula applied them at birth, so wealth-linked
  child mortality left the drawn people who reached 25 with too little "none" (India 1955
  women 61% vs 65%). `survivorCuts` now places the level cut points on z_c among those who
  reach 25: the cohort's mix of wealth fifths at 25 comes from `CohortCalibration` (new
  `mix()`), parents' positions are integrated over 10 points per fifth, and each cut is found by
  bisection. Cached per shard × world × sex × year × hand tier; worlds (central included) are
  now shared per replicate so the cache holds across draws. Survey-hand parents (ranked by
  schooling) use the wealth fifths' weights as a stand-in; no survey-hand birth has reached 25
  yet.
- Calibration on 2026.0-m8: schooling 120/120 (was 112/120; India 1955 women 65.0% vs 64.7%);
  births, survival, children unchanged. Draws change, so trade banks were rebuilt (fixture and
  local builds). Calibration run ~95 s (was 46 s).

### Rulings on the open questions and requirements (2026-12-06)

The open questions (§12) and the requirements deviations were settled with the user; the
requirements carry a change log. Work they add before launch:

- **Starting hand for everyone:** urban/rural (UN World Urbanization Prospects) and parents'
  schooling (WCDE shares for the parents' generation) for every drawn person, tied to the
  household wealth rank; survey tables refine them where they exist. Donors and raking (M4)
  follow after the MVP.
- **Migration before 1990:** the World Bank's bilateral migrant stocks 1960–2000, then re-run
  the foreign-born and residence checks.
- **Admin-1 boundaries:** switch the stable admin-1 set and crosswalks from geoBoundaries to
  Natural Earth admin-1; region pins on the globe follow.
- **Fidelity tiers:** a methodology table by country, generated from the data build.
- **Causes of death (when the IHME account exists):** GBD level 2 from 1990; the 1990 pattern
  before.

After the MVP: rural-to-urban moves, region in mortality, survey-fitted attributes when DHS
files arrive.

Also: the public data release `data-2026.0-m8` (schema v9) was published on 2026-12-06; the
repository variable `DATA_BUILD` is unchanged.

### Starting hand for everyone: town or country and parents' schooling (2026-12-06)

Per the ruling on requirements §3.4: every drawn person without a survey hand now gets urban or
rural and both parents' schooling from published tables (`marbles-pipeline family`, engine
`family.ts`, hand tier `tables`).

- **Urban share:** UN WUP 2025, national definitions (CC BY 3.0 IGO; new source
  `wup2025-urban`), mid-year share of the population in the birth year, used for births
  (assumed). All 237 countries covered.
- **Parents' shares by level:** mothers of the year's births = WPP 2024 `PASFR` (share of births
  by mother's 5-year age group) × WCDE shares of each mothers' cohort (read at 30-34, or for
  cohorts born before 1918 at their age in 1950), weighted within each cohort by the WIC2023
  fertility ratios by level (the children model's). Fathers 4 years older, men's shares, same
  weights (assumed). 37 small places take region means.
- **Correlations with the household's wealth position** (Gaussian copula, positions tied to
  z_w = Φ⁻¹(rank)), fitted to DHS STATcompiler published tables (new source
  `dhs-statcompiler-family`): urban vs wealth from the urban and rural population by wealth
  quintile (339 surveys; mean 0.81), mother from women's schooling by quintile (325; 0.56),
  father from men's (211; 0.53). Country mean of its surveys (SD: spread, at least 0.05), else
  region mean (≥ 3 countries), else pooled. Countries without a fit and with a 2019 PIP mean
  above the richest fitted country (Brazil, $24.05 a day) take assumed values (urban 0.25,
  parents 0.4, SD 0.15): the DHS index is asset-based and ties wealth to towns more than income
  does. Mother-father correlation 0.6 (SD 0.1), assumed; clamped to keep the 3 × 3 matrix
  positive definite.
- **Engine:** the rank is drawn first (unchanged stream), then `sampleFamily` (stream
  `birth.family`). Schooling uses the parents' mean position z_p = (z_m + z_f)/√(2 + 2r); the
  survivor cut points use z_c | z_w ~ N(ρλ z_w, 1 − ρ²λ²), λ = corr(z_p, z_w). Mortality is
  unchanged (fifths only; urban and mother's schooling enter only through the MICS model). Shard
  **schema v10** (`family`). Basis `family-v1`.
- **Story:** "Your family lived in a town or city / a rural area." and the parents' completed
  levels, after the birth's share of the year's births. No region.
- **Checks:** engine tests reproduce the urban and parents' shares over uniform ranks, keep the
  correlation matrix valid in every world, and keep the cohort's schooling shares among those
  who reach 25 with the new parents' position; the cross-browser replay still matches exactly.
  Calibration on the public build `2026.0-m11` is unchanged (births 84/84, survival 696/696,
  schooling 120/120, children 36/36); the story harness passes on 100,000 draws (76 of 78
  branches); draw + context + story median 3.1 ms in Node. Parents at the same level get one
  joint sentence ("Your mother and your father had both …").
- **Not yet:** context numbers for the parents' schooling and the urban share (done 2026-12-08); correlations that
  change over time; births' urban share different from the population's.

### Migration before 1990: World Bank stocks, destinations from flows (2026-12-07)

Ruling O2.3 ("add pre-1990 stocks, keep the share-based method").

- **Source:** World Bank Global Bilateral Migration Database (Özden et al. 2011; CC BY 4.0;
  new source `wb-gbmd`), stocks by origin × destination × sex for 1960, 1970, 1980, 1990. It has
  no download file or API; the DataBank CSV export (all origins and destinations, female and
  male, 1960-2000) is saved as `pipeline/data/raw/wb-gbmd/gbmd.csv` with its checksum in the
  lock file (README gives the steps).
- **Splice:** 1960-1980 stocks are the World Bank's times the destination's ratio UN 1990 /
  World Bank 1990, clipped to [0.8, 1.25]; 68% of the 1990 stock is inside that range. Pair
  ratios were tried first and dropped: the larger gaps are mostly refugees (in the UN's figures,
  not in the World Bank's pairs), and carrying them back multiplied correct census counts
  (El Salvador → Honduras ×12). Serbia and Montenegro, the Netherlands Antilles, Sudan and the
  Channel Islands are split among today's countries as the UN's 1990 pairs. Totals: 90, 101,
  114 M for 1960, 1970, 1980, then the UN's 141 M in 1990 (the World Bank had 142 M). Ages for
  1960-1980 use the 1990 destination profiles; population is WPP's. Years held before 1960.
- **Destinations from flows:** with the earlier stocks, drawing a mover's destination from the
  stock that year sent early movers to where earlier emigrants lived (Pakistan → India in the
  1960s, from Partition), and the 2020 foreign-born shares fell further. Destinations are now
  the shares of each destination's growth beyond survival (0.9 per decade) plus a turnover of
  0.1 per decade of the stock, averaged over the intervals on either side of each year.
- **Margins:** `assumed-migration-v2`: logit SD 0.4 in 1950 to 0.15 by 1990 (was 0.5, held
  1990 shares).
- **Checks on `2026.0-m11`:** foreign-born in 2020 44/63 within sampling error (46/63 before),
  but the mean |log(sim/UN)| fell from 0.198 to 0.171; Germany, Spain, Italy and the UK came
  closer, Russia moved further (shrinking post-Soviet stocks draw few moves there). Residence
  53/84 (55/84), mean |log| 0.060 (0.059). Births, survival, schooling and children unchanged.
- **Not yet:** onward moves between foreign countries; refugees before 1990; age profiles
  before 1990.

### Fidelity table on the methodology page (2026-12-07)

Ruling O2.6 ("build it for launch"; requirements §10.3).

- **Manifest:** `fidelity{}` by ISO3 (`fidelity_entry` in the build): first birth year a survey
  hand covers (or null: published tables), the span of years resting on PIP surveys (PIP labels
  most survey years "interpolation" because their reference years fall mid-year, so survey and
  interpolation years count together), or "modeled" / "donor", and the grade of each fitted part
  (survival gaps by wealth, schooling shares, the family correlations, children by schooling,
  adult income: country, region, pooled, base-year or assumed; for several fits the weakest),
  and the span of migrant stock years. Optional in the engine's `Manifest` type; no schema bump.
- **Page:** "Data quality" moved to its own file (`05-data-quality.md`); after it a collapsed
  table by country (`FidelityTable.svelte`) with a count of countries with survey hands and the
  meaning of each grade. The table sits in a focusable, labelled region that scrolls sideways
  (axe `scrollable-region-focusable`); the page's scrolling style now applies only to tables
  written in the markdown. The e2e accessibility message now names the failing element.
- **Public build:** no survey hands (they come from registered microdata), so every country
  reads "Published tables" for the family at birth.
- **Also:** the fixture and `2026.0-m11` were rebuilt; the previous commit's builds still
  carried `assumed-migration-v1` margins, built before the margin change.

### Admin-1 set from Natural Earth (2026-12-07)

Ruling O4. The stable admin-1 set and the DHS crosswalks now come from Natural Earth's 1:10m
admin-1 states and provinces (v5.1.2, public domain; new source `natural-earth-admin1`,
`geoboundaries-adm1` removed).

- **Places:** Natural Earth codes mapped to the UN's (SDS→SSD, PSX→PSE, SAH→ESH, KOS→XKX, and
  Åland, Northern Cyprus, Somaliland, Baikonur to their UN country); units it files under a
  country the UN lists separately go there (France's overseas departments, Tokelau). Antarctica,
  uninhabited islands, bases and unnamed island slivers (`+99?`) are dropped. 3,822 units in 237
  places, none share-alike (geoBoundaries: 3,282, 1,468 share-alike).
- **Level:** where Natural Earth's units sit below the first level they are merged by its
  `region` field (Burkina Faso, Spain, metropolitan France, Guinea, Italy, the Philippines,
  Uganda, Malawi) or into the four UK nations. Sri Lanka keeps its 25 districts (its `region`
  values are transliterated Sinhala).
- **Names:** `name_en` (current English spellings: Lebap, Daşoguz, Issyk-Kul, Erbil, Oromia),
  with Natural Earth's `name` kept as `name_alt` for matching. Where English names repeat in a
  country (Moscow city and oblast; Washington state and DC) the unit takes `name`, then its
  type ("Cork (City)"); one division split into several records of one name and type is merged.
- **Crosswalks:** DHS level-1 regions match by name 69% (geoBoundaries 65%), nest 12%, split
  19%; low area coverage 65 regions (113), the 1:10m coastlines fitting islands better. The
  crosswalk tries `name` then `name_alt`.
- **Out of date in 5.1.2:** Kenya (8 provinces, not the 47 counties of 2013), the DR Congo (11
  provinces, not 26), Ghana (10 regions, not 16), Nepal (14 zones, not 7 provinces); crosswalks
  still place survey regions by area. Laos's Xaisomboun (2013) has no unit: shown as itself.
- **MICS:** region names remapped (Iraq, Laos, Kyrgyzstan, Turkmenistan); Bishkek is now its
  own unit. Hands rebuilt; the public build is unchanged (no hands).
- **Not yet:** region pins on the globe card (needs per-country admin-1 centroids or outlines
  in the shards, and survey hands in the public build to show).

### Data cards (2026-12-07)

Requirements §8, third layer of the reveal.

- **Model:** `renderCards(p, story, t)` in `@marbles/content` groups the profile into up to
  seven cards (birth, household at birth, schooling, children, moves, adult household,
  lifespan). Fact rows (label and value) come from the drawn person; context rows reuse the
  story's context blocks, so every story number appears in exactly one card with its range and
  source lines written out. Cards with nothing to show are left out (schooling and the adult
  household from 25, children as in the story, moves only after a move).
- **New on screen:** the household at birth's rank among the country's households ("about 23
  out of 100"), a drawn value like the adult rank, so no range; years of schooling; region
  (survey hands only) and what the family at birth was drawn from.
- **App:** `DataCards.svelte` below the story, before the trade: a labelled section of native
  `<details>` cards (keyboard and screen-reader support without script), a two-column grid of
  facts, and a link to the methodology page.
- **Checks:** unit tests (1,500 fixture draws: no placeholders or judgment words, every story
  number carried, card presence); the review harness renders cards with every story, adds two
  checks and lists each sample's card facts; e2e opens every card and runs axe.

### Check: households of the living on the income scales (2026-12-07)

Plan §8 row "Global wealth percentiles of the reference-year living cohort (PIP/WID)".

- **Tallies** (`tools/calibrate.ts`): for each drawn person alive in the reference year, the
  tenth of their household's rank in the country they live in (the adult household from 25,
  else the household at birth) and the tenth of its place on the world scale.
- **Targets** (`check_living_wealth`): within the country, a tenth in each tenth. On the world
  scale, the tenths each country's scale gives under uniform ranks (2,000 points, interpolated
  as the engine does), mixed by the WPP 2026 population of the cohort's 5-year age group; a
  pooled row weights the cohorts by those populations.
- **Result (2026.0-m11):** world scale within a point in every tenth (pooled: poorest tenth
  9.1% vs 9.2%, richest 9.8% vs 10.1%); 2 of 16 rows within sampling error. Within the
  country the poorest tenth is short among the living, growing with age: 9.9% (age 11), 9.4%
  (31), 8.3% (71); pooled 9.3%. Wealth-linked child and adult mortality thin the poorest
  births, and the adult rank follows the birth rank; births are placed as if spread like
  people (no fertility gradient by household).
- **Fixed** the same day (next entry), ruled by the user: both options.

### Births by household wealth; adult ranks among those who reach 25 (2026-12-07)

The user ruled both fixes for the within-country lean found by the living-households check.

- **Data:** DHS STATcompiler total fertility rate by wealth quintile (`FE_FRTR_W_TFR`, new
  source `dhs-statcompiler-tfr`): 316 surveys, 77 countries. Per survey, the slope β of log TFR
  on the fifth's centred rank (median 0.85: the poorest fifth about twice the richest's births).
  Across surveys β follows the survey's TFR as an inverted U (0.56 at 1.5, 0.91 at 3, 0.74 at
  6): a Gaussian-kernel mean on log TFR (bandwidth 0.2), read at WPP's TFR for every country and
  year; surveyed countries keep their mean residual, shrunk by n/(n+1); SD of β = residual SD
  0.32 / √(1 + n). Never-surveyed countries (all high-income) take the curve alone.
- **Shard (schema 11):** `birthsByWealth {beta[year], betaSd, basis: country | pooled, src}`.
- **Engine (`births.ts`):** a birth draws its position u among the year's births; the rank
  among people follows from the fifths' shares exp(β·c_q) (piecewise uniform within fifths),
  or from the survey hand's own births by decile. `BirthWealth.position` is new. The family at
  birth, the schooling copula and the adult copula use the position (their tables describe
  births); mortality strata use the rank's fifth, with the cohort's initial weights the births'
  shares (survival stays on the life tables: 696/696). `survivorFifths` (cached) gives the
  survivors' fifth mix at 25 and the births' positions within each fifth, shared by
  `survivorCuts` and the adult rank.
- **Adult rank:** z_a = a·z_s + b·z_w + c·ε is placed through the distribution of z_a among
  the cohort's drawn persons who reach 25 (a mixture over survivors' fifths, tabulated per
  country × sex × year × hand tier × world on a 0.05 grid), so adult ranks are uniform within
  the country at 25. This also fixes a compression for the tables tier, where corr(z_s, z_w) is
  ρλ rather than ρ.
- **Result (2026.0-m11):** within the country, adults 31 to 71 pooled 9.9% in the poorest
  tenth, 10.2% in the richest; by cohort 9.4% (age 71) to 10.0% (31), before 8.3% to 9.4%. World scale,
  adults pooled: poorest tenth 7.0% vs 6.8%, richest 11.1% vs 11.5%. Under 25 (household at
  birth) the living now lean poor (13% in the poorest tenth at 11), as children do; the check
  now scores only cohorts of 25 and over. Under-5 gap poorest/richest: India 2.65 to 2.84
  (surveys 2.66 to 3.09), Nigeria 2.14 to 2.39 (surveys 1.99 to 3.24). Other checks unchanged.
- **Not yet:** women of childbearing age taken as spread evenly over the fifths; DHS wealth
  fifths are of assets, the scale's are of income or consumption per person.

### Adult deaths stay with the household at birth (2026-12-07)

The last entry's "Not yet" listed adult mortality by the adult household as the fix for the
oldest leaning rich within their country (9.4% of the living aged 71 in the poorest tenth).
Tried and set aside:

- **The source.** The adult gap (ages 15 to 69, and half of it from 70) is Broadbent et al.'s
  relative index for _childhood_ economic circumstances and adult death. Applying it to the
  household at birth is what the review measured; applying it to the adult household would
  need a gradient by adult income, which no source in the build gives for every country.
- **The effect.** Followed from 25 with every adult fifth at 20% and the same gap (cohort
  1955, women, central world, the cohort's fifths rather than draws), the living aged 71 would
  lean further rich, not less: in the poorest tenth, Brazil about 9.1% (the 2026.0-m11 draws:
  9.8%), India 8.6% (8.8%), Nigeria 7.3% (7.8%), United States 9.4% (10.2%).
- **The target.** The check expects adults of every age to fill each tenth of their country
  equally. Neither PIP nor WID gives the households of the living by age, so the 0.6-point
  shortfall at 71 is within what that assumption can support; it is reported, not tuned away.
- **Docs:** limitations and the check now say why adult deaths follow the household at birth.

### Check: under-5 deaths in towns and in the countryside (2026-12-07)

Plan §8 row "Under-5 mortality by wealth quintile and by urban/rural", second half.

- **Data:** DHS STATcompiler infant and child mortality by residence (`CM_ECMR_C_IMR`,
  `CM_ECMR_C_CMR`, characteristic "Residence"), the ten-year rows (STATcompiler marks the
  five-year ones preferred): 331 surveys, 87 countries, `dhs-api/mortality_by_residence.json`.
  Validation only; no shard carries it (data-terms.md).
- **Tally** (`tools/calibrate.ts`): `u5Urban` births and deaths before 5 by the hand's urban
  flag (every drawn person in 2026.0-m11 has a hand of the tables or survey tier).
- **Check** (`check_u5_urban`): as for wealth, the survey whose ten-year window is centred
  nearest the cohort's birth year + 5; rows need ≥ 400 births in each of town and country.
- **Result (2026.0-m11):** 25 comparisons (IND, IDN, NGA, BGD, PAK, BRA, ETH, COD); rural
  above urban everywhere; ratio rural/urban median 1.33 simulated vs 1.46 DHS, simulated lower
  in 19 of 25 (NGA 2015 1.30 vs 1.81, COD 2015 1.21 vs 1.57). Outside the survey hands' under-5
  model the gap comes only through wealth (`urbanRho`), so the shortfall is expected.
- **Fixed** the same day (next entry), ruled by the user: a rural term under 5.

### Under-5 deaths in the countryside, net of wealth (2026-12-07)

The user ruled the fix for the check above: a rural term in the under-5 risks for families
from the published tables.

- **Estimate (`mortality/rural.py`), published aggregates only:** per DHS survey and band
  (infant, 1-4), rate(q, rural) = exp(a + β·c_q + ρ·rural) fitted by weighted least squares
  (log scale, weights from the 95% intervals) to the five rates by wealth quintile and the two
  by residence, each a mixture over the other variable through the survey's published wealth
  mixes of the urban and rural population (`HC_WIXQ_P_*` by residence; the urban share is the
  one that makes each national quintile a fifth). 569 survey-bands, 78 countries. Countries:
  `gradients.country_gradients` (random effects, region shrinkage) on β and on ρ separately.
  Pooled ρ 0.12 (infant), 0.17 (1-4); child ρ IND 0.01, IDN 0.06, BRA −0.01, NGA 0.33,
  COD 0.34, ETH 0.38. Net β median 0.49 / 0.92 against the marginal 0.59 / 1.12. The seven
  rates describe the same births twice, so per-survey variances are too small; the
  between-survey spread dominates the country SDs.
- **Shard (schema 12):** `mortality.rural {beta[2], betaSd[2], rho[2], rhoSd[2], basis[2],
shock[2], src}` (`dhs-statcompiler`, `dhs-statcompiler-family`). β moves with the wealth
  gradient's shock; ρ has its own (`rr:rural:ISO:band`).
- **Engine:** tables-tier profiles have 10 strata (fifth × rural). Cohort weights: the births'
  fifth shares times P(rural | fifth) under family.ts's urban copula, by Gauss-Legendre in z
  (8 points, two panels per fifth; 4 probits per profile) and cached per country × world ×
  year. A 20-point position grid with a probit per point took the draw from 3.5 to 45 ms;
  now median 4.7 ms, 95th percentile 7.7 ms (bar 10). Under 5: log RR = β_b·c_q + ρ_b·rural;
  from 5 the wealth gradient. Survey hands keep their joint model.
- **Result (2026.0-m11):** rural/urban median 1.52 simulated vs 1.46 DHS, simulated lower in
  11 of 25 (before 19); mean |log ratio error| 0.09 (before 0.12). Under-5 by wealth
  unchanged (IND 2.71-2.83, NGA 2.14-2.41); births 84/84, survival 696/696, schooling
  120/120, children 36/36, residence 53/84, foreign-born 44/63; living adults pooled 9.9% /
  10.2% in the country's poorest / richest tenth.

### Context numbers for the family from the tables (2026-12-08)

The family entry's "Not yet": how common the drawn person's area and parents' schooling were.

- **Engine (`context.ts`):** for a family from the tables, `urban` (the share of the country's
  people in towns and cities, or in rural areas, in the birth year: `urbanShare` across worlds)
  and `parentSchooling` for the mother and the father (the share of the year's mothers, or
  fathers, at the parent's level or above, or for "none" at none: `parentsShares` across
  worlds). `atLeast` moves into `schooling.ts`, shared with `shareAtLeast`. Families from a
  survey get neither (public builds have no survey hands).
- **Story:** "In 1985, about 25 out of 100 people in India lived in towns and cities." after the
  area; "Of the babies born in India in 1950, about 90 out of 100 had a mother who had never been
  to school, and about 40 out of 100 a father who had gone as far in school as yours or
  further." after the parents. Two numbers in one sentence (`withNumbers`). Popovers say the
  urban share is of people, not births, and name the region where a country borrows its
  region's tables. Cards: the area's number on the birth card, the parents' on the family card.
- **Checks:** engine test (central estimates equal the published shares; survey or no hand gets
  neither), story harness (both blocks for every family from the tables, in order), e2e 15/15;
  draw + context + story median 3.99 ms in Node (bar 10 ms).
- **Not yet:** the same numbers for families from a survey (from the survey's own tables).

### Check: schooling by household wealth (2026-12-08)

The schooling entry's "Not yet": a calibration check against DHS attainment by wealth quintile.

- **Tally** (`tools/calibrate.ts`): `schoolByFifth`, drawn persons who reached 25 and live in
  their birth country, by the fifth of their household's rank as an adult and their level.
- **Check** (`check_school_wealth`): DHS STATcompiler women's and men's attainment by wealth
  quintile (`ED_EDUC_W_*`, `ED_EDUC_M_*`, already read by the family stage), the survey
  nearest the year the cohort was 30 (within 10 years). Two groups, as levels at 15 to 49 are
  comparable for them: no schooling (DHS none; engine none) and secondary finished (DHS
  secondary completed and higher; engine upper secondary and post-secondary). For each, its
  spread over the five fifths; status on the poorest fifth's share for no schooling and the
  richest's for secondary. Rows need ≥ 200 drawn persons in the group and a group share ≥ 3% in
  the survey.
- **Result (2026.0-m11):** 63 of 142 within sampling error (22 countries). Poorest fifth's
  share of the no-schooling group: median 30% simulated vs 35% DHS, lower in 52 of 55; richest
  fifth's share of those who finished secondary: 30% vs 42%, lower in 87 of 87 (India 2015,
  women: 32% vs 50%). Two causes: DHS ranks households by assets, which follow schooling more
  closely than income; and the adult household follows the person's schooling by an assumed
  correlation of 0.45 everywhere. Other checks unchanged (births 84/84, survival 696/696,
  schooling 120/120, children 36/36, residence 53/84, foreign-born 44/63).
- **Fixed** the same day (next entry), ruled by the user: the DHS fits replace the assumed 0.45.

### The adult household follows schooling as DHS finds (2026-12-08)

The user ruled the fix for the check above: "use DHS fits".

- **Engine (`adult-wealth.ts`):** kappa, the correlation of the drawn person's schooling
  position with their household's position as an adult, is the family stage's correlation of
  women's (`family.motherRho`) or men's (`family.fatherRho`) schooling with household wealth,
  fitted to DHS schooling by wealth quintile, with the same shocks (`schoolingKappa`). Countries
  without a fit take their region's, or pooled; countries richer than any surveyed take 0.4
  (assumed, `ASSUMED_HIGH_INCOME`). Medians over countries 0.50 (women) and 0.47 (men); India
  0.67 and 0.56, Nigeria 0.73 and 0.65, Brazil 0.56 and 0.64. `adultWeights` takes the sex. The
  adult household's number cites the family tables' correlation sources.
- **Shard (schema 13):** `adultWealth.kappa` and `kappaSd` removed (`ADULT_KAPPA` gone).
- **Result (2026.0-m11):** schooling by wealth 94 of 142 within sampling error (was 63); poorest
  fifth's share of the no-schooling group median 34% vs 35% DHS (lower in 32 of 55, was 52);
  richest fifth's share of those who finished secondary 33% vs 42% (lower in 82 of 87, was
  87); India 2015, women: 40% vs 50% (was 32%). Living adults in their country's poorest tenth
  9.8% pooled (was 9.9%), richest 10.2%; other checks unchanged (births 84/84, survival
  696/696, schooling 120/120, children 36/36, residence 53/84, foreign-born 44/63).
- **Not yet:** a single correlation cannot concentrate a small group (those who finished
  secondary where few did) in the richest fifth as sharply as the surveys; DHS wealth is
  assets, the scale's is income or consumption.

### Fidelity table: births by wealth, adult income's schooling link (2026-12-08)

- **Births by wealth:** a new column, `fidelity.births` from `birthsByWealth.basis`: own
  (DHS fertility by wealth quintile for the country, 77 countries in 2026.0-m11) or pooled (the
  curve over TFR alone, 160). Optional in the `FidelityEntry` type; older manifests show "None".
- **Adult income:** now the weakest of the income persistence (GDIM) and the women's and men's
  schooling correlations it shares with the family (DHS fits): own 26, region 109, pooled 18,
  assumed 84.
- **Builds:** fixture, 2026.0-m11 and 2026.0-m11-mics rebuilt (manifests only; shards
  unchanged). A rebuild clears the build's trade banks, so they were regenerated.

### Performance on a throttled phone (2026-12-08)

The M-entry's "Not yet": Lighthouse on a throttled device (§7.3).

- **Tool (`tools/check-throttled.ts`):** Lighthouse is not a dependency; Playwright's Chromium
  applies the throttling Lighthouse uses for mobile (DevTools throttling, CPU 4× slower) to the
  built site served with gzip, as GitHub Pages serves it. Profiles: slow 4G (562.5 ms round trip,
  1.47 Mbit/s), DevTools' slow 3G (2 s, 400 kbit/s) and WebPageTest's 3G Slow (400 ms, 400
  kbit/s); five visits each from a fresh cache, medians checked. Draw compute: the engine and
  story bundled into the page, 60 draws with their shards loaded, on the slower CPU.
- **Found:** the first story took 6.4 s on slow 4G and 21.3 s on DevTools' slow 3G. The draw
  button waited for `manifest.json`, requested only after the scripts ran; `core.json` was
  requested on the first draw; the year's trade bank (39 KB) loaded before the story.
- **Fixed:** the page preloads `manifest.json` and `core.json` (`<link rel="preload">`), starts
  `core.json` on mount, and fetches the trade bank after the story is shown. Schema 14: the
  manifest's checksums move to `SHA256SUMS` (manifest 20.8 → 7.0 KB gz); life tables and
  births keep four significant digits (WPP publishes qx to about that precision; births carry
  several percent of uncertainty): India's shard 80 → 69 KB gz, core.json 58.9 → 50.6 KB gz.
- **Result (2026.0-m11, median of 5 visits):** slow 4G: draw button 2.9 s, first story 4.3 s;
  WebPageTest 3G Slow: 3.3 s and 6.1 s (budget 6 s); DevTools slow 3G: 8.9 s and 13.3 s. Draw
  compute on the 4× slower CPU: median 13 ms (budget 50 ms). Three round trips come before the
  first story (page; scripts and data; the drawn country's shard), so DevTools' slow 3G spends
  6 s on latency alone: the 6 s budget cannot hold there whatever the sizes.
- **Ruling (2026-12-08):** the 6 s budget means DevTools' slow 3G (2 s round trip, 400 kbit/s).
  The other two profiles are reported, not checked.
- **Found:** the check's server spoke HTTP/1.1, so Chromium's six connections per host added two
  rounds that GitHub Pages (HTTP/2) does not; the error page's script loaded late and held up the
  draw button; d3-geo would ride in the page once scripts are inlined.
- **Fixed:** the check serves HTTP/2 over TLS with a throwaway certificate. The site inlines its
  scripts and styles (SvelteKit's `bundleStrategy: 'inline'`), so the page's scripts cost no
  round of their own; d3-geo (only the four functions the globe uses) is a file of its own,
  `_app/immutable/geo.<hash>.js`, loaded after the story (`apps/web/vite.config.ts`). Schema 15:
  births in `core.json` travel as differences from the year before, life tables as differences
  from the year before and then from the age below; the engine sums them back on load
  (`decodeCore`, `decodeCountry`). Decoding is exact: the fixture's trade banks came out
  identical apart from the schema number. core.json 50.6 → 35.4 KB gz; India's shard 69 → 40
  KB gz; the home page with its scripts and styles inside 76 KB gz (its scripts were 72 KB).
- **Result (2026.0-m11, median of 5 visits):** slow 4G: draw button 1.4 s, first story 2.7 s;
  WebPageTest 3G Slow: 3.3 s and 4.7 s; DevTools slow 3G: 4.4 s and 8.3 s (budget 6 s, was
  13.3 s). On slow 3G the page arrives at 2.0 s, core.json (asked for from the page's head) by
  about 4.9 s, and the drawn country's shard waits another 2 s and arrives by about 7.8 s.
- **Ruling (2026-12-09): show the start early.** A full first story cannot come before about
  7 s on DevTools' slow 3G whatever the sizes (two 2 s waits in a row: the page, then the
  shard, which needs the drawn country, which needs `core.json`). So the story's first
  sentence, the country and year ("You were born in India, in 1990."), shows as soon as
  `core.json` is in, with "Loading the rest of this life…" below it; the full story replaces it,
  adding the sex. The engine's `drawBirthplace` draws the country from `core.json` alone on the
  same stream as `drawPerson` (a test checks they agree for any seed, year and uncertainty
  setting); an e2e test holds the shards back and checks the sentence and its accessibility.
- **Result (2026.0-m11, median of 5 visits):** DevTools slow 3G: draw button 4.4 s, first
  sentence 5.3 s (budget 6 s), full story 8.0 s; WebPageTest 3G Slow: 3.3 s, 3.4 s, 4.7 s; slow
  4G: 1.4 s, 1.5 s, 2.4 s. `tools/check-throttled.ts` checks the budget on the first sentence.

### Births by wealth counted directly (2026-12-09)

An earlier entry's "Not yet": women of childbearing age taken as spread evenly over the fifths.

- **Found:** DHS tables count the live births of the years before each survey by household
  wealth quintile (`RH_DELP_C_NUM`, the base of the table of places of delivery). Over 272
  surveys with both, births lean far less toward the poorest fifth than the fifths' TFRs
  suggest: the poorest fifth holds 3.3 points fewer of the births (median), the richest 2.6
  points more, and the slope of log births on the centred rank averages 0.44 against 0.82 for
  log TFR. Poorer households hold more children, so fewer of their people are women of 15-49.
- **Changed:** the per-survey slope is fitted to the births counts (290 surveys, 78 countries;
  source `dhs-statcompiler-births` replaces `dhs-statcompiler-tfr`), and the curve is read
  against WPP's TFR for the survey's country and year, as it is read for every draw. The curve
  is now about 0.26 at a TFR of 1.5, 0.50 near 3 and 0.39 at 6 (poorest/richest births 1.2,
  1.5 and 1.4 times). The engine is unchanged: the slope already meant shares of births.
- **Result (2026.0-m11):** births 84/84, survival 696/696, schooling 120/120, children 36/36,
  residence 53/84 unchanged; foreign-born 43/63 (was 44); schooling by wealth 92/142 (was 94):
  of people with no schooling, the poorest fifth's share 35.0% simulated against 35.2% DHS; of
  those who finished secondary school, the richest fifth's 35.0% against 44.9% (the known
  limitation). Under-5 gap poorest/richest: India 2.56 to 2.81 (surveys 2.66 to 3.09), Nigeria
  2.03 to 2.31 (surveys 1.99 to 3.24). Living adults within their country: 9.8% in the poorest
  tenth, 10.2% in the richest (unchanged). Review samples: 29 stories, 0 failing checks.
- **Not yet:** DHS wealth fifths are of assets, the scale's of income or consumption per person.

### What more surveys would add (2026-12-10)

Share of the world's births (WPP 2024) that fall in a country and birth year a survey would
cover, counting each survey from 15 years before it to 2026, as the birth hands do:

| Births in                  | 8 MICS prepared | All MICS6 with birth histories | DHS | DHS and MICS6 |
| -------------------------- | --------------- | ------------------------------ | --- | ------------- |
| 1962                       | 0%              | 0%                             | 0%  | 0%            |
| 1975                       | 0%              | 0%                             | 20% | 20%           |
| 1985                       | 0%              | 0%                             | 60% | 60%           |
| 1995                       | 0%              | 0%                             | 67% | 67%           |
| 2005–2026                  | 3%              | 23%                            | 73% | 75%           |
| 1950–2026, all birth years | 1%              | 8%                             | 48% | 48%           |

- **Read from:** the DHS API's list of surveys (325 standard surveys, 87 countries, the first in 1985) and the World Bank microdata catalog's file lists for MICS from 2017 on (32 more
  countries have a birth-history file). An upper bound: some DHS countries are restricted, and
  no file beyond the eight has been read.
- **MICS next, by births covered (2005–2026):** Nigeria 2021 5.0%, Pakistan 2017–2019 4.8%
  (four provincial surveys, which the hands step would need to combine), DR Congo 2017 2.6%,
  Bangladesh 2019 2.4%; then Afghanistan, Madagascar, Ghana, Uzbekistan, Chad, Malawi, Nepal
  and Zimbabwe, 4.4% together.
- **Nothing here covers births before 1970.** For those the published tables stay.
- **MICS tables still wait** for the note to UNICEF ([data-terms.md](data-terms.md)).
- **Causes of death:** WHO's Global Health Estimates (by country, sex and age, 2000–2023)
  cannot stand in for GBD without WHO's written permission, and GBD's own terms are less open than
  assumed (checked 2026-12-10, [data-terms.md](data-terms.md)).
