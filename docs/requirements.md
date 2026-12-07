# Marbles: Requirements

_Status: v1, settled for the MVP. Captured 2026-12-05 from a requirements interview. Revised
2026-12-06: IPUMS International is not available (§10.1); rulings on how the build departs
from v1 (change log at the end)._

Inspired by Warren Buffett's "ovarian lottery": every person alive is a marble in a barrel,
and you don't get to choose which one is yours. Marbles lets the user draw one and see the
life it carries.

---

## 0. Terminology

- **User:** the real person using the app.
- **Marble / drawn person:** the simulated person a draw produces. Narrative text addresses
  the drawn person as "you"; requirements, specs and copy notes always say "drawn person".
- **Starting hand:** the drawn person's circumstances at birth.
- **Life walk:** the year-by-year simulation of a drawn person's life (survival, migration,
  attributes) from birth to death or to the reference year.
- **Reference year:** the year a data build treats as "today" (e.g. Marbles 2026).

---

## 1. Product principles

- **What it is:** a high-fidelity simulator. The user draws a marble and sees who they would be.
- **Audience:** the general public. A shareable web experience in the style of data journalism.
  Polish, speed and mobile support matter.
- **Non-commercial:** no ads, no paid tier, ever. This allows the use of non-commercial data
  (IHME GBD, DHS, MICS) under their terms.
- **Fidelity:** three equal goals, traded off attribute by attribute:
  1. **Correlated attributes:** attributes are sampled jointly so each drawn person is
     coherent and realistic. No independent per-attribute dice rolls.
  2. **Granularity:** admin-1 geography and a rich attribute set.
  3. **Traceability:** every number traces to a cited dataset and year, with its uncertainty
     available (§9).
- **Privacy:** nothing the user enters leaves the device. No analytics, no cookies, no
  third-party requests (self-host fonts and all assets). A draw lives only in the page's
  memory: the seed and the user's birth year never go into the URL, so a reload starts over.

---

## 2. Modes and release plan

Modes ship **one per release**. The UI **hides** every mode not yet implemented.

| Mode                              | Drawn person sampled from                         | Result                                                      | Status  |
| --------------------------------- | ------------------------------------------------- | ----------------------------------------------------------- | ------- |
| **Born in the user's birth year** | Global births in the user's birth year            | Starting hand + one simulated life walked to today (§3)     | **MVP** |
| Born today                        | Reference-year births (~130M)                     | Starting hand + odds (§4.1)                                 | Later   |
| Alive today                       | Reference-year living population (~8.1B), any age | Current circumstances + odds from current age onward (§4.2) | Later   |
| Born at any point in history      | Everyone ever born (~117B)                        | Coarse era + region (§4.3)                                  | Later   |

**Order of releases after the MVP: deferred until the MVP ships.** Candidate items: the three
modes above, births 1920–1949 (§3.2), the deferred attributes (§5), moves from rural to urban
areas within a country (§3.3), and attributes fitted on survey respondents (§3.3).

---

## 3. MVP: Born in the user's birth year

The user's framing: the user swaps their own marble for another chance born in the same
year as them.

### 3.1 Flow

1. The user enters their birth year. It stays on the device.
2. A drawn person is sampled from that year's **global birth cohort**, starting hand included.
3. The drawn person's **life walk** runs from birth to death or to the reference year.
4. The result is revealed (§8): story, globe card, data cards.
5. The user is offered **the 100-marble trade** (§3.5), once.
6. The user can start a new draw.

### 3.2 Birth years

- **MVP: 1950 to the reference year**, using UN WPP data only. An earlier year gets a
  plain "not yet supported" message.
- **Later release: ~1920–1949**, using the Human Mortality Database for the ~40 countries it
  covers and modeled estimates elsewhere, with wider uncertainty.

### 3.3 Life walk

- **Survival year by year on the cohort diagonal:** age 0 uses the birth year's life table,
  age 1 the next year's, and so on, each from the table in force that calendar year.
