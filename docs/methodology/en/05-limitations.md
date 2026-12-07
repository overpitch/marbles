## Data quality {#fidelity}

Each country and birth year is graded by how directly its family circumstances were observed:

- **Survey:** a household survey covers the country and the birth year (see
  [The family you are born into](#birth-hand)). Region, town or country, household wealth and
  parents' schooling are drawn from it together.
- **Published tables:** no survey in this build covers the country or the birth year. The
  household's place within its country is drawn at random, and town or country and the parents'
  schooling follow it through published shares and correlations (see
  [Where no survey covers the birth](#family-tables)). No region is shown.

Later builds will add more surveys, and for countries without any, tables borrowed from a
similar country and adjusted to the country's own published totals.

## Limitations of this build {#limitations}

- The region within the country is drawn only where a survey covers the birth year (8 countries
  so far). Everywhere else, town or country and the parents' schooling come from national shares
  and correlations, the same ones for every birth year, fitted to surveys of women and men aged
  15 to 49 rather than parents, and assumed for countries richer than any surveyed country.
- Survival depends on the household's wealth at every age, and under 5 also on rural or urban
  home and the mother's schooling where a survey covers the birth. Not yet on the region
  within the country, or on the drawn person's own schooling and income as an adult.
- The wealth gaps in survival are held steady over time, from 1950 to the projections.
- Moves follow the share of each birth cohort living abroad, so short stays abroad and moves
  between foreign countries are not simulated, and migrants are given their destination's
  immigrant ages. Before 1960 the 1960 shares are used, and the World Bank's counts for 1960
  to 1980 leave out refugees. Moves within a country are not simulated yet.
- A drawn person's schooling is that of the country of birth, also for those who moved abroad
  as children. It does not yet change
  their chance of dying.
- A migrant stays in the first country they move to, so the share born abroad comes out lower
  than published in several European and Gulf destinations and in Russia (see
  [How the model is checked](#checks)).
- Income as an adult follows the household at birth and the drawn person's schooling through
  two correlations, one of them assumed. The household keeps one place in its country over
  adult life, and migrants are placed as if spread like everyone else in their new country. A
  drawn person's chance of dying as an adult follows the household they were born into, not
  their household as an adult.
- A drawn person's number of children follows their birth cohort and their schooling only, not
  yet their household's income or where they lived; the gaps by schooling are today's, applied
  to every cohort. Men are given women's numbers. Children's own lives are not simulated.
- Migrants' chance of dying follows the life tables of the country they live in; the UN's
  tables do not separate migrants from people born there.
- A mother's place, household and schooling are those she reported at the survey interview,
  up to 15 years after the birth.
- A death is dated to the calendar year of the year of life in which it happens, which can be
  off by up to a year.
- The margins of error are assumed (see [Uncertainty](#uncertainty) and
  [margins for the income scale](#assumed-wealth-v1)).
- Figures for the most recent years are UN projections, not estimates.

## Privacy {#privacy}

The birth year you enter stays on your device. Marbles has no accounts, no analytics and no
cookies, and makes no requests to other sites.
