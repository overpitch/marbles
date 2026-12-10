## Schooling {#schooling}

For a drawn person who reached the age of 25, Marbles tells the highest level of schooling they
completed: none, some primary school, primary, lower secondary, upper secondary, or a course
after secondary school at a college or university. Children who die younger are not given a
level. Two things decide it: how much schooling people born in the same country and year
completed, and where the drawn person's family stood among the families of that year.

### How much schooling a birth cohort completed {#schooling-sources}

The Wittgenstein Centre for Demography and Global Human Capital publishes the number of
residents at each level of schooling by sex and 5-year age group, every five years: a
reconstruction from censuses and surveys for 1950 to 2015 (185 countries), and projections from
2020 to 2100 on its medium scenario (200 countries). Most people have finished their schooling by their early thirties, so Marbles
takes a birth cohort's shares from the people aged 30 to 34 in the country 32 years after the
birth year: for births in 1960, the people aged 30 to 34 in 1992. Births from 1989 on are read
from projected years.

For 15 countries the Wittgenstein Centre has no reconstruction before 2020 (among them Libya,
Eritrea, Papua New Guinea and Uzbekistan). There, birth cohorts that were past 30 by 2020 are
read from 2020, at the age they had reached. For 37 small places with no table of their own
(Monaco, the Faroe Islands, Kosovo and others), the shares are the average of the countries in
their region, with wider margins.

These are the schooling levels of people living in the country, whether born there or not,
and of those still alive in their early thirties.

### Where in the cohort the drawn person lands {#schooling-parents}

Children whose parents had more schooling, or whose households had more income, tend to
complete more schooling themselves. The World Bank's Global Database on Intergenerational
Mobility measures this for 153 countries, from surveys that asked people about their own and
their parents' schooling, for people born in each decade from the 1940s to the 1980s. For each
country and decade it gives how many children reached each of five levels for each level of
their more schooled parent.

Marbles reduces each of these tables to one number, a correlation between 0 and 1: 0 if a
child's schooling did not depend on the parents' at all, 1 if the order of families were
exactly kept from one generation to the next. It is the correlation that, applied to the
shares of parents and children at each level, reproduces the table as closely as possible (a
_polychoric_ correlation). Across countries it is typically about 0.5. Between decades it is
interpolated; after the 1980s the last value is kept. Countries without a survey take their
region's average.

The drawn person's place among their cohort's families is:

- where a household survey covers the birth (see [The family you are born into](#birth-hand)),
  the schooling of the more schooled parent, ranked among all the cohort's parents. Parents
  with the same level are placed at random among themselves;
- elsewhere, the mother's and the father's places among the year's mothers and fathers, drawn
  from published tables (see [Where no survey covers the birth](#family-tables)), averaged.

The surveys prepared so far cover births from 2003 at the earliest, so no one they cover has
reached 25 yet: for now, every drawn person's schooling follows the parents' schooling drawn from
the published tables.

The drawn person's own place among their cohort is then drawn so that it follows the family's
place with that correlation, and the level is read from the cohort's shares. Those shares
describe the people of the cohort who are alive as adults, and more children die in households
with less income, so the levels are divided up among the drawn people who reach 25: the
families are weighted by how many of their children reach that age, with the same survival
model as the drawn person's own life (see [Survival](#survival)). Across many draws, the drawn
people who reach 25 match the cohort's shares, and their schooling follows their families' as
strongly as the surveys found.

The schooling is that of the country of birth, also for a drawn person who moved abroad as a
child.

### Margins of error for schooling {#schooling-v1}

- **Shares by level:** the Wittgenstein Centre publishes no margins of error for its
  reconstruction. Marbles shifts each country's shares toward more or less schooling together,
  on the logit scale, with assumed margins: a standard deviation of 0.3 for births in 1950,
  narrowing to 0.12 by 1975, and 0.25 for births from 1989, which are read from projections.
  Places whose shares are borrowed from their region add 0.4; countries read from 2020 add 0.15.
- **Correlation:** by its estimated margin of error, from the survey's sample size (allowing for
  clustered sampling by doubling the sampling variance, an assumption). For countries without a
  survey, the spread between the region's countries. After the 1980s cohort the margin widens by
  0.005 a year, to at most 0.1.
