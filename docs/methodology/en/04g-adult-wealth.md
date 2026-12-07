## Income as an adult {#adult-wealth}

For a drawn person who reached the age of 25, Marbles tells where their household stands as an
adult: among the households of the country they live in, and on the world's income scale in
the current year, or in the year they died. Two things decide it: the household they were born
into, and their own schooling.

### How closely incomes follow parents' incomes {#adult-wealth-persistence}

The World Bank's Global Database on Intergenerational Income Mobility gives, for 87 countries,
how closely the incomes of sons born in the 1980s and 1990s follow their fathers' incomes: the
_intergenerational income elasticity_, the percentage by which a son's income tends to be higher
when his father's was 1% higher. It ranges from about 0.14 in Sweden to over 0.9 in Madagascar.

Marbles reads this number as the correlation between the place of the household a person was
born into and the place of their household as an adult, both among the households of their
country. The two are the same when incomes are as spread out in one generation as in the
other (an assumption). It is capped at 0.85. Countries without an estimate take their region's
average, or the average of all 87 where fewer than three countries in the region have one.

### Schooling {#adult-wealth-schooling}

People with more schooling tend to live in households with more income. Marbles takes the
correlation between a person's place in their cohort's schooling (see [Schooling](#schooling))
and their household's place as an adult to be 0.45 everywhere (an assumption, in the range
surveys of earnings and schooling typically find).

The adult household's place is drawn so that it follows both: the household the drawn person
was born into, by the first correlation, and their own schooling, by the second, allowing for
the fact that schooling itself follows the family (see
[Where in the cohort the drawn person lands](#schooling-parents)). Where the two numbers would
imply that, at the same level of schooling, a richer family made a household poorer, the
family's direct part is set to zero.

Deaths in childhood fall more on poorer households, so among the drawn people who reach 25
fewer were born into the poorest households than among all births. The adult household's place
is therefore ranked among the drawn people of the same country, birth year and sex who reach
25, so that adults fill each tenth of the country's households equally at that age, as they do
in the surveys the scale comes from. Later deaths, which still fall more on households that were
poorer at birth, then thin the poorer places again with age (see
[How the model is checked](#checks)).

### On the world's scale {#adult-wealth-world}

The household keeps the same place among its country's households over the drawn person's adult
life (an assumption). For a drawn person who moved abroad, the place is taken among the
households of the country they live in, as if migrants were spread like everyone else there (an
assumption; migrants' incomes often differ from those of people born there). The place is then
put on the world's income scale for the current year, or the year of death, as for the
household at birth (see [The world's income scale](#wealth)).

### Margins of error for income as an adult {#adult-wealth-v1}

- **Parents' income:** the database publishes no margins of error. Marbles uses an assumed
  standard deviation of 0.08 on the correlation, and 0.15 where it is borrowed from the region.
- **Schooling:** a standard deviation of 0.1 on the correlation of 0.45 (assumed), the same in
  every country.
- The range shown with the number on the world's scale covers the margins of the world's income
  scale only: the household's place in its country is part of the drawn person's life, not of
  the data.