- **Circumstance-adjusted mortality:** yearly death risk varies with the drawn person's
  household wealth in every country; with urban/rural and mother's education where a survey
  model covers them; and with admin-1 region once DHS files arrive.
  - Gradients come from published DHS rates and published studies; DHS birth and sibling
    histories refine them when the files arrive.
  - They are recalibrated so each country × sex × year still matches its published life table.
- **Migration:** international moves follow the share of each birth cohort living abroad, by
  age, sex and destination (UN DESA migrant stock from 1990; the World Bank's bilateral
  migrant stocks for 1960–2000 before that). Later attributes come from where the drawn person
  lives at that point. Moves from rural to urban areas within a country come in a release
  after the MVP (§2).
- **Cause of death:** one of **~20 broad causes** (GBD level 2). IHME GBD covers 1990 onward;
  deaths before 1990 take the 1990 causes for the same country, sex and age, and the number's
  sources say so.
- **Attributes today or at death** (education attained, wealth, children, location).
  - **MVP:** models on published tables, conditioned on the starting hand: schooling from
    cohort shares (WCDE) and the parent–child correlation (GDIM); adult income from the
    intergenerational income elasticity (GDIM) and own schooling; children from cohort
    fertility (WPP), its ratios by schooling (WCDE) and the published spread of family sizes
    (DHS). Survivor bias is handled in the models (e.g. schooling shares are matched among
    those who reach 25), and checked against the published shares (§9).
  - **Later:** matching to real survey/census respondents of the same age, sex, birth cohort
    and current place, refitted when DHS files arrive. The models stand in until then.
  - Fitting runs in the **build pipeline**. The shipped data holds only aggregated or
    synthetic records, never real respondent rows (§11).

### 3.4 Drawn person's profile (MVP core set)

- **At birth:** country, admin-1 region (where survey data supports it, otherwise country
  only), urban/rural, sex, family wealth (global percentile), parents' education. Urban/rural
  and parents' education are given for every drawn person: from public marginals (UN World
  Urbanization Prospects; WCDE shares for the parents' generation) tied to the household's
  wealth rank, and from survey tables where they exist.
- **Life walk:** alive or dead today; if dead, year, age and cause of death; migration history.
- **Today or at death:** education attained, wealth (global percentile), number of children,
  location.
- **Context** on each fact: how common it was for people born then and there (§9).

### 3.5 The 100-marble trade

- **Blind swap (Buffett's version).** After seeing their drawn person, the user sees the spread
  of **100 other drawn persons from the same birth year** on each ranking axis, with their
  drawn person's place in it, but not the 100 as individuals. If the user swaps, they get one
  of the 100 **at random**, and that drawn person is revealed in full.
- **Once per draw.** To try again, the user starts a new draw.
- **Ranking axes**, ranked separately with **no total score**:
  - **Lifespan:** for a drawn person still alive, current age + remaining life expectancy
    given their circumstances, labelled "expected".
  - **Wealth:** global percentile today or at death.
  - **Education:** years of schooling completed.
  - **Childhood survival:** reached age 5 or not.
- The app never says which marble is "better" (§7).

### 3.6 Out of scope for the MVP

Comparing to the user's own circumstances (beyond birth year), bulk/aggregate draws, share
cards, offline mode, languages other than English.

---

## 4. Later modes (summary specs, to be detailed when scheduled)

### 4.1 Born today

- Drawn person sampled from reference-year births.
- Shows the **starting hand + odds** of life outcomes conditioned on it (§6).
- **No life walk** and no sampled future life.

### 4.2 Alive today

- Drawn person of any age sampled from the reference-year living population.
- Shows **current circumstances** (education reached, income percentile, household, location,
  rights) plus **odds from the drawn person's current age onward** (chance of reaching
  65/80, remaining life expectancy, etc.).
- No life walk.

### 4.3 Born at any point in history

