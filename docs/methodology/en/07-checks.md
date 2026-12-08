## How the model is checked {#checks}

Each data build is checked against published figures. The checks run the model over 200,000
drawn people for each of the birth years 1955, 1965, 1975, 1985, 1995, 2005 and 2015, with the
tables as published (no margins of error drawn), and compare what the drawn people did with what
the sources report. A figure counts as matching when the difference is within four standard
errors of the simulation's own sampling error.

The checks fall into two groups. The first compares the model with the tables it was built
from, to confirm that the simulation reproduces them. The second compares it with figures it
was not fitted to, which shows where its simplifications show up.

### Figures the model is built from {#checks-inputs}

- **Births by country** (World Population Prospects): every country in the twelve largest of
  each cohort matched.
- **Survival** to 1, 5, 15, 30, 50 and 65 on the cohort's life tables, by country and sex:
  all 696 comparisons matched. Survival depends on the household at birth, and these checks
  confirm that the wealth gaps leave the country's overall survival unchanged.
- **Children ever born** to women who reached 50 (World Population Prospects): all 36 matched.
- **Schooling by level** (Wittgenstein Centre), among the drawn people who reached 25: all 120
  matched. The Wittgenstein Centre's shares describe the people of a cohort who are alive as
  adults, so Marbles divides the levels up among the drawn people who reach 25 (see
  [Where in the cohort the drawn person lands](#schooling-parents)). Before it did, the share
  with no schooling came out 1 to 8 points lower than published where child deaths were
  frequent (India, 1955 to 1985 births; Egypt, 1955).

### Figures the model is not fitted to {#checks-outside}

- **Deaths before 5 by household wealth fifth** (Demographic and Health Surveys): the
  simulated gap between the poorest and richest fifth points the same way as published and is
  of similar size, though usually a little smaller. In India the poorest fifth has 2.7 to 2.8 times as many deaths
  before 5 as the richest in the simulation, and 2.7 to 3.1 times in the surveys from 1993 to 2020. In Nigeria the simulation gives 2.1 to 2.4 times, the surveys 2.0 to 3.2 times. The
  comparison is approximate: survey rates cover births over the ten years before the interview.
- **Deaths before 5 in the countryside and in towns** (Demographic and Health Surveys, 25
  comparisons in eight countries): more children die before 5 in the countryside in every
  comparison, and the gap is of the published size on balance: rural rates are a median 1.52
  times urban ones in the simulation, against 1.46 in the surveys, lower in 11 of the 25
  comparisons and higher in 14. The countryside's extra risk is fitted to the surveys' published
  rates pooled over time, so this shows how one cohort compares with one survey. Before that
  risk was added, the countryside's higher deaths came only from its poorer households, and the
  simulated gap was smaller in 19 of the 25 comparisons (median 1.33). The comparison is
  approximate in the same way as the one by wealth.
- **Where each cohort lives today** (World Population Prospects population by age): of 84
  comparisons, 53 are within sampling error and most of the rest within 10%. The simulation
  places more people in Bangladesh and Pakistan than published (up to 48% more for Bangladesh's
  1975 cohort) and fewer in Russia (7 to 22% fewer) and Germany (11 to 15% fewer for the 1955
  and 1965 cohorts), and 11% fewer in China for 1975. Possible causes: a migrant stays in the
  first country they move to, and the population figures include people born elsewhere.
- **People born abroad in 2020** (UN International Migrant Stock, by age, for eleven large
  destinations): 44 of 63 matched, and the simulated shares are closer to the published ones
  than in the previous build (a mean gap of 17% of the published share, against 20%). The
  simulated share born abroad is lower than published in Germany (12 to 23% against 15 to 28%
  for the 1955 to 1985 cohorts), Russia (2 to 9% against 4 to 11%), the United Arab Emirates
  and, for the 1975 and 1985 cohorts, Saudi Arabia; it is higher in Canada for the 1985 and
  1995 cohorts (33% against 25%, 30% against 17%) and in Saudi Arabia for the 1955 cohort.
  Migrants are given the ages of their destination's immigrants, and their destinations follow
  where people born in their country were moving around the year they moved, so the timing of
  arrivals is approximate.
- **Schooling by household wealth** (Demographic and Health Surveys, women and men aged 15 to
  49 by the wealth fifth of the household they live in, 142 comparisons in 22 countries; 94
  within sampling error): of the people who never went to school, the surveys put a median 35%
  in the poorest fifth, the simulation 34%. Of those who finished secondary school, the surveys
  put a median 42% in the richest fifth, the simulation 33% (lower in 82 of 87). In India in
  2015, half the women who had finished secondary school lived in the richest fifth; in the
  simulation, 40%. How closely the household follows schooling is fitted to these same surveys,
  as a single correlation for each country and sex, so this shows how far one correlation
  reproduces the tables; a single correlation spreads the few who finished secondary school
  over more fifths than the surveys do. The surveys also rank households by what they own,
  which follows schooling more closely than income does. Before the correlation was fitted to
  the surveys (it was assumed to be 0.45 everywhere), 63 of the 142 were within sampling error
  and the richest fifth held a median 30% of those who finished secondary school.

- **Households of the living on the income scales** (Poverty and Inequality Platform and World
  Inequality Database): the world income scale ranks everyone alive in a year, and the surveys
  behind it describe the households of the living. So the drawn adults alive in 2026 should fill
  each tenth of their country's households equally, and spread over the world scale as it
  implies for the countries they live in and their ages. Pooled over the cohorts aged 31 to 71,
  9.8% are in their country's poorest tenth and 10.2% in its richest, and 7.0% are in the world's
  poorest tenth against 6.8% implied, 11.1% in its richest against 11.5%. The oldest come out
  slightly richer in their country (9.4% in the poorest tenth at 71): adult deaths fall more on
  those born into poorer households, as the studies behind the adult gap measure. Tying adult
  deaths to the adult household instead would widen this (in Nigeria, about 7.3% at 71 against
  7.8% now), and the even spread expected at every age is itself an assumption: the income
  scales do not give the households of the living by age. Children and young people are shown with the
  household they were born into, and they lean toward poorer households (13% of those aged 11
  in their country's poorest tenth), as children do in surveys, because poorer households have
  more of them; the check sets no target for them.

These differences are listed in [Limitations of this build](#limitations). The checks are
repeated for every data build, and their report is kept with the build.
