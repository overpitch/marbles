## Data quality {#fidelity}

Each country and birth year is graded by how directly its family circumstances were observed:

- **Survey:** a household survey covers the country and the birth year (see
  [The family you are born into](#birth-hand)). Place, household wealth and parents' schooling
  are drawn from it.
- **Not yet covered:** no survey is in this build for the country or the birth year. The
  household's place within its country is drawn at random, and no place or parents' schooling
  is shown.

Later builds will add more surveys, and for countries without any, tables borrowed from a
similar country and adjusted to the country's own published totals. Those will form a third
grade.

## Limitations of this build {#limitations}

- Only the country of birth, sex at birth, the household's place on the world's income scale,
  survival and moves to other countries are simulated everywhere; place and parents' schooling only where a survey
  covers the birth year (8 countries so far).
- Survival depends on the household's wealth at every age, and under 5 also on rural or urban
  home and the mother's schooling where a survey covers the birth. Not yet on the region
  within the country, or on the drawn person's own schooling and income as an adult.
- The wealth gaps in survival are held steady over time, from 1950 to the projections.
- Moves follow the share of each birth cohort living abroad, so short stays abroad and moves
  between foreign countries are not simulated, and migrants are given their destination's
  immigrant ages. Before 1990 the 1990 shares are used. Moves within a country are not
  simulated yet.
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