- Sample an era weighted by estimated births per period, then a world region.
- Small attribute set from published historical estimates: child survival, life expectancy,
  literacy, rough living standard, enslaved/free status where estimable.
- Wide uncertainty; does not try to fill the modern starting hand.

---

## 5. Attribute catalog

Target set across all releases. **MVP** marks what ships in release 1.

- **Family & economics:** household wealth as a global percentile (**MVP**), parents'
  education (**MVP**), siblings, household size, parents' occupation.
- **Health at birth:** birth weight / preterm, congenital conditions or disability, mother's
  age, skilled birth attendance, vaccination access, stunting risk.
- **Identity:** sex (**MVP**); ethnicity, religion, mother tongue, caste where relevant.
  Sensitive and uneven in quality.
- **Environment & rights:** water, sanitation, electricity, internet; political freedom;
  conflict/displacement exposure; legal rights by sex; climate hazard exposure.
- **Excluded permanently:** sexual orientation and gender identity. Sex at birth only.

## 6. Outcome catalog

For odds-based modes (§4.1, §4.2), and as context in the MVP:

- **Survival & longevity:** chance of dying before 1 and before 5, of reaching 15 and 65;
  life expectancy.
- **Education:** chance of completing primary/secondary/tertiary; expected years of
  schooling; literacy.
- **Income & mobility:** likely adult income percentile, chance of escaping extreme poverty,
  intergenerational mobility.
- **Health, family & migration:** child-marriage risk, expected number of children,
  chronic-disease risk, chance of international migration.

Odds are conditioned on the starting hand where data allows, otherwise on the coarsest
available level (e.g. country × sex). The conditioning level appears in the number's
source popover (§9).

---

## 7. Tone and narrative

- **Narrative from hand-written templates.** Deterministic, traceable, no LLM.
- **No names:** always second person ("you").
- **Voice: quiet and humane.** Plain, dignified sentences that let the facts carry the
  weight; never sentimental, never stark for effect.
  > You were born in 1962 in rural Sindh. Your mother had not been to school.
- **Early death: plain + context.** Same layout as any draw, no special effects or pauses.
  > You died in 1963, before your first birthday, of a diarrheal disease. That year, about
  > 1 in N babies born in your region died before age one.
- **No judgment words** anywhere in the app's own copy: no "lucky", "unlucky", "fortunate",
  "better off", "worse", "privileged", etc. The app describes and compares
  ("ranks 92nd of 100 on wealth"); the user draws the conclusions.
- **Review:** the user reviews every template before release. Automated tests render every
  template branch against real sampled draws and check:
  - grammar and agreement (sex, tense, alive vs dead, plurals);
  - impossible or contradictory combinations;
  - banned judgment words (lint list).

## 8. Presentation

- **Layered reveal:**
  1. A short second-person story paragraph.
  2. One always-visible **globe card**: turns the Earth to the drawn person's admin-1 region
     (or country, where no region is drawn) and drops a pin (birth place; current or death
     place if they migrated).
  3. Expandable **data cards** with the full profile and context.
- **Mobile-first**; desktop gets a wider layout of the same app.

## 9. Numbers, uncertainty and citations

- **Natural frequencies, not percentages:** "about 1 in 7 babies born there that year died
  before age one"; "out of 100 people born like you, 23 finished secondary school".
- **Hedged estimate on screen, range on tap:** rounded with precision matched to confidence.
- **Every number is tappable:** the popover shows source dataset, year, range and
  conditioning level.
- **Uncertainty is propagated into draws:** each draw first samples the underlying rates
  (regional mortality, mortality gradients, migration rates…) from their uncertainty
  distributions, then samples the drawn person. One seed covers both stages.
- **Fidelity tiers** (§10.3) appear on the **methodology page only**, never on the draw screen.
- A **methodology page** documents sources, fidelity tiers by country, the PIP + WID
  stitching, raking, mortality gradients, migration and matching methods.

