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
- **Schooling by level** (Wittgenstein Centre): 112 of 120 matched. The others are in India for
  the 1955 to 1985 cohorts and Egypt for 1955, where the simulated share with no schooling is 1
  to 8 points lower than published (India 1955, women: 61% simulated, 65% published). The
  Wittgenstein Centre's shares describe the people of a cohort who are alive as adults, while
  Marbles applies them to the whole birth cohort; because more children die in households with
  less income, which also tend to have less schooling, the drawn people who reach 25 end up
  with a little more schooling than published where child deaths were frequent.

### Figures the model is not fitted to {#checks-outside}

- **Deaths before 5 by household wealth fifth** (Demographic and Health Surveys): the
  simulated gap between the poorest and richest fifth points the same way as published and is
  of similar size, though usually a little smaller. In India the poorest fifth has 2.4 to 2.8 times as many deaths
  before 5 as the richest in the simulation, and 2.7 to 3.1 times in the surveys from 1993 to 2020. In Nigeria the simulation gives 2.2 to 2.3 times, the surveys 2.0 to 3.2 times. The
  comparison is approximate: survey rates cover births over the ten years before the interview.
- **Where each cohort lives today** (World Population Prospects population by age): of 84
  comparisons, 55 are within sampling error and most of the rest within 10%. The simulation
  places more people in Bangladesh and Pakistan than published (up to 47% more for Bangladesh's
  1975 cohort) and fewer in Germany and Russia (13 to 19% fewer for the 1955 and 1965 cohorts),
  and 11% fewer in China for 1975. Possible causes: moves are taken from the share of each
  cohort living abroad from 1990, which leaves out earlier emigration and returns, and the
  population figures include people born elsewhere.
- **People born abroad in 2020** (UN International Migrant Stock, by age, for eleven large
  destinations): 46 of 63 matched. The simulated share born abroad is lower than published in
  Germany (10 to 17% against 15 to 28%), Spain, Italy, the United Kingdom, Saudi Arabia (except for
  the 1955 cohort) and the United Arab Emirates, and higher in Canada for the 1995 cohort (29% against 17%). Migrants
  are given the ages of their destination's immigrants, and their destinations come from where
  people born in their country lived abroad in the year they moved, so the timing of arrivals
  is approximate.

These differences are listed in [Limitations of this build](#limitations). The checks are
repeated for every data build, and their report is kept with the build.
