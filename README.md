# Marbles

Every person born in the same year as you is a marble in one barrel. Marbles lets you draw one
and see the life it carried, as far as the data can tell it. The idea comes from Warren Buffett's
"ovarian lottery".

- Requirements: [docs/requirements.md](docs/requirements.md)
- MVP technical plan: [docs/mvp-technical-plan.md](docs/mvp-technical-plan.md)

**Status:** M0 (foundations), M1 (thin vertical slice), M2 (traceability) and M5 (global
wealth scale) are done. M3 (microdata ingest and geography) runs on the MICS files so far; DHS
waits on registered access. IPUMS International refused access (it requires an institutional
affiliation), so the plan uses public-use files and donor countries instead. M4 (birth hands)
has a first pass for the 8 MICS countries with birth histories. M6 (mortality gradients and
expected lifespan) and M7 (moves to other countries) have a first pass. M8 covers schooling,
children and income as an adult (causes of death wait on the IHME account). M9 (the 100-marble
trade) is done. M10 has the story review harness, the globe card and the performance budget;
M11 has the calibration suite (`tools/calibrate.ts`, `marbles-pipeline validate`), whose results
the methodology page summarizes.
Birth-year mode draws a birth country (weighted by births), a sex (by sex ratio at birth), the
household's global income percentile in the birth year, urban or rural and the parents'
schooling (from a MICS survey where one covers the birth year, with the region and household
wealth decile; elsewhere from UN urban shares, Wittgenstein Centre schooling and correlations
fitted to DHS published tables), and a
year-by-year survival walk on the cohort diagonal of UN WPP 2024 life tables, with death risk
adjusted for the household and calibrated so each birth cohort still matches its life table, and
moves to and from other countries that follow the UN's migrant stocks, for births from 1950 to 2026.
Those who reach 25 get the schooling they completed, from their cohort's schooling and their
family's place in it, and the children born to them, from their cohort's average and their
schooling, and their household's income as an adult. People alive today get an expected age at death from the UN projections. Each context number in the story can be opened to show its 90% range, the data years and
the source, and links to the [methodology](docs/methodology/en/) page.

## Layout

| Path                | What                                                                    |
| ------------------- | ----------------------------------------------------------------------- |
| `pipeline/`         | Python (uv) data pipeline: fetches sources, builds the JSON data shards |
| `packages/engine/`  | TypeScript simulation engine, deterministic and shared by app and tools |
| `packages/content/` | ICU message files, story templates, tone lint                           |
| `apps/web/`         | SvelteKit static site                                                   |
| `tools/`            | Repo scripts: guard, data linking/packaging, privacy check              |
| `fixtures/data/`    | Small public-data build (4 countries) for tests and CI                  |

## Getting started

