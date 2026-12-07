## What a draw is {#what-a-draw-is}

You enter the year you were born. Marbles picks one baby born in that year, somewhere in the
world, and follows that drawn person's life up to today. Every baby born that year has the same
chance of being picked, so countries with more births come up more often.

A drawn person is simulated, not real. The simulation is built from published population
statistics, so across many draws, the drawn people look like the real people born that year.

## How a life is simulated in this build {#simulation}

This early build simulates eight things:

1. **Country of birth**, in proportion to the number of babies born in each country that year.
2. **Sex at birth**, from each country's sex ratio at birth that year.
3. **The household's place on the world's income scale** in the birth year (see
   [The world's income scale](#wealth)), and with it whether the family lived in a town or a
   rural area and the parents' schooling, and where a household survey covers the country and
   birth year, the region (see [The family you are born into](#birth-hand)).
4. **Survival**, year by year. In each year of life, the drawn person may die, with the chance
   of dying at that age, in that country, in that calendar year. A baby born in 1962 uses the
   1962 chance of dying in the first year of life, the 1963 chance of dying at age one, and so
   on. This follows the life of one birth cohort through history, not today's conditions. The
   chance is adjusted for the household the drawn person was born into (see
   [Who survives](#survival)).

5. **Moving abroad and back**, year by year, so that the share of each birth cohort living abroad
   follows the UN's migrant figures (see [Moving to another country](#migration)).
6. **Schooling**, for drawn people who reach 25: the highest level completed, from the schooling
   of their birth cohort, following their family's place among the cohort's families (see
   [Schooling](#schooling)).
7. **Children**, for drawn people who reach 25 or have a child earlier: the number born, from the
   average of their birth cohort and their level of schooling (see [Children](#children)).
8. **Income as an adult**, for drawn people who reach 25: their household's place in the country
   they live in and on the world's scale, following the household they were born into and their
   schooling (see [Income as an adult](#adult-wealth)).

Countries are today's countries, as defined by the UN for its population estimates. More
surveys, moves within countries and causes of death will be added in later builds.