---

## 10. Data

### 10.1 Sources (MVP)

| Need                                                       | Primary source                                                             |
| ---------------------------------------------------------- | -------------------------------------------------------------------------- |
| Births by country and year; life tables 1950+              | UN World Population Prospects (WPP)                                        |
| Joint starting-hand structure (LMICs); mortality gradients | DHS (incl. birth & sibling histories), MICS                                |
| Published mortality and family-size rates                  | DHS Program STATcompiler; Broadbent et al. 2026 (adult deaths)             |
| Joint structure elsewhere; census-based admin-1 detail     | Public-use microdata (US ACS PUMS and CPS); donor countries                |
| Parents' and own education by cohort; mobility             | Wittgenstein Centre (WCDE, Zenodo records); World Bank GDIM                |
| Adult income mobility                                      | World Bank GDIM income database                                            |
| Global wealth scale                                        | World Bank PIP (primary) + WID (top) + Maddison (before 1981)              |
| International migration                                    | UN DESA International Migrant Stock; World Bank bilateral stocks 1960–2000 |
| Urbanization                                               | UN World Urbanization Prospects                                            |
| Causes of death                                            | IHME Global Burden of Disease (level 2), 1990 on                           |
| Country outlines; admin-1 boundaries                       | Natural Earth admin-0 and admin-1 (public domain)                          |

- **Access:** the user registers for DHS and MICS. The user is independent (no
  institution), so restricted sources are out unless that changes: **IPUMS International**
  (access refused 2026-12-06: its agreements with national statistics offices allow only
  non-profits and academically affiliated researchers), EU-SILC microdata, LIS and CFPS.
  Public-use files that need no affiliation are in: the US Census Bureau's ACS PUMS and CPS
  (public domain), and national statistics offices' own public census samples where their
  terms allow publishing derived tables (to check case by case, e.g. Brazil, Mexico, Canada).

### 10.2 Building joint distributions

- An offline pipeline turns microdata into joint/conditional probability tables.
- **MVP:** every country gets urban/rural and parents' education from public marginals
  (WUP, WCDE) tied to household wealth; survey tables refine them where they exist. Donor
  structure and raking, below, follow after the MVP.
