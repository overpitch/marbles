## Limitations of this build {#limitations}

- The region within the country is not drawn: that needs a household survey covering the birth,
  and no birth in this build is drawn from one yet. Town or country and the parents' schooling come from national
  shares and correlations. The correlations are the same for every birth year, fitted to surveys
  of women and men aged 15 to 49 rather than parents, and assumed for countries richer than any
  surveyed country.
- Survival depends on the household's wealth at every age, and under 5 also on rural or urban
  home (and, where a survey covers the birth, the mother's schooling). The countryside's extra
  risk is read from DHS surveys, so countries never surveyed, including all high-income
  countries, take an average over surveyed ones. Not yet on the region within the country, or
  on the drawn person's own schooling and income as an adult.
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
  two correlations: one read from income elasticities that are not quite correlations, the other
  fitted to surveys that rank households by what they own rather than by income. The household keeps one place in its country over
  adult life, and migrants are placed as if spread like everyone else in their new country. A
  drawn person's chance of dying as an adult follows the household they were born into, as the
  studies behind the adult gap measure it, not their household as an adult. The oldest adults
  therefore come out slightly richer within their country than an even spread (see
  [How the model is checked](#checks)); no source used here gives the households of the living
  by age, so how even that spread should be is not known.
- Births lean toward poorer households by a gradient read from the country's total fertility
  rate and DHS counts of births by household wealth; countries never surveyed, including all
  high-income countries, take the curve fitted to surveyed countries.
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

Marbles does not store the birth year you enter, your choices or anything else about you. The draw
is made on your device and is gone when you close or reload the page. Marbles has no accounts, no
analytics and no cookies, and makes no requests to other sites.

To show a draw, the page fetches data files from the site itself: one for the drawn person's
country, and one with the 100-marble trade for the birth year you entered. As with any website,
the company that hosts the site can see which files are requested and from which internet address.
Marbles is hosted on GitHub Pages, and GitHub says it
[logs visitors' internet addresses for security](https://docs.github.com/en/pages/getting-started-with-github-pages/what-is-github-pages).
We doubt this is a real privacy threat: a birth year alone does not say who you are, nothing tells
the host that the year is yours, and you can enter any year you like.
