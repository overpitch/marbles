## Who survives {#survival}

Within one country and year, children born into poorer households die more often than children
born into richer ones, and the gap carries on, smaller, into adult life. Marbles builds this in.
In each year of life, the drawn person's chance of dying starts from the country's life table
for their sex, age and calendar year, and is then raised or lowered for the household they
were born into.

The adjustment is relative: it says how a household's chance compares with the average for
everyone born in that country in the same year and still alive. The adjustments are scaled so
that, over the whole birth cohort, the chance of dying in each year is still exactly the life
table's (see [Keeping the life tables right](#survival-calibration)).

### How much the household matters, by age {#survival-gradients}

The household's position is its wealth fifth within its country, from the poorest fifth to the
richest. The size of the gap is measured as a **relative index of inequality**: how many times
higher the chance of dying is at the very bottom of the country's distribution than at the
very top, assuming the risk changes steadily in between. Between the middle of the poorest
fifth and the middle of the richest fifth, the ratio is a little smaller.

| Age         | Where the gap comes from                                                                                                                                           | Poorest fifth vs richest fifth, typical |
| ----------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------ | --------------------------------------- |
| Under 1     | The country's DHS surveys: infant mortality by wealth fifth, as published (294 surveys in 78 countries)                                                            | about 1.6 times                         |
| 1 to 4      | The same surveys: child mortality by wealth fifth                                                                                                                  | about 2.4 times                         |
| 5 to 14     | No comparable source. Assumed halfway between the country's gap at ages 1 to 4 and the adult gap                                                                   | about 2 times                           |
| 15 to 69    | A 2026 review of cohort studies of childhood economic circumstances and adult death (Broadbent et al., _Lancet Public Health_): relative index 2.33 (1.51 to 3.60) | about 2 times                           |
| 70 and over | Assumed: half the adult gap on the log scale, because relative differences in death narrow in old age                                                              | about 1.4 times                         |

**Under 5.** Each DHS survey report publishes infant and child mortality for the ten years
before the survey, by household wealth fifth, with confidence intervals. For each survey Marbles
fits the gap across the five fifths, weighting each fifth by the precision of its rate. A
country's gap is the average over its surveys, allowing for gaps that change between surveys.
Each country's estimate is then pulled toward its region's average, more so when it is less
precise. Countries without a DHS survey (most of Europe, North America and East Asia, among
others) take their region's average, with the spread between countries as their margin of
error. As a check, the gap under 5 across these countries, poorest to richest fifth, is in line
with the twofold gap a separate estimate for 137 low- and middle-income countries found, steady
from 1990 to 2016 (Chao et al., _Lancet Global Health_ 2018).

**Adults.** The adult gap is the same for every country: the review covers cohorts in 24
countries, mostly high-income. It measures childhood circumstances in many ways (parents'
income, wealth, housing, occupation); Marbles uses its figure for economic circumstances.

### Under 5, in the countryside and in towns {#survival-rural}

Children in the countryside die before 5 more often than children in towns, partly because
rural households are poorer and partly for reasons of their own (distance to clinics and
hospitals, water and sanitation). Where the drawn person's town or countryside comes from the
published tables (see [The family you are born into](#birth-hand)), Marbles separates the two
under age 5. Each DHS survey report publishes the chance of dying by household wealth fifth,
the chance of dying in towns and in the countryside, and how the households of towns and of the
countryside spread over the wealth fifths. Together these give, for each survey, the wealth
gap among households in the same kind of place and the countryside's extra risk at the same
wealth (569 survey tables, 78 countries). A country's figures are the average over its
surveys, pulled toward its region's average as for the wealth gap; countries without a DHS
survey take their region's average or, where too few of the region's countries have a survey,
the average over all surveyed countries.

Across countries, at the same household wealth, the countryside's chance of dying is about 12%
higher in the first year and 18% higher at ages 1 to 4. The gap differs widely: close to none
in India, Indonesia and Brazil, where the countryside's higher child deaths are those of its
poorer households, and 40 to 46% at ages 1 to 4 in Nigeria, the Democratic Republic of the
Congo and Ethiopia. From age 5 the wealth gap above applies, whatever the place.

### Under 5, where a household survey covers the birth {#survival-survey}

Where a drawn person's family circumstances come from a household survey (see
[The family you are born into](#birth-hand)), more is known than the household's wealth.
Under age 5, Marbles then uses a model fitted to the surveys' birth histories: the chance of
dying in the first year, and at ages 1 to 4, by household wealth fifth, rural or urban home and
the mother's schooling, each counted while holding the others fixed. The model pools the
births of the ten years before each survey across all the surveys prepared so far, with each
survey's own overall level of child deaths. From age 5 the wealth gap above applies.

### Keeping the life tables right {#survival-calibration}

Raising every poor household's risk without lowering anyone else's would add deaths that the
life table does not have. So in each year Marbles divides each household's relative risk by the
average relative risk of the birth cohort still alive that year. The cohort's mix changes as it
ages: poorer households thin out faster, so the survivors come from slightly richer households than
the cohort did at birth, and the average is taken over those survivors. The result is that, for
every country, sex, birth year and age, the cohort's overall chance of dying is the life table's
own figure. The household changes who dies, not how many.

### Expected lifespan {#lifespan}

For a drawn person alive today, Marbles gives the age they can expect to reach: the average age
at death of people like them (same country, sex, birth year and wealth fifth, alive at their
age today), following the same adjusted chances of dying year by year into the future. Future
years use the UN's medium-variant projections of the life tables, to 2100, and the 2100 tables
after that, for the country where they live today (see
[Moving to another country](#migration)). It assumes they stay there.

### Margins of error for the gaps {#mortality-gradients-v1}

Each gap moves across the 200 plausible versions of the data:

- **Under 5 (DHS):** by its estimated margin of error, which includes the surveys' sampling
  error, the gap's changes between surveys and, for countries without a survey, how much
  countries differ.
- **Under 5, countryside (DHS):** the countryside's extra risk by its own margin of error,
  built the same way; the wealth gap among households in the same kind of place moves with the
  wealth gap.
- **Under 5 (household survey model):** by the model's margins of error, computed from the
  surveys' sampling clusters so that they include clustered sampling. Coefficients move
  together as their estimated correlations say.
- **Adults:** by the review's confidence interval, the same shift for every country.
- **5 to 14 and 70 and over:** by the margins of the gaps they are built from.

The adjustment for ages 5 to 14 and 70 and over, and the use of one adult gap everywhere, are
assumptions. They are labelled as such in the numbers that use them.