Requires Node ≥ 22 with pnpm 10, and [uv](https://docs.astral.sh/uv/) for the pipeline.

```bash
pnpm install          # also points git at .githooks (pre-commit guard)
pnpm test             # engine + content tests
pnpm dev              # dev server against the fixture data (4 countries)
```

### Full data build (public data only)

```bash
cd pipeline
uv sync
uv run marbles-pipeline fetch wpp2024-indicators wpp2024-lifetables pip-lineup pip-percentiles maddison-2023 wid \
    wpp2024-population un-ims2024 un-ims2020-age \
    wic2023-backprojection wic2023-projections gdim-2023 wpp2024-fertility gdim-income-2025 \
    natural-earth-admin0 wup2025-urban
                                                   # ~1.6 GB into pipeline/data/raw (WPP life tables and WID ~785 MB each)
# The World Bank's bilateral migrant stocks (1960-1980) have no download link: in DataBank
# (databank.worldbank.org/source/global-bilateral-migration) select all origins, all
# destinations, Female and Male, and all years, download as CSV and save the data file as
# pipeline/data/raw/wb-gbmd/gbmd.csv (its checksum is in sources.lock.json).
uv run marbles-pipeline wealth                     # → data/interim/wealth/ (global percentiles, report.json; ~20 s)
uv run marbles-pipeline hands                      # → data/interim/hands/ (needs ingested MICS; optional)
uv run marbles-pipeline mortality                  # → data/interim/mortality/ (DHS API rates; joint model if MICS ingested)
uv run marbles-pipeline migration                  # → data/interim/migration/ (share abroad by age 1960-2024, destinations)
uv run marbles-pipeline schooling                  # → data/interim/schooling/ (cohort shares, parent-child correlation)
uv run marbles-pipeline fertility                  # → data/interim/fertility/ (cohort means, ratios by schooling, parity model)
uv run marbles-pipeline family                     # → data/interim/family/ (urban share, parents' schooling, DHS API correlations)
uv run marbles-pipeline build --build 2026.0-m11 --public   # → pipeline/data/build/2026.0-m11 (237 countries)
                                                   # --public leaves out tables from registered microdata; releases use it
cd ..
npx tsx tools/build-trade.ts pipeline/data/build/2026.0-m11   # trade banks: 10,000 drawn persons per year (~80 min)
node tools/link-data.mjs 2026.0-m11                 # copy into apps/web/static/data/
npx tsx tools/review-samples.ts pipeline/data/build/2026.0-m11   # story harness: 100,000 draws → review/samples.md (~5 min)
npx tsx tools/calibrate.ts pipeline/data/build/2026.0-m11   # calibration run: 200,000 per cohort, 7 cohorts (~1 min)
(cd pipeline && uv run marbles-pipeline validate --build 2026.0-m11)   # → <build>/validation/report.md (plan §8)
VITE_DATA_BUILD=2026.0-m11 pnpm dev
```

Regenerate the fixture after changing the shard format:

```bash
cd pipeline && uv run marbles-pipeline build --build fixture --countries IND NGA USA BRA --out ../fixtures/data/fixture
cd .. && npx tsx tools/build-trade.ts fixtures/data/fixture --n 1000   # smaller banks for the fixture
```

### Geography (public data)

```bash
cd pipeline
uv run marbles-pipeline geo fetch      # Natural Earth admin-1 (~40 MB) + DHS survey regions
uv run marbles-pipeline geo build      # → data/interim/geo/{admin1,dhs_regions,dhs_crosswalk}.parquet
```

### Registered microdata (DHS, MICS)

Put downloads under `pipeline/data/restricted/` (gitignored), one folder per survey, as
delivered (zips are fine):

| Source | Folder                                                                          | Files                                  |
| ------ | ------------------------------------------------------------------------------- | -------------------------------------- |
| DHS    | `restricted/dhs/<SurveyId>/` e.g. `NG2018DHS`                                   | Stata recodes: BR, PR                  |
| MICS6  | `restricted/mics/<UNICEF id>/` e.g. `MNG_2018_MICS6_v01_M` (keep UNICEF's name) | the SPSS datasets zip, unpacked or not |

```bash
uv run marbles-pipeline ingest dhs                       # every DHS folder
uv run marbles-pipeline ingest mics                      # every MICS folder
```

The IPUMS CSV reader (`ingest ipums`) is kept as a template for public-use census files but has
no data source.

Harmonized tables go to `restricted/harmonized/` and never leave the machine. Anything derived
from them passes the disclosure stage (at least 25 respondents behind every published number)
before export.

## Checks

```bash
pnpm lint && pnpm typecheck && pnpm test           # JS/TS
cd pipeline && uv run ruff check . && uv run mypy marbles_pipeline && uv run pytest
pnpm build && pnpm check:origins                    # privacy gate: no third-party requests
pnpm check:budget                                   # performance budget (plan §7.3)
pnpm --filter @marbles/web exec playwright install chromium   # once
pnpm --filter @marbles/web test:e2e                 # end-to-end + axe (WCAG 2.2 AA), fixture data
```

On a throttled phone (plan §7.3), with a full data build: Chromium with Lighthouse's mobile
throttling (CPU 4× slower; slow 4G, DevTools' slow 3G, WebPageTest's 3G Slow), the site served
over HTTP/2 as GitHub Pages serves it, five visits each from a fresh cache, and draw compute on
the slower CPU. The 6 s budget applies on DevTools' slow 3G, to the story's first sentence:

```bash
node tools/link-data.mjs 2026.0-m11 && VITE_DATA_BUILD=2026.0-m11 pnpm build
npx tsx tools/check-throttled.ts --build 2026.0-m11   # --verbose lists every response
```

Each data build has a `SHA256SUMS` beside its files (`shasum -a 256 -c SHA256SUMS`); the
manifest lists only paths and sizes.

## Data governance

- `pipeline/data/` (raw downloads, restricted microdata, builds) is gitignored. The pre-commit
  guard and CI also block microdata file formats, files over 5 MB and likely secrets.
- Registered microdata (DHS, MICS) is never committed or shipped. Only derived, aggregated
  tables leave the machine, under each source's terms.
- The site uses no analytics or cookies and makes no third-party requests.

## Deploying

Data builds are published as GitHub Releases (`data-<build>`):

```bash
pnpm data:package 2026.0-m5   # → dist/data-2026.0-m5.tar.gz, then `gh release create …`
```

The `deploy.yml` workflow builds the site against the release named by the repository variable
`DATA_BUILD` and deploys it to GitHub Pages, at <https://overpitch.github.io/marbles/>. It never
runs on a push; start it by hand:

```bash
gh workflow run deploy.yml
```

## License

Code: [MIT](LICENSE). Data derived from sources keeps each source's license (for example
CC BY 3.0 IGO for UN WPP); see the manifest of each data build.