- **Countries without DHS/MICS** (high-income countries, China, Gulf states…): take joint
  structure from public-use microdata where it exists (US ACS PUMS and CPS; national
  statistics offices' public census samples), otherwise borrow it from a similar **donor
  country** with DHS/MICS data. Then **rake** (iterative proportional fitting) to the
  country's own published marginals: admin-1 totals, urban share, and parents' education by
  cohort from GDIM and WCDE.
- **Older surveys** are raked to reference-year (or, for historical cohorts, that year's)
  totals; relationships are kept, not trend-shifted. A survey older than ~15 years relative
  to the target year drops to donor-tier (tunable).
- **Global wealth:** each drawn person's within-country rank (asset index or income) is
  mapped to a global PPP distribution: PIP for the body, WID adjusting the top few percent.
  Disclose that PIP mixes consumption and income.

### 10.3 Fidelity tiers

Every country × period gets an internal tier, recorded in the pipeline output and shown on
the methodology page: survey microdata → older/donor structure + raking → marginals only.
For the MVP the page has a table by country, generated from the data build, of which parts
come from surveys and which from published tables or models, for which birth years.

### 10.4 Reference year and versioning

- **Annual edition:** each build targets one named reference year; UN WPP projections fill
  in where observations lag. Rebuilt yearly.
- **Latest only:** only the current build is served. A seed reproduces a draw until the
  next rebuild.

### 10.5 Known data risks (MVP)

- Starting hands for 1950s–1970s births predate DHS (mid-1980s). Without IPUMS census
  samples, they rely on retrospective DHS/MICS birth histories (which reach back about 30
  years before each survey, through older mothers), GDIM/WCDE marginals by cohort, donor
  structure and modeling. These will be the least reliable years, with the widest ranges,
  above all in countries with no DHS/MICS survey.
- Cause of death before 1990 is modeled from the 1990 pattern.
- Survey matching for attributes at death is sparse for early deaths.

---

## 11. Openness and data governance

- **Open code:** public repository under the **MIT license** (decided 2026-12-05).
- **Open data:** derived tables published as datasets under each source's terms (e.g. CC BY-NC
  for GBD-derived data), with required citations.
- **Never committed:** raw microdata and credentials (gitignore + pre-commit check).
- **Disclosure control:** tables derived from survey or census microdata apply a minimum cell size and/or
  smoothing so no respondent can be re-identified. Shipped data never contains real
  respondent rows.

## 12. Architecture and stack

- **Static site; all sampling in the browser.** No backend.
- **Frontend:** SvelteKit (static adapter), TypeScript.
- **Globe:** d3-geo orthographic projection on canvas/SVG. Simplified country boundaries ship in
  the core; admin-1 boundaries (TopoJSON) load per country on demand.
- **Sampling:** seeded PRNG; draws are reproducible within a data build.
- **Data pipeline:** Python with DuckDB/Polars (default, adjustable). Outputs versioned,
  compact shards; every rate carries source, year and an uncertainty distribution. Where a
  source gives no interval, a documented default by fidelity tier applies.
- **Data loading: lazy shards.**
  - A small core shard loads first: enough to sample birth country/region for any birth year.
  - Detailed tables for the drawn person's country and years load on demand.
  - A compact **trade shard** lets the 100-marble trade compute its four axes for 100 drawn
    persons without loading 100 countries' full tables.
- **Hosting:** GitHub Pages. Stay within ~1 GB published size, ~100 GB/month soft bandwidth,
  and no file > 100 MB. If outgrown, move data shards to another static host.

## 13. Accessibility, devices and languages

- **WCAG 2.2 AA.** Screen readers, full keyboard navigation, contrast, `prefers-reduced-motion`.
  The globe has a text equivalent ("Born in Sindh, Pakistan") and a no-animation fallback.
  Tap-to-reveal popovers work by keyboard and screen reader.
- **Mobile-first, low-end:** fast on low-end Android over slow 3G; small first load,
  lightweight globe.
- **English at launch, i18n-ready:** all strings and templates in translation files using a
  grammar-aware format (e.g. ICU MessageFormat for sex, tense, alive/dead, plurals). No
  hard-coded English. Layout must not preclude RTL.

---

## 14. Deferred decisions

- Order of releases after the MVP (decide once the MVP ships).
- Survey-age cutoff for donor-tier downgrade (default ~15 years; tune during the build).

---

## Change log

Rulings of 2026-12-06 on where the build departs from v1:

- **URL:** the draw stays in memory only; nothing goes in the URL (§1).
- **Attributes today or at death:** models on published tables for the MVP; survey matching
  later, when DHS files arrive (§3.3).
- **Starting hand:** urban/rural and parents' education for every drawn person from public
  marginals; donor countries and raking after the MVP (§3.4, §10.2).
- **Migration:** shares living abroad rather than flows; World Bank bilateral stocks before
  1990; rural-to-urban moves after the MVP (§3.3, §2).
- **Mortality:** wealth everywhere; urban/rural and mother's education where survey models
  exist; region and DHS sibling histories when the files arrive (§3.3).
- **Causes of death:** GBD starts in 1990; earlier deaths use the 1990 pattern, marked (§3.3,
  §10.5).
- **Admin-1 boundaries:** Natural Earth (public domain), replacing geoBoundaries, about half of
  whose countries are share-alike (§10.1). Region names shown come from the survey, so they
  follow reforms Natural Earth predates; its units serve the crosswalks and the globe pin
  (ruled 2026-12-07).
- **Fidelity tiers:** a generated table by country on the methodology page for launch (§10.3).
