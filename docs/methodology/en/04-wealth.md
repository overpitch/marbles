## The world's income scale {#wealth}

A story says how many people in the world lived on less than the household the drawn person
was born into, in their birth year. That figure is a **global percentile**: the share of everyone
alive that year, in every country, whose income or consumption per person was lower.

### Where a household sits in its country {#wealth-rank}

Every household has a place in its own country's distribution, from the poorest (0) to the
richest (1): the share of the country's people living on less. Where a household survey covers
the birth year, the place is drawn with the region and the parents' schooling, from the
survey's births. Elsewhere it is drawn from the country's births, as below.

### Births by household wealth {#births-wealth}

Poorer households have more children, so a country's births are not spread over its households
the way its people are. Marbles draws the birth first, then reads the household's place from it:
in each fifth of the country's people, from the poorest to the richest, births are in proportion
to how many children are born there.

That gradient comes from the Demographic and Health Surveys, which count the births of the years
before each survey by household wealth fifth: 290 surveys in 78 countries. Women in the poorest
fifth have about twice as many children as women in the richest, but the poorest fifth's people
include more children and so fewer women of childbearing age; counted directly, the poorest
fifth has fewer births than the women's fertility alone would suggest. The gradient is steepest
where women have about three children on average (the poorest fifth then has about 1.5 times the
richest fifth's births) and flatter both where families are very large and where they are small
(about 1.4 times at a total fertility rate of 6 and about 1.2 times at 1.5).
Marbles reads it for every country and year from the country's total fertility rate (World
Population Prospects). A country with surveys keeps its own difference from that curve, halved
for a country with one survey and kept more fully with more. Countries never surveyed, which
include all high-income countries, take the curve alone (an assumption; where incomes are
counted per person, households with more children have less per person, so births lean toward
the poorer fifths there too).

Each plausible version of the data shifts a country's gradient by its margin of error: the
spread of surveys around the curve, narrowed by the number of the country's own surveys.

Within a fifth, births are spread evenly. With a typical gradient, about 24 in 100 births fall
in the poorest fifth of people and about 17 in the richest.

The drawn person's family at birth (town or country, the parents' schooling) and their place
among their cohort's schooling follow their place among the year's births, because the tables
behind them describe births. Survival follows the household's fifth, and the life tables are
matched for the cohort's actual mix of fifths at birth.

### From a country's distribution to the world's {#wealth-scale}

For every country and every year from 1950, Marbles holds 100 levels of daily income or
consumption per person, one for each hundredth of the population, in 2021 international dollars
(adjusted for differences in prices between countries). They come from four sources:

- **Shape (how spread out incomes are):** the World Bank's Poverty and Inequality Platform (PIP)
  publishes each household survey as 100 levels. Between two surveys the shape is blended; before
  the first and after the last it is held.
- **Level (how high incomes are on average):** PIP's estimate for every country and year from 1981. PIP labels each year as a survey year, interpolated between surveys, extended from the
  nearest survey, or modeled where a country has no usable survey. Marbles keeps that label.
- **The top:** surveys rarely reach the richest households. Where the World Inequality Database
  (WID) finds that the top 1% received a larger share of national income than the survey shows,
  the top hundredth is raised to WID's share.
- **Years before 1981:** PIP starts in 1981. For earlier years Marbles keeps each country's
  earliest shape and moves its average with growth in GDP per person from the Maddison Project
  (one percent more GDP per person means one percent more income for everyone). Where Maddison
  has no series for a country, its region's average growth is used.

A few territories have no PIP estimate (for example Réunion or Western Sahara). They use the
distribution of a closely linked country (France or Morocco), with a wide margin of error.

Combining every country's 100 levels, weighted by the UN's population estimate for that year,
gives one distribution for the whole world. The global percentile of a household is the share of
that world distribution below its level.

PIP mixes income surveys and consumption surveys, depending on the country. Consumption is
usually less spread out than income, so countries measured by consumption look a little more
equal than they would by income.

### Checks {#wealth-checks}

- The share of the world below $3 a day (PIP's international poverty line) matches PIP's own
  global figure within half a percentage point in every year from 1981 to 2026.
- The world's Gini index (0 = everyone equal, 1 = one person has everything) is about 0.70
  from 1950 to 2000 and falls to about 0.65 by 2026, close to published estimates that adjust
  for top incomes.

### Margins of error for the income scale {#assumed-wealth-v1}

Each country's average level gets an assumed margin of error (standard deviation, on a log
scale), by how it was estimated:

| How the year was estimated                     | SD of the log average                   |
| ---------------------------------------------- | --------------------------------------- |
| Survey year                                    | 0.05                                    |
| Interpolated between surveys                   | 0.08                                    |
| Extended from the nearest survey               | 0.08, plus 0.01 a year away, up to 0.30 |
| Modeled (no usable survey)                     | 0.25                                    |
| Before 1981 (carried back with GDP growth)     | grows with the years and growth bridged |
| Territory using another country's distribution | 0.40                                    |

An SD of 0.05 is about ±5%; 0.25 is about ±28%. Before 1981 the margin combines the 1981
margin, uncertainty in how closely household incomes follow GDP, and the Maddison Project's own
uncertainty, which grows the further back the year. For Argentina, whose surveys cover cities
only, the margin is wider.

Marbles builds 64 versions of the world distribution, each shifting every country's level by
its margin, and records how far each global percentile moves. In the draws, each of the 200
plausible versions shifts a country's global percentiles by that amount, the same way in every
year.
