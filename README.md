# Marbles

Every person born in the same year as you is a marble in one barrel. Marbles lets you draw one
and see the life it carried, as far as the data can tell it. The idea comes from Warren Buffett's
"ovarian lottery".

- Requirements: [docs/requirements.md](docs/requirements.md)
- MVP technical plan: [docs/mvp-technical-plan.md](docs/mvp-technical-plan.md)

**Status:** M0 (foundations), M1 (thin vertical slice), M2 (traceability) and M5 (global
wealth scale) are done. M3 (microdata ingest and geography) is built and tested, and runs on
the MICS files so far; DHS and IPUMS wait on registered access.
Birth-year mode draws a birth country (weighted by births), a sex (by sex ratio at birth), the
household's global income percentile in the birth year, and a year-by-year survival walk on the cohort diagonal of UN WPP 2024 life tables, for births from 1950
to 2026. Each context number in the story can be opened to show its 90% range, the data years and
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
uv run marbles-pipeline fetch wpp2024-indicators wpp2024-lifetables pip-lineup pip-percentiles maddison-2023 wid
                                                   # ~1.6 GB into pipeline/data/raw (WPP life tables and WID ~785 MB each)
uv run marbles-pipeline wealth                     # → data/interim/wealth/ (global percentiles, report.json; ~20 s)
uv run marbles-pipeline build --build 2026.0-m5    # → pipeline/data/build/2026.0-m5 (237 countries)
cd ..
node tools/link-data.mjs 2026.0-m5                 # copy into apps/web/static/data/
VITE_DATA_BUILD=2026.0-m5 pnpm dev
```

Regenerate the fixture after changing the shard format:

```bash
cd pipeline && uv run marbles-pipeline build --build fixture --countries IND NGA USA BRA --out ../fixtures/data/fixture
```

### Geography (public data)

```bash
cd pipeline
uv run marbles-pipeline geo fetch      # geoBoundaries admin-1 + DHS survey regions (~15 min)
uv run marbles-pipeline geo build      # → data/interim/geo/{admin1,dhs_regions,dhs_crosswalk}.parquet
```

### Registered microdata (DHS, MICS, IPUMS)

Put downloads under `pipeline/data/restricted/` (gitignored), one folder per survey, as
delivered (zips are fine):

| Source              | Folder                                                                          | Files                                  |
| ------------------- | ------------------------------------------------------------------------------- | -------------------------------------- |
| DHS                 | `restricted/dhs/<SurveyId>/` e.g. `NG2018DHS`                                   | Stata recodes: BR, PR                  |
| MICS6               | `restricted/mics/<UNICEF id>/` e.g. `MNG_2018_MICS6_v01_M` (keep UNICEF's name) | the SPSS datasets zip, unpacked or not |
| IPUMS International | `restricted/ipums/<extract>/`                                                   | one CSV extract                        |

```bash
uv run marbles-pipeline ingest dhs                       # every DHS folder
uv run marbles-pipeline ingest mics                      # every MICS folder
uv run marbles-pipeline ingest ipums extract-001
```

Harmonized tables go to `restricted/harmonized/` and never leave the machine. Anything derived
from them passes the disclosure stage (at least 25 respondents behind every published number)
before export.

## Checks

```bash
pnpm lint && pnpm typecheck && pnpm test           # JS/TS
cd pipeline && uv run ruff check . && uv run mypy marbles_pipeline && uv run pytest
pnpm build && pnpm check:origins                    # privacy gate: no third-party requests
pnpm --filter @marbles/web exec playwright install chromium   # once
pnpm --filter @marbles/web test:e2e                 # end-to-end + axe (WCAG 2.2 AA), fixture data
```

## Data governance

- `pipeline/data/` (raw downloads, restricted microdata, builds) is gitignored. The pre-commit
  guard and CI also block microdata file formats, files over 5 MB and likely secrets.
- Registered microdata (DHS, MICS, IPUMS) is never committed or shipped. Only derived, aggregated
  tables leave the machine, under each source's terms.
- The site uses no analytics or cookies and makes no third-party requests.

## Deploying

Data builds are published as GitHub Releases (`data-<build>`):

```bash
pnpm data:package 2026.0-m2   # → dist/data-2026.0-m2.tar.gz, then `gh release create …`
```

The `deploy.yml` workflow builds the site against the release named by the repository variable
`DATA_BUILD` and deploys it to GitHub Pages.

## License

Code: [MIT](LICENSE). Data derived from sources keeps each source's license (for example
CC BY 3.0 IGO for UN WPP); see the manifest of each data build.
